import { apiClient } from './client';

// ── 实验模板 ──────────────────────────────────────────

export interface ExperimentTemplate {
  id: number;
  name: string;
  template_type: string;
  description?: string;
  structure?: Record<string, unknown>;
  is_glp_compliant: boolean;
  is_gmp_compliant: boolean;
  version: string;
  is_active: boolean;
  created_by?: number;
  created_at?: string;
  updated_at?: string;
}

export const listTemplates = (params?: { template_type?: string; page?: number; page_size?: number }) =>
  apiClient.get<ExperimentTemplate[]>('/api/eln/templates', { params }).then((r) => r.data);

export const getTemplate = (id: number) =>
  apiClient.get<ExperimentTemplate>(`/api/eln/templates/${id}`).then((r) => r.data);

export const createTemplate = (data: Partial<ExperimentTemplate>) =>
  apiClient.post<ExperimentTemplate>('/api/eln/templates', data).then((r) => r.data);

// ── 实验记录 ──────────────────────────────────────────

export interface ExperimentSection {
  id: number;
  section_type: string;
  title: string;
  content?: string;
  section_order: number;
}

export interface ExperimentMaterial {
  id: number;
  material_type: string;
  name: string;
  catalog_number?: string;
  batch_number?: string;
  quantity?: string;
  unit?: string;
  supplier?: string;
}

export interface ExperimentInstrumentData {
  id: number;
  instrument_name: string;
  instrument_id?: string;
  data_file_name?: string;
  data_type?: string;
  raw_data?: Record<string, unknown>;
  description?: string;
  uploaded_at?: string;
}

export interface ExperimentRecord {
  id: number;
  notebook_id?: number;
  template_id?: number;
  title: string;
  status: string;
  experiment_date?: string;
  performed_by?: number;
  reviewed_by?: number;
  reviewed_at?: string;
  objective?: string;
  conclusion?: string;
  content?: Record<string, unknown>;
  version: number;
  project_id?: number;
  created_by?: number;
  created_at?: string;
  updated_at?: string;
  sections?: ExperimentSection[];
  materials?: ExperimentMaterial[];
  instrument_data?: ExperimentInstrumentData[];
}

export const listRecords = (params?: { notebook_id?: number; status?: string; page?: number; page_size?: number }) =>
  apiClient.get<ExperimentRecord[]>('/api/eln/records', { params }).then((r) => r.data);

export const getRecord = (id: number) =>
  apiClient.get<ExperimentRecord>(`/api/eln/records/${id}`).then((r) => r.data);

export const createRecord = (data: Partial<ExperimentRecord>) =>
  apiClient.post<ExperimentRecord>('/api/eln/records', data).then((r) => r.data);

export const updateRecord = (id: number, data: Partial<ExperimentRecord>) =>
  apiClient.put<ExperimentRecord>(`/api/eln/records/${id}`, data).then((r) => r.data);

export const voidRecord = (id: number) =>
  apiClient.delete(`/api/eln/records/${id}`).then((r) => r.data);

// ── 化合物 ──────────────────────────────────────────

export interface Compound {
  id: number;
  compound_id: string;
  name: string;
  smiles?: string;
  molecular_formula?: string;
  molecular_weight?: number;
  exact_mass?: number;
  log_p?: number;
  h_bond_donors?: number;
  h_bond_acceptors?: number;
  rotatable_bonds?: number;
  tpsa?: number;
  status: string;
  project_id?: number;
  notes?: string;
  created_at?: string;
}

export const listCompounds = (params?: { search?: string; page?: number; page_size?: number }, signal?: AbortSignal) =>
  apiClient.get<Compound[]>('/api/eln/compounds', { params, signal }).then((r) => r.data);

export const getCompound = (id: number) =>
  apiClient.get<Compound>(`/api/eln/compounds/${id}`).then((r) => r.data);

export const createCompound = (data: Partial<Compound>) =>
  apiClient.post<Compound>('/api/eln/compounds', data).then((r) => r.data);

// ── 样品 ──────────────────────────────────────────

export interface Sample {
  id: number;
  sample_id: string;
  name: string;
  compound_id?: number;
  sample_type?: string;
  batch_number?: string;
  quantity?: number;
  unit?: string;
  storage_location?: string;
  storage_condition?: string;
  expiry_date?: string;
  status: string;
  experiment_id?: number;
  project_id?: number;
  notes?: string;
  created_at?: string;
}

export const listSamples = (params?: { compound_id?: number; status?: string; page?: number; page_size?: number }) =>
  apiClient.get<Sample[]>('/api/eln/samples', { params }).then((r) => r.data);

export const getSample = (id: number) =>
  apiClient.get<Sample>(`/api/eln/samples/${id}`).then((r) => r.data);

export const createSample = (data: Partial<Sample>) =>
  apiClient.post<Sample>('/api/eln/samples', data).then((r) => r.data);
