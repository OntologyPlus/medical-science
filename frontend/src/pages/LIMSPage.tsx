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
  ExperimentOutlined,
  ClockCircleOutlined,
  WarningOutlined,
  CheckCircleOutlined,
} from '@ant-design/icons';
import * as limsApi from '../api/lims';
import type { LIMSSample, LIMSTestRequest, LIMSMethod, LIMSStabilityStudy, LIMSDashboard } from '../api/lims';
import FrozenRegistryBanner from '../components/FrozenRegistryBanner';

const { Option } = Select;

// Sample status colors & labels
const sampleStatusColors: Record<string, string> = {
  registered: 'blue',
  received: 'cyan',
  in_testing: 'orange',
  completed: 'green',
  approved: 'gold',
  rejected: 'red',
};
const sampleStatusLabels: Record<string, string> = {
  registered: '已登记',
  received: '已接收',
  in_testing: '检测中',
  completed: '已完成',
  approved: '已批准',
  rejected: '已拒绝',
};

// Test request priority labels
const testPriorityLabels: Record<string, string> = {
  low: '低',
  normal: '普通',
  high: '高',
  urgent: '紧急',
};

// Test request status labels
const testStatusLabels: Record<string, string> = {
  pending: '待检测',
  in_progress: '检测中',
  completed: '已完成',
  approved: '已批准',
  rejected: '已拒绝',
};

// Method status labels
const methodStatusLabels: Record<string, string> = {
  draft: '草稿',
  under_review: '审核中',
  approved: '已批准',
  active: '生效',
  retired: '已废止',
};

// Method validation status labels
const methodValidationLabels: Record<string, string> = {
  not_validated: '未验证',
  partial: '部分验证',
  validated: '已验证',
  revalidation_required: '需再验证',
};

// Stability study status labels
const stabilityStatusLabels: Record<string, string> = {
  planned: '计划中',
  in_progress: '进行中',
  completed: '已完成',
  terminated: '已终止',
};

const LIMSPage: React.FC = () => {
  const { message } = App.useApp();
  const [loading, setLoading] = useState(true);
  const [dashboard, setDashboard] = useState<LIMSDashboard | null>(null);
  const [activeTab, setActiveTab] = useState('dashboard');

  // Samples
  const [samples, setSamples] = useState<LIMSSample[]>([]);
  const [samplesLoading, setSamplesLoading] = useState(false);
  const [sampleModalVisible, setSampleModalVisible] = useState(false);
  const [sampleForm] = Form.useForm();

  // Test Requests
  const [testRequests, setTestRequests] = useState<LIMSTestRequest[]>([]);
  const [testRequestsLoading, setTestRequestsLoading] = useState(false);
  const [testRequestModalVisible, setTestRequestModalVisible] = useState(false);
  const [testRequestForm] = Form.useForm();

  // Methods
  const [methods, setMethods] = useState<LIMSMethod[]>([]);
  const [methodsLoading, setMethodsLoading] = useState(false);
  const [methodModalVisible, setMethodModalVisible] = useState(false);
  const [methodForm] = Form.useForm();

  // Stability
  const [stabilityStudies, setStabilityStudies] = useState<LIMSStabilityStudy[]>([]);
  const [stabilityLoading, setStabilityLoading] = useState(false);
  const [stabilityModalVisible, setStabilityModalVisible] = useState(false);
  const [stabilityForm] = Form.useForm();

  const loadDashboard = useCallback(async () => {
    try {
      const data = await limsApi.getLIMSDashboard();
      setDashboard(data);
    } catch {
      message.error('加载LIMS仪表盘失败');
    } finally {
      setLoading(false);
    }
  }, [message]);

  const loadSamples = useCallback(async () => {
    setSamplesLoading(true);
    try {
      const data = await limsApi.listSamples();
      setSamples(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载样品列表失败');
    } finally {
      setSamplesLoading(false);
    }
  }, [message]);

  const loadTestRequests = useCallback(async () => {
    setTestRequestsLoading(true);
    try {
      const data = await limsApi.listTestRequests();
      setTestRequests(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载检测请求列表失败');
    } finally {
      setTestRequestsLoading(false);
    }
  }, [message]);

  const loadMethods = useCallback(async () => {
    setMethodsLoading(true);
    try {
      const data = await limsApi.listMethods();
      setMethods(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载方法列表失败');
    } finally {
      setMethodsLoading(false);
    }
  }, [message]);

  const loadStabilityStudies = useCallback(async () => {
    setStabilityLoading(true);
    try {
      const data = await limsApi.listStabilityStudies();
      setStabilityStudies(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载稳定性研究列表失败');
    } finally {
      setStabilityLoading(false);
    }
  }, [message]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    if (activeTab === 'samples') loadSamples();
    else if (activeTab === 'test_requests') loadTestRequests();
    else if (activeTab === 'methods') loadMethods();
    else if (activeTab === 'stability') loadStabilityStudies();
  }, [activeTab, loadSamples, loadTestRequests, loadMethods, loadStabilityStudies]);

  const handleCreateSample = async (values: Record<string, unknown>) => {
    try {
      await limsApi.createSample({
        ...values,
        received_date: (values.received_date as Dayjs | undefined)?.format?.('YYYY-MM-DD'),
        status: 'registered',
      });
      message.success('样品创建成功');
      setSampleModalVisible(false);
      sampleForm.resetFields();
      loadSamples();
    } catch {
      message.error('创建样品失败');
    }
  };

  const handleCreateTestRequest = async (values: Record<string, unknown>) => {
    try {
      await limsApi.createTestRequest({
        ...values,
        due_date: (values.due_date as Dayjs | undefined)?.format?.('YYYY-MM-DD'),
        status: 'pending',
      });
      message.success('检测请求创建成功');
      setTestRequestModalVisible(false);
      testRequestForm.resetFields();
      loadTestRequests();
    } catch {
      message.error('创建检测请求失败');
    }
  };

  const handleCreateMethod = async (values: { method_code: string; method_name: string; version?: string; validation_status?: string; description?: string }) => {
    try {
      await limsApi.createMethod({
        method_code: values.method_code,
        method_name: values.method_name,
        version: values.version,
        validation_status: values.validation_status,
        description: values.description,
        status: 'draft',
      });
      message.success('方法创建成功');
      setMethodModalVisible(false);
      methodForm.resetFields();
      loadMethods();
    } catch {
      message.error('创建方法失败');
    }
  };

  const handleCreateStabilityStudy = async (values: Record<string, unknown>) => {
    try {
      await limsApi.createStabilityStudy({
        ...values,
        start_date: (values.start_date as Dayjs | undefined)?.format?.('YYYY-MM-DD'),
        end_date: (values.end_date as Dayjs | undefined)?.format?.('YYYY-MM-DD'),
        status: 'planned',
      });
      message.success('稳定性研究创建成功');
      setStabilityModalVisible(false);
      stabilityForm.resetFields();
      loadStabilityStudies();
    } catch {
      message.error('创建稳定性研究失败');
    }
  };

  // Sample columns
  const sampleColumns = [
    {
      title: '样品编号',
      dataIndex: 'sample_id',
      key: 'sample_id',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '产品名称',
      dataIndex: 'product_name',
      key: 'product_name',
      width: 140,
      render: (val: string) => val || '-',
    },
    {
      title: '批号',
      dataIndex: 'batch_number',
      key: 'batch_number',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '样品类型',
      dataIndex: 'sample_type',
      key: 'sample_type',
      width: 100,
      render: (val: string) => val ? <Tag>{val}</Tag> : '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => (
        <Tag color={sampleStatusColors[val] || 'default'}>{sampleStatusLabels[val] || val}</Tag>
      ),
    },
    {
      title: '存储位置',
      dataIndex: 'storage_location',
      key: 'storage_location',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '接收日期',
      dataIndex: 'received_date',
      key: 'received_date',
      width: 110,
      render: (val: string) => val || '-',
    },
  ];

  // Test request columns
  const testRequestColumns = [
    {
      title: '请求编号',
      dataIndex: 'request_number',
      key: 'request_number',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '样品信息',
      dataIndex: 'sample_info',
      key: 'sample_info',
      width: 140,
      render: (val: string) => val || '-',
    },
    {
      title: '检测项目',
      dataIndex: 'test_name',
      key: 'test_name',
      width: 140,
    },
    {
      title: '优先级',
      dataIndex: 'priority',
      key: 'priority',
      width: 80,
      render: (val: string) => {
        const colorMap: Record<string, string> = { low: 'blue', normal: 'default', high: 'orange', urgent: 'red' };
        return <Tag color={colorMap[val] || 'default'}>{testPriorityLabels[val] || val}</Tag>;
      },
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => <Tag>{testStatusLabels[val] || val}</Tag>,
    },
    {
      title: '到期日期',
      dataIndex: 'due_date',
      key: 'due_date',
      width: 110,
      render: (val: string) => val || '-',
    },
  ];

  // Method columns
  const methodColumns = [
    {
      title: '方法编号',
      dataIndex: 'method_code',
      key: 'method_code',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '方法名称',
      dataIndex: 'method_name',
      key: 'method_name',
      ellipsis: true,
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
      render: (val: string) => <Tag>{methodStatusLabels[val] || val}</Tag>,
    },
    {
      title: '验证状态',
      dataIndex: 'validation_status',
      key: 'validation_status',
      width: 100,
      render: (val: string) => {
        if (!val) return '-';
        const colorMap: Record<string, string> = {
          not_validated: 'default',
          partial: 'orange',
          validated: 'green',
          revalidation_required: 'red',
        };
        return <Tag color={colorMap[val] || 'default'}>{methodValidationLabels[val] || val}</Tag>;
      },
    },
  ];

  // Stability columns
  const stabilityColumns = [
    {
      title: '研究编号',
      dataIndex: 'study_number',
      key: 'study_number',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '产品名称',
      dataIndex: 'product_name',
      key: 'product_name',
      width: 140,
      render: (val: string) => val || '-',
    },
    {
      title: '批号',
      dataIndex: 'batch_number',
      key: 'batch_number',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => {
        const colorMap: Record<string, string> = {
          planned: 'blue',
          in_progress: 'orange',
          completed: 'green',
          terminated: 'red',
        };
        return <Tag color={colorMap[val] || 'default'}>{stabilityStatusLabels[val] || val}</Tag>;
      },
    },
    {
      title: '开始日期',
      dataIndex: 'start_date',
      key: 'start_date',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '结束日期',
      dataIndex: 'end_date',
      key: 'end_date',
      width: 110,
      render: (val: string) => val || '-',
    },
  ];

  const tabItems = [
    {
      key: 'dashboard',
      label: '仪表盘',
      children: (
        <Spin spinning={loading}>
          <Row gutter={[16, 16]}>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="样品总数"
                  value={dashboard?.total_samples ?? 0}
                  prefix={<ExperimentOutlined />}
                  styles={{ content: { color: 'var(--aikg-primary)', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="待检测"
                  value={dashboard?.pending_tests ?? 0}
                  prefix={<ClockCircleOutlined />}
                  styles={{ content: { color: '#fa8c16', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="OOS数量"
                  value={dashboard?.oos_count ?? 0}
                  prefix={<WarningOutlined />}
                  styles={{ content: { color: '#ff4d4f', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="今日完成"
                  value={dashboard?.completed_today ?? 0}
                  prefix={<CheckCircleOutlined />}
                  styles={{ content: { color: '#52c41a', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
          </Row>
        </Spin>
      ),
    },
    {
      key: 'samples',
      label: '样品',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setSampleModalVisible(true)}>
              新建样品
            </Button>
          </div>
          <Spin spinning={samplesLoading}>
            <Table
              dataSource={samples}
              columns={sampleColumns}
              rowKey="id"
              pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
              size="middle"
            />
          </Spin>
        </div>
      ),
    },
    {
      key: 'test_requests',
      label: '检测请求',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setTestRequestModalVisible(true)}>
              新建检测请求
            </Button>
          </div>
          <Spin spinning={testRequestsLoading}>
            <Table
              dataSource={testRequests}
              columns={testRequestColumns}
              rowKey="id"
              pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
              size="middle"
            />
          </Spin>
        </div>
      ),
    },
    {
      key: 'methods',
      label: '方法',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setMethodModalVisible(true)}>
              新建方法
            </Button>
          </div>
          <Spin spinning={methodsLoading}>
            <Table
              dataSource={methods}
              columns={methodColumns}
              rowKey="id"
              pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
              size="middle"
            />
          </Spin>
        </div>
      ),
    },
    {
      key: 'stability',
      label: '稳定性',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setStabilityModalVisible(true)}>
              新建稳定性研究
            </Button>
          </div>
          <Spin spinning={stabilityLoading}>
            <Table
              dataSource={stabilityStudies}
              columns={stabilityColumns}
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
      <PageHeader title="实验室信息" description="统一查看样品、检验任务与实验室记录。" eyebrow="数据登记" />

      {/* Tabs */}
      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={tabItems}
        size="large"
        className="[background:var(--aikg-surface-card)]! [border-radius:8px]! p-4!"
      />

      {/* Create Sample Modal */}
      <Modal
        title="新建样品"
        open={sampleModalVisible}
        onCancel={() => setSampleModalVisible(false)}
        onOk={() => sampleForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={sampleForm} layout="vertical" onFinish={handleCreateSample}>
          <Form.Item name="sample_id" label="样品编号" rules={[{ required: true, message: '请输入样品编号' }]}>
            <Input placeholder="例如：SMP-2024-001" />
          </Form.Item>
          <Form.Item name="product_name" label="产品名称">
            <Input placeholder="请输入产品名称" />
          </Form.Item>
          <Form.Item name="batch_number" label="批号">
            <Input placeholder="请输入批号" />
          </Form.Item>
          <Form.Item name="sample_type" label="样品类型">
            <Select placeholder="选择样品类型">
              <Option value="raw_material">原料</Option>
              <Option value="intermediate">中间体</Option>
              <Option value="finished_product">成品</Option>
              <Option value="stability">稳定性样品</Option>
              <Option value="retained">留样</Option>
              <Option value="other">其他</Option>
            </Select>
          </Form.Item>
          <Form.Item name="storage_location" label="存储位置">
            <Input placeholder="请输入存储位置" />
          </Form.Item>
          <Form.Item name="received_date" label="接收日期">
            <DatePicker className="w-full!" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Create Test Request Modal */}
      <Modal
        title="新建检测请求"
        open={testRequestModalVisible}
        onCancel={() => setTestRequestModalVisible(false)}
        onOk={() => testRequestForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={testRequestForm} layout="vertical" onFinish={handleCreateTestRequest}>
          <Form.Item name="request_number" label="请求编号" rules={[{ required: true, message: '请输入请求编号' }]}>
            <Input placeholder="例如：TR-2024-001" />
          </Form.Item>
          <Form.Item name="sample_info" label="样品信息">
            <Input placeholder="请输入样品信息" />
          </Form.Item>
          <Form.Item name="test_name" label="检测项目" rules={[{ required: true, message: '请输入检测项目' }]}>
            <Input placeholder="请输入检测项目" />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="priority" label="优先级" initialValue="normal">
                <Select>
                  {Object.entries(testPriorityLabels).map(([k, v]) => (
                    <Option key={k} value={k}>{v}</Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="due_date" label="到期日期">
                <DatePicker className="w-full!" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Create Method Modal */}
      <Modal
        title="新建方法"
        open={methodModalVisible}
        onCancel={() => setMethodModalVisible(false)}
        onOk={() => methodForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={methodForm} layout="vertical" onFinish={handleCreateMethod}>
          <Form.Item name="method_code" label="方法编号" rules={[{ required: true, message: '请输入方法编号' }]}>
            <Input placeholder="例如：MTH-LC-001" />
          </Form.Item>
          <Form.Item name="method_name" label="方法名称" rules={[{ required: true, message: '请输入方法名称' }]}>
            <Input placeholder="请输入方法名称" />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="version" label="版本">
                <Input placeholder="例如：1.0" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="validation_status" label="验证状态">
                <Select placeholder="选择验证状态">
                  {Object.entries(methodValidationLabels).map(([k, v]) => (
                    <Option key={k} value={k}>{v}</Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Create Stability Study Modal */}
      <Modal
        title="新建稳定性研究"
        open={stabilityModalVisible}
        onCancel={() => setStabilityModalVisible(false)}
        onOk={() => stabilityForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={stabilityForm} layout="vertical" onFinish={handleCreateStabilityStudy}>
          <Form.Item name="study_number" label="研究编号" rules={[{ required: true, message: '请输入研究编号' }]}>
            <Input placeholder="例如：STB-2024-001" />
          </Form.Item>
          <Form.Item name="product_name" label="产品名称">
            <Input placeholder="请输入产品名称" />
          </Form.Item>
          <Form.Item name="batch_number" label="批号">
            <Input placeholder="请输入批号" />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="start_date" label="开始日期">
                <DatePicker className="w-full!" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="end_date" label="结束日期">
                <DatePicker className="w-full!" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="conditions" label="存储条件">
            <Select placeholder="选择存储条件">
              <Option value="25°C/60%RH">25°C/60%RH (长期)</Option>
              <Option value="30°C/65%RH">30°C/65%RH (中间)</Option>
              <Option value="40°C/75%RH">40°C/75%RH (加速)</Option>
              <Option value="5°C±3°C">5°C±3°C (冷藏)</Option>
              <Option value="-20°C±5°C">-20°C±5°C (冷冻)</Option>
            </Select>
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default LIMSPage;
