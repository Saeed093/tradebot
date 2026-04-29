import { Radio, AlertTriangle } from "lucide-react";

export default function LivePage() {
  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h2 className="text-2xl font-bold">Live Trading</h2>
        <p className="text-gray-500 mt-1">Real-time MT5 integration (Phase 4)</p>
      </div>

      <div className="card border-amber-500/30 bg-amber-500/5">
        <div className="flex items-start gap-3">
          <AlertTriangle size={20} className="text-amber-400 mt-0.5" />
          <div>
            <h3 className="font-semibold text-amber-300">Not Yet Active</h3>
            <p className="text-sm text-gray-400 mt-1">
              Live trading will be enabled after the model has been trained and validated on test data.
              Complete these steps first:
            </p>
            <ol className="text-sm text-gray-400 mt-3 space-y-1 list-decimal list-inside">
              <li>Upload and annotate at least 200 chart images</li>
              <li>Train the model (minimum 3 epochs)</li>
              <li>Achieve &gt;55% win rate on test predictions</li>
              <li>Run paper trading on MT5 demo account</li>
            </ol>
          </div>
        </div>
      </div>

      <div className="card opacity-50 pointer-events-none">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold flex items-center gap-2">
            <Radio size={18} />
            Connection Status
          </h3>
          <span className="text-xs bg-red-500/20 text-red-400 px-2 py-1 rounded">Disconnected</span>
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="text-xs text-gray-500 mb-1 block">MT5 Account</label>
            <input type="text" className="input-field" placeholder="Account number" disabled />
          </div>
          <div>
            <label className="text-xs text-gray-500 mb-1 block">Server</label>
            <input type="text" className="input-field" placeholder="Broker server" disabled />
          </div>
        </div>
      </div>

      <div className="card opacity-50 pointer-events-none">
        <h3 className="font-semibold mb-4">Risk Management</h3>
        <div className="grid grid-cols-3 gap-4">
          <div>
            <label className="text-xs text-gray-500 mb-1 block">Risk per Trade (%)</label>
            <input type="number" className="input-field" value="1" disabled />
          </div>
          <div>
            <label className="text-xs text-gray-500 mb-1 block">Max Daily Loss ($)</label>
            <input type="number" className="input-field" value="100" disabled />
          </div>
          <div>
            <label className="text-xs text-gray-500 mb-1 block">Cooldown (minutes)</label>
            <input type="number" className="input-field" value="30" disabled />
          </div>
        </div>
      </div>
    </div>
  );
}
