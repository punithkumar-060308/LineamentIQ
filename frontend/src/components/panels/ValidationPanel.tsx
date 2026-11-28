import React, { useEffect, useState } from "react";
import { Activity, CheckCircle2 } from "lucide-react";
import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../api/client";
import { useAppStore } from "../../store/useAppStore";
import type { ValidationMetrics } from "../../types";

export const ValidationPanel: React.FC = () => {
  const { activeRun } = useAppStore();
  const [toleranceM, setToleranceM] = useState(1500);
  const [metrics, setMetrics] = useState<ValidationMetrics | null>(activeRun?.validation ?? null);

  useEffect(() => {
    if (!activeRun) return;
    const t = window.setTimeout(async () => {
      try {
        const res = await api.getValidation(activeRun.id, toleranceM);
        setMetrics(res);
      } catch {
        // Keep cached metrics
      }
    }, 150);
    return () => window.clearTimeout(t);
  }, [activeRun, toleranceM]);

  if (!metrics) {
    return <div className="text-xs text-slate-400">Validation metrics loading...</div>;
  }

  return (
    <div className="space-y-3.5 text-xs">
      <div className="rounded-2xl bg-slate-950/75 border border-slate-800 p-3">
        <div className="flex items-center justify-between mb-2">
          <span className="font-semibold text-teal-300 flex items-center gap-1.5">
            <Activity className="w-4 h-4" /> Tolerance Buffer Slider
          </span>
          <span className="font-mono text-white font-bold">{toleranceM} m</span>
        </div>
        <input
          type="range"
          min={250}
          max={5000}
          step={250}
          value={toleranceM}
          onChange={(e) => setToleranceM(Number(e.target.value))}
          className="w-full accent-teal-400"
        />

        <div className="grid grid-cols-3 gap-2 mt-3 font-mono">
          <div className="rounded-xl bg-slate-900 p-2 text-center">
            <div className="text-[10px] text-slate-400">Precision</div>
            <div className="text-base font-bold text-teal-300">{metrics.precision.toFixed(2)}</div>
          </div>
          <div className="rounded-xl bg-slate-900 p-2 text-center">
            <div className="text-[10px] text-slate-400">Recall</div>
            <div className="text-base font-bold text-sky-300">{metrics.recall.toFixed(2)}</div>
          </div>
          <div className="rounded-xl bg-slate-900 p-2 text-center">
            <div className="text-[10px] text-slate-400">F1 Score</div>
            <div className="text-base font-bold text-emerald-300">{metrics.f1.toFixed(2)}</div>
          </div>
        </div>

        <div className="mt-2.5 flex justify-between text-[11px] font-mono text-slate-300">
          <span>Mean Dist: {metrics.mean_distance_m ?? "—"} m</span>
          <span>Mean Angle: {metrics.mean_angle_deg ?? "—"}°</span>
        </div>
      </div>

      {/* P / R / F1 Curve */}
      {metrics.curve && metrics.curve.length > 0 && (
        <div className="rounded-2xl bg-slate-950/75 border border-slate-800 p-3">
          <div className="font-semibold text-slate-200 mb-2">F1 vs. Buffer Tolerance (m)</div>
          <div className="h-36 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={metrics.curve}>
                <XAxis dataKey="tolerance_m" tick={{ fill: "#94a3b8", fontSize: 10 }} />
                <YAxis domain={[0, 1]} tick={{ fill: "#94a3b8", fontSize: 10 }} />
                <Tooltip contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", fontSize: 11 }} />
                <Line type="monotone" dataKey="f1" stroke="#14b8a6" strokeWidth={2.5} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="precision" stroke="#38bdf8" strokeWidth={1.5} />
                <Line type="monotone" dataKey="recall" stroke="#fbbf24" strokeWidth={1.5} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Ground-Truth Fault Breakdown & Geophysical Corroboration */}
      <div className="rounded-2xl bg-slate-950/75 border border-slate-800 p-3 space-y-2">
        <div className="font-semibold text-slate-200">Reference Fault &amp; Field Corroboration</div>
        <div className="flex justify-between text-[11px] font-mono text-sky-300">
          <span>Geophysical Lines Hit: {metrics.geophysical_corroborations}/{metrics.geophysical_total ?? 4}</span>
          <span>Field Points Hit: {metrics.field_point_hits}/{metrics.field_point_total ?? 12}</span>
        </div>
        <div className="space-y-1.5 pt-1">
          {metrics.matched_refs.map((r) => (
            <div key={r.code} className="flex items-center justify-between text-[11px]">
              <span className="text-slate-200 truncate max-w-[190px]">
                {r.name} {r.concealed && <span className="text-amber-300">(Concealed)</span>}
              </span>
              <span className="font-mono text-teal-300 flex items-center gap-1">
                <CheckCircle2 className="w-3 h-3" />
                {Math.round(r.recall_fraction * 100)}%
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
