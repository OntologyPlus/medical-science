import React, { useState, useEffect, useCallback } from 'react';
import { App,
  Input,
  Select,
  Button,
  List,
  Tag,
  Space,
  Spin,
  Empty,
  Typography,
  Modal,
  Alert } from 'antd';
import {
  SearchOutlined,
  ThunderboltOutlined,
  SafetyCertificateOutlined,
  EditOutlined,
  SaveOutlined,
  CloseOutlined,
  DeleteOutlined,
} from '@ant-design/icons';
import * as wikiApi from '../api/wiki';
import type { WikiPage, WikiSearchResult, WikiLintResult } from '../api/wiki';

const { Text, Paragraph } = Typography;

const PAGE_TYPE_OPTIONS = [
  { label: '全部', value: '' },
  { label: '实体', value: 'entity' },
  { label: '概念', value: 'concept' },
  { label: '主题', value: 'topic' },
  { label: '对比', value: 'comparison' },
];

const PAGE_TYPE_COLOR: Record<string, string> = {
  entity: 'blue',
  concept: 'purple',
  topic: 'green',
  comparison: 'orange',
};

const PAGE_TYPE_LABEL: Record<string, string> = {
  entity: '实体',
  concept: '概念',
  topic: '主题',
  comparison: '对比',
};

interface WikiPanelProps {
  notebookId: number;
  initialPageId?: number;
}

const WikiPanel: React.FC<WikiPanelProps> = ({ notebookId, initialPageId }) => {
  const { message: antMessage, modal } = App.useApp();
  const [pages, setPages] = useState<WikiPage[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [pageType, setPageType] = useState('');
  const [selectedPage, setSelectedPage] = useState<WikiPage | null>(null);
  const [editing, setEditing] = useState(false);
  const [editContent, setEditContent] = useState('');
  const [searchResults, setSearchResults] = useState<WikiSearchResult[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [distilling, setDistilling] = useState(false);
  const [lintResult, setLintResult] = useState<WikiLintResult | null>(null);
  const [lintModalVisible, setLintModalVisible] = useState(false);
  const [linting, setLinting] = useState(false);

  const fetchPages = useCallback(async () => {
    setLoading(true);
    try {
      const result = await wikiApi.listWikiPages(notebookId, {
        page_type: pageType || undefined,
        search: searchQuery || undefined,
      });
      setPages(result.items || result || []);
    } catch {
      antMessage.error('加载Wiki页面失败');
    } finally {
      setLoading(false);
    }
  }, [notebookId, pageType, searchQuery, antMessage]);

  useEffect(() => {
    fetchPages();
  }, [fetchPages]);

  useEffect(() => {
    if (initialPageId) void wikiApi.getWikiPage(notebookId, initialPageId).then(setSelectedPage)
      .catch(() => antMessage.error('无法打开 Wiki 页面'));
  }, [notebookId, initialPageId, antMessage]);

  const handleSearch = async () => {
    if (!searchQuery.trim()) {
      setSearchResults(null);
      fetchPages();
      return;
    }
    setSearching(true);
    try {
      const results = await wikiApi.searchWiki(notebookId, searchQuery);
      setSearchResults(results);
    } catch {
      antMessage.error('搜索失败');
    } finally {
      setSearching(false);
    }
  };

  const handleDistill = async () => {
    setDistilling(true);
    try {
      await wikiApi.distillWiki(notebookId);
      antMessage.success('蒸馏完成');
      fetchPages();
    } catch {
      antMessage.error('蒸馏失败');
    } finally {
      setDistilling(false);
    }
  };

  const handleLint = async () => {
    setLinting(true);
    try {
      const result = await wikiApi.lintWiki(notebookId);
      setLintResult(result);
      setLintModalVisible(true);
    } catch {
      antMessage.error('质量检查失败');
    } finally {
      setLinting(false);
    }
  };

  const handleSelectPage = async (page: WikiPage) => {
    try {
      const detail = await wikiApi.getWikiPage(notebookId, page.id);
      setSelectedPage(detail);
      setEditContent(detail.content || '');
      setEditing(false);
      setSearchResults(null);
    } catch {
      antMessage.error('加载页面详情失败');
    }
  };

  const handleSave = async () => {
    if (!selectedPage) return;
    try {
      await wikiApi.updateWikiPage(notebookId, selectedPage.id, { content: editContent });
      antMessage.success('保存成功');
      setSelectedPage({ ...selectedPage, content: editContent });
      setEditing(false);
      fetchPages();
    } catch {
      antMessage.error('保存失败');
    }
  };

  const handleCancelEdit = () => {
    setEditContent(selectedPage?.content || '');
    setEditing(false);
  };

  const handleDelete = async (pageId: number) => {
    try {
      await wikiApi.deleteWikiPage(notebookId, pageId);
      antMessage.success('删除成功');
      if (selectedPage?.id === pageId) {
        setSelectedPage(null);
      }
      fetchPages();
    } catch {
      antMessage.error('删除失败');
    }
  };

  const displayPages = searchResults ? searchResults.map(r => r.page) : pages;

  return (
    <div className="flex! flex-col! h-full!">
      {/* 工具栏 */}
      <div className="[padding:12px_16px]! [border-bottom:1px_solid_var(--aikg-border-light)]! shrink-0!">
        <Space className="w-full!" direction="vertical" size={8}>
          <Space className="w-full!">
            <Input
              placeholder="搜索Wiki..."
              prefix={<SearchOutlined />}
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                if (!e.target.value.trim()) {
                  setSearchResults(null);
                }
              }}
              onPressEnter={handleSearch}
              className="flex-1!"
              allowClear
            />
            <Button icon={<SearchOutlined />} onClick={handleSearch} loading={searching}>
              搜索
            </Button>
          </Space>
          <Space className="w-full! justify-between!">
            <Select
              value={pageType}
              onChange={(v) => {
                setPageType(v);
                setSearchResults(null);
              }}
              options={PAGE_TYPE_OPTIONS}
              className="[width:120px]!"
              size="small"
            />
            <Space size="small">
              <Button
                size="small"
                icon={<ThunderboltOutlined />}
                onClick={handleDistill}
                loading={distilling}
              >
                蒸馏
              </Button>
              <Button
                size="small"
                icon={<SafetyCertificateOutlined />}
                onClick={handleLint}
                loading={linting}
              >
                质量检查
              </Button>
            </Space>
          </Space>
        </Space>
      </div>

      {/* 主体：列表 + 预览 */}
      <div className="flex-1! flex! overflow-hidden!">
        {/* 左侧列表 */}
        <div className="[width:280px]! [min-width:280px]! [border-right:1px_solid_var(--aikg-border-light)]! overflow-auto!">
          <Spin spinning={loading}>
            {displayPages.length === 0 ? (
              <Empty description="暂无Wiki页面" className="mt-10!" />
            ) : (
              <List
                dataSource={displayPages}
                renderItem={(page) => (
                  <List.Item
                    className={`${selectedPage?.id === page.id ? 'aikg-list-item aikg-list-item--selected' : 'aikg-list-item'} [padding:8px_12px]! [border-bottom:none]!`}
                    onClick={() => handleSelectPage(page)}
                  >
                    <div className="w-full!">
                      <div className="flex! justify-between! items-center! mb-1!">
                        <Text strong ellipsis className="[max-width:160px]!">{page.title}</Text>
                        <Tag color={PAGE_TYPE_COLOR[page.page_type]} className="[font-size:11px]! [line-height:18px]! [padding:0_4px]!">
                          {PAGE_TYPE_LABEL[page.page_type]}
                        </Tag>
                      </div>
                      <div className="flex! flex-wrap! gap-1! mb-1!">
                        {page.tags?.slice(0, 3).map((tag) => (
                          <Tag key={tag} className="[font-size:10px]! [line-height:16px]! [padding:0_4px]!">{tag}</Tag>
                        ))}
                      </div>
                      <Space size={4} className="[font-size:11px]!">
                        <Text type="secondary">v{page.version}</Text>
                        {page.updated_at && (
                          <Text type="secondary">{new Date(page.updated_at).toLocaleDateString()}</Text>
                        )}
                      </Space>
                    </div>
                  </List.Item>
                )}
              />
            )}
          </Spin>

          {/* 搜索结果匹配片段 */}
          {searchResults && searchResults.length > 0 && (
            <div className="[padding:8px_12px]! [border-top:1px_solid_var(--aikg-border-light)]!">
              <Text type="secondary" className="text-xs!">搜索结果包含匹配片段</Text>
              {searchResults.map((result) => (
                result.matched_section && (
                  <Paragraph
                    key={result.page.id}
                    className="aikg-snippet"
                    ellipsis={{ rows: 2 }}
                  >
                    {result.matched_section}
                  </Paragraph>
                )
              ))}
            </div>
          )}
        </div>

        {/* 右侧预览 */}
        <div className="flex-1! overflow-auto! p-4!">
          {!selectedPage ? (
            <Empty description="选择左侧页面查看内容" className="mt-15!" />
          ) : (
            <div>
              {/* 页面标题 */}
              <div className="flex! justify-between! items-center! mb-3!">
                <Space>
                  <Text strong className="[font-size:18px]!">{selectedPage.title}</Text>
                  <Tag color={PAGE_TYPE_COLOR[selectedPage.page_type]}>
                    {PAGE_TYPE_LABEL[selectedPage.page_type]}
                  </Tag>
                </Space>
                <Space size="small">
                  {!editing ? (
                    <Button size="small" icon={<EditOutlined />} onClick={() => setEditing(true)}>
                      编辑
                    </Button>
                  ) : (
                    <>
                      <Button size="small" type="primary" icon={<SaveOutlined />} onClick={handleSave}>
                        保存
                      </Button>
                      <Button size="small" icon={<CloseOutlined />} onClick={handleCancelEdit}>
                        取消
                      </Button>
                    </>
                  )}
                  <Button
                    size="small"
                    danger
                    icon={<DeleteOutlined />}
                    onClick={() => {
                      modal.confirm({
                        title: '确认删除',
                        content: `确定要删除页面「${selectedPage.title}」吗？`,
                        onOk: () => handleDelete(selectedPage.id),
                      });
                    }}
                  />
                </Space>
              </div>

              {/* Tags */}
              {selectedPage.tags && selectedPage.tags.length > 0 && (
                <div className="mb-3!">
                  {selectedPage.tags.map((tag) => (
                    <Tag key={tag} className="mb-1!">{tag}</Tag>
                  ))}
                </div>
              )}

              {/* 内容 */}
              {editing ? (
                <Input.TextArea
                  value={editContent}
                  onChange={(e) => setEditContent(e.target.value)}
                  rows={20}
                  className="[font-family:monospace]!"
                />
              ) : (
                <pre className="whitespace-pre-wrap! [word-break:break-word]! text-base! [line-height:1.8]! [background:var(--aikg-bg-muted)]! p-4! [border-radius:6px]! [border:1px_solid_var(--aikg-border-light)]! [max-height:calc(100vh_-_280px)]! overflow-auto!">
                  {selectedPage.content || '暂无内容'}
                </pre>
              )}

              {/* 元信息 */}
              <div className="mt-3! [color:#999]! text-xs!">
                <Space split="·">
                  <span>版本 v{selectedPage.version}</span>
                  <span>创建于 {new Date(selectedPage.created_at).toLocaleString()}</span>
                  {selectedPage.updated_at && (
                    <span>更新于 {new Date(selectedPage.updated_at).toLocaleString()}</span>
                  )}
                </Space>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* 质量检查 Modal */}
      <Modal
        title="Wiki 质量检查"
        open={lintModalVisible}
        onCancel={() => setLintModalVisible(false)}
        footer={<Button onClick={() => setLintModalVisible(false)}>关闭</Button>}
        width={560}
      >
        {lintResult && (
          <div>
            <Paragraph>
              <Text strong>总页面数：</Text>{lintResult.total_pages}
            </Paragraph>

            {lintResult.issues.length > 0 ? (
              <div className="mb-4!">
                <Text strong className="block! mb-2!">发现问题：</Text>
                {lintResult.issues.map((issue, index) => (
                  <Alert
                    key={index}
                    type={issue.type === 'error' ? 'error' : issue.type === 'warning' ? 'warning' : 'info'}
                    message={`页面 #${issue.page_id}：${issue.description}`}
                    className="mb-2!"
                    showIcon
                  />
                ))}
              </div>
            ) : (
              <Alert type="success" message="未发现问题" className="mb-4!" showIcon />
            )}

            {lintResult.suggestions.length > 0 && (
              <div>
                <Text strong className="block! mb-2!">改进建议：</Text>
                {lintResult.suggestions.map((suggestion, index) => (
                  <Alert
                    key={index}
                    type="info"
                    message={suggestion}
                    className="mb-2!"
                    showIcon
                  />
                ))}
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};

export default WikiPanel;
