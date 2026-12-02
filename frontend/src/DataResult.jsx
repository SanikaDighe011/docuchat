import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

function cell(v) {
  if (v === null || v === undefined) return "";
  if (typeof v === "number") return v.toLocaleString(undefined, { maximumFractionDigits: 4 });
  return String(v);
}

export default function DataResult({ data }) {
  const { columns, rows, chart, truncated, total_rows } = data;
  const objects = rows.map((r) => Object.fromEntries(columns.map((c, i) => [c, r[i]])));
  const showChart =
    chart && columns.includes(chart.x) && columns.includes(chart.y) && objects.length > 0;

  return (
    <div className="data-result">
      {showChart && (
        <div className="chart-box">
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={objects} margin={{ top: 8, right: 8, left: 0, bottom: 28 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis
                dataKey={chart.x}
                interval={0}
                angle={-20}
                textAnchor="end"
                height={50}
                tick={{ fontSize: 11 }}
              />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey={chart.y} fill="#4f46e5" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <div className="data-table-wrap">
        <table className="data-table">
          <thead>
            <tr>
              {columns.map((c) => (
                <th key={c}>{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>
                {r.map((v, j) => (
                  <td key={j}>{cell(v)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {truncated && (
        <small className="muted">Showing the first {rows.length} of {total_rows} rows.</small>
      )}
    </div>
  );
}