import { create } from "zustand";
import { api } from "../api/client";
import type {
  ActiveTab,
  ActorRole,
  BlindSpotZone,
  CandidateFault,
  Dataset,
  EarthquakeFeature,
  FilterChip,
  GeoJsonFeatureCollection,
  InfrastructureSite,
  LedgerEntry,
  LedgerVerifyResult,
  PipelineProgressEvent,
  RasterLayerKey,
  RecommendationItem,
  RunSummary,
  SensitivityItem,
  SiteScreenResult,
} from "../types";

export interface FlyTarget {
  lon: number;
  lat: number;
  zoom?: number;
  pitch?: number;
  bearing?: number;
  ts: number;
}

interface AppState {
  showLanding: boolean;
  darkMode: boolean;
  lang: "en" | "gu";
  actorRole: ActorRole;
  actorName: string;
  activeTab: ActiveTab;
  sidebarOpen: boolean;
  benchmarkOpen: boolean;
  cmdkOpen: boolean;
  guidedDemoActive: boolean;
  guidedDemoStep: number;

  // Data
  datasets: Dataset[];
  activeDataset: Dataset | null;
  runs: RunSummary[];
  activeRun: RunSummary | null;
  candidates: CandidateFault[];
  blindSpots: BlindSpotZone[];
  recommendations: RecommendationItem[];
  sites: InfrastructureSite[];
  earthquakes: EarthquakeFeature[];
  referenceFaults: GeoJsonFeatureCollection | null;
  anthropogenic: GeoJsonFeatureCollection | null;
  geophysicalLines: GeoJsonFeatureCollection | null;
  fieldPoints: GeoJsonFeatureCollection | null;
  ledger: LedgerEntry[];
  ledgerVerify: LedgerVerifyResult | null;

  // Selection & map modes
  selectedCandidateId: string | null;
  mergePartnerId: string | null;
  editingCandidateId: string | null;
  splitMode: boolean;
  rasterLayer: RasterLayerKey;
  showReferenceFaults: boolean;
  showAnthropogenic: boolean;
  showBlindSpots: boolean;
  showEarthquakes: boolean;
  showGeophysical: boolean;
  show3D: boolean;
  flyAlongTrigger: number;
  disagreementMode: boolean;
  faultLensOpen: boolean;
  faultLensLayer: RasterLayerKey;
  swipeCompareOpen: boolean;
  swipeLayerRight: RasterLayerKey;
  blindSpotRadarOn: boolean;
  siteShieldPinMode: boolean;
  siteScreenResult: SiteScreenResult | null;

  // Seismic Time Machine
  timelineYear: number;
  timelinePlaying: boolean;

  // Filters, sensitivity, run compare, progress
  filterChips: FilterChip[];
  filteredCandidateIds: string[] | null;
  sensitivityMap: Record<string, SensitivityItem>;
  compareDiff: {
    addedIds: string[];
    removedLines: CandidateFault[];
    summary: Record<string, number>;
  } | null;
  pipelineProgress: PipelineProgressEvent | null;
  flyTarget: FlyTarget | null;
  toast: { message: string; tone: "info" | "success" | "warn" | "error" } | null;
  loadingAction: string | null;

  // Actions
  setShowLanding: (v: boolean) => void;
  toggleDarkMode: () => void;
  setLang: (l: "en" | "gu") => void;
  setActorRole: (r: ActorRole) => void;
  setActiveTab: (t: ActiveTab) => void;
  setSidebarOpen: (v: boolean) => void;
  setBenchmarkOpen: (v: boolean) => void;
  setCmdkOpen: (v: boolean) => void;
  startGuidedDemo: () => void;
  stopGuidedDemo: () => void;
  setGuidedDemoStep: (s: number) => void;
  setSelectedCandidateId: (id: string | null) => void;
  setMergePartnerId: (id: string | null) => void;
  setEditingCandidateId: (id: string | null) => void;
  setSplitMode: (v: boolean) => void;
  setRasterLayer: (l: RasterLayerKey) => void;
  toggleLayerFlag: (
    key: "showReferenceFaults" | "showAnthropogenic" | "showBlindSpots" | "showEarthquakes" | "showGeophysical"
  ) => void;
  setShow3D: (v: boolean) => void;
  triggerFlyAlong: () => void;
  setDisagreementMode: (v: boolean) => void;
  setFaultLensOpen: (v: boolean) => void;
  setFaultLensLayer: (l: RasterLayerKey) => void;
  setSwipeCompareOpen: (v: boolean) => void;
  setSwipeLayerRight: (l: RasterLayerKey) => void;
  setBlindSpotRadarOn: (v: boolean) => void;
  setSiteShieldPinMode: (v: boolean) => void;
  setTimelineYear: (y: number) => void;
  setTimelinePlaying: (p: boolean) => void;
  setFilterResult: (chips: FilterChip[], ids: string[] | null) => void;
  clearFilters: () => void;
  setSensitivityMap: (items: SensitivityItem[]) => void;
  setCompareDiff: (diff: AppState["compareDiff"]) => void;
  setPipelineProgress: (ev: PipelineProgressEvent | null) => void;
  flyTo: (lon: number, lat: number, zoom?: number, pitch?: number, bearing?: number) => void;
  showToast: (message: string, tone?: "info" | "success" | "warn" | "error") => void;
  bootstrap: () => Promise<void>;
  loadRunDetails: (runId: string) => Promise<void>;
  triggerNewRun: (seed?: number) => Promise<void>;
  triggerFetchReal: () => Promise<void>;
  screenSiteAt: (lat: number, lon: number, name?: string, category?: string) => Promise<void>;
  refreshLedger: () => Promise<void>;
}

export const useAppStore = create<AppState>((set, get) => ({
  showLanding: true,
  darkMode: true,
  lang: "en",
  actorRole: "senior_reviewer",
  actorName: "Dr. A. Jadeja (ISR)",
  activeTab: "candidates",
  sidebarOpen: true,
  benchmarkOpen: false,
  cmdkOpen: false,
  guidedDemoActive: false,
  guidedDemoStep: 0,

  datasets: [],
  activeDataset: null,
  runs: [],
  activeRun: null,
  candidates: [],
  blindSpots: [],
  recommendations: [],
  sites: [],
  earthquakes: [],
  referenceFaults: null,
  anthropogenic: null,
  geophysicalLines: null,
  fieldPoints: null,
  ledger: [],
  ledgerVerify: null,

  selectedCandidateId: null,
  mergePartnerId: null,
  editingCandidateId: null,
  splitMode: false,
  rasterLayer: "hillshade",
  showReferenceFaults: true,
  showAnthropogenic: true,
  showBlindSpots: true,
  showEarthquakes: true,
  showGeophysical: false,
  show3D: false,
  flyAlongTrigger: 0,
  disagreementMode: false,
  faultLensOpen: false,
  faultLensLayer: "sar_vv",
  swipeCompareOpen: false,
  swipeLayerRight: "optical_pca",
  blindSpotRadarOn: false,
  siteShieldPinMode: false,
  siteScreenResult: null,

  timelineYear: 2026,
  timelinePlaying: false,

  filterChips: [],
  filteredCandidateIds: null,
  sensitivityMap: {},
  compareDiff: null,
  pipelineProgress: null,
  flyTarget: null,
  toast: null,
  loadingAction: null,

  setShowLanding: (v) => set({ showLanding: v }),
  toggleDarkMode: () =>
    set((s) => {
      const next = !s.darkMode;
      document.documentElement.classList.toggle("dark", next);
      return { darkMode: next };
    }),
  setLang: (l) => set({ lang: l }),
  setActorRole: (r) =>
    set({
      actorRole: r,
      actorName: r === "senior_reviewer" ? "Dr. A. Jadeja (ISR)" : "M. Patel (Analyst)",
    }),
  setActiveTab: (t) => set({ activeTab: t, sidebarOpen: true }),
  setSidebarOpen: (v) => set({ sidebarOpen: v }),
  setBenchmarkOpen: (v) => set({ benchmarkOpen: v }),
  setCmdkOpen: (v) => set({ cmdkOpen: v }),
  startGuidedDemo: () => set({ showLanding: false, guidedDemoActive: true, guidedDemoStep: 0 }),
  stopGuidedDemo: () => set({ guidedDemoActive: false }),
  setGuidedDemoStep: (s) => set({ guidedDemoStep: s }),
  setSelectedCandidateId: (id) => set({ selectedCandidateId: id, editingCandidateId: null, splitMode: false }),
  setMergePartnerId: (id) => set({ mergePartnerId: id }),
  setEditingCandidateId: (id) => set({ editingCandidateId: id, splitMode: false }),
  setSplitMode: (v) => set({ splitMode: v, editingCandidateId: null }),
  setRasterLayer: (l) => set({ rasterLayer: l }),
  toggleLayerFlag: (key) => set((s) => ({ [key]: !s[key] })),
  setShow3D: (v) => set({ show3D: v }),
  triggerFlyAlong: () => set((s) => ({ show3D: true, flyAlongTrigger: s.flyAlongTrigger + 1 })),
  setDisagreementMode: (v) => set({ disagreementMode: v }),
  setFaultLensOpen: (v) => set({ faultLensOpen: v, swipeCompareOpen: v ? false : get().swipeCompareOpen }),
  setFaultLensLayer: (l) => set({ faultLensLayer: l }),
  setSwipeCompareOpen: (v) => set({ swipeCompareOpen: v, faultLensOpen: v ? false : get().faultLensOpen }),
  setSwipeLayerRight: (l) => set({ swipeLayerRight: l }),
  setBlindSpotRadarOn: (v) => set({ blindSpotRadarOn: v, showBlindSpots: v ? true : get().showBlindSpots }),
  setSiteShieldPinMode: (v) => set({ siteShieldPinMode: v }),
  setTimelineYear: (y) => set({ timelineYear: y }),
  setTimelinePlaying: (p) => set({ timelinePlaying: p }),
  setFilterResult: (chips, ids) => set({ filterChips: chips, filteredCandidateIds: ids }),
  clearFilters: () => set({ filterChips: [], filteredCandidateIds: null }),
  setSensitivityMap: (items) => {
    const map: Record<string, SensitivityItem> = {};
    items.forEach((it) => {
      map[it.candidate_id] = it;
    });
    set({ sensitivityMap: map });
  },
  setCompareDiff: (diff) => set({ compareDiff: diff }),
  setPipelineProgress: (ev) => set({ pipelineProgress: ev }),
  flyTo: (lon, lat, zoom = 10.6, pitch = 45, bearing = 0) =>
    set({ flyTarget: { lon, lat, zoom, pitch, bearing, ts: Date.now() } }),
  showToast: (message, tone = "info") => {
    set({ toast: { message, tone } });
    setTimeout(() => {
      if (get().toast?.message === message) set({ toast: null });
    }, 4500);
  },

  bootstrap: async () => {
    try {
      const [datasets, runs] = await Promise.all([api.listDatasets(), api.listRuns()]);
      const activeDataset = datasets[0] ?? null;
      const activeRun = runs.find((r) => r.status === "completed") ?? runs[0] ?? null;
      set({ datasets, activeDataset, runs, activeRun });

      if (activeDataset) {
        const [sites, eq, refs, anthro, geoph, fpts] = await Promise.all([
          api.listSites(activeDataset.id),
          api.getVectorLayer(activeDataset.id, "earthquakes"),
          api.getVectorLayer(activeDataset.id, "reference_faults"),
          api.getVectorLayer(activeDataset.id, "anthropogenic"),
          api.getVectorLayer(activeDataset.id, "geophysical_lines"),
          api.getVectorLayer(activeDataset.id, "field_points"),
        ]);
        set({
          sites,
          earthquakes: (eq.features as unknown as EarthquakeFeature[]) ?? [],
          referenceFaults: refs,
          anthropogenic: anthro,
          geophysicalLines: geoph,
          fieldPoints: fpts,
        });
      }

      if (activeRun) {
        await get().loadRunDetails(activeRun.id);
      }
    } catch (err) {
      get().showToast(`Initialization error: ${String(err)}`, "error");
    }
  },

  loadRunDetails: async (runId: string) => {
    const [run, candidates, blindSpots, recommendations, ledger, verify] = await Promise.all([
      api.getRun(runId),
      api.listCandidates(runId),
      api.listBlindSpots(runId),
      api.listRecommendations(runId),
      api.listLedger(runId),
      api.verifyLedger(),
    ]);
    const currentRuns = get().runs;
    const updatedRuns = currentRuns.some((r) => r.id === run.id)
      ? currentRuns.map((r) => (r.id === run.id ? run : r))
      : [run, ...currentRuns];
    set({
      runs: updatedRuns,
      activeRun: run,
      candidates,
      blindSpots,
      recommendations,
      ledger,
      ledgerVerify: verify,
      selectedCandidateId: get().selectedCandidateId ?? candidates.find((c) => !c.anthropogenic_flag)?.id ?? candidates[0]?.id ?? null,
    });
  },

  triggerNewRun: async (seed = 42) => {
    const dsId = get().activeDataset?.id ?? null;
    set({ loadingAction: "run" });
    try {
      const run = await api.startRun(dsId, seed, false);
      set((s) => ({
        runs: [run, ...s.runs],
        activeRun: run,
        pipelineProgress: {
          type: "pipeline_progress",
          run_id: run.id,
          status: "running",
          stage_index: 1,
          total_stages: 16,
          stage_label: "Starting 16-stage pipeline...",
          pct: 6,
        },
      }));
    } catch (err) {
      get().showToast(`Failed to start run: ${String(err)}`, "error");
    } finally {
      set({ loadingAction: null });
    }
  },

  triggerFetchReal: async () => {
    set({ loadingAction: "fetchReal" });
    try {
      const ds = await api.fetchRealDataset("Kachchh Live STAC + USGS AOI", 42);
      const [sites, eq, refs, anthro] = await Promise.all([
        api.listSites(ds.id),
        api.getVectorLayer(ds.id, "earthquakes"),
        api.getVectorLayer(ds.id, "reference_faults"),
        api.getVectorLayer(ds.id, "anthropogenic"),
      ]);
      set((s) => ({
        datasets: [ds, ...s.datasets],
        activeDataset: ds,
        sites,
        earthquakes: (eq.features as unknown as EarthquakeFeature[]) ?? [],
        referenceFaults: refs,
        anthropogenic: anthro,
      }));
      if (ds.fallback_reason) {
        get().showToast(`Data source: ${ds.source_mode.toUpperCase()} — ${ds.fallback_reason}`, "warn");
      } else {
        get().showToast("Live STAC/USGS dataset loaded successfully.", "success");
      }
      await get().triggerNewRun(42);
    } catch (err) {
      get().showToast(`Live fetch failed: ${String(err)}`, "error");
    } finally {
      set({ loadingAction: null });
    }
  },

  screenSiteAt: async (lat, lon, name = "Dropped Site Shield Pin", category = "Critical Infrastructure") => {
    const runId = get().activeRun?.id;
    if (!runId) return;
    try {
      const res = await api.screenSite({ run_id: runId, name, category, lat, lon });
      set({ siteScreenResult: res, activeTab: "sites", sidebarOpen: true, siteShieldPinMode: false });
      get().flyTo(lon, lat, 10.7, 30, 0);
    } catch (err) {
      get().showToast(`Site screening failed: ${String(err)}`, "error");
    }
  },

  refreshLedger: async () => {
    const runId = get().activeRun?.id;
    const [ledger, verify] = await Promise.all([api.listLedger(runId), api.verifyLedger()]);
    set({ ledger, ledgerVerify: verify });
  },
}));
