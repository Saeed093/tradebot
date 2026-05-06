import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FileUp, FileText } from "lucide-react";
import {
  listResearchReports,
  uploadResearchReport,
  type ResearchUploadResponse,
} from "../../api/market";

const REPORT_LABELS: Record<string, string> = {
  morning_shout: "Morning Shout (KASB)",
  leverage_report: "Leverage Report (KTrade)",
  unknown: "Generic research note",
};

export default function ResearchUpload() {
  const qc = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [lastUpload, setLastUpload] = useState<ResearchUploadResponse | null>(null);
  const [dragOver, setDragOver] = useState(false);

  const reportsQuery = useQuery({
    queryKey: ["market-research"],
    queryFn: () => listResearchReports(10).then((r) => r.data),
    refetchInterval: 5 * 60 * 1000,
  });

  const uploadMutation = useMutation({
    mutationFn: (file: File) => uploadResearchReport(file).then((r) => r.data),
    onSuccess: (resp) => {
      setLastUpload(resp);
      qc.invalidateQueries({ queryKey: ["market-research"] });
      qc.invalidateQueries({ queryKey: ["market-snapshot"] });
    },
  });

  function handleFiles(list: FileList | null) {
    if (!list || !list.length) return;
    const file = list[0];
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      alert("Please upload a .pdf file (Morning Shout / Leverage Report).");
      return;
    }
    uploadMutation.mutate(file);
  }

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-semibold flex items-center gap-2">
          <FileText size={16} className="text-blue-400" />
          Brokerage Research
        </h3>
        <span className="text-[11px] text-gray-500">
          PDF parser (Morning Shout / Leverage Report)
        </span>
      </div>

      <div
        className={`rounded-lg border-2 border-dashed p-4 text-center text-xs transition-colors ${
          dragOver
            ? "border-blue-400 bg-blue-500/5 text-blue-300"
            : "border-surface-600 text-gray-500 hover:border-surface-500"
        }`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          handleFiles(e.dataTransfer.files);
        }}
      >
        <FileUp className="mx-auto mb-2 text-gray-500" size={20} />
        Drop a brokerage PDF here, or
        <button
          type="button"
          className="text-blue-400 underline mx-1"
          onClick={() => fileInputRef.current?.click()}
        >
          choose a file
        </button>
        <input
          ref={fileInputRef}
          type="file"
          accept="application/pdf"
          className="hidden"
          onChange={(e) => handleFiles(e.target.files)}
        />
        {uploadMutation.isPending && (
          <div className="mt-2 text-blue-300">Parsing PDF…</div>
        )}
        {uploadMutation.isError && (
          <div className="mt-2 text-rose-300">
            Upload failed — verify the PDF is a valid brokerage report.
          </div>
        )}
      </div>

      {lastUpload && (
        <div className="mt-3 rounded border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs">
          <div className="text-emerald-300 font-medium">
            Parsed: {REPORT_LABELS[lastUpload.report_type] ?? lastUpload.report_type}
          </div>
          <div className="text-gray-400 mt-1">
            {lastUpload.title}
            {lastUpload.report_date && (
              <span className="ml-1">
                · {new Date(lastUpload.report_date).toLocaleDateString()}
              </span>
            )}
          </div>
          {lastUpload.leverage_rows_saved > 0 && (
            <div className="text-emerald-200 mt-1">
              {lastUpload.leverage_rows_saved} leverage rows ingested into footprint engine.
            </div>
          )}
          <pre className="mt-2 max-h-40 overflow-auto whitespace-pre-wrap text-[10px] text-gray-400">
            {JSON.stringify(lastUpload.detected_sections, null, 2)}
          </pre>
        </div>
      )}

      <div className="mt-4">
        <h4 className="text-xs uppercase tracking-wider text-gray-500 mb-2">Recently uploaded</h4>
        {reportsQuery.isLoading ? (
          <div className="text-xs text-gray-500">Loading…</div>
        ) : !reportsQuery.data || reportsQuery.data.length === 0 ? (
          <div className="text-xs text-gray-500">
            No reports yet. Drop today's Morning Shout / Leverage Report above.
          </div>
        ) : (
          <ul className="space-y-1">
            {reportsQuery.data.slice(0, 8).map((r) => (
              <li
                key={r.id}
                className="flex items-center justify-between gap-2 text-xs px-2 py-1 rounded bg-surface-800/40"
              >
                <div className="flex-1 min-w-0">
                  <div className="text-gray-200 truncate">
                    {r.title ?? r.file_name ?? "(untitled)"}
                  </div>
                  <div className="text-[11px] text-gray-500">
                    {REPORT_LABELS[r.report_type] ?? r.report_type}
                    {r.report_date && (
                      <span className="ml-1">
                        · {new Date(r.report_date).toLocaleDateString()}
                      </span>
                    )}
                    <span className="ml-1">· uploaded {new Date(r.uploaded_at).toLocaleString()}</span>
                  </div>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
