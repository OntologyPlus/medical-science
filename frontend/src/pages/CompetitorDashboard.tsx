import { useQuery } from '@tanstack/react-query';
import ChartPanel from '../components/ChartPanel';
import PageHeader from '../components/PageHeader';
import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { App,
  Button,
  Input,
  Table,
  Tag,
  Card,
  Timeline,
  Modal,
  Form,
  Select,
  Statistic,
  Row,
  Col,
  Typography,
  Skeleton,
  Alert,
  Space } from 'antd';
import {
  SearchOutlined,
  PlusOutlined,
  LineChartOutlined,
  ExperimentOutlined,
  CheckCircleOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons';
import * as competitorApi from '../api/competitor';
import { phaseColors, phaseLabelMap } from '../lib/constants/competitor';

const { Text } = Typography;

const CompetitorDashboard: React.FC = () => {
  const { message } = App.useApp();
  const navigate = useNavigate();
  const [addModalVisible, setAddModalVisible] = useState(false);
  const [searchText, setSearchText] = useState('');
  const [filterTarget, setFilterTarget] = useState<string | undefined>();
  const [filterPhase, setFilterPhase] = useState<string | undefined>();
  const [filterManufacturer, setFilterManufacturer] = useState<string | undefined>();
  const [reportOpen, setReportOpen] = useState(false);
  const [report, setReport] = useState<{
    period?: string;
    new_trials?: Array<{ nct_number?: string; title?: string; phase?: string }>;
    phase_changes?: unknown[];
    regulatory_updates?: unknown[];
  } | null>(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [ctgovCondition, setCtgovCondition] = useState('plaque psoriasis');
  const [ctgovLoading, setCtgovLoading] = useState(false);
  const [compareNcts, setCompareNcts] = useState('');
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareResult, setCompareResult] = useState<competitorApi.TrialCompareResult | null>(null);
  const [form] = Form.useForm();
  const portfolio = useQuery({ queryKey: ['competitor', 'drugs'], queryFn: () => competitorApi.listCompetitorDrugs() });
  const trials = useQuery({ queryKey: ['competitor', 'trials'], queryFn: () => competitorApi.listTrials() });
  const drugs = portfolio.data?.items ?? [];
  const leadDrugs = drugs.slice(0, 3);
  const updates = useQuery({
    queryKey: ['competitor', 'milestones', leadDrugs.map(drug => drug.id)],
    queryFn: async () => (await Promise.all(leadDrugs.map(drug => competitorApi.getDrugMilestones(drug.id).catch(() => []))))
      .flat().sort((a, b) => (b.date || '').localeCompare(a.date || '')).slice(0, 10),
    enabled: leadDrugs.length > 0,
  });
  const milestones = updates.data ?? [];
  const trialTotal = trials.data?.total ?? null;
  const loading = portfolio.isPending;
  const loadData = () => { void portfolio.refetch(); void trials.refetch(); void updates.refetch(); };

  const handleAddDrug = async (values: {
    name: string;
    target: string;
    phase: string;
    manufacturer: string;
    indication: string;
    mechanism?: string;
  }) => {
    try {
      await competitorApi.addCompetitorDrug(values);
      message.success('药物添加成功');
      setAddModalVisible(false);
      form.resetFields();
      loadData();
    } catch {
      message.error('添加药物失败');
    }
  };

  // Get unique targets and manufacturers for filters
  const targets = [...new Set(drugs.map(d => d.target))].filter(Boolean);
  const manufacturers = [...new Set(drugs.map(d => d.manufacturer))].filter(Boolean);

  // Filter drugs
  const filteredDrugs = drugs.filter(d => {
    if (searchText && !d.name.toLowerCase().includes(searchText.toLowerCase()) && !d.target.toLowerCase().includes(searchText.toLowerCase())) {
      return false;
    }
    if (filterTarget && d.target !== filterTarget) return false;
    if (filterPhase && d.phase !== filterPhase) return false;
    if (filterManufacturer && d.manufacturer !== filterManufacturer) return false;
    return true;
  });

  const drugColumns = [
    {
      title: '药物名称',
      dataIndex: 'name',
      key: 'name',
      render: (text: string) => <Text strong className="[color:var(--aikg-text-primary)]!">{text}</Text>,
    },
    {
      title: '靶点',
      dataIndex: 'target',
      key: 'target',
      render: (text: string) => <Tag color="blue">{text}</Tag>,
    },
    {
      title: '研发阶段',
      dataIndex: 'phase',
      key: 'phase',
      render: (text: string) => (
        <Tag color={phaseColors[text] || 'default'}>{phaseLabelMap[text] || text}</Tag>
      ),
    },
    {
      title: '制药公司',
      dataIndex: 'manufacturer',
      key: 'manufacturer',
    },
    {
      title: '临床试验数',
      dataIndex: 'trialCount',
      key: 'trialCount',
      render: () => <Text>—</Text>,
    },
    {
      title: '里程碑数',
      dataIndex: 'milestoneCount',
      key: 'milestoneCount',
      render: () => <Text>—</Text>,
    },
  ];

  return (
    <div className="aikg-page-inner">
      {/* Header */}
      <PageHeader title="竞品调研" description="跟踪药物研发进展，汇总竞争格局与关键情报。" eyebrow="医学业务" actions={<>
<div className="flex! gap-2!">
        <Button
          onClick={async () => {
            setReportLoading(true);
            try {
              const r = await competitorApi.generateMonthlyReport({});
              setReport(r);
              setReportOpen(true);
            } catch {
              message.error('生成月度报告失败');
            } finally {
              setReportLoading(false);
            }
          }}
          loading={reportLoading}
        >
          本月更新报告
        </Button>
        <Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => setAddModalVisible(true)}

        >
          添加药物
        </Button>
        </div>
        </>} />

      <Alert
        type="warning"
        showIcon
        className="mb-4!"
        message="药智网 / 医药魔方 / IQVIA 为虚拟导入"
        description="商业账号未开通。按钮仅写入带【虚拟】前缀的结构演示数据，不能当作真实竞品或销售额。ClinicalTrials.gov 抓取仍走公开接口。"
      />
      <Space className="mb-4!">
        <Button
          onClick={async () => {
            try {
              const r = await competitorApi.importVirtualCommercial('yaozhi') as { created?: number; skipped?: number };
              message.success(`虚拟药智导入：新增 ${r.created}，跳过 ${r.skipped}`);
              loadData();
            } catch {
              message.error('虚拟导入失败');
            }
          }}
        >
          虚拟导入药智网
        </Button>
        <Button
          onClick={async () => {
            try {
              const r = await competitorApi.importVirtualCommercial('mofang') as { created?: number; skipped?: number };
              message.success(`虚拟魔方导入：新增 ${r.created}，跳过 ${r.skipped}`);
              loadData();
            } catch {
              message.error('虚拟导入失败');
            }
          }}
        >
          虚拟导入医药魔方
        </Button>
      </Space>

      <Card className="mb-4!" title="跨试验描述性结果对照">
        <Alert className="mb-3!" type="info" showIcon message="仅并列表展示 ClinicalTrials.gov 结果字段，不做跨试验推断或合并分析。" />
        <Space.Compact className="w-full! mb-3!">
          <Input
            value={compareNcts}
            onChange={(e) => setCompareNcts(e.target.value)}
            placeholder="输入至少两个 NCT，逗号或空格分隔，例如 NCT01234567,NCT07654321"
          />
          <Button
            type="primary"
            loading={compareLoading}
            onClick={async () => {
              const ncts = compareNcts.split(/[\s,;]+/).map((s) => s.trim()).filter(Boolean);
              if (ncts.length < 2) {
                message.warning('请至少输入两个 NCT');
                return;
              }
              setCompareLoading(true);
              try {
                setCompareResult(await competitorApi.compareTrialResults(ncts));
              } catch {
                message.error('对照失败');
                setCompareResult(null);
              } finally {
                setCompareLoading(false);
              }
            }}
          >
            生成对照表
          </Button>
        </Space.Compact>
        {compareResult && (
          <>
            <Alert className="mb-2!" type="success" showIcon message={compareResult.note || '对照完成'} />
            <Table
              size="small"
              pagination={{ pageSize: 8 }}
              scroll={{ x: 'max-content' }}
              rowKey={(row) => `${row.outcome_type}-${row.measure}-${row.time_frame}`}
              dataSource={compareResult.matrix}
              columns={[
                { title: '类型', dataIndex: 'outcome_type', width: 90 },
                { title: '终点', dataIndex: 'measure' },
                { title: '时点', dataIndex: 'time_frame', width: 120 },
                ...compareResult.nct_ids.map((nct) => ({
                  title: nct,
                  key: nct,
                  render: (_: unknown, row: competitorApi.TrialCompareResult['matrix'][number]) => {
                    const cells = row.by_nct[nct];
                    if (!cells?.length) return '—';
                    return cells.map((cell, idx) => (
                      <div key={`${nct}-${idx}`}>
                        {cell.group_title || '组'}：{cell.param_value ?? '—'}
                        {cell.dispersion_value != null ? ` (±${cell.dispersion_value})` : ''}
                        {cell.units ? ` ${cell.units}` : ''}
                      </div>
                    ));
                  },
                })),
              ]}
            />
          </>
        )}
      </Card>

      {/* Quick Stats */}
      <Row gutter={[16, 16]} className="mb-6!">
        <Col span={6}>
          <Card className="[border-radius:12px]!">
            <Statistic
              title="追踪药物总数"
              value={drugs.length}
              prefix={<ExperimentOutlined />}
              styles={{ content: { color: 'var(--aikg-text-primary)' } }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card className="[border-radius:12px]!">
            <Statistic
              title="进行中试验"
              value={trialTotal ?? '—'}
              prefix={<ThunderboltOutlined />}
              styles={{ content: { color: 'var(--aikg-primary)' } }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card className="[border-radius:12px]!">
            <Statistic
              title="近期获批"
              value="—"
              prefix={<CheckCircleOutlined />}
              styles={{ content: { color: 'var(--aikg-success)' } }}
            />
          </Card>
        </Col>
        <Col span={6}>
          <Card className="[border-radius:12px]!">
            <Statistic
              title="本月阶段变化"
              value="—"
              prefix={<LineChartOutlined />}
              styles={{ content: { color: 'var(--aikg-accent)' } }}
            />
          </Card>
        </Col>
      </Row>

      {/* Search Bar */}
      <Card className="[border-radius:12px]! mb-6!">
        <Input
          placeholder="搜索药物名称或靶点..."
          prefix={<SearchOutlined />}
          size="large"
          value={searchText}
          onChange={e => setSearchText(e.target.value)}
          allowClear
        />
        <div className="flex! gap-2! mt-3!">
          <Input
            value={ctgovCondition}
            onChange={(e) => setCtgovCondition(e.target.value)}
            placeholder="ClinicalTrials.gov 疾病检索（英文）"
          />
          <Button
            loading={ctgovLoading}
            onClick={async () => {
              if (!ctgovCondition.trim()) {
                message.warning('请输入疾病或适应症关键词');
                return;
              }
              setCtgovLoading(true);
              try {
                const r = await competitorApi.batchSync({
                  condition: ctgovCondition.trim(),
                  drug_ids: drugs[0]?.id ? [drugs[0].id] : undefined,
                }) as { message?: string };
                message.success(r?.message || '已请求同步');
                loadData();
              } catch {
                message.error('ClinicalTrials.gov 同步失败');
              } finally {
                setCtgovLoading(false);
              }
            }}
          >
            从登记库同步
          </Button>
        </div>
      </Card>

      {/* Filters + Drug Table */}
      <Card
        className="[border-radius:12px]! mb-6!"
        title={
          <div className="flex! gap-3! items-center!">
            <span>药物列表</span>
            <Select
              allowClear
              placeholder="靶点筛选"
              className="[width:140px]!"
              value={filterTarget}
              onChange={setFilterTarget}
              options={targets.map(t => ({ label: t, value: t }))}
              size="small"
            />
            <Select
              allowClear
              placeholder="阶段筛选"
              className="[width:140px]!"
              value={filterPhase}
              onChange={setFilterPhase}
              options={Object.entries(phaseLabelMap).map(([k, v]) => ({ label: v, value: k }))}
              size="small"
            />
            <Select
              allowClear
              placeholder="制药公司"
              className="[width:160px]!"
              value={filterManufacturer}
              onChange={setFilterManufacturer}
              options={manufacturers.map(m => ({ label: m, value: m }))}
              size="small"
            />
          </div>
        }
      >
        <>{loading && <Skeleton active paragraph={{ rows: 5 }} />}
          <Table
            dataSource={filteredDrugs}
            columns={drugColumns}
            rowKey="id"
            pagination={{ pageSize: 10, showSizeChanger: true }}
            onRow={(record) => ({
              onClick: () => navigate(`/competitor/${record.id}`),
              style: { cursor: 'pointer' },
            })}
          />
        </>
      </Card>

      {/* Key Milestones */}
      <Card title="竞品研发阶段" className="mb-4">
        <ChartPanel loading={loading} label="按研发阶段统计的竞品数量" option={drugs.length ? {
          tooltip: { trigger: 'axis' },
          grid: { left: 48, right: 16, top: 16, bottom: 32 },
          xAxis: { type: 'category', data: Array.from(new Set(drugs.map(drug => drug.phase))).map(phase => phaseLabelMap[phase] ?? phase) },
          yAxis: { type: 'value', minInterval: 1 },
          series: [{ name: '竞品数', type: 'bar', data: Array.from(new Set(drugs.map(drug => drug.phase))).map(phase => drugs.filter(drug => drug.phase === phase).length) }],
        } : undefined} />
      </Card>
      <Card className="[border-radius:12px]!" title="关键里程碑">
        {milestones.length === 0 ? (
          <Text type="secondary">暂无数据</Text>
        ) : (
          <Timeline
            items={milestones.map((m, idx) => ({
              color: idx === 0 ? 'blue' : 'gray',
              children: (
                <div>
                  <Text strong>{m.event}</Text>
                  <div className="mt-1!">
                    <Text type="secondary" className="text-xs!">{m.description}</Text>
                    <Tag className="ml-2!">{m.date}</Tag>
                  </div>
                </div>
              ),
            }))}
          />
        )}
      </Card>

      {/* Add Drug Modal */}
      <Modal
        title="添加竞争药物"
        open={addModalVisible}
        onCancel={() => setAddModalVisible(false)}
        onOk={() => form.submit()}
        okText="添加"
        cancelText="取消"
        centered
      >
        <Form form={form} layout="vertical" onFinish={handleAddDrug}>
          <Form.Item
            name="name"
            label="药物名称"
            rules={[{ required: true, message: '请输入药物名称' }]}
          >
            <Input placeholder="例如：Pembrolizumab" />
          </Form.Item>
          <Form.Item
            name="target"
            label="靶点"
            rules={[{ required: true, message: '请输入靶点' }]}
          >
            <Input placeholder="例如：PD-1" />
          </Form.Item>
          <Form.Item
            name="phase"
            label="研发阶段"
            rules={[{ required: true, message: '请选择阶段' }]}
          >
            <Select placeholder="选择阶段">
              <Select.Option value="Preclinical">临床前</Select.Option>
              <Select.Option value="IND">IND</Select.Option>
              <Select.Option value="I">Phase I</Select.Option>
              <Select.Option value="I/II">Phase I/II</Select.Option>
              <Select.Option value="II">Phase II</Select.Option>
              <Select.Option value="II/III">Phase II/III</Select.Option>
              <Select.Option value="III">Phase III</Select.Option>
              <Select.Option value="IV">Phase IV</Select.Option>
              <Select.Option value="Approved">已获批</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item
            name="manufacturer"
            label="制药公司"
            rules={[{ required: true, message: '请输入制药公司' }]}
          >
            <Input placeholder="例如：Merck" />
          </Form.Item>
          <Form.Item
            name="indication"
            label="适应症"
            rules={[{ required: true, message: '请输入适应症' }]}
          >
            <Input placeholder="例如：非小细胞肺癌" />
          </Form.Item>
          <Form.Item name="mechanism" label="作用机制">
            <Input.TextArea rows={2} placeholder="简要描述作用机制..." />
          </Form.Item>
        </Form>
      </Modal>
      <Modal
        title="竞品月度更新"
        open={reportOpen}
        onCancel={() => setReportOpen(false)}
        footer={null}
        width={720}
      >
        {report ? (
          <div>
            <p>统计区间：{report.period}</p>
            <p>新试验 {report.new_trials?.length ?? 0} 条；阶段变化 {report.phase_changes?.length ?? 0} 条；监管更新 {report.regulatory_updates?.length ?? 0} 条。</p>
            <Table
              size="small"
              pagination={false}
              rowKey={(_, i) => String(i)}
              dataSource={report.new_trials || []}
              columns={[
                { title: 'NCT', dataIndex: 'nct_number', key: 'nct' },
                { title: '标题', dataIndex: 'title', key: 'title', ellipsis: true },
                { title: '阶段', dataIndex: 'phase', key: 'phase' },
              ]}
            />
          </div>
        ) : null}
      </Modal>
    </div>
  );
};

export default CompetitorDashboard;
