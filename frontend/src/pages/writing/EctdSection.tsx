import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Alert, App, Button, Card, Space, Table, Tag } from 'antd';
import * as api from '../../api/writing';
import DraftWorkspace from './DraftWorkspace';

export default function EctdSection({ kind, notebookId, initialDraftId }: { kind: api.EctdKind; notebookId: number; initialDraftId?: number }) {
  const { message } = App.useApp();
  const [generating, setGenerating] = useState(false);
  return <DraftWorkspace kind={kind} notebookId={notebookId} initialDraftId={initialDraftId}>{({ openDraft }) => <>
    <Card title={api.ectdTitles[kind]}>
      <Alert className="mb-3" type="info" showIcon message="Word 导出使用含占位域的 ICH 通用模板。" />
      <Button type="primary" loading={generating} onClick={async () => {
        setGenerating(true);
        try { openDraft((await api.generateECTD(kind, notebookId)).id); }
        catch { void message.error('生成临床综述失败'); }
        finally { setGenerating(false); }
      }}>生成临床综述</Button>
    </Card>
    {kind === 'm274' && <IssStudyTable />}
  </>}</DraftWorkspace>;
}

function IssStudyTable() {
  const iss = useQuery({ queryKey: ['writing', 'iss'], queryFn: api.getIssSummary });
  const pooled = iss.data?.pooled;
  return <Card title="跨试验 AE 汇总" extra={<Button size="small" onClick={() => void iss.refetch()}>刷新</Button>}>
    {iss.isError && <Alert type="error" message="无法读取监察数据" />}
    {pooled && <Space className="mb-2" wrap>
      <Tag>试验 {pooled.studies}</Tag><Tag>暴露 {pooled.exposed}</Tag>
      <Tag>TEAE {pooled.teae_rate == null ? '—' : `${pooled.teae_rate}%`}</Tag>
      <Tag>SAE {pooled.sae_rate == null ? '—' : `${pooled.sae_rate}%`}</Tag>
    </Space>}
    <Table rowKey="study_id" size="small" loading={iss.isPending} dataSource={iss.data?.by_study ?? []}
      pagination={false} scroll={{ x: 'max-content' }} columns={[
        { title: '试验', dataIndex: 'study_name' }, { title: '方案号', dataIndex: 'protocol_id' },
        { title: '暴露', dataIndex: 'n_exposed' }, { title: 'TEAE%', dataIndex: 'teae_rate' },
        { title: 'SAE%', dataIndex: 'sae_rate' }, { title: 'TRAE%', dataIndex: 'trae_rate' },
      ]} />
  </Card>;
}
