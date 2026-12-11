import { apiClient } from './client';
import type {
  Notebook,
  NotebookDetail,
  Document,
  DocumentChunkResponse,
  CreateNotebookData,
  AddMemberData,
} from './types';

export const getList = (): Promise<Notebook[]> => {
  return apiClient.get('/api/notebooks').then((r) => r.data);
};

export const create = (data: CreateNotebookData): Promise<Notebook> => {
  return apiClient.post('/api/notebooks', data).then((r) => r.data);
};

export const getDetail = (id: number): Promise<NotebookDetail> => {
  return apiClient.get(`/api/notebooks/${id}`).then((r) => r.data);
};

export const update = (id: number, data: Partial<CreateNotebookData>): Promise<Notebook> => {
  return apiClient.put(`/api/notebooks/${id}`, data).then((r) => r.data);
};

export const remove = (id: number): Promise<void> => {
  return apiClient.delete(`/api/notebooks/${id}`).then((r) => r.data);
};

export const addMember = (notebookId: number, data: AddMemberData): Promise<void> => {
  return apiClient.post(`/api/notebooks/${notebookId}/members`, data).then((r) => r.data);
};

export const removeMember = (notebookId: number, userId: number): Promise<void> => {
  return apiClient.delete(`/api/notebooks/${notebookId}/members/${userId}`).then((r) => r.data);
};

export const getDocumentDetail = (notebookId: number, docId: number): Promise<Document> => {
  return apiClient.get(`/api/notebooks/${notebookId}/documents/${docId}`).then((r) => r.data);
};

export const getDocumentContent = (notebookId: number, docId: number): Promise<DocumentChunkResponse[]> => {
  return apiClient.get(`/api/notebooks/${notebookId}/documents/${docId}/content`).then((r) => r.data);
};
