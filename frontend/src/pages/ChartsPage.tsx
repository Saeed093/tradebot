import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import CandlestickChart from "../components/charts/CandlestickChart";
import PredictionPanel from "../components/charts/PredictionPanel";
import DropZone from "../components/ingestion/DropZone";
import { analyzeChart } from "../api/client";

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

  const analyzeMutation = useMutation({
    mutationFn: (file: File) => analyzeChart(file),
    onSuccess: (res) => setPrediction(res.data),
  });

  const handleDrop = (files: File[]) => {
    if (files.length > 0) {
      const file = files[0];
      setUploadedImage(URL.createObjectURL(file));
      analyzeMutation.mutate(file);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold">Chart Analysis</h2>
        <p className="text-gray-500 mt-1">Upload a chart image to get SMC analysis and trade signals</p>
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
        </div>

        <div className="space-y-4">
          <PredictionPanel
            prediction={prediction}
            isLoading={analyzeMutation.isPending}
          />

          {prediction && (
            <button className="btn-primary w-full">
              Save as Test Trade
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
