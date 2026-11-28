import React, { useEffect } from "react";
import { Command } from "cmdk";
import {
  Box,
  Compass,
  Eye,
  Flame,
  Layers,
  Radar,
  Shield,
  Sliders,
  Sparkles,
} from "lucide-react";
import { api } from "../api/client";
import { useAppStore } from "../store/useAppStore";

export const CommandPalette: React.FC = () => {
  const {
    cmdkOpen,
    setCmdkOpen,
    candidates,
    setSelectedCandidateId,
    setActiveTab,
    flyTo,
    triggerFlyAlong,
    setBlindSpotRadarOn,
    blindSpotRadarOn,
    setFaultLensOpen,
    faultLensOpen,
    setDisagreementMode,
    disagreementMode,
    setSiteShieldPinMode,
    setBenchmarkOpen,
    activeRun,
    actorName,
    actorRole,
    loadRunDetails,
    showToast,
  } = useAppStore();

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdkOpen(!useAppStore.getState().cmdkOpen);
      }
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      const k = e.key.toLowerCase();
      if (k === "f") setFaultLensOpen(!useAppStore.getState().faultLensOpen);
      if (k === "b") setBlindSpotRadarOn(!useAppStore.getState().blindSpotRadarOn);
      if (k === "l") setActiveTab("provenance");
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [setCmdkOpen, setFaultLensOpen, setBlindSpotRadarOn, setActiveTab]);

  if (!cmdkOpen) return null;

  const quickAccept = async () => {
    const cid = useAppStore.getState().selectedCandidateId;
    if (!cid || !activeRun) return;
    const action = actorRole === "senior_reviewer" ? "approve_accept" : "propose_accept";
    await api.reviewCandidate(cid, { action, actor_name: actorName, actor_role: actorRole });
    await loadRunDetails(activeRun.id);
    showToast(`Applied ${action}`, "success");
    setCmdkOpen(false);
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-start justify-center pt-24 p-4"
      onClick={() => setCmdkOpen(false)}
    >
      <div
        className="w-full max-w-lg glass-panel rounded-2xl overflow-hidden border-teal-500/40"
        onClick={(e) => e.stopPropagation()}
      >
        <Command className="text-slate-100">
          <Command.Input
            autoFocus
            placeholder="Jump to candidate, toggle 3D Fly-through, Fault Lens, or Site Shield..."
            className="w-full bg-transparent px-4 py-3 text-sm border-b border-slate-700/70 focus:outline-none"
          />
          <Command.List className="max-h-80 overflow-y-auto p-2 space-y-1 text-xs">
            <Command.Empty className="p-4 text-center text-slate-400">No matching commands.</Command.Empty>

            <Command.Group heading="Signature Tools" className="text-[10px] uppercase tracking-wider text-slate-400 px-2 py-1">
              <Command.Item
                onSelect={() => {
                  triggerFlyAlong();
                  setCmdkOpen(false);
                }}
                className="flex items-center gap-2 rounded-lg px-2.5 py-2 cursor-pointer hover:bg-teal-500/20"
              >
                <Box className="w-4 h-4 text-teal-400" /> 3D Terrain Fly-Through Along Selected Fault
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  setFaultLensOpen(!faultLensOpen);
                  setCmdkOpen(false);
                }}
                className="flex items-center gap-2 rounded-lg px-2.5 py-2 cursor-pointer hover:bg-teal-500/20"
              >
                <Eye className="w-4 h-4 text-sky-400" /> Toggle Fault Lens Magnifier (F)
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  setBlindSpotRadarOn(!blindSpotRadarOn);
                  setCmdkOpen(false);
                }}
                className="flex items-center gap-2 rounded-lg px-2.5 py-2 cursor-pointer hover:bg-teal-500/20"
              >
                <Radar className="w-4 h-4 text-amber-400" /> Toggle Blind-Spot Radar (B)
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  setDisagreementMode(!disagreementMode);
                  setCmdkOpen(false);
                }}
                className="flex items-center gap-2 rounded-lg px-2.5 py-2 cursor-pointer hover:bg-teal-500/20"
              >
                <Flame className="w-4 h-4 text-violet-400" /> Toggle Rule vs ML Disagreement Map
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  setSiteShieldPinMode(true);
                  setActiveTab("sites");
                  setCmdkOpen(false);
                }}
                className="flex items-center gap-2 rounded-lg px-2.5 py-2 cursor-pointer hover:bg-teal-500/20"
              >
                <Shield className="w-4 h-4 text-rose-400" /> Drop Site Shield Screening Pin
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  setActiveTab("sensitivity");
                  setCmdkOpen(false);
                }}
                className="flex items-center gap-2 rounded-lg px-2.5 py-2 cursor-pointer hover:bg-teal-500/20"
              >
                <Sliders className="w-4 h-4 text-teal-400" /> Open Sensitivity Lab
              </Command.Item>
              <Command.Item
                onSelect={() => {
                  setBenchmarkOpen(true);
                  setCmdkOpen(false);
                }}
                className="flex items-center gap-2 rounded-lg px-2.5 py-2 cursor-pointer hover:bg-teal-500/20"
              >
                <Sparkles className="w-4 h-4 text-amber-400" /> Open Judges&apos; Benchmark View
              </Command.Item>
              <Command.Item
                onSelect={quickAccept}
                className="flex items-center gap-2 rounded-lg px-2.5 py-2 cursor-pointer hover:bg-teal-500/20"
              >
                <Compass className="w-4 h-4 text-emerald-400" /> Accept / Propose Selected Candidate
              </Command.Item>
            </Command.Group>

            <Command.Group heading="Jump to Candidate" className="text-[10px] uppercase tracking-wider text-slate-400 px-2 py-1">
              {candidates.map((c) => (
                <Command.Item
                  key={c.id}
                  onSelect={() => {
                    setSelectedCandidateId(c.id);
                    setActiveTab("evidence");
                    const mid = c.geometry.coordinates[Math.floor(c.geometry.coordinates.length / 2)];
                    flyTo(mid[0], mid[1], 10.6, 40, 0);
                    setCmdkOpen(false);
                  }}
                  className="flex items-center justify-between rounded-lg px-2.5 py-2 cursor-pointer hover:bg-slate-800"
                >
                  <span className="flex items-center gap-2">
                    <Layers className="w-3.5 h-3.5 text-teal-400" />
                    <span className="font-mono">{c.code}</span> — {c.name}
                  </span>
                  <span className="font-mono text-slate-400">{c.confidence.toFixed(2)}</span>
                </Command.Item>
              ))}
            </Command.Group>
          </Command.List>
        </Command>
      </div>
    </div>
  );
};
