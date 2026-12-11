import { apiClient } from './client';

// ── Regulatory Types ──────────────────────────────────────────

export interface RegulatorySubmission {
  id: number;
  submission_number: string;
  title: string;
  submission_type?: string;
  authority?: string;
  status: string;
  planned_submission_date?: string;
  actual_submission_date?: string;
  regulatory_lead?: string;
  description?: string;
  created_at?: string;
  updated_at?: string;
}

export interface SubmissionTimeline {
  id: number;
  submission_id: number;
  milestone: string;
  planned_date?: string;
  actual_date?: string;
  status: string;
  notes?: string;
}

export interface RegulatoryQuestion {
  id: number;
  submission_id: number;
  question_number: string;
  submission_info?: string;
  question_text: string;
  question_category?: string;
  response_status: string;
  response_deadline?: string;
  response_text?: string;
  created_at?: string;
  updated_at?: string;
}

export interface eCTDModule {
  id: number;
  submission_id: number;
  section: string;
  section_title: string;
  status: string;
  version?: string;
  completeness_percent: number;
  author?: string;
  last_updated?: string;
}

export interface RegulatoryDashboard {
  total_submissions: number;
  under_review: number;
  open_questions: number;
  upcoming_deadlines: number;
  submissions_by_status: Record<string, number>;
  submissions_by_authority: Record<string, number>;
}

// ── Submissions ──────────────────────────────────────────

export const listSubmissions = (params?: { status?: string; authority?: string; page?: number; page_size?: number }) =>
  apiClient.get<RegulatorySubmission[]>('/api/regulatory/submissions', { params }).then((r) => r.data);

export const createSubmission = (data: Partial<RegulatorySubmission>) =>
  apiClient.post<RegulatorySubmission>('/api/regulatory/submissions', data).then((r) => r.data);

export const updateSubmission = (id: number, data: Partial<RegulatorySubmission>) =>
  apiClient.put<RegulatorySubmission>(`/api/regulatory/submissions/${id}`, data).then((r) => r.data);

// ── Timelines ──────────────────────────────────────────

export const listTimelines = (submissionId: number) =>
  apiClient.get<SubmissionTimeline[]>(`/api/regulatory/submissions/${submissionId}/timelines`).then((r) => r.data);

// ── Questions ──────────────────────────────────────────

export const listQuestions = (submissionId: number, params?: { response_status?: string; page?: number; page_size?: number }) =>
  apiClient.get<RegulatoryQuestion[]>(`/api/regulatory/submissions/${submissionId}/questions`, { params }).then((r) => r.data);

export const createQuestion = (submissionId: number, data: Partial<RegulatoryQuestion>) =>
  apiClient.post<RegulatoryQuestion>(`/api/regulatory/submissions/${submissionId}/questions`, data).then((r) => r.data);

// ── eCTD Modules ──────────────────────────────────────────

export const listECTDModules = (submissionId: number, params?: { status?: string; page?: number; page_size?: number }) =>
  apiClient.get<eCTDModule[]>(`/api/regulatory/submissions/${submissionId}/ectd-modules`, { params }).then((r) => r.data);

export const createECTDModule = (submissionId: number, data: Partial<eCTDModule>) =>
  apiClient.post<eCTDModule>(`/api/regulatory/submissions/${submissionId}/ectd-modules`, data).then((r) => r.data);

// ── Dashboard ──────────────────────────────────────────

export const getRegulatoryDashboard = () =>
  apiClient.get<RegulatoryDashboard>('/api/regulatory/dashboard').then((r) => r.data);

// ── File Tree ──────────────────────────────────────────

export interface RegCoreFileNode {
  id: number;
  parent_id: number;
  name: string;
  path: string;
  object_type: string;
  ctd_module?: string;
  status?: number;
}

export interface RegFileVersion {
  id: number;
  version_seq: number;
  file_name?: string;
  change_type?: string;
  content_hash?: string;
  is_current_version?: boolean;
  created_at?: string;
}

export const getFileTree = (submissionId: number) =>
  apiClient.get<RegCoreFileNode[]>(`/api/regulatory/submissions/${submissionId}/files/tree`).then((r) => r.data);

export const createFileNode = (submissionId: number, data: { name: string; object_type?: string; parent_id?: number; ctd_module?: string }) =>
  apiClient.post(`/api/regulatory/submissions/${submissionId}/files/tree`, data).then((r) => r.data);

export const listFileVersions = (submissionId: number, fileId: number) =>
  apiClient.get<RegFileVersion[]>(`/api/regulatory/submissions/${submissionId}/files/${fileId}/versions`).then((r) => r.data);

export const migrateEctdModules = (submissionId: number) =>
  apiClient.post(`/api/regulatory/submissions/${submissionId}/files/migrate-modules`).then((r) => r.data);

// ── Compliance Audit ──────────────────────────────────────────

export const listComplianceRuns = (submissionId: number) =>
  apiClient.get(`/api/regulatory/compliance/submissions/${submissionId}/runs`).then((r) => r.data);

export const startComplianceRun = (submissionId: number, data: { specification_id: number; scope_directory_id?: number }) =>
  apiClient.post(`/api/regulatory/compliance/submissions/${submissionId}/runs`, data).then((r) => r.data);

export const executeComplianceRun = (runId: number) =>
  apiClient.post(`/api/regulatory/compliance/runs/${runId}/execute`).then((r) => r.data);

export const listGapReports = (submissionId: number) =>
  apiClient.get(`/api/regulatory/compliance/submissions/${submissionId}/gap-reports`).then((r) => r.data);

export const createGapReport = (submissionId: number, ctdModule: string) =>
  apiClient.post(`/api/regulatory/compliance/submissions/${submissionId}/gap-reports`, { ctd_module: ctdModule }).then((r) => r.data);

// ── Triage ──────────────────────────────────────────

export const listTriageRuns = (submissionId: number) =>
  apiClient.get(`/api/regulatory/triage/submissions/${submissionId}/runs`).then((r) => r.data);

export const listTriageIssues = (runId: number) =>
  apiClient.get(`/api/regulatory/triage/runs/${runId}/issues`).then((r) => r.data);

export const listAiChecks = (submissionId: number) =>
  apiClient.get(`/api/regulatory/triage/submissions/${submissionId}/ai-checks`).then((r) => r.data);

export const listTriageMeetings = (submissionId: number) =>
  apiClient.get(`/api/regulatory/triage/submissions/${submissionId}/meetings`).then((r) => r.data);

export const getTriageIssue = (issueId: number) =>
  apiClient.get(`/api/regulatory/triage/issues/${issueId}`).then((r) => r.data);

export const classifyTriageIssue = (issueId: number, triage_type: string, reason = '') =>
  apiClient.post(`/api/regulatory/triage/issues/${issueId}/classify`, { triage_type, reason }).then((r) => r.data);

export const confirmTriageIssue = (issueId: number) =>
  apiClient.post(`/api/regulatory/triage/issues/${issueId}/confirm`).then((r) => r.data);

export const closeTriageIssue = (issueId: number, reason: string) =>
  apiClient.post(`/api/regulatory/triage/issues/${issueId}/close`, { reason }).then((r) => r.data);

export const createTriageTask = (issueId: number, data: {
  task_name: string; treatment_requirement: string; deliverable_requirement: string; acceptance_criteria: string;
}) => apiClient.post(`/api/regulatory/triage/issues/${issueId}/tasks`, data).then((r) => r.data);

export const listTriageTasks = (runId: number) =>
  apiClient.get(`/api/regulatory/triage/runs/${runId}/tasks`).then((r) => r.data);

export const listTriageScope = (runId: number) =>
  apiClient.get(`/api/regulatory/triage/runs/${runId}/scope`).then((r) => r.data);

export const listTriageGates = (runId: number) =>
  apiClient.get(`/api/regulatory/triage/runs/${runId}/gates`).then((r) => r.data);

export const getTriageMeeting = (meetingId: number) =>
  apiClient.get(`/api/regulatory/triage/meetings/${meetingId}`).then((r) => r.data);

export const listTriageReports = (submissionId: number) =>
  apiClient.get(`/api/regulatory/triage/submissions/${submissionId}/reports`).then((r) => r.data);

