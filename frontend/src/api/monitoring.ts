import type { AETrend, AESpectrum, AEUpgrade, AlertItem, GroupCompareData, LabPopulation, MissingAE, PatientProfile, PopulationData, ProtocolDeviation, ProtocolDeviationSite, SiteCompareData, SubjectAE } from './studyDetails';
export type { PatientProfile, ProtocolDeviation, SubjectAE } from './studyDetails';
import { apiClient } from './client';
import type {
  Study,
  EfficacySeries,
  SafetySummary,
  LabTestSeries,
  LabTestDataPoint,
  PatientEvent,
  EnrollmentCheckResult,
  EnrollmentCriterion,
} from './types';

// Study CRUD
type StudyResponse = Study & { protocol_id?: string; subjects_count?: number };
const toStudy = (study: StudyResponse): Study => ({
  ...study,
  protocol_number: study.protocol_number ?? study.protocol_id,
  subject_count: study.subject_count ?? study.subjects_count ?? 0,
});
export const listStudies = () =>
  apiClient.get<StudyResponse[]>('/api/studies').then(r => r.data.map(toStudy));

export const searchStudies = (search: string, signal?: AbortSignal) =>
  apiClient.get<StudyResponse[]>('/api/studies', { params: { search, page_size: 8 }, signal }).then(r => r.data.map(toStudy));

export const getStudy = (id: number) =>
  apiClient.get<StudyResponse>(`/api/studies/${id}`).then(r => toStudy(r.data));

export const createStudy = (data: Omit<Study, 'id' | 'created_at'>) =>
  apiClient.post<Study>('/api/studies', data).then((r) => r.data);

export const updateStudy = (id: number, data: Partial<Study>) =>
  apiClient.put<Study>(`/api/studies/${id}`, data).then((r) => r.data);

export const deleteStudy = (id: number) =>
  apiClient.delete(`/api/studies/${id}`).then((r) => r.data);

interface MeasurementRow {
  visit?: string;
  visit_name?: string;
  value?: number | null;
  unit?: string;
  lower_normal?: number;
  reference_low?: number;
  upper_normal?: number;
  reference_high?: number;
}

interface LabRow extends MeasurementRow {
  test_name?: string;
  test_code?: string;
  data?: undefined;
}

export interface LabEvidence {
  file: string;
  sheet: string;
  row: number;
  batch_id: number;
  record_id?: string;
  rule_version: string;
  test: string;
  visit?: string;
  value: number;
  unit?: string;
  reference_low?: number | null;
  reference_high?: number | null;
  clinical_significance?: string;
  fields: Record<string, string>;
}

export interface MonitorQueueItem {
  id: string;
  category: string;
  rule_code?: string;
  severity: string;
  title: string;
  evidence?: string;
  evidence_snapshot?: LabEvidence;
  suggested_action?: string;
  draft_wording?: string;
  subject_id?: number | null;
  subject_number?: string;
  site_name?: string;
  target_tab: string;
  visit_name?: string;
  identified_at?: string;
  study_id: number;
}

export interface MonitorQueue {
  study_id: number;
  blind_status?: string;
  aesi_term_count?: number;
  item_count?: number;
  handled_count?: number;
  counts: Record<string, number>;
  items: MonitorQueueItem[];
}

export interface AesiTerm {
  id: number;
  study_id: number;
  name: string;
  keywords: string;
  meddra_soc?: string;
  active: boolean;
}

export interface MonitorQuery {
  id: number;
  study_id: number;
  subject_id?: number;
  subject_number?: string;
  signal_ref?: string;
  domain?: string;
  visit_name?: string;
  rule_code?: string;
  title?: string;
  evidence?: string;
  evidence_snapshot?: LabEvidence;
  wording?: string;
  site_name?: string;
  status?: string;
  site_response?: string;
  close_reason?: string;
  disposition_reason?: string;
  import_batch_id?: number | null;
  actions?: Array<{
    id: number;
    status: string;
    user_id: number;
    at: string;
    import_batch_id: number | null;
  }>;
  created_at?: string;
  answered_at?: string;
  closed_at?: string;
}

// Efficacy
export const getEfficacySubject = (studyId: number, subjectId: string, metric: string) =>
  apiClient
    .get<MeasurementRow[] | { data?: MeasurementRow[] }>(`/api/studies/${studyId}/efficacy/subject/${subjectId}`, {
      params: { endpoint_name: metric, metric },
    })
    .then((r) => {
      const rows = Array.isArray(r.data) ? r.data : r.data?.data || [];
      return {
        metric,
        unit: rows[0]?.unit || '',
        data: rows
          .filter((x) => x.value != null)
          .map((x) => ({
            visit: x.visit || x.visit_name,
            value: x.value,
            lower_normal: x.lower_normal ?? x.reference_low,
            upper_normal: x.upper_normal ?? x.reference_high,
          })),
      } as EfficacySeries;
    });

export const getEfficacyPopulation = (studyId: number, metric: string, arm?: string) =>
  apiClient.get<EfficacySeries>(`/api/studies/${studyId}/efficacy/population`, {
    params: { metric, arm },
  }).then((r) => r.data);

// Safety
export const getSafetySummary = (studyId: number, batchId?: number) =>
  apiClient.get<SafetySummary>(`/api/studies/${studyId}/safety/summary`, { params: { batch_id: batchId } }).then((r) => r.data);

export interface StudyAEItem {
  id: number;
  subject_id: number;
  subject_number?: string;
  arm_group?: string | null;
  ae_name: string;
  meddra_soc?: string | null;
  meddra_pt?: string | null;
  onset_date?: string | null;
  end_date?: string | null;
  severity_grade?: number | null;
  is_sae: boolean;
  is_aesi?: boolean;
  relationship?: string | null;
  action_taken?: string | null;
  outcome?: string | null;
  serious_criteria?: string | null;
  source_record_id?: string | null;
  content_hash?: string | null;
  record_version?: string | null;
  change_status?: string;
  import_batch_id?: number | null;
  study_day?: number | null;
  review_status?: string;
  review_conclusion?: string | null;
  reviewed_at?: string | null;
  queries?: Array<{ id: number; status?: string; external_query_number?: string | null; title?: string }>;
}

export interface StudyAEListResponse {
  study_id: number;
  items: StudyAEItem[];
  total: number;
  pending_review_count?: number;
  changed_count?: number;
  batch_id?: number | null;
  batch_label?: string | null;
  batch_cutoff?: string | null;
  latest_batch_id?: number | null;
  latest_batch_label?: string | null;
  latest_batch_cutoff?: string | null;
}

export const getAEList = (
  studyId: number,
  params?: {
    soc?: string;
    grade?: number;
    serious?: boolean;
    change_status?: string;
    review_status?: string;
    batch_id?: number;
  },
) =>
  apiClient.get<StudyAEListResponse>(`/api/studies/${studyId}/safety/ae`, { params }).then((r) => r.data);

export const getAEDistribution = (studyId: number) =>
  apiClient.get<{ soc: string; pt?: string | null; count: number; subject_count?: number; subject_rate?: number | null }[]>(
    `/api/studies/${studyId}/safety/distribution`,
  ).then((r) => r.data);

export const listEdcBatches = (studyId: number) =>
  apiClient.get<Array<{
    id: number;
    batch_label: string;
    source_filename?: string;
    business_cutoff?: string | null;
    import_mode?: string;
    created_at?: string;
  }>>(`/api/studies/${studyId}/edc/batches`).then((r) => r.data);

export const submitAEReview = (studyId: number, aeId: number, body: { conclusion?: string; status?: string }) =>
  apiClient.post(`/api/studies/${studyId}/safety/ae/${aeId}/review`, body).then((r) => r.data);

export const createAEQuery = (
  studyId: number,
  aeId: number,
  body: { wording?: string; title?: string; external_query_number?: string },
) => apiClient.post(`/api/studies/${studyId}/safety/ae/${aeId}/query`, body).then((r) => r.data);

export const exportAEListCsv = (studyId: number, params?: Record<string, string | number | boolean | undefined>) =>
  apiClient.get(`/api/studies/${studyId}/safety/ae/export.csv`, { params, responseType: 'blob' }).then((r) => r.data);

export const getLabShift = (studyId: number, testName?: string) =>
  apiClient.get<{
    matrix: Array<Record<string, unknown>>;
    subject_rows: Array<Record<string, unknown>>;
    note?: string;
    grade_levels?: string[];
  }>(`/api/studies/${studyId}/lab/shift`, { params: { test_name: testName } }).then((r) => r.data);

export const getLabEdish = (studyId: number) =>
  apiClient.get<{
    points: Array<{
      subject_id: number;
      subject_number: string;
      aminotransferase_xuln: number;
      tbili_xuln: number;
      quadrant: string;
      possible_hys_law: boolean;
    }>;
    counts: Record<string, number>;
    note?: string;
  }>(`/api/studies/${studyId}/lab/edish`).then((r) => r.data);

// Lab tests
export const getLabTests = (studyId: number, subjectId?: string, testName?: string) =>
  apiClient
    .get<LabTestSeries[] | LabRow[] | { tests?: LabTestSeries[] }>(`/api/studies/${studyId}/lab`, {
      params: { subject_id: subjectId, test_name: testName },
    })
    .then((r) => {
      const raw = r.data;
      if (Array.isArray(raw) && raw[0]?.data) return raw as LabTestSeries[];
      if (Array.isArray(raw)) {
        const byTest: Record<string, LabTestSeries> = {};
        (raw as LabRow[]).forEach((row) => {
          const name = row.test_name || testName || '检验';
          if (testName && name !== testName && row.test_code !== testName) return;
          if (!byTest[name]) {
            byTest[name] = { test_name: name, subject_id: subjectId, data: [] };
          }
          byTest[name].data.push({
            visit: row.visit || row.visit_name,
            value: row.value,
            unit: row.unit,
            lower_normal: row.lower_normal ?? row.reference_low,
            upper_normal: row.upper_normal ?? row.reference_high,
          } as LabTestDataPoint);
        });
        return Object.values(byTest);
      }
      return (raw?.tests || []) as LabTestSeries[];
    });

export const listEfficacyEndpoints = (studyId: number) =>
  apiClient.get<{ value: string; label: string }[]>(`/api/studies/${studyId}/efficacy/endpoints`).then((r) => r.data);

export const listLabTestNames = (studyId: number) =>
  apiClient.get<{ value: string; label: string }[]>(`/api/studies/${studyId}/lab/tests`).then((r) => r.data);

// Patient Profile
export const getPatientEvents = (studyId: number, subjectId: string) =>
  apiClient.get<PatientEvent[]>(`/api/studies/${studyId}/patient/${subjectId}/events`).then((r) => r.data);

export const listSubjects = (studyId: number) =>
  apiClient.get<{ subject_id: string; subject_number?: string; status: string; enrollment_date: string }[]>(`/api/studies/${studyId}/subjects`).then((r) => r.data);

// Enrollment Check
export const uploadEnrollmentDoc = (studyId: number, file: File) => {
  const formData = new FormData();
  formData.append('file', file);
  return apiClient.post<{ task_id: string }>(`/api/studies/${studyId}/enrollment/upload`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }).then((r) => r.data);
};

export const getEnrollmentStatus = (taskId: string) =>
  apiClient.get<EnrollmentCheckResult>(`/api/enrollment/${taskId}`).then((r) => r.data);

export const getEnrollmentResults = (studyId: number) =>
  apiClient.get<{
    criteria?: EnrollmentCriterion[];
    summary?: string;
    subject_rows?: Record<string, unknown>[];
    method?: string;
  }>(`/api/studies/${studyId}/enrollment/results`).then((r) => r.data);

export const checkEnrollmentListing = (studyId: number) =>
  apiClient.post<{
    criteria?: EnrollmentCriterion[];
    summary?: string;
    subject_rows?: Record<string, unknown>[];
  }>(`/api/studies/${studyId}/enrollment/check-listing`).then((r) => r.data);

// EDC Import
export interface ImportCoverage {
  sheet: string;
  rows: number;
  deleted: number;
  excluded: number;
  skipped: number;
  counts: Record<string, number>;
  mapped_fields: Record<string, string>;
  issues: string[];
  exposure_unconfirmed: boolean;
}

export const importEDC = (
  studyId: number,
  file: File,
  options?: { import_mode?: 'incremental' | 'snapshot'; batch_label?: string; business_cutoff?: string; preview?: boolean },
) => {
  const formData = new FormData();
  formData.append('file', file);
  return apiClient.post<{
    message: string;
    coverage?: ImportCoverage[];
    stats?: {
      total: number;
      valid: number;
      invalid: number;
      errors: string[];
      warnings?: string[];
      subjects?: number;
      visits?: number;
      lab_tests?: number;
      adverse_events?: number;
      adverse_events_updated?: number;
      adverse_events_unchanged?: number;
      adverse_events_deleted?: number;
      efficacy_endpoints?: number;
      format?: string;
      mapped_fields?: Record<string, string>;
      template_version?: string;
      validator_version?: string;
      virtual_notice?: string;
      validation_rejected?: number;
      import_batch_id?: number;
      import_batch_label?: string;
      import_mode?: string;
    };
  }>(`/api/studies/${studyId}/import-edc`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    params: options,
  }).then((r) => r.data);
};

export const downloadEDCTemplate = () =>
  apiClient.get('/api/edc/listing-template', { responseType: 'blob' }).then((r) => r.data);

export const downloadEDCTemplateXlsx = () =>
  apiClient.get('/api/edc/listing-template.xlsx', { responseType: 'blob' }).then((r) => r.data);

export const downloadEDCTemplateRaveXlsx = () =>
  apiClient.get('/api/edc/listing-template-rave.xlsx', { responseType: 'blob' }).then((r) => r.data);

// Safety Trend
export const getSafetyTrend = (studyId: number, period: 'month' | 'week' = 'month') =>
  apiClient.get<{
    months: string[];
    teae_rates: Array<number | null>;
    trae_rates: Array<number | null>;
    sae_rates: Array<number | null>;
    teae_counts?: number[];
    trae_counts?: number[];
    sae_counts?: number[];
    rates_disabled?: boolean;
    disabled_reason?: string;
  }>(`/api/studies/${studyId}/safety/trend`, {
    params: { period },
  }).then((r) => r.data);

// Protocol Deviation
export const getPDRecords = (studyId: number, pdType?: string) =>
  apiClient.get<ProtocolDeviation[]>(`/api/studies/${studyId}/pd`, {
    params: { pd_type: pdType },
  }).then((r) => r.data);

export const getPDSummary = (studyId: number) =>
  apiClient.get<{ pd_by_type?: Record<string, number> }>(`/api/studies/${studyId}/pd/summary`).then((r) => r.data);

export const getPDSiteSummary = (studyId: number) =>
  apiClient.get<ProtocolDeviationSite[]>(`/api/studies/${studyId}/pd/by-site`).then((r) => r.data);

// ===== 深度疗效监测 API =====

export const getPopulationEfficacy = (studyId: number, endpointName: string) =>
  apiClient.get<PopulationData>(`/api/studies/${studyId}/efficacy/population/${encodeURIComponent(endpointName)}`).then((r) => r.data);

export const getGroupCompareEfficacy = (studyId: number, endpointName: string) =>
  apiClient.get<GroupCompareData>(`/api/studies/${studyId}/efficacy/group-compare/${encodeURIComponent(endpointName)}`).then((r) => r.data);

export const getEfficacyAlerts = (studyId: number) =>
  apiClient.get<AlertItem[]>(`/api/studies/${studyId}/efficacy/alerts`).then((r) => r.data);

export const getBoxplotEfficacy = (studyId: number, endpointName: string) =>
  apiClient.get<Record<string, unknown>>(`/api/studies/${studyId}/efficacy/boxplot/${encodeURIComponent(endpointName)}`).then((r) => r.data);

// ===== 深度安全性监测 API =====

export const getSubjectAEList = (studyId: number, subjectId: number, params?: { soc?: string; grade?: number; serious?: boolean }) =>
  apiClient.get<SubjectAE[]>(`/api/studies/${studyId}/safety/ae/subject/${subjectId}`, { params }).then((r) => r.data);

export const getSubjectAETracking = (studyId: number, subjectId: number) =>
  apiClient.get<Record<string, unknown>>(`/api/studies/${studyId}/safety/ae/subject/${subjectId}/tracking`).then((r) => r.data);

export const getAESpectrum = (studyId: number) =>
  apiClient.get<AESpectrum>(`/api/studies/${studyId}/safety/spectrum`).then((r) => r.data);

export const getAETrend = (studyId: number, period: 'month' | 'week' | 'quarter' = 'month') =>
  apiClient.get<AETrend>(`/api/studies/${studyId}/safety/trend`, { params: { period } }).then((r) => r.data);

export const getSiteAECompare = (studyId: number) =>
  apiClient.get<SiteCompareData>(`/api/studies/${studyId}/safety/site/compare`).then((r) => r.data);

export const getSiteAnomalies = (studyId: number) =>
  apiClient.get<Record<string, unknown>[]>(`/api/studies/${studyId}/safety/site/anomalies`).then((r) => r.data);

// ===== 实验室检查深度 API =====

export const getCTCAEGrade = (studyId: number, testName: string, value: number, params?: { reference_high?: number; reference_low?: number }) =>
  apiClient.get<Record<string, unknown>>(`/api/studies/${studyId}/lab/grade`, {
    params: { test_name: testName, value, ...params },
  }).then((r) => r.data);

export const getLabAnomalies = (studyId: number) =>
  apiClient.get<Record<string, unknown>[]>(`/api/studies/${studyId}/lab/anomalies`).then((r) => r.data);

export const getMissingAEReport = (studyId: number, subjectId: number) =>
  apiClient.get<MissingAE[]>(`/api/studies/${studyId}/lab/missing-ae-report/${subjectId}`).then((r) => r.data);

// ===== Patient Profile API =====

export const getPatientProfile = (studyId: number, subjectId: number) =>
  apiClient.get<PatientProfile>(`/api/studies/${studyId}/profile/${subjectId}`).then((r) => r.data);

export const getMonitorQueue = (studyId: number) =>
  apiClient.get<MonitorQueue>(`/api/studies/${studyId}/monitor/queue`).then((r) => r.data);

export const listAesiTerms = (studyId: number) =>
  apiClient.get<AesiTerm[]>(`/api/studies/${studyId}/aesi`).then((r) => r.data);

export const createAesiTerm = (studyId: number, body: { name: string; keywords: string; meddra_soc?: string }) =>
  apiClient.post(`/api/studies/${studyId}/aesi`, body).then((r) => r.data);

export const deleteAesiTerm = (studyId: number, termId: number) =>
  apiClient.delete(`/api/studies/${studyId}/aesi/${termId}`).then((r) => r.data);

export const getAEUpgrades = (studyId: number, subjectId?: number) =>
  subjectId
    ? apiClient.get<AEUpgrade[]>(`/api/studies/${studyId}/safety/ae/subject/${subjectId}/upgrade-timeline`).then((r) => r.data)
    : apiClient.get<AEUpgrade[]>(`/api/studies/${studyId}/safety/upgrades`).then((r) => r.data);

export const getLabPopulation = (studyId: number, testName: string) =>
  apiClient.get<LabPopulation>(`/api/studies/${studyId}/lab/population`, { params: { test_name: testName } }).then((r) => r.data);

export const listMonitorQueries = (studyId: number, status?: string) =>
  apiClient.get<MonitorQuery[]>(`/api/studies/${studyId}/monitor/queries`, { params: { status } }).then((r) => r.data);

export const createMonitorQuery = (studyId: number, body: Record<string, unknown>) =>
  apiClient.post(`/api/studies/${studyId}/monitor/queries`, body).then((r) => r.data);

export const respondMonitorQuery = (studyId: number, queryId: number, site_response: string) =>
  apiClient.post(`/api/studies/${studyId}/monitor/queries/${queryId}/respond`, { site_response }).then((r) => r.data);

export const closeMonitorQuery = (studyId: number, queryId: number, close_reason: string) =>
  apiClient.post(`/api/studies/${studyId}/monitor/queries/${queryId}/close`, { close_reason }).then((r) => r.data);
