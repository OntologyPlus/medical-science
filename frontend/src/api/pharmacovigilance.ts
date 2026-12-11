import { apiClient } from './client';

// ── ICSR ──────────────────────────────────────────

export interface ICSREvent {
  id: number;
  event_term: string;
  meddra_pt?: string;
  meddra_soc?: string;
  event_onset_date?: string;
  severity?: string;
  causality?: string;
  expectedness?: string;
  action_taken?: string;
  outcome?: string;
}

export interface ICSRCase {
  id: number;
  study_id?: number;
  safety_report_id?: string;
  case_number: string;
  seriousness: string;
  is_susar: boolean;
  clock_type?: string;
  regulatory_deadline?: string;
  clock_status?: string;
  patient_initials?: string;
  patient_age?: string;
  patient_gender?: string;
  event_onset_date?: string;
  report_received_date?: string;
  reporter_type?: string;
  drug_name?: string;
  drug_indication?: string;
  causality?: string;
  expectedness?: string;
  outcome?: string;
  status: string;
  narrative?: string;
  created_at?: string;
  events?: ICSREvent[];
}

export interface SafetySignal {
  id: number;
  signal_number: string;
  signal_name: string;
  meddra_pt?: string;
  meddra_soc?: string;
  drug_name?: string;
  source?: string;
  prr?: number;
  prr_ci_lower?: number;
  prr_ci_upper?: number;
  ror?: number;
  ror_ci_lower?: number;
  ror_ci_upper?: number;
  status: string;
  priority: string;
  description?: string;
  created_at?: string;
  assessments?: SignalAssessment[];
}

export interface SignalAssessment {
  id: number;
  assessment_type: string;
  conclusion?: string;
  recommendation?: string;
  action_taken?: string;
  assessed_at?: string;
}

export interface MedDRASearchResult {
  llt_code?: string;
  llt_name?: string;
  pt_code?: string;
  pt_name?: string;
  soc_code?: string;
  soc_name?: string;
}

export interface PVDashboard {
  total_icsr: number;
  open_icsr: number;
  susar_count: number;
  pending_submissions: number;
  overdue_submissions: number;
  active_signals: number;
  icsr_by_status: Record<string, number>;
  icsr_by_seriousness: Record<string, number>;
  icsr_trend: { month: string; count: number }[];
  signal_by_soc: { soc: string; count: number }[];
}

// ── ICSR API ──────────────────────────────────────────

export const listICSR = (params?: { study_id?: number; status?: string; seriousness?: string; is_susar?: boolean; page?: number; page_size?: number; search?: string }, signal?: AbortSignal) =>
  apiClient.get<ICSRCase[]>('/api/pv/icsr', { params, signal }).then((r) => r.data);

export const getICSR = (caseId: number) =>
  apiClient.get<ICSRCase>(`/api/pv/icsr/${caseId}`).then((r) => r.data);

export const createICSR = (data: Record<string, unknown>) =>
  apiClient.post<ICSRCase>('/api/pv/icsr', data).then((r) => r.data);

export const updateICSR = (caseId: number, data: Record<string, unknown>) =>
  apiClient.put<ICSRCase>(`/api/pv/icsr/${caseId}`, data).then((r) => r.data);

// ── MedDRA ──────────────────────────────────────────

export const searchMedDRA = (q: string, limit?: number) =>
  apiClient.get<MedDRASearchResult[]>('/api/pv/meddra/search', { params: { q, limit } }).then((r) => r.data);

// ── Signals ──────────────────────────────────────────

export const listSignals = (params?: { status?: string; priority?: string; page?: number; page_size?: number }) =>
  apiClient.get<SafetySignal[]>('/api/pv/signals', { params }).then((r) => r.data);

export const getSignal = (signalId: number) =>
  apiClient.get<SafetySignal>(`/api/pv/signals/${signalId}`).then((r) => r.data);

export const createSignal = (data: Record<string, unknown>) =>
  apiClient.post<SafetySignal>('/api/pv/signals', data).then((r) => r.data);

export const addSignalAssessment = (signalId: number, data: Record<string, unknown>) =>
  apiClient.post<SignalAssessment>(`/api/pv/signals/${signalId}/assessments`, data).then((r) => r.data);

export const detectSignals = (studyId?: number) =>
  apiClient.post('/api/pv/detect-signals', null, { params: studyId ? { study_id: studyId } : {} }).then((r) => r.data);

export const getReportingClocks = (studyId?: number) =>
  apiClient.get('/api/pv/clocks', { params: studyId ? { study_id: studyId } : {} }).then((r) => r.data);

export const validateE2BXml = (caseId: number) =>
  apiClient.get(`/api/pv/icsr/${caseId}/e2b-xml/validate`).then((r) => r.data);

// ── Dashboard ──────────────────────────────────────────

export const getPVDashboard = (studyId?: number) =>
  apiClient.get<PVDashboard>('/api/pv/dashboard', { params: { study_id: studyId } }).then((r) => r.data);

// ── E2B XML ──────────────────────────────────────────

export const generateE2BXml = (caseId: number) =>
  apiClient.get(`/api/pv/icsr/${caseId}/e2b-xml`, { responseType: 'text' }).then((r) => r.data);
