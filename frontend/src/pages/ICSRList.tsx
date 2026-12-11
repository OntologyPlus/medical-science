import StatusBadge from '../components/StatusBadge';
import { useClinicalTable } from '../hooks/useClinicalTable';
import { useSearchParams } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import { useState, useEffect, useCallback } from 'react';
import { App,
  Table,
  Drawer,
  Modal,
  Steps,
  Form,
  Input,
  Select,
  DatePicker,
  Checkbox,
  Button,
  Tag,
  Descriptions,
  Space,
  Typography,
  Spin,
  Switch,
  AutoComplete,
  Card } from 'antd';
import {
  PlusOutlined,
  SearchOutlined,
  } from '@ant-design/icons';
import * as pvApi from '../api/pharmacovigilance';
import type { ICSRCase, MedDRASearchResult } from '../api/pharmacovigilance';

const { Title, Text } = Typography;

const statusColors: Record<string, string> = {
  new: 'blue',
  processing: 'orange',
  medical_review: 'purple',
  quality_review: 'cyan',
  approved: 'green',
  submitted: 'gold',
  closed: 'default',
};

const statusLabels: Record<string, string> = {
  new: '新建',
  processing: '处理中',
  medical_review: '医学审阅',
  quality_review: '质量审阅',
  approved: '已批准',
  submitted: '已提交',
  closed: '已关闭',
};

const seriousnessColors: Record<string, string> = {
  non_serious: 'blue',
  serious: 'red',
};

const seriousnessLabels: Record<string, string> = {
  non_serious: '非严重',
  serious: '严重',
};

const seriousnessOptions = [
  { value: 'non_serious', label: '非严重' },
  { value: 'serious', label: '严重' },
];

const statusFilterOptions = Object.entries(statusLabels).map(([k, v]) => ({ value: k, label: v }));

const seriousnessFilterOptions = Object.entries(seriousnessLabels).map(([k, v]) => ({ value: k, label: v }));

const causalityOptions = [
  { value: 'certain', label: '肯定有关' },
  { value: 'probable', label: '很可能有关' },
  { value: 'possible', label: '可能有关' },
  { value: 'unlikely', label: '可能无关' },
  { value: 'not_related', label: '无关' },
];

const expectednessOptions = [
  { value: 'expected', label: '预期' },
  { value: 'unexpected', label: '非预期' },
];

const outcomeOptions = [
  { value: 'recovered', label: '恢复' },
  { value: 'recovering', label: '恢复中' },
  { value: 'not_recovered', label: '未恢复' },
  { value: 'fatal', label: '死亡' },
  { value: 'unknown', label: '未知' },
];

const routeOptions = [
  { value: 'oral', label: '口服' },
  { value: 'iv', label: '静脉注射' },
  { value: 'sc', label: '皮下注射' },
  { value: 'im', label: '肌肉注射' },
  { value: 'topical', label: '外用' },
  { value: 'inhalation', label: '吸入' },
  { value: 'other', label: '其他' },
];

const ICSRList: React.FC = () => {
  const { message } = App.useApp();
  const [params] = useSearchParams();
  const caseId = Number(params.get('case'));
  const [cases, setCases] = useState<ICSRCase[]>([]);
  const [loading, setLoading] = useState(true);
  const [filterStatus, setFilterStatus] = useState<string | undefined>();
  const [filterSeriousness, setFilterSeriousness] = useState<string | undefined>();
  const [filterSUSAR, setFilterSUSAR] = useState<boolean | undefined>(params.has('susar') ? true : undefined);
  const [searchText, setSearchText] = useState('');

  const [createModalVisible, setCreateModalVisible] = useState(params.has('create'));
  const [currentStep, setCurrentStep] = useState(0);
  const [createForm] = Form.useForm();

  const [drawerVisible, setDrawerVisible] = useState(false);
  const [selectedCase, setSelectedCase] = useState<ICSRCase | null>(null);
  const [drawerLoading, setDrawerLoading] = useState(false);

  const [meddraOptions, setMeddraOptions] = useState<{ value: string; label: string }[]>([]);

  const loadCases = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, unknown> = {};
      if (filterStatus) params.status = filterStatus;
      if (filterSeriousness) params.seriousness = filterSeriousness;
      if (filterSUSAR !== undefined) params.is_susar = filterSUSAR;
      const data = await pvApi.listICSR(params);
      setCases(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载 ICSR 列表失败');
    } finally {
      setLoading(false);
    }
  }, [filterStatus, filterSeriousness, filterSUSAR, message]);

  useEffect(() => {
    loadCases();
  }, [loadCases]);

  const handleCreate = async () => {
    try {
      const values = await createForm.validateFields();
      await pvApi.createICSR(values);
      message.success('ICSR 创建成功');
      setCreateModalVisible(false);
      createForm.resetFields();
      setCurrentStep(0);
      loadCases();
    } catch {
      message.error('创建 ICSR 失败');
    }
  };

  const handleRowClick = async (record: ICSRCase) => {
    setDrawerVisible(true);
    setDrawerLoading(true);
    try {
      const detail = await pvApi.getICSR(record.id);
      setSelectedCase(detail);
    } catch {
      setSelectedCase(record);
      message.error('加载病例详情失败');
    } finally {
      setDrawerLoading(false);
    }
  };

  useEffect(() => {
    if (!caseId) return;
    let current = true;
    setDrawerVisible(true);
    setDrawerLoading(true);
    void pvApi.getICSR(caseId).then(item => {
      if (current) setSelectedCase(item);
    }).catch(() => {
      if (current) message.error('加载病例详情失败');
    }).finally(() => {
      if (current) setDrawerLoading(false);
    });
    return () => { current = false; };
  }, [caseId, message]);

  const handleMedDRASearch = async (value: string) => {
    if (!value || value.length < 2) {
      setMeddraOptions([]);
      return;
    }
    try {
      const results = await pvApi.searchMedDRA(value, 10);
      setMeddraOptions(
        results.map((r: MedDRASearchResult) => ({
          value: r.pt_name || r.llt_name || '',
          label: `${r.pt_name || r.llt_name || ''}${r.soc_name ? ` (${r.soc_name})` : ''}`,
        })),
      );
    } catch {
      // silently ignore
    }
  };

  const filteredCases = cases.filter((c) => {
    if (searchText && !c.case_number.toLowerCase().includes(searchText.toLowerCase())) return false;
    return true;
  });

  const { tableProps, preferences } = useClinicalTable('icsr', [
    ['case_number', '病例编号'], ['safety_report_id', '安全报告 ID'], ['drug_name', '药物名称'], ['seriousness', '严重性'], ['is_susar', 'SUSAR'], ['causality', '因果关系'], ['clock_status', '报告时钟'], ['status', '状态'], ['report_received_date', '报告接收日期'], ['actions', '操作'],
  ]);

  const columns = [
    {
      title: '病例编号',
      dataIndex: 'case_number',
      key: 'case_number',
      render: (text: string) => <Text strong className="[color:var(--aikg-primary)]!">{text}</Text>,
    },
    {
      title: '安全报告 ID',
      dataIndex: 'safety_report_id',
      key: 'safety_report_id',
      render: (val: string) => <Text type="secondary">{val || '—'}</Text>,
    },
    {
      title: '药物名称',
      dataIndex: 'drug_name',
      key: 'drug_name',
    },
    {
      title: '严重性',
      dataIndex: 'seriousness',
      key: 'seriousness',
      render: (val: string) => (
        <Tag color={seriousnessColors[val] || 'default'}>
          {seriousnessLabels[val] || val}
        </Tag>
      ),
    },
    {
      title: 'SUSAR',
      dataIndex: 'is_susar',
      key: 'is_susar',
      render: (val: boolean) => val ? <Tag color="red">SUSAR</Tag> : <Tag>否</Tag>,
    },
    {
      title: '因果关系',
      dataIndex: 'causality',
      key: 'causality',
      render: (val: string) => val || '—',
    },
    {
      title: '报告时钟',
      dataIndex: 'clock_status',
      key: 'clock_status',
      render: (_: string, row: ICSRCase) => {
        if (!row.clock_type || row.clock_type === 'none') return <Text type="secondary">非加急</Text>;
        const color = row.clock_status === 'overdue' ? 'red' : row.clock_status === 'due_soon' ? 'orange' : 'green';
        const label = row.clock_status === 'overdue' ? '逾期' : row.clock_status === 'due_soon' ? '临期' : '进行中';
        return <Tag color={color}>{row.clock_type === '7day' ? '7 天' : '15 天'} · {label}</Tag>;
      },
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (value: string) => <StatusBadge status={value} />,
    },
    {
      title: '报告接收日期',
      dataIndex: 'report_received_date',
      key: 'report_received_date',
      render: (val: string) => (
        <Text type="secondary" className="text-xs!">{val || '—'}</Text>
      ),
    },
    {
      title: '操作',
      key: 'actions',
      render: (_: unknown, record: ICSRCase) => (
        <Button type="link" size="small" onClick={(e) => { e.stopPropagation(); handleRowClick(record); }}>
          详情
        </Button>
      ),
    },
  ];

  const stepTitles = ['病例信息', '患者信息', '事件信息', '评估信息'];

  return (
    <div className="aikg-page-inner">
      {/* Header */}
      <PageHeader title="ICSR 病例管理" description="管理个例安全报告，跟踪病例评估与处理状态。" eyebrow="药物警戒" actions={<>
<Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => { setCreateModalVisible(true); setCurrentStep(0); }}

        >
          新建 ICSR
        </Button>
        </>} />

      {/* Filters */}
      <div className="flex! gap-3! mb-4! flex-wrap! items-center!">
        <Input
          placeholder="搜索病例编号"
          prefix={<SearchOutlined />}
          className="[width:200px]!"
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
          allowClear
        />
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
          placeholder="严重性筛选"
          className="[width:140px]!"
          value={filterSeriousness}
          onChange={setFilterSeriousness}
          options={seriousnessFilterOptions}
        />
        <Space>
          <Text className="text-sm!">SUSAR:</Text>
          <Switch
            checked={filterSUSAR === true}
            onChange={(checked) => setFilterSUSAR(checked ? true : undefined)}
            checkedChildren="是"
            unCheckedChildren="全部"
          />
        </Space>
      </div>

      {/* Table */}
      <Card className="aikg-card">
        <Spin spinning={loading}>
          {preferences}
          <Table sticky size={tableProps.size} className={tableProps.className}
            dataSource={filteredCases}
            columns={columns.filter(column => tableProps.isVisible(column.key))}
            rowKey="id"
            pagination={{ pageSize: 10, showSizeChanger: true }}
            onRow={(record) => ({
              onClick: () => handleRowClick(record),
              style: { cursor: 'pointer' },
            })}
          />
        </Spin>
      </Card>

      {/* Create Modal */}
      <Modal
        title="新建 ICSR 病例"
        open={createModalVisible}
        onCancel={() => { setCreateModalVisible(false); createForm.resetFields(); setCurrentStep(0); }}
        width={720}
        footer={[
          <Button key="back" onClick={() => setCurrentStep(Math.max(0, currentStep - 1))} disabled={currentStep === 0}>
            上一步
          </Button>,
          <Button key="next" type="primary" onClick={() => {
            createForm.validateFields().then(() => {
              if (currentStep < 3) {
                setCurrentStep(currentStep + 1);
              } else {
                handleCreate();
              }
            }).catch(() => {});
          }}>
            {currentStep === 3 ? '提交' : '下一步'}
          </Button>,
          <Button key="cancel" onClick={() => { setCreateModalVisible(false); createForm.resetFields(); setCurrentStep(0); }}>
            取消
          </Button>,
        ]}
      >
        <Steps current={currentStep} items={stepTitles.map((t) => ({ title: t }))} className="mb-6!" size="small" />

        <Form form={createForm} layout="vertical">
          {/* Step 0: Case Info */}
          <div hidden={currentStep !== 0}>
            <Form.Item name="case_number" label="病例编号" rules={[{ required: true, message: '请输入病例编号' }]}>
              <Input placeholder="例如：CN-2026-00123" />
            </Form.Item>
            <Form.Item name="study_id" label="研究 ID">
              <Input type="number" placeholder="关联的研究 ID" />
            </Form.Item>
            <Form.Item name="seriousness" label="严重性" rules={[{ required: true, message: '请选择严重性' }]}>
              <Select placeholder="选择严重性" options={seriousnessOptions} />
            </Form.Item>
            <Form.Item name="is_susar" label="SUSAR" valuePropName="checked">
              <Checkbox>为 SUSAR 病例</Checkbox>
            </Form.Item>
            <Form.Item name="seriousness_criteria" label="严重性标准">
              <Checkbox.Group
                options={[
                  { label: '导致死亡', value: 'death' },
                  { label: '危及生命', value: 'life_threatening' },
                  { label: '需住院/延长住院', value: 'hospitalization' },
                  { label: '导致残疾', value: 'disabling' },
                  { label: '先天异常', value: 'congenital_anomaly' },
                  { label: '其他重要医学事件', value: 'other_medically_important' },
                ]}
              />
            </Form.Item>
          </div>

          {/* Step 1: Patient Info */}
          <div hidden={currentStep !== 1}>
            <Form.Item name="patient_initials" label="患者首字母">
              <Input placeholder="例如：J.D." />
            </Form.Item>
            <Form.Item name="patient_age" label="患者年龄">
              <Input placeholder="例如：65" />
            </Form.Item>
            <Form.Item name="patient_gender" label="患者性别">
              <Select placeholder="选择性别">
                <Select.Option value="male">男</Select.Option>
                <Select.Option value="female">女</Select.Option>
                <Select.Option value="unknown">未知</Select.Option>
              </Select>
            </Form.Item>
            <Form.Item name="patient_weight" label="患者体重 (kg)">
              <Input type="number" placeholder="例如：70" />
            </Form.Item>
          </div>

          {/* Step 2: Event Info */}
          <div hidden={currentStep !== 2}>
            <Form.Item name="drug_name" label="药物名称" rules={[{ required: true, message: '请输入药物名称' }]}>
              <Input placeholder="例如：Pembrolizumab" />
            </Form.Item>
            <Form.Item name="drug_indication" label="用药适应症">
              <Input placeholder="例如：非小细胞肺癌" />
            </Form.Item>
            <Form.Item name="dosage" label="剂量">
              <Input placeholder="例如：200mg" />
            </Form.Item>
            <Form.Item name="route" label="给药途径">
              <Select placeholder="选择给药途径" options={routeOptions} />
            </Form.Item>
            <Form.Item name="event_term" label="事件术语 (MedDRA)" rules={[{ required: true, message: '请输入事件术语' }]}>
              <AutoComplete
                options={meddraOptions}
                onSearch={handleMedDRASearch}
                placeholder="输入关键词搜索 MedDRA 术语"
              />
            </Form.Item>
            <Form.Item name="event_onset_date" label="事件发生日期">
              <DatePicker className="w-full!" />
            </Form.Item>
          </div>

          {/* Step 3: Assessment */}
          <div hidden={currentStep !== 3}>
            <Form.Item name="causality" label="因果关系评估" rules={[{ required: true, message: '请选择因果关系' }]}>
              <Select placeholder="选择因果关系" options={causalityOptions} />
            </Form.Item>
            <Form.Item name="expectedness" label="预期性" rules={[{ required: true, message: '请选择预期性' }]}>
              <Select placeholder="选择预期性" options={expectednessOptions} />
            </Form.Item>
            <Form.Item name="outcome" label="结局">
              <Select placeholder="选择结局" options={outcomeOptions} />
            </Form.Item>
            <Form.Item name="narrative" label="病例叙述">
              <Input.TextArea rows={4} placeholder="请输入病例叙述..." />
            </Form.Item>
          </div>
        </Form>
      </Modal>

      {/* Detail Drawer */}
      <Drawer
        title={selectedCase ? `ICSR 详情 - ${selectedCase.case_number}` : 'ICSR 详情'}
        open={drawerVisible}
        onClose={() => { setDrawerVisible(false); setSelectedCase(null); }}
        width={640}
      >
        {drawerLoading ? (
          <div className="text-center! p-10!">
            <Spin />
          </div>
        ) : selectedCase ? (
          <div className="flex! flex-col! gap-6!">
            <Descriptions title="病例信息" bordered size="small" column={2}>
              <Descriptions.Item label="病例编号">{selectedCase.case_number}</Descriptions.Item>
              <Descriptions.Item label="安全报告 ID">{selectedCase.safety_report_id || '—'}</Descriptions.Item>
              <Descriptions.Item label="严重性">
                <Tag color={seriousnessColors[selectedCase.seriousness] || 'default'}>
                  {seriousnessLabels[selectedCase.seriousness] || selectedCase.seriousness}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="SUSAR">
                {selectedCase.is_susar ? <Tag color="red">SUSAR</Tag> : <Tag>否</Tag>}
              </Descriptions.Item>
              <Descriptions.Item label="状态">
                <Tag color={statusColors[selectedCase.status] || 'default'}>
                  {statusLabels[selectedCase.status] || selectedCase.status}
                </Tag>
              </Descriptions.Item>
              <Descriptions.Item label="报告接收日期">{selectedCase.report_received_date || '—'}</Descriptions.Item>
              <Descriptions.Item label="报告时钟">
                {selectedCase.clock_type && selectedCase.clock_type !== 'none'
                  ? `${selectedCase.clock_type === '7day' ? '7 天加急' : '15 天加急'}（${selectedCase.clock_status === 'overdue' ? '逾期' : selectedCase.clock_status === 'due_soon' ? '临期' : '进行中'}）`
                  : '非加急'}
              </Descriptions.Item>
            </Descriptions>

            <Descriptions title="患者信息" bordered size="small" column={2}>
              <Descriptions.Item label="患者首字母">{selectedCase.patient_initials || '—'}</Descriptions.Item>
              <Descriptions.Item label="年龄">{selectedCase.patient_age || '—'}</Descriptions.Item>
              <Descriptions.Item label="性别">{selectedCase.patient_gender || '—'}</Descriptions.Item>
            </Descriptions>

            <Descriptions title="药物与事件" bordered size="small" column={2}>
              <Descriptions.Item label="药物名称">{selectedCase.drug_name || '—'}</Descriptions.Item>
              <Descriptions.Item label="适应症">{selectedCase.drug_indication || '—'}</Descriptions.Item>
              <Descriptions.Item label="因果关系">{selectedCase.causality || '—'}</Descriptions.Item>
              <Descriptions.Item label="预期性">{selectedCase.expectedness || '—'}</Descriptions.Item>
              <Descriptions.Item label="结局">{selectedCase.outcome || '—'}</Descriptions.Item>
              <Descriptions.Item label="事件发生日期">{selectedCase.event_onset_date || '—'}</Descriptions.Item>
            </Descriptions>

            {selectedCase.events && selectedCase.events.length > 0 && (
              <div>
                <Title level={5} className="mb-3!">不良事件列表</Title>
                <Table
                  dataSource={selectedCase.events}
                  rowKey="id"
                  size="small"
                  pagination={false}
                  columns={[
                    { title: '事件术语', dataIndex: 'event_term', key: 'event_term' },
                    { title: 'MedDRA PT', dataIndex: 'meddra_pt', key: 'meddra_pt', render: (v: string) => v || '—' },
                    { title: 'SOC', dataIndex: 'meddra_soc', key: 'meddra_soc', render: (v: string) => v || '—' },
                    { title: '因果关系', dataIndex: 'causality', key: 'causality', render: (v: string) => v || '—' },
                    { title: '结局', dataIndex: 'outcome', key: 'outcome', render: (v: string) => v || '—' },
                  ]}
                />
              </div>
            )}

            {selectedCase.narrative && (
              <Descriptions title="病例叙述" bordered size="small" column={1}>
                <Descriptions.Item label="叙述">{selectedCase.narrative}</Descriptions.Item>
              </Descriptions>
            )}
          </div>
        ) : null}
      </Drawer>
    </div>
  );
};

export default ICSRList;
