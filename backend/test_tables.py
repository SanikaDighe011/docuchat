import models
from database import SessionLocal
from table_engine import CannotAnswer, PlanError, check_plan, load_table, run_plan

db = SessionLocal()
doc = (
    db.query(models.Document)
    .filter(models.Document.file_type.in_(["csv", "xls", "xlsx"]),
            models.Document.status == "completed")
    .first()
)
if doc is None:
    print("No completed table document found. Upload your CSV first.")
    raise SystemExit

df = load_table(doc.user_id, doc)
by_id = {doc.id: (doc, df)}
print(f"Using: {doc.filename} (id={doc.id}), {len(df)} rows, {df.shape[1]} columns\n")


def run(title, plan):
    print("==", title)
    try:
        out = run_plan(check_plan(plan, by_id))
    except (PlanError, CannotAnswer) as e:
        print("  REJECTED:", e, "\n")
        return
    print(" ", out["text"])
    if out["table"] is not None:
        print(out["table"].head(8).to_string(index=False))
    print()


T = doc.id
run("Overview of the table", {"table_id": T, "operation": "describe"})
run("Missing values", {"table_id": T, "operation": "missing"})

telco = {"Churn", "Contract", "MonthlyCharges", "SeniorCitizen", "TotalCharges", "tenure"} <= set(df.columns)
if telco:
    yes = [{"column": "Churn", "op": "==", "value": "Yes"}]
    run("Customers who churned", {"table_id": T, "operation": "count", "filters": yes})
    print("   pandas says:", int((df["Churn"] == "Yes").sum()), "\n")

    run("Overall churn percentage", {"table_id": T, "operation": "percent", "condition": yes})
    print("   pandas says:", round((df["Churn"] == "Yes").mean() * 100, 1), "%\n")

    run("Churn rate by contract", {"table_id": T, "operation": "percent", "condition": yes, "group_by": "Contract"})
    print("   pandas says:\n", (df["Churn"].eq("Yes").groupby(df["Contract"]).mean() * 100).round(1).to_string(), "\n")

    run("Average monthly charges by contract",
        {"table_id": T, "operation": "mean", "column": "MonthlyCharges", "group_by": "Contract"})
    print("   pandas says:\n", df.groupby("Contract")["MonthlyCharges"].mean().round(2).to_string(), "\n")

    run("Churn rate among senior citizens",
        {"table_id": T, "operation": "percent", "condition": yes,
         "filters": [{"column": "SeniorCitizen", "op": "==", "value": 1}]})
    sc = df[df["SeniorCitizen"] == 1]
    print("   pandas says:", round(sc["Churn"].eq("Yes").mean() * 100, 1), "% of", len(sc), "\n")

    run("Top 5 customers by total charges",
        {"table_id": T, "operation": "top", "column": "TotalCharges", "limit": 5})
    run("Distribution of tenure", {"table_id": T, "operation": "histogram", "column": "tenure"})
else:
    print("(This is not the Telco file, so only the generic checks ran.)\n")

print("---- Safety checks: these plans must be REJECTED ----\n")
first = df.columns[0]
run("Unknown column", {"table_id": T, "operation": "sum", "column": "NoSuchColumn"})
run("Unknown operation", {"table_id": T, "operation": "delete_everything"})
run("Unknown filter operator",
    {"table_id": T, "operation": "count", "filters": [{"column": first, "op": "__import__", "value": 1}]})
run("Sum of a text column", {"table_id": T, "operation": "sum", "column": first})