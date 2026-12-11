import { useState } from 'react';
import { Alert, App, Button, Card, Col, Divider, Input, Progress, Result, Row, Select, Space, Statistic, Table, Typography, Upload } from 'antd';
import { DownloadOutlined, InboxOutlined } from '@ant-design/icons';
import * as studyApi from '../../api/monitoring';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { getClassDictionary } from '../../api/clinicalDictionary';
import { isAxiosError } from 'axios';
const { Text, Title } = Typography;
const { Dragger } = Upload;

export default function EdcImportTab({ studyId }: { studyId: number }) {
  const { message, modal } = App.useApp();
  const queryClient = useQueryClient();
  const { data: aeDictionary } = useQuery({ queryKey: ['clinical-dictionary', 'AdverseEvent'], queryFn: () => getClassDictionary('AdverseEvent') });
  const [importMode, setImportMode] = useState<'incremental' | 'snapshot'>('incremental');
  const [batchLabel, setBatchLabel] = useState('');
  const [businessCutoff, setBusinessCutoff] = useState('');
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [coverage, setCoverage] = useState<studyApi.ImportCoverage[] | null>(null);
  const [failure, setFailure] = useState('');
  // EDC Import state
  const [edcStatus, setEDCStatus] = useState<'idle' | 'uploading' | 'importing' | 'completed' | 'failed'>('idle');
  const [edcProgress, setEDCProgress] = useState(0);
  const [edcReport, setEDCReport] = useState<{
    total: number;
    valid: number;
    invalid: number;
    errors: string[];
    warnings?: string[];
    notice?: string;
    template_version?: string;
    validator_version?: string;
    batch?: string;
    ae_new?: number;
    ae_updated?: number;
  } | null>(null);

  // EDC import handler
  const handleEDCUpload = async (file: File, preview: boolean) => {
    if (!studyId) return false;
    if (preview) {
      setSelectedFile(file);
      setCoverage(null);
      setEDCReport(null);
    }
    setEDCStatus('uploading');
    setEDCProgress(0);
    try {
      setEDCStatus('importing');
      setEDCProgress(50);
      const result = await studyApi.importEDC(studyId, file, {
        import_mode: importMode,
        batch_label: batchLabel || undefined,
        business_cutoff: businessCutoff || undefined,
        preview,
      });
      if (preview) {
        setCoverage(result.coverage ?? []);
        setEDCStatus('idle');
        return false;
      }
      setEDCProgress(100);
      setEDCStatus('completed');
      const stats = result.stats;
      if (stats) {
        setEDCReport({
          total: stats.total,
          valid: stats.valid,
          invalid: stats.invalid,
          errors: stats.errors || [],
          warnings: stats.warnings || [],
          notice: stats.virtual_notice,
          template_version: stats.template_version,
          validator_version: stats.validator_version,
          batch: stats.import_batch_label,
          ae_new: stats.adverse_events,
          ae_updated: stats.adverse_events_updated,
        });
      } else {
        setEDCReport({
          total: 0,
          valid: 0,
          invalid: 0,
          errors: [],
        });
      }
      void queryClient.invalidateQueries({ queryKey: ['study', studyId] });
      message.success('EDC 数据导入完成');
      setSelectedFile(null);
    } catch (error) {
      setFailure(isAxiosError<{ detail?: string }>(error) ? error.response?.data?.detail || '请检查文件格式并重试' : '请检查文件格式并重试');
      setEDCStatus('failed');
      message.error('EDC 数据导入失败');
    }
    return false;
  };
  return (
  <div>
    <Card title="导入 EDC Listing" size="small" className="[border-radius:8px]! mb-4!">
      <Alert
        type="info"
        showIcon
        className="mb-3!"
        message="请使用本系统 Listing 模板，或虚拟 Rave 列名模板"
        description="AE 和检验记录请填写稳定的 source_record_id，以便跨批次识别修订。增量模式保留未出现记录；快照模式将未出现的 AE 标为删除。"
      />
      <Space wrap className="mb-3!">
        <Select
          value={importMode}
          onChange={setImportMode}
          className="[width:160px]!"
          options={[
            { value: 'incremental', label: '增量导入' },
            { value: 'snapshot', label: '全量 AE 快照（含稳定源标识）' },
          ]}
        />
        <Input className="[width:200px]!" placeholder="批次标签（可选）" value={batchLabel} onChange={(e) => setBatchLabel(e.target.value)} />
        <Input className="[width:200px]!" placeholder="业务截止日 YYYY-MM-DD" value={businessCutoff} onChange={(e) => setBusinessCutoff(e.target.value)} />
      </Space>
      {aeDictionary && (
        <Alert
          type="success"
          showIcon
          className="mb-3!"
          message={`数据字典 ${aeDictionary.class_name} v${aeDictionary.schema_version || '-'} / 校验器 ${aeDictionary.validator_version || '-'}`}
          description="双击下方字段名可查看定义、填表指南与示例。"
        />
      )}
      {aeDictionary && (
        <Table
          size="small"
          className="mb-3!"
          pagination={false}
          rowKey="name"
          dataSource={aeDictionary.attributes.filter((a) =>
            ['ae_name', 'severity_grade', 'relationship', 'onset_date', 'outcome', 'meddra_pt'].includes(a.name),
          )}
          columns={[
            {
              title: '字段',
              dataIndex: 'name',
              render: (name: string, row: (typeof aeDictionary.attributes)[0]) => (
                <Button
                  type="link"
                  className="p-0!"
                  onDoubleClick={() => {
                    modal.info({
                      title: row.name,
                      content: (
                        <div>
                          <p><b>定义：</b>{row.description || '—'}</p>
                          <p><b>填表指南：</b>{row.comments || '—'}</p>
                          <p><b>示例：</b>{(row.examples || []).join(', ') || '—'}</p>
                        </div>
                      ),
                    });
                  }}
                >
                  {name}
                </Button>
              ),
            },
            {
              title: '约束',
              render: (_: unknown, row: (typeof aeDictionary.attributes)[0]) =>
                row.required ? '必填' : row.recommended ? '推荐' : '可选',
            },
            { title: '定义', dataIndex: 'description', ellipsis: true },
          ]}
        />
      )}
      <Space className="mb-3!" wrap>
        <Button
          icon={<DownloadOutlined />}
          onClick={async () => {
            try {
              const blob = await studyApi.downloadEDCTemplate();
              const url = URL.createObjectURL(blob);
              const a = document.createElement('a');
              a.href = url;
              a.download = 'edc_listing_template.csv';
              a.click();
              URL.revokeObjectURL(url);
            } catch {
              message.error('模板下载失败');
            }
          }}
        >
          下载 CSV 模板
        </Button>
        <Button
          icon={<DownloadOutlined />}
          onClick={async () => {
            try {
              const blob = await studyApi.downloadEDCTemplateXlsx();
              const url = URL.createObjectURL(blob);
              const a = document.createElement('a');
              a.href = url;
              a.download = 'edc_listing_template.xlsx';
              a.click();
              URL.revokeObjectURL(url);
            } catch {
              message.error('模板下载失败');
            }
          }}
        >
          下载多 Sheet Excel
        </Button>
        <Button
          icon={<DownloadOutlined />}
          onClick={async () => {
            try {
              const blob = await studyApi.downloadEDCTemplateRaveXlsx();
              const url = URL.createObjectURL(blob);
              const a = document.createElement('a');
              a.href = url;
              a.download = 'virtual_rave_listing.xlsx';
              a.click();
              URL.revokeObjectURL(url);
            } catch {
              message.error('虚拟 Rave 模板下载失败');
            }
          }}
        >
          下载虚拟 Rave 列名模板
        </Button>
      </Space>
      <Dragger
        accept=".xlsx,.csv"
        customRequest={({ file }) => handleEDCUpload(file as File, true)}
        showUploadList={false}
        disabled={edcStatus === 'uploading' || edcStatus === 'importing'}
      >
        <p className="ant-upload-drag-icon">
          <InboxOutlined />
        </p>
        <p className="ant-upload-text">点击或拖拽 Listing 文件到此区域</p>
        <p className="ant-upload-hint">支持 .xlsx 和 .csv。选择文件后先核对预览。</p>
      </Dragger>
      {coverage && <Card title={selectedFile ? `导入预览 · ${selectedFile.name}` : '本次导入覆盖'} size="small" className="mt-3!">
        {coverage.some(row => row.exposure_unconfirmed) && <Alert type="warning" showIcon message="给药数据覆盖未确认，暴露分母不可计算" className="mb-3!" />}
        <Table rowKey="sheet" size="small" dataSource={coverage} pagination={{ pageSize: 8 }}
          expandable={{ expandedRowRender: row => <div>
            <FieldMappings fields={row.mapped_fields} />
            {row.issues.length > 0 && <ul>{row.issues.slice(0, 20).map((issue, i) => <li key={i}>{issue}</li>)}</ul>}
          </div> }}
          columns={[
            { title: '来源', dataIndex: 'sheet' }, { title: '源行', dataIndex: 'rows' },
            { title: '删除标记', dataIndex: 'deleted' }, { title: '未给药或零剂量', dataIndex: 'excluded' },
            { title: '未通过解析', dataIndex: 'skipped' },
            ...Object.entries({ subjects: '受试者', visits: '访视', lab_tests: '检验', adverse_events: 'AE', exposures: '给药' })
              .map(([key, title]) => ({ title, key, render: (_: unknown, row: studyApi.ImportCoverage) => row.counts[key] })),
          ]} />
        {selectedFile && <Button type="primary" loading={edcStatus === 'importing'}
          disabled={coverage.some(row => row.exposure_unconfirmed) || !coverage.some(row => Object.values(row.counts).some(Boolean))}
          onClick={() => void handleEDCUpload(selectedFile, false)}>确认导入</Button>}
      </Card>}
    </Card>

    {/* Import progress */}
    {(edcStatus === 'uploading' || edcStatus === 'importing') && (
      <Card size="small" className="[border-radius:8px]! mb-4!">
        <Space direction="vertical" className="w-full!">
          <Text>{edcStatus === 'uploading' ? '正在上传...' : '正在导入和验证数据...'}</Text>
          <Progress percent={edcProgress} status="active" />
        </Space>
      </Card>
    )}

    {edcStatus === 'failed' && (
      <Result status="error" title="导入失败" subTitle={failure} className="[padding:20px_0]!" />
    )}

    {/* Validation report */}
    {edcStatus === 'completed' && edcReport && (
      <Card title="导入验证报告" size="small" className="[border-radius:8px]!">
        <Row gutter={16} className="mb-4!">
          <Col xs={24} sm={12} md={6}>
            <Statistic title="总记录数" value={edcReport.total} />
          </Col>
          <Col xs={24} sm={12} md={6}>
            <Statistic title="有效记录" value={edcReport.valid} styles={{ content: { color: 'var(--aikg-success)' } }} />
          </Col>
          <Col xs={24} sm={12} md={6}>
            <Statistic title="无效记录" value={edcReport.invalid} styles={{ content: { color: 'var(--aikg-error)' } }} />
          </Col>
          <Col xs={24} sm={12} md={6}>
            <Statistic title="推荐项未填" value={edcReport.warnings?.length || 0} styles={{ content: { color: 'var(--aikg-warning)' } }} />
          </Col>
        </Row>
        {(edcReport.template_version || edcReport.validator_version) && (
          <Text type="secondary" className="block! mb-3!">
            模板 {edcReport.template_version || '—'} · 校验器 {edcReport.validator_version || '—'}
          </Text>
        )}
        {edcReport.notice && (
          <Alert type="warning" showIcon message="虚拟厂商适配" description={edcReport.notice} className="mb-3!" />
        )}
        <Divider />
        <Title level={5}>验证错误</Title>
        {edcReport.errors.length > 0 ? (
          <ul className="pl-5!">
            {edcReport.errors.map((err, i) => (
              <li key={i}>
                <Text type="danger">{err}</Text>
              </li>
            ))}
          </ul>
        ) : (
          <Text type="secondary">无验证错误</Text>
        )}
        {(edcReport.warnings || []).length > 0 && (
          <>
            <Title level={5} className="mt-4!">推荐项 / 软性质量信号</Title>
            <ul className="pl-5!">
              {edcReport.warnings!.map((warn, i) => (
                <li key={i}>
                  <Text type="warning">{warn}</Text>
                </li>
              ))}
            </ul>
          </>
        )}
      </Card>
    )}
  </div>
  );
}

function FieldMappings({ fields }: { fields: Record<string, string> }) {
  const entries = Object.entries(fields);
  return <Text>{entries.length ? entries.map(([key, value]) => `${key} ← ${value}`).join('，') : '未识别可映射字段'}</Text>;
}
