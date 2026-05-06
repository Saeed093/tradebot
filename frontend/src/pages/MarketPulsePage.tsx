import { useMemo } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw, Activity } from "lucide-react";
import { getSnapshot, triggerIngest, type Quote } from "../api/market";
import IndexCard from "../components/market/IndexCard";
import SectorHeatmap from "../components/market/SectorHeatmap";
import NewsFlow from "../components/market/NewsFlow";
import FootprintChecklist from "../components/market/FootprintChecklist";
import NCCPLFlows from "../components/market/NCCPLFlows";
import PortfolioPanel from "../components/market/PortfolioPanel";
import ResearchUpload from "../components/market/ResearchUpload";
import LeveragePanel from "../components/market/LeveragePanel";
import MorningShoutPanel from "../components/market/MorningShoutPanel";
import MarketWrapPanel from "../components/market/MarketWrapPanel";
import CorporateBriefingPanel from "../components/market/CorporateBriefingPanel";
import ReferenceLinks from "../components/market/ReferenceLinks";
import MarketBriefPanel from "../components/market/MarketBriefPanel";

const GLOBAL_UNITS: Record<string, string> = {
  BRENT: "USD/bbl",
  WTI: "USD/bbl",
  GOLD: "USD/oz",
  SILVER: "USD/oz",
  USDPKR: "PKR",
  BTC: "USD",
  ETH: "USD",
  SOL: "USD",
  BNB: "USD",
  US10Y: "%",
};

function pctChange(q: Quote): number {
  if (!q.ldcp || !q.current || q.ldcp === 0) return 0;
  return ((q.current - q.ldcp) / q.ldcp) * 100;
}

export default function MarketPulsePage() {
  const qc = useQueryClient();
  const snapshotQuery = useQuery({
    queryKey: ["market-snapshot"],
    queryFn: () => getSnapshot().then((r) => r.data),
    refetchInterval: 5 * 60 * 1000,
  });

  const ingestMutation = useMutation({
    mutationFn: (mode: "full" | "psx_only") => triggerIngest(mode).then((r) => r.data),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["market-snapshot"] });
      qc.invalidateQueries({ queryKey: ["market-brief"] });
    },
  });

  const data = snapshotQuery.data;

  const kse = useMemo(() => data?.psx_indices.find((i) => i.symbol === "KSE100"), [data]);
  const allshr = useMemo(() => data?.psx_indices.find((i) => i.symbol === "ALLSHR"), [data]);
  const kse30 = useMemo(() => data?.psx_indices.find((i) => i.symbol === "KSE30"), [data]);
  const kmi30 = useMemo(() => data?.psx_indices.find((i) => i.symbol === "KMI30"), [data]);

  const lastIngestErrors = ingestMutation.data?.errors ?? [];

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between">
        <div>
          <h2 className="text-2xl font-bold flex items-center gap-2">
            <Activity size={22} className="text-blue-400" />
            Market Pulse
          </h2>
          <p className="text-gray-500 mt-1 text-sm">
            PSX live indices, NCCPL flows, news flow, global feeds, brokerage research and the
            8-point footprint checklist.
          </p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <div className="flex gap-2">
            <button
              className="btn-secondary text-sm flex items-center gap-1"
              onClick={() => ingestMutation.mutate("psx_only")}
              disabled={ingestMutation.isPending}
            >
              <RefreshCw size={14} /> PSX only
            </button>
            <button
              className="btn-primary text-sm flex items-center gap-1"
              onClick={() => ingestMutation.mutate("full")}
              disabled={ingestMutation.isPending}
            >
              <RefreshCw size={14} /> Full ingest
            </button>
          </div>
          {data?.captured_at && (
            <span className="text-[11px] text-gray-500">
              Last refresh: {new Date(data.captured_at).toLocaleString()}
            </span>
          )}
        </div>
      </div>

      {ingestMutation.isPending && (
        <div className="card bg-blue-500/10 border-blue-500/30 text-blue-300 text-sm">
          Running ingest — fetching PSX, NCCPL, news, global feeds…
        </div>
      )}
      {lastIngestErrors.length > 0 && (
        <div className="card bg-amber-500/10 border-amber-500/30 text-amber-200 text-xs">
          Ingest finished with warnings:
          <ul className="list-disc ml-5 mt-1">
            {lastIngestErrors.map((e: string, i: number) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
      )}

      <MarketBriefPanel snapshotCapturedAt={data?.captured_at} />

      {/* PSX headline indices */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <IndexCard
          symbol="KSE-100"
          name="Pakistan Stock Exchange"
          last={kse?.last ?? null}
          changeAbs={kse?.change_abs ?? null}
          changePct={kse?.change_pct ?? null}
          valueDigits={0}
        />
        <IndexCard
          symbol="ALL SHARE"
          last={allshr?.last ?? null}
          changeAbs={allshr?.change_abs ?? null}
          changePct={allshr?.change_pct ?? null}
          valueDigits={0}
        />
        <IndexCard
          symbol="KSE-30"
          last={kse30?.last ?? null}
          changeAbs={kse30?.change_abs ?? null}
          changePct={kse30?.change_pct ?? null}
          valueDigits={0}
        />
        <IndexCard
          symbol="KMI-30"
          name="Islamic Index"
          last={kmi30?.last ?? null}
          changeAbs={kmi30?.change_abs ?? null}
          changePct={kmi30?.change_pct ?? null}
          valueDigits={0}
        />
      </div>

      {/* Global benchmarks */}
      {data && data.global_assets.length > 0 && (
        <div>
          <h3 className="font-semibold mb-2 text-sm text-gray-400">Global Tape</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
            {data.global_assets.map((g) => (
              <IndexCard
                key={g.symbol}
                compact
                symbol={g.symbol}
                name={g.name}
                last={g.last}
                changeAbs={g.change_abs}
                changePct={g.change_pct}
                unit={GLOBAL_UNITS[g.symbol]}
              />
            ))}
          </div>
        </div>
      )}

      {/* Sector heatmap */}
      <SectorHeatmap sectorIndices={data?.sector_indices ?? []} />

      {/* Two-column: checklist + news */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <FootprintChecklist checklist={data?.checklist ?? null} />
        <NewsFlow news={data?.news ?? []} />
      </div>

      {/* Movers */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <MoversTable title="Top Gainers" rows={data?.top_gainers ?? []} kind="gain" />
        <MoversTable title="Top Losers" rows={data?.top_losers ?? []} kind="loss" />
        <MoversTable title="Top Volume" rows={data?.top_volume ?? []} kind="volume" />
      </div>

      {/* Leverage + Morning Shout (from uploaded brokerage PDFs) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <LeveragePanel buckets={data?.leverage_buckets ?? []} />
        <ResearchUpload />
      </div>

      <MorningShoutPanel reports={data?.latest_research ?? []} />

      {/* Post-close + corporate brief */}
      <MarketWrapPanel reports={data?.latest_research ?? []} />
      <CorporateBriefingPanel reports={data?.latest_research ?? []} />

      {/* NCCPL flows + portfolio */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <NCCPLFlows flows={data?.nccpl_latest ?? []} />
        <PortfolioPanel />
      </div>

      <ReferenceLinks />
    </div>
  );
}

function MoversTable({
  title,
  rows,
  kind,
}: {
  title: string;
  rows: Quote[];
  kind: "gain" | "loss" | "volume";
}) {
  if (!rows.length) {
    return (
      <div className="card text-sm text-gray-500">
        <h3 className="font-semibold mb-2 text-gray-300">{title}</h3>
        No data yet — run an ingest.
      </div>
    );
  }
  return (
    <div className="card">
      <h3 className="font-semibold mb-2">{title}</h3>
      <table className="w-full text-xs">
        <thead className="text-gray-500">
          <tr className="border-b border-surface-600">
            <th className="text-left py-1 font-normal">Symbol</th>
            <th className="text-right py-1 font-normal">Price</th>
            <th className="text-right py-1 font-normal">{kind === "volume" ? "Vol" : "%"}</th>
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, 10).map((r) => {
            const pct = pctChange(r);
            const tone = pct > 0 ? "text-emerald-400" : pct < 0 ? "text-rose-400" : "text-gray-400";
            return (
              <tr key={r.id} className="border-b border-surface-700">
                <td className="py-1 text-gray-200 truncate max-w-[120px]">{r.name ?? r.symbol}</td>
                <td className="py-1 text-right">{r.current?.toLocaleString() ?? "—"}</td>
                <td className={`py-1 text-right ${kind === "volume" ? "text-gray-300" : tone}`}>
                  {kind === "volume"
                    ? r.volume?.toLocaleString() ?? "—"
                    : `${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%`}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
