import React from "react";
import { AlertTriangle, CheckCircle2, Eye, GitMerge, ShieldAlert } from "lucide-react";
import { useAppStore } from "../../store/useAppStore";

export const CandidatesPanel: React.FC = () => {
  const {
    candidates,
    selectedCandidateId,
    setSelectedCandidateId,
    setActiveTab,
    filteredCandidateIds,
    sensitivityMap,
    disagreementMode,
    flyTo,
  } = useAppStore();

  const visible = filteredCandidateIds
    ? candidates.filter((c) => filteredCandidateIds.includes(c.id))
    : candidates;

  return (
    <div className="space-y-2.5 text-xs">
      <div className="flex items-center justify-between text-[11px] text-slate-400">
        <span>Showing {visible.length} of {candidates.length} detections</span>
        <span className="font-mono text-amber-300">
          {candidates.filter((c) => c.anthropogenic_flag).length} flagged non-geo
        </span>
      </div>

      {visible.length === 0 && (
        <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 text-center text-slate-400">
          No candidates match the active filter chips.
        </div>
      )}

      {visible.map((c) => {
        const selected = c.id === selectedCandidateId;
        const sens = sensitivityMap[c.id];
        const statusColor =
          c.review_status === "accepted"
            ? "bg-teal-500/20 text-teal-300 border-teal-500/40"
            : c.review_status === "rejected"
            ? "bg-slate-700/40 text-slate-400 border-slate-600"
            : "bg-sky-500/15 text-sky-300 border-sky-500/35";

        return (
          <div
            key={c.id}
            onClick={() => {
              setSelectedCandidateId(c.id);
              setActiveTab("evidence");
              const mid = c.geometry.coordinates[Math.floor(c.geometry.coordinates.length / 2)];
              flyTo(mid[0], mid[1], 10.4, 30, 0);
            }}
            className={`rounded-2xl p-3 border cursor-pointer transition ${
              selected
                ? "bg-teal-500/15 border-teal-400 shadow-lg"
                : "bg-slate-950/55 border-slate-800 hover:border-slate-600"
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <div className="font-mono font-bold text-slate-100 flex items-center gap-1.5">
                {c.code}
                {c.anthropogenic_flag && (
                  <span className="inline-flex items-center gap-1 rounded bg-amber-500/20 border border-amber-500/40 px-1.5 py-0.5 text-[10px] text-amber-300">
                    <AlertTriangle className="w-2.5 h-2.5" /> NON-GEO FLAG
                  </span>
                )}
                {sens?.robust && (
                  <span className="inline-flex items-center gap-0.5 rounded bg-emerald-500/20 border border-emerald-500/40 px-1.5 py-0.5 text-[10px] text-emerald-300">
                    ROBUST
                  </span>
                )}
              </div>
              <span className={`rounded-full border px-2 py-0.5 text-[10px] uppercase font-mono ${statusColor}`}>
                {c.review_status}
              </span>
            </div>

            <div className="mt-1 text-slate-200 font-medium truncate">{c.name}</div>

            <div className="mt-2 grid grid-cols-3 gap-1.5 text-[11px] font-mono">
              <div className="rounded-lg bg-slate-900/80 px-2 py-1">
                <span className="text-slate-400">Conf </span>
                <span className="text-teal-300 font-bold">{c.confidence.toFixed(2)}</span>
                <span className="text-slate-500 text-[10px]"> ±{c.ci_half_width.toFixed(2)}</span>
              </div>
              <div className="rounded-lg bg-slate-900/80 px-2 py-1">
                <span className="text-slate-400">Streams </span>
                <span className="text-sky-300 font-bold">{c.stream_count}/3</span>
              </div>
              <div className="rounded-lg bg-slate-900/80 px-2 py-1">
                <span className="text-slate-400">Len </span>
                <span className="text-slate-200">{c.length_km.toFixed(1)} km</span>
              </div>
            </div>

            <div className="mt-2 flex items-center justify-between text-[10px] text-slate-400">
              <span>
                Indicative: <b className="text-slate-200">{c.activity_class.replace("_", " ")}</b>
              </span>
              {disagreementMode || c.method_disagreement >= 0.14 ? (
                <span className="text-violet-300 font-mono">
                  Δ Rule/ML: {c.method_disagreement.toFixed(2)}
                </span>
              ) : (
                <span className="inline-flex items-center gap-1 text-teal-400">
                  <Eye className="w-3 h-3" /> Inspect Evidence
                </span>
              )}
            </div>

            {c.proposed_status && c.review_status === "candidate" && (
              <div className="mt-1.5 flex items-center gap-1 text-[10px] text-sky-300">
                <CheckCircle2 className="w-3 h-3" /> Analyst proposed: {c.proposed_status} (awaiting Senior Reviewer)
              </div>
            )}
          </div>
        );
      })}

      <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-2.5 text-[11px] text-amber-200 flex items-start gap-2">
        <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
        <span>
          Anthropogenic features (roads/canals) are flagged rather than deleted for full auditability.
        </span>
      </div>
      <div className="text-[10px] text-slate-500 flex items-center gap-1 px-1">
        <GitMerge className="w-3 h-3" /> Click any candidate to open Evidence Constellation &amp; Review controls.
      </div>
    </div>
  );
};
