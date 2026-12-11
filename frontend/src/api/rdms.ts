import { apiClient } from './client';

// ── RDMS Types ──────────────────────────────────────────

export interface RDProject {
  id: number;
  project_code: string;
  name: string;
  therapeutic_area?: string;
  project_type?: string;
  status: string;
  priority: string;
  current_phase?: string;
  progress_percent?: number;
  planned_start_date?: string;
  planned_end_date?: string;
  actual_start_date?: string;
  actual_end_date?: string;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface RDTask {
  id: number;
  project_id: number;
  parent_id?: number;
  wbs_code: string;
  name: string;
  status: string;
  assignee?: string;
  planned_start_date?: string;
  planned_end_date?: string;
  actual_start_date?: string;
  actual_end_date?: string;
  progress_percent?: number;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface RDMilestone {
  id: number;
  project_id: number;
  milestone_type: string;
  name: string;
  planned_date?: string;
  actual_date?: string;
  is_completed: boolean;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface GateReview {
  id: number;
  project_id: number;
  gate_name: string;
  decision: string;
  review_date?: string;
  reviewer?: string;
  comments?: string;
  created_at?: string;
  updated_at?: string;
}

export interface RDBudget {
  id: number;
  project_id: number;
  category: string;
  description?: string;
  planned_amount: number;
  actual_amount?: number;
  variance?: number;
  created_at?: string;
  updated_at?: string;
}

export interface RDProjectDashboard {
  total_projects: number;
  active_projects: number;
  at_risk_projects: number;
  completion_rate: number;
  projects_by_status: Record<string, number>;
  projects_by_therapeutic_area: Record<string, number>;
}

// ── Projects ──────────────────────────────────────────

export const listProjects = (params?: { status?: string; therapeutic_area?: string; page?: number; page_size?: number }) =>
  apiClient.get<RDProject[]>('/api/rdms/projects', { params }).then((r) => r.data);

export const getProject = (id: number) =>
  apiClient.get<RDProject>(`/api/rdms/projects/${id}`).then((r) => r.data);

export const createProject = (data: Partial<RDProject>) =>
  apiClient.post<RDProject>('/api/rdms/projects', data).then((r) => r.data);

export const updateProject = (id: number, data: Partial<RDProject>) =>
  apiClient.put<RDProject>(`/api/rdms/projects/${id}`, data).then((r) => r.data);

// ── Tasks ──────────────────────────────────────────

export const listTasks = (projectId: number) =>
  apiClient.get<RDTask[]>(`/api/rdms/projects/${projectId}/tasks`).then((r) => r.data);

export const createTask = (projectId: number, data: Partial<RDTask>) =>
  apiClient.post<RDTask>(`/api/rdms/projects/${projectId}/tasks`, data).then((r) => r.data);

// ── Milestones ──────────────────────────────────────────

export const listMilestones = (projectId: number) =>
  apiClient.get<RDMilestone[]>(`/api/rdms/projects/${projectId}/milestones`).then((r) => r.data);

export const createMilestone = (projectId: number, data: Partial<RDMilestone>) =>
  apiClient.post<RDMilestone>(`/api/rdms/projects/${projectId}/milestones`, data).then((r) => r.data);

// ── Gate Reviews ──────────────────────────────────────────

export const listGateReviews = (projectId: number) =>
  apiClient.get<GateReview[]>(`/api/rdms/projects/${projectId}/gate-reviews`).then((r) => r.data);

export const createGateReview = (projectId: number, data: Partial<GateReview>) =>
  apiClient.post<GateReview>(`/api/rdms/projects/${projectId}/gate-reviews`, data).then((r) => r.data);

// ── Budgets ──────────────────────────────────────────

export const listBudgets = (projectId: number) =>
  apiClient.get<RDBudget[]>(`/api/rdms/projects/${projectId}/budgets`).then((r) => r.data);

export const createBudget = (projectId: number, data: Partial<RDBudget>) =>
  apiClient.post<RDBudget>(`/api/rdms/projects/${projectId}/budgets`, data).then((r) => r.data);

// ── Dashboard ──────────────────────────────────────────

export const getRDMSDashboard = () =>
  apiClient.get<RDProjectDashboard>('/api/rdms/dashboard').then((r) => r.data);
