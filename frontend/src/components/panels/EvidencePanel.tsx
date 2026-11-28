import React, { useState } from "react";
import { motion } from "framer-motion";
import {
  AlertTriangle,
  Box,
  Check,
  Edit3,
  GitMerge,
  Info,
  RotateCcw,
  Scissors,
  Undo2,
  X,
} from "lucide-react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../api/client";
import { useAppStore } from "../../store/useAppStore";
import type { CandidateFault } from "../../types";

const EvidenceConstellation: React.FC<{ cand: CandidateFault }> = ({ cand }) => {
  const [hovered, setHovered] = useState<string | null>(null);
  const cx = 140;
  const cy = 120;

  const nodes = [
    { key: "optical", label: "Optical", score: cand.optical_score, angleDeg: -90, color: "#38bdf8" },
    { key: "terrain", label: "Terrain", score: cand.terrain_score, angleDeg: -30, color: "#2dd4bf" },
    { key: "sar", label: "SAR", score: cand.sar_score, angleDeg: 30, color: "#818cf8" },
    { key: "seismicity", label: "Seismic", score: cand.seismicity_score, angleDeg: 90, color: "#fb7185" },
    { key: "drainage", label: "Streams", score: cand.drainage_offset_score, angleDeg: 150, color: "#34d399" },
    { key: "deform", label: "InSAR Proxy", score: cand.deformation_score, angleDeg: 210, color: "#fbbf24" },
  ];

  return (
    <div className="rounded-2xl bg-slate-950/75 border border-slate-800 p-3">
      <div className="flex items-center justify-between text-[11px] mb-1">
        <span className="font-semibold text-teal-300">Evidence Constellation</span>
        <span className="font-mono text-slate-400">Closer orbit = stronger signal</span>
      </div>
      <svg viewBox="0 0 280 240" className="w-full h-52">
        <circle cx={cx} cy={cy} r={36} fill="none" stroke="rgba(148,163,184,0.12)" strokeDasharray="3 3" />
        <circle cx={cx} cy={cy} r={68} fill="none" stroke="rgba(148,163,184,0.12)" strokeDasharray="3 3" />
        <circle cx={cx} cy={cy} r={96} fill="none" stroke="rgba(148,163,184,0.12)" />

        {nodes.map((n, i) => {
          const rad = (n.angleDeg * Math.PI) / 180;
          // Stronger score orbits closer to center
          const dist = 94 - n.score * 52;
          const x = cx + dist * Math.cos(rad);
          const y = cy + dist * Math.sin(rad);
          const r = 9 + n.score * 7;
          const isHov = hovered === n.key;
          return (
            <g
              key={n.key}
              onMouseEnter={() => setHovered(n.key)}
              onMouseLeave={() => setHovered(null)}
              className="cursor-pointer"
            >
              <motion.line
                x1={cx}
                y1={cy}
                x2={x}
                y2={y}
                stroke={n.color}
                strokeWidth={1 + n.score * 2.5}
                strokeOpacity={0.35 + n.score * 0.55}
                strokeDasharray="4 3"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ duration: 0.6, delay: i * 0.06 }}
              />
              <motion.circle
                cx={x}
                cy={y}
                r={r}
                fill={n.color}
                fillOpacity={0.22 + n.score * 0.45}
                stroke={n.color}
                strokeWidth={isHov ? 2.5 : 1.5}
                animate={{ scale: isHov ? 1.15 : 1 }}
              />
              <text
                x={x}
                y={y + 3}
                textAnchor="middle"
                fill="#f8fafc"
                fontSize="8.5"
                fontFamily="JetBrains Mono, monospace"
                fontWeight="bold"
              >
                {n.score.toFixed(2)}
              </text>
              <text
                x={x}
                y={y + r + 10}
                textAnchor="middle"
                fill="#cbd5e1"
                fontSize="8.5"
                fontFamily="Plus Jakarta Sans, sans-serif"
              >
                {n.label}
              </text>
            </g>
          );
        })}

        {/* Central Candidate Core */}
        <circle cx={cx} cy={cy} r={22} fill="#0f172a" stroke="#14b8a6" strokeWidth={2.5} />
        <text x={cx} y={cy - 2} textAnchor="middle" fill="#2dd4bf" fontSize="9" fontFamily="JetBrains Mono" fontWeight="bold">
          {cand.code}
        </text>
        <text x={cx} y={cy + 9} textAnchor="middle" fill="#e2e8f0" fontSize="8" fontFamily="JetBrains Mono">
          {cand.confidence.toFixed(2)}
        </text>
      </svg>
    </div>
  );
};

export const EvidencePanel: React.FC = () => {
  const {
    candidates,
    selectedCandidateId,
    setSelectedCandidateId,
    mergePartnerId,
    setMergePartnerId,
    editingCandidateId,
    setEditingCandidateId,
    splitMode,
    setSplitMode,
    activeRun,
    actorRole,
    actorName,
    lang,
    loadRunDetails,
    showToast,
    triggerFlyAlong,
  } = useAppStore();

  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);

  const cand = candidates.find((c) => c.id === selectedCandidateId) ?? candidates[0];
  if (!cand) {
    return <div className="text-xs text-slate-400 p-2">Select a candidate lineament on the map to inspect evidence.</div>;
  }

  const doAction = async (action: string) => {
    if (!activeRun) return;
    setBusy(true);
    try {
      await api.reviewCandidate(cand.id, {
        action,
        actor_name: actorName,
        actor_role: actorRole,
        notes: notes || undefined,
      });
      await loadRunDetails(activeRun.id);
      showToast(`Action '${action}' recorded in hash-chained ledger.`, "success");
      setNotes("");
    } catch (err) {
      showToast(`Review action blocked: ${String(err)}`, "error");
    } finally {
      setBusy(false);
    }
  };

  const handleMerge = async () => {
    if (!activeRun || !mergePartnerId) return;
    setBusy(true);
    try {
      const res = await api.mergeCandidates({
        run_id: activeRun.id,
        primary_candidate_id: cand.id,
        secondary_candidate_id: mergePartnerId,
        actor_name: actorName,
        actor_role: actorRole,
        notes: notes || "Merged collinear traces",
      });
      setMergePartnerId(null);
      setSelectedCandidateId(res.merged_candidate.id);
      await loadRunDetails(activeRun.id);
      showToast(`Merged into ${res.merged_candidate.code}`, "success");
    } catch (err) {
      showToast(`Merge error: ${String(err)}`, "error");
    } finally {
      setBusy(false);
    }
  };

  const mlImpData = Object.entries(activeRun?.ml_importances ?? {})
    .map(([k, v]) => ({
      feature: k.replace("_score", "").replace("_", " "),
      importance: Number((v * 100).toFixed(1)),
    }))
    .sort((a, b) => b.importance - a.importance)
    .slice(0, 6);

  return (
    <div className="space-y-3.5 text-xs">
      {/* Header & Mandatory Candidate Label */}
      <div className="rounded-2xl bg-slate-950/75 border border-slate-800 p-3">
        <div className="flex items-center justify-between gap-2">
          <span className="font-mono font-bold text-sm text-white">{cand.code}</span>
          <div className="flex items-center gap-1.5">
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-mono uppercase border ${
                cand.review_status === "accepted"
                  ? "bg-teal-500/20 border-teal-400 text-teal-300"
                  : cand.review_status === "rejected"
                  ? "bg-slate-700 border-slate-600 text-slate-300"
                  : "bg-sky-500/20 border-sky-400 text-sky-200"
              }`}
            >
              {cand.review_status}
            </span>
            <span
              title="Activity class is indicative only, NOT a seismic hazard determination."
              className="rounded-full bg-amber-500/15 border border-amber-500/35 px-2 py-0.5 text-[10px] text-amber-200 flex items-center gap-1"
            >
              <Info className="w-2.5 h-2.5" />
              {cand.activity_class.replace("_", " ")}
            </span>
          </div>
        </div>
        <div className="text-slate-200 font-medium mt-1">{cand.name}</div>
        {cand.anthropogenic_flag && (
          <div className="mt-2 rounded-lg bg-amber-500/15 border border-amber-500/40 px-2.5 py-1.5 text-[11px] text-amber-200 flex items-center gap-1.5">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
            Flagged non-geological: {cand.anthropogenic_reasons.join(", ")} (retained, never deleted)
          </div>
        )}
      </div>

      {/* Plain-English / Gujarati Explainability */}
      <div className="rounded-2xl bg-teal-950/25 border border-teal-500/30 p-3">
        <div className="text-[10px] uppercase tracking-wider text-teal-300 font-mono mb-1">
          {lang === "gu" ? "સરળ સમજૂતી (ગુજરાતી)" : "Plain-English Evidence Summary"}
        </div>
        <p className="text-slate-100 leading-relaxed">{lang === "gu" ? cand.explanation_gu : cand.explanation_en}</p>
      </div>

      {/* Evidence Constellation */}
      <EvidenceConstellation cand={cand} />

      {/* Dual Scoring Side-by-Side + Uncertainty */}
      <div className="grid grid-cols-2 gap-2">
        <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-2.5">
          <div className="text-[10px] text-slate-400">YAML Rule Score</div>
          <div className="text-lg font-mono font-bold text-teal-300">{cand.rule_score.toFixed(2)}</div>
        </div>
        <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-2.5">
          <div className="text-[10px] text-slate-400">Random Forest ML Score</div>
          <div className="text-lg font-mono font-bold text-sky-300">{cand.ml_score.toFixed(2)}</div>
        </div>
        <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-2.5">
          <div className="text-[10px] text-slate-400">Ensemble CI (90%)</div>
          <div className="text-xs font-mono text-slate-200 mt-0.5">
            {cand.ci_low.toFixed(2)} – {cand.ci_high.toFixed(2)} (±{cand.ci_half_width.toFixed(2)})
          </div>
        </div>
        <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-2.5">
          <div className="text-[10px] text-slate-400">Method Disagreement</div>
          <div
            className={`text-sm font-mono font-bold mt-0.5 ${
              cand.method_disagreement >= 0.14 ? "text-violet-300" : "text-slate-200"
            }`}
          >
            {cand.method_disagreement.toFixed(2)}
          </div>
        </div>
      </div>

      {/* ML Feature Importances */}
      <div className="rounded-2xl bg-slate-950/70 border border-slate-800 p-3">
        <div className="text-[11px] font-semibold text-slate-200 mb-2">ML Feature Importances (%)</div>
        <div className="h-32 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={mlImpData} layout="vertical" margin={{ left: 10, right: 10, top: 0, bottom: 0 }}>
              <XAxis type="number" hide />
              <YAxis type="category" dataKey="feature" width={85} tick={{ fill: "#94a3b8", fontSize: 10 }} />
              <Tooltip
                contentStyle={{ backgroundColor: "#0f172a", border: "1px solid #334155", fontSize: 11 }}
              />
              <Bar dataKey="importance" fill="#14b8a6" radius={[0, 4, 4, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* 3D Fly Along Button */}
      <button
        onClick={triggerFlyAlong}
        className="w-full rounded-xl bg-sky-500/20 hover:bg-sky-500/30 border border-sky-400/40 py-2 text-sky-200 font-semibold flex items-center justify-center gap-2 transition"
      >
        <Box className="w-4 h-4" /> Fly Along This Fault in 3D
      </button>

      {/* Role-Based Expert Review Actions */}
      <div className="rounded-2xl bg-slate-950/80 border border-slate-800 p-3 space-y-2.5">
        <div className="flex items-center justify-between text-[11px]">
          <span className="font-semibold text-slate-200">Expert Review ({actorRole.replace("_", " ")})</span>
          <span className="text-slate-400 font-mono">{cand.streams_present.join("+")}</span>
        </div>

        <input
          type="text"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          placeholder="Optional review / field justification note..."
          className="w-full rounded-xl bg-slate-900 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-100 focus:outline-none focus:border-teal-400"
        />

        {actorRole === "analyst" ? (
          <div className="grid grid-cols-2 gap-2">
            <button
              disabled={busy}
              onClick={() => doAction("propose_accept")}
              className="rounded-xl bg-teal-500/20 hover:bg-teal-500/35 border border-teal-500/40 py-1.5 text-teal-200 font-medium flex items-center justify-center gap-1"
            >
              <Check className="w-3.5 h-3.5" /> Propose Accept
            </button>
            <button
              disabled={busy}
              onClick={() => doAction("propose_reject")}
              className="rounded-xl bg-rose-500/20 hover:bg-rose-500/35 border border-rose-500/40 py-1.5 text-rose-200 font-medium flex items-center justify-center gap-1"
            >
              <X className="w-3.5 h-3.5" /> Propose Reject
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-2">
            <button
              disabled={busy}
              onClick={() => doAction("approve_accept")}
              className="rounded-xl bg-teal-500 hover:bg-teal-400 py-1.5 text-slate-950 font-semibold flex items-center justify-center gap-1"
            >
              <Check className="w-3.5 h-3.5" /> Approve Accept
            </button>
            <button
              disabled={busy}
              onClick={() => doAction("approve_reject")}
              className="rounded-xl bg-rose-500/25 hover:bg-rose-500/40 border border-rose-500/50 py-1.5 text-rose-200 font-semibold flex items-center justify-center gap-1"
            >
              <X className="w-3.5 h-3.5" /> Approve Reject
            </button>
          </div>
        )}

        {/* Geometry Editing, Split, Merge, Undo, Revert */}
        <div className="grid grid-cols-2 gap-1.5 pt-1">
          <button
            onClick={() => setEditingCandidateId(editingCandidateId === cand.id ? null : cand.id)}
            className={`rounded-lg px-2 py-1.5 border flex items-center justify-center gap-1 ${
              editingCandidateId === cand.id
                ? "bg-teal-500/25 border-teal-400 text-teal-200"
                : "bg-slate-900 border-slate-700 text-slate-300"
            }`}
          >
            <Edit3 className="w-3 h-3" /> {editingCandidateId === cand.id ? "Done Editing" : "Edit Vertices"}
          </button>
          <button
            onClick={() => setSplitMode(!splitMode)}
            className={`rounded-lg px-2 py-1.5 border flex items-center justify-center gap-1 ${
              splitMode ? "bg-amber-500/25 border-amber-400 text-amber-200" : "bg-slate-900 border-slate-700 text-slate-300"
            }`}
          >
            <Scissors className="w-3 h-3" /> {splitMode ? "Click Vertex..." : "Split Trace"}
          </button>
          <button
            disabled={busy}
            onClick={() => doAction("undo")}
            className="rounded-lg bg-slate-900 border border-slate-700 px-2 py-1.5 text-slate-300 hover:text-white flex items-center justify-center gap-1"
          >
            <Undo2 className="w-3 h-3" /> Undo
          </button>
          <button
            disabled={busy}
            onClick={() => doAction("revert_original")}
            className="rounded-lg bg-slate-900 border border-slate-700 px-2 py-1.5 text-slate-300 hover:text-white flex items-center justify-center gap-1"
          >
            <RotateCcw className="w-3 h-3" /> Revert Original
          </button>
        </div>

        {/* Merge Selector */}
        <div className="flex items-center gap-1.5 pt-1">
          <select
            value={mergePartnerId ?? ""}
            onChange={(e) => setMergePartnerId(e.target.value || null)}
            className="flex-1 rounded-lg bg-slate-900 border border-slate-700 px-2 py-1 text-[11px] text-slate-200"
          >
            <option value="">Merge with candidate...</option>
            {candidates
              .filter((other) => other.id !== cand.id)
              .map((other) => (
                <option key={other.id} value={other.id}>
                  {other.code} ({other.length_km.toFixed(1)} km)
                </option>
              ))}
          </select>
          <button
            disabled={!mergePartnerId || busy}
            onClick={handleMerge}
            className="rounded-lg bg-slate-800 hover:bg-teal-500/30 border border-slate-700 px-2.5 py-1 text-slate-200 disabled:opacity-40 flex items-center gap-1"
          >
            <GitMerge className="w-3 h-3" /> Merge
          </button>
        </div>
      </div>
    </div>
  );
};
