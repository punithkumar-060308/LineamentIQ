import type {
  ActorRole,
  AssistantResponse,
  BlindSpotZone,
  CandidateFault,
  Dataset,
  GeoJsonFeatureCollection,
  InfrastructureSite,
  LedgerEntry,
  LedgerVerifyResult,
  RecommendationItem,
  RunSummary,
  SensitivityResult,
  SiteScreenResult,
  ValidationMetrics,
} from "../types";

async function reqJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    const msg = await res.text().catch(() => res.statusText);
    throw new Error(msg || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () =>
    reqJson<{
      status: string;
      version: string;
      active_dataset_id: string | null;
      active_source_mode: string | null;
      disclaimer: string;
    }>("/api/health"),

  getDefaultWeights: () =>
    reqJson<{
      weights: Record<string, number>;
      penalties: Record<string, number>;
      thresholds: Record<string, number>;
    }>("/api/config/weights"),

  listDatasets: () => reqJson<Dataset[]>("/api/datasets"),

  generateSyntheticDataset: (seed = 42) =>
    reqJson<Dataset>(`/api/datasets/generate-synthetic?seed=${seed}`, { method: "POST" }),

  fetchRealDataset: (name = "Kachchh Live STAC + USGS AOI", seed = 42) =>
    reqJson<Dataset>("/api/datasets/fetch-real", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, bbox: [69.35, 23.05, 70.45, 23.75], seed }),
    }),

  uploadDatasetFile: async (file: File, datasetName: string, layerRole = "auto") => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("dataset_name", datasetName);
    fd.append("layer_role", layerRole);
    return reqJson<{ dataset_id: string; name: string; detected_kind: string; feature_count: number }>(
      "/api/datasets/upload",
      { method: "POST", body: fd }
    );
  },

  getVectorLayer: (datasetId: string, layerName: string) =>
    reqJson<GeoJsonFeatureCollection>(`/api/datasets/${datasetId}/vectors/${layerName}`),

  listRuns: () => reqJson<RunSummary[]>("/api/runs"),

  startRun: (datasetId: string | null, seed = 42, sync = false) =>
    reqJson<RunSummary>(`/api/runs?sync=${sync}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dataset_id: datasetId, seed }),
    }),

  getRun: (runId: string) => reqJson<RunSummary>(`/api/runs/${runId}`),

  compareRuns: (runA: string, runB: string) =>
    reqJson<{
      run_a_id: string;
      run_b_id: string;
      matched: Array<{
        run_a_candidate_id: string;
        run_b_candidate_id: string;
        code_a: string;
        code_b: string;
        confidence_delta: number;
        distance_shift_m: number;
      }>;
      added_in_b: CandidateFault[];
      removed_from_a: CandidateFault[];
      summary: Record<string, number>;
    }>(`/api/runs/compare?run_a=${runA}&run_b=${runB}`),

  listCandidates: (runId: string) => reqJson<CandidateFault[]>(`/api/runs/${runId}/candidates`),

  listBlindSpots: (runId: string) => reqJson<BlindSpotZone[]>(`/api/runs/${runId}/blind-spots`),

  listRecommendations: (runId: string) =>
    reqJson<RecommendationItem[]>(`/api/runs/${runId}/recommendations`),

  reviewCandidate: (
    candidateId: string,
    payload: {
      action: string;
      actor_name: string;
      actor_role: ActorRole;
      notes?: string;
      geometry?: { type: "LineString"; coordinates: [number, number][] };
      split_vertex_index?: number;
    }
  ) =>
    reqJson<{ candidate: CandidateFault; ledger_entry_id: string }>(
      `/api/candidates/${candidateId}/review`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),

  mergeCandidates: (payload: {
    run_id: string;
    primary_candidate_id: string;
    secondary_candidate_id: string;
    actor_name: string;
    actor_role: ActorRole;
    notes?: string;
  }) =>
    reqJson<{ merged_candidate: CandidateFault; archived_candidate_id: string }>(
      "/api/candidates/merge",
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    ),

  listLedger: (runId?: string) =>
    reqJson<LedgerEntry[]>(runId ? `/api/ledger?run_id=${runId}` : "/api/ledger"),

  listCandidateLedger: (candidateId: string) =>
    reqJson<LedgerEntry[]>(`/api/ledger/candidate/${candidateId}`),

  verifyLedger: () => reqJson<LedgerVerifyResult>("/api/ledger/verify"),

  getValidation: (runId: string, toleranceM: number) =>
    reqJson<ValidationMetrics>(`/api/runs/${runId}/validation?tolerance_m=${toleranceM}`),

  listSites: (datasetId?: string) =>
    reqJson<InfrastructureSite[]>(datasetId ? `/api/sites?dataset_id=${datasetId}` : "/api/sites"),

  screenSite: (payload: { run_id: string; name: string; category: string; lat: number; lon: number }) =>
    reqJson<SiteScreenResult>("/api/sites/screen", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  downloadSitePdf: async (payload: {
    run_id: string;
    name: string;
    category: string;
    lat: number;
    lon: number;
  }) => {
    const res = await fetch("/api/sites/report-pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error("Failed to generate Site Shield PDF");
    return res.blob();
  },

  runSensitivity: (
    runId: string,
    payload: {
      weights: Record<string, number>;
      anthropogenic_penalty: number;
      confidence_threshold: number;
    }
  ) =>
    reqJson<SensitivityResult>(`/api/runs/${runId}/sensitivity`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  askAssistant: (runId: string, query: string) =>
    reqJson<AssistantResponse>("/api/assistant/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ run_id: runId, query }),
    }),
};
