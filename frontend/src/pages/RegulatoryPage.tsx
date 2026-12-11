import PageHeader from '../components/PageHeader';
import { useState, useEffect, useCallback, useEffectEvent } from 'react';
import type { Dayjs } from 'dayjs';
import { useNavigate } from 'react-router-dom';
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
  Progress,
  Spin,
  Tree,
  Empty } from 'antd';
import {
  PlusOutlined,
  FileProtectOutlined,
  ClockCircleOutlined,
  QuestionCircleOutlined,
  CheckCircleOutlined,
} from '@ant-design/icons';
import * as regulatoryApi from '../api/regulatory';
import type {
  RegulatorySubmission,
  RegulatoryQuestion,
  eCTDModule,
  RegulatoryDashboard,
} from '../api/regulatory';

const { Option } = Select;

interface FileTreeItem {
  key: number;
  title: string;
  children: FileTreeItem[];
  isLeaf: boolean;
  node: regulatoryApi.RegCoreFileNode;
}

interface SubmissionFormValues {
  submission_number: string;
  title: string;
  submission_type?: string;
  authority?: string;
  planned_submission_date?: Dayjs;
  regulatory_lead?: string;
  description?: string;
}

// Submission status colors
const submissionStatusColors: Record<string, string> = {
  preparing: 'blue',
  submitted: 'orange',
  under_review: 'purple',
  approved: 'green',
  rejected: 'red',
};
const submissionStatusLabels: Record<string, string> = {
  preparing: '准备中',
  submitted: '已提交',
  under_review: '审评中',
  approved: '已批准',
  rejected: '已拒绝',
};

// Submission type labels
const submissionTypeLabels: Record<string, string> = {
  nda: '新药上市申请（NDA）',
  NDA: '新药上市申请（NDA）',
  anda: '仿制药申请（ANDA）',
  ANDA: '仿制药申请（ANDA）',
  bla: '生物制品许可（BLA）',
  BLA: '生物制品许可（BLA）',
  ind: '临床试验申请（IND）',
  IND: '临床试验申请（IND）',
  snda: '补充申请（sNDA）',
  sNDA: '补充申请（sNDA）',
  dmfs: '药物主文件',
  DMFs: '药物主文件',
  supplement: '补充申请',
  variation: '变更申请',
  renewal: '再注册',
  other: '其他',
};

const authorityLabels: Record<string, string> = {
  nmpa: '国家药监局药审中心',
  nmpa_cde: '国家药监局药审中心',
  NMPA_CDE: '国家药监局药审中心',
  NMPA: '国家药监局药审中心',
  fda: '美国 FDA',
  us_fda: '美国 FDA',
  US_FDA: '美国 FDA',
  ema: '欧盟 EMA',
  EMA: '欧盟 EMA',
  pmda: '日本 PMDA',
  PMDA: '日本 PMDA',
  tga: '澳大利亚 TGA',
  TGA: '澳大利亚 TGA',
  health_canada: '加拿大卫生部',
  Health_Canada: '加拿大卫生部',
  other: '其他',
};

const questionCategoryLabels: Record<string, string> = {
  clinical: '临床',
  cmc: '药学（CMC）',
  nonclinical: '非临床',
  safety: '安全性',
  regulatory: '法规',
};

const objectTypeLabels: Record<string, string> = {
  file: '文件',
  folder: '文件夹',
  module: '模块',
};

const changeTypeLabels: Record<string, string> = {
  create: '新建',
  new: '新建',
  update: '更新',
  replace: '替换',
  delete: '删除',
};

// Question response status colors
const questionStatusColors: Record<string, string> = {
  open: 'red',
  responded: 'blue',
  resolved: 'green',
  deferred: 'orange',
};
const questionStatusLabels: Record<string, string> = {
  open: '待回复',
  responded: '已回复',
  resolved: '已解决',
  deferred: '延期',
};

// eCTD section status colors
const ectdStatusColors: Record<string, string> = {
  not_started: 'default',
  in_progress: 'blue',
  draft: 'orange',
  under_review: 'purple',
  final: 'green',
};
const ectdStatusLabels: Record<string, string> = {
  not_started: '未开始',
  in_progress: '进行中',
  draft: '草稿',
  under_review: '审核中',
  final: '定稿',
};

const RegulatoryPage: React.FC = () => {
  const { message } = App.useApp();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [dashboard, setDashboard] = useState<RegulatoryDashboard | null>(null);
  const [activeTab, setActiveTab] = useState('dashboard');

  // Submissions
  const [submissions, setSubmissions] = useState<RegulatorySubmission[]>([]);
  const [submissionsLoading, setSubmissionsLoading] = useState(false);
  const [submissionModalVisible, setSubmissionModalVisible] = useState(false);
  const [submissionForm] = Form.useForm();

  // Questions
  const [questions, setQuestions] = useState<RegulatoryQuestion[]>([]);
  const [questionsLoading, setQuestionsLoading] = useState(false);

  // eCTD
  const [ectdModules, setEctdModules] = useState<eCTDModule[]>([]);
  const [ectdLoading, setEctdLoading] = useState(false);

  // File library
  const [fileSubmissionId, setFileSubmissionId] = useState<number | null>(null);
  const [fileTree, setFileTree] = useState<regulatoryApi.RegCoreFileNode[]>([]);
  const [fileTreeLoading, setFileTreeLoading] = useState(false);
  const [, setSelectedFileId] = useState<number | null>(null);
  const [fileVersions, setFileVersions] = useState<regulatoryApi.RegFileVersion[]>([]);

  const loadDashboard = useCallback(async () => {
    try {
      const data = await regulatoryApi.getRegulatoryDashboard();
      setDashboard(data);
    } catch {
      message.error('加载法规仪表盘失败');
    } finally {
      setLoading(false);
    }
  }, [message]);

  const loadSubmissions = useCallback(async () => {
    setSubmissionsLoading(true);
    try {
      const data = await regulatoryApi.listSubmissions();
      const list = Array.isArray(data) ? data : [];
      setSubmissions(list);
      return list;
    } catch {
      message.error('加载注册申报列表失败');
      return [];
    } finally {
      setSubmissionsLoading(false);
    }
  }, [message]);

  const loadQuestions = useCallback(async (currentSubmissions: RegulatorySubmission[]) => {
    setQuestionsLoading(true);
    try {
      // Load questions from all submissions
      const subs = currentSubmissions.length > 0 ? currentSubmissions : await regulatoryApi.listSubmissions();
      const allQuestions: RegulatoryQuestion[] = [];
      for (const sub of (Array.isArray(subs) ? subs : []).slice(0, 20)) {
        try {
          const qs = await regulatoryApi.listQuestions(sub.id);
          if (Array.isArray(qs)) allQuestions.push(...qs);
        } catch {
          // skip failed loads
        }
      }
      setQuestions(allQuestions);
    } catch {
      message.error('加载法规问题列表失败');
    } finally {
      setQuestionsLoading(false);
    }
  }, [message]);

  const loadECTDModules = useCallback(async (currentSubmissions: RegulatorySubmission[]) => {
    setEctdLoading(true);
    try {
      const subs = currentSubmissions.length > 0 ? currentSubmissions : await regulatoryApi.listSubmissions();
      const allModules: eCTDModule[] = [];
      for (const sub of (Array.isArray(subs) ? subs : []).slice(0, 5)) {
        try {
          const modules = await regulatoryApi.listECTDModules(sub.id);
          if (Array.isArray(modules)) allModules.push(...modules);
        } catch {
          // skip failed loads
        }
      }
      setEctdModules(allModules);
    } catch {
      message.error('加载eCTD模块列表失败');
    } finally {
      setEctdLoading(false);
    }
  }, [message]);

  const loadFileTree = useCallback(async (submissionId: number) => {
    setFileTreeLoading(true);
    try {
      const nodes = await regulatoryApi.getFileTree(submissionId);
      setFileTree(Array.isArray(nodes) ? nodes : []);
    } catch {
      message.error('加载文件库失败');
    } finally {
      setFileTreeLoading(false);
    }
  }, [message]);

  const loadFileVersions = async (submissionId: number, fileId: number) => {
    try {
      const versions = await regulatoryApi.listFileVersions(submissionId, fileId);
      setFileVersions(Array.isArray(versions) ? versions : []);
    } catch {
      message.error('加载版本历史失败');
    }
  };

  const buildTreeData = (nodes: regulatoryApi.RegCoreFileNode[]) => {
    const map = new Map<number, FileTreeItem>();
    nodes.forEach((n) => {
      map.set(n.id, {
        key: n.id,
        title: `${n.name}（${objectTypeLabels[n.object_type] || n.object_type}）`,
        children: [],
        isLeaf: n.object_type === 'file',
        node: n,
      });
    });
    const roots: FileTreeItem[] = [];
    nodes.forEach((n) => {
      const item = map.get(n.id)!;
      if (n.parent_id && map.has(n.parent_id)) {
        map.get(n.parent_id)!.children.push(item);
      } else {
        roots.push(item);
      }
    });
    return roots;
  };

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const openFileLibrary = useEffectEvent((list: RegulatorySubmission[]) => {
    const sid = fileSubmissionId || list[0]?.id;
    if (sid) {
      setFileSubmissionId(sid);
      loadFileTree(sid);
    }
  });

  useEffect(() => {
    if (activeTab === 'submissions') loadSubmissions();
    else if (activeTab === 'questions') {
      loadSubmissions().then((list) => loadQuestions(list));
    } else if (activeTab === 'ectd') {
      loadSubmissions().then((list) => loadECTDModules(list));
    } else if (activeTab === 'files') {
      loadSubmissions().then((list) => openFileLibrary(list));
    }
  }, [activeTab, loadSubmissions, loadQuestions, loadECTDModules]);

  const handleCreateSubmission = async (values: SubmissionFormValues) => {
    try {
      await regulatoryApi.createSubmission({
        ...values,
        planned_submission_date: values.planned_submission_date?.format?.('YYYY-MM-DD'),
        status: 'preparing',
      });
      message.success('注册申报创建成功');
      setSubmissionModalVisible(false);
      submissionForm.resetFields();
      loadSubmissions();
    } catch {
      message.error('创建注册申报失败');
    }
  };

  // Submission columns
  const submissionColumns = [
    {
      title: '申报编号',
      dataIndex: 'submission_number',
      key: 'submission_number',
      width: 130,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
    },
    {
      title: '申报类型',
      dataIndex: 'submission_type',
      key: 'submission_type',
      width: 110,
      render: (val: string) => val ? <Tag color="geekblue">{submissionTypeLabels[val] || val}</Tag> : '-',
    },
    {
      title: '监管机构',
      dataIndex: 'authority',
      key: 'authority',
      width: 110,
      render: (val: string) => val ? <Tag color="cyan">{authorityLabels[val] || val}</Tag> : '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => (
        <Tag color={submissionStatusColors[val] || 'default'}>{submissionStatusLabels[val] || val}</Tag>
      ),
    },
    {
      title: '计划提交日期',
      dataIndex: 'planned_submission_date',
      key: 'planned_submission_date',
      width: 130,
      render: (val: string) => val || '-',
    },
    {
      title: '法规负责人',
      dataIndex: 'regulatory_lead',
      key: 'regulatory_lead',
      width: 110,
      render: (val: string) => val || '-',
    },
  ];

  // Question columns
  const questionColumns = [
    {
      title: '问题编号',
      dataIndex: 'question_number',
      key: 'question_number',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '申报信息',
      dataIndex: 'submission_info',
      key: 'submission_info',
      width: 130,
      render: (val: string) => val || '-',
    },
    {
      title: '问题内容',
      dataIndex: 'question_text',
      key: 'question_text',
      width: 200,
      ellipsis: true,
    },
    {
      title: '问题分类',
      dataIndex: 'question_category',
      key: 'question_category',
      width: 100,
      render: (val: string) => val ? <Tag>{questionCategoryLabels[val] || val}</Tag> : '-',
    },
    {
      title: '回复状态',
      dataIndex: 'response_status',
      key: 'response_status',
      width: 90,
      render: (val: string) => (
        <Tag color={questionStatusColors[val] || 'default'}>{questionStatusLabels[val] || val}</Tag>
      ),
    },
    {
      title: '回复截止日期',
      dataIndex: 'response_deadline',
      key: 'response_deadline',
      width: 130,
      render: (val: string) => val || '-',
    },
  ];

  // eCTD columns
  const ectdColumns = [
    {
      title: '章节',
      dataIndex: 'section',
      key: 'section',
      width: 80,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '章节标题',
      dataIndex: 'section_title',
      key: 'section_title',
      ellipsis: true,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => (
        <Tag color={ectdStatusColors[val] || 'default'}>{ectdStatusLabels[val] || val}</Tag>
      ),
    },
    {
      title: '版本',
      dataIndex: 'version',
      key: 'version',
      width: 70,
      render: (val: string) => val || '-',
    },
    {
      title: '完成度',
      dataIndex: 'completeness_percent',
      key: 'completeness_percent',
      width: 160,
      render: (val: number) => <Progress percent={val ?? 0} size="small" />,
    },
    {
      title: '编写人',
      dataIndex: 'author',
      key: 'author',
      width: 100,
      render: (val: string) => val || '-',
    },
  ];

  // Submissions by status bar chart
  const statusData = dashboard?.submissions_by_status ?? {};
  const maxStatusCount = Math.max(...Object.values(statusData), 1);

  // Submissions by authority
  const authorityData = dashboard?.submissions_by_authority ?? {};
  const maxAuthorityCount = Math.max(...Object.values(authorityData), 1);

  const tabItems = [
    {
      key: 'dashboard',
      label: '总览',
      children: (
        <Spin spinning={loading}>
          {/* Stat Cards */}
          <Row gutter={[16, 16]} className="mb-6!">
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="申报总数"
                  value={dashboard?.total_submissions ?? 0}
                  prefix={<FileProtectOutlined />}
                  styles={{ content: { color: 'var(--aikg-primary)', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="审评中"
                  value={dashboard?.under_review ?? 0}
                  prefix={<ClockCircleOutlined />}
                  styles={{ content: { color: '#722ed1', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="待回复问题"
                  value={dashboard?.open_questions ?? 0}
                  prefix={<QuestionCircleOutlined />}
                  styles={{ content: { color: '#ff4d4f', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="临近截止日期"
                  value={dashboard?.upcoming_deadlines ?? 0}
                  prefix={<CheckCircleOutlined />}
                  styles={{ content: { color: '#fa8c16', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
          </Row>

          {/* Charts Row */}
          <Row gutter={[16, 16]}>
            <Col xs={24} lg={12}>
              <Card className="aikg-card h-full!" title="按申报状态">
                <div className="flex! flex-col! [gap:10px]! pt-2!">
                  {Object.entries(statusData).map(([key, count]) => {
                    const percent = Math.round((count / maxStatusCount) * 100);
                    return (
                      <div key={key}>
                        <div className="flex! justify-between! mb-1!">
                          <span className="text-sm!">
                            <Tag color={submissionStatusColors[key] || 'default'} className="[margin-right:6px]!">
                              {submissionStatusLabels[key] || key}
                            </Tag>
                          </span>
                          <span className="text-xs! text-muted!">{count}</span>
                        </div>
                        <div className="[height:24px]! [border-radius:4px]! [background:var(--aikg-border-light,_#f0f0f0)]! overflow-hidden!">
                          <div className="h-full! [border-radius:4px]! [transition:width_0.3s]! flex! items-center! pl-2!" style={{ width: `${percent}%`, background: submissionStatusColors[key] === 'green' ? '#52c41a'
                              : submissionStatusColors[key] === 'blue' ? '#1677ff'
                              : submissionStatusColors[key] === 'orange' ? '#fa8c16'
                              : submissionStatusColors[key] === 'purple' ? '#722ed1'
                              : submissionStatusColors[key] === 'red' ? '#ff4d4f'
                              : '#1677ff', minWidth: count > 0 ? 4 : 0 }}>
                            {percent > 15 && (
                              <span className="[color:#fff]! [font-size:11px]! [font-weight:500]!">{count}</span>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                  {Object.keys(statusData).length === 0 && (
                    <span className="[color:var(--aikg-text-tertiary)]!">暂无数据</span>
                  )}
                </div>
              </Card>
            </Col>
            <Col xs={24} lg={12}>
              <Card className="aikg-card h-full!" title="按监管机构">
                <div className="flex! flex-col! [gap:10px]! pt-2!">
                  {Object.entries(authorityData).map(([key, count]) => {
                    const percent = Math.round((count / maxAuthorityCount) * 100);
                    return (
                      <div key={key}>
                        <div className="flex! justify-between! mb-1!">
                          <span className="text-sm!">
                            <Tag color="cyan" className="[margin-right:6px]!">
                              {authorityLabels[key] || key}
                            </Tag>
                          </span>
                          <span className="text-xs! text-muted!">{count}</span>
                        </div>
                        <div className="[height:24px]! [border-radius:4px]! [background:var(--aikg-border-light,_#f0f0f0)]! overflow-hidden!">
                          <div className="h-full! [border-radius:4px]! [background:#13c2c2]! [transition:width_0.3s]! flex! items-center! pl-2!" style={{ width: `${percent}%`, minWidth: count > 0 ? 4 : 0 }}>
                            {percent > 15 && (
                              <span className="[color:#fff]! [font-size:11px]! [font-weight:500]!">{count}</span>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                  {Object.keys(authorityData).length === 0 && (
                    <span className="[color:var(--aikg-text-tertiary)]!">暂无数据</span>
                  )}
                </div>
              </Card>
            </Col>
          </Row>
        </Spin>
      ),
    },
    {
      key: 'submissions',
      label: '申报项目',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setSubmissionModalVisible(true)}>
              新建申报
            </Button>
          </div>
          <Spin spinning={submissionsLoading}>
            <Table
              dataSource={submissions}
              columns={submissionColumns}
              rowKey="id"
              pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
              size="middle"
            />
          </Spin>
        </div>
      ),
    },
    {
      key: 'questions',
      label: '发补问题',
      children: (
        <Spin spinning={questionsLoading}>
          <Table
            dataSource={questions}
            columns={questionColumns}
            rowKey="id"
            pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
            size="middle"
          />
        </Spin>
      ),
    },
    {
      key: 'files',
      label: '文件库',
      children: (
        <Spin spinning={fileTreeLoading}>
          <div className="mb-4! flex! gap-3!">
            <Select
              className="[width:280px]!"
              placeholder="选择申报项目"
              value={fileSubmissionId ?? undefined}
              onChange={(id) => {
                setFileSubmissionId(id);
                loadFileTree(id);
              }}
              options={submissions.map((s) => ({ value: s.id, label: `${s.submission_number} - ${s.title}` }))}
            />
            {fileSubmissionId && (
              <Button onClick={() => regulatoryApi.migrateEctdModules(fileSubmissionId).then(() => {
                message.success('eCTD 模块已迁移');
                loadFileTree(fileSubmissionId);
              })}>
                迁移 eCTD 模块
              </Button>
            )}
          </div>
          {fileTree.length === 0 ? (
            <Empty description="暂无文件，请先选择申报项目或创建文件夹" />
          ) : (
            <div className="flex! gap-6!">
              <Tree
                treeData={buildTreeData(fileTree)}
                onSelect={(keys, info) => {
                  const fileId = keys[0] as number;
                  const node = info.node?.node;
                  if (node?.object_type === 'file' && fileSubmissionId) {
                    setSelectedFileId(fileId);
                    loadFileVersions(fileSubmissionId, fileId);
                  }
                }}
                defaultExpandAll
                className="flex-1! [min-width:320px]!"
              />
              <Table
                className="[flex:2]!"
                dataSource={fileVersions}
                rowKey="id"
                size="small"
                pagination={false}
                columns={[
                  { title: '版本', dataIndex: 'version_seq', width: 70 },
                  { title: '文件名', dataIndex: 'file_name' },
                  {
                    title: '变更类型',
                    dataIndex: 'change_type',
                    width: 100,
                    render: (val: string) => changeTypeLabels[val] || val,
                  },
                  { title: '内容哈希', dataIndex: 'content_hash', ellipsis: true },
                ]}
                locale={{ emptyText: '选择文件查看版本历史' }}
              />
            </div>
          )}
        </Spin>
      ),
    },
    {
      key: 'ectd',
      label: '电子申报模块',
      children: (
        <Spin spinning={ectdLoading}>
          <Table
            dataSource={ectdModules}
            columns={ectdColumns}
            rowKey="id"
            pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
            size="middle"
          />
        </Spin>
      ),
    },
  ];

  return (
    <div className="aikg-page-inner">
      {/* Header */}
      <PageHeader title="法规申报" description="集中管理申报项目、审评进展与法规资料。" eyebrow="治理与合规" actions={<>
<Button type="primary" onClick={() => navigate('/regulatory/triage')}>三分流工作台</Button>
        </>} />

      {/* Tabs */}
      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={tabItems}
        size="large"
        className="[background:var(--aikg-surface-card)]! [border-radius:8px]! p-4!"
      />

      {/* Create Submission Modal */}
      <Modal
        title="新建申报"
        open={submissionModalVisible}
        onCancel={() => setSubmissionModalVisible(false)}
        onOk={() => submissionForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={600}
      >
        <Form form={submissionForm} layout="vertical" onFinish={handleCreateSubmission}>
          <Form.Item name="submission_number" label="申报编号" rules={[{ required: true, message: '请输入申报编号' }]}>
            <Input placeholder="例如：REG-2024-001" />
          </Form.Item>
          <Form.Item name="title" label="标题" rules={[{ required: true, message: '请输入标题' }]}>
            <Input placeholder="请输入申报标题" />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="submission_type" label="申报类型">
                <Select placeholder="选择申报类型">
                  {Object.entries(submissionTypeLabels).map(([k, v]) => (
                    <Option key={k} value={k}>{v}</Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="authority" label="监管机构">
                <Select placeholder="选择监管机构">
                  {Object.entries(authorityLabels).map(([k, v]) => (
                    <Option key={k} value={k}>{v}</Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="planned_submission_date" label="计划提交日期">
                <DatePicker className="w-full!" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="regulatory_lead" label="法规负责人">
                <Input placeholder="请输入负责人" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={3} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default RegulatoryPage;
