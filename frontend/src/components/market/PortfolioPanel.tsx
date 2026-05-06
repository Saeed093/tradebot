import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2, RefreshCw, Sparkles } from "lucide-react";
import {
  analyzePortfolio,
  deleteHolding,
  listHoldings,
  suggestBuys,
  upsertHolding,
  type Holding,
  type Recommendation,
} from "../../api/market";

const ACTION_TONE: Record<string, string> = {
  BUY: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  ADD: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  HOLD: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  TRIM: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  SELL: "bg-rose-500/15 text-rose-300 border-rose-500/30",
};

export default function PortfolioPanel() {
  const qc = useQueryClient();
  const holdingsQuery = useQuery({
    queryKey: ["holdings"],
    queryFn: () => listHoldings().then((r) => r.data),
  });
  const recommendationsQuery = useQuery<Recommendation[]>({
    queryKey: ["recommendations"],
    queryFn: () => analyzePortfolio().then((r) => r.data),
    enabled: false,
  });
  const buyIdeasQuery = useQuery<Recommendation[]>({
    queryKey: ["buy-ideas"],
    queryFn: () => suggestBuys(5).then((r) => r.data),
    enabled: false,
  });

  const upsertMutation = useMutation({
    mutationFn: upsertHolding,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["holdings"] }),
  });
  const deleteMutation = useMutation({
    mutationFn: deleteHolding,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["holdings"] }),
  });

  const [symbol, setSymbol] = useState("");
  const [quantity, setQuantity] = useState("");
  const [avgCost, setAvgCost] = useState("");

  const handleAdd = () => {
    if (!symbol.trim() || !quantity.trim()) return;
    upsertMutation.mutate({
      symbol: symbol.trim().toUpperCase(),
      quantity: Number(quantity),
      avg_cost: avgCost ? Number(avgCost) : null,
    });
    setSymbol("");
    setQuantity("");
    setAvgCost("");
  };

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-semibold">Portfolio</h3>
        <div className="flex gap-2">
          <button
            className="text-xs px-2 py-1 rounded border border-surface-600 hover:bg-surface-700 flex items-center gap-1"
            onClick={() => recommendationsQuery.refetch()}
            disabled={!holdingsQuery.data?.length}
          >
            <RefreshCw size={12} /> Analyse
          </button>
          <button
            className="text-xs px-2 py-1 rounded border border-surface-600 hover:bg-surface-700 flex items-center gap-1"
            onClick={() => buyIdeasQuery.refetch()}
          >
            <Sparkles size={12} /> Suggest buys
          </button>
        </div>
      </div>

      {/* Add holding form */}
      <div className="flex flex-wrap gap-2 mb-3">
        <input
          className="input-field text-sm w-24"
          placeholder="Symbol"
          value={symbol}
          onChange={(e) => setSymbol(e.target.value)}
        />
        <input
          className="input-field text-sm w-24"
          placeholder="Qty"
          value={quantity}
          onChange={(e) => setQuantity(e.target.value)}
        />
        <input
          className="input-field text-sm w-28"
          placeholder="Avg cost"
          value={avgCost}
          onChange={(e) => setAvgCost(e.target.value)}
        />
        <button
          className="btn-primary text-sm flex items-center gap-1"
          onClick={handleAdd}
          disabled={upsertMutation.isPending}
        >
          <Plus size={14} /> Add
        </button>
      </div>

      <table className="w-full text-xs mb-4">
        <thead className="text-gray-500">
          <tr className="border-b border-surface-600">
            <th className="text-left py-1 font-normal">Symbol</th>
            <th className="text-right py-1 font-normal">Qty</th>
            <th className="text-right py-1 font-normal">Avg Cost</th>
            <th />
          </tr>
        </thead>
        <tbody>
          {(holdingsQuery.data ?? []).map((h: Holding) => (
            <tr key={h.id} className="border-b border-surface-700">
              <td className="py-1 text-gray-200">{h.symbol}</td>
              <td className="py-1 text-right">{h.quantity}</td>
              <td className="py-1 text-right">{h.avg_cost ?? "—"}</td>
              <td className="py-1 text-right">
                <button
                  className="text-rose-400 hover:text-rose-300"
                  onClick={() => deleteMutation.mutate(h.id)}
                >
                  <Trash2 size={12} />
                </button>
              </td>
            </tr>
          ))}
          {!holdingsQuery.data?.length && (
            <tr>
              <td colSpan={4} className="text-center text-gray-500 py-3">
                No holdings yet — add one above to see recommendations.
              </td>
            </tr>
          )}
        </tbody>
      </table>

      {recommendationsQuery.data && recommendationsQuery.data.length > 0 && (
        <RecommendationsTable
          title="Recommendations on your portfolio"
          rows={recommendationsQuery.data}
        />
      )}
      {buyIdeasQuery.data && buyIdeasQuery.data.length > 0 && (
        <RecommendationsTable
          title="Suggested new buys (universe)"
          rows={buyIdeasQuery.data}
        />
      )}
    </div>
  );
}

function RecommendationsTable({ title, rows }: { title: string; rows: Recommendation[] }) {
  return (
    <div className="mt-4">
      <h4 className="text-sm font-semibold mb-2">{title}</h4>
      <div className="space-y-2">
        {rows.map((r) => (
          <div key={r.id + r.symbol} className="rounded-lg border border-surface-600 bg-surface-800/40 p-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-gray-100">{r.symbol}</span>
                <span className={`text-[11px] px-2 py-0.5 rounded border ${ACTION_TONE[r.action] ?? ""}`}>
                  {r.action}
                </span>
                {r.confidence !== null && (
                  <span className="text-[10px] text-gray-500">
                    conf {(r.confidence * 100).toFixed(0)}%
                  </span>
                )}
              </div>
              <div className="text-[11px] text-gray-500">
                Tgt {r.target_price ?? "—"} · SL {r.stop_loss ?? "—"}
              </div>
            </div>
            {r.rationale && <p className="text-xs text-gray-400 mt-1.5">{r.rationale}</p>}
          </div>
        ))}
      </div>
    </div>
  );
}
