import { ExternalLink } from "lucide-react";
import type { NewsArticle } from "../../api/market";

interface Props {
  news: NewsArticle[];
}

const SOURCE_LABEL: Record<string, string> = {
  brecorder: "Brecorder",
  thenews: "The News",
  dawn: "Dawn",
  tribune: "Tribune",
  propakistani: "ProPakistani",
};

const IMPACT_TONE: Record<string, string> = {
  bullish: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  bearish: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  neutral: "bg-surface-700 text-gray-400 border-surface-600",
};

export default function NewsFlow({ news }: Props) {
  if (!news.length) {
    return (
      <div className="card text-sm text-gray-500">
        No news yet — trigger a full ingest to fetch from Brecorder, The News, Dawn, Tribune & ProPakistani.
      </div>
    );
  }
  return (
    <div className="card">
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-semibold">News Flow</h3>
        <span className="text-xs text-gray-500">{news.length} items</span>
      </div>
      <ul className="space-y-2 max-h-[480px] overflow-y-auto pr-1">
        {news.map((n) => (
          <li key={n.id} className="rounded-lg border border-surface-600 bg-surface-800/40 p-3">
            <div className="flex items-start gap-3">
              <div className="flex flex-col items-center gap-1 mt-0.5">
                <span className="text-[10px] uppercase tracking-wide text-gray-500">
                  {SOURCE_LABEL[n.source] ?? n.source}
                </span>
                {n.impact && (
                  <span className={`text-[10px] px-1.5 py-0.5 rounded border ${IMPACT_TONE[n.impact] ?? ""}`}>
                    {n.impact}
                  </span>
                )}
              </div>
              <div className="flex-1 min-w-0">
                <a
                  href={n.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm text-gray-100 hover:text-blue-400 line-clamp-2"
                >
                  {n.title}
                  <ExternalLink size={12} className="inline ml-1 mb-0.5 opacity-60" />
                </a>
                {n.tags && n.tags.length > 0 && (
                  <div className="flex flex-wrap gap-1 mt-1.5">
                    {n.tags.slice(0, 6).map((t) => (
                      <span key={t} className="text-[10px] px-1.5 py-0.5 rounded bg-surface-700 text-gray-400">
                        #{t}
                      </span>
                    ))}
                  </div>
                )}
                {n.related_symbols && n.related_symbols.length > 0 && (
                  <div className="flex flex-wrap gap-1 mt-1">
                    {n.related_symbols.slice(0, 6).map((s) => (
                      <span key={s} className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/15 text-blue-300 border border-blue-500/30">
                        {s}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
