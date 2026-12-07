export interface PlannedModuleStatus {
  id: string;
  name: string;
  phase_status: string;
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  phase: number;
  environment: string;
  timestamp_utc: string;
  uptime_seconds: number;
  python_version: string;
  cors_origins: string[];
  planned_modules: PlannedModuleStatus[];
}
