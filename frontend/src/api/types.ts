// Notebook types
export interface Notebook {
  id: number;
  name: string;
  description?: string;
  disease_area?: string;
  created_at: string;
}

export interface NotebookDetail extends Notebook {
  documents: Document[];
  members: NotebookMember[];
}

export interface NotebookMember {
  id: number;
  notebook_id: number;
  user_id: number;
  role: string;
  joined_at: string;
  username?: string; // 可选，某些场景下会补充
}

export interface CreateNotebookData {
  name: string;
  description?: string;
  disease_area?: string;
}

export interface AddMemberData {
  user_id: number;
  role: string;
}

// Document types
export interface Document {
  id: number;
  filename: string;
  file_type?: string;
  source_type: string;
  doc_category?: string;
  page_count: number;
  summary?: string;
  citation_count: number;
  created_at: string;
}

export interface DocumentUploadResponse {
  id: number;
  filename: string;
  status: string;
}

export interface DocumentChunkResponse {
  id: number;
  document_id: number;
  content: string;
  chunk_index: number;
  page_number?: number;
  section_title?: string;
}

// Chat types
export interface ChatMessageSource {
  confidence?: number;
  chunk_id?: number;
  chunk_index?: number;
  document_id?: number;
  document_name?: string;
  filename?: string;
  page?: number;
  page_number?: number;
  section_title?: string;
  text?: string;
  content?: string;
}

export interface ChatMessage {
  id: number;
  role: string;
  content: string;
  sources?: ChatMessageSource[];
  created_at: string;
}

export interface ChatSession {
  id: number;
  title?: string;
  created_at: string;
  messages?: ChatMessage[];
}

export interface ChatSessionDetail extends ChatSession {
  messages: ChatMessage[];
}

export interface CreateChatSessionData {
  title?: string;
}

// AI types
export interface TimelineEvent {
  date: string;
  title: string;
  description: string;
  event_type: string;
}

export interface AudioItem {
  id: number;
  title: string;
  audio_url: string;
  duration?: number;
}

export interface SummaryResponse {
  summary: string;
  key_findings?: string[];
}

export interface TimelineResponse {
  events: TimelineEvent[];
}

export interface AudioOverviewResponse {
  id: number;
  title: string;
  audio_url: string;
  duration?: number;
}

export interface KeyFindingsResponse {
  findings: string[];
}

// Literature types
export interface PICOSummary {
  population: string;
  intervention: string;
  comparison: string;
  outcome: string;
  study_design?: string;
}

export interface LiteratureDocument extends Document {
  pico?: PICOSummary;
  authors?: string[];
  journal?: string;
  doi?: string;
  publication_year?: number;
}

// ===== Knowledge Base types =====
export interface WikiPage {
  id: number;
  title: string;
  content: string;
  version: number;
  updated_at: string;
  updated_by?: string;
  history?: WikiVersion[];
}

export interface WikiVersion {
  version: number;
  content: string;
  updated_at: string;
  updated_by?: string;
  comment?: string;
}

export interface KnowledgeSearchResult {
  id: number;
  title: string;
  content: string;
  source_type: 'document' | 'wiki' | 'literature';
  source_id?: number;
  relevance_score?: number;
  created_at: string;
}

// ===== Medical Monitoring types =====
export interface Study {
  id: number;
  name: string;
  disease_area: string;
  phase: string;
  status: 'planning' | 'active' | 'completed' | 'suspended';
  subject_count: number;
  sponsor?: string;
  protocol_number?: string;
  start_date?: string;
  end_date?: string;
  created_at: string;
  blind_status?: 'blinded' | 'unblinded' | string;
}

export interface EfficacyDataPoint {
  visit: string;
  value: number;
  lower_normal?: number;
  upper_normal?: number;
  threshold?: number;
}

export interface EfficacySeries {
  subject_id?: string;
  population?: string;
  metric: string;
  unit: string;
  data: EfficacyDataPoint[];
}

type SafetySocRow = { soc: string; count: number; subject_count: number; subject_rate: number | null };
type SafetyPtRow = SafetySocRow & { pt: string };

export interface SafetySummary {
  study_id?: number;
  denominator_note?: string;
  total_subjects: number;
  exposed_subjects?: number;
  teae_count?: number;
  teae_rate: number | null;
  trae_count?: number;
  trae_rate: number | null;
  sae_count?: number;
  sae_rate: number | null;
  aesi_count?: number;
  grade3plus_count?: number;
  grade3plus_rate?: number | null;
  deaths?: number;
  discontinuations?: number;
  grade_distribution?: Record<string, number>;
  grade_basis?: string;
  soc_distribution?: SafetySocRow[];
  pt_top20?: SafetyPtRow[];
  soc_pt_table?: SafetyPtRow[];
  by_arm_group?: Array<{
    arm_group: string;
    n_subjects: number;
    n_subjects_with_ae: number;
    n_subjects_with_sae: number;
    n_subjects_with_grade3plus: number;
    teae_rate: number | null;
    sae_rate: number | null;
    grade3plus_rate: number | null;
    soc_distribution?: SafetySocRow[];
    soc_pt_table?: SafetyPtRow[];
  }>;
  rule_version?: string | null;
  analysis_status?: string;
  data_cutoff?: string;
  snapshot_hash?: string;
  group_visibility?: string;
  blinded?: boolean;
  visibility_note?: string;
  empty_reason?: string | null;
  import_batch_id?: number;
  import_batch_label?: string;
}

export interface AERecord {
  id: number;
  subject_id: string;
  soc_term: string;
  pt_term: string;
  grade: number;
  serious: boolean;
  aesi: boolean;
  related: boolean;
  outcome: string;
  onset_date?: string;
  resolution_date?: string;
  action_taken?: string;
}

export interface LabTestDataPoint {
  visit: string;
  value: number;
  unit: string;
  lower_normal: number;
  upper_normal: number;
}

export interface LabTestSeries {
  test_name: string;
  subject_id?: string;
  data: LabTestDataPoint[];
}

export interface PatientEvent {
  id: number;
  subject_id: string;
  event_type: 'visit' | 'ae' | 'lab' | 'drug' | 'procedure';
  date: string;
  title: string;
  description?: string;
  details?: Record<string, string>;
}

export interface EnrollmentCriterion {
  criterion_id: number;
  text: string;
  type: 'inclusion' | 'exclusion';
  status: 'met' | 'not_met' | 'pending';
  reason?: string;
  source_page?: string;
  evidence?: string;
}

export interface EnrollmentCheckResult {
  task_id: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  progress: number;
  ocr_text?: string;
  summary?: string;
  criteria?: EnrollmentCriterion[];
}

// ===== Medical Writing types =====
export interface WritingDocument {
  id: number;
  title: string;
  doc_type: 'protocol' | 'csr' | 'm2.5' | 'm2.7.3' | 'm2.7.4' | 'other';
  status: 'draft' | 'review' | 'final';
  study_id?: number;
  version: number;
  created_at: string;
  updated_at: string;
  created_by?: string;
}

export interface CSRChapter {
  id: number;
  document_id: number;
  chapter_number: string;
  title: string;
  content: string;
  ai_generated_content?: string;
  reviewed_content?: string;
  validation_warnings?: string[];
}

export interface TFLFile {
  id: number;
  filename: string;
  tfl_number?: string;
  table_type: 'table' | 'figure' | 'listing';
  status: 'uploaded' | 'parsed' | 'validated';
  headers?: string[];
  data?: Record<string, string | number>[];
  created_at: string;
}

export interface GenerationTask {
  id: number;
  document_id: number;
  status: 'queued' | 'generating' | 'completed' | 'failed';
  progress: number;
  chapter?: string;
  created_at: string;
}

// ===== Competitor Intelligence types =====
export interface CompetitorDrug {
  id: number;
  name: string;
  target: string;
  phase: string;
  manufacturer: string;
  indication: string;
  mechanism?: string;
  first_approval?: string;
  nda_date?: string;
}

export interface ClinicalTrial {
  id: number;
  nct_id: string;
  title: string;
  phase: string;
  design: string;
  enrollment: number;
  status: string;
  sponsor: string;
  indications: string[];
  arms?: TrialArm[];
  endpoints?: TrialEndpoint[];
  results_summary?: string;
  start_date?: string;
  completion_date?: string;
}

export interface TrialArm {
  name: string;
  description: string;
  n: number;
  intervention?: string;
}

export interface TrialEndpoint {
  id: number;
  name: string;
  type: 'primary' | 'secondary' | 'exploratory';
  result?: string;
  p_value?: string;
  ci?: string;
}

export interface TargetDrug {
  drug_name: string;
  phase: string;
  manufacturer: string;
  indication: string;
  status: string;
}

export interface Milestone {
  date: string;
  event: string;
  description: string;
  source?: string;
}


