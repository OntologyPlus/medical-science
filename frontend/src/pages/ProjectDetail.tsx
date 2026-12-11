import { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import type { Dayjs } from 'dayjs';
import { App,
  Card,
  Descriptions,
  Tabs,
  Table,
  Timeline,
  Button,
  Modal,
  Form,
  Input,
  Select,
  DatePicker,
  Tag,
  Progress,
  Space,
  Skeleton, Spin,
  Row,
  Col } from 'antd';
import {
  ArrowLeftOutlined,
  PlusOutlined,
  ProjectOutlined,
} from '@ant-design/icons';
import * as rdmsApi from '../api/rdms';
import type { RDProject, RDTask, RDMilestone, GateReview, RDBudget } from '../api/rdms';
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

const taskStatusColors: Record<string, string> = {
  not_started: 'default',
  in_progress: 'processing',
  completed: 'success',
  delayed: 'error',
};

const taskStatusLabels: Record<string, string> = {
  not_started: '未开始',
  in_progress: '进行中',
  completed: '已完成',
  delayed: '已延期',
};

const gateDecisionColors: Record<string, string> = {
  go: 'green',
  conditional_go: 'orange',
  no_go: 'red',
  pending: 'blue',
};

const gateDecisionLabels: Record<string, string> = {
  go: 'Go',
  conditional_go: 'Conditional Go',
  no_go: 'No Go',
  pending: '待决策',
};

const milestoneTypeLabels: Record<string, string> = {
  discovery: '发现',
  preclinical: '临床前',
  phase1: 'I期临床',
  phase2: 'II期临床',
  phase3: 'III期临床',
  filing: '申报',
  approval: '批准',
  launch: '上市',
  other: '其他',
};

const ProjectDetail: React.FC = () => {
  const { message } = App.useApp();
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const projectId = Number(id);

  const [project, setProject] = useState<RDProject | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('tasks');

  // Tasks
  const [tasks, setTasks] = useState<RDTask[]>([]);
  const [tasksLoading, setTasksLoading] = useState(false);
  const [taskModalVisible, setTaskModalVisible] = useState(false);
  const [taskForm] = Form.useForm();

  // Milestones
  const [milestones, setMilestones] = useState<RDMilestone[]>([]);
  const [milestonesLoading, setMilestonesLoading] = useState(false);
  const [milestoneModalVisible, setMilestoneModalVisible] = useState(false);
  const [milestoneForm] = Form.useForm();

  // Gate Reviews
  const [gateReviews, setGateReviews] = useState<GateReview[]>([]);
  const [gateReviewsLoading, setGateReviewsLoading] = useState(false);
  const [gateModalVisible, setGateModalVisible] = useState(false);
  const [gateForm] = Form.useForm();

  // Budget
  const [budgets, setBudgets] = useState<RDBudget[]>([]);
  const [budgetsLoading, setBudgetsLoading] = useState(false);

  const loadProject = useCallback(async () => {
    try {
      const data = await rdmsApi.getProject(projectId);
      setProject(data);
    } catch {
      message.error('加载项目信息失败');
    } finally {
      setLoading(false);
    }
  }, [projectId, message]);

  const loadTasks = useCallback(async () => {
    setTasksLoading(true);
    try {
      const data = await rdmsApi.listTasks(projectId);
      setTasks(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载任务列表失败');
    } finally {
      setTasksLoading(false);
    }
  }, [projectId, message]);

  const loadMilestones = useCallback(async () => {
    setMilestonesLoading(true);
    try {
      const data = await rdmsApi.listMilestones(projectId);
      setMilestones(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载里程碑列表失败');
    } finally {
      setMilestonesLoading(false);
    }
  }, [projectId, message]);

  const loadGateReviews = useCallback(async () => {
    setGateReviewsLoading(true);
    try {
      const data = await rdmsApi.listGateReviews(projectId);
      setGateReviews(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载门径评审列表失败');
    } finally {
      setGateReviewsLoading(false);
    }
  }, [projectId, message]);

  const loadBudgets = useCallback(async () => {
    setBudgetsLoading(true);
    try {
      const data = await rdmsApi.listBudgets(projectId);
      setBudgets(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载预算信息失败');
    } finally {
      setBudgetsLoading(false);
    }
  }, [projectId, message]);

  useEffect(() => {
    loadProject();
  }, [loadProject]);

  useEffect(() => {
    if (activeTab === 'tasks') loadTasks();
    else if (activeTab === 'milestones') loadMilestones();
    else if (activeTab === 'gate_reviews') loadGateReviews();
    else if (activeTab === 'budget') loadBudgets();
  }, [activeTab, loadTasks, loadMilestones, loadGateReviews, loadBudgets]);

  const handleCreateTask = async (values: { wbs_code: string; name: string; status?: string; assignee?: string; planned_start_date?: Dayjs; planned_end_date?: Dayjs; description?: string }) => {
    try {
      await rdmsApi.createTask(projectId, {
        ...values,
        planned_start_date: values.planned_start_date?.format?.('YYYY-MM-DD'),
        planned_end_date: values.planned_end_date?.format?.('YYYY-MM-DD'),
      });
      message.success('任务创建成功');
      setTaskModalVisible(false);
      taskForm.resetFields();
      loadTasks();
    } catch {
      message.error('创建任务失败');
    }
  };

  const handleCreateMilestone = async (values: { milestone_type: string; name: string; planned_date?: Dayjs; description?: string }) => {
    try {
      await rdmsApi.createMilestone(projectId, {
        ...values,
        planned_date: values.planned_date?.format('YYYY-MM-DD'),
        is_completed: false,
      });
      message.success('里程碑创建成功');
      setMilestoneModalVisible(false);
      milestoneForm.resetFields();
      loadMilestones();
    } catch {
      message.error('创建里程碑失败');
    }
  };

  const handleCreateGateReview = async (values: { gate_name: string; decision: string; review_date?: Dayjs; reviewer?: string; comments?: string }) => {
    try {
      await rdmsApi.createGateReview(projectId, {
        gate_name: values.gate_name,
        decision: values.decision,
        reviewer: values.reviewer,
        comments: values.comments,
        review_date: values.review_date?.format('YYYY-MM-DD'),
      });
      message.success('门径评审创建成功');
      setGateModalVisible(false);
      gateForm.resetFields();
      loadGateReviews();
    } catch {
      message.error('创建门径评审失败');
    }
  };

  // Build tree from flat task list
  const buildTaskTree = (taskList: RDTask[]): RDTask[] => {
    const map = new Map<number, RDTask[]>();
    taskList.forEach((t) => {
      const parentId = t.parent_id ?? 0;
      if (!map.has(parentId)) map.set(parentId, []);
      map.get(parentId)!.push(t);
    });
    const build = (parentId: number): RDTask[] => {
      const children = map.get(parentId) || [];
      return children.map((t) => ({ ...t, children: build(t.id) } as RDTask));
    };
    return build(0);
  };

  const taskTree = buildTaskTree(tasks);

  const taskColumns = [
    {
      title: 'WBS编号',
      dataIndex: 'wbs_code',
      key: 'wbs_code',
      width: 100,
    },
    {
      title: '任务名称',
      dataIndex: 'name',
      key: 'name',
      ellipsis: true,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => (
        <Tag color={taskStatusColors[val] || 'default'}>
          {taskStatusLabels[val] || val}
        </Tag>
      ),
    },
    {
      title: '负责人',
      dataIndex: 'assignee',
      key: 'assignee',
      width: 100,
      render: (val: string) => val || '-',
    },
    {
      title: '计划开始',
      dataIndex: 'planned_start_date',
      key: 'planned_start_date',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '计划结束',
      dataIndex: 'planned_end_date',
      key: 'planned_end_date',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '进度',
      dataIndex: 'progress_percent',
      key: 'progress_percent',
      width: 120,
      render: (val: number) => (
        <Progress
          percent={val ?? 0}
          size="small"
          strokeColor={val >= 80 ? '#52c41a' : val >= 50 ? '#1677ff' : '#faad14'}
        />
      ),
    },
    {
      title: '操作',
      key: 'actions',
      width: 60,
      render: () => (
        <Button type="link" size="small">编辑</Button>
      ),
    },
  ];

  const milestoneColumns = [
    {
      title: '类型',
      dataIndex: 'milestone_type',
      key: 'milestone_type',
      width: 100,
      render: (val: string) => <Tag color="blue">{milestoneTypeLabels[val] || val}</Tag>,
    },
    {
      title: '里程碑名称',
      dataIndex: 'name',
      key: 'name',
      ellipsis: true,
    },
    {
      title: '计划日期',
      dataIndex: 'planned_date',
      key: 'planned_date',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '实际日期',
      dataIndex: 'actual_date',
      key: 'actual_date',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '是否完成',
      dataIndex: 'is_completed',
      key: 'is_completed',
      width: 90,
      render: (val: boolean) => val ? <Tag color="success">已完成</Tag> : <Tag color="processing">未完成</Tag>,
    },
  ];

  const budgetColumns = [
    {
      title: '类别',
      dataIndex: 'category',
      key: 'category',
      width: 120,
    },
    {
      title: '描述',
      dataIndex: 'description',
      key: 'description',
      ellipsis: true,
      render: (val: string) => val || '-',
    },
    {
      title: '计划金额',
      dataIndex: 'planned_amount',
      key: 'planned_amount',
      width: 120,
      align: 'right' as const,
      render: (val: number) => val != null ? `¥${val.toLocaleString()}` : '-',
    },
    {
      title: '实际金额',
      dataIndex: 'actual_amount',
      key: 'actual_amount',
      width: 120,
      align: 'right' as const,
      render: (val: number) => val != null ? `¥${val.toLocaleString()}` : '-',
    },
    {
      title: '差异',
      dataIndex: 'variance',
      key: 'variance',
      width: 120,
      align: 'right' as const,
      render: (val: number) => {
        if (val == null) return '-';
        const color = val < 0 ? '#ff4d4f' : val > 0 ? '#52c41a' : undefined;
        return <span style={{ color }}>{val < 0 ? '' : '+'}¥{val.toLocaleString()}</span>;
      },
    },
  ];

  // Budget summary
  const totalPlanned = budgets.reduce((s, b) => s + (b.planned_amount ?? 0), 0);
  const totalActual = budgets.reduce((s, b) => s + (b.actual_amount ?? 0), 0);
  const totalVariance = totalActual - totalPlanned;

  const tabItems = [
    {
      key: 'tasks',
      label: '任务',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setTaskModalVisible(true)}>
              添加任务
            </Button>
          </div>
          <Spin spinning={tasksLoading}>
            <Table
              dataSource={taskTree}
              columns={taskColumns}
              rowKey="id"
              pagination={false}
              size="small"
              defaultExpandAllRows
            />
          </Spin>
        </div>
      ),
    },
    {
      key: 'milestones',
      label: '里程碑',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setMilestoneModalVisible(true)}>
              添加里程碑
            </Button>
          </div>
          <Spin spinning={milestonesLoading}>
            <Row gutter={24}>
              <Col xs={24} lg={14}>
                <Table
                  dataSource={milestones}
                  columns={milestoneColumns}
                  rowKey="id"
                  pagination={false}
                  size="small"
                />
              </Col>
              <Col xs={24} lg={10}>
                <Card title="里程碑时间线" size="small" className="[border-radius:8px]!">
                  <Timeline
                    items={milestones.map((m) => ({
                      color: m.is_completed ? 'green' : 'blue',
                      children: (
                        <div>
                          <div className="[font-weight:500]!">{m.name}</div>
                          <div className="text-xs! text-muted!">
                            <Tag color="blue" className="mr-1!">{milestoneTypeLabels[m.milestone_type] || m.milestone_type}</Tag>
                            计划: {m.planned_date || '-'}
                            {m.actual_date && ` | 实际: ${m.actual_date}`}
                          </div>
                        </div>
                      ),
                    }))}
                  />
                  {milestones.length === 0 && (
                    <span className="[color:var(--aikg-text-tertiary)]!">暂无里程碑</span>
                  )}
                </Card>
              </Col>
            </Row>
          </Spin>
        </div>
      ),
    },
    {
      key: 'gate_reviews',
      label: '门径评审',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setGateModalVisible(true)}>
              添加门径评审
            </Button>
          </div>
          <Spin spinning={gateReviewsLoading}>
            <Row gutter={[16, 16]}>
              {gateReviews.map((gr) => (
                <Col xs={24} sm={12} lg={8} key={gr.id}>
                  <Card size="small" className="[border-radius:8px]!">
                    <div className="flex! justify-between! items-center! mb-2!">
                      <span className="[font-weight:500]!">{gr.gate_name}</span>
                      <Tag color={gateDecisionColors[gr.decision] || 'default'}>
                        {gateDecisionLabels[gr.decision] || gr.decision}
                      </Tag>
                    </div>
                    <Descriptions size="small" column={1}>
                      <Descriptions.Item label="评审日期">{gr.review_date || '-'}</Descriptions.Item>
                      <Descriptions.Item label="评审人">{gr.reviewer || '-'}</Descriptions.Item>
                      {gr.comments && (
                        <Descriptions.Item label="备注">{gr.comments}</Descriptions.Item>
                      )}
                    </Descriptions>
                  </Card>
                </Col>
              ))}
              {gateReviews.length === 0 && (
                <Col span={24}>
                  <span className="[color:var(--aikg-text-tertiary)]!">暂无门径评审记录</span>
                </Col>
              )}
            </Row>
          </Spin>
        </div>
      ),
    },
    {
      key: 'budget',
      label: '预算',
      children: (
        <Spin spinning={budgetsLoading}>
          <Row gutter={16} className="mb-4!">
            <Col xs={24} sm={8}>
              <Card size="small" className="[border-radius:8px]!">
                <div className="text-xs! text-muted! mb-1!">计划总预算</div>
                <div className="text-xl! font-bold! [color:var(--aikg-primary)]!">
                  ¥{totalPlanned.toLocaleString()}
                </div>
              </Card>
            </Col>
            <Col xs={24} sm={8}>
              <Card size="small" className="[border-radius:8px]!">
                <div className="text-xs! text-muted! mb-1!">实际支出</div>
                <div className="text-xl! font-bold! [color:#fa8c16]!">
                  ¥{totalActual.toLocaleString()}
                </div>
              </Card>
            </Col>
            <Col xs={24} sm={8}>
              <Card size="small" className="[border-radius:8px]!">
                <div className="text-xs! text-muted! mb-1!">差异</div>
                <div className="text-xl! font-bold!" style={{ color: totalVariance < 0 ? '#ff4d4f' : '#52c41a' }}>
                  {totalVariance < 0 ? '' : '+'}¥{totalVariance.toLocaleString()}
                </div>
              </Card>
            </Col>
          </Row>
          <Table
            dataSource={budgets}
            columns={budgetColumns}
            rowKey="id"
            pagination={false}
            size="small"
          />
        </Spin>
      ),
    },
    {
      key: 'resources',
      label: '资源',
      children: (
        <Card size="small" className="[border-radius:8px]!">
          <span className="[color:var(--aikg-text-tertiary)]!">资源管理功能开发中</span>
        </Card>
      ),
    },
  ];

  if (loading) {
    return (
      <div className="p-10! text-center!">
        <Skeleton active paragraph={{ rows: 7 }} />
      </div>
    );
  }

  return (
    <div className="aikg-page-inner">
      <FrozenRegistryBanner />
      {/* Back button */}
      <Button
        type="link"
        icon={<ArrowLeftOutlined />}
        onClick={() => navigate('/projects')}
        className="p-0! mb-2!"
      >
        返回项目列表
      </Button>

      {/* Header */}
      <Card className="aikg-card mb-6!">
        <div className="flex! justify-between! items-start! flex-wrap! gap-4!">
          <div className="flex! items-center! gap-3!">
            <ProjectOutlined className="[font-size:28px]! [color:var(--aikg-primary)]!" />
            <div>
              <h3 className="m-0!">{project?.name}</h3>
              <Space className="mt-1!">
                <Tag>{project?.project_code}</Tag>
                <Tag color={statusColors[project?.status || '']}>
                  {statusLabels[project?.status || '']}
                </Tag>
                <Tag color={priorityColors[project?.priority || '']}>
                  {priorityLabels[project?.priority || '']}
                </Tag>
                {project?.current_phase && <Tag color="geekblue">{project.current_phase}</Tag>}
              </Space>
            </div>
          </div>
          <div className="[min-width:200px]!">
            <div className="text-xs! text-muted! mb-1!">项目进度</div>
            <Progress
              percent={project?.progress_percent ?? 0}
              strokeColor={project?.progress_percent ?? 0 >= 80 ? '#52c41a' : '#1677ff'}
            />
          </div>
        </div>
        <Descriptions size="small" column={{ xs: 1, sm: 2, md: 4 }} className="mt-4!">
          <Descriptions.Item label="计划开始">{project?.planned_start_date || '-'}</Descriptions.Item>
          <Descriptions.Item label="计划结束">{project?.planned_end_date || '-'}</Descriptions.Item>
          <Descriptions.Item label="实际开始">{project?.actual_start_date || '-'}</Descriptions.Item>
          <Descriptions.Item label="实际结束">{project?.actual_end_date || '-'}</Descriptions.Item>
        </Descriptions>
        {project?.description && (
          <div className="mt-2! text-muted! text-sm!">{project.description}</div>
        )}
      </Card>

      {/* Tabs */}
      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={tabItems}
        size="large"
        className="[background:var(--aikg-surface-card)]! [border-radius:8px]! p-4!"
      />

      {/* Create Task Modal */}
      <Modal
        title="添加任务"
        open={taskModalVisible}
        onCancel={() => setTaskModalVisible(false)}
        onOk={() => taskForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={taskForm} layout="vertical" onFinish={handleCreateTask}>
          <Form.Item name="wbs_code" label="WBS编号" rules={[{ required: true, message: '请输入WBS编号' }]}>
            <Input placeholder="例如：1.1" />
          </Form.Item>
          <Form.Item name="name" label="任务名称" rules={[{ required: true, message: '请输入任务名称' }]}>
            <Input placeholder="请输入任务名称" />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="status" label="状态" initialValue="not_started">
                <Select>
                  {Object.entries(taskStatusLabels).map(([k, v]) => (
                    <Option key={k} value={k}>{v}</Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="assignee" label="负责人">
                <Input placeholder="请输入负责人" />
              </Form.Item>
            </Col>
          </Row>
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
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} placeholder="请输入任务描述" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Create Milestone Modal */}
      <Modal
        title="添加里程碑"
        open={milestoneModalVisible}
        onCancel={() => setMilestoneModalVisible(false)}
        onOk={() => milestoneForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={520}
      >
        <Form form={milestoneForm} layout="vertical" onFinish={handleCreateMilestone}>
          <Form.Item name="milestone_type" label="里程碑类型" rules={[{ required: true, message: '请选择类型' }]}>
            <Select placeholder="选择类型">
              {Object.entries(milestoneTypeLabels).map(([k, v]) => (
                <Option key={k} value={k}>{v}</Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="name" label="里程碑名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input placeholder="请输入里程碑名称" />
          </Form.Item>
          <Form.Item name="planned_date" label="计划日期">
            <DatePicker className="w-full!" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Create Gate Review Modal */}
      <Modal
        title="添加门径评审"
        open={gateModalVisible}
        onCancel={() => setGateModalVisible(false)}
        onOk={() => gateForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={520}
      >
        <Form form={gateForm} layout="vertical" onFinish={handleCreateGateReview}>
          <Form.Item name="gate_name" label="评审名称" rules={[{ required: true, message: '请输入评审名称' }]}>
            <Input placeholder="例如：临床前评审" />
          </Form.Item>
          <Form.Item name="decision" label="决策" rules={[{ required: true, message: '请选择决策' }]}>
            <Select placeholder="选择决策">
              {Object.entries(gateDecisionLabels).map(([k, v]) => (
                <Option key={k} value={k}>{v}</Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="review_date" label="评审日期">
            <DatePicker className="w-full!" />
          </Form.Item>
          <Form.Item name="reviewer" label="评审人">
            <Input placeholder="请输入评审人" />
          </Form.Item>
          <Form.Item name="comments" label="备注">
            <Input.TextArea rows={2} placeholder="请输入备注" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ProjectDetail;
