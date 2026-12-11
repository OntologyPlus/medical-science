import { apiClient } from './client';
import type {
  CompetitorDrug,
  ClinicalTrial,
  TargetDrug,
  Milestone,
  TrialEndpoint,
} from './types';

// Competitor Drugs
export const listCompetitorDrugs = (params?: { target?: string; phase?: string; manufacturer?: string }) =>
  apiClient.get<{ items: CompetitorDrug[]; total: number }>('/api/competitor/drugs', { params }).then((r) => r.data);

export const getCompetitorDrug = (id: number) =>
  apiClient.get<CompetitorDrug>(`/api/competitor/drugs/${id}`).then((r) => r.data);

export const addCompetitorDrug = (data: {
  name: string;
  target: string;
  phase: string;
  manufacturer: string;
  indication: string;
  mechanism?: string;
}) =>
  apiClient.post<CompetitorDrug>('/api/competitor/drugs', data).then((r) => r.data);

export const updateCompetitorDrug = (id: number, data: Partial<CompetitorDrug>) =>
  apiClient.put<CompetitorDrug>(`/api/competitor/drugs/${id}`, data).then((r) => r.data);

export const deleteCompetitorDrug = (id: number) =>
  apiClient.delete(`/api/competitor/drugs/${id}`).then((r) => r.data);

// Clinical Trials
export const listTrials = (params?: { drug_id?: number; target?: string; phase?: string }) =>
  apiClient.get<{ items: ClinicalTrial[]; total: number }>('/api/competitor/trials', { params }).then((r) => r.data);

export const getTrial = (id: number) =>
  apiClient.get<ClinicalTrial>(`/api/competitor/trials/${id}`).then((r) => r.data);

export const syncTrialFromClinicalTrials = (nctId: string, drugId?: number) =>
  apiClient.post(`/api/competitor/trials/sync`, { nct_id: nctId, drug_id: drugId }).then((r) => r.data);

export const createTrial = (data: {
  nct_id: string;
  title: string;
  phase: string;
  status?: string;
  enrollment?: number;
  start_date?: string;
  drug_id?: number;
}) =>
  apiClient.post<ClinicalTrial>('/api/competitor/trials', data).then((r) => r.data);

export const getTrialEndpoints = (trialId: number) =>
  apiClient.get<TrialEndpoint[]>(`/api/competitor/trials/${trialId}/endpoints`).then((r) => r.data);

// Target Analysis
export const getTargetAnalysis = (target: string) =>
  apiClient.get<{
    drugs: TargetDrug[];
    milestones: Milestone[];
    landscape: { manufacturer: string; drug_count: number; phases: Record<string, number> }[];
    summary: string;
  }>(`/api/competitor/target/${target}`).then((r) => r.data);

export const listTargets = () =>
  apiClient.get<{ target: string; drug_count: number }[]>('/api/competitor/targets').then((r) => r.data);

export interface TargetReport {
  target_name: string;
  mechanism: string;
  drug_count: number;
  trial_count: number;
  drugs: { id: number; name: string; manufacturer: string; phase: string; indications?: string[] }[];
  milestones: { drug_name: string; event: string; date: string; source?: string }[];
  phase_distribution: Record<string, number>;
  status_distribution: Record<string, number>;
}

export const generateTargetReport = (target: string) =>
  apiClient.get<TargetReport>(`/api/competitor/target/${target}/report`).then((r) => r.data);

// Milestones
export const getDrugMilestones = (drugId: number) =>
  apiClient.get<Milestone[]>(`/api/competitor/drugs/${drugId}/milestones`).then((r) => r.data);

export const addMilestone = (drugId: number, data: Omit<Milestone, 'source'>) =>
  apiClient.post<Milestone>(`/api/competitor/drugs/${drugId}/milestones`, data).then((r) => r.data);

// Regulatory Info
export const listRegulatoryInfo = (drugId: number) =>
  apiClient.get<Array<{ id: number; drug_id: number; agency: string; submission_type: string; status: string; date?: string; details?: string }>>(`/api/competitor/drugs/${drugId}/regulatory`).then((r) => r.data);

export const addRegulatoryInfo = (drugId: number, data: { agency: string; submission_type: string; status: string; date?: string; details?: string }) =>
  apiClient.post(`/api/competitor/drugs/${drugId}/regulatory`, data).then((r) => r.data);

// Report
export const generateMonthlyReport = (data: { target?: string; drug_ids?: number[]; date_range?: [string, string] }) =>
  apiClient.post('/api/competitor/report/generate', data).then((r) => r.data);

// Sync
export const syncFromCTGov = (nctId: string, drugId?: number) =>
  apiClient.post(`/api/competitor/sync/ctgov/${nctId}`, null, { params: drugId ? { drug_id: drugId } : undefined }).then((r) => r.data);

export const batchSync = (data: { nct_ids?: string[]; condition?: string; drug_ids?: number[] }) =>
  apiClient.post('/api/competitor/sync/batch', data).then((r) => r.data);

export const importVirtualCommercial = (source: 'yaozhi' | 'mofang') =>
  apiClient.post('/api/competitor/import-virtual-commercial', null, { params: { source } }).then((r) => r.data);

export interface TrialCompareCell {
  group_title?: string | null;
  param_value?: string | number | null;
  dispersion_value?: string | number | null;
  p_value?: string | number | null;
  units?: string | null;
}

export interface TrialCompareResult {
  nct_ids: string[];
  note?: string;
  trials: { nct_id: string; has_results: boolean; message?: string; primary_outcome_count?: number }[];
  matrix: {
    outcome_type: string;
    measure: string;
    time_frame?: string;
    by_nct: Record<string, TrialCompareCell[] | null>;
  }[];
}

export const compareTrialResults = (nctIds: string[]) =>
  apiClient.post<TrialCompareResult>('/api/competitor/trials/compare-results', { nct_ids: nctIds }).then((r) => r.data);
