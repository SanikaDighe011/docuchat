import json
import operator
import re
from pathlib import Path

import numpy as np
import pandas as pd

from gemini_client import GeminiError, generate

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"

TABLE_TYPES = {"csv", "xls", "xlsx"}
MAX_ROWS_SHOWN = 50

OPERATIONS = {
    "count", "sum", "mean", "median", "min", "max", "nunique",
    "percent", "top", "describe", "missing", "histogram",
}
NUMBER_OPS = {"sum", "mean", "median", "min", "max"}
FILTER_OPS = {"==", "!=", ">", ">=", "<", "<=", "contains", "in"}
COMPARE = {
    "==": operator.eq, "!=": operator.ne, ">": operator.gt,
    ">=": operator.ge, "<": operator.lt, "<=": operator.le,
}
OP_WORDS = {
    "==": "is", "!=": "is not", ">": "is above", ">=": "is at least",
    "<": "is below", "<=": "is at most", "contains": "contains", "in": "is one of",
}
LABEL = {"sum": "total", "mean": "average", "median": "median", "min": "minimum", "max": "maximum"}


class CannotAnswer(Exception):
    """The question cannot be turned into a safe calculation."""


class PlanError(Exception):
    """The plan from the AI is invalid in a way that can be fixed with a retry."""


# ======================================================
# Loading and cleaning tables
# ======================================================
_cache = {}


def _clean(df):
    df.columns = [str(c).strip() for c in df.columns]
    for col in df.columns:
        s = df[col]
        if (
            pd.api.types.is_numeric_dtype(s)
            or pd.api.types.is_bool_dtype(s)
            or pd.api.types.is_datetime64_any_dtype(s)
        ):
            continue
        s = s.astype(object)
        s = s.map(lambda v: v.strip() if isinstance(v, str) else v)
        s = s.map(lambda v: np.nan if (isinstance(v, str) and v == "") else v)
        nums = pd.to_numeric(s, errors="coerce")
        filled = int(s.notna().sum())
        # A text column that is really numbers (with some blanks) becomes numeric
        if filled > 0 and int(nums.notna().sum()) >= 0.95 * filled:
            df[col] = nums
        else:
            df[col] = s
    return df


def load_table(user_id, doc):
    path = UPLOAD_DIR / str(user_id) / doc.stored_name
    try:
        stamp = path.stat().st_mtime
        hit = _cache.get(doc.id)
        if hit and hit[0] == stamp:
            return hit[1]
        if doc.file_type == "csv":
            try:
                df = pd.read_csv(path)
            except UnicodeDecodeError:
                df = pd.read_csv(path, encoding="latin-1")
        else:
            df = pd.read_excel(path)          # first sheet only
        df = _clean(df)
    except Exception as e:
        raise CannotAnswer(f"I couldn't read '{doc.filename}' as a table.") from e

    if len(_cache) >= 6:
        _cache.pop(next(iter(_cache)))
    _cache[doc.id] = (stamp, df)
    return df


def is_number(s):
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)


def describe_table(doc, df):
    lines = [f"Table id={doc.id}, file '{doc.filename}', {len(df)} rows. Columns:"]
    for c in df.columns:
        s = df[c]
        if is_number(s):
            vals = s.dropna().unique()
            if len(vals) == 0:
                info = "number (all empty)"
            elif len(vals) <= 5:
                info = "number, values " + str(sorted(vals.tolist()))
            else:
                info = f"number, from {s.min():.6g} to {s.max():.6g}"
        else:
            vals = s.dropna().astype(str).unique()
            if len(vals) <= 12:
                info = "text, values " + str(sorted(vals.tolist()))
            else:
                info = f"text, {len(vals)} distinct values, for example " + str(vals[:3].tolist())
        lines.append(f'- "{c}": {info}')
    return "\n".join(lines)


# ======================================================
# Asking Gemini for a plan
# ======================================================
PLAN_INSTRUCTIONS = """Plan format (a JSON object; include only the keys you need):
{
  "table_id": <id of the table to use>,
  "operation": one of "count", "sum", "mean", "median", "min", "max", "nunique", "percent", "top", "describe", "missing", "histogram", "unsupported",
  "column": "<column the operation applies to>",
  "group_by": "<column to group by>",
  "filters": [{"column": "...", "op": "==", "value": ...}],
  "condition": [{"column": "...", "op": "==", "value": ...}],
  "sort": "desc" or "asc",
  "limit": <number of rows to return>,
  "show_columns": ["..."],
  "chart": "bar" or "none"
}

Meaning of the operations:
- count: number of rows (after filters). With group_by: rows per group.
- sum, mean, median, min, max: apply to a number column ("column"). With group_by: per group.
- nunique: number of distinct values in "column".
- percent: the share of rows (after "filters") that also satisfy "condition". With group_by: the share per group (for example the churn rate by contract type).
- top: the rows with the highest (sort "desc") or lowest (sort "asc") values of "column"; use "limit".
- describe: overview of every column (type, missing values, distinct values, min, mean, max). Use it to summarize a dataset.
- missing: how many values are missing in each column.
- histogram: distribution of a number column.
- unsupported: the question cannot be answered with these operations; add "reason".

Rules:
- Use the exact column names and values listed in the tables. A filter "op" is one of ==, !=, >, >=, <, <=, contains, in.
- For a number column, "value" must be a number. If a column holds only 0 and 1, use 1 for yes and 0 for no.
- To rank groups (for example the top 10 customers by total spend), use group_by with sum, sort and limit.
- Use "chart": "bar" when the user asks for a chart, plot or graph, or when you group the data.
- Return ONLY the JSON object, with no explanation and no markdown fences.

Examples (column names are illustrative):
Q: How many orders were cancelled?
A: {"table_id": 1, "operation": "count", "filters": [{"column": "Status", "op": "==", "value": "Cancelled"}]}
Q: Average revenue per region
A: {"table_id": 1, "operation": "mean", "column": "Revenue", "group_by": "Region", "chart": "bar"}
Q: What percent of orders were cancelled in each region?
A: {"table_id": 1, "operation": "percent", "condition": [{"column": "Status", "op": "==", "value": "Cancelled"}], "group_by": "Region", "chart": "bar"}
Q: Top 5 products by total revenue
A: {"table_id": 1, "operation": "sum", "column": "Revenue", "group_by": "Product", "sort": "desc", "limit": 5, "chart": "bar"}"""


def build_plan_prompt(question, tables, error=None, previous=None):
    descriptions = "\n\n".join(describe_table(d, df) for d, df in tables)
    prompt = (
        "You turn a question about table data into a JSON query plan. "
        "Another program runs the plan, so you never calculate anything yourself.\n\n"
        f"Tables:\n{descriptions}\n\n{PLAN_INSTRUCTIONS}\n\nQuestion: {question}"
    )
    if error:
        prompt += (
            f"\n\nYour previous plan was rejected: {error}\n"
            f"Previous plan: {previous}\nReturn a corrected JSON plan."
        )
    return prompt


def parse_plan(text):
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*", "", t)
    t = re.sub(r"\s*```$", "", t)
    start, end = t.find("{"), t.rfind("}")
    if start == -1 or end <= start:
        raise PlanError("The reply was not a JSON object.")
    try:
        plan = json.loads(t[start:end + 1])
    except json.JSONDecodeError:
        raise PlanError("The reply was not valid JSON.")
    if not isinstance(plan, dict):
        raise PlanError("The plan must be a JSON object.")
    return plan


# ======================================================
# Checking the plan
# ======================================================
def resolve_col(df, name, what="column"):
    if not isinstance(name, str) or not name.strip():
        raise PlanError(f"The {what} is missing.")
    if name in df.columns:
        return name
    low = name.strip().lower()
    for c in df.columns:
        if c.lower() == low:
            return c
    raise PlanError(f"Unknown {what} '{name}'. Available columns: {list(df.columns)}")


def as_list(value):
    return value if isinstance(value, list) else [value]


def to_number(v):
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)):
        return float(v)
    t = str(v).strip().lower().replace(",", "")
    if t in ("yes", "true"):
        return 1.0
    if t in ("no", "false"):
        return 0.0
    try:
        return float(t)
    except ValueError:
        raise PlanError(f"'{v}' is not a number")


def norm_filters(df, filters, what):
    if filters is None:
        return []
    if not isinstance(filters, list):
        raise PlanError(f"'{what}' must be a list of filters.")
    out = []
    for f in filters[:8]:
        if not isinstance(f, dict):
            raise PlanError(f"Each item in '{what}' must be an object.")
        op = f.get("op", "==")
        if op not in FILTER_OPS:
            raise PlanError(f"Unknown filter operator '{op}'.")
        out.append({
            "column": resolve_col(df, f.get("column"), "filter column"),
            "op": op,
            "value": f.get("value"),
        })
    return out


def make_mask(df, flt):
    col, op, value = flt["column"], flt["op"], flt["value"]
    s = df[col]

    if is_number(s):
        if op == "contains":
            raise PlanError(f"'contains' only works on text columns, and {col} is a number column.")
        if op == "in":
            return s.isin([to_number(v) for v in as_list(value)])
        return COMPARE[op](s, to_number(value))

    low = s.fillna("").astype(str).str.strip().str.lower()
    if op in (">", ">=", "<", "<="):
        raise PlanError(f"{col} is a text column, so '{op}' cannot be used on it.")
    if op == "in":
        return low.isin([str(v).strip().lower() for v in as_list(value)])
    target = str(value).strip().lower()
    if op == "==":
        return low == target
    if op == "!=":
        return low != target
    return low.str.contains(target, regex=False)


def combine(df, filters):
    mask = pd.Series(True, index=df.index)
    for f in filters:
        mask = mask & make_mask(df, f)
    return mask


def check_plan(plan, by_id):
    op = plan.get("operation")
    if op == "unsupported":
        raise CannotAnswer(
            str(plan.get("reason") or "That question cannot be answered with a calculation on your table.")
        )
    if op not in OPERATIONS:
        raise PlanError(f"Unknown operation '{op}'.")

    table_id = plan.get("table_id")
    if table_id is None and len(by_id) == 1:
        table_id = next(iter(by_id))
    try:
        table_id = int(table_id)
    except (TypeError, ValueError):
        raise PlanError("table_id is missing.")
    if table_id not in by_id:
        raise PlanError(f"Unknown table_id {table_id}. Available ids: {list(by_id)}")
    doc, df = by_id[table_id]

    column = plan.get("column")
    column = resolve_col(df, column) if column not in (None, "") else None
    group = plan.get("group_by")
    group = resolve_col(df, group, "group_by column") if group not in (None, "") else None

    if op in NUMBER_OPS or op in ("histogram", "top"):
        if column is None:
            raise PlanError(f"Operation '{op}' needs a column.")
        if not is_number(df[column]):
            numbers = [c for c in df.columns if is_number(df[c])][:20]
            raise PlanError(
                f"'{column}' is not a number column, so '{op}' cannot be used on it. "
                f"Number columns: {numbers}"
            )
    if op == "nunique" and column is None:
        raise PlanError("nunique needs a column.")

    condition = norm_filters(df, plan.get("condition"), "condition")
    if op == "percent" and not condition:
        raise PlanError("percent needs a non-empty 'condition'.")
    if op in ("top", "describe", "missing", "histogram"):
        group = None

    sort = plan.get("sort")
    sort = sort if sort in ("asc", "desc") else None

    limit = plan.get("limit")
    try:
        limit = max(1, min(int(limit), MAX_ROWS_SHOWN)) if limit is not None else None
    except (TypeError, ValueError):
        limit = None

    show = []
    if isinstance(plan.get("show_columns"), list):
        for c in plan["show_columns"]:
            try:
                show.append(resolve_col(df, c))
            except PlanError:
                pass

    chart = plan.get("chart")
    chart = chart.lower() if isinstance(chart, str) else None

    return {
        "doc": doc, "df": df, "op": op, "column": column, "group": group,
        "filters": norm_filters(df, plan.get("filters"), "filters"),
        "condition": condition, "sort": sort, "limit": limit, "show": show, "chart": chart,
    }


# ======================================================
# Running the plan (our own pandas code)
# ======================================================
def fmt(v):
    if v is None:
        return "n/a"
    if isinstance(v, (int, np.integer)):
        return f"{int(v):,}"
    v = float(v)
    if not np.isfinite(v):
        return "n/a"
    if v == int(v) and abs(v) < 1e15:
        return f"{int(v):,}"
    return f"{v:,.2f}"


def phrase(f):
    v = f["value"]
    if isinstance(v, list):
        v = ", ".join(str(x) for x in v)
    return f"{f['column']} {OP_WORDS[f['op']]} {v}"


def phrases(filters):
    return " and ".join(phrase(f) for f in filters)


def metric_name(op, col):
    if op == "count":
        return "count"
    if op == "percent":
        return "percent"
    if op == "nunique":
        return f"distinct {col}"
    return f"{LABEL[op]} {col}"


def op_text(op, col):
    if op == "count":
        return "count rows"
    if op in NUMBER_OPS:
        return f"{LABEL[op]} of {col}"
    if op == "nunique":
        return f"distinct values of {col}"
    if op == "percent":
        return "percentage of rows"
    if op == "top":
        return f"rows ranked by {col}"
    if op == "histogram":
        return f"distribution of {col}"
    if op == "describe":
        return "overview of the columns"
    return "missing values per column"


def default_columns(df, col):
    cols = [df.columns[0]]
    if col not in cols:
        cols.append(col)
    for c in df.columns:
        if c not in cols and len(cols) < 6:
            cols.append(c)
    return cols


def run_plan(p):
    df, doc, op, col, group = p["df"], p["doc"], p["op"], p["column"], p["group"]
    d = df[combine(df, p["filters"])]
    where = phrases(p["filters"])
    where_txt = f" where {where}" if where else ""

    calc = [f"Table: {doc.filename}"]
    if where:
        calc.append(f"Filter: {where}")
    if op == "percent":
        calc.append(f"Share of rows that match: {phrases(p['condition'])}")
    calc.append(f"Operation: {op_text(op, col)}")
    if group:
        calc.append(f"Grouped by: {group}")
    calc_text = "\n".join(calc)

    def done(text, table=None, chart=None):
        return {"text": text, "table": table, "chart": chart, "calc": calc_text}

    if len(d) == 0 and op != "count":
        if where:
            return done(f"No rows match: {where}. There is nothing to calculate.")
        return done("The table has no rows.")

    table, y, text = None, None, ""

    if op == "count":
        if group is None:
            return done(f"There are **{fmt(len(d))}** rows{where_txt}.")
        table = d.groupby(group).size().rename("count").reset_index()
        y, text = "count", f"Number of rows by {group}{where_txt}"

    elif op in NUMBER_OPS:
        y = metric_name(op, col)
        if group is None:
            value = getattr(d[col], op)()
            return done(f"The {LABEL[op]} {col} is **{fmt(value)}**{where_txt}.")
        table = d.groupby(group)[col].agg(op).rename(y).reset_index()
        text = f"The {LABEL[op]} {col} by {group}{where_txt}"

    elif op == "nunique":
        y = metric_name(op, col)
        if group is None:
            return done(f"{col} has **{fmt(d[col].nunique())}** distinct values{where_txt}.")
        table = d.groupby(group)[col].nunique().rename(y).reset_index()
        text = f"Distinct values of {col} by {group}{where_txt}"

    elif op == "percent":
        hit = combine(d, p["condition"])
        cond_txt = phrases(p["condition"])
        if group is None:
            total, k = len(d), int(hit.sum())
            pct = k / total * 100
            if where:
                return done(
                    f"Among rows where {where}, **{pct:.1f}%** match: {cond_txt} "
                    f"({fmt(k)} of {fmt(total)})."
                )
            return done(f"**{pct:.1f}%** of rows match: {cond_txt} ({fmt(k)} of {fmt(total)}).")
        g = hit.groupby(d[group]).agg(["sum", "count"])
        table = pd.DataFrame({
            group: g.index,
            "percent": (g["sum"] / g["count"] * 100).round(1).values,
            "matching": g["sum"].astype(int).values,
            "total": g["count"].astype(int).values,
        })
        y = "percent"
        text = f"Share of rows that match {cond_txt}, by {group}{where_txt}"

    elif op == "top":
        direction = p["sort"] or "desc"
        limit = p["limit"] or 10
        t = d.sort_values(col, ascending=(direction == "asc"), na_position="last").head(limit)
        cols = list(dict.fromkeys(p["show"] or default_columns(df, col)))
        if col not in cols:
            cols.append(col)
        table, y = t[cols], col
        word = "lowest" if direction == "asc" else "highest"
        text = f"Top {len(t)} rows by {col} ({word} first){where_txt}"

    elif op == "describe":
        cols = [col] if col else list(d.columns)
        rows = []
        for c in cols:
            s = d[c]
            if is_number(s):
                rows.append([c, "number", int(s.isna().sum()), int(s.nunique()),
                             s.min(), s.mean(), s.max()])
            else:
                rows.append([c, "text", int(s.isna().sum()), int(s.nunique()), None, None, None])
        table = pd.DataFrame(
            rows, columns=["column", "type", "missing", "distinct", "min", "mean", "max"]
        )
        if col:
            text = f"Overview of {col}{where_txt}"
        else:
            text = f"This table{where_txt} has **{fmt(len(d))}** rows and **{len(d.columns)}** columns"

    elif op == "missing":
        counts = d.isna().sum()
        t = pd.DataFrame({
            "column": counts.index,
            "missing": counts.values,
            "percent": (counts.values / len(d) * 100).round(1),
        })
        t = t[t["missing"] > 0].sort_values("missing", ascending=False)
        if t.empty:
            return done(f"No missing values found{where_txt}.")
        table, y = t, "missing"
        text = f"**{fmt(int(t['missing'].sum()))}** missing value(s) in {len(t)} column(s){where_txt}"

    elif op == "histogram":
        values = d[col].dropna()
        if values.empty:
            return done(f"There are no values in {col}{where_txt}.")
        counts, edges = np.histogram(values, bins=10)
        labels = [f"{edges[i]:.4g} to {edges[i + 1]:.4g}" for i in range(len(counts))]
        table = pd.DataFrame({"range": labels, "count": counts})
        y, text = "count", f"Distribution of {col}{where_txt}"

    # Grouped tables: sort and limit
    note = ""
    if group is not None and table is not None:
        total_groups = len(table)
        if p["sort"]:
            table = table.sort_values(y, ascending=(p["sort"] == "asc"))
        table = table.head(p["limit"] or MAX_ROWS_SHOWN)
        if total_groups > len(table):
            note = f" (showing {len(table)} of {total_groups} groups)"

    chart = None
    wants = (
        p["chart"] == "bar"
        or (group is not None and p["chart"] != "none")
        or op == "histogram"
    )
    if wants and table is not None and y in table.columns and 0 < len(table) <= 60:
        chart = {"type": "bar", "x": str(table.columns[0]), "y": y}

    return done(f"{text}{note}:", table, chart)


# ======================================================
# Turning results into JSON for the screen
# ======================================================
def py(v):
    if v is None:
        return None
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        return round(f, 4) if np.isfinite(f) else None
    if isinstance(v, (bool, int, str)):
        return v
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    return str(v)


def table_payload(t):
    if t is None:
        return None
    shown = t.head(MAX_ROWS_SHOWN)
    rows = [[py(v) for v in r] for r in shown.itertuples(index=False, name=None)]
    return {
        "columns": [str(c) for c in shown.columns],
        "rows": rows,
        "truncated": len(t) > MAX_ROWS_SHOWN,
        "total_rows": len(t),
    }


# ======================================================
# The whole flow: question -> plan -> check -> run
# ======================================================
def answer_from_tables(question, tables):
    """tables: list of (document, DataFrame). Returns answer, data and source."""
    by_id = {d.id: (d, df) for d, df in tables}
    error, previous = None, None

    for _ in range(2):                                   # first try + one corrected try
        raw = generate(
            build_plan_prompt(question, tables, error, previous),
            rounds=1, max_seconds=45,
        )
        try:
            p = check_plan(parse_plan(raw), by_id)
            out = run_plan(p)
        except (CannotAnswer, GeminiError):
            raise
        except PlanError as e:
            error, previous = str(e), raw
            continue
        except Exception as e:
            error, previous = f"The calculation failed ({type(e).__name__}).", raw
            continue

        data = table_payload(out["table"])
        if data is not None:
            data["chart"] = out["chart"]
            data["calc"] = out["calc"]

        doc = p["doc"]
        return {
            "answer": out["text"],
            "data": data,
            "source": {
                "n": 1, "document_id": doc.id, "filename": doc.filename,
                "page": 0, "snippet": out["calc"], "kind": "table",
            },
        }

    raise CannotAnswer(
        "I couldn't turn that into a calculation on your table. Try rephrasing, "
        "for example: \"How many rows have Status equal to Active?\""
    )