import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Alert, App, Button, Card, Collapse, Form, Input, List, Space, Tabs, Tag } from 'antd';
import { downloadFile } from '../../api/client';
import * as api from '../../api/writing';
import DraftWorkspace from './DraftWorkspace';

export default function ProtocolSection({ notebookId, initialDraftId }: { notebookId: number; initialDraftId?: number }) {
  const { message } = App.useApp();
  const [synopsis, setSynopsis] = useState('');
  const [ibText, setIbText] = useState('');
  const [outline, setOutline] = useState<api.OutlineChapter[]>([]);
  const [framework, setFramework] = useState<api.ProtocolFramework>();
  const [ib, setIB] = useState<api.IbCheck>();
  const [missing, setMissing] = useState<api.MissingSection[]>();
  const [working, setWorking] = useState<string>();
  const { data: structure } = useQuery({ queryKey: ['writing', 'ich-m11'], queryFn: api.getIchStructure });

  const run = async (label: string, fn: () => Promise<unknown>) => {
    setWorking(label);
    try { await fn(); }
    catch { void message.error(`${label}失败`); }
    finally { setWorking(undefined); }
  };

  return <DraftWorkspace kind="protocol" notebookId={notebookId} initialDraftId={initialDraftId}>{({ openDraft }) => <>
    <Card title="方案资料" extra={<Button size="small" onClick={() => void downloadFile('/api/writing/templates/virtual/protocol', 'protocol-template.docx')
      .catch(() => message.error('模板下载失败'))}>下载虚拟模板</Button>}>
      <Alert className="mb-3" type="info" showIcon message="Word 导出使用含占位域的 ICH M11 通用模板。" />
      <Form layout="vertical">
        <Form.Item label="试验方案摘要" htmlFor="protocol-synopsis"><Input.TextArea id="protocol-synopsis" rows={5}
          value={synopsis} onChange={event => setSynopsis(event.target.value)} /></Form.Item>
        <Form.Item label="研究者手册（可选）" htmlFor="protocol-ib"><Input.TextArea id="protocol-ib" rows={3}
          value={ibText} onChange={event => setIbText(event.target.value)} /></Form.Item>
      </Form>
      <Space wrap>
        <Button disabled={!synopsis.trim() || !!working} loading={working === '生成大纲'} onClick={() => void run('生成大纲', async () => setOutline(await api.generateOutline(synopsis)))}>生成大纲</Button>
        <Button disabled={!synopsis.trim() || !!working} loading={working === '生成框架'} onClick={() => void run('生成框架', async () => setFramework(await api.generateFramework(synopsis)))}>生成 ICH M11 框架</Button>
        <Button disabled={!synopsis.trim() || !ibText.trim() || !!working} loading={working === 'IB 一致性检查'} onClick={() => void run('IB 一致性检查', async () => setIB(await api.checkIB(synopsis, ibText)))}>IB 一致性检查</Button>
        <Button disabled={!synopsis.trim() || !!working} loading={working === '检测缺失章节'} onClick={() => void run('检测缺失章节', async () => setMissing(await api.detectMissing(synopsis)))}>检测缺失章节</Button>
        <Button type="primary" disabled={!synopsis.trim() || !!working} loading={working === '生成方案'} onClick={() => void run('生成方案', async () => {
          const result = await api.generateProtocol(notebookId, synopsis, ibText);
          if (result.consistency_check) setIB(result.consistency_check);
          openDraft(result.id);
        })}>生成完整方案</Button>
      </Space>
    </Card>
    <Card title="结构大纲与一致性批注">
      <Tabs size="small" items={[
        { key: 'outline', label: '大纲', children: outline.length ? <List dataSource={outline} renderItem={chapter =>
          <List.Item><List.Item.Meta title={chapter.title} description={chapter.description} /></List.Item>} /> : '尚未生成大纲' },
        { key: 'framework', label: 'ICH 框架', children: framework ? <List dataSource={framework.chapters ?? []} renderItem={chapter =>
          <List.Item><List.Item.Meta title={<>{chapter.title} <Tag>{chapter.filled ? '已填充' : '待填充'}</Tag></>} description={chapter.content_preview} /></List.Item>} /> :
          <Collapse size="small" items={Object.entries(structure?.structure ?? {}).map(([key, chapter]) => ({
            key, label: chapter.title || key, children: <List size="small" dataSource={Object.values(chapter.sections ?? {})}
              renderItem={section => <List.Item>{section.title}{section.required && <Tag>必填</Tag>}</List.Item>} />,
          }))} /> },
        { key: 'checks', label: '一致性检查', children: <>
          {ib && <Alert showIcon type={ib.is_consistent ? 'success' : 'warning'} message={ib.is_consistent ? 'IB 一致性检查通过' : '存在需复核的一致性问题'} />}
          {!!ib?.issues?.length && <List size="small" dataSource={ib.issues} renderItem={issue =>
            <List.Item><Tag color={issue.severity === 'high' ? 'red' : 'orange'}>{issue.type}</Tag>{issue.description}</List.Item>} />}
          {missing && <List size="small" dataSource={missing} locale={{ emptyText: '未发现缺失章节' }}
            renderItem={section => <List.Item>{section.section_key} {section.title}</List.Item>} />}
          {!ib && !missing && '尚未检查'}
        </> },
      ]} />
    </Card>
  </>}</DraftWorkspace>;
}
