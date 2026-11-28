import React from "react";
import { Compass, Navigation } from "lucide-react";
import { useAppStore } from "../../store/useAppStore";

export const NextLookPanel: React.FC = () => {
  const { recommendations, flyTo, setSelectedCandidateId } = useAppStore();

  return (
    <div className="space-y-3 text-xs">
      <div className="rounded-xl bg-amber-500/10 border border-amber-500/30 p-2.5 text-[11px] text-amber-200">
        <b>Next Best Look (Active-Learning EIG):</b> Ranked by Confidence × Uncertainty × Data Insufficiency × Site
        Proximity to tell ISR where to investigate next.
      </div>

      {recommendations.map((rec) => (
        <div
          key={rec.id}
          onClick={() => {
            if (rec.candidate_id) setSelectedCandidateId(rec.candidate_id);
            flyTo(rec.lon, rec.lat, 11.0, 50, 15);
          }}
          className="rounded-2xl bg-slate-950/70 border border-slate-800 hover:border-teal-400/60 p-3 cursor-pointer transition space-y-2"
        >
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="h-6 w-6 rounded-lg bg-amber-500/20 border border-amber-400/40 font-mono font-bold text-amber-300 flex items-center justify-center">
                #{rec.rank}
              </span>
              <span className="font-semibold text-slate-100 leading-snug">{rec.title}</span>
            </div>
            <span className="font-mono text-[11px] text-teal-300 shrink-0">EIG {rec.eig_score.toFixed(2)}</span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 text-[10px] font-mono">
            <span className="rounded-md bg-teal-500/15 border border-teal-500/35 px-2 py-0.5 text-teal-200">
              {rec.suggested_method}
            </span>
            <span className="rounded-md bg-slate-800 px-2 py-0.5 text-slate-300">
              Effort: {rec.effort_tier}
            </span>
          </div>

          <p className="text-[11px] text-slate-300 leading-relaxed">{rec.rationale}</p>

          <div className="flex items-center justify-between text-[10px] font-mono text-sky-300 pt-0.5">
            <span className="flex items-center gap-1">
              <Compass className="w-3 h-3" /> {rec.lat.toFixed(3)}°N, {rec.lon.toFixed(3)}°E
            </span>
            <span className="flex items-center gap-1">
              <Navigation className="w-3 h-3" /> Fly Camera
            </span>
          </div>
        </div>
      ))}
    </div>
  );
};
