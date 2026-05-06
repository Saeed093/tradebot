import { TrendingUp, TrendingDown, Minus } from "lucide-react";

interface Props {
  symbol: string;
  name?: string | null;
  last?: number | null;
  changeAbs?: number | null;
  changePct?: number | null;
  unit?: string;
  compact?: boolean;
  valueDigits?: number;
}

function formatNumber(n: number | null | undefined, digits = 2): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return n.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

export default function IndexCard({
  symbol,
  name,
  last,
  changeAbs,
  changePct,
  unit,
  compact,
  valueDigits = 2,
}: Props) {
  const positive = (changePct ?? 0) > 0;
  const negative = (changePct ?? 0) < 0;
  const Icon = positive ? TrendingUp : negative ? TrendingDown : Minus;
  const tone = positive ? "text-emerald-400" : negative ? "text-rose-400" : "text-gray-400";

  return (
    <div className={`card ${compact ? "p-3" : "p-4"} border border-surface-600`}>
      <div className="flex items-start justify-between gap-2">
        <div>
          <div className="text-xs text-gray-500 uppercase tracking-wide">{symbol}</div>
          {name && !compact && <div className="text-[11px] text-gray-600 mt-0.5">{name}</div>}
        </div>
        <Icon size={compact ? 14 : 16} className={tone} />
      </div>
      <div className="mt-2 flex items-baseline gap-1">
        <span className={`${compact ? "text-lg" : "text-2xl"} font-semibold text-gray-100`}>
          {formatNumber(last, valueDigits)}
        </span>
        {unit && <span className="text-[11px] text-gray-500">{unit}</span>}
      </div>
      <div className={`mt-1 text-xs ${tone}`}>
        {changeAbs !== null && changeAbs !== undefined ? (changeAbs >= 0 ? "+" : "") + formatNumber(changeAbs, 2) : "—"}
        {" "}
        ({changePct !== null && changePct !== undefined ? (changePct >= 0 ? "+" : "") + formatNumber(changePct, 2) + "%" : "—"})
      </div>
    </div>
  );
}
