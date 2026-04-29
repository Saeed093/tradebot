import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { labelTrade } from "../../api/client";

interface Trade {
  id: string;
  pair: string;
  timeframe: string | null;
  trade_type: string;
  entry_price: number;
  exit_price: number | null;
  pnl_pips: number | null;
  outcome: string | null;
  quality_label: string | null;
  source: string;
  created_at: string;
}

interface TradeTableProps {
  trades: Trade[];
  isLoading?: boolean;
}

const QUALITY_LABELS = [
  "good_entry",
  "good_analysis",
  "bad_entry",
  "bad_analysis",
  "false_signal",
  "missed_opportunity",
];

export default function TradeTable({ trades, isLoading }: TradeTableProps) {
  const [labelingId, setLabelingId] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const labelMutation = useMutation({
    mutationFn: ({ tradeId, label }: { tradeId: string; label: string }) =>
      labelTrade(tradeId, label),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["trades"] });
      setLabelingId(null);
    },
  });

  if (isLoading) {
    return <div className="card animate-pulse h-64" />;
  }

  return (
    <div className="card p-0 overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-surface-600 text-left text-gray-500">
              <th className="px-4 py-3">Pair</th>
              <th className="px-4 py-3">TF</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Entry</th>
              <th className="px-4 py-3">Exit</th>
              <th className="px-4 py-3">P&L (pips)</th>
              <th className="px-4 py-3">Outcome</th>
              <th className="px-4 py-3">Quality</th>
              <th className="px-4 py-3">Source</th>
              <th className="px-4 py-3">Date</th>
            </tr>
          </thead>
          <tbody>
            {trades.map((trade) => (
              <tr key={trade.id} className="border-b border-surface-700 hover:bg-surface-700/50">
                <td className="px-4 py-3 font-medium">{trade.pair}</td>
                <td className="px-4 py-3 text-gray-400">{trade.timeframe || "-"}</td>
                <td className="px-4 py-3">
                  <span
                    className={`px-2 py-0.5 rounded text-xs font-medium ${
                      trade.trade_type === "BUY"
                        ? "bg-green-500/20 text-green-400"
                        : "bg-red-500/20 text-red-400"
                    }`}
                  >
                    {trade.trade_type}
                  </span>
                </td>
                <td className="px-4 py-3 font-mono">{trade.entry_price.toFixed(5)}</td>
                <td className="px-4 py-3 font-mono">{trade.exit_price?.toFixed(5) || "-"}</td>
                <td
                  className={`px-4 py-3 font-mono ${
                    (trade.pnl_pips ?? 0) >= 0 ? "text-accent-buy" : "text-accent-sell"
                  }`}
                >
                  {trade.pnl_pips?.toFixed(1) ?? "-"}
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`px-2 py-0.5 rounded text-xs ${
                      trade.outcome === "win"
                        ? "bg-green-500/20 text-green-400"
                        : trade.outcome === "loss"
                        ? "bg-red-500/20 text-red-400"
                        : "bg-gray-500/20 text-gray-400"
                    }`}
                  >
                    {trade.outcome || "open"}
                  </span>
                </td>
                <td className="px-4 py-3">
                  {labelingId === trade.id ? (
                    <select
                      className="input-field text-xs py-1 px-2"
                      defaultValue=""
                      onChange={(e) => {
                        if (e.target.value) {
                          labelMutation.mutate({ tradeId: trade.id, label: e.target.value });
                        }
                      }}
                      onBlur={() => setLabelingId(null)}
                      autoFocus
                    >
                      <option value="">Select...</option>
                      {QUALITY_LABELS.map((l) => (
                        <option key={l} value={l}>
                          {l.replace("_", " ")}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <button
                      onClick={() => setLabelingId(trade.id)}
                      className={`text-xs px-2 py-0.5 rounded cursor-pointer ${
                        trade.quality_label
                          ? "bg-purple-500/20 text-purple-400"
                          : "bg-surface-700 text-gray-500 hover:text-gray-300"
                      }`}
                    >
                      {trade.quality_label?.replace("_", " ") || "Label"}
                    </button>
                  )}
                </td>
                <td className="px-4 py-3 text-gray-500 text-xs">{trade.source}</td>
                <td className="px-4 py-3 text-gray-500 text-xs">
                  {new Date(trade.created_at).toLocaleDateString()}
                </td>
              </tr>
            ))}
            {trades.length === 0 && (
              <tr>
                <td colSpan={10} className="px-4 py-8 text-center text-gray-500">
                  No trades recorded yet
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
