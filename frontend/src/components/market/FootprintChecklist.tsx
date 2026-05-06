import { CheckCircle2, AlertTriangle, XCircle } from "lucide-react";
import type { ChecklistRun } from "../../api/market";

interface Props {
  checklist: ChecklistRun | null | undefined;
}

const STATUS_META: Record<string, { tone: string; Icon: typeof CheckCircle2 }> = {
  green: { tone: "text-emerald-400", Icon: CheckCircle2 },
  amber: { tone: "text-amber-400", Icon: AlertTriangle },
  red: { tone: "text-rose-400", Icon: XCircle },
};

const BIAS_BADGE: Record<string, string> = {
  risk_on: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  risk_off: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  mixed: "bg-amber-500/15 text-amber-300 border-amber-500/30",
};

export default function FootprintChecklist({ checklist }: Props) {
  if (!checklist) {
    return (
      <div className="card text-sm text-gray-500">
        Checklist will populate after the first ingest cycle.
      </div>
    );
  }
  const items = checklist.items ?? [];
  const total = items.length || 8;
  return (
    <div className="card">
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-semibold">Footprint Checklist ({total}-point)</h3>
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-500">
            Score {checklist.score ?? 0}/{total}
          </span>
          {checklist.overall_bias && (
            <span className={`text-xs px-2 py-1 rounded border ${BIAS_BADGE[checklist.overall_bias] ?? ""}`}>
              {checklist.overall_bias.replace("_", " ")}
            </span>
          )}
        </div>
      </div>
      {checklist.summary && (
        <p className="text-xs text-gray-400 mb-3">{checklist.summary}</p>
      )}
      <ul className="space-y-2">
        {items.map((it) => {
          const meta = STATUS_META[it.status] ?? STATUS_META.amber;
          const Icon = meta.Icon;
          return (
            <li key={it.key} className="flex items-start gap-2 rounded-lg border border-surface-600 bg-surface-800/40 p-3">
              <Icon size={16} className={`${meta.tone} mt-0.5 shrink-0`} />
              <div className="flex-1 min-w-0">
                <div className="text-sm text-gray-100">{it.question}</div>
                <div className="text-xs text-gray-400 mt-0.5">{it.reading}</div>
                <div className="text-[11px] text-gray-500 mt-1 italic">{it.implication}</div>
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
