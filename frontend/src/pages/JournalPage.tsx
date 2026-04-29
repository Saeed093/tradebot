import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import TradeTable from "../components/journal/TradeTable";
import PerformanceStats from "../components/journal/PerformanceStats";
import { getTrades, getTradeStats } from "../api/client";

export default function JournalPage() {
  const [sourceFilter, setSourceFilter] = useState<string>("");
  const [pairFilter, setPairFilter] = useState<string>("");

  const { data: trades, isLoading: tradesLoading } = useQuery({
    queryKey: ["trades", sourceFilter, pairFilter],
    queryFn: () => {
      const params: Record<string, string> = {};
      if (sourceFilter) params.source = sourceFilter;
      if (pairFilter) params.pair = pairFilter;
      return getTrades(params).then((r) => r.data);
    },
  });

  const { data: stats, isLoading: statsLoading } = useQuery({
    queryKey: ["tradeStats", sourceFilter],
    queryFn: () => getTradeStats(sourceFilter || undefined).then((r) => r.data),
  });

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Trade Journal</h2>
        <p className="text-gray-500 mt-1">Review trades, label quality, and track performance</p>
      </div>

      <PerformanceStats stats={stats ?? null} isLoading={statsLoading} />

      <div className="flex items-center gap-4">
        <div>
          <label className="text-xs text-gray-500 mb-1 block">Source</label>
          <select
            className="input-field w-40"
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
          >
            <option value="">All Sources</option>
            <option value="test">Test</option>
            <option value="backtest">Backtest</option>
            <option value="live_demo">Live Demo</option>
            <option value="live_real">Live Real</option>
          </select>
        </div>
        <div>
          <label className="text-xs text-gray-500 mb-1 block">Pair</label>
          <input
            type="text"
            className="input-field w-40"
            placeholder="e.g. EURUSD"
            value={pairFilter}
            onChange={(e) => setPairFilter(e.target.value)}
          />
        </div>
        <div className="flex-1" />
        <button className="btn-primary mt-5">
          Build Retrain Dataset
        </button>
      </div>

      <TradeTable trades={trades ?? []} isLoading={tradesLoading} />
    </div>
  );
}
