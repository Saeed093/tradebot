import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { getTrainingRuns, getModels, startTraining, getDatasetStats } from "../api/client";
import { Brain, Play, CheckCircle, XCircle, Clock } from "lucide-react";

export default function TrainingPage() {
  const [epochs, setEpochs] = useState(5);
  const queryClient = useQueryClient();

  const { data: stats } = useQuery({
    queryKey: ["datasetStats"],
    queryFn: () => getDatasetStats().then((r) => r.data),
  });

  const { data: runs, isLoading: runsLoading } = useQuery({
    queryKey: ["trainingRuns"],
    queryFn: () => getTrainingRuns().then((r) => r.data),
  });

  const { data: models } = useQuery({
    queryKey: ["models"],
    queryFn: () => getModels().then((r) => r.data),
  });

  const trainMutation = useMutation({
    mutationFn: () => startTraining({ config: { epochs }, total_epochs: epochs }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["trainingRuns"] });
    },
  });

  const statusIcon = (status: string) => {
    switch (status) {
      case "completed":
        return <CheckCircle size={16} className="text-green-400" />;
      case "failed":
        return <XCircle size={16} className="text-red-400" />;
      case "running":
        return <Play size={16} className="text-blue-400" />;
      default:
        return <Clock size={16} className="text-gray-400" />;
    }
  };

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h2 className="text-2xl font-bold">Training</h2>
        <p className="text-gray-500 mt-1">Fine-tune the model on your annotated dataset</p>
      </div>

      <div className="grid grid-cols-3 gap-4">
        <div className="card">
          <p className="text-xs text-gray-500">Annotated Samples</p>
          <p className="text-2xl font-bold mt-1">{stats?.annotated_charts ?? 0}</p>
        </div>
        <div className="card">
          <p className="text-xs text-gray-500">Model Versions</p>
          <p className="text-2xl font-bold mt-1">{models?.length ?? 0}</p>
        </div>
        <div className="card">
          <p className="text-xs text-gray-500">Training Runs</p>
          <p className="text-2xl font-bold mt-1">{runs?.length ?? 0}</p>
        </div>
      </div>

      <div className="card space-y-4">
        <h3 className="font-semibold flex items-center gap-2">
          <Brain size={18} />
          Start New Training
        </h3>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="text-xs text-gray-500 mb-1 block">Epochs</label>
            <input
              type="number"
              className="input-field"
              value={epochs}
              onChange={(e) => setEpochs(Number(e.target.value))}
              min={1}
              max={20}
            />
          </div>
          <div>
            <label className="text-xs text-gray-500 mb-1 block">Base Model</label>
            <input
              type="text"
              className="input-field"
              value="Qwen2.5-VL-7B-Instruct"
              readOnly
            />
          </div>
        </div>
        <button
          className="btn-primary"
          onClick={() => trainMutation.mutate()}
          disabled={trainMutation.isPending || (stats?.annotated_charts ?? 0) === 0}
        >
          {trainMutation.isPending ? "Starting..." : "Start Training"}
        </button>
        {(stats?.annotated_charts ?? 0) === 0 && (
          <p className="text-xs text-amber-400">Annotate some charts first before training</p>
        )}
      </div>

      <div className="card">
        <h3 className="font-semibold mb-4">Training History</h3>
        {runsLoading ? (
          <div className="animate-pulse h-20" />
        ) : runs?.length === 0 ? (
          <p className="text-gray-500 text-sm">No training runs yet</p>
        ) : (
          <div className="space-y-2">
            {runs?.map((run: Record<string, unknown>) => (
              <div
                key={run.id as string}
                className="flex items-center justify-between bg-surface-700 px-4 py-3 rounded-lg"
              >
                <div className="flex items-center gap-3">
                  {statusIcon(run.status as string)}
                  <div>
                    <p className="text-sm font-medium">{(run.id as string).slice(0, 8)}...</p>
                    <p className="text-xs text-gray-500">
                      Epoch {run.current_epoch as number}/{run.total_epochs as number}
                    </p>
                  </div>
                </div>
                <div className="text-right">
                  <p className="text-xs text-gray-400">
                    Loss: {(run.current_loss as number)?.toFixed(4) ?? "N/A"}
                  </p>
                  <p className="text-xs text-gray-500 capitalize">{run.status as string}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
