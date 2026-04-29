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

interface PredictionPanelProps {
  prediction: Prediction | null;
  isLoading?: boolean;
}

export default function PredictionPanel({ prediction, isLoading }: PredictionPanelProps) {
  if (isLoading) {
    return (
      <div className="card space-y-3 animate-pulse">
        <div className="h-4 bg-surface-700 rounded w-1/3" />
        <div className="h-4 bg-surface-700 rounded w-2/3" />
        <div className="h-4 bg-surface-700 rounded w-1/2" />
      </div>
    );
  }

  if (!prediction) {
    return (
      <div className="card text-center text-gray-500 py-8">
        <p>Upload a chart and click &quot;Analyze&quot; to get predictions</p>
      </div>
    );
  }

  const biasColor = prediction.bias === "bullish" ? "text-accent-buy" : "text-accent-sell";

  return (
    <div className="card space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-lg font-semibold">Model Prediction</h3>
        {prediction.confidence !== null && prediction.confidence > 0 && (
          <span className="text-xs bg-surface-700 px-2 py-1 rounded">
            Confidence: {(prediction.confidence * 100).toFixed(0)}%
          </span>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <p className="text-xs text-gray-500">Bias</p>
          <p className={`font-bold capitalize ${biasColor}`}>{prediction.bias || "N/A"}</p>
        </div>
        <div>
          <p className="text-xs text-gray-500">Type</p>
          <p className="font-bold">{prediction.trade_type || "N/A"}</p>
        </div>
        <div>
          <p className="text-xs text-gray-500">Entry</p>
          <p className="font-mono">{prediction.entry_price?.toFixed(5) || "-"}</p>
        </div>
        <div>
          <p className="text-xs text-gray-500">Stop Loss</p>
          <p className="font-mono text-accent-sell">{prediction.stop_loss?.toFixed(5) || "-"}</p>
        </div>
        <div>
          <p className="text-xs text-gray-500">Take Profit</p>
          <p className="font-mono text-accent-buy">{prediction.take_profit?.toFixed(5) || "-"}</p>
        </div>
      </div>

      {prediction.zones.length > 0 && (
        <div>
          <p className="text-xs text-gray-500 mb-2">Identified Zones</p>
          <div className="space-y-1">
            {prediction.zones.map((zone, i) => (
              <div key={i} className="flex items-center justify-between text-xs bg-surface-700 px-2 py-1.5 rounded">
                <span className="capitalize">{zone.type.replace("_", " ")}</span>
                <span className="font-mono text-gray-400">
                  {zone.price_start.toFixed(5)} - {zone.price_end.toFixed(5)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div>
        <p className="text-xs text-gray-500 mb-1">Reasoning</p>
        <p className="text-sm text-gray-300 whitespace-pre-wrap">{prediction.reasoning}</p>
      </div>
    </div>
  );
}
