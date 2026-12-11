import { apiClient } from './client';

// ── LIMS Types ──────────────────────────────────────────

export interface LIMSSample {
  id: number;
  sample_id: string;
  product_name?: string;
  batch_number?: string;
  sample_type?: string;
  status: string;
  storage_location?: string;
  received_date?: string;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface LIMSTestRequest {
  id: number;
  request_number: string;
  sample_id?: number;
  sample_info?: string;
  test_name: string;
  priority?: string;
  status: string;
  due_date?: string;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface LIMSMethod {
  id: number;
  method_code: string;
  method_name: string;
  version?: string;
  status: string;
  validation_status?: string;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface LIMSResult {
  id: number;
  test_request_id: number;
  parameter: string;
  value: string;
  unit?: string;
  specification?: string;
  is_oos: boolean;
  created_at?: string;
}

export interface LIMSStabilityStudy {
  id: number;
  study_number: string;
  product_name?: string;
  batch_number?: string;
  status: string;
  start_date?: string;
  end_date?: string;
  conditions?: string;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface LIMSDashboard {
  total_samples: number;
  pending_tests: number;
  oos_count: number;
  completed_today: number;
  samples_by_status: Record<string, number>;
  tests_by_priority: Record<string, number>;
}

// ── Samples ──────────────────────────────────────────

export const listSamples = (params?: { status?: string; sample_type?: string; page?: number; page_size?: number }) =>
  apiClient.get<LIMSSample[]>('/api/lims/samples', { params }).then((r) => r.data);

export const createSample = (data: Partial<LIMSSample>) =>
  apiClient.post<LIMSSample>('/api/lims/samples', data).then((r) => r.data);

// ── Test Requests ──────────────────────────────────────────

export const listTestRequests = (params?: { status?: string; priority?: string; page?: number; page_size?: number }) =>
  apiClient.get<LIMSTestRequest[]>('/api/lims/test-requests', { params }).then((r) => r.data);

export const createTestRequest = (data: Partial<LIMSTestRequest>) =>
  apiClient.post<LIMSTestRequest>('/api/lims/test-requests', data).then((r) => r.data);

// ── Methods ──────────────────────────────────────────

export const listMethods = (params?: { status?: string; validation_status?: string; page?: number; page_size?: number }) =>
  apiClient.get<LIMSMethod[]>('/api/lims/methods', { params }).then((r) => r.data);

export const createMethod = (data: Partial<LIMSMethod>) =>
  apiClient.post<LIMSMethod>('/api/lims/methods', data).then((r) => r.data);

// ── Stability ──────────────────────────────────────────

export const listStabilityStudies = (params?: { status?: string; page?: number; page_size?: number }) =>
  apiClient.get<LIMSStabilityStudy[]>('/api/lims/stability', { params }).then((r) => r.data);

export const createStabilityStudy = (data: Partial<LIMSStabilityStudy>) =>
  apiClient.post<LIMSStabilityStudy>('/api/lims/stability', data).then((r) => r.data);

// ── Dashboard ──────────────────────────────────────────

export const getLIMSDashboard = () =>
  apiClient.get<LIMSDashboard>('/api/lims/dashboard').then((r) => r.data);
