import React, { useState } from 'react';
import { Alert, Input, Space, Tag, Typography, Spin, Button, Tooltip } from 'antd';
import { FileTextOutlined, SearchOutlined, SortAscendingOutlined, SafetyCertificateOutlined } from '@ant-design/icons';
import type { Document } from '../api/types';
import * as documentApi from '../api/document';

const { Text } = Typography;

interface SourcePanelProps {
  notebookId?: number;
  documents: Document[];
  loading?: boolean;
  onSelectDocument?: (doc: Document) => void;
  selectedDocId?: number | null;
}

type SortOrder = 'citation_desc' | 'date_desc';

const sourceTypeLabels: Record<string, string> = {
  internal: '自产',
  external: '外部',
};

const sourceTypeColors: Record<string, string> = {
  internal: 'purple',
  external: 'cyan',
};

const SourcePanel: React.FC<SourcePanelProps> = ({
  notebookId,
  documents,
  loading = false,
  onSelectDocument,
  selectedDocId,
}) => {
  const [sortOrder, setSortOrder] = useState<SortOrder>('citation_desc');
  const [searchText, setSearchText] = useState('');
  const [expandedDocId, setExpandedDocId] = useState<number | null>(null);
  const [quote, setQuote] = useState('');
  const [approvedLoading, setApprovedLoading] = useState(false);
  const [approved, setApproved] = useState<documentApi.ApprovedStudyDocsResult | null>(null);

  const filteredDocs = documents.filter((doc) =>
    !searchText ||
    doc.filename.toLowerCase().includes(searchText.toLowerCase()) ||
    doc.doc_category?.toLowerCase().includes(searchText.toLowerCase())
  );

  const sortedDocs = [...filteredDocs].sort((a, b) => {
    if (sortOrder === 'citation_desc') return b.citation_count - a.citation_count;
    return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
  });

  return (
    <div className="h-full! flex! flex-col! overflow-hidden!">
      <div className="aikg-panel-header">
        <div className="flex! justify-between! items-center! mb-2!">
          <Text strong className="text-base!">
            <FileTextOutlined className="[margin-right:6px]!" />
            文档来源 ({documents.length})
          </Text>
          <Tooltip title={sortOrder === 'citation_desc' ? '按引用排序，点击切换' : '按日期排序，点击切换'}>
            <Button
              size="small"
              type="text"
              icon={<SortAscendingOutlined />}
              onClick={() => setSortOrder(sortOrder === 'citation_desc' ? 'date_desc' : 'citation_desc')}
            >
              {sortOrder === 'citation_desc' ? '引用' : '日期'}
            </Button>
          </Tooltip>
        </div>
        <Input
          size="small"
          prefix={<SearchOutlined />}
          placeholder="搜索文档..."
          value={searchText}
          onChange={(e) => setSearchText(e.target.value)}
          allowClear
        />
        {notebookId != null && (
          <div className="mt-2!">
            <Input.TextArea
              size="small"
              rows={2}
              value={quote}
              onChange={(e) => setQuote(e.target.value)}
              placeholder="可选：粘贴方案/SAP 原文片段以定位页码"
            />
            <Button
              className="mt-1!"
              size="small"
              block
              icon={<SafetyCertificateOutlined />}
              loading={approvedLoading}
              onClick={() => {
                setApprovedLoading(true);
                void documentApi.findApprovedStudyDocs(notebookId, {
                  kinds: 'protocol,sap',
                  quote: quote.trim() || undefined,
                  approved_only: true,
                }).then(setApproved).catch(() => setApproved(null)).finally(() => setApprovedLoading(false));
              }}
            >
              定位批准版方案/SAP
            </Button>
            {approved && (
              <Alert
                className="mt-2!"
                type={approved.total ? 'success' : 'warning'}
                showIcon
                message={approved.total ? `找到 ${approved.total} 份批准版文档` : '未找到批准版方案/SAP'}
                description={
                  <Space direction="vertical" size={4} className="w-full!">
                    {approved.documents.map((doc) => (
                      <Button
                        key={doc.id}
                        type="link"
                        size="small"
                        className="p-0! h-auto! text-left!"
                        onClick={() => onSelectDocument?.({
                          id: doc.id,
                          filename: doc.filename,
                          source_type: 'internal',
                          doc_category: doc.doc_category,
                          page_count: doc.page_count || 0,
                          citation_count: 0,
                          created_at: doc.created_at || '',
                        })}
                      >
                        <span>
                          [{doc.kind}] {doc.filename}
                          {doc.version_confirmed ? ' · 版本已确认' : ' · 版本待确认'}
                          {doc.quote_match?.page_number != null ? ` · p.${doc.quote_match.page_number}` : ''}
                        </span>
                      </Button>
                    ))}
                  </Space>
                }
              />
            )}
          </div>
        )}
      </div>

      <div className="flex-1! overflow-auto!">
        <Spin spinning={loading}>
          {sortedDocs.length === 0 ? (
            <div className="text-center! p-10! [color:var(--aikg-text-tertiary)]!">
              <FileTextOutlined className="[font-size:32px]! mb-2! block!" />
              <Text type="secondary">暂无文档</Text>
            </div>
          ) : (
            sortedDocs.map((doc) => (
              <div
                key={doc.id}
                className={`aikg-list-item${selectedDocId === doc.id ? ' aikg-list-item--selected' : ''}`}
                onClick={() => onSelectDocument?.(doc)}
              >
                <div className="flex! items-start! gap-2!">
                  <FileTextOutlined className="text-lg! [color:var(--aikg-primary)]! [margin-top:2px]! shrink-0!" />
                  <div className="flex-1! min-w-0!">
                    <div className="flex! justify-between! items-center!">
                      <Text ellipsis className="text-sm! [max-width:160px]!">{doc.filename}</Text>
                      <Tag
                        color={sourceTypeColors[doc.source_type] || 'default'}
                        className="[font-size:11px]! [line-height:18px]! [padding:0_4px]! m-0!"
                      >
                        {sourceTypeLabels[doc.source_type] || doc.source_type}
                      </Tag>
                    </div>
                    <div className="mt-1! flex! items-center! gap-1!">
                      {doc.doc_category && (
                        <Tag color="geekblue" className="[font-size:11px]! [line-height:16px]! [padding:0_4px]! m-0!">
                          {doc.doc_category}
                        </Tag>
                      )}
                      <Text type="secondary" className="[font-size:11px]!">
                        {doc.page_count}页 · 引用{doc.citation_count}
                      </Text>
                    </div>
                    {doc.summary && (
                      <div className="[margin-top:6px]!">
                        {expandedDocId === doc.id ? (
                          <div>
                            <Text type="secondary" className="text-xs! [line-height:1.6]!">{doc.summary}</Text>
                            <Button
                              type="link"
                              size="small"
                              className="p-0! [font-size:11px]!"
                              onClick={(e) => { e.stopPropagation(); setExpandedDocId(null); }}
                            >
                              收起
                            </Button>
                          </div>
                        ) : (
                          <Button
                            type="link"
                            size="small"
                            className="p-0! [font-size:11px]!"
                            onClick={(e) => { e.stopPropagation(); setExpandedDocId(doc.id); }}
                          >
                            查看AI摘要
                          </Button>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ))
          )}
        </Spin>
      </div>
    </div>
  );
};

export default SourcePanel;
