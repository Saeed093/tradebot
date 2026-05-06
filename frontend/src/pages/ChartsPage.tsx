import { useEffect, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import CandlestickChart from "../components/charts/CandlestickChart";
import PredictionPanel from "../components/charts/PredictionPanel";
import DropZone from "../components/ingestion/DropZone";
import {
  analyzeChart,
  appendPromptFeedback,
  getCustomPrompt,
  saveCustomPrompt,
} from "../api/client";

interface Prediction {
  bias: string | null;
  trade_type: string | null;
  entry_price: number | null;
  stop_loss: number | null;
  take_profit: number | null;
  reasoning: string;
  zones: Array<{ type: string; price_start: number; price_end: number; label?: string }>;
  confidence: number | null;
}

export default function ChartsPage() {
  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [uploadedImage, setUploadedImage] = useState<string | null>(null);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [notes, setNotes] = useState("");
  const [savedGuidance, setSavedGuidance] = useState("");
  const [feedback, setFeedback] = useState("");
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    getCustomPrompt()
      .then((res) => setSavedGuidance(res.data.content || ""))
      .catch(() => setSavedGuidance(""));
  }, []);

  const analyzeMutation = useMutation({
    mutationFn: ({ file, notes }: { file: File; notes?: string }) =>
      analyzeChart(file, undefined, notes),
    onSuccess: (res) => setPrediction(res.data),
  });

  const reanalyzeMutation = useMutation({
    mutationFn: ({ file, notes }: { file: File; notes?: string }) =>
      analyzeChart(file, undefined, notes),
    onSuccess: (res) => setPrediction(res.data),
  });

  const saveGuidanceMutation = useMutation({
    mutationFn: (content: string) => saveCustomPrompt(content),
    onSuccess: (res) => {
      setSavedGuidance(res.data.content || "");
      setStatusMessage("Guidance saved. Future analyses will use it.");
    },
    onError: () => setStatusMessage("Failed to save guidance."),
  });

  const appendFeedbackMutation = useMutation({
    mutationFn: (note: string) => appendPromptFeedback(note),
    onSuccess: (res) => {
      setSavedGuidance(res.data.content || "");
      setFeedback("");
      setStatusMessage("Feedback added to model guidance.");
    },
    onError: () => setStatusMessage("Failed to append feedback."),
  });

  const handleDrop = (files: File[]) => {
    if (files.length > 0) {
      const file = files[0];
      setUploadedFile(file);
      setUploadedImage(URL.createObjectURL(file));
      analyzeMutation.mutate({ file, notes });
    }
  };

  const handleReanalyze = () => {
    if (!uploadedFile) return;
    reanalyzeMutation.mutate({ file: uploadedFile, notes });
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Chart Analysis</h2>
        <p className="text-gray-500 mt-1">
          Upload a chart image to get SMC analysis and trade signals
        </p>
      </div>

      <div className="grid grid-cols-3 gap-6">
        <div className="col-span-2 space-y-4">
          {uploadedImage ? (
            <div className="card p-0 overflow-hidden">
              <img
                src={uploadedImage}
                alt="Uploaded chart"
                className="w-full h-auto max-h-[600px] object-contain bg-black"
              />
            </div>
          ) : (
            <CandlestickChart />
          )}

          <DropZone
            onDrop={handleDrop}
            accept={{ "image/*": [".png", ".jpg", ".jpeg", ".webp"] }}
            label="Drop a chart image to analyze"
            icon="image"
            multiple={false}
          />

          <div className="card space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-lg font-semibold">Your notes for this chart</h3>
              <button
                className="btn-primary text-sm"
                onClick={handleReanalyze}
                disabled={!uploadedFile || reanalyzeMutation.isPending}
              >
                {reanalyzeMutation.isPending ? "Re-analyzing..." : "Re-analyze with notes"}
              </button>
            </div>
            <p className="text-xs text-gray-500">
              Tell the model what was wrong or what to focus on. This is sent with the
              chart for this analysis.
            </p>
            <textarea
              className="w-full bg-surface-700 rounded p-2 text-sm min-h-[100px]"
              placeholder="e.g. Use 1H structure, ignore wicks, prefer SELL only when price rejects 1.350 supply zone."
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
            <div className="flex gap-2">
              <button
                className="btn-secondary text-sm"
                onClick={() =>
                  notes.trim() && appendFeedbackMutation.mutate(notes.trim())
                }
                disabled={!notes.trim() || appendFeedbackMutation.isPending}
                title="Append these notes to the persistent custom prompt"
              >
                Save as permanent guidance
              </button>
              <button
                className="btn-secondary text-sm"
                onClick={() => setNotes("")}
                disabled={!notes}
              >
                Clear
              </button>
            </div>
          </div>

          <div className="card space-y-3">
            <h3 className="text-lg font-semibold">Persistent custom prompt</h3>
            <p className="text-xs text-gray-500">
              This guidance is added to every future Qwen analysis until you change it.
            </p>
            <textarea
              className="w-full bg-surface-700 rounded p-2 text-sm min-h-[140px] font-mono"
              placeholder="Add any consistent trading style rules, risk preferences, or recurring corrections."
              value={savedGuidance}
              onChange={(e) => setSavedGuidance(e.target.value)}
            />
            <div className="flex gap-2">
              <button
                className="btn-primary text-sm"
                onClick={() => saveGuidanceMutation.mutate(savedGuidance)}
                disabled={saveGuidanceMutation.isPending}
              >
                {saveGuidanceMutation.isPending ? "Saving..." : "Save guidance"}
              </button>
              <input
                className="flex-1 bg-surface-700 rounded p-2 text-sm"
                placeholder="Quick correction to append (e.g. 'Don't trust BTC bias')"
                value={feedback}
                onChange={(e) => setFeedback(e.target.value)}
              />
              <button
                className="btn-secondary text-sm"
                onClick={() =>
                  feedback.trim() && appendFeedbackMutation.mutate(feedback.trim())
                }
                disabled={!feedback.trim() || appendFeedbackMutation.isPending}
              >
                Append
              </button>
            </div>
            {statusMessage && (
              <p className="text-xs text-gray-400">{statusMessage}</p>
            )}
          </div>
        </div>

        <div className="space-y-4">
          <PredictionPanel
            prediction={prediction}
            isLoading={analyzeMutation.isPending || reanalyzeMutation.isPending}
          />

          {prediction && (
            <button className="btn-primary w-full">Save as Test Trade</button>
          )}
        </div>
      </div>
    </div>
  );
}
