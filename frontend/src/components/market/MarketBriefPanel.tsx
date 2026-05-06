import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Sparkles, RefreshCw } from "lucide-react";
import {
  generateMarketBrief,
  getLatestMarketBrief,
  type MarketBrief,
  type MarketBriefAction,
} from "../../api/market";

const ACTION_TONE: Record<string, string> = {
  BUY: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  ADD: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  HOLD: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  TRIM: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  SELL: "bg-rose-500/15 text-rose-300 border-rose-500/30",
};

function ActionCard({ a }: { a: MarketBriefAction }) {
  const tone = ACTION_TONE[a.action] ?? "bg-surface-700 text-gray-300 border-surface-600";
  const pct = a.confidence != null ? Math.round(a.confidence * 100) : null;
  return (
    <div className="rounded-lg border border-surface-600 bg-surface-800/50 p-3 text-xs">
      <div className="flex items-center justify-between gap-2 mb-1">
        <span className="font-semibold text-gray-200">{a.symbol}</span>
        <span className={`px-2 py-0.5 rounded border text-[10px] font-medium ${tone}`}>
          {a.action}
        </span>
      </div>
      <div className="text-[10px] text-gray-500 mb-1">
        {a.kind === "portfolio" ? "Portfolio" : "New idea"}
        {pct != null && <span className="ml-2">Confidence {pct}%</span>}
      </div>
      {(a.target_price != null || a.stop_loss != null) && (
        <div className="text-[10px] text-gray-400 mb-1">
          {a.target_price != null && a.target_price > 0 && (
            <span className="mr-2">Target {a.target_price.toLocaleString()}</span>
          )}
          {a.stop_loss != null && a.stop_loss > 0 && (
            <span>Stop {a.stop_loss.toLocaleString()}</span>
          )}
        </div>
      )}
      <div className="text-[10px] text-gray-400 mb-1">
        {a.suggested_allocation_pkr != null && a.suggested_allocation_pkr > 0 && (
          <span className="mr-2">Size PKR {a.suggested_allocation_pkr.toLocaleString()}</span>
        )}
        {a.risk_level && <span className="uppercase">Risk {a.risk_level}</span>}
      </div>
      {a.buy_tomorrow_if && (
        <p className="text-gray-300 leading-snug mb-1">
          <span className="text-emerald-300">Buy tomorrow if:</span> {a.buy_tomorrow_if}
        </p>
      )}
      {a.sell_when && (
        <p className="text-gray-300 leading-snug mb-1">
          <span className="text-amber-300">Sell when:</span> {a.sell_when}
        </p>
      )}
      {a.rationale && <p className="text-gray-400 leading-snug">{a.rationale}</p>}
    </div>
  );
}

type Props = {
  snapshotCapturedAt: string | undefined;
};

export default function MarketBriefPanel({ snapshotCapturedAt }: Props) {
  const qc = useQueryClient();
  const [statusStep, setStatusStep] = useState(0);

  const briefQuery = useQuery({
    queryKey: ["market-brief", snapshotCapturedAt ?? ""],
    queryFn: () => getLatestMarketBrief(snapshotCapturedAt ?? undefined).then((r) => r.data),
    staleTime: 60_000,
  });

  const generateMutation = useMutation({
    mutationFn: () => generateMarketBrief().then((r) => r.data),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["market-brief"] });
    },
  });

  const data: MarketBrief | null | undefined = briefQuery.data;

  useEffect(() => {
    if (!generateMutation.isPending) {
      setStatusStep(0);
      return;
    }
    const timer = setInterval(() => {
      setStatusStep((prev) => (prev >= 3 ? 3 : prev + 1));
    }, 1800);
    return () => clearInterval(timer);
  }, [generateMutation.isPending]);

  const clientStale = useMemo(() => {
    if (!data?.snapshot_captured_at || !snapshotCapturedAt) return false;
    return data.snapshot_captured_at !== snapshotCapturedAt;
  }, [data, snapshotCapturedAt]);

  const showStale = (data?.is_stale ?? false) || clientStale;

  const portfolioActions = data?.actions.filter((a) => a.kind === "portfolio") ?? [];
  const buyActions = data?.actions.filter((a) => a.kind === "new_buy") ?? [];
  const statusText = generateMutation.isPending
    ? [
        "Preparing latest market snapshot...",
        "Packaging indices, movers, leverage, and holdings...",
        "Asking Qwen for structured trade guidance...",
        "Finalizing recommendations for display...",
      ][statusStep]
    : generateMutation.isError
      ? "Generation failed. Please retry."
      : data
        ? "Ready. You can regenerate anytime after new data ingest."
        : "No brief generated yet.";

  return (
    <div className="card border-violet-500/25 bg-violet-950/20">
      <div className="flex flex-wrap items-start justify-between gap-3 mb-3">
        <div>
          <h3 className="font-semibold text-violet-200 flex items-center gap-2">
            <Sparkles size={18} className="text-violet-400" />
            AI Market Brief
          </h3>
        </div>
        <div className="flex flex-col items-end gap-2">
          <button
            className="btn-primary text-sm flex items-center gap-2"
            onClick={() => generateMutation.mutate()}
            disabled={generateMutation.isPending}
          >
            {generateMutation.isPending ? (
              <>
                <Loader2 size={16} className="animate-spin" /> Generating…
              </>
            ) : data ? (
              <>
                <RefreshCw size={14} /> Regenerate
              </>
            ) : (
              <>
                <Sparkles size={14} /> Generate AI Brief
              </>
            )}
          </button>
          <div className="w-[280px] text-[11px] px-2 py-1.5 rounded border border-surface-600 bg-surface-800/70 text-gray-400">
            <span className={generateMutation.isPending ? "text-violet-300" : ""}>{statusText}</span>
          </div>
          {data && (
            <span className="text-[10px] text-gray-500">
              Model: {data.model_name} ·{" "}
              {new Date(data.generated_at).toLocaleString()}
            </span>
          )}
          {showStale && data && (
            <span className="text-[10px] px-2 py-0.5 rounded bg-amber-500/15 text-amber-200 border border-amber-500/30">
              Stale — snapshot changed; regenerate for fresh data
            </span>
          )}
        </div>
      </div>

      {briefQuery.isLoading && !data && (
        <div className="text-sm text-gray-500 flex items-center gap-2">
          <Loader2 size={14} className="animate-spin" /> Loading last brief…
        </div>
      )}

      {generateMutation.isError && (
        <div className="text-xs text-rose-300 mb-2">
          {(generateMutation.error as Error)?.message ?? "Generation failed"}
        </div>
      )}

      {data && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-gray-500">Bias</span>
            <span className="text-xs px-2 py-0.5 rounded-full bg-surface-700 text-violet-200 border border-surface-600">
              {data.overall_bias}
            </span>
          </div>
          <p className="text-sm text-gray-300 leading-relaxed whitespace-pre-wrap">{data.summary}</p>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <h4 className="text-xs font-medium text-emerald-400/90 mb-1">Sectors to buy / add</h4>
              <div className="flex flex-wrap gap-1">
                {data.sectors_to_buy.length === 0 && (
                  <span className="text-xs text-gray-600">—</span>
                )}
                {data.sectors_to_buy.map((s) => (
                  <span
                    key={s}
                    className="text-[10px] px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-300 border border-emerald-500/25"
                  >
                    {s}
                  </span>
                ))}
              </div>
            </div>
            <div>
              <h4 className="text-xs font-medium text-rose-400/90 mb-1">Sectors to avoid / trim</h4>
              <div className="flex flex-wrap gap-1">
                {data.sectors_to_avoid.length === 0 && (
                  <span className="text-xs text-gray-600">—</span>
                )}
                {data.sectors_to_avoid.map((s) => (
                  <span
                    key={s}
                    className="text-[10px] px-2 py-0.5 rounded-full bg-rose-500/10 text-rose-300 border border-rose-500/25"
                  >
                    {s}
                  </span>
                ))}
              </div>
            </div>
          </div>

          {portfolioActions.length > 0 && (
            <div>
              <h4 className="text-xs font-medium text-gray-400 mb-2">Your portfolio</h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
                {portfolioActions.map((a) => (
                  <ActionCard key={`${a.symbol}-${a.action}-p`} a={a} />
                ))}
              </div>
            </div>
          )}

          {buyActions.length > 0 && (
            <div>
              <h4 className="text-xs font-medium text-gray-400 mb-2">New buy ideas</h4>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2">
                {buyActions.map((a) => (
                  <ActionCard key={`${a.symbol}-${a.action}-n`} a={a} />
                ))}
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            <div>
              <h4 className="font-medium text-amber-200/90 mb-1">Key risks</h4>
              <ul className="list-disc ml-4 text-gray-400 space-y-1">
                {data.key_risks.length === 0 && <li className="text-gray-600">—</li>}
                {data.key_risks.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
            <div>
              <h4 className="font-medium text-cyan-200/90 mb-1">Key catalysts</h4>
              <ul className="list-disc ml-4 text-gray-400 space-y-1">
                {data.key_catalysts.length === 0 && <li className="text-gray-600">—</li>}
                {data.key_catalysts.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}

      {!data && !briefQuery.isLoading && !generateMutation.isPending && (
        <p className="text-xs text-gray-600">
          No brief yet. Run an ingest if data looks empty, then generate.
        </p>
      )}
    </div>
  );
}
