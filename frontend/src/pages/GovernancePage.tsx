import PageHeader from '../components/PageHeader';
import { useCallback, useEffect, useState } from 'react';
import { App,
  Alert,
  Button,
  Card,
  Descriptions,
  Form,
  Input,
  InputNumber,
  Modal,
  Select,
  Space,
  Table,
  Tabs,
  Tag,
  Typography } from 'antd';
import * as gov from '../api/governance';
import type { Decision, FieldConflict } from '../api/governance';

const { Text } = Typography;

type TemporalFactRow = {
  id: number;
  fact_key: string;
  value: unknown;
  valid_from: string;
  valid_until: string | null;
  recorded_at: string;
};

type GraphSnapshot = {
  node_count: number;
  edge_count: number;
};

const categoryLabels: Record<string, string> = {
  protocol_deviation: '方案偏离判定',
  signal_confirmation: '信号确认',
  medical_review: '医学审核',
  ib_consistency: 'IB 一致性',
  other: '其他',
};

export default function GovernancePage() {
  const { message, modal } = App.useApp();
  const [decisions, setDecisions] = useState<Decision[]>([]);
  const [conflicts, setConflicts] = useState<FieldConflict[]>([]);
  const [facts, setFacts] = useState<TemporalFactRow[]>([]);
  const [graph, setGraph] = useState<GraphSnapshot | null>(null);
  const [prov, setProv] = useState<Record<string, unknown> | null>(null);
  const [similar, setSimilar] = useState<Decision[]>([]);
  const [loading, setLoading] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [form] = Form.useForm();
  const [factForm] = Form.useForm();
  const [domain, setDomain] = useState('meddra_version');
  const [notebookId, setNotebookId] = useState<number | undefined>();

  const listSafe = useCallback(async () => {
    setLoading(true);
    try {
      const [d, c] = await Promise.all([gov.listDecisions(), gov.listConflicts()]);
      setDecisions(d.items);
      setConflicts(c.items);
    } catch {
      message.error('加载治理数据失败');
    } finally {
      setLoading(false);
    }
  }, [message]);

  const loadDecisions = useCallback(() => {
    listSafe();
  }, [listSafe]);

  useEffect(() => {
    listSafe();
  }, [listSafe]);

  const loadFacts = async (nextDomain = domain) => {
    try {
      setFacts(await gov.listTemporalFacts(nextDomain));
    } catch {
      message.error('加载双时态事实失败');
    }
  };

  return (
    <div className="aikg-page-inner">
      <PageHeader title="语义治理" eyebrow="治理与合规" description="追溯结论来源，管理决策记录、多源冲突与事实有效期。" />
      <Tabs
        items={[
          {
            key: 'decisions',
            label: '决策记录',
            children: (
              <Card
                extra={
                  <Space>
                    <Button onClick={() => setCreateOpen(true)} type="primary">记录决策</Button>
                    <Button onClick={loadDecisions}>刷新</Button>
                  </Space>
                }
              >
                <Space className="mb-3!">
                  <Input.Search
                    placeholder="先例检索：描述类似情况"
                    allowClear
                    onSearch={async (q) => {
                      if (!q) {
                        setSimilar([]);
                        return;
                      }
                      try {
                        setSimilar(await gov.similarDecisions(q));
                      } catch {
                        message.error('检索失败');
                      }
                    }}
                    className="[width:360px]!"
                  />
                </Space>
                {similar.length > 0 && (
                  <Alert
                    className="mb-3!"
                    type="info"
                    message="相似先例"
                    description={similar.map((s) => `${s.outcome} · ${s.scenario}`).join('；')}
                  />
                )}
                <Table
                  rowKey="id"
                  loading={loading}
                  dataSource={decisions}
                  pagination={false}
                  columns={[
                    { title: 'ID', dataIndex: 'id', width: 70 },
                    {
                      title: '类别',
                      dataIndex: 'category',
                      width: 140,
                      render: (v: string) => categoryLabels[v] || v,
                    },
                    { title: '情境', dataIndex: 'scenario', ellipsis: true },
                    { title: '结论', dataIndex: 'outcome', width: 140 },
                    {
                      title: '置信度',
                      dataIndex: 'confidence',
                      width: 90,
                      render: (v?: number) => (v == null ? '—' : v.toFixed(2)),
                    },
                    {
                      title: '操作',
                      width: 220,
                      render: (_: unknown, row: Decision) => (
                        <Space>
                          <Button
                            size="small"
                            onClick={async () => {
                              const chain = await gov.decisionChain(row.id, 'upstream');
                              modal.info({
                                title: `决策链 #${row.id}`,
                                width: 640,
                                content: <pre className="whitespace-pre-wrap!">{JSON.stringify(chain, null, 2)}</pre>,
                              });
                            }}
                          >
                            上游
                          </Button>
                          <Button
                            size="small"
                            onClick={async () => {
                              const impact = await gov.decisionImpact(row.id);
                              modal.info({
                                title: `影响面 #${row.id}`,
                                width: 640,
                                content: <pre className="whitespace-pre-wrap!">{JSON.stringify(impact, null, 2)}</pre>,
                              });
                            }}
                          >
                            影响
                          </Button>
                          <Button
                            size="small"
                            onClick={async () => {
                              const bundle = await gov.exportProvenance({ decision_id: row.id });
                              setProv(bundle);
                              modal.info({
                                title: 'PROV-JSON',
                                width: 720,
                                content: <pre className="[max-height:400px]! overflow-auto!">{JSON.stringify(bundle, null, 2)}</pre>,
                              });
                            }}
                          >
                            PROV
                          </Button>
                        </Space>
                      ),
                    },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: 'conflicts',
            label: '多源冲突',
            children: (
              <Card extra={<Button onClick={listSafe}>刷新</Button>}>
                <Table
                  rowKey="id"
                  loading={loading}
                  dataSource={conflicts}
                  pagination={false}
                  columns={[
                    { title: '实体', dataIndex: 'entity_type', width: 130 },
                    { title: '键', dataIndex: 'entity_key', width: 160 },
                    { title: '字段', dataIndex: 'field_name', width: 120 },
                    {
                      title: 'A / B',
                      render: (_: unknown, row: FieldConflict) => (
                        <div>
                          <div>{row.source_a}: {row.value_a}</div>
                          <div>{row.source_b}: {row.value_b}</div>
                        </div>
                      ),
                    },
                    {
                      title: '状态',
                      dataIndex: 'status',
                      width: 100,
                      render: (s: string) => <Tag color={s === 'open' ? 'orange' : 'green'}>{s}</Tag>,
                    },
                    { title: '裁定', dataIndex: 'resolved_value', ellipsis: true },
                    {
                      title: '操作',
                      width: 160,
                      render: (_: unknown, row: FieldConflict) =>
                        row.status === 'open' ? (
                          <Button size="small" onClick={async () => {
                            await gov.resolveConflict(row.id, 'credibility_weighted');
                            message.success('已按源可信度裁定');
                            listSafe();
                          }}>
                            按可信度裁定
                          </Button>
                        ) : (
                          <Text type="secondary">{row.resolved_source}</Text>
                        ),
                    },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: 'temporal',
            label: '双时态',
            children: (
              <Card>
                <Space className="mb-4!" wrap>
                  <Select
                    value={domain}
                    className="[width:200px]!"
                    onChange={(v) => {
                      setDomain(v);
                      loadFacts(v);
                    }}
                    options={[
                      { value: 'meddra_version', label: 'MedDRA 版本' },
                      { value: 'protocol_version', label: '方案版本' },
                      { value: 'lab_reference', label: '实验室正常值' },
                    ]}
                  />
                  <Button onClick={() => loadFacts()}>加载历史</Button>
                </Space>
                <Form
                  form={factForm}
                  layout="inline"
                  className="mb-4!"
                  onFinish={async (values) => {
                    await gov.setTemporalFact({
                      domain,
                      fact_key: values.fact_key,
                      value: values.value,
                      notes: values.notes,
                    });
                    message.success('已写入有效期事实');
                    factForm.resetFields();
                    loadFacts();
                  }}
                >
                  <Form.Item name="fact_key" rules={[{ required: true }]}>
                    <Input placeholder="键，如 study:1 或 ALT:ULN" />
                  </Form.Item>
                  <Form.Item name="value" rules={[{ required: true }]}>
                    <Input placeholder="取值，如 27.1 或 40" />
                  </Form.Item>
                  <Form.Item name="notes">
                    <Input placeholder="备注" />
                  </Form.Item>
                  <Form.Item>
                    <Button type="primary" htmlType="submit">登记</Button>
                  </Form.Item>
                </Form>
                <Table
                  rowKey="id"
                  dataSource={facts}
                  pagination={false}
                  columns={[
                    { title: '键', dataIndex: 'fact_key' },
                    { title: '值', dataIndex: 'value', render: (v) => JSON.stringify(v) },
                    { title: 'valid_from', dataIndex: 'valid_from' },
                    { title: 'valid_until', dataIndex: 'valid_until', render: (v) => v || '开放' },
                    { title: 'recorded_at', dataIndex: 'recorded_at' },
                  ]}
                />
              </Card>
            ),
          },
          {
            key: 'graph',
            label: '图谱快照',
            children: (
              <Card>
                <Space className="mb-4!">
                  <InputNumber
                    min={1}
                    placeholder="笔记本 ID"
                    value={notebookId}
                    onChange={(v) => setNotebookId(v ?? undefined)}
                  />
                  <Button
                    onClick={async () => {
                      if (!notebookId) return;
                      setGraph(await gov.getGraph(notebookId));
                    }}
                  >
                    读取已持久化
                  </Button>
                  <Button
                    type="primary"
                    onClick={async () => {
                      if (!notebookId) return;
                      const r = await gov.analyzeGraph(notebookId);
                      setGraph(r.persisted);
                      message.success(`已分析并落库 ${r.persisted?.node_count ?? 0} 节点`);
                    }}
                  >
                    分析并落库
                  </Button>
                </Space>
                {graph && (
                  <Descriptions bordered size="small" column={2}>
                    <Descriptions.Item label="节点">{graph.node_count}</Descriptions.Item>
                    <Descriptions.Item label="边">{graph.edge_count}</Descriptions.Item>
                  </Descriptions>
                )}
                {prov && (
                  <Alert className="mt-4!" type="info" message="最近一次 PROV 导出已缓存在决策页弹窗中" />
                )}
              </Card>
            ),
          },
        ]}
      />

      <Modal
        title="记录决策"
        open={createOpen}
        onCancel={() => setCreateOpen(false)}
        onOk={() => form.submit()}
        destroyOnClose
      >
        <Form
          form={form}
          layout="vertical"
          onFinish={async (values) => {
            await gov.recordDecision(values);
            message.success('已记录');
            setCreateOpen(false);
            form.resetFields();
            listSafe();
          }}
        >
          <Form.Item name="category" label="类别" rules={[{ required: true }]} initialValue="protocol_deviation">
            <Select
              options={Object.entries(categoryLabels).map(([value, label]) => ({ value, label }))}
            />
          </Form.Item>
          <Form.Item name="scenario" label="情境" rules={[{ required: true }]}>
            <Input.TextArea rows={2} />
          </Form.Item>
          <Form.Item name="reasoning" label="理由">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item name="outcome" label="结论" rules={[{ required: true }]}>
            <Input />
          </Form.Item>
          <Form.Item name="confidence" label="置信度">
            <InputNumber min={0} max={1} step={0.01} className="w-full!" />
          </Form.Item>
          <Form.Item name="study_id" label="研究 ID">
            <InputNumber className="w-full!" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
