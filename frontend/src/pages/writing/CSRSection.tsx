import { useEffect, useState } from 'react';
import { Alert, App, Button, Card, Descriptions, Input, Select, Space, Table, Tag, Upload } from 'antd';
import { downloadFile } from '../../api/client';
import * as api from '../../api/writing';
import DraftWorkspace from './DraftWorkspace';

const cellLabel = (cell?: api.TFLCellRef | null) => {
  if (!cell) return '—';
  const parts = [
    cell.tfl_number,
    cell.row_index != null ? `R${cell.row_index}` : null,
    cell.column ? `「${cell.column}」` : null,
  ].filter(Boolean);
  return parts.join(' · ') || '—';
};

export default function CSRSection({ notebookId, initialDraftId }: { notebookId: number; initialDraftId?: number }) {
  const { message, modal } = App.useApp();
  const [sources, setSources] = useState<api.TFLFile[]>([]);
  const [ids, setIds] = useState<number[]>([]);
  const [manualText, setManualText] = useState('');
  const [checks, setChecks] = useState<api.CSRCheck>();
  const [chapters, setChapters] = useState<api.CSRChapter[]>([]);
  const [chapter, setChapter] = useState<string>('12');
  const [workspace, setWorkspace] = useState<api.CSRChapterWorkspace>();
  const [working, setWorking] = useState<string>();
  const selected = ids.length ? ids : sources.map(source => source.id);

  useEffect(() => {
    void api.listCSRChapters().then(setChapters).catch(() => undefined);
  }, []);

  const run = async (label: string, fn: () => Promise<unknown>) => {
    setWorking(label);
    try { await fn(); }
    catch { void message.error(`${label}失败`); }
    finally { setWorking(undefined); }
  };

  return <DraftWorkspace kind="csr" notebookId={notebookId} initialDraftId={initialDraftId}>{({ openDraft, content }) => <>
    <Card title="TFL 数据源" extra={<Button size="small" onClick={() => void downloadFile('/api/writing/templates/virtual/csr', 'csr-template.docx')
      .catch(() => message.error('模板下载失败'))}>下载虚拟模板</Button>}>
      <Alert className="mb-3" type="info" showIcon message="Word 导出使用含占位域的 ICH E3 通用模板。数字核对可追溯到 TFL 表号、行与列。" />
      <Upload.Dragger multiple accept=".xlsx,.xls,.csv" disabled={!!working}
        beforeUpload={(_file, files) => {
          if (_file === files[0]) void run('上传并解析', async () => {
            const parsed = await api.parseTFL(notebookId, files);
            setSources(items => [...items, ...parsed]);
          });
          return Upload.LIST_IGNORE;
        }}>
        <p className="m-0">选择或拖入 TFL 文件</p><small>支持 .xlsx、.xls 和 .csv</small>
      </Upload.Dragger>
      <Table<api.TFLFile> className="mt-3" dataSource={sources} rowKey="id" size="small" pagination={false}
        scroll={{ x: 'max-content' }} rowSelection={{ selectedRowKeys: ids, onChange: keys => setIds(keys.map(Number)) }}
        columns={[
          { title: '表格', dataIndex: 'title' },
          { title: '类型', dataIndex: 'type' },
          { title: '章节映射', dataIndex: 'csr_chapter', render: (_, source) =>
            <Button size="small" type="link" onClick={() => void run('读取映射', async () => {
              const mapping = await api.mapTFL(source.tfl_number ?? source.title);
              modal.info({ title: 'TFL → ICH E3 章节映射', content: <Descriptions column={1} items={[
                { key: 'number', label: 'TFL 编号', children: mapping.tfl_number },
                { key: 'chapter', label: '章节', children: mapping.csr_chapter },
                { key: 'title', label: '标题', children: mapping.csr_title },
                { key: 'mapping', label: '状态', children: mapping.mapped ? '已映射' : '默认映射' },
              ]} /> });
            })}>{source.csr_chapter || '查看'}</Button> },
        ]} />
      <Button className="mt-3" type="primary" loading={working === '生成 CSR'} disabled={!selected.length || !!working}
        onClick={() => void run('生成 CSR', async () => { openDraft((await api.generateCSR(notebookId, selected)).id); })}>生成 CSR</Button>
    </Card>

    <Card title="章节数字核查工作台" className="mt-3">
      <Space wrap className="mb-2">
        <Select
          style={{ minWidth: 240 }}
          value={chapter}
          onChange={setChapter}
          options={chapters.map(item => ({ value: item.number, label: `${item.number} ${item.title}` }))}
        />
        <Button disabled={!!working} loading={working === '打开章节工作台'}
          onClick={() => void run('打开章节工作台', async () =>
            setWorkspace(await api.openCSRChapterWorkspace(notebookId, chapter, manualText.trim() || content, selected)))}>
          打开章节工作台
        </Button>
      </Space>
      {workspace && <>
        <Alert className="mb-2" type={workspace.is_consistent ? 'success' : 'warning'} showIcon
          message={`第 ${workspace.chapter.number} 章 · ${workspace.chapter.title}：核对 ${workspace.checked_numbers ?? 0} 处数字，匹配 ${(workspace.citations || []).length} 处，不一致 ${workspace.mismatches.length} 处`} />
        <Table className="mb-2" size="small" pagination={false} rowKey="id" dataSource={workspace.tfl_sources}
          locale={{ emptyText: '该章节暂无映射 TFL' }}
          columns={[
            { title: 'TFL', dataIndex: 'tfl_number' },
            { title: '标题', dataIndex: 'title' },
            { title: '行数', dataIndex: 'row_count' },
          ]} />
      </>}
    </Card>

    <Card title="数据一致性批注" className="mt-3">
      <Input.TextArea aria-label="待核对的 CSR 正文" rows={4} value={manualText} onChange={event => setManualText(event.target.value)}
        placeholder="可粘贴其他 CSR 正文。留空时核对右侧草稿。" />
      <Space className="mt-2" wrap>
        <Button disabled={!selected.length || !(manualText.trim() || content.trim()) || !!working} loading={working === '验证数据一致性'}
          onClick={() => void run('验证数据一致性', async () => setChecks(await api.validateCSR(notebookId, manualText.trim() || content, selected)))}>对照 TFL 校验正文</Button>
      </Space>
      {checks && <Alert className="mt-3" type={checks.is_consistent ? 'success' : 'warning'} showIcon
        message={checks.is_consistent
          ? `校验结果一致（${checks.checked_numbers ?? 0} 处数字）`
          : `发现 ${checks.mismatches.length} 项不一致`} />}
      {!!checks?.citations?.length && <Table className="mt-2" dataSource={checks.citations} rowKey={item => `${item.location}-${item.csr_value}-${cellLabel(item.tfl_cell)}`}
        size="small" pagination={{ pageSize: 8 }} scroll={{ x: 'max-content' }} columns={[
          { title: '正文位置', dataIndex: 'location', render: value => value || '—' },
          { title: 'CSR 数字', dataIndex: 'csr_value' },
          { title: 'TFL 单元格', render: (_, row) => cellLabel(row.tfl_cell) },
          { title: '状态', render: () => <Tag color="success">已匹配</Tag> },
        ]} />}
      {!!checks?.mismatches.length && <Table className="mt-2" dataSource={checks.mismatches} rowKey={item => `${item.location || item.csr_location}-${item.csr_value}-${item.description}`}
        size="small" pagination={{ pageSize: 8 }} scroll={{ x: 'max-content' }} columns={[
          { title: '位置', render: (_, row) => row.location ?? row.csr_location ?? '—' },
          { title: 'CSR', dataIndex: 'csr_value' },
          { title: 'TFL 值', render: (_, row) => row.tfl_value ?? row.tfl_source ?? '—' },
          { title: 'TFL 单元格', render: (_, row) => cellLabel(row.tfl_cell) },
          { title: '批注', dataIndex: 'description' },
        ]} />}
    </Card>
  </>}</DraftWorkspace>;
}
