import { useSearchParams } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import { useState, useEffect, useCallback } from 'react';
import { App,
  Table,
  Drawer,
  Modal,
  Form,
  Input,
  Select,
  Button,
  Tag,
  Descriptions,
  Space,
  Typography,
  Spin,
  Tooltip,
  Card } from 'antd';
import {
  PlusOutlined,
  ThunderboltOutlined,
  } from '@ant-design/icons';
import * as pvApi from '../api/pharmacovigilance';
import type { SafetySignal } from '../api/pharmacovigilance';

const { Title, Text } = Typography;

const priorityColors: Record<string, string> = {
  low: 'blue',
  medium: 'orange',
  high: 'red',
  critical: 'magenta',
};

const priorityLabels: Record<string, string> = {
  low: '低',
  medium: '中',
  high: '高',
  critical: '紧急',
};

const signalStatusColors: Record<string, string> = {
  detected: 'orange',
  under_review: 'blue',
  validated: 'green',
  refuted: 'default',
  closed: 'default',
};

const signalStatusLabels: Record<string, string> = {
  detected: '已检测',
  under_review: '审阅中',
  validated: '已验证',
  refuted: '已排除',
  closed: '已关闭',
};

const statusFilterOptions = Object.entries(signalStatusLabels).map(([k, v]) => ({ value: k, label: v }));
const priorityOptions = Object.entries(priorityLabels).map(([value, label]) => ({ value, label }));
const priorityFilterOptions = [{ value: 'risk', label: '高与紧急（活跃）' }, ...priorityOptions];

const assessmentTypeOptions = [
  { value: 'clinical_review', label: '临床审阅' },
  { value: 'epidemiological', label: '流行病学评估' },
  { value: 'statistical', label: '统计评估' },
  { value: 'regulatory', label: '法规评估' },
];

const SignalList: React.FC = () => {
  const { message } = App.useApp();
  const [signals, setSignals] = useState<SafetySignal[]>([]);
  const [loading, setLoading] = useState(true);
  const [detecting, setDetecting] = useState(false);
  const [filterStatus, setFilterStatus] = useState<string | undefined>();
  const [params] = useSearchParams();
  const [filterPriority, setFilterPriority] = useState<string | undefined>(params.get('priority') ?? undefined);

  const [createModalVisible, setCreateModalVisible] = useState(false);
  const [createForm] = Form.useForm();

  const [drawerVisible, setDrawerVisible] = useState(false);
  const [selectedSignal, setSelectedSignal] = useState<SafetySignal | null>(null);
  const [drawerLoading, setDrawerLoading] = useState(false);

  const [assessmentModalVisible, setAssessmentModalVisible] = useState(false);
  const [assessmentForm] = Form.useForm();

  const loadSignals = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, unknown> = {};
      if (filterStatus) params.status = filterStatus;
      if (filterPriority) params.priority = filterPriority;
      const data = await pvApi.listSignals(params);
      setSignals(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载信号列表失败');
    } finally {
      setLoading(false);
    }
  }, [filterStatus, filterPriority, message]);

  useEffect(() => {
    loadSignals();
  }, [loadSignals]);

  const handleDetectSignals = async () => {
    setDetecting(true);
    try {
      const result = await pvApi.detectSignals();
      if (result.reason && result.detected_signals === 0) {
        message.warning(result.reason);
      } else {
        message.success(`检测到 ${result.detected_signals} 条信号（来源: ${result.exposure_source === 'icsr' ? 'ICSR 药品' : result.exposure_source === 'drug_exposure' ? '药物暴露' : '无'}），已写入 ${result.persisted ?? 0} 条`);
      }
      loadSignals();
    } catch {
      message.error('信号检测失败');
    } finally {
      setDetecting(false);
    }
  };

  const handleCreateSignal = async (values: Record<string, unknown>) => {
    try {
      await pvApi.createSignal(values);
      message.success('信号创建成功');
      setCreateModalVisible(false);
      createForm.resetFields();
      loadSignals();
    } catch {
      message.error('创建信号失败');
    }
  };

  const handleRowClick = async (record: SafetySignal) => {
    setDrawerVisible(true);
    setDrawerLoading(true);
    try {
      const detail = await pvApi.getSignal(record.id);
      setSelectedSignal(detail);
    } catch {
      setSelectedSignal(record);
      message.error('加载信号详情失败');
    } finally {
      setDrawerLoading(false);
    }
  };

  const handleAddAssessment = async (values: Record<string, unknown>) => {
    if (!selectedSignal) return;
    try {
      await pvApi.addSignalAssessment(selectedSignal.id, values);
      message.success('评估添加成功');
      setAssessmentModalVisible(false);
      assessmentForm.resetFields();
      // Reload detail
      const detail = await pvApi.getSignal(selectedSignal.id);
      setSelectedSignal(detail);
    } catch {
      message.error('添加评估失败');
    }
  };

  const renderPRR = (_: unknown, record: SafetySignal) => {
    if (record.prr == null) return '—';
    const ci = record.prr_ci_lower != null && record.prr_ci_upper != null
      ? ` [${record.prr_ci_lower.toFixed(2)}–${record.prr_ci_upper.toFixed(2)}]`
      : '';
    return (
      <Tooltip title={`PRR 95% CI: ${ci || 'N/A'}`}>
        <Text>{record.prr.toFixed(2)}{ci}</Text>
      </Tooltip>
    );
  };

  const renderROR = (_: unknown, record: SafetySignal) => {
    if (record.ror == null) return '—';
    const ci = record.ror_ci_lower != null && record.ror_ci_upper != null
      ? ` [${record.ror_ci_lower.toFixed(2)}–${record.ror_ci_upper.toFixed(2)}]`
      : '';
    return (
      <Tooltip title={`ROR 95% CI: ${ci || 'N/A'}`}>
        <Text>{record.ror.toFixed(2)}{ci}</Text>
      </Tooltip>
    );
  };

  const columns = [
    {
      title: '信号编号',
      dataIndex: 'signal_number',
      key: 'signal_number',
      render: (text: string) => <Text strong className="[color:var(--aikg-primary)]!">{text}</Text>,
    },
    {
      title: '信号名称',
      dataIndex: 'signal_name',
      key: 'signal_name',
      render: (text: string) => <Text strong>{text}</Text>,
    },
    {
      title: 'MedDRA PT',
      dataIndex: 'meddra_pt',
      key: 'meddra_pt',
      render: (val: string) => val || '—',
    },
    {
      title: 'MedDRA SOC',
      dataIndex: 'meddra_soc',
      key: 'meddra_soc',
      render: (val: string) => val || '—',
    },
    {
      title: '药物名称',
      dataIndex: 'drug_name',
      key: 'drug_name',
      render: (val: string) => val || '—',
    },
    {
      title: 'PRR (CI)',
      key: 'prr',
      render: renderPRR,
    },
    {
      title: 'ROR (CI)',
      key: 'ror',
      render: renderROR,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (val: string) => (
        <Tag color={signalStatusColors[val] || 'default'}>
          {signalStatusLabels[val] || val}
        </Tag>
      ),
    },
    {
      title: '优先级',
      dataIndex: 'priority',
      key: 'priority',
      render: (val: string) => (
        <Tag color={priorityColors[val] || 'default'}>
          {priorityLabels[val] || val}
        </Tag>
      ),
    },
    {
      title: '操作',
      key: 'actions',
      render: (_: unknown, record: SafetySignal) => (
        <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); handleRowClick(record); }}>
          详情
        </Button>
      ),
    },
  ];

  return (
    <div className="aikg-page-inner">
      {/* Header */}
      <PageHeader title="安全信号管理" description="查看安全信号、评估记录与后续处理。" eyebrow="药物警戒" actions={<>
<Space>
          <Button
            icon={<ThunderboltOutlined />}
            onClick={handleDetectSignals}
            loading={detecting}

          >
            检测信号
          </Button>
          <Button
            type="primary"
            icon={<PlusOutlined />}
            onClick={() => setCreateModalVisible(true)}

          >
            新建信号
          </Button>
        </Space>
        </>} />

      {/* Filters */}
      <div className="flex! gap-3! mb-4! flex-wrap!">
        <Select
          allowClear
          placeholder="状态筛选"
          className="[width:140px]!"
          value={filterStatus}
          onChange={setFilterStatus}
          options={statusFilterOptions}
        />
        <Select
          allowClear
          placeholder="优先级筛选"
          className="[width:140px]!"
          value={filterPriority}
          onChange={setFilterPriority}
          options={priorityFilterOptions}
        />
      </div>

      {/* Table */}
      <Card className="aikg-card">
        <Spin spinning={loading}>
          <Table
            dataSource={signals}
            columns={columns}
            rowKey="id"
            pagination={{ pageSize: 10, showSizeChanger: true }}
            onRow={(record) => ({
              onClick: () => handleRowClick(record),
              style: { cursor: 'pointer' },
            })}
          />
        </Spin>
      </Card>

      {/* Create Signal Modal */}
      <Modal
        title="新建安全信号"
        open={createModalVisible}
        onCancel={() => { setCreateModalVisible(false); createForm.resetFields(); }}
        onOk={() => createForm.submit()}
        okText="创建"
        cancelText="取消"
        width={560}
      >
        <Form form={createForm} layout="vertical" onFinish={handleCreateSignal}>
          <Form.Item name="signal_name" label="信号名称" rules={[{ required: true, message: '请输入信号名称' }]}>
            <Input placeholder="例如：药物X-肝毒性信号" />
          </Form.Item>
          <Form.Item name="signal_number" label="信号编号" rules={[{ required: true, message: '请输入信号编号' }]}>
            <Input placeholder="例如：SIG-2026-001" />
          </Form.Item>
          <Form.Item name="meddra_pt" label="MedDRA 首选语 (PT)">
            <Input placeholder="例如：Hepatotoxicity" />
          </Form.Item>
          <Form.Item name="meddra_soc" label="MedDRA 系统器官分类 (SOC)">
            <Input placeholder="例如：肝胆系统疾病" />
          </Form.Item>
          <Form.Item name="drug_name" label="药物名称" rules={[{ required: true, message: '请输入药物名称' }]}>
            <Input placeholder="例如：Drug X" />
          </Form.Item>
          <Form.Item name="priority" label="优先级" rules={[{ required: true, message: '请选择优先级' }]}>
            <Select placeholder="选择优先级" options={priorityOptions} />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={3} placeholder="信号描述..." />
          </Form.Item>
        </Form>
      </Modal>

      {/* Detail Drawer */}
      <Drawer
        title={selectedSignal ? `信号详情 - ${selectedSignal.signal_number}` : '信号详情'}
        open={drawerVisible}
        onClose={() => { setDrawerVisible(false); setSelectedSignal(null); }}
        width={640}
        extra={
          selectedSignal ? (
            <Button
              type="primary"
              size="small"
              onClick={() => setAssessmentModalVisible(true)}
            >
              添加评估
            </Button>
          ) : null
        }
      >
        {drawerLoading ? (
          <div className="text-center! p-10!">
            <Spin />
          </div>
        ) : selectedSignal ? (
          <div className="flex! flex-col! gap-6!">
            <Descriptions title="信号信息" bordered size="small" column={2}>
              <Descriptions.Item label="信号编号">{selectedSignal.signal_number}</Descriptions.Item>
              <Descriptions.Item label="信号名称">{selectedSignal.signal_name}</Descriptions.Item>
              <Descriptions.Item label="MedDRA PT">{selectedSignal.meddra_pt || '—'}</Descriptions.Item>
              <Descriptions.Item label="MedDRA SOC">{selectedSignal.meddra_soc || '—'}</Descriptions.Item>
              <Descriptions.Item label="药物名称">{selectedSignal.drug_name || '—'}</Descriptions.Item>
              <Descriptions.Item label="来源">{selectedSignal.source || '—'}</Descriptions.Item>
              <Descriptions.Item label="状态">
                <Tag color={signalStatusColors[selectedSignal.status] || 'default'}>
                  {signalStatusLabels[selectedSignal.status] || selectedSignal.status}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="优先级">
                <Tag color={priorityColors[selectedSignal.priority] || 'default'}>
                  {priorityLabels[selectedSignal.priority] || selectedSignal.priority}
                </Tag>
              </Descriptions.Item>
            </Descriptions>

            <Descriptions title="统计指标" bordered size="small" column={2}>
              <Descriptions.Item label="PRR">
                {selectedSignal.prr != null ? selectedSignal.prr.toFixed(2) : '—'}
              </Descriptions.Item>
              <Descriptions.Item label="PRR 95% CI">
                {selectedSignal.prr_ci_lower != null && selectedSignal.prr_ci_upper != null
                  ? `${selectedSignal.prr_ci_lower.toFixed(2)} – ${selectedSignal.prr_ci_upper.toFixed(2)}`
                  : '—'}
              </Descriptions.Item>
              <Descriptions.Item label="ROR">
                {selectedSignal.ror != null ? selectedSignal.ror.toFixed(2) : '—'}
              </Descriptions.Item>
              <Descriptions.Item label="ROR 95% CI">
                {selectedSignal.ror_ci_lower != null && selectedSignal.ror_ci_upper != null
                  ? `${selectedSignal.ror_ci_lower.toFixed(2)} – ${selectedSignal.ror_ci_upper.toFixed(2)}`
                  : '—'}
              </Descriptions.Item>
            </Descriptions>

            {selectedSignal.description && (
              <Descriptions title="描述" bordered size="small" column={1}>
                <Descriptions.Item label="描述">{selectedSignal.description}</Descriptions.Item>
              </Descriptions>
            )}

            {/* Assessment History */}
            <div>
              <Title level={5} className="mb-3!">评估历史</Title>
              {selectedSignal.assessments && selectedSignal.assessments.length > 0 ? (
                <Table
                  dataSource={selectedSignal.assessments}
                  rowKey="id"
                  size="small"
                  pagination={false}
                  columns={[
                    {
                      title: '评估类型',
                      dataIndex: 'assessment_type',
                      key: 'assessment_type',
                      render: (v: string) => {
                        const opt = assessmentTypeOptions.find((o) => o.value === v);
                        return opt?.label || v;
                      },
                    },
                    { title: '结论', dataIndex: 'conclusion', key: 'conclusion', render: (v: string) => v || '—' },
                    { title: '建议', dataIndex: 'recommendation', key: 'recommendation', render: (v: string) => v || '—' },
                    { title: '采取行动', dataIndex: 'action_taken', key: 'action_taken', render: (v: string) => v || '—' },
                    { title: '评估时间', dataIndex: 'assessed_at', key: 'assessed_at', render: (v: string) => v || '—' },
                  ]}
                />
              ) : (
                <Text type="secondary">暂无评估记录</Text>
              )}
            </div>
          </div>
        ) : null}
      </Drawer>

      {/* Add Assessment Modal */}
      <Modal
        title="添加评估"
        open={assessmentModalVisible}
        onCancel={() => { setAssessmentModalVisible(false); assessmentForm.resetFields(); }}
        onOk={() => assessmentForm.submit()}
        okText="提交"
        cancelText="取消"
        width={520}
      >
        <Form form={assessmentForm} layout="vertical" onFinish={handleAddAssessment}>
          <Form.Item name="assessment_type" label="评估类型" rules={[{ required: true, message: '请选择评估类型' }]}>
            <Select placeholder="选择评估类型" options={assessmentTypeOptions} />
          </Form.Item>
          <Form.Item name="conclusion" label="结论">
            <Input.TextArea rows={2} placeholder="评估结论..." />
          </Form.Item>
          <Form.Item name="recommendation" label="建议">
            <Input.TextArea rows={2} placeholder="建议措施..." />
          </Form.Item>
          <Form.Item name="action_taken" label="采取行动">
            <Input placeholder="已采取的行动..." />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default SignalList;
