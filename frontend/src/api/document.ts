import { apiClient } from './client';
import type {
  Document,
  DocumentUploadResponse,
  DocumentChunkResponse,
} from './types';

export const getList = (notebookId: number): Promise<Document[]> => {
  return apiClient.get(`/api/notebooks/${notebookId}/documents`).then((r) => r.data);
};

export const upload = (notebookId: number, files: File[]): Promise<DocumentUploadResponse[]> => {
  const formData = new FormData();
  files.forEach((file) => {
    formData.append('files', file);
  });
  return apiClient.post(`/api/notebooks/${notebookId}/documents/upload`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }).then((r) => r.data);
};

export const getDetail = (notebookId: number, docId: number): Promise<Document> => {
  return apiClient.get(`/api/notebooks/${notebookId}/documents/${docId}`).then((r) => r.data);
};

export const getContent = (notebookId: number, docId: number): Promise<DocumentChunkResponse[]> => {
  return apiClient.get(`/api/notebooks/${notebookId}/documents/${docId}/content`).then((r) => r.data);
};

export const remove = (notebookId: number, docId: number): Promise<void> => {
  return apiClient.delete(`/api/notebooks/${notebookId}/documents/${docId}`).then((r) => r.data);
};

export interface ApprovedStudyDoc {
  id: number;
  filename: string;
  doc_category?: string;
  kind: string;
  classification?: string;
  approved_for_ai: boolean;
  version_confirmed: boolean;
  study_id?: number | null;
  page_count?: number;
  created_at?: string;
  quote_match?: {
    page_number?: number | null;
    section_title?: string | null;
    excerpt?: string | null;
  } | null;
}

export interface ApprovedStudyDocsResult {
  notebook_id: number;
  total: number;
  documents: ApprovedStudyDoc[];
  note?: string;
}

export const findApprovedStudyDocs = (
  notebookId: number,
  params?: { kinds?: string; quote?: string; study_id?: number; approved_only?: boolean },
): Promise<ApprovedStudyDocsResult> =>
  apiClient.get(`/api/notebooks/${notebookId}/documents/approved-study-docs`, { params }).then((r) => r.data);
