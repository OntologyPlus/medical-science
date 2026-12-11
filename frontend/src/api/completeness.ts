import { apiClient } from './client';

export interface CompletenessCheck {
  name: string;
  status: 'passed' | 'failed' | 'warning';
  detail?: string;
}

export interface DocumentCompleteness {
  document_id: number;
  filename: string;
  score: number;
  checks: CompletenessCheck[];
  suggestions: string[];
}

export interface CategoryCoverage {
  [category: string]: {
    count: number;
    with_summary: number;
    indexed: number;
  };
}

export interface NotebookCompleteness {
  notebook_id: number;
  name: string;
  overall_score: number;
  document_count: number;
  document_scores: Array<{ document_id: number; filename: string; score: number }>;
  category_coverage: CategoryCoverage;
  suggestions: string[];
}

export const getNotebookCompleteness = (notebookId: number): Promise<NotebookCompleteness> => {
  return apiClient.get(`/api/notebooks/${notebookId}/completeness`).then(r => r.data);
};

export const getDocumentCompleteness = (notebookId: number, docId: number): Promise<DocumentCompleteness> => {
  return apiClient.get(`/api/notebooks/${notebookId}/completeness/documents/${docId}`).then(r => r.data);
};

export const checkCompleteness = (notebookId: number): Promise<NotebookCompleteness> => {
  return apiClient.post(`/api/notebooks/${notebookId}/completeness/check`).then(r => r.data);
};
