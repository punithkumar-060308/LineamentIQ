import React, { useEffect } from "react";
import {
  Activity,
  ChevronLeft,
  ChevronRight,
  Compass,
  Layers,
  Lock,
  Shield,
  ShieldAlert,
  Sliders,
  Sparkles,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { BenchmarkModal } from "./components/BenchmarkModal";
import { BlindSpotRadar } from "./components/BlindSpotRadar";
import { CommandPalette } from "./components/CommandPalette";
import { GuidedDemoOverlay } from "./components/GuidedDemoOverlay";
import { LandingHero } from "./components/LandingHero";
import { MapCanvas } from "./components/MapCanvas";
import { PipelineStepper } from "./components/PipelineStepper";
import { SeismicTimeline } from "./components/SeismicTimeline";
import { TopBar } from "./components/TopBar";
import { CandidatesPanel } from "./components/panels/CandidatesPanel";
import { EvidencePanel } from "./components/panels/EvidencePanel";
import { LayersPanel } from "./components/panels/LayersPanel";
import { NextLookPanel } from "./components/panels/NextLookPanel";
import { ProvenancePanel } from "./components/panels/ProvenancePanel";
import { SensitivityPanel } from "./components/panels/SensitivityPanel";
import { SiteShieldPanel } from "./components/panels/SiteShieldPanel";
import { ValidationPanel } from "./components/panels/ValidationPanel";
import { useAppStore } from "./store/useAppStore";
import type { ActiveTab, PipelineProgressEvent } from "./types";

const TABS: { key: ActiveTab; icon: React.ComponentType<{ className?: string }> }[] = [
  { key: "candidates", icon: Layers },
  { key: "evidence", icon: Sparkles },
  { key: "layers", icon: Layers },
  { key: "sensitivity", icon: Sliders },
  { key: "validation", icon: Activity },
  { key: "sites", icon: Shield },
  { key: "next_look", icon: Compass },
  { key: "provenance", icon: Lock },
];

export function App() {
  const { t } = useTranslation();
  const {
    showLanding,
    activeTab,
    setActiveTab,
    sidebarOpen,
    setSidebarOpen,
    bootstrap,
    loadRunDetails,
    setPipelineProgress,
    startGuidedDemo,
    toast,
    showToast,
  } = useAppStore();

  useEffect(() => {
    bootstrap();
    if (window.location.search.includes("demo=true")) {
      startGuidedDemo();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Connect live pipeline WebSocket
  useEffect(() => {
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/progress`);
    ws.onmessage = async (ev) => {
      try {
        const msg = JSON.parse(ev.data) as PipelineProgressEvent;
        setPipelineProgress(msg);
        if (msg.type === "pipeline_complete") {
          await loadRunDetails(msg.run_id);
          showToast("16-stage deterministic pipeline completed!", "success");
          setTimeout(() => setPipelineProgress(null), 1500);
        } else if (msg.type === "pipeline_error") {
          showToast(`Pipeline failed: ${msg.error}`, "error");
          setPipelineProgress(null);
        }
      } catch {
        // Ignore non-JSON heartbeat
      }
    };
    return () => ws.close();
  }, [loadRunDetails, setPipelineProgress, showToast]);

  return (
    <div className="relative h-screen w-screen overflow-hidden bg-abyss text-slate-100 select-none">
      {/* Full-Bleed 3D Map + deck.gl Canvas */}
      <MapCanvas />

      {/* Blind-Spot Radar Sweep Overlay */}
      <BlindSpotRadar />

      {/* Top Navigation & NL Assistant */}
      <div className="fixed inset-x-0 top-0 z-30 pointer-events-none">
        <TopBar />
      </div>

      {/* Live 16-Stage Pipeline Progress Stepper */}
      <PipelineStepper />

      {/* Right Collapsible Glassmorphic Inspector Drawer */}
      <aside
        className={`fixed top-20 right-3 bottom-20 z-30 w-[min(92vw,390px)] transition-transform duration-300 ${
          sidebarOpen ? "translate-x-0" : "translate-x-[calc(100%+16px)]"
        }`}
      >
        <button
          onClick={() => setSidebarOpen(!sidebarOpen)}
          className="absolute -left-9 top-4 glass-panel rounded-l-xl p-2 text-slate-200 hover:text-teal-300"
          title="Toggle Inspector Panel"
        >
          {sidebarOpen ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
        </button>

        <div className="glass-panel rounded-2xl h-full flex flex-col overflow-hidden">
          {/* Tab Strip */}
          <div className="grid grid-cols-4 gap-1 p-2 border-b border-slate-700/60 bg-slate-950/50">
            {TABS.map(({ key, icon: Icon }) => (
              <button
                key={key}
                onClick={() => setActiveTab(key)}
                className={`rounded-xl px-1.5 py-1.5 text-[10px] font-medium flex flex-col items-center gap-0.5 transition ${
                  activeTab === key
                    ? "bg-teal-500/20 text-teal-300 border border-teal-400/50"
                    : "text-slate-400 hover:text-slate-100 hover:bg-slate-800/60"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                <span className="truncate max-w-full">{t(`tabs.${key}`)}</span>
              </button>
            ))}
          </div>

          {/* Active Tab Body */}
          <div className="flex-1 overflow-y-auto p-3.5 select-text">
            {activeTab === "layers" && <LayersPanel />}
            {activeTab === "candidates" && <CandidatesPanel />}
            {activeTab === "evidence" && <EvidencePanel />}
            {activeTab === "sensitivity" && <SensitivityPanel />}
            {activeTab === "validation" && <ValidationPanel />}
            {activeTab === "sites" && <SiteShieldPanel />}
            {activeTab === "next_look" && <NextLookPanel />}
            {activeTab === "provenance" && <ProvenancePanel />}
          </div>
        </div>
      </aside>

      {/* Bottom Seismic Time Machine + Ethics Disclaimer */}
      <div className="fixed bottom-2.5 inset-x-0 z-20 flex flex-col items-center gap-1.5 px-3 pointer-events-none">
        <SeismicTimeline />
        <div className="pointer-events-auto rounded-full bg-slate-950/85 border border-amber-500/30 px-3 py-0.5 text-[10px] text-amber-200/90 flex items-center gap-1.5 backdrop-blur">
          <ShieldAlert className="w-3 h-3 text-amber-400 shrink-0" />
          <span>{t("disclaimerShort")}</span>
        </div>
      </div>

      {/* Toast Notification */}
      {toast && (
        <div
          className={`fixed top-20 left-1/2 -translate-x-1/2 z-50 rounded-xl px-4 py-2 text-xs font-medium shadow-2xl border backdrop-blur-xl ${
            toast.tone === "error"
              ? "bg-rose-950/90 border-rose-500 text-rose-100"
              : toast.tone === "warn"
              ? "bg-amber-950/90 border-amber-500 text-amber-100"
              : toast.tone === "success"
              ? "bg-teal-950/90 border-teal-500 text-teal-100"
              : "bg-slate-900/95 border-slate-600 text-slate-100"
          }`}
        >
          {toast.message}
        </div>
      )}

      {/* Modals & Overlays */}
      {showLanding && <LandingHero />}
      <GuidedDemoOverlay />
      <BenchmarkModal />
      <CommandPalette />
    </div>
  );
}

export default App;
