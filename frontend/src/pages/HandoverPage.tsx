import PageHeader from '../components/PageHeader';
import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { App,
  Typography,
  Button,
  Card,
  Tag,
  Spin,
  Empty,
  Collapse,
  Space,
  Steps,
  List,
  Tooltip,
  Row,
  Col } from 'antd';
import {
  ArrowLeftOutlined,
  DownloadOutlined,
  QuestionCircleOutlined,
  ThunderboltOutlined,
  WarningOutlined,
  SafetyCertificateOutlined,
  BookOutlined,
  ReloadOutlined,
} from '@ant-design/icons';
import type { HandoverPackage, OnboardingQuestion } from '../api/handover';
import {
  generateHandover,
  listHandovers,
  getHandover,
  downloadHandover,
  getOnboardingQuestions,
  generateSummary,
  assessRisk,
} from '../api/handover';

const { Text, Paragraph } = Typography;

const statusConfig: Record<string, { color: string; label: string }> = {
  draft: { color: 'default', label: '草稿' },
  ready: { color: 'blue', label: '就绪' },
  exported: { color: 'green', label: '已导出' },
};

const riskColorMap: Record<string, string> = {
  high: 'red',
  medium: 'orange',
  low: 'green',
};

const riskLabelMap: Record<string, string> = {
  high: '高风险',
  medium: '中风险',
  low: '低风险',
};

const HandoverPage: React.FC = () => {
  const { message } = App.useApp();
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const notebookId = parseInt(id || '1');

  const [handovers, setHandovers] = useState<HandoverPackage[]>([]);
  const [selectedHandover, setSelectedHandover] = useState<HandoverPackage | null>(null);
  const [questions, setQuestions] = useState<OnboardingQuestion[]>([]);
  const [loadingList, setLoadingList] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [generatingSummary, setGeneratingSummary] = useState(false);
  const [assessingRisk, setAssessingRisk] = useState(false);

  const fetchHandovers = async () => {
    setLoadingList(true);
    try {
      const data = await listHandovers(notebookId);
      setHandovers(data);
    } catch {
      message.error('获取交接包列表失败');
    } finally {
      setLoadingList(false);
    }
  };

  const fetchQuestions = async () => {
    try {
      const data = await getOnboardingQuestions(notebookId);
      setQuestions(data);
    } catch {
      message.error('获取引导问题失败');
    }
  };

  useEffect(() => {
    fetchHandovers();
    fetchQuestions();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [notebookId]);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      await generateHandover(notebookId);
      message.success('交接包生成成功');
      await fetchHandovers();
    } catch {
      message.error('生成交接包失败');
    } finally {
      setGenerating(false);
    }
  };

  const handleSelectHandover = async (handover: HandoverPackage) => {
    setLoadingDetail(true);
    try {
      const detail = await getHandover(notebookId, handover.id);
      setSelectedHandover(detail);
    } catch {
      message.error('获取交接包详情失败');
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleGenerateSummary = async () => {
    if (!selectedHandover) return;
    setGeneratingSummary(true);
    try {
      const updated = await generateSummary(notebookId, selectedHandover.id);
      setSelectedHandover(updated);
      message.success('摘要生成成功');
    } catch {
      message.error('生成摘要失败');
    } finally {
      setGeneratingSummary(false);
    }
  };

  const handleAssessRisk = async () => {
    if (!selectedHandover) return;
    setAssessingRisk(true);
    try {
      const updated = await assessRisk(notebookId, selectedHandover.id);
      setSelectedHandover(updated);
      message.success('风险评估完成');
    } catch {
      message.error('风险评估失败');
    } finally {
      setAssessingRisk(false);
    }
  };

  const handleDownload = () => {
    if (!selectedHandover) return;
    window.open(downloadHandover(notebookId, selectedHandover.id));
  };

  return (
    <div className="aikg-page-shell">
      <div className="aikg-page-inner">
        <PageHeader title="项目交接" eyebrow="知识库" description="汇总研究资料与关键结论，生成可追溯的交接包。" actions={
          <Space>
            <Button
              icon={<ArrowLeftOutlined />}
              onClick={() => navigate(-1)}
            />
            <Button
              type="primary"
              icon={<ThunderboltOutlined />}
              onClick={handleGenerate}
              loading={generating}
            >
              {generating ? '生成中...' : '生成交接包'}
            </Button>
          </Space>        } />

        <Row gutter={[24, 24]}>
          {/* Left: Handover list */}
          <Col xs={24} lg={8}>
            <Spin spinning={loadingList}>
              {handovers.length === 0 ? (
                <Empty description="暂无交接包，点击右上角按钮生成" />
              ) : (
                <div className="flex! flex-col! gap-3!">
                  {handovers.map((h) => {
                    const cfg = statusConfig[h.status] || statusConfig.draft;
                    return (
                      <Card
                        key={h.id}
                        hoverable
                        size="small"
                        onClick={() => handleSelectHandover(h)}
                        style={{
                          borderColor:
                            selectedHandover?.id === h.id ? 'var(--aikg-primary)' : undefined,
                          borderWidth: selectedHandover?.id === h.id ? 2 : 1,
                        }}
                      >
                        <Space direction="vertical" className="w-full!" size={4}>
                          <Text strong ellipsis>
                            {h.title}
                          </Text>
                          <Space size={8}>
                            <Tag color={cfg.color}>{cfg.label}</Tag>
                            {h.risk_level && (
                              <Tag color={riskColorMap[h.risk_level]}>
                                {riskLabelMap[h.risk_level]}
                              </Tag>
                            )}
                          </Space>
                          <Text type="secondary" className="text-xs!">
                            {new Date(h.created_at).toLocaleString('zh-CN')}
                          </Text>
                        </Space>
                      </Card>
                    );
                  })}
                </div>
              )}
            </Spin>
          </Col>

          {/* Right: Detail */}
          <Col xs={24} lg={16}>
            <Spin spinning={loadingDetail}>
              {!selectedHandover ? (
                <Empty description="请从左侧选择一个交接包查看详情" />
              ) : (
                <Space direction="vertical" className="w-full!" size={16}>
                  {/* Summary */}
                  <Card
                    title={
                      <Space>
                        <BookOutlined />
                        项目要点摘要
                      </Space>
                    }
                    extra={
                      <Button
                        icon={<ReloadOutlined />}
                        onClick={handleGenerateSummary}
                        loading={generatingSummary}
                        size="small"
                      >
                        生成摘要
                      </Button>
                    }
                  >
                    {selectedHandover.summary ? (
                      <Paragraph>{selectedHandover.summary}</Paragraph>
                    ) : (
                      <Text type="secondary">
                        暂无摘要，点击"生成摘要"按钮由AI生成
                      </Text>
                    )}
                  </Card>

                  {/* Risk Assessment */}
                  <Card
                    title={
                      <Space>
                        <SafetyCertificateOutlined />
                        风险评估
                      </Space>
                    }
                    extra={
                      <Button
                        icon={<WarningOutlined />}
                        onClick={handleAssessRisk}
                        loading={assessingRisk}
                        size="small"
                      >
                        评估风险
                      </Button>
                    }
                  >
                    {selectedHandover.risk_assessment ? (
                      <>
                        <Space className="mb-4!">
                          <Text strong>风险等级：</Text>
                          <Tag
                            color={
                              riskColorMap[
                                selectedHandover.risk_assessment.level as string
                              ] || 'default'
                            }
                            className="text-base! [padding:2px_12px]!"
                          >
                            {riskLabelMap[
                              selectedHandover.risk_assessment.level as string
                            ] || selectedHandover.risk_assessment.level}
                          </Tag>
                        </Space>
                        {selectedHandover.risk_assessment.factors.length > 0 && (
                          <List
                            size="small"
                            dataSource={selectedHandover.risk_assessment.factors}
                            renderItem={(factor) => (
                              <List.Item>
                                <List.Item.Meta
                                  title={
                                    <Space>
                                      <Text>{factor.name}</Text>
                                      <Tag
                                        color={
                                          riskColorMap[factor.severity as string] ||
                                          'default'
                                        }
                                      >
                                        {factor.severity}
                                      </Tag>
                                    </Space>
                                  }
                                  description={factor.description}
                                />
                              </List.Item>
                            )}
                          />
                        )}
                      </>
                    ) : selectedHandover.risk_level ? (
                      <Space>
                        <Text strong>风险等级：</Text>
                        <Tag
                          color={riskColorMap[selectedHandover.risk_level]}
                          className="text-base! [padding:2px_12px]!"
                        >
                          {riskLabelMap[selectedHandover.risk_level]}
                        </Tag>
                      </Space>
                    ) : (
                      <Text type="secondary">
                        暂无风险评估，点击"评估风险"按钮由AI评估
                      </Text>
                    )}
                  </Card>

                  {/* Onboarding Path */}
                  <Card
                    title={
                      <Space>
                        <BookOutlined />
                        新人上手路径
                      </Space>
                    }
                  >
                    {selectedHandover.onboarding_path &&
                    selectedHandover.onboarding_path.length > 0 ? (
                      <Steps
                        direction="vertical"
                        current={-1}
                        items={selectedHandover.onboarding_path.map((step) => ({
                          title: (
                            <Text strong>
                              步骤 {step.order}：{step.filename}
                            </Text>
                          ),
                          description: (
                            <Text type="secondary">{step.reason}</Text>
                          ),
                        }))}
                      />
                    ) : (
                      <Text type="secondary">
                        暂无上手路径，生成交接包后将自动生成
                      </Text>
                    )}
                  </Card>

                  {/* Onboarding Questions */}
                  <Card
                    title={
                      <Space>
                        <QuestionCircleOutlined />
                        引导问题
                      </Space>
                    }
                  >
                    {questions.length > 0 ? (
                      <Collapse
                        items={questions.map((q) => ({
                          key: q.id.toString(),
                          label: (
                            <Space>
                              <Text strong>{q.question}</Text>
                              <Tag>{q.category}</Tag>
                            </Space>
                          ),
                          children: q.answer ? (
                            <Paragraph>{q.answer}</Paragraph>
                          ) : (
                            <Text type="secondary">暂无回答</Text>
                          ),
                        }))}
                        bordered={false}
                      />
                    ) : (
                      <Empty description="暂无引导问题" />
                    )}
                  </Card>

                  {/* Download */}
                  <Card>
                    <Space>
                      <Button
                        type="primary"
                        icon={<DownloadOutlined />}
                        onClick={handleDownload}
                        size="large"
                      >
                        下载交接包
                      </Button>
                      <Tooltip title="下载包含摘要、风险评估和上手路径的完整交接文档">
                        <Text type="secondary">
                          下载包含摘要、风险评估和上手路径的完整交接文档
                        </Text>
                      </Tooltip>
                    </Space>
                  </Card>
                </Space>
              )}
            </Spin>
          </Col>
        </Row>
      </div>
    </div>
  );
};

export default HandoverPage;
