import PageHeader from '../components/PageHeader';
import { useState, useEffect, useCallback } from 'react';
import type { Dayjs } from 'dayjs';
import { App,
  Card,
  Row,
  Col,
  Statistic,
  Tabs,
  Table,
  Button,
  Modal,
  Form,
  Input,
  Select,
  DatePicker,
  Tag,
  Spin } from 'antd';
import {
  PlusOutlined,
  SafetyCertificateOutlined,
  AlertOutlined,
  SwapOutlined,
} from '@ant-design/icons';
import * as qmsApi from '../api/qms';
import type { CAPA, Deviation, ChangeControl, SOPDocument, QMSDashboard } from '../api/qms';
import FrozenRegistryBanner from '../components/FrozenRegistryBanner';

const { Option } = Select;

// CAPA status colors & labels
const capaStatusColors: Record<string, string> = {
  open: 'red',
  in_progress: 'orange',
  implemented: 'blue',
  verified: 'cyan',
  closed: 'green',
};
const capaStatusLabels: Record<string, string> = {
  open: '打开',
  in_progress: '进行中',
  implemented: '已实施',
  verified: '已验证',
  closed: '已关闭',
};

// Deviation class colors & labels
const deviationClassColors: Record<string, string> = {
  minor: 'blue',
  major: 'orange',
  critical: 'red',
};
const deviationClassLabels: Record<string, string> = {
  minor: '轻微',
  major: '主要',
  critical: '严重',
};

// Deviation status labels
const deviationStatusLabels: Record<string, string> = {
  open: '打开',
  investigation: '调查中',
  capa_initiated: 'CAPA已发起',
  closed: '已关闭',
};

// Change impact colors & labels
const changeImpactColors: Record<string, string> = {
  low: 'blue',
  medium: 'orange',
  high: 'red',
};
const changeImpactLabels: Record<string, string> = {
  low: '低',
  medium: '中',
  high: '高',
};

// Change status labels
const changeStatusLabels: Record<string, string> = {
  proposed: '提议',
  under_review: '审核中',
  approved: '已批准',
  implemented: '已实施',
  closed: '已关闭',
};

// SOP status colors & labels
const sopStatusColors: Record<string, string> = {
  draft: 'blue',
  under_review: 'orange',
  approved: 'green',
  effective: 'gold',
  retired: 'default',
};
const sopStatusLabels: Record<string, string> = {
  draft: '草稿',
  under_review: '审核中',
  approved: '已批准',
  effective: '生效',
  retired: '已废止',
};

const QualityDashboard: React.FC = () => {
  const { message } = App.useApp();
  const [loading, setLoading] = useState(true);
  const [dashboard, setDashboard] = useState<QMSDashboard | null>(null);
  const [activeTab, setActiveTab] = useState('dashboard');

  // CAPAs
  const [capas, setCapas] = useState<CAPA[]>([]);
  const [capasLoading, setCapasLoading] = useState(false);
  const [capaModalVisible, setCapaModalVisible] = useState(false);
  const [capaForm] = Form.useForm();

  // Deviations
  const [deviations, setDeviations] = useState<Deviation[]>([]);
  const [deviationsLoading, setDeviationsLoading] = useState(false);
  const [deviationModalVisible, setDeviationModalVisible] = useState(false);
  const [deviationForm] = Form.useForm();

  // Changes
  const [changes, setChanges] = useState<ChangeControl[]>([]);
  const [changesLoading, setChangesLoading] = useState(false);
  const [changeModalVisible, setChangeModalVisible] = useState(false);
  const [changeForm] = Form.useForm();

  // SOPs
  const [sops, setSops] = useState<SOPDocument[]>([]);
  const [sopsLoading, setSopsLoading] = useState(false);
  const [sopModalVisible, setSopModalVisible] = useState(false);
  const [sopForm] = Form.useForm();

  const loadDashboard = useCallback(async () => {
    try {
      const data = await qmsApi.getQMSDashboard();
      setDashboard(data);
    } catch {
      message.error('加载质量仪表盘失败');
    } finally {
      setLoading(false);
    }
  }, [message]);

  const loadCAPAs = useCallback(async () => {
    setCapasLoading(true);
    try {
      const data = await qmsApi.listCAPAs();
      setCapas(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载CAPA列表失败');
    } finally {
      setCapasLoading(false);
    }
  }, [message]);

  const loadDeviations = useCallback(async () => {
    setDeviationsLoading(true);
    try {
      const data = await qmsApi.listDeviations();
      setDeviations(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载偏差列表失败');
    } finally {
      setDeviationsLoading(false);
    }
  }, [message]);

  const loadChanges = useCallback(async () => {
    setChangesLoading(true);
    try {
      const data = await qmsApi.listChanges();
      setChanges(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载变更控制列表失败');
    } finally {
      setChangesLoading(false);
    }
  }, [message]);

  const loadSOPs = useCallback(async () => {
    setSopsLoading(true);
    try {
      const data = await qmsApi.listSOPs();
      setSops(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载SOP列表失败');
    } finally {
      setSopsLoading(false);
    }
  }, [message]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    if (activeTab === 'capas') loadCAPAs();
    else if (activeTab === 'deviations') loadDeviations();
    else if (activeTab === 'changes') loadChanges();
    else if (activeTab === 'sops') loadSOPs();
  }, [activeTab, loadCAPAs, loadDeviations, loadChanges, loadSOPs]);

  const handleCreateCAPA = async (values: { title: string; source: string; responsible_person?: string; due_date?: Dayjs; description?: string }) => {
    try {
      await qmsApi.createCAPA({
        ...values,
        due_date: values.due_date?.format?.('YYYY-MM-DD'),
        status: 'open',
      });
      message.success('CAPA创建成功');
      setCapaModalVisible(false);
      capaForm.resetFields();
      loadCAPAs();
    } catch {
      message.error('创建CAPA失败');
    }
  };

  const handleCreateDeviation = async (values: { title: string; deviation_class: string; discovery_date?: Dayjs; responsible_person?: string; description?: string }) => {
    try {
      await qmsApi.createDeviation({
        ...values,
        discovery_date: values.discovery_date?.format?.('YYYY-MM-DD'),
        status: 'open',
        capa_required: false,
      });
      message.success('偏差记录创建成功');
      setDeviationModalVisible(false);
      deviationForm.resetFields();
      loadDeviations();
    } catch {
      message.error('创建偏差记录失败');
    }
  };

  const handleCreateChange = async (values: { title: string; change_type?: string; impact: string; proposed_date?: Dayjs; description?: string }) => {
    try {
      await qmsApi.createChange({
        ...values,
        proposed_date: values.proposed_date?.format?.('YYYY-MM-DD'),
        status: 'proposed',
      });
      message.success('变更控制创建成功');
      setChangeModalVisible(false);
      changeForm.resetFields();
      loadChanges();
    } catch {
      message.error('创建变更控制失败');
    }
  };

  const handleCreateSOP = async (values: { sop_number: string; title: string; category?: string; version?: string; effective_date?: Dayjs; description?: string }) => {
    try {
      await qmsApi.createSOP({
        sop_number: values.sop_number,
        title: values.title,
        category: values.category,
        version: values.version,
        description: values.description,
        effective_date: values.effective_date?.format?.('YYYY-MM-DD'),
        status: 'draft',
      });
      message.success('SOP创建成功');
      setSopModalVisible(false);
      sopForm.resetFields();
      loadSOPs();
    } catch {
      message.error('创建SOP失败');
    }
  };

  // CAPA columns
  const capaColumns = [
    {
      title: 'CAPA编号',
      dataIndex: 'capa_number',
      key: 'capa_number',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
    },
    {
      title: '来源',
      dataIndex: 'source',
      key: 'source',
      width: 100,
      render: (val: string) => val ? <Tag>{val}</Tag> : '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => (
        <Tag color={capaStatusColors[val] || 'default'}>{capaStatusLabels[val] || val}</Tag>
      ),
    },
    {
      title: '负责人',
      dataIndex: 'responsible_person',
      key: 'responsible_person',
      width: 100,
      render: (val: string) => val || '-',
    },
    {
      title: '到期日期',
      dataIndex: 'due_date',
      key: 'due_date',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '操作',
      key: 'actions',
      width: 60,
      render: () => <Button type="link" size="small">查看</Button>,
    },
  ];

  // Deviation columns
  const deviationColumns = [
    {
      title: '偏差编号',
      dataIndex: 'deviation_number',
      key: 'deviation_number',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
    },
    {
      title: '分类',
      dataIndex: 'deviation_class',
      key: 'deviation_class',
      width: 80,
      render: (val: string) => (
        <Tag color={deviationClassColors[val] || 'default'}>{deviationClassLabels[val] || val}</Tag>
      ),
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (val: string) => <Tag>{deviationStatusLabels[val] || val}</Tag>,
    },
    {
      title: '发现日期',
      dataIndex: 'discovery_date',
      key: 'discovery_date',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '负责人',
      dataIndex: 'responsible_person',
      key: 'responsible_person',
      width: 100,
      render: (val: string) => val || '-',
    },
  ];

  // Change columns
  const changeColumns = [
    {
      title: '变更编号',
      dataIndex: 'change_number',
      key: 'change_number',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
    },
    {
      title: '变更类型',
      dataIndex: 'change_type',
      key: 'change_type',
      width: 100,
      render: (val: string) => val ? <Tag color="geekblue">{val}</Tag> : '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => <Tag>{changeStatusLabels[val] || val}</Tag>,
    },
    {
      title: '影响',
      dataIndex: 'impact',
      key: 'impact',
      width: 80,
      render: (val: string) => (
        <Tag color={changeImpactColors[val] || 'default'}>{changeImpactLabels[val] || val}</Tag>
      ),
    },
    {
      title: '提议日期',
      dataIndex: 'proposed_date',
      key: 'proposed_date',
      width: 110,
      render: (val: string) => val || '-',
    },
  ];

  // SOP columns
  const sopColumns = [
    {
      title: 'SOP编号',
      dataIndex: 'sop_number',
      key: 'sop_number',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
    },
    {
      title: '类别',
      dataIndex: 'category',
      key: 'category',
      width: 100,
      render: (val: string) => val ? <Tag>{val}</Tag> : '-',
    },
    {
      title: '版本',
      dataIndex: 'version',
      key: 'version',
      width: 70,
      render: (val: string) => val || '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => (
        <Tag color={sopStatusColors[val] || 'default'}>{sopStatusLabels[val] || val}</Tag>
      ),
    },
    {
      title: '生效日期',
      dataIndex: 'effective_date',
      key: 'effective_date',
      width: 110,
      render: (val: string) => val || '-',
    },
  ];

  // Deviation trend bar chart
  const deviationTrend = dashboard?.deviation_trend ?? [];
  const maxDeviationCount = Math.max(...deviationTrend.map((d) => d.count), 1);

  const tabItems = [
    {
      key: 'dashboard',
      label: '仪表盘',
      children: (
        <Spin spinning={loading}>
          {/* Stat Cards */}
          <Row gutter={[16, 16]} className="mb-6!">
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="打开的CAPA"
                  value={dashboard?.open_capas ?? 0}
                  prefix={<SafetyCertificateOutlined />}
                  styles={{ content: { color: '#ff4d4f', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="打开的偏差"
                  value={dashboard?.open_deviations ?? 0}
                  prefix={<AlertOutlined />}
                  styles={{ content: { color: '#fa8c16', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="打开的变更"
                  value={dashboard?.open_changes ?? 0}
                  prefix={<SwapOutlined />}
                  styles={{ content: { color: 'var(--aikg-primary)', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="OOS数量"
                  value={dashboard?.open_oos ?? 0}
                  prefix={<AlertOutlined />}
                  styles={{ content: { color: '#722ed1', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
          </Row>

          {/* CAPA Closure Rate + Deviation Trend */}
          <Row gutter={[16, 16]} className="mb-6!">
            <Col xs={24} lg={8}>
              <Card className="aikg-card h-full!" title="CAPA关闭率">
                <div className="text-center! [padding:20px_0]!">
                  <div className="[width:120px]! [height:120px]! [border-radius:50%]! [border:6px_solid_var(--aikg-primary)]! flex! items-center! justify-center! [margin:0_auto]! relative!" style={{ background: `conic-gradient(var(--aikg-primary) ${(dashboard?.capa_closure_rate ?? 0) * 3.6}deg, var(--aikg-border-light, #f0f0f0) 0deg)` }}>
                    <div className="[width:96px]! [height:96px]! [border-radius:50%]! [background:var(--aikg-surface-card)]! flex! items-center! justify-center!">
                      <span className="[font-size:24px]! font-bold! [color:var(--aikg-primary)]!">
                        {dashboard?.capa_closure_rate ?? 0}%
                      </span>
                    </div>
                  </div>
                </div>
              </Card>
            </Col>
            <Col xs={24} lg={16}>
              <Card className="aikg-card h-full!" title="偏差趋势（月度）">
                <div className="flex! flex-col! [gap:10px]! pt-2!">
                  {deviationTrend.map((item) => {
                    const percent = Math.round((item.count / maxDeviationCount) * 100);
                    return (
                      <div key={item.month}>
                        <div className="flex! justify-between! mb-1!">
                          <span className="text-sm!">{item.month}</span>
                          <span className="text-xs! text-muted!">{item.count}</span>
                        </div>
                        <div className="[height:24px]! [border-radius:4px]! [background:var(--aikg-border-light,_#f0f0f0)]! overflow-hidden!">
                          <div className="h-full! [border-radius:4px]! [background:#fa8c16]! [transition:width_0.3s]! flex! items-center! pl-2!" style={{ width: `${percent}%`, minWidth: item.count > 0 ? 4 : 0 }}>
                            {percent > 15 && (
                              <span className="[color:#fff]! [font-size:11px]! [font-weight:500]!">{item.count}</span>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                  {deviationTrend.length === 0 && (
                    <span className="[color:var(--aikg-text-tertiary)]!">暂无数据</span>
                  )}
                </div>
              </Card>
            </Col>
          </Row>

          {/* Quality Metrics Table */}
          <Card className="aikg-card" title="质量指标">
            <Table
              dataSource={dashboard?.quality_metrics ?? []}
              rowKey="metric"
              pagination={false}
              size="small"
              columns={[
                { title: '指标', dataIndex: 'metric', key: 'metric' },
                {
                  title: '当前值',
                  dataIndex: 'value',
                  key: 'value',
                  render: (val: number) => <span className="font-semibold!">{val}</span>,
                },
                { title: '目标值', dataIndex: 'target', key: 'target' },
                { title: '单位', dataIndex: 'unit', key: 'unit', width: 80 },
                {
                  title: '达标状态',
                  key: 'status',
                  width: 90,
                  render: (_: unknown, record: { value: number; target: number }) => (
                    <Tag color={record.value >= record.target ? 'green' : 'red'}>
                      {record.value >= record.target ? '达标' : '未达标'}
                    </Tag>
                  ),
                },
              ]}
            />
          </Card>
        </Spin>
      ),
    },
    {
      key: 'capas',
      label: 'CAPAs',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setCapaModalVisible(true)}>
              新建CAPA
            </Button>
          </div>
          <Spin spinning={capasLoading}>
            <Table
              dataSource={capas}
              columns={capaColumns}
              rowKey="id"
              pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
              size="middle"
            />
          </Spin>
        </div>
      ),
    },
    {
      key: 'deviations',
      label: '偏差',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setDeviationModalVisible(true)}>
              新建偏差
            </Button>
          </div>
          <Spin spinning={deviationsLoading}>
            <Table
              dataSource={deviations}
              columns={deviationColumns}
              rowKey="id"
              pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
              size="middle"
            />
          </Spin>
        </div>
      ),
    },
    {
      key: 'changes',
      label: '变更控制',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setChangeModalVisible(true)}>
              新建变更
            </Button>
          </div>
          <Spin spinning={changesLoading}>
            <Table
              dataSource={changes}
              columns={changeColumns}
              rowKey="id"
              pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
              size="middle"
            />
          </Spin>
        </div>
      ),
    },
    {
      key: 'sops',
      label: 'SOPs',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setSopModalVisible(true)}>
              新建SOP
            </Button>
          </div>
          <Spin spinning={sopsLoading}>
            <Table
              dataSource={sops}
              columns={sopColumns}
              rowKey="id"
              pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
              size="middle"
            />
          </Spin>
        </div>
      ),
    },
  ];

  return (
    <div className="aikg-page-inner">
      <FrozenRegistryBanner />
      {/* Header */}
      <PageHeader title="质量管理" description="查看纠正预防措施、偏差与审计记录。" eyebrow="数据登记" />

      {/* Tabs */}
      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={tabItems}
        size="large"
        className="[background:var(--aikg-surface-card)]! [border-radius:8px]! p-4!"
      />

      {/* Create CAPA Modal */}
      <Modal
        title="新建CAPA"
        open={capaModalVisible}
        onCancel={() => setCapaModalVisible(false)}
        onOk={() => capaForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={capaForm} layout="vertical" onFinish={handleCreateCAPA}>
          <Form.Item name="title" label="标题" rules={[{ required: true, message: '请输入标题' }]}>
            <Input placeholder="请输入CAPA标题" />
          </Form.Item>
          <Form.Item name="source" label="来源" rules={[{ required: true, message: '请选择来源' }]}>
            <Select placeholder="选择来源">
              <Option value="complaint">投诉</Option>
              <Option value="audit">审计</Option>
              <Option value="deviation">偏差</Option>
              <Option value="oos">OOS</Option>
              <Option value="management_review">管理评审</Option>
              <Option value="other">其他</Option>
            </Select>
          </Form.Item>
          <Form.Item name="responsible_person" label="负责人">
            <Input placeholder="请输入负责人" />
          </Form.Item>
          <Form.Item name="due_date" label="到期日期">
            <DatePicker className="w-full!" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={3} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Create Deviation Modal */}
      <Modal
        title="新建偏差"
        open={deviationModalVisible}
        onCancel={() => setDeviationModalVisible(false)}
        onOk={() => deviationForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={deviationForm} layout="vertical" onFinish={handleCreateDeviation}>
          <Form.Item name="title" label="标题" rules={[{ required: true, message: '请输入标题' }]}>
            <Input placeholder="请输入偏差标题" />
          </Form.Item>
          <Form.Item name="deviation_class" label="偏差分类" rules={[{ required: true, message: '请选择分类' }]}>
            <Select placeholder="选择分类">
              {Object.entries(deviationClassLabels).map(([k, v]) => (
                <Option key={k} value={k}>{v}</Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="discovery_date" label="发现日期">
            <DatePicker className="w-full!" />
          </Form.Item>
          <Form.Item name="responsible_person" label="负责人">
            <Input placeholder="请输入负责人" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={3} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Create Change Modal */}
      <Modal
        title="新建变更控制"
        open={changeModalVisible}
        onCancel={() => setChangeModalVisible(false)}
        onOk={() => changeForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={changeForm} layout="vertical" onFinish={handleCreateChange}>
          <Form.Item name="title" label="标题" rules={[{ required: true, message: '请输入标题' }]}>
            <Input placeholder="请输入变更标题" />
          </Form.Item>
          <Form.Item name="change_type" label="变更类型">
            <Select placeholder="选择类型">
              <Option value="process">工艺变更</Option>
              <Option value="equipment">设备变更</Option>
              <Option value="material">物料变更</Option>
              <Option value="document">文件变更</Option>
              <Option value="facility">设施变更</Option>
              <Option value="other">其他</Option>
            </Select>
          </Form.Item>
          <Form.Item name="impact" label="影响程度" rules={[{ required: true, message: '请选择影响程度' }]}>
            <Select placeholder="选择影响程度">
              {Object.entries(changeImpactLabels).map(([k, v]) => (
                <Option key={k} value={k}>{v}</Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="proposed_date" label="提议日期">
            <DatePicker className="w-full!" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={3} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Create SOP Modal */}
      <Modal
        title="新建SOP"
        open={sopModalVisible}
        onCancel={() => setSopModalVisible(false)}
        onOk={() => sopForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={sopForm} layout="vertical" onFinish={handleCreateSOP}>
          <Form.Item name="sop_number" label="SOP编号" rules={[{ required: true, message: '请输入编号' }]}>
            <Input placeholder="例如：SOP-QA-001" />
          </Form.Item>
          <Form.Item name="title" label="标题" rules={[{ required: true, message: '请输入标题' }]}>
            <Input placeholder="请输入SOP标题" />
          </Form.Item>
          <Form.Item name="category" label="类别">
            <Select placeholder="选择类别">
              <Option value="quality">质量</Option>
              <Option value="production">生产</Option>
              <Option value="laboratory">实验室</Option>
              <Option value="warehouse">仓储</Option>
              <Option value="engineering">工程</Option>
              <Option value="other">其他</Option>
            </Select>
          </Form.Item>
          <Form.Item name="version" label="版本">
            <Input placeholder="例如：1.0" />
          </Form.Item>
          <Form.Item name="effective_date" label="生效日期">
            <DatePicker className="w-full!" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={3} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default QualityDashboard;
