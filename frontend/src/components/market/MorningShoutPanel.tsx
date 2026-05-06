import { useMemo } from "react";
import { Sun, TrendingUp, TrendingDown } from "lucide-react";
import type { ResearchReport } from "../../api/market";

interface Props {
  reports: ResearchReport[];
}

type CompanyMove = {
  name: string;
  change_pct?: number | null;
  last_close?: number | null;
  volume_mn?: number | null;
  value_pkr_mn?: number | null;
};

type SectorMove = {
  sector: string;
  last_pct?: number | null;
  mtd_pct?: number | null;
  cytd_pct?: number | null;
  index_level?: number | null;
};

type CommodityRow = {
  name: string;
  last?: number | null;
  last_pct?: number | null;
  mtd_pct?: number | null;
  cytd_pct?: number | null;
};

type MorningShoutPayload = {
  report_date?: string | null;
  kse100?: Record<string, number>;
  top_sectors?: SectorMove[];
  bottom_sectors?: SectorMove[];
  top_gainers?: CompanyMove[];
  top_losers?: CompanyMove[];
  volume_leaders?: CompanyMove[];
  value_leaders?: CompanyMove[];
  intl_markets?: CommodityRow[];
  regional_markets?: CommodityRow[];
  commodities?: CommodityRow[];
  currencies?: CommodityRow[];
  interest_rates?: CommodityRow[];
  news_items?: { headline: string }[];
  market_view?: string;
};

function pickShout(reports: ResearchReport[]): MorningShoutPayload | null {
  for (const r of reports) {
    if (r.report_type === "morning_shout" && r.payload) {
      const ms = (r.payload as Record<string, unknown>)["morning_shout"];
      if (ms) return ms as MorningShoutPayload;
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

export default function MorningShoutPanel({ reports }: Props) {
  const shout = useMemo(() => pickShout(reports), [reports]);

  if (!shout) {
    return (
      <div className="card text-sm text-gray-500">
        <h3 className="font-semibold flex items-center gap-2 mb-1">
          <Sun size={16} className="text-yellow-400" /> Morning Shout
        </h3>
        Upload today's KASB Morning Shout (PDF) to surface sector winners, top movers and the
        market-view paragraph here.
      </div>
    );
  }

  const k = shout.kse100 ?? {};

  return (
    <div className="card space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold flex items-center gap-2">
          <Sun size={16} className="text-yellow-400" /> Morning Shout
        </h3>
        {shout.report_date && (
          <span className="text-[11px] text-gray-500">
            {new Date(shout.report_date).toLocaleDateString()}
          </span>
        )}
      </div>

      {/* KSE-100 metrics */}
      {k.index_level && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
          <Stat title="KSE-100" value={k.index_level?.toLocaleString()} pct={k.index_last_pct} />
          <Stat title="Volume (mn)" value={k.volume_mn?.toFixed(1)} pct={k.volume_last_pct} />
          <Stat title="Value (PKR bn)" value={k.value_pkr_bn?.toFixed(1)} pct={k.value_last_pct} />
          <Stat title="MCap (PKR tn)" value={k.market_cap_pkr_tn?.toFixed(1)} pct={k.market_cap_last_pct} />
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <SectorList title="Top Sectors" rows={shout.top_sectors ?? []} positive />
        <SectorList title="Laggard Sectors" rows={shout.bottom_sectors ?? []} positive={false} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <CompanyList title="Top Gainers" rows={shout.top_gainers ?? []} positive />
        <CompanyList title="Top Losers" rows={shout.top_losers ?? []} positive={false} />
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <CommodityList title="Commodities" rows={(shout.commodities ?? []).slice(0, 8)} />
        <CommodityList title="Currencies / Rates" rows={[
          ...(shout.currencies ?? []).map((c) => ({ ...c, name: `FX ${c.name}` })),
          ...(shout.interest_rates ?? []).map((c) => ({ ...c, name: `Rate ${c.name}` })),
        ].slice(0, 10)} />
      </div>

      {shout.market_view && (
        <div className="rounded-lg border border-surface-700 bg-surface-800/40 p-3 text-xs leading-relaxed text-gray-300 whitespace-pre-line">
          <div className="text-[11px] uppercase tracking-wider text-gray-500 mb-1">
            View from Sales Desk
          </div>
          {shout.market_view}
        </div>
      )}
    </div>
  );
}

function Stat({ title, value, pct }: { title: string; value?: string; pct?: number | null }) {
  return (
    <div className="rounded border border-surface-700 bg-surface-800/40 p-2">
      <div className="text-[11px] text-gray-500">{title}</div>
      <div className="text-sm text-gray-100 font-medium">{value ?? "—"}</div>
      <div className={`text-[11px] ${pctTone(pct)}`}>{fmtPct(pct)} DoD</div>
    </div>
  );
}

function SectorList({ title, rows, positive }: { title: string; rows: SectorMove[]; positive: boolean }) {
  const Icon = positive ? TrendingUp : TrendingDown;
  const tone = positive ? "text-emerald-400" : "text-rose-400";
  return (
    <div className="rounded-lg border border-surface-700 bg-surface-800/40 p-3">
      <div className="flex items-center gap-1 mb-2 text-xs text-gray-300">
        <Icon size={12} className={tone} /> {title}
      </div>
      <ul className="space-y-1 text-[11px]">
        {rows.slice(0, 5).map((r) => (
          <li key={r.sector} className="flex justify-between">
            <span className="text-gray-300 truncate">{r.sector}</span>
            <span className={pctTone(r.last_pct)}>{fmtPct(r.last_pct)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function CompanyList({ title, rows, positive }: { title: string; rows: CompanyMove[]; positive: boolean }) {
  const Icon = positive ? TrendingUp : TrendingDown;
  const tone = positive ? "text-emerald-400" : "text-rose-400";
  return (
    <div className="rounded-lg border border-surface-700 bg-surface-800/40 p-3">
      <div className="flex items-center gap-1 mb-2 text-xs text-gray-300">
        <Icon size={12} className={tone} /> {title}
      </div>
      <ul className="space-y-1 text-[11px]">
        {rows.slice(0, 5).map((r) => (
          <li key={r.name} className="flex justify-between gap-2">
            <span className="text-gray-300 truncate" title={r.name}>{r.name}</span>
            <span className={pctTone(r.change_pct)}>{fmtPct(r.change_pct)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function CommodityList({ title, rows }: { title: string; rows: CommodityRow[] }) {
  return (
    <div className="rounded-lg border border-surface-700 bg-surface-800/40 p-3">
      <div className="text-xs text-gray-300 mb-2">{title}</div>
      <ul className="space-y-1 text-[11px]">
        {rows.map((r) => (
          <li key={r.name} className="flex justify-between gap-2">
            <span className="text-gray-300 truncate" title={r.name}>{r.name}</span>
            <span className="text-gray-100 tabular-nums">{r.last?.toLocaleString() ?? "—"}</span>
            <span className={`tabular-nums ${pctTone(r.last_pct)}`}>{fmtPct(r.last_pct)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
