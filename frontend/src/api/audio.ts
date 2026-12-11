import { apiClient } from './client';
import type { AudioItem } from './types';

// Audio generation
export const generateAudio = (documentId: number, options?: { voice?: string; speed?: number }) =>
  apiClient.post<{ task_id: string; message: string }>(`/api/audio/generate`, {
    document_id: documentId,
    ...options,
  }).then((r) => r.data);

export const getAudioStatus = (taskId: string) =>
  apiClient.get<{ status: 'pending' | 'processing' | 'completed' | 'failed'; progress: number }>(`/api/audio/status/${taskId}`).then((r) => r.data);

// Audio list & retrieval
export const listAudio = (documentId?: number) =>
  apiClient.get<AudioItem[]>('/api/audio', { params: { document_id: documentId } }).then((r) => r.data);

export const getAudioUrl = (audioId: number) =>
  apiClient.get<{ audio_url: string; duration?: number }>(`/api/audio/${audioId}`).then((r) => r.data);

// Audio streaming
export const streamAudio = async function* (audioId: number, options?: { speed?: number }) {
  const response = await fetch(`/api/audio/${audioId}/stream?speed=${options?.speed || 1}`, {
    headers: { Accept: 'audio/mpeg' },
  });
  if (!response.body) return;
  const reader = response.body.getReader();
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      yield value;
    }
  } finally {
    reader.releaseLock();
  }
};
