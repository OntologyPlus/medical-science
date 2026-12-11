import { apiClient } from './client';

// PICO结构
export interface PICO {
  population?: string;
  intervention?: string;
  comparison?: string;
  outcome?: string;
  study_design?: string;
}

// 文献
export interface Literature {
  id: number;
  notebook_id: number;
  title: string;
  authors?: string[];
  journal?: string;
  publication_year?: number;
  doi?: string;
  pmid?: string;
  disease_area?: string;
  abstract?: string;
  pico?: PICO;
  file_type?: string;
  page_count?: number;
  created_at: string;
  updated_at?: string;
}

// 文献标注
export interface LiteratureAnnotation {
  id: number;
  literature_id: number;
  user_id: number;
  page_number?: number;
  highlighted_text?: string;
  note?: string;
  color?: string;
  created_at: string;
}

// 搜索结果
export interface LiteratureSearchResult {
  literature: Literature;
  relevance_score?: number;
  matched_text?: string;
}

// API函数
export const uploadLiterature = (notebookId: number, file: File, diseaseArea?: string) => {
  const formData = new FormData();
  formData.append('file', file);
  if (diseaseArea) formData.append('disease_area', diseaseArea);
  return apiClient.post(`/api/notebooks/${notebookId}/literature`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }).then(r => r.data);
};

export const listLiterature = (notebookId: number, params?: { disease_area?: string; search?: string; page?: number; page_size?: number }) => {
  return apiClient.get(`/api/notebooks/${notebookId}/literature`, { params }).then(r => r.data);
};

export const getLiterature = (notebookId: number, literatureId: number): Promise<Literature> => {
  return apiClient.get(`/api/notebooks/${notebookId}/literature/${literatureId}`).then(r => r.data);
};

export const deleteLiterature = (notebookId: number, literatureId: number) => {
  return apiClient.delete(`/api/notebooks/${notebookId}/literature/${literatureId}`).then(r => r.data);
};

export const generatePICO = (notebookId: number, literatureId: number): Promise<Literature> => {
  return apiClient.post(`/api/notebooks/${notebookId}/literature/${literatureId}/pico`).then(r => r.data);
};

export const addAnnotation = (notebookId: number, literatureId: number, data: { page_number?: number; highlighted_text?: string; note?: string; color?: string }) => {
  return apiClient.post(`/api/notebooks/${notebookId}/literature/${literatureId}/annotations`, data).then(r => r.data);
};

export const listAnnotations = (notebookId: number, literatureId: number): Promise<LiteratureAnnotation[]> => {
  return apiClient.get(`/api/notebooks/${notebookId}/literature/${literatureId}/annotations`).then(r => r.data);
};

export const deleteAnnotation = (notebookId: number, literatureId: number, annotationId: number) => {
  return apiClient.delete(`/api/notebooks/${notebookId}/literature/${literatureId}/annotations/${annotationId}`).then(r => r.data);
};

export const searchLiterature = (notebookId: number, query: string): Promise<LiteratureSearchResult[]> => {
  return apiClient.get(`/api/notebooks/${notebookId}/literature/search`, { params: { q: query } }).then(r => r.data);
};
