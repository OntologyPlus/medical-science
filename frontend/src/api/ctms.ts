import { apiClient } from './client';

// ── CTMS ──────────────────────────────────────────

export interface Site {
  id: number;
  study_id: number;
  site_number: string;
  site_name: string;
  institution?: string;
  country?: string;
  province?: string;
  city?: string;
  pi_name?: string;
  pi_email?: string;
  pi_phone?: string;
  bed_count?: number;
  specialty?: string;
  status: string;
  enrollment_target?: number;
  activation_date?: string;
  closure_date?: string;
  notes?: string;
  contacts?: SiteContact[];
}

export interface SiteContact {
  id: number;
  name: string;
  role?: string;
  email?: string;
  phone?: string;
  is_primary: boolean;
}

export interface MonitoringVisit {
  id: number;
  study_id: number;
  site_id: number;
  visit_type: string;
  status: string;
  planned_date?: string;
  actual_date?: string;
  monitor_name?: string;
  visit_scope?: string;
  visit_findings?: string;
  action_items?: string;
  follow_up_required: boolean;
  findings?: VisitFinding[];
}

export interface VisitFinding {
  id: number;
  category: string;
  severity?: string;
  description: string;
  recommendation?: string;
  capa_required: boolean;
  status: string;
}

export interface EnrollmentTrendPoint {
  month: string;
  count: number;
}

export interface RiskHeatmapCell {
  indicator_id: number;
  indicator_name: string;
  site_id: number;
  site_name: string;
  risk_level: string | null;
  measured_value?: number | null;
  status: string | null;
}

export interface CTMSDashboard {
  total_sites: number;
  active_sites: number;
  total_enrolled: number;
  enrollment_target: number;
  enrollment_rate: number;
  pending_visits: number;
  open_findings: number;
  active_risks: number;
  site_status_distribution: Record<string, number>;
  enrollment_trend: EnrollmentTrendPoint[];
  risk_heatmap: RiskHeatmapCell[];
}

export const listSites = (studyId: number, params?: { status?: string; page?: number; page_size?: number }) =>
  apiClient.get<Site[]>(`/api/ctms/studies/${studyId}/sites`, { params }).then((r) => r.data);

export const getSite = (siteId: number) =>
  apiClient.get<Site>(`/api/ctms/sites/${siteId}`).then((r) => r.data);

export const createSite = (studyId: number, data: Partial<Site>) =>
  apiClient.post<Site>(`/api/ctms/studies/${studyId}/sites`, data).then((r) => r.data);

export const updateSite = (siteId: number, data: Partial<Site>) =>
  apiClient.put<Site>(`/api/ctms/sites/${siteId}`, data).then((r) => r.data);

export const listVisits = (studyId: number, params?: { site_id?: number; status?: string }) =>
  apiClient.get<MonitoringVisit[]>(`/api/ctms/studies/${studyId}/visits`, { params }).then((r) => r.data);

export const createVisit = (studyId: number, data: Partial<MonitoringVisit>) =>
  apiClient.post<MonitoringVisit>(`/api/ctms/studies/${studyId}/visits`, data).then((r) => r.data);

export const updateVisit = (visitId: number, data: Partial<MonitoringVisit>) =>
  apiClient.put<MonitoringVisit>(`/api/ctms/visits/${visitId}`, data).then((r) => r.data);

export const getCTMSDashboard = (studyId: number) =>
  apiClient.get<CTMSDashboard>(`/api/ctms/studies/${studyId}/dashboard`).then((r) => r.data);
