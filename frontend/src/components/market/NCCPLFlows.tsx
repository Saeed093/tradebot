import type { NccplFlow } from "../../api/market";

interface Props {
  flows: NccplFlow[];
}

function fmt(n: number | null) {
  if (n === null || n === undefined) return "—";
  const sign = n > 0 ? "+" : "";
  return `${sign}${n.toLocaleString(undefined, { maximumFractionDigits: 1 })}`;
}

export default function NCCPLFlows({ flows }: Props) {
  if (!flows.length) {
    return (
      <div className="card text-sm text-gray-500">
        NCCPL flows will populate after a full ingest run. (Source: nccpl.com.pk/market-information)
      </div>
    );
  }
  // Group by date
  const byDate: Record<string, NccplFlow[]> = {};
  for (const f of flows) {
    const d = f.flow_date.slice(0, 10);
    (byDate[d] ??= []).push(f);
  }
  const dates = Object.keys(byDate).sort().reverse().slice(0, 3);
  return (
    <div className="card">
      <h3 className="font-semibold mb-3">NCCPL Net Flows (Mn PKR)</h3>
      <div className="space-y-4">
        {dates.map((d) => {
          const rows = byDate[d];
          const fipiNet = rows
            .filter((r) => r.investor_type.startsWith("FIPI"))
            .reduce((s, r) => s + (r.net ?? 0), 0);
          const lipiNet = rows
            .filter((r) => r.investor_type.startsWith("LIPI"))
            .reduce((s, r) => s + (r.net ?? 0), 0);
          return (
            <div key={d}>
              <div className="flex items-center justify-between text-xs text-gray-500 mb-1">
                <span>{d}</span>
                <div className="flex gap-3">
                  <span className={fipiNet >= 0 ? "text-emerald-400" : "text-rose-400"}>
                    FIPI net {fmt(fipiNet)}
                  </span>
                  <span className={lipiNet >= 0 ? "text-emerald-400" : "text-rose-400"}>
                    LIPI net {fmt(lipiNet)}
                  </span>
                </div>
              </div>
              <table className="w-full text-xs">
                <thead className="text-gray-500">
                  <tr className="border-b border-surface-600">
                    <th className="text-left py-1 font-normal">Investor</th>
                    <th className="text-right py-1 font-normal">Buy</th>
                    <th className="text-right py-1 font-normal">Sell</th>
                    <th className="text-right py-1 font-normal">Net</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.id} className="border-b border-surface-700">
                      <td className="py-1 text-gray-300">{r.investor_type}</td>
                      <td className="py-1 text-right">{fmt(r.gross_buy)}</td>
                      <td className="py-1 text-right">{fmt(r.gross_sell)}</td>
                      <td className={`py-1 text-right ${(r.net ?? 0) >= 0 ? "text-emerald-400" : "text-rose-400"}`}>
                        {fmt(r.net)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        })}
      </div>
    </div>
  );
}
