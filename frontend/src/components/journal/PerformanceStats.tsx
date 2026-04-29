import { TrendingUp, TrendingDown, Target, Activity } from "lucide-react";

interface Stats {
  total_trades: number;
  wins: number;
  losses: number;
  win_rate: number;
  avg_pnl_pips: number;
}

interface PerformanceStatsProps {
  stats: Stats | null;
  isLoading?: boolean;
}

export default function PerformanceStats({ stats, isLoading }: PerformanceStatsProps) {
  if (isLoading || !stats) {
    return (
      <div className="grid grid-cols-4 gap-4">
        {[...Array(4)].map((_, i) => (
          <div key={i} className="card animate-pulse h-20" />
        ))}
      </div>
    );
  }

  const items = [
    {
      label: "Total Trades",
      value: stats.total_trades,
      icon: Activity,
      color: "text-blue-400",
    },
    {
      label: "Win Rate",
      value: `${stats.win_rate}%`,
      icon: Target,
      color: stats.win_rate >= 50 ? "text-green-400" : "text-red-400",
    },
    {
      label: "Wins",
      value: stats.wins,
      icon: TrendingUp,
      color: "text-accent-buy",
    },
    {
      label: "Avg P&L (pips)",
      value: stats.avg_pnl_pips.toFixed(1),
      icon: TrendingDown,
      color: stats.avg_pnl_pips >= 0 ? "text-accent-buy" : "text-accent-sell",
    },
  ];

  return (
    <div className="grid grid-cols-4 gap-4">
      {items.map((item) => (
        <div key={item.label} className="card flex items-center gap-3">
          <item.icon size={24} className={item.color} />
          <div>
            <p className="text-xl font-bold">{item.value}</p>
            <p className="text-xs text-gray-500">{item.label}</p>
          </div>
        </div>
      ))}
    </div>
  );
}
