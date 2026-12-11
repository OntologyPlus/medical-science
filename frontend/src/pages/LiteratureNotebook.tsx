import { useQuery } from '@tanstack/react-query';
import { getList as getNotebooks } from '../api/notebook';
import React, { useState, useEffect, useCallback } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import { App,
  Card,
  Row,
  Col,
  Button,
  Input,
  Select,
  Tag,
  Typography,
  Spin, Skeleton,
  Empty,
  Modal,
  Form,
  Collapse,
  Space,
  Table,
  Tooltip,
  Upload } from 'antd';
import {
  ArrowLeftOutlined,
  BookOutlined,
  UploadOutlined,
  SearchOutlined,
  ExperimentOutlined,
  BarChartOutlined,
  DeleteOutlined,
  PlusOutlined,
  ReloadOutlined,
  FileTextOutlined,
} from '@ant-design/icons';
import type { ColumnsType } from 'antd/es/table';
import * as literatureApi from '../api/literature';
import type { Literature, LiteratureAnnotation, LiteratureSearchResult } from '../api/literature';
import WorkbenchPanels, { type WorkbenchPane } from '../components/WorkbenchPanels';
import PdfPreview from '../components/PdfPreview';
import EmptyState from '../components/EmptyState';
import { useBreakpoint } from '../hooks/useBreakpoint';

const { Title, Text, Paragraph } = Typography;

const diseaseAreaColors: Record<string, string> = {
  肿瘤: 'red',
  心血管: 'blue',
  神经: 'purple',
  内分泌: 'orange',
  免疫: 'green',
  感染: 'gold',
  default: 'geekblue',
};

const picoTagColors: Record<string, string> = {
  population: 'blue',
  intervention: 'green',
  comparison: 'orange',
  outcome: 'red',
  study_design: 'purple',
};

const picoLabels: Record<string, string> = {
  population: 'P - 研究人群',
  intervention: 'I - 干预措施',
  comparison: 'C - 对照组',
  outcome: 'O - 结局指标',
  study_design: '研究设计',
};

const LiteratureNotebook: React.FC = () => {
  const { message, modal } = App.useApp();
  const [params, setParams] = useSearchParams();
  const literatureId = Number(params.get('literature'));
  const [pane, setPane] = useState<WorkbenchPane>(literatureId ? 'main' : 'sources');
  const [previewPage, setPreviewPage] = useState(1);
  const navigate = useNavigate();
  const { data: notebooks = [], isPending: notebooksLoading } = useQuery({ queryKey: ['notebooks'], queryFn: getNotebooks });
  const notebookId = Number(params.get('notebook')) || notebooks[0]?.id || 0;
  const { isMobile } = useBreakpoint();

  // 文献列表状态
  const [literatures, setLiteratures] = useState<Literature[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [diseaseAreaFilter, setDiseaseAreaFilter] = useState<string | undefined>(undefined);
  const [diseaseAreaOptions, setDiseaseAreaOptions] = useState<string[]>([]);

  // 文献详情状态
  const [selectedLiterature, setSelectedLiterature] = useState<Literature | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [annotations, setAnnotations] = useState<LiteratureAnnotation[]>([]);
  const [annotationsLoading, setAnnotationsLoading] = useState(false);
  const [picoGenerating, setPicoGenerating] = useState(false);

  // 搜索结果状态
  const [searchResults, setSearchResults] = useState<LiteratureSearchResult[]>([]);
  const [searching, setSearching] = useState(false);

  // 上传弹窗
  const [uploadModalVisible, setUploadModalVisible] = useState(false);
  const [uploadForm] = Form.useForm();
  const [uploading, setUploading] = useState(false);

  // 标注弹窗
  const [annotationModalVisible, setAnnotationModalVisible] = useState(false);
  const [annotationForm] = Form.useForm();

  // 对比模式
  const [comparisonIds, setComparisonIds] = useState<number[]>([]);

  // 加载文献列表
  const loadLiteratures = useCallback(async () => {
    if (!notebookId) return;
    setLoading(true);
    try {
      const data = await literatureApi.listLiterature(notebookId, {
        disease_area: diseaseAreaFilter,
        page: 1,
        page_size: 50,
      });
      const list = Array.isArray(data) ? data : data.items ?? [];
      setLiteratures(list);
      // 提取疾病领域选项
      const areas = Array.from(new Set(list.map((l: Literature) => l.disease_area).filter(Boolean) as string[]));
      setDiseaseAreaOptions(areas);
    } catch {
      message.error('加载文献列表失败');
    } finally {
      setLoading(false);
    }
  }, [notebookId, diseaseAreaFilter, message]);

  useEffect(() => {
    loadLiteratures();
  }, [loadLiteratures]);

  useEffect(() => {
    if (!literatureId) return;
    let current = true;
    setDetailLoading(true);
    setAnnotationsLoading(true);
    void literatureApi.getLiterature(notebookId, literatureId).then(detail => {
      if (current) setSelectedLiterature(detail);
    }).catch(() => {
      if (current) void message.error('加载文献详情失败');
    }).finally(() => {
      if (current) setDetailLoading(false);
    });
    void literatureApi.listAnnotations(notebookId, literatureId).then(items => {
      if (current) setAnnotations(items);
    }).catch(() => {
      if (current) setAnnotations([]);
    }).finally(() => {
      if (current) setAnnotationsLoading(false);
    });
    return () => { current = false; };
  }, [notebookId, literatureId, message]);

  const handleSelectLiterature = (lit: Literature) => {
    setSelectedLiterature(lit);
    setPreviewPage(1);
    setPane('main');
    setParams({ notebook: String(notebookId), literature: String(lit.id) }, { replace: true });
  };

  // 上传文献
  const handleUpload = async (values: { file: File; disease_area?: string }) => {
    setUploading(true);
    try {
      await literatureApi.uploadLiterature(notebookId, values.file, values.disease_area);
      message.success('文献上传成功');
      setUploadModalVisible(false);
      uploadForm.resetFields();
      loadLiteratures();
    } catch {
      message.error('文献上传失败');
    } finally {
      setUploading(false);
    }
  };

  // 删除文献
  const handleDelete = (lit: Literature, e: React.MouseEvent) => {
    e.stopPropagation();
    modal.confirm({
      title: '确认删除',
      content: `确定要删除文献「${lit.title}」吗？删除后将无法恢复。`,
      onOk: async () => {
        try {
          await literatureApi.deleteLiterature(notebookId, lit.id);
          message.success('文献已删除');
          if (selectedLiterature?.id === lit.id) {
            setSelectedLiterature(null);
        setParams({ notebook: String(notebookId) });
            setAnnotations([]);
          }
          setComparisonIds(prev => prev.filter(i => i !== lit.id));
          loadLiteratures();
        } catch {
          message.error('删除文献失败');
        }
      },
    });
  };

  // 生成PICO
  const handleGeneratePICO = async () => {
    if (!selectedLiterature) return;
    setPicoGenerating(true);
    try {
      const updated = await literatureApi.generatePICO(notebookId, selectedLiterature.id);
      setSelectedLiterature(updated);
      message.success('PICO生成成功');
    } catch {
      message.error('PICO生成失败');
    } finally {
      setPicoGenerating(false);
    }
  };

  // 添加标注
  const handleAddAnnotation = async (values: { page_number?: number; highlighted_text?: string; note?: string; color?: string }) => {
    if (!selectedLiterature) return;
    try {
      await literatureApi.addAnnotation(notebookId, selectedLiterature.id, values);
      message.success('标注添加成功');
      setAnnotationModalVisible(false);
      annotationForm.resetFields();
      const anns = await literatureApi.listAnnotations(notebookId, selectedLiterature.id);
      setAnnotations(anns);
    } catch {
      message.error('添加标注失败');
    }
  };

  // 删除标注
  const handleDeleteAnnotation = async (annotationId: number) => {
    if (!selectedLiterature) return;
    try {
      await literatureApi.deleteAnnotation(notebookId, selectedLiterature.id, annotationId);
      message.success('标注已删除');
      const anns = await literatureApi.listAnnotations(notebookId, selectedLiterature.id);
      setAnnotations(anns);
    } catch {
      message.error('删除标注失败');
    }
  };

  // 搜索文献
  const handleSearch = async () => {
    if (!searchQuery.trim()) {
      setSearchResults([]);
      loadLiteratures();
      return;
    }
    setSearching(true);
    try {
      const results = await literatureApi.searchLiterature(notebookId, searchQuery.trim());
      setSearchResults(results);
    } catch {
      message.error('搜索失败');
    } finally {
      setSearching(false);
    }
  };

  // 切换对比选择
  const toggleComparison = (litId: number) => {
    setComparisonIds(prev =>
      prev.includes(litId) ? prev.filter(i => i !== litId) : [...prev, litId]
    );
  };

  // 对比表格数据
  const comparisonData = literatures.filter(l => comparisonIds.includes(l.id));

  // 对比表格列
  const comparisonColumns: ColumnsType<Literature> = [
    {
      title: '文献',
      dataIndex: 'title',
      key: 'title',
      render: (text: string, record: Literature) => (
        <div>
          <Text strong>{text}</Text>
          <br />
          <Text type="secondary" className="text-xs!">
            {record.authors?.join(', ')} | {record.journal} ({record.publication_year})
          </Text>
        </div>
      ),
    },
    {
      title: '研究人群 (P)',
      key: 'population',
      render: (_: unknown, record: Literature) => (
        <Text>{record.pico?.population || '-'}</Text>
      ),
    },
    {
      title: '干预措施 (I)',
      key: 'intervention',
      render: (_: unknown, record: Literature) => (
        <Text>{record.pico?.intervention || '-'}</Text>
      ),
    },
    {
      title: '对照组 (C)',
      key: 'comparison',
      render: (_: unknown, record: Literature) => (
        <Text>{record.pico?.comparison || '-'}</Text>
      ),
    },
    {
      title: '结局指标 (O)',
      key: 'outcome',
      render: (_: unknown, record: Literature) => (
        <Text>{record.pico?.outcome || '-'}</Text>
      ),
    },
  ];

  // PICO Collapse items
  const getPicoItems = (pico: Literature['pico']) => {
    if (!pico) return [];
    return Object.entries(pico)
      .filter(([, value]) => value)
      .map(([key, value]) => ({
        key,
        label: <Tag color={picoTagColors[key] || 'default'}>{picoLabels[key] || key}</Tag>,
        children: <Paragraph>{value}</Paragraph>,
      }));
  };

  if (notebooksLoading && !notebookId) return <div className="aikg-page-inner"><Skeleton active paragraph={{ rows: 7 }} /></div>;
  if (!notebookId) return <div className="aikg-page-inner"><EmptyState description="当前没有可访问的文献知识库" /></div>;
  return (
    <div className="aikg-page-inner h-full! flex! flex-col!">
      {/* Header */}
      <div className="flex! justify-between! items-center! mb-4! shrink-0! flex-wrap! gap-2!">
        <Space>
          <Button type="text" icon={<ArrowLeftOutlined />} onClick={() => navigate('/')} />
          <Title level={3} className="m-0!">
            <BookOutlined /> 医学文献库
          </Title>
        </Space>
        <Space wrap>
          <Select aria-label="文献知识库" value={notebookId} className="min-w-36"
            options={notebooks.map(book => ({ value: book.id, label: book.name }))}
            onChange={value => {
              setSelectedLiterature(null);
              setComparisonIds([]);
              setSearchResults([]);
              setDiseaseAreaFilter(undefined);
              setPane('sources');
              setParams({ notebook: String(value) });
            }} />
          <Input.Search
            placeholder="搜索文献..."
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            onSearch={handleSearch}
            style={{ width: isMobile ? '100%' : 240 }}
            enterButton={<SearchOutlined />}
            loading={searching}
            allowClear
            onClear={() => {
              setSearchResults([]);
              loadLiteratures();
            }}
          />
          {!isMobile && (
            <Select
              placeholder="疾病领域筛选"
              allowClear
              className="[width:160px]!"
              value={diseaseAreaFilter}
              onChange={val => setDiseaseAreaFilter(val || undefined)}
            >
              {diseaseAreaOptions.map(area => (
                <Select.Option key={area} value={area}>{area}</Select.Option>
              ))}
            </Select>
          )}
          <Button
            type="primary"
            icon={<UploadOutlined />}
            onClick={() => setUploadModalVisible(true)}
          >
            {isMobile ? undefined : '上传文献'}
          </Button>
          <Button icon={<ReloadOutlined />} onClick={loadLiteratures}>
            {isMobile ? undefined : '刷新'}
          </Button>
        </Space>
      </div>

      <WorkbenchPanels id="literature" active={pane} onChange={setPane}
        labels={{ sources: '文献列表', main: '文献详情', inspector: '原文与标注' }}
        sources={<section className="p-2"><Spin spinning={loading || searching}>
              {searchResults.length > 0 ? (
                <Space direction="vertical" className="w-full!" size="middle">
                  <Text type="secondary">搜索结果（{searchResults.length}条）</Text>
                  {searchResults.map(result => (
                    <Card
                      key={result.literature.id}
                      hoverable
                      size="small"
                      onClick={() => handleSelectLiterature(result.literature)}
                      style={{
                        borderColor: selectedLiterature?.id === result.literature.id ? 'var(--aikg-primary)' : undefined,
                      }}
                    >
                      <Card.Meta
                        title={
                          <Space>
                            <Text strong ellipsis className="[max-width:280px]!">{result.literature.title}</Text>
                            {result.literature.pico && <Tag color="green" className="ml-1!">PICO</Tag>}
                          </Space>
                        }
                        description={
                          <div>
                            <Text type="secondary" className="text-xs!">
                              {result.literature.authors?.join(', ')}
                            </Text>
                            <div className="mt-1!">
                              {result.literature.journal && (
                                <Tag color="geekblue" className="[font-size:11px]!">{result.literature.journal}</Tag>
                              )}
                              {result.literature.publication_year && (
                                <Tag className="[font-size:11px]!">{result.literature.publication_year}</Tag>
                              )}
                              {result.literature.disease_area && (
                                <Tag color={diseaseAreaColors[result.literature.disease_area] || diseaseAreaColors.default} className="[font-size:11px]!">
                                  {result.literature.disease_area}
                                </Tag>
                              )}
                            </div>
                            {result.matched_text && (
                              <Paragraph
                                type="secondary"
                                ellipsis={{ rows: 2 }}
                                className="text-xs! mt-1! mb-0!"
                              >
                                {result.matched_text}
                              </Paragraph>
                            )}
                          </div>
                        }
                      />
                    </Card>
                  ))}
                </Space>
              ) : literatures.length === 0 ? (
                <Empty description="暂无文献，点击上传按钮添加" />
              ) : (
                <Space direction="vertical" className="w-full!" size="middle">
                  {literatures.map(lit => (
                    <Card
                      key={lit.id}
                      hoverable
                      size="small"
                      onClick={() => handleSelectLiterature(lit)}
                      style={{
                        borderColor: selectedLiterature?.id === lit.id ? 'var(--aikg-primary)' : undefined,
                      }}
                      extra={
                        <Space>
                          <Tooltip title={comparisonIds.includes(lit.id) ? '取消对比' : '加入对比'}>
                            <Button
                              type={comparisonIds.includes(lit.id) ? 'primary' : 'text'}
                              size="small"
                              icon={<BarChartOutlined />}
                              onClick={(e) => {
                                e.stopPropagation();
                                toggleComparison(lit.id);
                              }}
                            />
                          </Tooltip>
                          <Button
                            type="text"
                            danger
                            size="small"
                            icon={<DeleteOutlined />}
                            onClick={(e) => handleDelete(lit, e)}
                          />
                        </Space>
                      }
                    >
                      <Card.Meta
                        title={
                          <Space>
                            <Text strong ellipsis className="[max-width:260px]!">{lit.title}</Text>
                            {lit.pico ? (
                              <Tag color="green" className="ml-1!">PICO</Tag>
                            ) : (
                              <Tag className="ml-1!">未生成</Tag>
                            )}
                          </Space>
                        }
                        description={
                          <div>
                            <Text type="secondary" className="text-xs!">
                              {lit.authors?.join(', ')}
                            </Text>
                            <div className="mt-1!">
                              {lit.journal && (
                                <Tag color="geekblue" className="[font-size:11px]!">{lit.journal}</Tag>
                              )}
                              {lit.publication_year && (
                                <Tag className="[font-size:11px]!">{lit.publication_year}</Tag>
                              )}
                              {lit.disease_area && (
                                <Tag color={diseaseAreaColors[lit.disease_area] || diseaseAreaColors.default} className="[font-size:11px]!">
                                  {lit.disease_area}
                                </Tag>
                              )}
                            </div>
                            <Text type="secondary" className="[font-size:11px]! mt-1! block!">
                              {new Date(lit.created_at).toLocaleDateString('zh-CN')}
                            </Text>
                          </div>
                        }
                      />
                    </Card>
                  ))}
                </Space>
              )}
            </Spin></section>}
        main={<section className="p-2">{comparisonIds.length >= 2 ? (
              <Card
                title={
                  <Space>
                    <BarChartOutlined />
                    跨文献PICO对比（{comparisonIds.length}篇）
                  </Space>
                }
                extra={
                  <Button size="small" onClick={() => setComparisonIds([])}>
                    退出对比
                  </Button>
                }
              >
                <Table
                  columns={comparisonColumns}
                  dataSource={comparisonData}
                  rowKey="id"
                  scroll={{ x: true }}
                  pagination={false}
                  size="small"
                />
              </Card>
            ) : selectedLiterature ? (
              <Spin spinning={detailLoading}>
                <Space direction="vertical" className="w-full!" size="middle">
                  {/* 基本信息 */}
                  <Card
                    title={
                      <Space>
                        <FileTextOutlined />
                        <span>文献详情</span>
                      </Space>
                    }
                    extra={
                      <Button
                        danger
                        size="small"
                        icon={<DeleteOutlined />}
                        onClick={(e) => handleDelete(selectedLiterature, e)}
                      >
                        删除
                      </Button>
                    }
                  >
                    <Title level={4} className="mt-0! mb-3!">
                      {selectedLiterature.title}
                    </Title>
                    <Row gutter={[16, 8]}>
                      {selectedLiterature.authors && selectedLiterature.authors.length > 0 && (
                        <Col span={24}>
                          <Text type="secondary">作者：</Text>
                          <Text>{selectedLiterature.authors.join(', ')}</Text>
                        </Col>
                      )}
                      {selectedLiterature.journal && (
                        <Col span={12}>
                          <Text type="secondary">期刊：</Text>
                          <Tag color="geekblue">{selectedLiterature.journal}</Tag>
                        </Col>
                      )}
                      {selectedLiterature.publication_year && (
                        <Col span={12}>
                          <Text type="secondary">发表年份：</Text>
                          <Text>{selectedLiterature.publication_year}</Text>
                        </Col>
                      )}
                      {selectedLiterature.doi && (
                        <Col span={12}>
                          <Text type="secondary">DOI：</Text>
                          <Text copyable className="text-sm!">{selectedLiterature.doi}</Text>
                        </Col>
                      )}
                      {selectedLiterature.pmid && (
                        <Col span={12}>
                          <Text type="secondary">PMID：</Text>
                          <Text copyable className="text-sm!">{selectedLiterature.pmid}</Text>
                        </Col>
                      )}
                      {selectedLiterature.disease_area && (
                        <Col span={12}>
                          <Text type="secondary">疾病领域：</Text>
                          <Tag color={diseaseAreaColors[selectedLiterature.disease_area] || diseaseAreaColors.default}>
                            {selectedLiterature.disease_area}
                          </Tag>
                        </Col>
                      )}
                      {selectedLiterature.page_count && (
                        <Col span={12}>
                          <Text type="secondary">页数：</Text>
                          <Text>{selectedLiterature.page_count}</Text>
                        </Col>
                      )}
                    </Row>
                  </Card>

                  {/* PICO结构化摘要 */}
                  <Card
                    title={
                      <Space>
                        <ExperimentOutlined />
                        PICO 结构化摘要
                      </Space>
                    }
                    extra={
                      <Button
                        type="primary"
                        size="small"
                        icon={<ExperimentOutlined />}
                        loading={picoGenerating}
                        onClick={handleGeneratePICO}
                      >
                        {selectedLiterature.pico ? '重新生成' : '生成PICO'}
                      </Button>
                    }
                  >
                    {selectedLiterature.pico ? (
                      <Collapse items={getPicoItems(selectedLiterature.pico)} bordered={false} accordion />
                    ) : (
                      <Empty description="暂无PICO摘要，点击上方按钮生成" image={Empty.PRESENTED_IMAGE_SIMPLE} />
                    )}
                  </Card>

                  {/* 摘要 */}
                  {selectedLiterature.abstract && (
                    <Card title="摘要">
                      <Paragraph>{selectedLiterature.abstract}</Paragraph>
                    </Card>
                  )}

                </Space>
              </Spin>
            ) : (
              <Empty description="请从左侧选择一篇文献查看详情" className="mt-30!" />
            )}</section>}
        inspector={<section className="p-2">
          {literatureId && selectedLiterature?.id === literatureId ? <>
            <PdfPreview path={`/api/notebooks/${notebookId}/literature/${literatureId}/file`}
              title={selectedLiterature.title} page={previewPage} />
            {/* 标注列表 */}
                  <Card
                    title="标注"
                    extra={
                      <Button
                        size="small"
                        icon={<PlusOutlined />}
                        onClick={() => setAnnotationModalVisible(true)}
                      >
                        添加标注
                      </Button>
                    }
                  >
                    <Spin spinning={annotationsLoading}>
                      {annotations.length === 0 ? (
                        <Empty description="暂无标注" image={Empty.PRESENTED_IMAGE_SIMPLE} />
                      ) : (
                        <Space direction="vertical" className="w-full!" size="small">
                          {annotations.map(ann => (
                            <Card
                              key={ann.id}
                              size="small"
                              style={{
                                borderLeft: `3px solid ${ann.color || 'var(--aikg-primary)'}`,
                              }}
                              extra={
                                <Button
                                  type="text"
                                  danger
                                  size="small"
                                  icon={<DeleteOutlined />}
                                  onClick={() => handleDeleteAnnotation(ann.id)}
                                />
                              }
                            >
                              {ann.highlighted_text && (
                                <Paragraph
                                  className="aikg-snippet mb-1! [font-style:italic]!"
                                >
                                  "{ann.highlighted_text}"
                                </Paragraph>
                              )}
                              {ann.note && <Paragraph className="mb-0!">{ann.note}</Paragraph>}
                              <Text type="secondary" className="[font-size:11px]!">
                                {ann.page_number && <Button type="link" size="small" onClick={() => setPreviewPage(ann.page_number!)}>第 {ann.page_number} 页</Button>} {new Date(ann.created_at).toLocaleString('zh-CN')}
                              </Text>
                            </Card>
                          ))}
                        </Space>
                      )}
                    </Spin>
                  </Card>
          </> : <EmptyState description="选择一篇文献查看原文和标注" />}
        </section>}
      />

      {/* 上传文献弹窗 */}
      <Modal
        title="上传文献"
        open={uploadModalVisible}
        onCancel={() => {
          setUploadModalVisible(false);
          uploadForm.resetFields();
        }}
        onOk={() => uploadForm.submit()}
        okText="上传"
        cancelText="取消"
        confirmLoading={uploading}
      >
        <Form form={uploadForm} layout="vertical" onFinish={handleUpload}>
          <Form.Item
            name="file"
            label="选择文件"
            rules={[{ required: true, message: '请选择文件' }]}
          >
            <Upload
              maxCount={1}
              beforeUpload={() => false}
              accept=".pdf,.doc,.docx,.txt"
            >
              <Button icon={<UploadOutlined />}>选择文件</Button>
            </Upload>
          </Form.Item>
          <Form.Item name="disease_area" label="疾病领域">
            <Input placeholder="例如：肿瘤、心血管、神经..." />
          </Form.Item>
        </Form>
      </Modal>

      {/* 添加标注弹窗 */}
      <Modal
        title="添加标注"
        open={annotationModalVisible}
        onCancel={() => {
          setAnnotationModalVisible(false);
          annotationForm.resetFields();
        }}
        onOk={() => annotationForm.submit()}
        okText="添加"
        cancelText="取消"
      >
        <Form form={annotationForm} layout="vertical" onFinish={handleAddAnnotation}>
          <Form.Item name="highlighted_text" label="高亮文本">
            <Input.TextArea rows={2} placeholder="选中的原文内容..." />
          </Form.Item>
          <Form.Item name="note" label="笔记">
            <Input.TextArea rows={3} placeholder="对这段内容的批注..." />
          </Form.Item>
          <Form.Item name="page_number" label="页码">
            <Input type="number" placeholder="页码" />
          </Form.Item>
          <Form.Item name="color" label="标注颜色">
            <Select placeholder="选择颜色" allowClear>
              <Select.Option value="#1677ff">蓝色</Select.Option>
              <Select.Option value="#52c41a">绿色</Select.Option>
              <Select.Option value="#faad14">黄色</Select.Option>
              <Select.Option value="#ff4d4f">红色</Select.Option>
              <Select.Option value="#722ed1">紫色</Select.Option>
            </Select>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default LiteratureNotebook;
