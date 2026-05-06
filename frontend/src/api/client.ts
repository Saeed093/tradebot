import axios from "axios";

const api = axios.create({
  baseURL: "/api",
  headers: { "Content-Type": "application/json" },
});

export default api;

export async function uploadCharts(
  files: File[],
  pair?: string,
  timeframe?: string
) {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  if (pair) form.append("pair", pair);
  if (timeframe) form.append("timeframe", timeframe);
  return api.post("/upload/charts", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
}

export async function uploadScripts(files: File[], strategyName?: string) {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  if (strategyName) form.append("strategy_name", strategyName);
  return api.post("/upload/scripts", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
}

export async function uploadHistory(file: File) {
  const form = new FormData();
  form.append("file", file);
  return api.post("/upload/history", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
}

export async function getDatasetStats() {
  return api.get("/dataset/stats");
}

export async function getCharts(params?: Record<string, string | number | boolean>) {
  return api.get("/dataset/charts", { params });
}

export async function annotateChart(data: Record<string, unknown>) {
  return api.post("/dataset/annotate", data);
}

export async function analyzeChart(file?: File, chartId?: string, notes?: string) {
  if (file) {
    const form = new FormData();
    form.append("file", file);
    if (notes && notes.trim().length > 0) form.append("notes", notes);
    return api.post("/inference/analyze", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
  }
  const form = new FormData();
  if (notes && notes.trim().length > 0) form.append("notes", notes);
  return api.post("/inference/analyze", form, {
    params: chartId ? { chart_id: chartId } : undefined,
    headers: { "Content-Type": "multipart/form-data" },
  });
}

export async function getCustomPrompt() {
  return api.get<{ content: string }>("/prompt/custom");
}

export async function saveCustomPrompt(content: string) {
  return api.post<{ content: string }>("/prompt/custom", { content });
}

export async function appendPromptFeedback(note: string) {
  return api.post<{ content: string }>("/prompt/feedback", { note });
}

export async function getTrades(params?: Record<string, string | number>) {
  return api.get("/trades", { params });
}

export async function labelTrade(tradeId: string, qualityLabel: string) {
  return api.post(`/trades/${tradeId}/label`, { quality_label: qualityLabel });
}

export async function getTradeStats(source?: string) {
  return api.get("/trades/stats", { params: source ? { source } : {} });
}

export async function startTraining(config: Record<string, unknown>) {
  return api.post("/training/start", config);
}

export async function getTrainingRuns() {
  return api.get("/training/runs");
}

export async function getModels() {
  return api.get("/training/models");
}
