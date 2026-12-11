import { apiClient } from './client';
import { listCompounds } from './eln';
import { searchStudies } from './monitoring';
import { listICSR } from './pharmacovigilance';

interface SearchResult {
  module: string;
  title: string;
  content: string;
  source: string;
  metadata: { notebook_id?: number; literature_id?: number; page_id?: number; document_id?: number; page?: number };
}

export interface SearchHit {
  key: string;
  title: string;
  category: string;
  description?: string;
  path: string;
}

export async function searchKnowledge(query: string, signal?: AbortSignal): Promise<SearchHit[]> {
  const { data } = await apiClient.get<{ results: SearchResult[] }>('/api/search/global', {
    params: { query, limit: 14 }, signal,
  });
  return data.results.map((hit, i) => {
    const notebook = hit.metadata.notebook_id;
    const path = hit.module === 'literature'
      ? `/literature?${new URLSearchParams({ ...(notebook && { notebook: String(notebook) }), literature: String(hit.metadata.literature_id) })}`
      : notebook ? `/notebook/${notebook}?${new URLSearchParams({
        ...(hit.metadata.page_id && { wiki: String(hit.metadata.page_id) }),
        ...(hit.metadata.document_id && { document: String(hit.metadata.document_id) }),
        ...(hit.metadata.page && { page: String(hit.metadata.page) }),
      })}` : '/notebooks';
    return { key: `semantic-${i}`, title: hit.title || hit.source, category: { knowledge: '知识库', wiki: 'Wiki', literature: '文献' }[hit.module] ?? hit.module, description: hit.content, path };
  });
}

export const searchCompoundRecords = (query: string, signal?: AbortSignal): Promise<SearchHit[]> =>
  listCompounds({ search: query, page_size: 8 }, signal).then(items => items.map(item => ({
    key: `compound-${item.id}`, title: item.name, category: '化合物', description: item.compound_id,
    path: `/compounds?q=${encodeURIComponent(item.compound_id)}`,
  })));

export const searchStudyRecords = (query: string, signal?: AbortSignal): Promise<SearchHit[]> =>
  searchStudies(query, signal).then(items => items.map(item => ({
    key: `study-${item.id}`, title: item.name, category: '研究', description: item.protocol_number,
    path: `/studies/${item.id}`,
  })));

export const searchCaseRecords = (query: string, signal?: AbortSignal): Promise<SearchHit[]> =>
  listICSR({ search: query, page_size: 8 }, signal).then(items => items.map(item => ({
    key: `icsr-${item.id}`, title: item.case_number, category: 'ICSR', description: item.drug_name,
    path: `/safety/icsr?case=${item.id}`,
  })));
