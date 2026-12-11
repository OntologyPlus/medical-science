import { apiClient } from './client';

export interface DashboardStats {
  notebooks: number;
  studies: number;
  documents: number;
  writings: number | null;
}

export interface RecentActivity {
  id: number;
  type: 'study';
  description: string;
  timestamp?: string;
}

export interface TrendData {
  date: string;
  studies: number;
  documents: number;
}

export interface WorkQueue {
  recent_draft_count: number | null;
  high_risk_count: number | null;
  drafts: { id: number; notebook_id: number; kind: 'csr' | 'protocol'; title: string; created_at: string }[];
  medical?: {
    pending_ae_review_count: number;
    changed_ae_count: number;
    new_sae_count: number;
    open_query_count: number;
    recent_studies: Array<{ id: number; name: string }>;
  } | null;
}

export const getStats = () => apiClient.get<DashboardStats>('/api/dashboard/stats').then(result => result.data);
export const getActivities = () => apiClient.get<RecentActivity[]>('/api/dashboard/activities').then(result => result.data);
export const getTrend = (days: number) => apiClient.get<TrendData[]>('/api/dashboard/trend', { params: { days } }).then(result => result.data);
export const getWorkQueue = () => apiClient.get<WorkQueue>('/api/dashboard/work-queue').then(result => result.data);
