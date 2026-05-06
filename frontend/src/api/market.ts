import api from "./client";

export type IndexSnapshot = {
  id: string;
  asset_class: string;
  symbol: string;
  name: string | null;
  last: number | null;
  change_abs: number | null;
  change_pct: number | null;
  volume: number | null;
  source: string;
  captured_at: string;
};

export type Quote = {
  id: string;
  symbol: string;
  name: string | null;
  sector: string | null;
  ldcp: number | null;
  open_px: number | null;
  high: number | null;
  low: number | null;
  current: number | null;
  change_abs: number | null;
  volume: number | null;
  trade_date: string;
};

export type NccplFlow = {
  id: string;
  flow_date: string;
  investor_type: string;
  gross_buy: number | null;
  gross_sell: number | null;
  net: number | null;
};

export type NewsArticle = {
  id: string;
  source: string;
  url: string;
  title: string;
  summary: string | null;
  published_at: string | null;
  tags: string[] | null;
  impact: "bullish" | "bearish" | "neutral" | null;
  related_symbols: string[] | null;
  fetched_at: string;
};

export type ChecklistItem = {
  key: string;
  question: string;
  status: "green" | "amber" | "red";
  reading: string;
  implication: string;
};

export type ChecklistRun = {
  id: string;
  run_date: string;
  overall_bias: string | null;
  score: number | null;
  items: ChecklistItem[] | null;
  summary: string | null;
};

export type ResearchReportType =
  | "morning_shout"
  | "leverage_report"
  | "market_wrap"
  | "corporate_briefing"
  | "unknown";

export type ResearchReport = {
  id: string;
  source: string;
  report_type: ResearchReportType | string;
  title: string | null;
  report_date: string | null;
  file_name: string | null;
  payload: Record<string, any> | null;
  uploaded_at: string;
};

// --- Market Wrap payload shape ---
export type IndexClose = {
  name: string;
  close: number | null;
  change_abs: number | null;
  change_pct: number | null;
  high: number | null;
  low: number | null;
  volume_mn: number | null;
  value_pkr_mn: number | null;
};

export type IndexPointMover = {
  name: string;
  price: number | null;
  index_points: number | null;
  change_abs: number | null;
  change_pct: number | null;
};

export type TopTradedRow = {
  name: string;
  price: number | null;
  volume_mn: number | null;
  change_abs: number | null;
  change_pct: number | null;
};

export type MarketWrapPayload = {
  report_date: string | null;
  bullets: string[];
  indices: IndexClose[];
  top_index_gainers: IndexPointMover[];
  top_index_losers: IndexPointMover[];
  top_traded: TopTradedRow[];
  sector_index_points: { sector: string; points: number }[];
  sector_traded_volume: { sector: string; volume_mn: number }[];
};

// --- Corporate Briefing payload shape ---
export type CorporateBriefingPayload = {
  report_date: string | null;
  symbol: string | null;
  company_name: string | null;
  period: string | null;
  rating: string | null;
  rating_target: string | null;
  headline: string;
  summary: string;
  bullets: string[];
  key_metrics: Record<string, number | null>;
  analyst: string | null;
};

export type LeverageSnapshot = {
  id: string;
  flow_date: string;
  bucket: "TOTAL" | "MTS" | "MFS" | "DFC" | string;
  symbol: string;
  volume_mn: number | null;
  value_pkr_mn: number | null;
};

export type LeverageBucketSummary = {
  bucket: string;
  total_volume_mn: number | null;
  total_value_mn: number | null;
  top_by_value: LeverageSnapshot[];
  top_by_volume: LeverageSnapshot[];
};

export type ResearchUploadResponse = {
  id: string;
  report_type: string;
  title: string | null;
  report_date: string | null;
  detected_sections: Record<string, unknown>;
  leverage_rows_saved: number;
};

export type ReferenceLink = {
  label: string;
  url: string;
  category?: "psx" | "news" | "global" | "gold" | string;
};

export type MarketBriefAction = {
  symbol: string;
  action: string;
  kind: string;
  confidence: number | null;
  target_price: number | null;
  stop_loss: number | null;
  rationale: string | null;
  suggested_allocation_pkr?: number | null;
  risk_level?: "low" | "medium" | "high" | string | null;
  buy_tomorrow_if?: string | null;
  sell_when?: string | null;
};

export type MarketBrief = {
  id: string;
  generated_at: string;
  snapshot_captured_at: string;
  model_name: string;
  is_stale: boolean;
  overall_bias: string;
  summary: string;
  sectors_to_buy: string[];
  sectors_to_avoid: string[];
  actions: MarketBriefAction[];
  key_risks: string[];
  key_catalysts: string[];
};

export type SnapshotBundle = {
  captured_at: string;
  psx_indices: IndexSnapshot[];
  sector_indices: IndexSnapshot[];
  global_assets: IndexSnapshot[];
  top_volume: Quote[];
  top_gainers: Quote[];
  top_losers: Quote[];
  nccpl_latest: NccplFlow[];
  news: NewsArticle[];
  checklist: ChecklistRun | null;
  latest_research: ResearchReport[];
  leverage_buckets: LeverageBucketSummary[];
};

export type Holding = {
  id: string;
  symbol: string;
  quantity: number;
  avg_cost: number | null;
  notes: string | null;
  updated_at: string;
  created_at: string;
};

export type Recommendation = {
  id: string;
  symbol: string;
  action: "BUY" | "ADD" | "HOLD" | "TRIM" | "SELL";
  confidence: number | null;
  target_price: number | null;
  stop_loss: number | null;
  rationale: string | null;
  checklist: Record<string, unknown> | null;
  generated_at: string;
};

export type IngestStatus = {
  psx_indices: number;
  psx_quotes: number;
  dps_indices: number;
  nccpl_rows: number;
  news_articles: number;
  global_snapshots: number;
  errors: string[];
};

export async function getSnapshot() {
  return api.get<SnapshotBundle>("/market/snapshot");
}

export async function getLatestMarketBrief(snapshotCapturedAt?: string | null) {
  const params =
    snapshotCapturedAt != null && snapshotCapturedAt !== ""
      ? { snapshot_at: snapshotCapturedAt }
      : undefined;
  return api.get<MarketBrief | null>("/market/brief/latest", { params });
}

export async function generateMarketBrief() {
  return api.post<MarketBrief>("/market/brief/generate");
}

export async function triggerIngest(mode: "full" | "psx_only" = "full") {
  return api.post<IngestStatus>(`/market/ingest/run?mode=${mode}`);
}

export async function listHoldings() {
  return api.get<Holding[]>("/market/portfolio");
}

export async function upsertHolding(payload: {
  symbol: string;
  quantity: number;
  avg_cost?: number | null;
  notes?: string | null;
}) {
  return api.post<Holding>("/market/portfolio", payload);
}

export async function deleteHolding(holdingId: string) {
  return api.delete<{ deleted: boolean }>(`/market/portfolio/${holdingId}`);
}

export async function analyzePortfolio() {
  return api.post<Recommendation[]>("/market/portfolio/analyze");
}

export async function suggestBuys(limit = 5) {
  return api.get<Recommendation[]>(`/market/portfolio/suggest-buys?limit=${limit}`);
}

export async function getNews(limit = 30) {
  return api.get<NewsArticle[]>(`/market/news?limit=${limit}`);
}

export async function getNccpl(days = 7) {
  return api.get<NccplFlow[]>(`/market/nccpl?days=${days}`);
}

export async function listResearchReports(limit = 20) {
  return api.get<ResearchReport[]>(`/market/research?limit=${limit}`);
}

export async function getLeverageBuckets() {
  return api.get<LeverageBucketSummary[]>("/market/leverage");
}

export async function getReferenceLinks() {
  return api.get<{ links: ReferenceLink[] }>("/market/reference-links");
}

export async function uploadResearchReport(file: File) {
  const form = new FormData();
  form.append("file", file);
  return api.post<ResearchUploadResponse>("/market/research/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
}
