import React, { useState } from "react";
import {
  Activity,
  Award,
  Command,
  Globe,
  Moon,
  Play,
  RefreshCw,
  Satellite,
  Search,
  Sun,
  UserCheck,
  X,
} from "lucide-react";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import { useAppStore } from "../store/useAppStore";

export const TopBar: React.FC = () => {
  const { t, i18n } = useTranslation();
  const {
    darkMode,
    toggleDarkMode,
    lang,
    setLang,
    actorRole,
    setActorRole,
    activeRun,
    activeDataset,
    filterChips,
    setFilterResult,
    clearFilters,
    flyTo,
    showToast,
    triggerNewRun,
    triggerFetchReal,
    setBenchmarkOpen,
    setCmdkOpen,
    startGuidedDemo,
    loadingAction,
  } = useAppStore();

  const [nlQuery, setNlQuery] = useState("");
  const [asking, setAsking] = useState(false);

  const handleLangToggle = () => {
    const next = lang === "en" ? "gu" : "en";
    setLang(next);
    i18n.changeLanguage(next);
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!nlQuery.trim() || !activeRun) return;
    setAsking(true);
    try {
      const res = await api.askAssistant(activeRun.id, nlQuery.trim());
      setFilterResult(res.filter_chips, res.matched_candidate_ids);
      showToast(res.answer, "info");
      if (res.fly_to) {
        flyTo(res.fly_to.lon, res.fly_to.lat, res.fly_to.zoom, 35, 0);
      }
    } catch (err) {
      showToast(`Assistant error: ${String(err)}`, "error");
    } finally {
      setAsking(false);
    }
  };

  return (
    <header className="relative z-30 flex flex-col gap-1.5 px-3 pt-2.5 pointer-events-none">
      <div className="pointer-events-auto glass-panel rounded-2xl px-3.5 py-2 flex flex-wrap items-center justify-between gap-2">
        {/* Brand + Run Status */}
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <div className="h-8 w-8 rounded-xl bg-gradient-to-br from-teal-400 to-sky-600 flex items-center justify-center text-slate-950 font-display font-bold text-sm shadow">
              LQ
            </div>
            <div>
              <div className="font-display font-bold text-sm leading-none flex items-center gap-2">
                {t("appTitle")}
                <span className="rounded-md bg-teal-500/15 border border-teal-500/30 px-1.5 py-0.5 font-mono text-[10px] text-teal-300">
                  GSH-ISR-01
                </span>
              </div>
              <div className="text-[11px] text-slate-400 mt-0.5 flex items-center gap-2">
                <span>{activeDataset?.source_mode?.toUpperCase() ?? "SYNTHETIC"}</span>
                <span>•</span>
                <span className="font-mono">
                  {activeRun ? `${activeRun.id} (seed ${activeRun.seed})` : "No run"}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Ask LineamentIQ NL Bar */}
        <form onSubmit={handleAsk} className="flex-1 min-w-[240px] max-w-md mx-2">
          <div className="relative flex items-center">
            <Search className="w-3.5 h-3.5 text-teal-400 absolute left-3 pointer-events-none" />
            <input
              type="text"
              value={nlQuery}
              onChange={(e) => setNlQuery(e.target.value)}
              placeholder='Ask LineamentIQ: "high-confidence faults within 10 km of Bhuj"'
              className="w-full rounded-xl bg-slate-950/75 dark:bg-slate-950/75 border border-slate-700/80 pl-8 pr-16 py-1.5 text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-teal-400"
            />
            <button
              type="submit"
              disabled={asking}
              className="absolute right-1.5 rounded-lg bg-teal-500/20 hover:bg-teal-500/35 text-teal-300 px-2 py-0.5 text-[11px] font-medium"
            >
              {asking ? "..." : "Filter"}
            </button>
          </div>
        </form>

        {/* Controls */}
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            onClick={() => triggerNewRun(42)}
            disabled={loadingAction === "run"}
            title={t("actions.runPipeline")}
            className="inline-flex items-center gap-1.5 rounded-xl bg-teal-500 hover:bg-teal-400 text-slate-950 font-semibold px-3 py-1.5 text-xs transition disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loadingAction === "run" ? "animate-spin" : ""}`} />
            <span className="hidden xl:inline">{t("actions.runPipeline")}</span>
          </button>

          <button
            onClick={triggerFetchReal}
            disabled={loadingAction === "fetchReal"}
            title={t("actions.fetchReal")}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800/70 hover:bg-slate-700 px-2.5 py-1.5 text-xs text-slate-200 transition"
          >
            <Satellite className={`w-3.5 h-3.5 text-sky-400 ${loadingAction === "fetchReal" ? "animate-pulse" : ""}`} />
            <span className="hidden lg:inline">STAC/USGS</span>
          </button>

          <button
            onClick={startGuidedDemo}
            className="inline-flex items-center gap-1 rounded-xl border border-amber-500/40 bg-amber-500/15 hover:bg-amber-500/25 px-2.5 py-1.5 text-xs text-amber-300 transition"
          >
            <Play className="w-3.5 h-3.5" />
            <span className="hidden md:inline">90s Demo</span>
          </button>

          <button
            onClick={() => setBenchmarkOpen(true)}
            className="inline-flex items-center gap-1 rounded-xl border border-slate-700 bg-slate-800/70 hover:bg-slate-700 px-2.5 py-1.5 text-xs text-slate-200 transition"
          >
            <Award className="w-3.5 h-3.5 text-amber-400" />
            <span className="hidden lg:inline">{t("actions.benchmark")}</span>
          </button>

          {/* Role Toggle */}
          <button
            onClick={() => setActorRole(actorRole === "analyst" ? "senior_reviewer" : "analyst")}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800/70 hover:bg-slate-700 px-2.5 py-1.5 text-xs text-slate-200"
            title="Switch expert role"
          >
            <UserCheck className={`w-3.5 h-3.5 ${actorRole === "senior_reviewer" ? "text-teal-400" : "text-sky-400"}`} />
            <span className="hidden xl:inline">{t(`roles.${actorRole}`)}</span>
            <span className="xl:hidden">{actorRole === "senior_reviewer" ? "Reviewer" : "Analyst"}</span>
          </button>

          {/* Language Switch EN / GU */}
          <button
            onClick={handleLangToggle}
            className="inline-flex items-center gap-1 rounded-xl border border-slate-700 bg-slate-800/70 hover:bg-slate-700 px-2 py-1.5 text-xs font-mono text-slate-200"
            title="Switch English / Gujarati"
          >
            <Globe className="w-3.5 h-3.5 text-teal-400" />
            {lang.toUpperCase()}
          </button>

          {/* Command Palette */}
          <button
            onClick={() => setCmdkOpen(true)}
            className="inline-flex items-center gap-1 rounded-xl border border-slate-700 bg-slate-800/70 hover:bg-slate-700 px-2 py-1.5 text-xs text-slate-300"
            title="Command Palette (Ctrl+K)"
          >
            <Command className="w-3.5 h-3.5" />
            <span className="hidden md:inline font-mono text-[10px]">⌘K</span>
          </button>

          {/* Dark / Light Toggle */}
          <button
            onClick={toggleDarkMode}
            className="rounded-xl border border-slate-700 bg-slate-800/70 hover:bg-slate-700 p-1.5 text-slate-200"
            title="Toggle Dark / Light Atlas"
          >
            {darkMode ? <Sun className="w-3.5 h-3.5 text-amber-300" /> : <Moon className="w-3.5 h-3.5 text-slate-700" />}
          </button>
        </div>
      </div>

      {/* Interpreted Filter Chips + Persistent Indicative Warning Strip */}
      <div className="flex flex-wrap items-center justify-between gap-2 px-1">
        <div className="flex flex-wrap items-center gap-1.5 pointer-events-auto">
          {filterChips.map((ch) => (
            <span
              key={ch.key}
              className="inline-flex items-center gap-1.5 rounded-full bg-teal-500/20 border border-teal-400/40 px-2.5 py-0.5 text-[11px] text-teal-200 backdrop-blur"
            >
              <Activity className="w-3 h-3" />
              {ch.label}
            </span>
          ))}
          {filterChips.length > 0 && (
            <button
              onClick={clearFilters}
              className="inline-flex items-center gap-1 rounded-full bg-slate-800/90 border border-slate-600 px-2 py-0.5 text-[11px] text-slate-300 hover:text-white"
            >
              <X className="w-3 h-3" /> Clear
            </button>
          )}
        </div>

        {activeDataset?.fallback_reason && (
          <div className="pointer-events-auto rounded-full bg-amber-500/20 border border-amber-400/40 px-3 py-0.5 text-[11px] text-amber-200 backdrop-blur">
            Fallback active: {activeDataset.fallback_reason}
          </div>
        )}
      </div>
    </header>
  );
};
