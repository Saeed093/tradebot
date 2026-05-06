import type { IndexSnapshot } from "../../api/market";

interface Props {
  sectorIndices: IndexSnapshot[];
}

const SECTOR_LABELS: Record<string, string> = {
  BKTI: "Banks",
  OGTI: "Oil & Gas",
  KMI30: "Islamic 30",
  KSE30: "Top 30",
  ALLSHR: "All Share",
  KMIALLSHR: "Islamic All",
  PSXDIV20: "Dividend 20",
  UPP9: "UPP9",
  NITPGI: "NITPGI",
  NBPPGI: "NBPPGI",
  MZNPI: "MZNPI",
  JSMFI: "JSMFI",
  ACI: "ACI",
  JSGBKTI: "JSG BKTI",
  MII30: "Meezan 30",
};

function tone(pct: number | null) {
  const v = pct ?? 0;
  if (v >= 1) return "bg-emerald-500/20 text-emerald-300 border-emerald-500/30";
  if (v > 0) return "bg-emerald-500/10 text-emerald-300 border-emerald-500/20";
  if (v <= -1) return "bg-rose-500/20 text-rose-300 border-rose-500/30";
  if (v < 0) return "bg-rose-500/10 text-rose-300 border-rose-500/20";
  return "bg-surface-700 text-gray-400 border-surface-600";
}

export default function SectorHeatmap({ sectorIndices }: Props) {
  if (!sectorIndices.length) {
    return <div className="card text-sm text-gray-500">No sector indices yet — run an ingest.</div>;
  }
  return (
    <div className="card">
      <h3 className="font-semibold mb-3">Sector / Sub-index Heat-map</h3>
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-2">
        {sectorIndices.map((s) => (
          <div key={s.symbol} className={`rounded-lg p-3 border ${tone(s.change_pct)}`}>
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium opacity-90">{SECTOR_LABELS[s.symbol] ?? s.symbol}</span>
              <span className="text-xs">{s.change_pct !== null ? `${s.change_pct >= 0 ? "+" : ""}${s.change_pct.toFixed(2)}%` : "—"}</span>
            </div>
            <div className="mt-1 text-sm font-semibold">{s.last !== null ? s.last.toLocaleString() : "—"}</div>
          </div>
        ))}
      </div>
    </div>
  );
}
