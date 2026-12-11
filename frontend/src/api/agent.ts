import { queryOptions } from '@tanstack/react-query';
import { apiClient } from './client';

export type AgentKind = 'knowledge' | 'competitor' | 'monitoring' | 'csr';
export type AgentScope = { id: number; name: string };
export type AgentSource = { evidence_id: string; document_name: string; document_id: number; page_number?: number; content: string };
export interface AgentRun {
  id: string;
  kind: AgentKind;
  scope_id: number;
  scope_type: string;
  actor_id: number;
  status: string;
  created_at: string;
  error?: string;
  events?: { id: number; type: string; created_at: string }[];
  reviews?: { reviewer_id: number; outcome: string; reason: string; created_at: string }[];
  output?: {
    output_hash: string;
    answer?: string;
    draft?: string;
    sources?: AgentSource[];
    claims?: { text: string; quote: string; checks_passed: boolean }[];
    candidates?: { title: string; query_draft: string }[];
    changes?: { nct_id: string; source_url: string; observed_at: string; changes: unknown }[];
  };
}

export const fetchAgentData = <T,>(path: string, params?: Record<string, number>) =>
  apiClient.get<T>(`/api/agent/${path}`, { params }).then(response => response.data);

export const isExecuting = (run?: Pick<AgentRun, 'status'>) => run?.status === 'QUEUED' || run?.status === 'RUNNING';

export const agentRunsQuery = queryOptions({
  queryKey: ['agent', 'runs'],
  queryFn: () => fetchAgentData<AgentRun[]>('runs'),
});
