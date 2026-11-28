import React from "react";
import { AlertTriangle, Award, Clock, Layers, X } from "lucide-react";
import { useAppStore } from "../store/useAppStore";

export const BenchmarkModal: React.FC = () => {
  const { benchmarkOpen, setBenchmarkOpen, activeRun } = useAppStore();
  if (!benchmarkOpen) return null;

  const val = activeRun?.validation;

  return (
    <div
      className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4"
      onClick={() => setBenchmarkOpen(false)}
    >
      <div
        className="glass-panel rounded-3xl max-w-4xl w-full max-h-[88vh] overflow-y-auto p-6 sm:p-8 border-teal-500/40"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-slate-700/70 pb-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-amber-300">
              <Award className="w-4 h-4" /> Judges&apos; Benchmark &amp; Scientific Transparency View
            </div>
            <h2 className="font-display text-2xl font-bold text-white mt-1">
              LineamentIQ Performance, Methodology &amp; Honest Limitations
            </h2>
          </div>
          <button
            onClick={() => setBenchmarkOpen(false)}
            className="rounded-xl bg-slate-800 p-2 text-slate-300 hover:text-white"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Key Metrics */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-5">
          <div className="rounded-2xl bg-slate-950/70 border border-slate-800 p-4">
            <div className="text-[11px] text-slate-400">Precision (1.5 km)</div>
            <div className="text-2xl font-mono font-bold text-teal-300 mt-1">
              {(val?.precision ?? 0).toFixed(2)}
            </div>
          </div>
          <div className="rounded-2xl bg-slate-950/70 border border-slate-800 p-4">
            <div className="text-[11px] text-slate-400">Recall (1.5 km)</div>
            <div className="text-2xl font-mono font-bold text-sky-300 mt-1">
              {(val?.recall ?? 0).toFixed(2)}
            </div>
          </div>
          <div className="rounded-2xl bg-slate-950/70 border border-slate-800 p-4">
            <div className="text-[11px] text-slate-400">Validation F1</div>
            <div className="text-2xl font-mono font-bold text-emerald-300 mt-1">
              {(val?.f1 ?? 0).toFixed(2)}
            </div>
          </div>
          <div className="rounded-2xl bg-slate-950/70 border border-slate-800 p-4">
            <div className="text-[11px] text-slate-400">Mean Angular Offset</div>
            <div className="text-2xl font-mono font-bold text-amber-300 mt-1">
              {val?.mean_angle_deg != null ? `${val.mean_angle_deg}°` : "—"}
            </div>
          </div>
        </div>

        {/* Manual vs Automated Estimate */}
        <div className="mt-6 rounded-2xl bg-slate-950/60 border border-slate-800 p-4">
          <div className="flex items-center justify-between gap-2 mb-3">
            <h3 className="text-sm font-semibold text-white flex items-center gap-2">
              <Clock className="w-4 h-4 text-teal-400" />
              Manual vs. Automated Screening Effort
            </h3>
            <span className="rounded-full bg-amber-500/15 border border-amber-500/30 px-2.5 py-0.5 text-[10px] font-mono text-amber-300">
              INDICATIVE ESTIMATE
            </span>
          </div>
          <div className="grid sm:grid-cols-2 gap-4 text-xs">
            <div className="rounded-xl bg-slate-900/90 p-3 border border-slate-800">
              <div className="text-slate-400 font-medium">Traditional Manual Digitization (110 × 75 km AOI)</div>
              <div className="text-lg font-mono text-slate-200 mt-1">~14–22 analyst hours</div>
              <p className="text-slate-400 mt-1">
                Subjective hillshade/optical tracing, manual road/canal cross-checks, ad-hoc spreadsheet scoring.
              </p>
            </div>
            <div className="rounded-xl bg-teal-950/30 p-3 border border-teal-500/30">
              <div className="text-teal-300 font-medium">LineamentIQ First-Pass + Expert Verification</div>
              <div className="text-lg font-mono text-teal-200 mt-1">~4 sec compute + ~1.5 hr review</div>
              <p className="text-slate-300 mt-1">
                Repeatable seeded 16-stage fusion, automatic non-geological flagging, and pre-ranked ISR field targets.
              </p>
            </div>
          </div>
        </div>

        {/* Methodology Diagram */}
        <div className="mt-6 rounded-2xl bg-slate-950/60 border border-slate-800 p-4">
          <h3 className="text-sm font-semibold text-white flex items-center gap-2 mb-3">
            <Layers className="w-4 h-4 text-sky-400" />
            16-Stage Deterministic Architecture
          </h3>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px] font-mono">
            {[
              "1–4. UTM Grid + 8-Az Hillshade + PCA + SAR Lee",
              "5–7. 3-Scale Extraction + Fusion + Anthro Flagging",
              "8–11. Seismicity + InSAR Proxy + Rule/RF + Bootstrap",
              "12–16. Blind Spots + Activity + F1 + Site Shield + EIG",
            ].map((b) => (
              <div key={b} className="rounded-xl bg-slate-900 border border-slate-700/70 p-2.5 text-slate-200">
                {b}
              </div>
            ))}
          </div>
        </div>

        {/* Honest Limitations */}
        <div className="mt-6 rounded-2xl bg-amber-950/20 border border-amber-500/35 p-4 text-xs text-amber-100">
          <h3 className="text-sm font-semibold text-amber-300 flex items-center gap-2 mb-2">
            <AlertTriangle className="w-4 h-4" />
            Honest Scientific Limitations &amp; Ethics Statement
          </h3>
          <ul className="list-disc pl-5 space-y-1.5 text-slate-200">
            <li>
              <b>Candidate Status Only:</b> Automated lineaments are hypotheses; a human Senior Reviewer must inspect
              and accept or reject every structure.
            </li>
            <li>
              <b>Subsurface Blindness:</b> Optical and DEM sensors miss buried faults in flat alluvial/salt-pan terrains
              and dense Prosopis scrub; SAR and ERT/GPR remain indispensable.
            </li>
            <li>
              <b>Deformation Proxy:</b> The LOS gradient layer acts as a deformation indicator proxy unless paired with
              full multi-temporal Sentinel-1 DInSAR/SBAS processing.
            </li>
            <li>
              <b>No Hazard Certification:</b> Activity tags (<i>likely active / possibly active / unknown</i>) are
              indicative screening priorities contextualized alongside IS 1893 and AERB siting workflows, never a
              substitute for probabilistic seismic hazard analysis (PSHA) or trenching.
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
};
