import { apiClient } from './client';

// ── QMS Types ──────────────────────────────────────────

export interface CAPA {
  id: number;
  capa_number: string;
  title: string;
  source?: string;
  status: string;
  responsible_person?: string;
  due_date?: string;
  description?: string;
  root_cause?: string;
  corrective_action?: string;
  preventive_action?: string;
  created_at?: string;
  updated_at?: string;
}

export interface Deviation {
  id: number;
  deviation_number: string;
  title: string;
  deviation_class: string;
  status: string;
  discovery_date?: string;
  responsible_person?: string;
  description?: string;
  impact_assessment?: string;
  capa_required: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface ChangeControl {
  id: number;
  change_number: string;
  title: string;
  change_type?: string;
  status: string;
  impact?: string;
  proposed_date?: string;
  description?: string;
  justification?: string;
  responsible_person?: string;
  created_at?: string;
  updated_at?: string;
}

export interface SOPDocument {
  id: number;
  sop_number: string;
  title: string;
  category?: string;
  version?: string;
  status: string;
  effective_date?: string;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface QMSDashboard {
  open_capas: number;
  open_deviations: number;
  open_changes: number;
  open_oos: number;
  capa_closure_rate: number;
  deviation_trend: { month: string; count: number }[];
  quality_metrics: { metric: string; value: number; target: number; unit: string }[];
}

// ── CAPAs ──────────────────────────────────────────

export const listCAPAs = (params?: { status?: string; source?: string; page?: number; page_size?: number }) =>
  apiClient.get<CAPA[]>('/api/qms/capas', { params }).then((r) => r.data);

export const getCAPA = (id: number) =>
  apiClient.get<CAPA>(`/api/qms/capas/${id}`).then((r) => r.data);

export const createCAPA = (data: Partial<CAPA>) =>
  apiClient.post<CAPA>('/api/qms/capas', data).then((r) => r.data);

export const updateCAPA = (id: number, data: Partial<CAPA>) =>
  apiClient.put<CAPA>(`/api/qms/capas/${id}`, data).then((r) => r.data);

// ── Deviations ──────────────────────────────────────────

export const listDeviations = (params?: { status?: string; deviation_class?: string; page?: number; page_size?: number }) =>
  apiClient.get<Deviation[]>('/api/qms/deviations', { params }).then((r) => r.data);

export const createDeviation = (data: Partial<Deviation>) =>
  apiClient.post<Deviation>('/api/qms/deviations', data).then((r) => r.data);

export const updateDeviation = (id: number, data: Partial<Deviation>) =>
  apiClient.put<Deviation>(`/api/qms/deviations/${id}`, data).then((r) => r.data);

// ── Change Controls ──────────────────────────────────────────

export const listChanges = (params?: { status?: string; change_type?: string; page?: number; page_size?: number }) =>
  apiClient.get<ChangeControl[]>('/api/qms/changes', { params }).then((r) => r.data);

export const createChange = (data: Partial<ChangeControl>) =>
  apiClient.post<ChangeControl>('/api/qms/changes', data).then((r) => r.data);

export const updateChange = (id: number, data: Partial<ChangeControl>) =>
  apiClient.put<ChangeControl>(`/api/qms/changes/${id}`, data).then((r) => r.data);

// ── SOPs ──────────────────────────────────────────

export const listSOPs = (params?: { status?: string; category?: string; page?: number; page_size?: number }) =>
  apiClient.get<SOPDocument[]>('/api/qms/sops', { params }).then((r) => r.data);

export const createSOP = (data: Partial<SOPDocument>) =>
  apiClient.post<SOPDocument>('/api/qms/sops', data).then((r) => r.data);

export const updateSOP = (id: number, data: Partial<SOPDocument>) =>
  apiClient.put<SOPDocument>(`/api/qms/sops/${id}`, data).then((r) => r.data);

// ── Dashboard ──────────────────────────────────────────

export const getQMSDashboard = () =>
  apiClient.get<QMSDashboard>('/api/qms/dashboard').then((r) => r.data);
