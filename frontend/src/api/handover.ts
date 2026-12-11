import { apiClient } from './client';

export interface HandoverPackage {
  id: number;
  notebook_id: number;
  title: string;
  status: 'draft' | 'ready' | 'exported';
  summary?: string;
  risk_level?: 'high' | 'medium' | 'low';
  risk_assessment?: {
    level: string;
    factors: Array<{ name: string; severity: string; description: string }>;
  };
  onboarding_path?: Array<{
    order: number;
    document_id: number;
    filename: string;
    reason: string;
  }>;
  created_by?: number;
  created_at: string;
  updated_at?: string;
}

export interface OnboardingQuestion {
  id: number;
  question: string;
  category: string;
  answer?: string;
}

export const generateHandover = (notebookId: number): Promise<HandoverPackage> => {
  return apiClient.post(`/api/notebooks/${notebookId}/handover/generate`).then(r => r.data);
};

export const listHandovers = (notebookId: number): Promise<HandoverPackage[]> => {
  return apiClient.get(`/api/notebooks/${notebookId}/handover`).then(r => r.data);
};

export const getHandover = (notebookId: number, handoverId: number): Promise<HandoverPackage> => {
  return apiClient.get(`/api/notebooks/${notebookId}/handover/${handoverId}`).then(r => r.data);
};

export const downloadHandover = (notebookId: number, handoverId: number): string => {
  return `/api/notebooks/${notebookId}/handover/${handoverId}/download`;
};

export const getOnboardingQuestions = (notebookId: number): Promise<OnboardingQuestion[]> => {
  return apiClient.get(`/api/notebooks/${notebookId}/onboarding/questions`).then(r => r.data);
};

export const generateSummary = (notebookId: number, handoverId: number): Promise<HandoverPackage> => {
  return apiClient.post(`/api/notebooks/${notebookId}/handover/${handoverId}/summary`).then(r => r.data);
};

export const assessRisk = (notebookId: number, handoverId: number): Promise<HandoverPackage> => {
  return apiClient.post(`/api/notebooks/${notebookId}/handover/${handoverId}/risk`).then(r => r.data);
};
