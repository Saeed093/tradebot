import { useMemo } from "react";
import { Building2 } from "lucide-react";
import type {
  CorporateBriefingPayload,
  ResearchReport,
} from "../../api/market";

interface Props {
  reports: ResearchReport[];
}

type WithReport = {
  report: ResearchReport;
  cb: CorporateBriefingPayload;
};

function pickBriefings(reports: ResearchReport[]): WithReport[] {
  const out: WithReport[] = [];
  for (const r of reports) {
    if (r.report_type === "corporate_briefing" && r.payload) {
      const cb = (r.payload as Record<string, unknown>)["corporate_briefing"];
      if (cb) out.push({ report: r, cb: cb as CorporateBriefingPayload });
    }
  }
  return out;
}

const RATING_TONE: Record<string, string> = {
  BUY: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  OUTPERFORM: "bg-emerald-500/20 text-emerald-300 border-emerald-500/40",
  NEUTRAL: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  HOLD: "bg-amber-500/20 text-amber-300 border-amber-500/40",
  SELL: "bg-rose-500/20 text-rose-300 border-rose-500/40",
  UNDERPERFORM: "bg-rose-500/20 text-rose-300 border-rose-500/40",
};

const METRIC_LABELS: Record<string, { label: string; unit?: string }> = {
  eps: { label: "EPS", unit: "PKR" },
  earnings_pkr_mn: { label: "Earnings", unit: "PKR mn" },
  earnings_yoy_pct: { label: "EPS YoY", unit: "%" },
  earnings_qoq_pct: { label: "EPS QoQ", unit: "%" },
  dividend_pkr: { label: "Dividend", unit: "PKR / share" },
  car_pct: { label: "CAR", unit: "%" },
  cost_to_income_pct: { label: "Cost / Income", unit: "%" },
  casa_pct: { label: "CASA", unit: "%" },
  deposit_growth_qoq_pct: { label: "Deposits QoQ", unit: "%" },
  branches: { label: "Branches" },
};

function fmtMetric(key: string, val: number | null) {
  if (val == null) return "—";
  const meta = METRIC_LABELS[key];
  if (!meta) return val.toLocaleString();
  if (meta.unit === "%") return `${val.toFixed(2)}%`;
  if (meta.unit === "PKR mn") return `${val.toLocaleString()} mn`;
  if (meta.unit === "PKR") return `Rs. ${val.toFixed(2)}`;
  if (meta.unit === "PKR / share") return `Rs. ${val.toFixed(2)} /sh`;
  return val.toLocaleString();
}

export default function CorporateBriefingPanel({ reports }: Props) {
  const briefings = useMemo(() => pickBriefings(reports), [reports]);

  if (briefings.length === 0) {
    return (
      <div className="card text-sm text-gray-500">
        <h3 className="font-semibold flex items-center gap-2 mb-1">
          <Building2 size={16} className="text-violet-400" /> Corporate Briefings
        </h3>
        Upload an analyst-briefing PDF (e.g. MEBL 1QCY26) to surface the rating,
        key metrics and management commentary here.
      </div>
    );
  }

  return (
    <div className="card space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold flex items-center gap-2">
          <Building2 size={16} className="text-violet-400" /> Corporate Briefings
        </h3>
        <span className="text-[11px] text-gray-500">
          {briefings.length} report{briefings.length === 1 ? "" : "s"}
        </span>
      </div>

      <div className="space-y-4">
        {briefings.slice(0, 5).map(({ report, cb }) => (
          <BriefingCard key={report.id} report={report} cb={cb} />
        ))}
      </div>
    </div>
  );
}

function BriefingCard({ report, cb }: WithReport) {
  const ratingTone = cb.rating
    ? RATING_TONE[cb.rating] ?? "bg-surface-800 text-gray-300 border-surface-600"
    : "bg-surface-800 text-gray-400 border-surface-600";

  const metricKeys = Object.keys(cb.key_metrics ?? {}).slice(0, 8);

  return (
    <div className="rounded-lg border border-surface-700 bg-surface-800/40 p-3 space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-0.5">
          <div className="text-sm font-semibold text-gray-100">
            {cb.symbol || "?"}{" "}
            <span className="text-gray-500 font-normal">
              · {cb.period || "—"}
            </span>
          </div>
          {cb.analyst && (
            <div className="text-[11px] text-gray-500">By {cb.analyst}</div>
          )}
        </div>
        <div className="flex items-center gap-2 text-[11px]">
          {cb.rating && (
            <span
              className={`px-2 py-0.5 rounded border tabular-nums uppercase ${ratingTone}`}
            >
              {cb.rating}
            </span>
          )}
          {cb.rating_target && (
            <span className="px-2 py-0.5 rounded border border-surface-600 bg-surface-900 text-gray-300">
              {cb.rating_target}
            </span>
          )}
          {report.report_date && (
            <span className="text-gray-500">
              {new Date(report.report_date).toLocaleDateString()}
            </span>
          )}
        </div>
      </div>

      {metricKeys.length > 0 && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
          {metricKeys.map((k) => (
            <div
              key={k}
              className="rounded border border-surface-700 bg-surface-900/40 p-2"
            >
              <div className="text-[10px] uppercase tracking-wider text-gray-500">
                {METRIC_LABELS[k]?.label ?? k}
              </div>
              <div className="text-sm text-gray-100 tabular-nums">
                {fmtMetric(k, cb.key_metrics[k] ?? null)}
              </div>
            </div>
          ))}
        </div>
      )}

      {cb.bullets?.length > 0 && (
        <ul className="space-y-1 text-[11px] text-gray-300 list-disc pl-4">
          {cb.bullets.slice(0, 6).map((b, idx) => (
            <li key={idx}>{b}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
