import { useState, type ReactNode } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Alert, App, Button, Card, Input, List, Skeleton, Space, Tabs } from 'antd';
import { DownloadOutlined, ReloadOutlined, SaveOutlined } from '@ant-design/icons';
import EmptyState from '../../components/EmptyState';
import StatusBadge from '../../components/StatusBadge';
import ChatMarkdown from '../../components/ChatMarkdown';
import { downloadFile } from '../../api/client';
import { draftExportPath, listDrafts, readDraft, saveDraft, type Draft, type DraftKind } from '../../api/writing';

export default function DraftWorkspace({ kind, notebookId, initialDraftId, children }: {
  kind: DraftKind;
  notebookId: number;
  initialDraftId?: number;
  children: (actions: { openDraft: (id: number) => void; content: string }) => ReactNode;
}) {
  const [draftId, setDraftId] = useState(initialDraftId);
  const [edited, setEdited] = useState<{ draftId: number; content: string }>();
  const client = useQueryClient();
  const listKey = ['writing', 'drafts', kind, notebookId];
  const draftKey = ['writing', 'draft', kind, draftId];

  const items = useQuery({ queryKey: listKey, queryFn: () => listDrafts(kind, notebookId) });
  const draft = useQuery({ queryKey: draftKey, queryFn: () => readDraft(kind, draftId!), enabled: draftId != null });
  const content = edited && edited.draftId === draftId ? edited.content : draft.data?.content ?? '';
  const openDraft = (id: number) => {
    setEdited(undefined);
    setDraftId(id);
    void client.invalidateQueries({ queryKey: listKey });
  };

  return <div className="aikg-writing-grid">
    <section className="grid min-w-0 gap-3">
      {children({ openDraft, content })}
      <Card title="已有草稿" extra={<Button size="small" icon={<ReloadOutlined />} onClick={() => void items.refetch()}>刷新</Button>}>
        {items.isError ? <Alert type="error" message="无法加载草稿列表" /> :
          <List loading={items.isPending} dataSource={items.data} rowKey="id" pagination={{ pageSize: 6, size: 'small' }}
            locale={{ emptyText: '暂无草稿' }} renderItem={item => <List.Item actions={[
              <Button key="open" type="link" aria-current={draftId === item.id} onClick={() => openDraft(item.id)}>打开</Button>,
            ]}>
              <span>{item.title}</span><StatusBadge status={item.status} />
            </List.Item>} />}
      </Card>
    </section>
    <section className="min-w-0">
      {draftId == null ? <EmptyState description="生成或打开草稿以查看正文" /> :
        draft.isError ? <Alert type="error" message="无法读取所选草稿" /> :
        draft.data ? <DraftEditor key={draft.data.id} kind={kind} draft={draft.data} content={content}
          onChange={value => setEdited({ draftId: draft.data!.id, content: value })}
          onSaved={updated => { client.setQueryData(draftKey, updated); setEdited(undefined); }} /> :
          <Card><Skeleton active paragraph={{ rows: 8 }} /></Card>}
    </section>
  </div>;
}

function DraftEditor({ kind, draft, content, onChange, onSaved }: {
  kind: DraftKind; draft: Draft; content: string; onChange: (value: string) => void; onSaved: (draft: Draft) => void;
}) {
  const { message } = App.useApp();
  const [saving, setSaving] = useState(false);
  const dirty = content !== draft.content;
  const save = async () => {
    setSaving(true);
    try {
      onSaved(await saveDraft(kind, draft.id, content));
      void message.success('草稿已保存');
    } catch {
      void message.error('保存失败，请检查权限与审阅状态');
    } finally {
      setSaving(false);
    }
  };
  return <Card className="aikg-writing-preview" title="草稿正文" extra={<Space wrap>
    {draft.editable && <Button icon={<SaveOutlined />} disabled={!dirty || !content.trim()} loading={saving} onClick={() => void save()}>保存</Button>}
    <Button icon={<DownloadOutlined />} disabled={dirty} onClick={() => void downloadFile(draftExportPath(kind, draft.id), `${kind}_${draft.id}.docx`)
      .catch(() => message.error('导出失败'))}>导出 Word</Button>
  </Space>}>
    <Tabs items={[
      { key: 'preview', label: '生成预览', children: <ChatMarkdown text={content} /> },
      ...(draft.editable ? [{
        key: 'edit', label: '编辑 Markdown', children: <Input.TextArea aria-label="编辑草稿 Markdown"
          rows={20} value={content} disabled={saving} onChange={event => onChange(event.target.value)} />,
      }] : []),
    ]} />
  </Card>;
}
