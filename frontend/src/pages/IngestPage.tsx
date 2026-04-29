import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import DropZone from "../components/ingestion/DropZone";
import DatasetStats from "../components/ingestion/DatasetStats";
import { uploadCharts, uploadScripts, uploadHistory } from "../api/client";

export default function IngestPage() {
  const [pair, setPair] = useState("");
  const [timeframe, setTimeframe] = useState("");
  const [uploadStatus, setUploadStatus] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const chartMutation = useMutation({
    mutationFn: (files: File[]) => uploadCharts(files, pair || undefined, timeframe || undefined),
    onSuccess: (res) => {
      setUploadStatus(`Uploaded ${res.data.length} chart(s) successfully`);
      queryClient.invalidateQueries({ queryKey: ["datasetStats"] });
    },
    onError: () => setUploadStatus("Upload failed"),
  });

  const scriptMutation = useMutation({
    mutationFn: (files: File[]) => uploadScripts(files),
    onSuccess: (res) => {
      setUploadStatus(`Uploaded ${res.data.length} script(s) successfully`);
      queryClient.invalidateQueries({ queryKey: ["datasetStats"] });
    },
    onError: () => setUploadStatus("Upload failed"),
  });

  const historyMutation = useMutation({
    mutationFn: (files: File[]) => uploadHistory(files[0]),
    onSuccess: () => {
      setUploadStatus("Trade history uploaded successfully");
    },
    onError: () => setUploadStatus("Upload failed"),
  });

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h2 className="text-2xl font-bold">Data Ingestion</h2>
        <p className="text-gray-500 mt-1">Upload chart images, strategy scripts, and trade history for training</p>
      </div>

      <DatasetStats />

      {uploadStatus && (
        <div className="card bg-blue-500/10 border-blue-500/30 text-blue-300 text-sm">
          {uploadStatus}
        </div>
      )}

      <div className="card space-y-4">
        <h3 className="font-semibold">Chart Images</h3>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="text-xs text-gray-500 mb-1 block">Currency Pair</label>
            <input
              type="text"
              className="input-field"
              placeholder="e.g. EURUSD"
              value={pair}
              onChange={(e) => setPair(e.target.value)}
            />
          </div>
          <div>
            <label className="text-xs text-gray-500 mb-1 block">Timeframe</label>
            <select
              className="input-field"
              value={timeframe}
              onChange={(e) => setTimeframe(e.target.value)}
            >
              <option value="">Select...</option>
              <option value="M5">M5</option>
              <option value="M15">M15</option>
              <option value="H1">H1</option>
              <option value="H4">H4</option>
              <option value="D1">D1</option>
              <option value="W1">W1</option>
            </select>
          </div>
        </div>
        <DropZone
          onDrop={(files) => chartMutation.mutate(files)}
          accept={{ "image/*": [".png", ".jpg", ".jpeg", ".webp"] }}
          label="Drop TradingView chart screenshots here"
          icon="image"
        />
      </div>

      <div className="grid grid-cols-2 gap-6">
        <div className="card space-y-4">
          <h3 className="font-semibold">Strategy Scripts</h3>
          <DropZone
            onDrop={(files) => scriptMutation.mutate(files)}
            accept={{ "text/plain": [".pine", ".mq5", ".mq4"] }}
            label="Drop PineScript or MQ5 files"
            icon="code"
          />
        </div>

        <div className="card space-y-4">
          <h3 className="font-semibold">MT5 Trade History</h3>
          <DropZone
            onDrop={(files) => historyMutation.mutate(files)}
            accept={{ "text/csv": [".csv"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [".xlsx"] }}
            label="Drop MT5 trade history CSV/XLSX"
            icon="file"
            multiple={false}
          />
        </div>
      </div>
    </div>
  );
}
