import React from "react";
import { AlertTriangle, Download, MapPin, Shield } from "lucide-react";
import { useTranslation } from "react-i18next";
import { api } from "../../api/client";
import { useAppStore } from "../../store/useAppStore";

const KACHCHH_CRITICAL_PRESETS: Array<{
  id: string;
  name: string;
  category: string;
  lat: number;
  lon: number;
}> = [
  {
    id: "preset-bhuj-isr",
    name: "Bhuj Seismic Observatory (ISR)",
    category: "Seismic Monitoring Hub",
    lat: 23.254,
    lon: 69.669,
  },
  {
    id: "preset-kandla-port",
    name: "Kandla Port Terminal",
    category: "Maritime & Energy Lifeline",
    lat: 23.058,
    lon: 70.2167,
  },
  {
    id: "preset-anjar-substation",
    name: "Anjar 400kV Substation",
    category: "High-Voltage Power Grid",
    lat: 23.115,
    lon: 70.028,
  },
  {
    id: "preset-ssnnl-canal",
    name: "Sardar Sarovar Kachchh Branch Canal",
    category: "Water Lifeline Infrastructure",
    lat: 23.284,
    lon: 70.315,
  },
];

export const SiteShieldPanel: React.FC = () => {
  const { t } = useTranslation();
  const {
    sites,
    activeRun,
    siteScreenResult,
    screenSiteAt,
    siteShieldPinMode,
    setSiteShieldPinMode,
    showToast,
  } = useAppStore();

  const handleDownloadPdf = async () => {
    if (!activeRun || !siteScreenResult) return;
    try {
      const blob = await api.downloadSitePdf({
        run_id: activeRun.id,
        name: siteScreenResult.site_name,
        category: siteScreenResult.category,
        lat: siteScreenResult.lat,
        lon: siteScreenResult.lon,
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `site_shield_${activeRun.id}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
      showToast("Downloaded Site Shield screening PDF report.", "success");
    } catch (err) {
      showToast(`PDF error: ${String(err)}`, "error");
    }
  };

  const score = siteScreenResult?.indicative_exposure_score ?? 0;
  const gaugeColor =
    score >= 55 ? "#ef4444" : score >= 25 ? "#f59e0b" : "#14b8a6";

  return (
    <div className="space-y-3.5 text-xs">
      <button
        onClick={() => setSiteShieldPinMode(!siteShieldPinMode)}
        className={`w-full rounded-xl py-2.5 font-semibold flex items-center justify-center gap-2 border transition ${
          siteShieldPinMode
            ? "bg-rose-500/25 border-rose-400 text-rose-200 animate-pulse"
            : "bg-teal-500 hover:bg-teal-400 text-slate-950 border-transparent"
        }`}
      >
        <MapPin className="w-4 h-4" />
        {siteShieldPinMode ? "Click Anywhere on Map to Drop Pin..." : "Drop Custom Site Shield Pin on Map"}
      </button>

      {/* One-Click ISR & Kachchh Critical Infrastructure Presets */}
      <div>
        <div className="text-[11px] font-semibold text-teal-300 mb-1.5">{t("sitePresetsTitle")}</div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
          {KACHCHH_CRITICAL_PRESETS.map((p) => (
            <button
              key={p.id}
              onClick={() => screenSiteAt(p.lat, p.lon, p.name, p.category)}
              className="text-left rounded-xl bg-teal-950/35 border border-teal-500/35 hover:border-teal-400 hover:bg-teal-900/40 px-2.5 py-2 transition"
            >
              <div className="font-semibold text-slate-100 leading-tight">{p.name}</div>
              <div className="text-[10px] font-mono text-teal-300/80 mt-0.5">
                {p.lat.toFixed(3)}°N, {p.lon.toFixed(3)}°E
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Preset Kachchh Sites */}
      <div>
        <div className="text-[11px] font-semibold text-slate-300 mb-1.5">Registered Kachchh Critical Sites</div>
        <div className="space-y-1.5">
          {sites.map((s) => (
            <button
              key={s.id}
              onClick={() => screenSiteAt(s.lat, s.lon, s.name, s.category)}
              className="w-full text-left rounded-xl bg-slate-950/65 border border-slate-800 hover:border-teal-400/60 px-3 py-2 transition"
            >
              <div className="font-medium text-slate-100">{s.name}</div>
              <div className="text-[10px] font-mono text-slate-400 mt-0.5">
                {s.category} • {s.lat.toFixed(3)}°N, {s.lon.toFixed(3)}°E
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Live Screening Gauge & Band Breakdown */}
      {siteScreenResult && (
        <div className="rounded-2xl bg-slate-950/80 border border-slate-800 p-3.5 space-y-3">
          <div className="flex items-start justify-between gap-2">
            <div>
              <div className="font-semibold text-white">{siteScreenResult.site_name}</div>
              <div className="text-[10px] font-mono text-slate-400">
                {siteScreenResult.lat.toFixed(4)}°N, {siteScreenResult.lon.toFixed(4)}°E
              </div>
            </div>
            <span
              className="rounded-full px-2.5 py-0.5 text-[10px] font-mono font-bold border"
              style={{
                color: gaugeColor,
                borderColor: gaugeColor,
                backgroundColor: `${gaugeColor}20`,
              }}
            >
              {siteScreenResult.exposure_tier}
            </span>
          </div>

          {/* Animated Semicircle Risk Gauge */}
          <div className="flex flex-col items-center">
            <svg viewBox="0 0 180 100" className="w-44 h-24">
              <path d="M 20 90 A 70 70 0 0 1 160 90" fill="none" stroke="#1e293b" strokeWidth="12" strokeLinecap="round" />
              <path
                d="M 20 90 A 70 70 0 0 1 160 90"
                fill="none"
                stroke={gaugeColor}
                strokeWidth="12"
                strokeLinecap="round"
                strokeDasharray="220"
                strokeDashoffset={220 - (220 * Math.min(100, score)) / 100}
                style={{ transition: "stroke-dashoffset 0.7s ease" }}
              />
              <text x="90" y="75" textAnchor="middle" fill="#f8fafc" fontSize="20" fontFamily="JetBrains Mono" fontWeight="bold">
                {score.toFixed(0)}
              </text>
              <text x="90" y="92" textAnchor="middle" fill="#94a3b8" fontSize="9">
                Indicative Proximity Index / 100
              </text>
            </svg>
          </div>

          <div className="grid grid-cols-3 gap-1.5 text-center font-mono text-[11px]">
            <div className="rounded-lg bg-rose-500/15 border border-rose-500/30 py-1.5">
              <div className="text-rose-300 font-bold">{siteScreenResult.counts_by_band["1km"] ?? 0}</div>
              <div className="text-[10px] text-slate-400">≤ 1 km</div>
            </div>
            <div className="rounded-lg bg-amber-500/15 border border-amber-500/30 py-1.5">
              <div className="text-amber-300 font-bold">{siteScreenResult.counts_by_band["5km"] ?? 0}</div>
              <div className="text-[10px] text-slate-400">1–5 km</div>
            </div>
            <div className="rounded-lg bg-sky-500/15 border border-sky-500/30 py-1.5">
              <div className="text-sky-300 font-bold">{siteScreenResult.counts_by_band["10km"] ?? 0}</div>
              <div className="text-[10px] text-slate-400">5–10 km</div>
            </div>
          </div>

          {siteScreenResult.in_blind_spot && (
            <div className="rounded-xl bg-amber-500/15 border border-amber-500/40 p-2 text-[11px] text-amber-200 flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
              <span>Site lies in satellite blind spot: {siteScreenResult.blind_spot_reasons.join("; ")}</span>
            </div>
          )}

          <div className="space-y-1.5 max-h-36 overflow-y-auto">
            {siteScreenResult.nearby_candidates.map((h) => (
              <div key={h.candidate_id} className="rounded-lg bg-slate-900/85 border border-slate-800 p-2">
                <div className="flex justify-between font-mono text-[11px]">
                  <span className="text-teal-300 font-bold">{h.code}</span>
                  <span className="text-slate-200">{h.distance_km.toFixed(2)} km ({h.band})</span>
                </div>
                <div className="text-[10px] text-slate-400 mt-0.5">
                  Conf {h.confidence.toFixed(2)} • {h.activity_class.replace("_", " ")} • {h.review_status}
                </div>
              </div>
            ))}
          </div>

          <button
            onClick={handleDownloadPdf}
            className="w-full rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-600 py-2 text-slate-100 font-semibold flex items-center justify-center gap-2"
          >
            <Download className="w-4 h-4 text-teal-400" />
            Generate Printable Site Shield PDF
          </button>

          <div className="text-[10px] text-slate-400 flex items-start gap-1.5">
            <Shield className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
            <span>{siteScreenResult.disclaimer}</span>
          </div>
        </div>
      )}
    </div>
  );
};
