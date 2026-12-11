import PageHeader from '../components/PageHeader';
import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import type { Dayjs } from 'dayjs';
import { App,
  Card,
  Row,
  Col,
  Statistic,
  Table,
  Button,
  Modal,
  Form,
  Input,
  Select,
  DatePicker,
  Tag,
  Progress,
  Spin,
  Space } from 'antd';
import {
  PlusOutlined,
  ProjectOutlined,
  ExperimentOutlined,
  AlertOutlined,
  CheckCircleOutlined,
} from '@ant-design/icons';
import * as rdmsApi from '../api/rdms';
import type { RDProject, RDProjectDashboard } from '../api/rdms';
import FrozenRegistryBanner from '../components/FrozenRegistryBanner';

const { Option } = Select;

const statusColors: Record<string, string> = {
  draft: 'blue',
  active: 'green',
  on_hold: 'orange',
  completed: 'gold',
  cancelled: 'red',
};

const statusLabels: Record<string, string> = {
  draft: '草稿',
  active: '进行中',
  on_hold: '暂停',
  completed: '已完成',
  cancelled: '已取消',
};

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

const therapeuticAreaOptions = ['肿瘤', '心血管', '神经', '内分泌', '呼吸', '消化', '免疫', '血液', '感染', '其他'];
const projectTypeOptions = ['新药研发', '仿制药', '生物类似药', '改良型新药', '联合用药', '其他'];

const ProjectList: React.FC = () => {
  const { message } = App.useApp();
  const navigate = useNavigate();
  const [projects, setProjects] = useState<RDProject[]>([]);
  const [dashboard, setDashboard] = useState<RDProjectDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [createModalVisible, setCreateModalVisible] = useState(false);
  const [form] = Form.useForm();

  const loadData = useCallback(async () => {
    try {
      const [projectData, dashboardData] = await Promise.all([
        rdmsApi.listProjects(),
        rdmsApi.getRDMSDashboard(),
      ]);
      setProjects(Array.isArray(projectData) ? projectData : []);
      setDashboard(dashboardData);
    } catch {
      message.error('加载研发项目列表失败');
    } finally {
      setLoading(false);
    }
  }, [message]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreate = async (values: { project_code: string; name: string; therapeutic_area: string; project_type: string; priority: string; planned_start_date?: Dayjs; planned_end_date?: Dayjs; description?: string }) => {
    try {
      await rdmsApi.createProject({
        project_code: values.project_code,
        name: values.name,
        therapeutic_area: values.therapeutic_area,
        project_type: values.project_type,
        priority: values.priority,
        description: values.description,
        planned_start_date: values.planned_start_date?.format('YYYY-MM-DD'),
        planned_end_date: values.planned_end_date?.format('YYYY-MM-DD'),
        status: 'draft',
      });
      message.success('项目创建成功');
      setCreateModalVisible(false);
      form.resetFields();
      loadData();
    } catch {
      message.error('创建项目失败');
    }
  };

  const columns = [
    {
      title: '项目编号',
      dataIndex: 'project_code',
      key: 'project_code',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '项目名称',
      dataIndex: 'name',
      key: 'name',
      ellipsis: true,
    },
    {
      title: '治疗领域',
      dataIndex: 'therapeutic_area',
      key: 'therapeutic_area',
      width: 100,
      render: (val: string) => val ? <Tag>{val}</Tag> : '-',
    },
    {
      title: '项目类型',
      dataIndex: 'project_type',
      key: 'project_type',
      width: 110,
      render: (val: string) => val ? <Tag color="geekblue">{val}</Tag> : '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => (
        <Tag color={statusColors[val] || 'default'}>
          {statusLabels[val] || val}
        </Tag>
      ),
    },
    {
      title: '优先级',
      dataIndex: 'priority',
      key: 'priority',
      width: 80,
      render: (val: string) => (
        <Tag color={priorityColors[val] || 'default'}>
          {priorityLabels[val] || val}
        </Tag>
      ),
    },
    {
      title: '当前阶段',
      dataIndex: 'current_phase',
      key: 'current_phase',
      width: 100,
      render: (val: string) => val || '-',
    },
    {
      title: '进度',
      dataIndex: 'progress_percent',
      key: 'progress_percent',
      width: 140,
      render: (val: number) => (
        <Progress
          percent={val ?? 0}
          size="small"
          strokeColor={val >= 80 ? '#52c41a' : val >= 50 ? '#1677ff' : val >= 25 ? '#faad14' : '#ff4d4f'}
        />
      ),
    },
    {
      title: '计划结束',
      dataIndex: 'planned_end_date',
      key: 'planned_end_date',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '操作',
      key: 'actions',
      width: 80,
      render: (_: unknown, record: RDProject) => (
        <Space>
          <Button type="link" size="small" onClick={() => navigate(`/projects/${record.id}`)}>
            查看
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div className="aikg-page-inner">
      <FrozenRegistryBanner />
      {/* Header */}
      <PageHeader title="研发项目管理" description="集中查看研发项目、里程碑与进度。" eyebrow="数据登记" actions={<>
<Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => setCreateModalVisible(true)}

        >
          新建项目
        </Button>
        </>} />

      {/* Dashboard Cards */}
      <Row gutter={[16, 16]} className="mb-6!">
        <Col xs={24} sm={12} lg={6}>
          <Card className="aikg-card aikg-card--hover h-full!">
            <Statistic
              title="项目总数"
              value={dashboard?.total_projects ?? 0}
              prefix={<ProjectOutlined />}
              styles={{ content: { color: 'var(--aikg-primary)', fontSize: 28, fontWeight: 800 } }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="aikg-card aikg-card--hover h-full!">
            <Statistic
              title="进行中"
              value={dashboard?.active_projects ?? 0}
              prefix={<ExperimentOutlined />}
              styles={{ content: { color: 'var(--aikg-success)', fontSize: 28, fontWeight: 800 } }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="aikg-card aikg-card--hover h-full!">
            <Statistic
              title="风险项目"
              value={dashboard?.at_risk_projects ?? 0}
              prefix={<AlertOutlined />}
              styles={{ content: { color: '#ff4d4f', fontSize: 28, fontWeight: 800 } }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card className="aikg-card aikg-card--hover h-full!">
            <Statistic
              title="完成率"
              value={dashboard?.completion_rate ?? 0}
              suffix="%"
              prefix={<CheckCircleOutlined />}
              styles={{ content: { color: '#52c41a', fontSize: 28, fontWeight: 800 } }}
            />
          </Card>
        </Col>
      </Row>

      {/* Project Table */}
      <Card className="aikg-card">
        <Spin spinning={loading}>
          <Table
            dataSource={projects}
            columns={columns}
            rowKey="id"
            pagination={{ pageSize: 15, showSizeChanger: true, showTotal: (total) => `共 ${total} 个项目` }}
            onRow={(record) => ({
              onClick: () => navigate(`/projects/${record.id}`),
              style: { cursor: 'pointer' },
            })}
            size="middle"
          />
        </Spin>
      </Card>

      {/* Create Modal */}
      <Modal
        title="新建研发项目"
        open={createModalVisible}
        onCancel={() => setCreateModalVisible(false)}
        onOk={() => form.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={600}
      >
        <Form form={form} layout="vertical" onFinish={handleCreate}>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="project_code"
                label="项目编号"
                rules={[{ required: true, message: '请输入项目编号' }]}
              >
                <Input placeholder="例如：RD-2024-001" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="name"
                label="项目名称"
                rules={[{ required: true, message: '请输入项目名称' }]}
              >
                <Input placeholder="请输入项目名称" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item
                name="therapeutic_area"
                label="治疗领域"
                rules={[{ required: true, message: '请选择治疗领域' }]}
              >
                <Select placeholder="选择治疗领域">
                  {therapeuticAreaOptions.map((t) => <Option key={t} value={t}>{t}</Option>)}
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item
                name="project_type"
                label="项目类型"
                rules={[{ required: true, message: '请选择项目类型' }]}
              >
                <Select placeholder="选择项目类型">
                  {projectTypeOptions.map((t) => <Option key={t} value={t}>{t}</Option>)}
                </Select>
              </Form.Item>
            </Col>
          </Row>
          <Form.Item
            name="priority"
            label="优先级"
            rules={[{ required: true, message: '请选择优先级' }]}
          >
            <Select placeholder="选择优先级">
              {Object.entries(priorityLabels).map(([k, v]) => (
                <Option key={k} value={k}>{v}</Option>
              ))}
            </Select>
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="planned_start_date" label="计划开始日期">
                <DatePicker className="w-full!" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="planned_end_date" label="计划结束日期">
                <DatePicker className="w-full!" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="description" label="项目描述">
            <Input.TextArea rows={3} placeholder="请输入项目描述" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ProjectList;
