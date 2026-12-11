import { apiClient } from './client';
import type {
  ChatSession,
  ChatSessionDetail,
  ChatMessage,
  ChatMessageSource,
} from './types';

export const createSession = (
  notebookId: number,
  title?: string
): Promise<ChatSession> => {
  return apiClient.post(`/api/notebooks/${notebookId}/chats`, { title }).then((r) => r.data);
};

export const listSessions = (notebookId: number): Promise<ChatSession[]> => {
  return apiClient.get(`/api/notebooks/${notebookId}/chats`).then((r) => r.data);
};

export const getSession = (
  notebookId: number,
  sessionId: number
): Promise<ChatSessionDetail> => {
  return apiClient.get(`/api/notebooks/${notebookId}/chats/${sessionId}`).then((r) => r.data);
};

// SSE streaming response using fetch + ReadableStream
export function sendMessage(
  notebookId: number,
  sessionId: number,
  content: string,
  onSources?: (sources: ChatMessageSource[]) => void,
  signal?: AbortSignal
): AsyncGenerator<string, void, unknown> {
  const url = `/api/notebooks/${notebookId}/chats/${sessionId}/messages`;
  const token = localStorage.getItem('access_token');

  return (async function* () {
    const response = await fetch(url, {
      method: 'POST',
      signal,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ content }),
    });

    if (!response.ok) {
      throw new Error(`HTTP error! status: ${response.status}`);
    }

    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('No response body');
    }

    const decoder = new TextDecoder();
    let buffer = '';

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });

        // Split SSE data by lines
        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data:')) {
            const data = line.slice(5).trimStart();
            if (data === '[DONE]') return;
            if (data.startsWith('[ERROR]')) throw new Error(data.slice(7));
            if (data.startsWith('[SOURCES]')) {
              const sources: unknown = JSON.parse(data.slice(9));
              if (!Array.isArray(sources)) throw new Error('Invalid source event');
              onSources?.(sources as ChatMessageSource[]);
              continue;
            }
            try {
              const parsed = JSON.parse(data);
              if (parsed.content) {
                yield parsed.content;
              }
            } catch {
              // If not JSON, return text directly
              yield data;
            }
          }
        }
      }
      throw new Error('Connection ended before completion was confirmed');
    } finally {
      await reader.cancel().catch(() => {});
    }
  })();
}

export const searchHistory = (
  notebookId: number,
  query: string
): Promise<ChatMessage[]> => {
  return apiClient.get(`/api/notebooks/${notebookId}/chats/search`, {
    params: { q: query },
  }).then((r) => r.data);
};
