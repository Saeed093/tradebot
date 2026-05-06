import { useMemo } from "react";
import { Activity, TrendingUp, TrendingDown } from "lucide-react";
import type {
  MarketWrapPayload,
  ResearchReport,
} from "../../api/market";

interface Props {
  reports: ResearchReport[];
}

function pickWrap(reports: ResearchReport[]): MarketWrapPayload | null {
  for (const r of reports) {
    if (r.report_type === "market_wrap" && r.payload) {
      const mw = (r.payload as Record<string, unknown>)["market_wrap"];
      if (mw) return mw as MarketWrapPayload;
    }
  }
  return null;
}

function fmtPct(n?: number | null) {
  if (n == null) return "—";
  return `${n >= 0 ? "+" : ""}${n.toFixed(2)}%`;
}

function pctTone(n?: number | null) {
  if (n == null) return "text-gray-500";
  if (n > 0) return "text-emerald-400";
  if (n < 0) return "text-rose-400";
  return "text-gray-300";
}

function fmtNum(n?: number | null, digits = 0) {
  if (n == null) return "—";
  return n.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export default function MarketWrapPanel({ reports }: Props) {
  const wrap = useMemo(() => pickWrap(reports), [reports]);

  if (!wrap) {
    return (
      <div className="card text-sm text-gray-500">
        <h3 className="font-semibold flex items-center gap-2 mb-1">
          <Activity size={16} className="text-cyan-400" /> Market Wrap
        </h3>
        Upload today's KTrade Market Wrap (PDF) to surface index closes, top
        point movers, top traded names and sector contribution here.
      </div>
    );
  }

  return (
    <div className="card space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold flex items-center gap-2">
          <Activity size={16} className="text-cyan-400" /> Market Wrap
        </h3>
        {wrap.report_date && (
          <span className="text-[11px] text-gray-500">
            {new Date(wrap.report_date).toLocaleDateString()}
          </span>
        )}
      </div>

      {/* Indices */}
      {wrap.indices?.length > 0 && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
          {wrap.indices.map((i) => (
            <div
              key={i.name}
              className="rounded border border-surface-700 bg-surface-800/40 p-2"
            >
              <div className="text-[11px] text-gray-500">{i.name}</div>
              <div className="text-sm font-medium text-gray-100 tabular-nums">
                {fmtNum(i.close)}
              </div>
              <div className={`text-[11px] tabular-nums ${pctTone(i.change_pct)}`}>
                {i.change_abs != null
                  ? `${i.change_abs >= 0 ? "+" : ""}${fmtNum(i.change_abs, 1)}`
                  : "—"}{" "}
                ({fmtPct(i.change_pct)})
              </div>
              <div className="text-[10px] text-gray-500 tabular-nums">
                Vol {fmtNum(i.volume_mn, 1)} mn · Val {fmtNum(i.value_pkr_mn)} mn
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Bullets */}
      {wrap.bullets?.length > 0 && (
        <div className="rounded-lg border border-surface-700 bg-surface-800/40 p-3 text-xs leading-relaxed text-gray-300 space-y-2">
          <div className="text-[11px] uppercase tracking-wider text-gray-500">
            Session Recap
          </div>
          {wrap.bullets.map((b, idx) => (
            <p key={idx} className="text-[11px]">
              {b}
            </p>
          ))}
        </div>
      )}

      {/* Movers grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <MoverList
          title="Top KSE-100 Gainers"
          rows={wrap.top_index_gainers}
          positive
          unit="pts"
        />
        <MoverList
          title="Top KSE-100 Losers"
          rows={wrap.top_index_losers}
          positive={false}
          unit="pts"
        />
        <TradedList title="Most Traded (KSE-ALL)" rows={wrap.top_traded} />
      </div>

      {/* Sector contribution */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <SectorContribList
          title="Sector Index Points (KSE-100)"
          rows={wrap.sector_index_points}
          unit="pts"
          getter={(r) => r.points}
        />
        <SectorContribList
          title="Top Traded Sector (KSE-ALL)"
          rows={wrap.sector_traded_volume}
          unit="mn"
          getter={(r) => r.volume_mn}
        />
      </div>
    </div>
  );
}

function MoverList({
  title,
  rows,
  positive,
  unit,
}: {
  title: string;
  rows: { name: string; index_points: number | null; change_pct: number | null }[];
  positive: boolean;
  unit: string;
}) {
  const Icon = positive ? TrendingUp : TrendingDown;
  const tone = positive ? "text-emerald-400" : "text-rose-400";
  return (
    <div className="rounded-lg border border-surface-700 bg-surface-800/40 p-3">
      <div className="flex items-center gap-1 mb-2 text-xs text-gray-300">
        <Icon size={12} className={tone} /> {title}
      </div>
      <ul className="space-y-1 text-[11px]">
        {rows.slice(0, 5).map((r) => (
          <li key={r.name} className="flex justify-between gap-2 tabular-nums">
            <span className="text-gray-300 truncate">{r.name}</span>
            <span className="text-gray-100">
              {r.index_points != null
                ? `${r.index_points >= 0 ? "+" : ""}${r.index_points.toFixed(1)} ${unit}`
                : "—"}
            </span>
            <span className={pctTone(r.change_pct)}>{fmtPct(r.change_pct)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function TradedList({
  title,
  rows,
}: {
  title: string;
  rows: { name: string; volume_mn: number | null; change_pct: number | null }[];
}) {
  return (
    <div className="rounded-lg border border-surface-700 bg-surface-800/40 p-3">
      <div className="text-xs text-gray-300 mb-2">{title}</div>
      <ul className="space-y-1 text-[11px]">
        {rows.slice(0, 5).map((r) => (
          <li key={r.name} className="flex justify-between gap-2 tabular-nums">
            <span className="text-gray-300 truncate">{r.name}</span>
            <span className="text-gray-100">
              {r.volume_mn != null ? `${r.volume_mn.toFixed(1)} mn` : "—"}
            </span>
            <span className={pctTone(r.change_pct)}>{fmtPct(r.change_pct)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function SectorContribList<T extends { sector: string }>({
  title,
  rows,
  unit,
  getter,
}: {
  title: string;
  rows: T[];
  unit: string;
  getter: (r: T) => number | null | undefined;
}) {
  const max = Math.max(1, ...rows.map((r) => Math.abs(getter(r) ?? 0)));
  return (
    <div className="rounded-lg border border-surface-700 bg-surface-800/40 p-3">
      <div className="text-xs text-gray-300 mb-2">{title}</div>
      <ul className="space-y-1 text-[11px]">
        {rows.map((r) => {
          const v = getter(r) ?? 0;
          const pct = (Math.abs(v) / max) * 100;
          return (
            <li key={r.sector} className="space-y-0.5">
              <div className="flex justify-between tabular-nums">
                <span className="text-gray-300">{r.sector}</span>
                <span className="text-gray-100">
                  {v.toFixed(0)} {unit}
                </span>
              </div>
              <div className="h-1 rounded bg-surface-700 overflow-hidden">
                <div
                  className={`h-full ${
                    v >= 0 ? "bg-emerald-500/50" : "bg-rose-500/50"
                  }`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
