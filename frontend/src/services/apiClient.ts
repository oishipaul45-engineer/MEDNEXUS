import { ENV } from "../config/env";
import type {
  CrisisScenarioRecord,
  DatasetStatusResponse,
  ExpiryBatchInfo,
  FacilityRecord,
  HealthResponse,
  InventoryBatchRecord,
  MedicineForecastResponse,
  MedicineRecord,
  ModelEvaluationResponse,
  ModelStatusResponse,
  NetworkSummaryResponse,
  PaginatedResponse,
  PredictionExplanationResponse,
  PredictionUncertaintyResponse,
  RiskRankingResponse,
  SupplierRecord,
  TransportationRouteRecord,
} from "../types/api";

export class ApiError extends Error {
  readonly statusCode?: number;

  constructor(message: string, statusCode?: number) {
    super(message);
    this.name = "ApiError";
    this.statusCode = statusCode;
  }
}

const RESPONSE_CACHE = new Map<string, { expiresAt: number; data: unknown }>();
const CACHE_TTL_MS = 60_000;

async function getJson<T>(
  path: string,
  options?: { signal?: AbortSignal; cache?: boolean },
): Promise<T> {
  const url = `${ENV.apiBaseUrl}${ENV.apiV1Prefix}${path}`;
  const useCache = options?.cache ?? true;

  if (useCache) {
    const cached = RESPONSE_CACHE.get(url);
    if (cached && cached.expiresAt > Date.now()) {
      return cached.data as T;
    }
  }

  const response = await fetch(url, {
    method: "GET",
    headers: { Accept: "application/json" },
    signal: options?.signal,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errBody = (await response.json()) as { detail?: string };
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // ignore non-json error body
    }
    throw new ApiError(detail, response.status);
  }

  const parsed = (await response.json()) as T;
  if (useCache) {
    RESPONSE_CACHE.set(url, {
      expiresAt: Date.now() + CACHE_TTL_MS,
      data: parsed,
    });
  }
  return parsed;
}

export const apiClient = {
  getHealth: (signal?: AbortSignal) =>
    getJson<HealthResponse>("/health", { signal, cache: false }),

  getDatasetStatus: (signal?: AbortSignal) =>
    getJson<DatasetStatusResponse>("/dataset/status", { signal }),

  getNetworkSummary: (signal?: AbortSignal) =>
    getJson<NetworkSummaryResponse>("/network/summary", { signal }),

  getModelStatus: (signal?: AbortSignal) =>
    getJson<ModelStatusResponse>("/models/status", { signal }),

  getModelEvaluation: (signal?: AbortSignal) =>
    getJson<ModelEvaluationResponse>("/models/evaluation", { signal }),

  getFacilities: (limit = 50, offset = 0, signal?: AbortSignal) =>
    getJson<PaginatedResponse<FacilityRecord>>(
      `/facilities?limit=${limit}&offset=${offset}`,
      { signal },
    ),

  getMedicines: (limit = 100, offset = 0, signal?: AbortSignal) =>
    getJson<PaginatedResponse<MedicineRecord>>(
      `/medicines?limit=${limit}&offset=${offset}`,
      { signal },
    ),

  getSuppliers: (limit = 25, offset = 0, signal?: AbortSignal) =>
    getJson<PaginatedResponse<SupplierRecord>>(
      `/suppliers?limit=${limit}&offset=${offset}`,
      { signal },
    ),

  getTransportationRoutes: (limit = 500, offset = 0, signal?: AbortSignal) =>
    getJson<PaginatedResponse<TransportationRouteRecord>>(
      `/transportation?limit=${limit}&offset=${offset}`,
      { signal },
    ),

  getScenarios: (signal?: AbortSignal) =>
    getJson<PaginatedResponse<CrisisScenarioRecord>>("/scenarios?limit=20", {
      signal,
    }),

  getInventoryBatches: (
    params: {
      facility_id?: string;
      medicine_id?: string;
      status?: string;
      limit?: number;
      offset?: number;
    },
    signal?: AbortSignal,
  ) => {
    const qs = new URLSearchParams();
    if (params.facility_id) qs.set("facility_id", params.facility_id);
    if (params.medicine_id) qs.set("medicine_id", params.medicine_id);
    if (params.status) qs.set("status", params.status);
    qs.set("limit", String(params.limit ?? 50));
    qs.set("offset", String(params.offset ?? 0));
    return getJson<PaginatedResponse<InventoryBatchRecord>>(
      `/inventory?${qs.toString()}`,
      { signal },
    );
  },

  getExpiryBatches: (
    params: {
      facility_id?: string;
      days_horizon?: number;
      include_expired?: boolean;
      limit?: number;
      offset?: number;
    },
    signal?: AbortSignal,
  ) => {
    const qs = new URLSearchParams();
    if (params.facility_id) qs.set("facility_id", params.facility_id);
    qs.set("days_horizon", String(params.days_horizon ?? 90));
    qs.set("include_expired", String(params.include_expired ?? true));
    qs.set("limit", String(params.limit ?? 150));
    qs.set("offset", String(params.offset ?? 0));
    return getJson<PaginatedResponse<ExpiryBatchInfo>>(
      `/expiry?${qs.toString()}`,
      { signal },
    );
  },

  getMedicineForecast: (
    facilityId: string,
    medicineId: string,
    horizonDays: number,
    signal?: AbortSignal,
  ) =>
    getJson<MedicineForecastResponse>(
      `/forecasts/medicine/${encodeURIComponent(facilityId)}/${encodeURIComponent(medicineId)}?horizon_days=${horizonDays}`,
      { signal },
    ),

  getPredictionUncertainty: (
    facilityId: string,
    medicineId: string,
    horizonDays: number,
    signal?: AbortSignal,
  ) =>
    getJson<PredictionUncertaintyResponse>(
      `/forecasts/uncertainty/${encodeURIComponent(facilityId)}/${encodeURIComponent(medicineId)}?horizon_days=${horizonDays}`,
      { signal },
    ),

  getPredictionExplanation: (
    facilityId: string,
    medicineId: string,
    horizonDays: number,
    signal?: AbortSignal,
  ) =>
    getJson<PredictionExplanationResponse>(
      `/forecasts/explain/${encodeURIComponent(facilityId)}/${encodeURIComponent(medicineId)}?horizon_days=${horizonDays}`,
      { signal },
    ),

  getFacilityRisk: (
    facilityId: string,
    horizonDays = 14,
    limit = 50,
    signal?: AbortSignal,
  ) =>
    getJson<RiskRankingResponse>(
      `/risk/facility/${encodeURIComponent(facilityId)}?horizon_days=${horizonDays}&limit=${limit}`,
      { signal },
    ),

  getNetworkRisk: (
    params: {
      horizon_days?: number;
      facility_type?: string;
      criticality_level?: string;
      risk_tier?: string;
      limit?: number;
      offset?: number;
    },
    signal?: AbortSignal,
  ) => {
    const qs = new URLSearchParams();
    qs.set("horizon_days", String(params.horizon_days ?? 14));
    if (params.facility_type) qs.set("facility_type", params.facility_type);
    if (params.criticality_level)
      qs.set("criticality_level", params.criticality_level);
    if (params.risk_tier) qs.set("risk_tier", params.risk_tier);
    qs.set("limit", String(params.limit ?? 100));
    qs.set("offset", String(params.offset ?? 0));
    return getJson<RiskRankingResponse>(`/risk/network?${qs.toString()}`, {
      signal,
    });
  },
};
