import { apiClient } from './client';

export interface WikiPage {
  id: number;
  notebook_id: number;
  title: string;
  slug: string;
  content?: string;
  page_type: 'entity' | 'concept' | 'topic' | 'comparison';
  source_document_ids?: number[];
  tags?: string[];
  version: number;
  created_at: string;
  updated_at?: string;
}

export interface WikiSearchResult {
  page: WikiPage;
  relevance_score: number;
  matched_section?: string;
}

export interface WikiLintResult {
  total_pages: number;
  issues: Array<{ type: string; page_id: number; description: string }>;
  suggestions: string[];
}

export const distillWiki = (notebookId: number, documentId?: number) => {
  return apiClient.post(`/api/notebooks/${notebookId}/wiki/distill`, null, {
    params: documentId ? { document_id: documentId } : {},
  }).then(r => r.data);
};

export const listWikiPages = (notebookId: number, params?: { page_type?: string; search?: string; page?: number; page_size?: number }) => {
  return apiClient.get(`/api/notebooks/${notebookId}/wiki`, { params }).then(r => r.data);
};

export const getWikiPage = (notebookId: number, pageId: number): Promise<WikiPage> => {
  return apiClient.get(`/api/notebooks/${notebookId}/wiki/${pageId}`).then(r => r.data);
};

export const updateWikiPage = (notebookId: number, pageId: number, data: Partial<WikiPage>) => {
  return apiClient.put(`/api/notebooks/${notebookId}/wiki/${pageId}`, data).then(r => r.data);
};

export const deleteWikiPage = (notebookId: number, pageId: number) => {
  return apiClient.delete(`/api/notebooks/${notebookId}/wiki/${pageId}`).then(r => r.data);
};

export const searchWiki = (notebookId: number, query: string): Promise<WikiSearchResult[]> => {
  return apiClient.get(`/api/notebooks/${notebookId}/wiki/search`, { params: { q: query } }).then(r => r.data);
};

export const lintWiki = (notebookId: number): Promise<WikiLintResult> => {
  return apiClient.post(`/api/notebooks/${notebookId}/wiki/lint`).then(r => r.data);
};
