import { useQueries } from '@tanstack/react-query';
import type { SearchHit } from '../api/search';
import { getUserPermissions } from '../lib/navigation';

const sources = [
  { id: 'knowledge', fetch: 'searchKnowledge' },
  { id: 'studies', fetch: 'searchStudyRecords', permission: 'study:read' },
  { id: 'compounds', fetch: 'searchCompoundRecords' },
  { id: 'icsr', fetch: 'searchCaseRecords', permission: 'safety:read' },
] as const;

export function useWorkspaceSearch(query: string) {
  const permissions = getUserPermissions();
  const active = sources.filter(source => !('permission' in source) || !permissions || permissions.includes(source.permission));
  return useQueries({
    queries: active.map(source => ({
      queryKey: ['workspace-search', source.id, query],
      queryFn: async ({ signal }): Promise<SearchHit[]> => {
        const search = await import('../api/search');
        return search[source.fetch](query, signal);
      },
      enabled: !!query,
    })),
    combine: results => ({
      hits: results.flatMap(result => result.data ?? []),
      isFetching: results.some(result => result.isFetching),
      incomplete: results.some(result => result.isError),
    }),
  });
}
