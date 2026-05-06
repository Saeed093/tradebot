import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { ExternalLink, BookOpen } from "lucide-react";
import { getReferenceLinks, type ReferenceLink } from "../../api/market";

const CATEGORY_META: Record<
  string,
  { label: string; tone: string }
> = {
  psx: { label: "Pakistan Equities & Flows", tone: "text-emerald-300" },
  news: { label: "Pakistan Business News", tone: "text-amber-300" },
  global: { label: "Global Markets", tone: "text-blue-300" },
  gold: { label: "Gold-Specific Data", tone: "text-yellow-300" },
  other: { label: "Other", tone: "text-gray-300" },
};

const CATEGORY_ORDER: string[] = ["psx", "news", "global", "gold", "other"];

export default function ReferenceLinks() {
  const query = useQuery({
    queryKey: ["market-reference-links"],
    queryFn: () => getReferenceLinks().then((r) => r.data),
    staleTime: 60 * 60 * 1000,
  });

  const grouped = useMemo(() => {
    const links = query.data?.links ?? [];
    const map: Record<string, ReferenceLink[]> = {};
    for (const link of links) {
      const cat = (link.category as string) || "other";
      (map[cat] ??= []).push(link);
    }
    return map;
  }, [query.data]);

  if (!query.data || !query.data.links.length) return null;

  return (
    <div className="card">
      <h3 className="font-semibold mb-2 flex items-center gap-2 text-sm">
        <BookOpen size={14} className="text-blue-400" />
        Reference Data Sources
      </h3>
      <p className="text-[11px] text-gray-500 mb-3">
        Live data feeds the footprint engine relies on. Click through to verify
        any reading.
      </p>
      <div className="space-y-3">
        {CATEGORY_ORDER.filter((c) => grouped[c]?.length).map((cat) => {
          const meta = CATEGORY_META[cat] ?? CATEGORY_META.other;
          return (
            <div key={cat}>
              <div
                className={`text-[10px] uppercase tracking-wider mb-1 ${meta.tone}`}
              >
                {meta.label}
              </div>
              <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-2">
                {grouped[cat].map((l) => (
                  <a
                    key={l.url}
                    href={l.url}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="text-[11px] px-2 py-1 rounded border border-surface-700 bg-surface-800/40 text-gray-300 hover:bg-surface-700 hover:text-blue-300 flex items-center gap-1 truncate"
                    title={l.url}
                  >
                    <ExternalLink size={10} className="shrink-0" />
                    <span className="truncate">{l.label}</span>
                  </a>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
