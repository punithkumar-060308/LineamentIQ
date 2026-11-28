import React, { useEffect } from "react";
import { Pause, Play, Radio, RotateCcw } from "lucide-react";
import { useAppStore } from "../store/useAppStore";

export const SeismicTimeline: React.FC = () => {
  const { earthquakes, timelineYear, timelinePlaying, setTimelineYear, setTimelinePlaying, candidates } =
    useAppStore();

  useEffect(() => {
    if (!timelinePlaying) return;
    const id = window.setInterval(() => {
      const next = useAppStore.getState().timelineYear + 1;
      if (next > 2026) {
        setTimelineYear(1985);
      } else {
        setTimelineYear(next);
      }
    }, 320);
    return () => window.clearInterval(id);
  }, [timelinePlaying, setTimelineYear]);

  const activeEqs = earthquakes.filter((e) => e.properties.year <= timelineYear);
  const pulseEqIds = new Set(
    earthquakes
      .filter((e) => e.properties.year >= timelineYear - 1 && e.properties.year <= timelineYear)
      .map((e) => e.properties.id)
  );
  const litCandidates = candidates.filter((c) => c.earthquake_ids.some((id) => pulseEqIds.has(id))).length;

  return (
    <div className="pointer-events-auto glass-panel rounded-2xl px-4 py-2 flex items-center gap-4 w-[min(92vw,760px)]">
      <div className="flex items-center gap-1.5 shrink-0">
        <button
          onClick={() => setTimelinePlaying(!timelinePlaying)}
          className="h-8 w-8 rounded-xl bg-teal-500/20 hover:bg-teal-500/35 border border-teal-500/40 flex items-center justify-center text-teal-300"
          title="Play / Pause Seismic Time Machine"
        >
          {timelinePlaying ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
        </button>
        <button
          onClick={() => {
            setTimelinePlaying(false);
            setTimelineYear(2026);
          }}
          className="h-8 w-8 rounded-xl bg-slate-800/80 hover:bg-slate-700 border border-slate-700 flex items-center justify-center text-slate-300"
          title="Reset to full catalog (1985–2026)"
        >
          <RotateCcw className="w-3.5 h-3.5" />
        </button>
      </div>

      <div className="flex-1 min-w-0">
        <div className="flex items-center justify-between text-[11px] mb-1">
          <span className="font-semibold text-slate-200 flex items-center gap-1.5">
            <Radio className="w-3.5 h-3.5 text-rose-400" />
            Seismic Time Machine
          </span>
          <span className="font-mono text-teal-300">
            1985 – <b>{timelineYear}</b> • {activeEqs.length} events • {litCandidates} fault(s) energized
          </span>
        </div>
        <input
          type="range"
          min={1985}
          max={2026}
          value={timelineYear}
          onChange={(e) => setTimelineYear(Number(e.target.value))}
          className="w-full accent-teal-400 cursor-pointer h-1.5"
        />
      </div>
    </div>
  );
};
