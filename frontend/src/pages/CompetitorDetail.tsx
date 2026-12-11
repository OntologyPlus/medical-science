import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { App,
  Button,
  Tabs,
  Table,
  Tag,
  Timeline,
  Modal,
  Form,
  Input,
  Select,
  DatePicker,
  Typography,
  Skeleton, Spin,
  Card,
  Descriptions,
  Space,
  Row,
  Col,
  Drawer,
  List,
  Empty,
  Alert } from 'antd';
import ReactECharts from '../lib/charts';
import type { DefaultLabelFormatterCallbackParams, EChartsOption } from 'echarts';
import type { Dayjs } from 'dayjs';
import { useChartTheme } from '../hooks/useChartTheme';
import {
  ArrowLeftOutlined,
  PlusOutlined,
  SyncOutlined,
  ExperimentOutlined,
  CalendarOutlined,
  FileTextOutlined,
  MenuOutlined,
  SearchOutlined,
  DownloadOutlined,
  BarChartOutlined,
} from '@ant-design/icons';
import * as competitorApi from '../api/competitor';
import type { CompetitorDrug, ClinicalTrial, Milestone } from '../api/types';
import { phaseColors, phaseLabelMap, trialStatusColors as statusColors, milestoneEventColors } from '../lib/constants/competitor';
import { useBreakpoint } from '../hooks/useBreakpoint';
import ObjectGraph from '../components/ObjectGraph';
import { apiClient } from '../api/client';

const { Text, Title } = Typography;

type RegulatoryInfo = Awaited<ReturnType<typeof competitorApi.listRegulatoryInfo>>[number];

type CtgOutcome = {
  title?: string;
  measure?: string;
  description?: string;
  timeframe?: string;
  time_frame?: string;
  units?: string;
  denominator?: string | number;
  results?: Array<{
    group_title?: string;
    group_id?: string;
    param_values?: Array<string | number>;
    dispersion_values?: Array<string | number>;
    p_values?: Array<string | number>;
  }> | string;
};

type CtgTrial = {
  nct_id: string;
  brief_title?: string;
  official_title?: string;
  overall_status?: string;
  phase?: string;
  sponsor_name?: string;
  enrollment?: number;
  study_type?: string;
  design_info?: string;
  primary_outcomes?: CtgOutcome[];
};

type CtgTrialResults = {
  primary_outcomes?: CtgOutcome[];
  adverse_events?: { term: string; rate?: string | number }[];
};

type CtgDocument = {
  name?: string;
  type?: string;
  url?: string;
};

type CtgTrialDocuments = {
  documents?: CtgDocument[];
};

type TrialRow = {
  _isCtg?: boolean;
  id?: number;
  nct_id: string;
  title?: string;
  brief_title?: string;
};

type TrialFormValues = {
  nct_id: string;
  title: string;
  phase: string;
  status?: string;
  enrollment?: number;
  start_date?: Dayjs;
};

type MilestoneFormValues = {
  event: string;
  description: string;
  date: Dayjs;
  source?: string;
};

type RegulatoryFormValues = {
  agency: string;
  submission_type: string;
  status: string;
  date?: Dayjs;
  details?: string;
};

const CompetitorDetail: React.FC = () => {
  const { message } = App.useApp();
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { isMobile } = useBreakpoint();
  const { themed } = useChartTheme();
  const [drug, setDrug] = useState<CompetitorDrug | null>(null);
  const [trials, setTrials] = useState<ClinicalTrial[]>([]);
  const [milestones, setMilestones] = useState<Milestone[]>([]);
  const [competitorDrugs, setCompetitorDrugs] = useState<CompetitorDrug[]>([]);
  const [loading, setLoading] = useState(true);
  const [trialModalVisible, setTrialModalVisible] = useState(false);
  const [selectedTrial] = useState<ClinicalTrial | null>(null);
  const [addTrialVisible, setAddTrialVisible] = useState(false);
  const [addMilestoneVisible, setAddMilestoneVisible] = useState(false);
  const [syncVisible, setSyncVisible] = useState(false);
  const [syncNctId, setSyncNctId] = useState('');
  const [syncing, setSyncing] = useState(false);
  const [regulatoryData, setRegulatoryData] = useState<RegulatoryInfo[]>([]);
  const [regulatoryModalVisible, setRegulatoryModalVisible] = useState(false);
  const [drawerVisible, setDrawerVisible] = useState(false);
  const trialForm = Form.useForm()[0];
  const milestoneForm = Form.useForm()[0];
  const regulatoryForm = Form.useForm()[0];

  // CTG deep integration state
  const [ctgSearchLoading, setCtgSearchLoading] = useState(false);
  const [ctgSearchResults, setCtgSearchResults] = useState<CtgTrial[]>([]);
  const [ctgSearchCondition, setCtgSearchCondition] = useState('');
  const [trialDetailLoading, setTrialDetailLoading] = useState(false);
  const [selectedTrialDetail, setSelectedTrialDetail] = useState<CtgTrial | null>(null);
  const [trialResultsVisible, setTrialResultsVisible] = useState(false);
  const [trialResultsData, setTrialResultsData] = useState<CtgTrialResults | null>(null);
  const [trialDocuments, setTrialDocuments] = useState<CtgTrialDocuments | null>(null);

  const loadData = useCallback(async (drugId: number) => {
    try {
      const [drugData, trialsResp, milestonesData, regulatoryInfo] = await Promise.all([
        competitorApi.getCompetitorDrug(drugId),
        competitorApi.listTrials({ drug_id: drugId }),
        competitorApi.getDrugMilestones(drugId),
        competitorApi.listRegulatoryInfo(drugId),
      ]);
      setDrug(drugData);
      setTrials(trialsResp.items || []);
      setMilestones(milestonesData);
      setRegulatoryData(Array.isArray(regulatoryInfo) ? regulatoryInfo : []);

      // Load competitor drugs for same target
      if (drugData?.target) {
        const allDrugs = await competitorApi.listCompetitorDrugs({ target: drugData.target });
        setCompetitorDrugs((allDrugs.items ?? []).filter(d => d.id !== drugId));
        setCtgSearchCondition(drugData.target);
      }
    } catch {
      message.error('加载数据失败');
    } finally {
      setLoading(false);
    }
  }, [message]);

  useEffect(() => {
    if (id) loadData(Number(id));
  }, [id, loadData]);

  // CTG search
  const handleCtgSearch = async () => {
    if (!ctgSearchCondition) { message.warning('请输入搜索条件'); return; }
    setCtgSearchLoading(true);
    try {
      const params: { condition: string; intervention?: string } = { condition: ctgSearchCondition };
      if (drug?.name) params.intervention = drug.name;
      const resp = await apiClient.get('/api/competitor/search-trials', { params });
      setCtgSearchResults(resp.data?.trials || []);
    } catch {
      message.error('ClinicalTrials.gov 搜索失败');
    } finally {
      setCtgSearchLoading(false);
    }
  };

  // Fetch trial detail from CTG
  const handleFetchTrialDetail = async (nctId: string) => {
    setTrialDetailLoading(true);
    try {
      const [detailResp, resultsResp, docsResp] = await Promise.allSettled([
        apiClient.get(`/api/competitor/trial/${nctId}`),
        apiClient.get(`/api/competitor/trial/${nctId}/results`),
        apiClient.get(`/api/competitor/trial/${nctId}/documents`),
      ]);
      if (detailResp.status === 'fulfilled') setSelectedTrialDetail(detailResp.value.data?.trial);
      if (resultsResp.status === 'fulfilled') setTrialResultsData(resultsResp.value.data?.results);
      if (docsResp.status === 'fulfilled') setTrialDocuments(docsResp.value.data?.documents);
      setTrialResultsVisible(true);
    } catch {
      message.error('获取试验详情失败');
    } finally {
      setTrialDetailLoading(false);
    }
  };

  // Save trial to database
  const handleSaveTrial = async (nctId: string) => {
    try {
      await apiClient.post(`/api/competitor/trial/${nctId}/save`);
      message.success('试验已保存到数据库');
      if (id) loadData(Number(id));
    } catch {
      message.error('保存试验失败');
    }
  };

  const handleAddTrial = async (values: TrialFormValues) => {
    try {
      await competitorApi.createTrial({
        ...values,
        start_date: values.start_date ? values.start_date.format('YYYY-MM-DD') : undefined,
        drug_id: id ? Number(id) : undefined,
      });
      message.success('试验添加成功');
      setAddTrialVisible(false);
      trialForm.resetFields();
      if (id) loadData(Number(id));
    } catch {
      message.error('添加试验失败');
    }
  };

  const handleSyncTrial = async () => {
    if (!syncNctId) { message.warning('请输入NCT ID'); return; }
    setSyncing(true);
    try {
      await competitorApi.syncTrialFromClinicalTrials(syncNctId, id ? Number(id) : undefined);
      message.success('同步成功');
      setSyncVisible(false);
      setSyncNctId('');
      if (id) loadData(Number(id));
    } catch {
      message.error('同步失败');
    } finally {
      setSyncing(false);
    }
  };

  const handleAddMilestone = async (values: MilestoneFormValues) => {
    try {
      if (!id) return;
      await competitorApi.addMilestone(Number(id), {
        ...values,
        date: values.date?.format('YYYY-MM-DD'),
      });
      message.success('里程碑添加成功');
      setAddMilestoneVisible(false);
      milestoneForm.resetFields();
      if (id) loadData(Number(id));
    } catch {
      message.error('添加里程碑失败');
    }
  };

  // Trial detail modal content
  const renderTrialDetail = (trial: ClinicalTrial) => (
    <Descriptions column={1} size="small">
      <Descriptions.Item label="NCT ID">{trial.nct_id}</Descriptions.Item>
      <Descriptions.Item label="标题">{trial.title}</Descriptions.Item>
      <Descriptions.Item label="阶段">
        <Tag color={phaseColors[trial.phase] || 'default'}>{phaseLabelMap[trial.phase] || trial.phase}</Tag>
      </Descriptions.Item>
      <Descriptions.Item label="状态">
        <Tag color={statusColors[trial.status] || 'default'}>{trial.status}</Tag>
      </Descriptions.Item>
      <Descriptions.Item label="入组人数">{trial.enrollment}</Descriptions.Item>
      <Descriptions.Item label="申办方">{trial.sponsor}</Descriptions.Item>
      <Descriptions.Item label="开始日期">{trial.start_date || '—'}</Descriptions.Item>
      <Descriptions.Item label="完成日期">{trial.completion_date || '—'}</Descriptions.Item>
      <Descriptions.Item label="适应症">{trial.indications?.join(', ') || '—'}</Descriptions.Item>
      <Descriptions.Item label="设计">{trial.design || '—'}</Descriptions.Item>
      <Descriptions.Item label="结果摘要">{trial.results_summary || '—'}</Descriptions.Item>
    </Descriptions>
  );

  // ECharts timeline visualization
  const milestoneLabels = milestones.map(m => m.event || '');
  const timelineChartOption: EChartsOption = {
    title: { text: '研发时间轴可视化', left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'item', formatter: '{b}: {c}' },
    grid: { left: 120, right: 40, top: 50, bottom: 40 },
    xAxis: { type: 'category', data: milestones.map(m => m.date), axisLabel: { rotate: 30 } },
    yAxis: { type: 'value' },
    series: [{
      type: 'bar',
      data: milestones.map((_, i) => ({ value: i + 1, itemStyle: { color: ['#722ed1', '#1890ff', '#52c41a', '#faad14', '#f5222d'][i % 5] } })),
      label: { show: true, position: 'top' as const, formatter: (params: DefaultLabelFormatterCallbackParams) => milestoneLabels[params.dataIndex] || '' },
    }],
  };

  const handleAddRegulatory = async (values: RegulatoryFormValues) => {
    try {
      if (!id) return;
      await competitorApi.addRegulatoryInfo(Number(id), {
        ...values,
        date: values.date?.format('YYYY-MM-DD'),
      });
      message.success('监管信息添加成功');
      setRegulatoryModalVisible(false);
      regulatoryForm.resetFields();
      if (id) loadData(Number(id));
    } catch {
      message.error('添加监管信息失败');
    }
  };

  const regulatoryColumns = [
    { title: '监管机构', dataIndex: 'agency', key: 'agency', render: (t: string) => <Tag color="blue">{t}</Tag> },
    { title: '提交类型', dataIndex: 'submission_type', key: 'submission_type' },
    {
      title: '状态', dataIndex: 'status', key: 'status',
      render: (t: string) => {
        const color = t === 'Approved' ? 'green' : t === 'Under Review' ? 'orange' : 'default';
        return <Tag color={color}>{t}</Tag>;
      },
    },
    { title: '日期', dataIndex: 'date', key: 'date' },
    { title: '详情', dataIndex: 'details', key: 'details' },
  ];

  if (loading) {
    return (
      <div className="aikg-page-inner flex! justify-center!">
        <Skeleton active paragraph={{ rows: 7 }} />
      </div>
    );
  }

  if (!drug) {
    return (
      <div className="aikg-page-inner">
        <Text>药物未找到</Text>
      </div>
    );
  }

  const tabItems = [
    {
      key: 'trials',
      label: <span><ExperimentOutlined />临床试验</span>,
      children: (
        <div>
          <div className="flex! gap-2! mb-4!">
            <Button icon={<PlusOutlined />} onClick={() => setAddTrialVisible(true)}>添加试验</Button>
            <Button icon={<SyncOutlined />} onClick={() => setSyncVisible(true)}>Sync from CTG</Button>
            <Button type="primary" icon={<SearchOutlined />} onClick={() => handleCtgSearch()} loading={ctgSearchLoading}>
              搜索 ClinicalTrials.gov
            </Button>
          </div>

          {/* CTG Search Results */}
          {ctgSearchResults.length > 0 && (
            <Alert
              message={`CTG 搜索结果: 找到 ${ctgSearchResults.length} 个试验`}
              type="info"
              showIcon
              className="mb-3!"
            />
          )}

          <Table
            dataSource={[...ctgSearchResults.map((t) => ({ ...t, _isCtg: true })), ...trials] as TrialRow[]}
            columns={[
              { title: '来源', key: 'source', width: 60, render: (_, r: TrialRow) => r._isCtg ? <Tag color="orange">CTG</Tag> : <Tag>本地</Tag> },
              { title: 'NCT ID', dataIndex: 'nct_id', key: 'nct_id', render: (t: string) => <Text className="[color:var(--aikg-primary)]!">{t}</Text> },
              { title: '标题', dataIndex: 'brief_title', key: 'brief_title', render: (t: string, r: TrialRow) => t || r.title || '', ellipsis: true },
              {
                title: '阶段', dataIndex: 'phase', key: 'phase',
                render: (t: string) => <Tag color={phaseColors[t] || 'default'}>{phaseLabelMap[t] || t}</Tag>,
              },
              {
                title: '状态', dataIndex: 'overall_status', key: 'overall_status',
                render: (t: string) => <Tag color={statusColors[t] || 'default'}>{t}</Tag>,
              },
              { title: '申办方', dataIndex: 'sponsor_name', key: 'sponsor_name', width: 140 },
              {
                title: '操作', key: 'action', width: 120,
                render: (_: unknown, record: TrialRow) => (
                  <Space>
                    <Button type="link" size="small" onClick={() => handleFetchTrialDetail(record.nct_id)}>详情</Button>
                    {record._isCtg && <Button type="link" size="small" onClick={() => handleSaveTrial(record.nct_id)}><DownloadOutlined /></Button>}
                  </Space>
                ),
              },
            ]}
            rowKey={(r) => r.nct_id || (r.id ?? '')}
            pagination={{ pageSize: 10 }}
          />
        </div>
      ),
    },
    {
      key: 'ctg-deep',
      label: <span><BarChartOutlined />CTG 深度分析</span>,
      children: (
        <div>
          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Card title="试验结果提取" size="small" className="[border-radius:8px]! mb-4!">
                {trialResultsData ? (
                  <div>
                    <Descriptions bordered size="small" column={1}>
                      <Descriptions.Item label="主要终点">
                        {trialResultsData.primary_outcomes?.map((o) => (
                          <div key={o.title}>
                            <Text strong>{o.title}</Text>
                            <div><Text type="secondary">{o.description}</Text></div>
                          </div>
                        )) || '暂无'}
                      </Descriptions.Item>
                      <Descriptions.Item label="不良事件">
                        {trialResultsData.adverse_events ? (
                          <Table
                            dataSource={trialResultsData.adverse_events.slice(0, 10)}
                            columns={[
                              { title: '事件', dataIndex: 'term', key: 'term' },
                              { title: '发生率', dataIndex: 'rate', key: 'rate' },
                            ]}
                            rowKey="term"
                            size="small"
                            pagination={false}
                          />
                        ) : '暂无'}
                      </Descriptions.Item>
                    </Descriptions>
                  </div>
                ) : <Empty description="点击试验详情后查看结果" />}
              </Card>
            </Col>
            <Col xs={24} md={12}>
              <Card title="文档链接" size="small" className="[border-radius:8px]!">
                {trialDocuments?.documents && trialDocuments.documents.length > 0 ? (
                  <List
                    dataSource={trialDocuments.documents}
                    renderItem={(doc: CtgDocument) => (
                      <List.Item>
                        <Text>{doc.name || doc.type}</Text>
                        {doc.url && <Button type="link" size="small" href={doc.url} target="_blank">查看</Button>}
                      </List.Item>
                    )}
                  />
                ) : <Empty description="暂无文档链接" />}
              </Card>
            </Col>
          </Row>
        </div>
      ),
    },
    {
      key: 'timeline',
      label: <span><CalendarOutlined />研发时间轴</span>,
      children: (
        <div>
          <div className="mb-4!">
            <Button icon={<PlusOutlined />} onClick={() => setAddMilestoneVisible(true)}>添加里程碑</Button>
          </div>
          <Row gutter={24}>
            <Col xs={24} md={12}>
              <Timeline
                items={milestones.map(m => ({
                  color: milestoneEventColors[m.event] || 'gray',
                  children: (
                    <div>
                      <Text strong>{m.event}</Text>
                      <div><Text type="secondary">{m.description}</Text></div>
                      <Tag>{m.date}</Tag>
                      {m.source && <Tag color="geekblue">{m.source}</Tag>}
                    </div>
                  ),
                }))}
              />
            </Col>
            <Col xs={24} md={12}>
              {milestones.length > 0 && (
                <ReactECharts option={themed(timelineChartOption)} className="[height:400px]!" />
              )}
            </Col>
          </Row>
        </div>
      ),
    },
    {
      key: 'regulatory',
      label: <span><FileTextOutlined />监管信息</span>,
      children: (
        <div>
          <div className="mb-4!">
            <Button icon={<PlusOutlined />} onClick={() => setRegulatoryModalVisible(true)}>添加监管信息</Button>
          </div>
          <Table
            dataSource={regulatoryData}
            columns={regulatoryColumns}
            rowKey="id"
            pagination={false}
          />
        </div>
      ),
    },
    {
      key: 'relations',
      label: '关系图谱',
      children: <ObjectGraph objectType="drug" objectId={Number(id)} height={450} />,
    },
  ];

  return (
    <div className="aikg-page-inner">
      {/* Back Button */}
      <Button
        icon={<ArrowLeftOutlined />}
        type="text"
        onClick={() => navigate('/competitor')}
        className="mb-4!"
      >
        返回仪表板
      </Button>

      {/* Drug Info Header */}
      <Card className="[border-radius:12px]! mb-6!">
        <div className="flex! justify-between! items-start!">
          <div>
            <Title level={3} className="[margin:0_0_12px_0]!">{drug.name}</Title>
            <Space size="middle" wrap>
              <Tag color="blue" className="text-base! [padding:4px_12px]!">{drug.target}</Tag>
              <Tag color={phaseColors[drug.phase] || 'default'} className="text-base! [padding:4px_12px]!">
                {phaseLabelMap[drug.phase] || drug.phase}
              </Tag>
              <Tag className="text-sm! [padding:4px_12px]!">{drug.manufacturer}</Tag>
            </Space>
          </div>
        </div>
        <Descriptions
          column={{ xs: 1, sm: 2, md: 4 }}
          size="small"
          className="mt-5!"
          items={[
            { label: '适应症', children: drug.indication || '—' },
            { label: '作用机制', children: drug.mechanism || '—' },
            { label: '首次获批', children: drug.first_approval || '—' },
            { label: 'NDA 日期', children: drug.nda_date || '—' },
          ]}
        />
      </Card>

      {/* Main Content + Sidebar */}
      <div className="flex! gap-6!" style={{ flexDirection: isMobile ? 'column' : 'row' }}>
        {/* Main Tabs */}
        <div className="flex-1! min-w-0!">
          <Card className="[border-radius:12px]!">
            <Tabs defaultActiveKey="trials" items={tabItems} />
          </Card>
        </div>

        {/* Right Sidebar: Competitive Analysis */}
        {!isMobile && (
          <div className="[width:300px]! shrink-0!">
            <Card className="[border-radius:12px]!" title={`同靶点竞争药物 (${competitorDrugs.length})`}>
              {competitorDrugs.length === 0 ? (
                <Text type="secondary">暂无同靶点竞争药物</Text>
              ) : (
                <Space direction="vertical" className="w-full!" size="middle">
                  {competitorDrugs.map(cd => (
                    <Card
                      key={cd.id}
                      size="small"
                      hoverable
                      className="[border-radius:8px]!"
                      onClick={() => navigate(`/competitor/${cd.id}`)}
                    >
                      <div className="flex! justify-between! items-center!">
                        <Text strong>{cd.name}</Text>
                        <Tag color={phaseColors[cd.phase] || 'default'} className="[font-size:11px]!">
                          {phaseLabelMap[cd.phase] || cd.phase}
                        </Tag>
                      </div>
                      <div className="mt-1!">
                        <Text type="secondary" className="text-xs!">{cd.manufacturer}</Text>
                      </div>
                    </Card>
                  ))}
                </Space>
              )}
            </Card>
          </div>
        )}
      </div>

      {/* Mobile Drawer for Competitive Analysis */}
      {isMobile && (
        <>
          <Button
            icon={<MenuOutlined />}
            onClick={() => setDrawerVisible(true)}
            className="mt-4! w-full!"
          >
            同靶点竞争药物 ({competitorDrugs.length})
          </Button>
          <Drawer
            title={`同靶点竞争药物 (${competitorDrugs.length})`}
            placement="right"
            onClose={() => setDrawerVisible(false)}
            open={drawerVisible}
            width={300}
          >
            {competitorDrugs.length === 0 ? (
              <Text type="secondary">暂无同靶点竞争药物</Text>
            ) : (
              <Space direction="vertical" className="w-full!" size="middle">
                {competitorDrugs.map(cd => (
                  <Card
                    key={cd.id}
                    size="small"
                    hoverable
                    className="[border-radius:8px]!"
                    onClick={() => { navigate(`/competitor/${cd.id}`); setDrawerVisible(false); }}
                  >
                    <div className="flex! justify-between! items-center!">
                      <Text strong>{cd.name}</Text>
                      <Tag color={phaseColors[cd.phase] || 'default'} className="[font-size:11px]!">
                        {phaseLabelMap[cd.phase] || cd.phase}
                      </Tag>
                    </div>
                    <div className="mt-1!">
                      <Text type="secondary" className="text-xs!">{cd.manufacturer}</Text>
                    </div>
                  </Card>
                ))}
              </Space>
            )}
          </Drawer>
        </>
      )}

      {/* Trial Detail Modal */}
      <Modal
        title="试验详情"
        open={trialModalVisible}
        onCancel={() => setTrialModalVisible(false)}
        footer={null}
        width={700}
        centered
      >
        {selectedTrial && renderTrialDetail(selectedTrial)}
      </Modal>

      {/* CTG Trial Detail Modal */}
      <Modal
        title="CTG 试验详情"
        open={trialResultsVisible}
        onCancel={() => { setTrialResultsVisible(false); setSelectedTrialDetail(null); setTrialResultsData(null); setTrialDocuments(null); }}
        footer={null}
        width={800}
      >
        <Spin spinning={trialDetailLoading}>
          {selectedTrialDetail ? (
            <Descriptions bordered size="small" column={1}>
              <Descriptions.Item label="NCT ID">{selectedTrialDetail.nct_id}</Descriptions.Item>
              <Descriptions.Item label="标题">{selectedTrialDetail.brief_title || selectedTrialDetail.official_title}</Descriptions.Item>
              <Descriptions.Item label="状态">{selectedTrialDetail.overall_status}</Descriptions.Item>
              <Descriptions.Item label="阶段">{selectedTrialDetail.phase}</Descriptions.Item>
              <Descriptions.Item label="申办方">{selectedTrialDetail.sponsor_name}</Descriptions.Item>
              <Descriptions.Item label="入组人数">{selectedTrialDetail.enrollment}</Descriptions.Item>
              <Descriptions.Item label="设计">{selectedTrialDetail.study_type} / {selectedTrialDetail.design_info}</Descriptions.Item>
              <Descriptions.Item label="终点指标">
                {selectedTrialDetail.primary_outcomes?.map((o) => (
                  <div key={o.title}>• {o.title} ({o.timeframe})</div>
                ))}
              </Descriptions.Item>
              {trialResultsData && (
                <Descriptions.Item label="试验结果">
                  {trialResultsData.primary_outcomes?.map((o) => {
                    const label = o.measure || o.title || '终点';
                    const frame = o.time_frame || o.timeframe;
                    return (
                      <div key={`${label}-${frame}`} className="mb-2">
                        <Text strong>{label}</Text>
                        {frame && <div><Text type="secondary">时点: {frame}</Text></div>}
                        {o.units && <div><Text type="secondary">单位: {o.units}</Text></div>}
                        {o.denominator != null && <div><Text type="secondary">分母/分析人群: {String(o.denominator)}</Text></div>}
                        <div><Text type="secondary">{o.description}</Text></div>
                        {Array.isArray(o.results)
                          ? o.results.map((row, idx) => (
                            <div key={`${row.group_title || row.group_id || idx}`}>
                              {row.group_title || row.group_id || '组'}：
                              {(row.param_values || []).join(', ') || '—'}
                              {row.dispersion_values?.length ? ` (±${row.dispersion_values.join(', ')})` : ''}
                              {row.p_values?.length ? `；p=${row.p_values.join(', ')}` : ''}
                            </div>
                          ))
                          : o.results ? <div>结果: {o.results}</div> : null}
                      </div>
                    );
                  })}
                </Descriptions.Item>
              )}
            </Descriptions>
          ) : (
            <Empty description="加载中..." />
          )}
        </Spin>
      </Modal>

      {/* Add Trial Modal */}
      <Modal
        title="添加临床试验"
        open={addTrialVisible}
        onCancel={() => setAddTrialVisible(false)}
        onOk={() => trialForm.submit()}
        okText="添加"
        cancelText="取消"
        centered
      >
        <Form form={trialForm} layout="vertical" onFinish={handleAddTrial}>
          <Form.Item name="nct_id" label="NCT ID" rules={[{ required: true, message: '请输入NCT ID' }]}>
            <Input placeholder="NCTXXXXXXXX" />
          </Form.Item>
          <Form.Item name="title" label="试验标题" rules={[{ required: true, message: '请输入标题' }]}>
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="phase" label="阶段" rules={[{ required: true, message: '请选择阶段' }]}>
            <Select>
              {Object.entries(phaseLabelMap).map(([k, v]) => (
                <Select.Option key={k} value={k}>{v}</Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="status" label="状态">
            <Select>
              {Object.keys(statusColors).map(s => (
                <Select.Option key={s} value={s}>{s}</Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="enrollment" label="入组人数">
            <Input type="number" />
          </Form.Item>
          <Form.Item name="start_date" label="开始日期">
            <DatePicker className="w-full!" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Sync Modal */}
      <Modal
        title="从 ClinicalTrials.gov 同步"
        open={syncVisible}
        onCancel={() => setSyncVisible(false)}
        onOk={handleSyncTrial}
        confirmLoading={syncing}
        okText="同步"
        cancelText="取消"
        centered
      >
        <Input
          placeholder="输入NCT ID (如: NCT01234567)"
          value={syncNctId}
          onChange={e => setSyncNctId(e.target.value)}
          prefix={<SyncOutlined />}
        />
      </Modal>

      {/* Add Milestone Modal */}
      <Modal
        title="添加里程碑"
        open={addMilestoneVisible}
        onCancel={() => setAddMilestoneVisible(false)}
        onOk={() => milestoneForm.submit()}
        okText="添加"
        cancelText="取消"
        centered
      >
        <Form form={milestoneForm} layout="vertical" onFinish={handleAddMilestone}>
          <Form.Item name="event" label="事件" rules={[{ required: true, message: '请输入事件' }]}>
            <Input placeholder="如: IND 获批" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="date" label="日期" rules={[{ required: true, message: '请选择日期' }]}>
            <DatePicker className="w-full!" />
          </Form.Item>
          <Form.Item name="source" label="来源">
            <Input placeholder="如: FDA" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Add Regulatory Info Modal */}
      <Modal
        title="添加监管信息"
        open={regulatoryModalVisible}
        onCancel={() => setRegulatoryModalVisible(false)}
        onOk={() => regulatoryForm.submit()}
        okText="添加"
        cancelText="取消"
        centered
      >
        <Form form={regulatoryForm} layout="vertical" onFinish={handleAddRegulatory}>
          <Form.Item name="agency" label="监管机构" rules={[{ required: true, message: '请输入监管机构' }]}>
            <Input placeholder="如: FDA, EMA, CDE" />
          </Form.Item>
          <Form.Item name="submission_type" label="提交类型" rules={[{ required: true, message: '请输入提交类型' }]}>
            <Input placeholder="如: NDA, MAA, BLA" />
          </Form.Item>
          <Form.Item name="status" label="状态" rules={[{ required: true, message: '请选择状态' }]}>
            <Select>
              <Select.Option value="Approved">Approved</Select.Option>
              <Select.Option value="Under Review">Under Review</Select.Option>
              <Select.Option value="Pending">Pending</Select.Option>
              <Select.Option value="Rejected">Rejected</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="date" label="日期">
            <DatePicker className="w-full!" />
          </Form.Item>
          <Form.Item name="details" label="详情">
            <Input placeholder="补充说明" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default CompetitorDetail;
