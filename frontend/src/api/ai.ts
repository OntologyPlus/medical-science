import { apiClient } from './client';
import type {
  SummaryResponse,
  TimelineResponse,
  AudioOverviewResponse,
  KeyFindingsResponse,
} from './types';

export const generateSummary = (notebookId: number): Promise<SummaryResponse> => {
  return apiClient.post(`/api/notebooks/${notebookId}/ai/summary`).then((r) => r.data);
};

export const generateDocSummary = (notebookId: number, docId: number): Promise<SummaryResponse> => {
  return apiClient.post(`/api/notebooks/${notebookId}/documents/${docId}/ai/summary`).then((r) => r.data);
};

export const generateTimeline = (notebookId: number): Promise<TimelineResponse> => {
  return apiClient.post(`/api/notebooks/${notebookId}/ai/timeline`).then((r) => r.data);
};

export const generateAudio = (notebookId: number): Promise<AudioOverviewResponse> => {
  return apiClient.post(`/api/notebooks/${notebookId}/ai/audio`).then((r) => r.data);
};

export const listAudio = (notebookId: number): Promise<AudioOverviewResponse[]> => {
  return apiClient.get(`/api/notebooks/${notebookId}/ai/audios`).then((r) => r.data);
};

export const generateKeyFindings = (notebookId: number): Promise<KeyFindingsResponse> => {
  return apiClient.post(`/api/notebooks/${notebookId}/ai/key-findings`).then((r) => r.data);
};
