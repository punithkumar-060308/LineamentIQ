import React, { useEffect, useState } from "react";
import { GitCompare, ShieldCheck, Sliders } from "lucide-react";
import { api } from "../../api/client";
import { useAppStore } from "../../store/useAppStore";

const WEIGHT_LABELS: { key: string; label: string }[] = [
  { key: "terrain_score", label: "Terrain Scarp" },
  { key: "sar_score", label: "SAR Backscatter" },
  { key: "optical_score", label: "Optical Contrast" },
  { key: "stream_agreement", label: "Stream Agreement" },
  { key: "scale_persistence", label: "Multi-Scale Persistence" },
  { key: "scarp_sharpness", label: "Scarp Sharpness" },
  { key: "drainage_offset_score", label: "Drainage Offset" },
  { key: "seismicity_score", label: "Seismicity Alignment" },
  { key: "deformation_score", label: "Deformation Proxy" },
];

export const SensitivityPanel: React.FC = () => {
  const { activeRun, runs, setSensitivityMap, sensitivityMap, setCompareDiff, compareDiff, showToast } =
    useAppStore();

  const [weights, setWeights] = useState<Record<string, number>>({
    terrain_score: 0.22,
    optical_score: 0.16,
    sar_score: 0.18,
    stream_agreement: 0.14,
    scale_persistence: 0.08,
    scarp_sharpness: 0.07,
    drainage_offset_score: 0.06,
    seismicity_score: 0.05,
    deformation_score: 0.04,
  });
  const [penalty, setPenalty] = useState(0.42);
  const [threshold, setThreshold] = useState(0.45);
  const [surviving, setSurviving] = useState<number | null>(null);
  const [compareRunB, setCompareRunB] = useState<string>("");

  useEffect(() => {
    if (!activeRun) return;
    const timer = window.setTimeout(async () => {
      try {
        const res = await api.runSensitivity(activeRun.id, {
          weights,
          anthropogenic_penalty: penalty,
          confidence_threshold: threshold,
        });
        setSurviving(res.surviving_count);
        setSensitivityMap(res.items);
      } catch {
        // Ignore transient debounced error
      }
    }, 180);
    return () => window.clearTimeout(timer);
  }, [activeRun, weights, penalty, threshold, setSensitivityMap]);

  const handleCompare = async () => {
    if (!activeRun || !compareRunB) return;
    try {
      const res = await api.compareRuns(activeRun.id, compareRunB);
      setCompareDiff({
        addedIds: res.added_in_b.map((c) => c.id),
        removedLines: res.removed_from_a,
        summary: res.summary,
      });
      showToast(
        `Run Compare: ${res.summary.matched_count} matched, ${res.summary.added_count} added, ${res.summary.removed_count} removed`,
        "info"
      );
    } catch (err) {
      showToast(`Compare failed: ${String(err)}`, "error");
    }
  };

  const sensItems = Object.values(sensitivityMap);

  return (
    <div className="space-y-4 text-xs">
      <div className="rounded-2xl bg-slate-950/75 border border-slate-800 p-3">
        <div className="flex items-center justify-between mb-2">
          <span className="font-semibold text-teal-300 flex items-center gap-1.5">
            <Sliders className="w-4 h-4" /> Sensitivity Lab (Live Rescoring)
          </span>
          <span className="font-mono text-slate-200">
            {surviving ?? "—"} surviving ≥ {threshold.toFixed(2)}
          </span>
        </div>

        <div className="mb-3">
          <div className="flex justify-between text-[11px] text-slate-300">
            <span>Display Confidence Threshold</span>
            <span className="font-mono text-teal-300">{threshold.toFixed(2)}</span>
          </div>
          <input
            type="range"
            min={0.2}
            max={0.85}
            step={0.01}
            value={threshold}
            onChange={(e) => setThreshold(Number(e.target.value))}
            className="w-full accent-teal-400"
          />
        </div>

        <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
          {WEIGHT_LABELS.map((w) => (
            <div key={w.key}>
              <div className="flex justify-between text-[11px] text-slate-400">
                <span>{w.label}</span>
                <span className="font-mono text-slate-200">{(weights[w.key] ?? 0).toFixed(2)}</span>
              </div>
              <input
                type="range"
                min={0}
                max={0.5}
                step={0.01}
                value={weights[w.key] ?? 0}
                onChange={(e) => setWeights({ ...weights, [w.key]: Number(e.target.value) })}
                className="w-full accent-sky-400 h-1.5"
              />
            </div>
          ))}

          <div>
            <div className="flex justify-between text-[11px] text-amber-300">
              <span>Anthropogenic Penalty</span>
              <span className="font-mono">{penalty.toFixed(2)}</span>
            </div>
            <input
              type="range"
              min={0}
              max={0.8}
              step={0.02}
              value={penalty}
              onChange={(e) => setPenalty(Number(e.target.value))}
              className="w-full accent-amber-400 h-1.5"
            />
          </div>
        </div>
      </div>

      {/* Survival & Robustness Badges */}
      <div className="rounded-2xl bg-slate-950/70 border border-slate-800 p-3 space-y-1.5">
        <div className="text-[11px] font-semibold text-slate-200 mb-1">Candidate Survival &amp; Robustness</div>
        {sensItems.slice(0, 8).map((it) => (
          <div key={it.candidate_id} className="flex items-center justify-between font-mono text-[11px]">
            <span className={it.survives ? "text-slate-100" : "text-slate-500 line-through"}>{it.code}</span>
            <div className="flex items-center gap-2">
              <span className="text-slate-400">
                {it.base_score.toFixed(2)} → <b className="text-teal-300">{it.new_score.toFixed(2)}</b>
              </span>
              {it.robust && (
                <span className="inline-flex items-center gap-0.5 rounded bg-emerald-500/20 px-1.5 py-0.5 text-[9px] text-emerald-300">
                  <ShieldCheck className="w-2.5 h-2.5" /> ROBUST
                </span>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Run Compare */}
      <div className="rounded-2xl bg-slate-950/75 border border-slate-800 p-3 space-y-2">
        <div className="font-semibold text-sky-300 flex items-center gap-1.5">
          <GitCompare className="w-4 h-4" /> Run Compare (Diff Two Runs)
        </div>
        <div className="flex gap-1.5">
          <select
            value={compareRunB}
            onChange={(e) => setCompareRunB(e.target.value)}
            className="flex-1 rounded-xl bg-slate-900 border border-slate-700 px-2 py-1.5 text-[11px] text-slate-200"
          >
            <option value="">Select run to diff against...</option>
            {runs
              .filter((r) => r.id !== activeRun?.id && r.status === "completed")
              .map((r) => (
                <option key={r.id} value={r.id}>
                  {r.id} (seed {r.seed})
                </option>
              ))}
          </select>
          <button
            disabled={!compareRunB}
            onClick={handleCompare}
            className="rounded-xl bg-sky-500/20 hover:bg-sky-500/35 border border-sky-400/40 px-3 py-1.5 text-sky-200 disabled:opacity-40"
          >
            Diff
          </button>
        </div>
        {compareDiff && (
          <div className="flex items-center justify-between text-[11px] font-mono text-slate-300 pt-1">
            <span>
              Matched: {compareDiff.summary.matched_count} • Added: {compareDiff.summary.added_count} • Removed:{" "}
              {compareDiff.summary.removed_count}
            </span>
            <button onClick={() => setCompareDiff(null)} className="text-rose-300 underline">
              Clear
            </button>
          </div>
        )}
      </div>
    </div>
  );
};
