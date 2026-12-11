import { useQuery } from '@tanstack/react-query';
import { Select, Skeleton, Tabs } from 'antd';
import { useSearchParams } from 'react-router-dom';
import * as notebookApi from '../api/notebook';
import PageHeader from '../components/PageHeader';
import EmptyState from '../components/EmptyState';
import ProtocolSection from './writing/ProtocolSection';
import CSRSection from './writing/CSRSection';
import EctdSection from './writing/EctdSection';
import { ectdTitles, type DraftKind, type EctdKind } from '../api/writing';

const sections: { key: DraftKind; label: string }[] = [
  { key: 'protocol', label: 'Protocol 方案' }, { key: 'csr', label: 'CSR 临床研究报告' },
  ...Object.entries(ectdTitles).map(([key, label]) => ({ key: key as EctdKind, label: `eCTD ${label}` })),
];

export default function WritingWorkbench() {
  const [params, setParams] = useSearchParams();
  const section = sections.find(tab => tab.key === params.get('section'))?.key ?? 'protocol';
  const { data: notebooks = [], isPending } = useQuery({ queryKey: ['notebooks'], queryFn: notebookApi.getList });
  const notebookId = notebooks.find(book => book.id === Number(params.get('notebook')))?.id ?? notebooks[0]?.id;
  const initialDraftId = Number(params.get('draft')) || undefined;
  return <div className="aikg-page-inner">
    <PageHeader title="医学撰写" actions={<Select className="min-w-40" aria-label="撰写知识库" placeholder="选择知识库"
      value={notebookId} options={notebooks.map(book => ({ value: book.id, label: book.name }))}
      onChange={id => setParams({ notebook: String(id), section })} />} />
    {isPending ? <Skeleton active paragraph={{ rows: 8 }} /> : !notebookId ?
      <EmptyState description="选择一个可访问的知识库后开始撰写" /> : <>
        <Tabs items={sections} activeKey={section} onChange={value => setParams({ notebook: String(notebookId), section: value })} />
        {section === 'protocol' ? <ProtocolSection key={`protocol-${notebookId}-${initialDraftId}`} notebookId={notebookId} initialDraftId={initialDraftId} />
          : section === 'csr' ? <CSRSection key={`csr-${notebookId}-${initialDraftId}`} notebookId={notebookId} initialDraftId={initialDraftId} />
            : <EctdSection key={`${section}-${notebookId}-${initialDraftId}`} kind={section} notebookId={notebookId} initialDraftId={initialDraftId} />}
      </>}
  </div>;
}
