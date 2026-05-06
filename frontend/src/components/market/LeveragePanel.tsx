import { useMemo } from "react";
import { Layers, AlertTriangle } from "lucide-react";
import type { LeverageBucketSummary } from "../../api/market";

interface Props {
  buckets: LeverageBucketSummary[];
}

const BUCKET_LABELS: Record<string, { title: string; sub: string }> = {
  TOTAL: { title: "Total System Leverage", sub: "All products combined" },
  MTS: { title: "MTS", sub: "Margin Trading System (cash-margin)" },
  MFS: { title: "MFS", sub: "Margin Financing System" },
  DFC: { title: "DFC", sub: "Deliverable Futures Contracts" },
};

const RISKY_NAMES = new Set([
  "KEL",
  "BOP",
  "NBP",
  "CNERGY",
  "WTL",
  "TPLRF1",
  "TPLP",
  "PAEL",
  "PACE",
  "FLYNG",
]);

function fmtMn(n: number | null | undefined, suffix = "M") {
  if (n == null) return "—";
  if (n >= 1000) return `${(n / 1000).toFixed(1)}B`;
  return `${n.toFixed(1)}${suffix}`;
}

export default function LeveragePanel({ buckets }: Props) {
  const total = useMemo(() => buckets.find((b) => b.bucket === "TOTAL"), [buckets]);
  const totalBn = total?.total_value_mn ? total.total_value_mn / 1000 : null;
  const riskySymbolsInTop = useMemo(() => {
    if (!total) return 0;
    return total.top_by_value
      .slice(0, 5)
      .filter((s) => RISKY_NAMES.has(s.symbol))
      .length;
  }, [total]);

  const heatLabel = (() => {
    if (totalBn == null) return null;
    if (totalBn >= 130)
      return { tone: "red", text: "Heavy froth — margin shake-out risk" };
    if (totalBn >= 100)
      return { tone: "amber", text: "Elevated leverage — be selective" };
    if (totalBn <= 60)
      return { tone: "green", text: "Light positioning — room to add" };
    return { tone: "green", text: "Healthy leverage" };
  })();

  if (!buckets.length) {
    return (
      <div className="card text-sm text-gray-500">
        <h3 className="font-semibold flex items-center gap-2 mb-1">
          <Layers size={16} className="text-orange-400" /> Leverage Footprint
        </h3>
        Upload today's KTrade Leverage Report (PDF) to surface system positioning here.
      </div>
    );
  }

  const toneClass = (tone?: string) =>
    tone === "red"
      ? "text-rose-400 bg-rose-500/10 border-rose-500/30"
      : tone === "amber"
      ? "text-amber-300 bg-amber-500/10 border-amber-500/30"
      : "text-emerald-300 bg-emerald-500/10 border-emerald-500/30";

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-semibold flex items-center gap-2">
          <Layers size={16} className="text-orange-400" /> Leverage Footprint
        </h3>
        {heatLabel && (
          <span className={`text-[11px] px-2 py-0.5 rounded border ${toneClass(heatLabel.tone)}`}>
            {heatLabel.text}
          </span>
        )}
      </div>

      {totalBn != null && (
        <div className="grid grid-cols-3 gap-2 mb-3 text-xs">
          <div className="rounded border border-surface-700 bg-surface-800/40 p-2">
            <div className="text-gray-500 text-[11px]">Total Leverage</div>
            <div className="text-lg text-gray-100 font-semibold">
              Rs {totalBn.toFixed(1)}B
            </div>
          </div>
          <div className="rounded border border-surface-700 bg-surface-800/40 p-2">
            <div className="text-gray-500 text-[11px]">Total Volume</div>
            <div className="text-lg text-gray-100 font-semibold">
              {fmtMn(total?.total_volume_mn ?? null)}
            </div>
          </div>
          <div className="rounded border border-surface-700 bg-surface-800/40 p-2">
            <div className="text-gray-500 text-[11px]">Risky names in top-5</div>
            <div className="text-lg text-gray-100 font-semibold flex items-center gap-1">
              {riskySymbolsInTop}/5
              {riskySymbolsInTop >= 3 && <AlertTriangle size={14} className="text-amber-400" />}
            </div>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {buckets.map((b) => {
          const meta = BUCKET_LABELS[b.bucket] ?? { title: b.bucket, sub: "" };
          return (
            <div key={b.bucket} className="rounded-lg border border-surface-700 bg-surface-800/40 p-3">
              <div className="flex items-baseline justify-between mb-2">
                <div>
                  <div className="text-sm font-semibold text-gray-100">{meta.title}</div>
                  <div className="text-[11px] text-gray-500">{meta.sub}</div>
                </div>
                {b.total_value_mn && (
                  <div className="text-xs text-gray-300 text-right">
                    <div>Rs {(b.total_value_mn / 1000).toFixed(1)}B</div>
                    <div className="text-[10px] text-gray-500">value</div>
                  </div>
                )}
              </div>
              <div className="grid grid-cols-2 gap-2 text-[11px]">
                <div>
                  <div className="text-gray-500 mb-1">Top by Value</div>
                  <ul className="space-y-0.5">
                    {b.top_by_value.slice(0, 5).map((s) => (
                      <li
                        key={`val-${b.bucket}-${s.id}`}
                        className={`flex justify-between ${
                          RISKY_NAMES.has(s.symbol) ? "text-amber-300" : "text-gray-300"
                        }`}
                      >
                        <span>{s.symbol}</span>
                        <span>{fmtMn(s.value_pkr_mn)}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <div className="text-gray-500 mb-1">Top by Volume</div>
                  <ul className="space-y-0.5">
                    {b.top_by_volume.slice(0, 5).map((s) => (
                      <li
                        key={`vol-${b.bucket}-${s.id}`}
                        className={`flex justify-between ${
                          RISKY_NAMES.has(s.symbol) ? "text-amber-300" : "text-gray-300"
                        }`}
                      >
                        <span>{s.symbol}</span>
                        <span>{fmtMn(s.volume_mn)}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      <p className="text-[11px] text-gray-500 mt-3 leading-snug">
        Reading: high concentration on penny names (KEL, BOP, NBP, CNERGY) signals retail froth →
        margin-call risk. Concentration on quality names (OGDC, PPL, MCB, UBL) signals institutional
        positioning → constructive bias.
      </p>
    </div>
  );
}
