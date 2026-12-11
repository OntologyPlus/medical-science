import { apiClient } from './client';

export type Decision = {
  id: number;
  category: string;
  scenario: string;
  reasoning?: string;
  outcome: string;
  confidence?: number;
  study_id?: number;
  subject_id?: number;
  target_type?: string;
  target_id?: number;
  target_ref?: string;
  record_hash?: string;
  created_at?: string;
  similarity?: number;
};

export type FieldConflict = {
  id: number;
  entity_type: string;
  entity_key: string;
  field_name: string;
  source_a: string;
  value_a?: string;
  source_b: string;
  value_b?: string;
  status: string;
  resolution_strategy?: string;
  resolved_value?: string;
  resolved_source?: string;
  created_at?: string;
};

export const recordDecision = (data: {
  category: string;
  scenario: string;
  reasoning?: string;
  outcome: string;
  confidence?: number;
  study_id?: number;
  subject_id?: number;
  target_type?: string;
  target_id?: number;
  target_ref?: string;
}) => apiClient.post<Decision>('/api/governance/decisions', data).then((r) => r.data);

export const listDecisions = (params?: { category?: string; study_id?: number; page?: number }) =>
  apiClient.get<{ items: Decision[]; total: number }>('/api/governance/decisions', { params }).then((r) => r.data);

export const similarDecisions = (q: string) =>
  apiClient.get<Decision[]>('/api/governance/decisions/similar', { params: { q } }).then((r) => r.data);

export const decisionChain = (id: number, direction: 'upstream' | 'downstream' = 'upstream') =>
  apiClient.get(`/api/governance/decisions/${id}/chain`, { params: { direction } }).then((r) => r.data);

export const decisionImpact = (id: number) =>
  apiClient.get(`/api/governance/decisions/${id}/impact`).then((r) => r.data);

export const addDecisionLink = (from_decision_id: number, to_decision_id: number, relationship_type = 'INFLUENCED') =>
  apiClient.post('/api/governance/decision-links', { from_decision_id, to_decision_id, relationship_type }).then((r) => r.data);

export const exportProvenance = (params?: { decision_id?: number; operation_log_id?: number; record_hash?: string }) =>
  apiClient.get('/api/governance/provenance', { params }).then((r) => r.data);

export const listConflicts = (params?: { status?: string; entity_type?: string }) =>
  apiClient.get<{ items: FieldConflict[]; total: number }>('/api/governance/conflicts', { params }).then((r) => r.data);

export const resolveConflict = (id: number, strategy: 'credibility_weighted' | 'most_recent' = 'credibility_weighted') =>
  apiClient.post(`/api/governance/conflicts/${id}/resolve`, { strategy }).then((r) => r.data);

export const listSources = () => apiClient.get('/api/governance/sources').then((r) => r.data);

export const setTemporalFact = (data: { domain: string; fact_key: string; value: unknown; notes?: string }) =>
  apiClient.post('/api/governance/temporal-facts', data).then((r) => r.data);

export const listTemporalFacts = (domain: string, fact_key?: string) =>
  apiClient.get('/api/governance/temporal-facts', { params: { domain, fact_key } }).then((r) => r.data);

export const temporalState = (domain: string, fact_key: string, valid_at?: string) =>
  apiClient.get('/api/governance/temporal-facts/state', { params: { domain, fact_key, valid_at } }).then((r) => r.data);

export const getGraph = (notebookId: number) =>
  apiClient.get(`/api/governance/graph/${notebookId}`).then((r) => r.data);

export const analyzeGraph = (notebookId: number) =>
  apiClient.post(`/api/governance/graph/${notebookId}/analyze`).then((r) => r.data);
