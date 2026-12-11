export interface PopulationData {
  visits: string[];
  visit_numbers: number[];
  statistics: Record<number, {
    visit_name: string;
    visit_number: number;
    n: number;
    mean: number;
    std: number;
    median: number;
    q1: number;
    q3: number;
    min: number;
    max: number;
    change_from_baseline?: number;
    pct_change?: number;
  }>;
}

export interface GroupCompareData {
  groups: Record<string, Record<number, {
    visit_name: string;
    visit_number?: number;
    n: number;
    mean: number;
    std: number;
    median: number;
  }>>;
  p_values: Record<string, Record<string, number | null>>;
  blinded?: boolean;
  unblind_authorized?: boolean;
  visibility?: string;
  visibility_note?: string;
  inferential_removed?: boolean;
  inferential_note?: string;
  endpoint_name: string;
}

export interface AlertItem {
  subject_id: number;
  subject_number: string;
  endpoint_name: string;
  visit: string;
  alert_type: string;
  severity: string;
  value: number;
  message: string;
  identified_at: string;
}

export interface SiteRow {
  site_id: string;
  site_name: string;
  patient_count: number;
  teae_rate: number | null;
  sae_rate: number | null;
  teae_ci_low: number | null;
  teae_ci_high: number | null;
  sae_ci_low: number | null;
  sae_ci_high: number | null;
  teae_anomaly?: { is_anomaly: boolean; reason: string; z_score?: number };
  sae_anomaly?: { is_anomaly: boolean; reason: string; z_score?: number };
}

export interface SiteCompareData {
  sites: SiteRow[];
  overall_teae_rate: number | null;
  overall_sae_rate: number | null;
  overall_teae_std: number;
}

export interface ProtocolDeviation {
  subject_id: number;
  subject_number?: string;
  pd_type: string;
  pd_description?: string;
  description?: string;
  visit_name?: string;
  window_days?: number;
  identified_at?: string;
}

export interface ProtocolDeviationSite {
  site_id: string;
  site_name: string;
  subject_count: number;
  pd_count: number;
  pd_rate_per_subject?: number;
}

export interface SubjectAE {
  id: number;
  meddra_pt?: string;
  pt?: string;
  ae_name?: string;
  original_term?: string;
  original_description?: string;
  onset_date?: string;
  severity_grade?: number;
  grade?: number;
  is_sae?: boolean;
  serious?: boolean;
  is_aesi?: boolean;
  aesi?: boolean;
  relationship?: string;
  action_taken?: string;
}

export interface AEUpgrade {
  sae_id: number;
  ae_name: string;
  timeline_summary?: string;
  parent_grade?: number;
  severity_grade?: number;
  suggested_action?: string;
}

interface AESpectrumRow { soc: string; pt: string; count: number; pct?: number; rate?: number }
export interface AESpectrum { spectrum?: AESpectrumRow[]; pt_top20?: AESpectrumRow[]; top_pt_list?: AESpectrumRow[] }
export interface AETrend { periods?: string[]; teae_rates?: number[]; sae_rates?: number[] }
export interface LabPopulation {
  test_name?: string;
  visits?: { visit: string; n: number; mean?: number; median?: number; abnormal_rate?: number }[];
  by_site?: { site_id: string; site_name: string; n: number; abnormal_rate?: number; cs_rate?: number }[];
}
export interface MissingAE { test_name: string; grade: number; message: string }

interface MedicalHistory { condition_name: string; category?: string; ongoing?: boolean }
interface ConcomitantMedication { drug_name: string; dose?: string; frequency?: string; indication?: string }

export interface PatientProfile {
  basic_info?: Record<string, unknown>;
  first_dose_date?: string | null;
  unified_timeline?: {
    events?: Array<Record<string, unknown>>;
    first_dose_date?: string | null;
    note?: string;
  };
  drug_exposure?: {
    treatment_duration?: string;
    duration_days?: number;
    visit_count?: number;
    total_visits?: number;
    dose_adjustments?: { drug_name?: string; dose?: string; reason?: string }[];
  };
  visit_completion?: {
    completion_rate?: number;
    visits?: { visit_name: string; planned_date?: string; actual_date?: string; completed?: boolean; status?: string }[];
  };
  efficacy_data?: { endpoint?: string; endpoint_name?: string; value?: number; unit?: string; visit?: string; visit_name?: string }[];
  ae_records?: (SubjectAE & { term?: string; resolved?: boolean; status?: string })[];
  lab_abnormalities?: { grade?: number; ctcae_grade?: number; test_name: string; value?: number; unit?: string; visit?: string; visit_name?: string }[];
  medical_history?: MedicalHistory[] | { conditions?: MedicalHistory[] };
  concomitant_medications?: ConcomitantMedication[] | { medications?: ConcomitantMedication[] };
}
