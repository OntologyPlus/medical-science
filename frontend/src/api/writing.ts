import { apiClient } from './client';

export type EctdKind = 'm25' | 'm273' | 'm274';
export type DraftKind = 'protocol' | 'csr' | EctdKind;

export const ectdTitles: Record<EctdKind, string> = {
  m25: 'M2.5 临床综述', m273: 'M2.7.3 临床疗效综述', m274: 'M2.7.4 临床安全性综述',
};

export interface DraftItem {
  id: number;
  title: string;
  status: string;
  created_at?: string;
}

export interface Draft {
  id: number;
  content: string;
  editable: boolean;
}

export interface OutlineChapter { number?: number; title: string; description?: string }
export interface IchStructure {
  total_chapters: number;
  structure: Record<string, { title: string; sections?: Record<string, { title: string; required?: boolean }> }>;
}
export interface ProtocolFramework {
  disease_area?: string;
  filled_chapters?: number;
  chapters?: { chapter_key: string; title: string; filled?: boolean; content_preview?: string }[];
}
export interface ConsistencyIssue { type: string; severity?: string; description: string }
export interface IbCheck { is_consistent: boolean; issues?: ConsistencyIssue[] }
export interface MissingSection { section_key: string; title: string }
export interface TFLFile {
  id: number;
  name: string;
  type: string;
  title: string;
  mappingStatus: string;
  tfl_number?: string;
  csr_chapter?: string;
  csr_title?: string;
}
export interface TFLMapping { tfl_number?: string; tfl_item?: string; csr_chapter?: string; csr_title?: string; mapped: boolean }
export interface TFLCellRef {
  tfl_number?: string;
  row_index?: number;
  column?: string;
  cell_value?: number | string;
  match_type?: string;
}
export interface CSRCheck {
  is_consistent: boolean;
  checked_numbers?: number;
  mismatches: {
    location?: string;
    csr_location?: string;
    csr_value: string;
    tfl_value?: string;
    tfl_source?: string;
    tfl_cell?: TFLCellRef | null;
    description: string;
  }[];
  citations?: {
    csr_value: string | number;
    location?: string;
    tfl_cell?: TFLCellRef | null;
    status?: string;
  }[];
}
export interface CSRChapter {
  number: string;
  title: string;
  description?: string;
}
export interface CSRChapterWorkspace extends CSRCheck {
  chapter: CSRChapter;
  tfl_sources: { id: number; tfl_number?: string; title?: string; row_count?: number }[];
}
export interface IssSummary {
  note?: string;
  pooled?: { studies: number; exposed: number; teae_rate: number | null; sae_rate: number | null };
  by_study?: { study_id: number; study_name: string; protocol_id: string; n_exposed: number; teae_rate: number | null; sae_rate: number | null; trae_rate: number | null }[];
}

const route = (kind: DraftKind) => kind === 'protocol' || kind === 'csr' ? kind : `ectd/${kind}`;
export const listDrafts = (kind: DraftKind, notebookId: number) =>
  apiClient.get<DraftItem[]>(`/api/writing/${route(kind)}/list`, { params: { notebook_id: notebookId } }).then(result => result.data);
export const readDraft = (kind: DraftKind, id: number) =>
  apiClient.get<Draft>(`/api/writing/drafts/${kind}/${id}`).then(result => result.data);
export const saveDraft = (kind: DraftKind, id: number, content: string) =>
  apiClient.put<Draft>(`/api/writing/drafts/${kind}/${id}`, { content }).then(result => result.data);
export const draftExportPath = (kind: DraftKind, id: number) => `/api/writing/drafts/${kind}/${id}/word`;

export const getIchStructure = () =>
  apiClient.get<IchStructure>('/api/writing/protocol/ich-m11-structure').then(result => result.data);
export const generateOutline = (synopsis: string) =>
  apiClient.post<{ chapters: OutlineChapter[] }>('/api/writing/protocol/generate-outline', { synopsis_text: synopsis }).then(result => result.data.chapters);
export const generateFramework = (synopsis: string) =>
  apiClient.post<{ framework: ProtocolFramework }>('/api/writing/protocol/generate-framework', null, { params: { synopsis_text: synopsis } }).then(result => result.data.framework);
export const checkIB = (synopsis: string, ibText: string) =>
  apiClient.post<IbCheck>('/api/writing/protocol/check-ib-consistency', { synopsis, ib_text: ibText }).then(result => result.data);
export const detectMissing = (synopsis: string) =>
  apiClient.post<{ missing_sections: MissingSection[] }>('/api/writing/protocol/detect-missing-sections', { synopsis }).then(result => result.data.missing_sections);
export const generateProtocol = (notebookId: number, synopsis: string, ib: string) =>
  apiClient.post<{ id: number; consistency_check?: IbCheck }>('/api/writing/protocol/generate', {
    notebook_id: notebookId, synopsis_text: synopsis, ib_text: ib || undefined,
  }).then(result => result.data);

export const parseTFL = (notebookId: number, files: File[]) => {
  const body = new FormData();
  files.forEach(file => body.append('files', file));
  return apiClient.post<TFLFile[]>('/api/writing/csr/parse-tfl', body, { params: { notebook_id: notebookId } }).then(result => result.data);
};
export const mapTFL = (input: string) =>
  apiClient.post<{ mapping: TFLMapping }>('/api/writing/csr/map-tfl', { tfl_number: input }).then(result => result.data.mapping);
export const generateCSR = (notebookId: number, tflIds: number[]) =>
  apiClient.post<{ id: number }>('/api/writing/csr/generate', { notebook_id: notebookId, tfl_ids: tflIds, studyTitle: '临床研究报告初稿' }).then(result => result.data);
export const validateCSR = (notebookId: number, csrText: string, tflIds: number[]) =>
  apiClient.post<CSRCheck>('/api/writing/csr/validate', { notebook_id: notebookId, csr_text: csrText, tfl_ids: tflIds }).then(result => result.data);
export const listCSRChapters = () =>
  apiClient.get<{ chapters: CSRChapter[] }>('/api/writing/csr/chapters').then(result => result.data.chapters);
export const openCSRChapterWorkspace = (notebookId: number, chapter: string, csrText: string, tflIds: number[] = []) =>
  apiClient.post<CSRChapterWorkspace>('/api/writing/csr/chapter-workspace', {
    notebook_id: notebookId, chapter, csr_text: csrText, tfl_ids: tflIds,
  }).then(result => result.data);
export const generateECTD = (kind: EctdKind, notebookId: number) =>
  apiClient.post<{ id: number }>(`/api/writing/ectd/${kind}/generate`, { notebook_id: notebookId }).then(result => result.data);
export const getIssSummary = () =>
  apiClient.get<IssSummary>('/api/writing/iss/from-studies').then(result => result.data);
