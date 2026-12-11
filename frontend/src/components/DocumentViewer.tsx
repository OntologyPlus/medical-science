import React, { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import { Button, Space, Typography, Skeleton, Spin, Tabs, Pagination, List, Input, Modal, App, Empty } from 'antd';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  LeftOutlined,
  RightOutlined,
  ZoomInOutlined,
  ZoomOutOutlined,
  CloseOutlined,
  HighlightOutlined,
  PlusOutlined,
  DeleteOutlined,
} from '@ant-design/icons';
import * as documentApi from '../api/document';
import { apiClient } from '../api/client';
import type { DocumentChunkResponse } from '../api/types';

import type { CitationTarget } from './ChatPanel';
import PdfPreview from './PdfPreview';

const { Text } = Typography;

interface Annotation {
  id: number;
  content: string;
  page: number;
  color: string;
  created_at: string;
}

interface DocumentViewerProps {
  documentId: number | null;
  notebookId: number;
  onClose?: () => void;
  citation?: CitationTarget | null;
}

const DocumentViewer: React.FC<DocumentViewerProps> = (props) => (
  <DocumentViewerInner key={`${props.notebookId}-${props.documentId ?? 'none'}`} {...props} />
);

const DocumentViewerInner: React.FC<DocumentViewerProps> = ({ documentId, notebookId, onClose, citation }) => {
  const { message: antMessage } = App.useApp();
  const queryClient = useQueryClient();
  const highlighted = useRef<HTMLDivElement>(null);
  const [manualTab, setManualTab] = useState<{ citation: CitationTarget | null | undefined; tab: string }>();
  const [manualPage, setManualPage] = useState<{ citation: CitationTarget | null | undefined; page: number }>();
  const [zoom, setZoom] = useState(100);
  const [addAnnotationModalVisible, setAddAnnotationModalVisible] = useState(false);
  const [newAnnotationContent, setNewAnnotationContent] = useState('');

  const detailQuery = useQuery({
    queryKey: ['notebook-doc', notebookId, documentId],
    queryFn: () => documentApi.getDetail(notebookId, documentId!),
    enabled: documentId != null,
  });
  const contentQuery = useQuery({
    queryKey: ['notebook-doc-content', notebookId, documentId],
    queryFn: () => documentApi.getContent(notebookId, documentId!),
    enabled: documentId != null,
  });
  const annotationsQuery = useQuery({
    queryKey: ['notebook-doc-annotations', notebookId, documentId],
    queryFn: () => apiClient.get<Annotation[]>(`/api/notebooks/${notebookId}/documents/${documentId}/annotations`).then(r => r.data || []),
    enabled: documentId != null,
  });

  const document = detailQuery.data ?? null;
  const contentChunks = useMemo(() => contentQuery.data ?? [], [contentQuery.data]);
  const annotations = annotationsQuery.data ?? [];
  const loading = detailQuery.isPending || contentQuery.isPending;

  const totalPages = contentChunks.reduce((last, item) => Math.max(last, item.page_number ?? 1), document?.page_count || 1);
  const citedChunkMatch = citation && document?.id === citation.documentId
    ? contentChunks.find(item => item.chunk_index === citation.chunkIndex)
    : undefined;
  const citationPage = citation && document?.id === citation.documentId
    ? Math.max(1, Math.min(totalPages, citation.page ?? citedChunkMatch?.page_number ?? 1))
    : undefined;
  const currentPage = manualPage && manualPage.citation === citation
    ? manualPage.page
    : (citationPage ?? 1);
  const activeTab = manualTab && manualTab.citation === citation ? manualTab.tab : 'viewer';

  const goToPage = useCallback(
    (page: number) => {
      if (page >= 1 && page <= totalPages) {
        setManualPage({ citation, page });
      }
    },
    [totalPages, citation]
  );

  const handleZoom = useCallback((delta: number) => {
    setZoom((prev) => Math.max(50, Math.min(200, prev + delta)));
  }, []);

  const handlePageChange = (page: number) => {
    goToPage(page);
  };

  useEffect(() => {
    highlighted.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, [citation, currentPage, activeTab, contentChunks]);

  const handleAddAnnotation = async () => {
    if (!documentId || !newAnnotationContent.trim()) return;
    try {
      await apiClient.post(`/api/notebooks/${notebookId}/documents/${documentId}/annotations`, {
        content: newAnnotationContent,
        page: currentPage,
        color: 'yellow',
      });
      antMessage.success('标注添加成功');
      setNewAnnotationContent('');
      setAddAnnotationModalVisible(false);
      void queryClient.invalidateQueries({ queryKey: ['notebook-doc-annotations', notebookId, documentId] });
    } catch {
      antMessage.error('添加标注失败');
    }
  };

  const handleDeleteAnnotation = async (annotationId: number) => {
    if (!documentId) return;
    try {
      await apiClient.delete(`/api/notebooks/${notebookId}/documents/${documentId}/annotations/${annotationId}`);
      antMessage.success('标注已删除');
      void queryClient.invalidateQueries({ queryKey: ['notebook-doc-annotations', notebookId, documentId] });
    } catch {
      antMessage.error('删除标注失败');
    }
  };

  if (documentId != null && loading && document?.id !== documentId) {
    return <div className="p-3"><Skeleton active paragraph={{ rows: 5 }} /></div>;
  }

  if (!document) {
    return (
      <div className="flex! items-center! justify-center! h-full! [color:var(--aikg-text-tertiary)]!">
        <Text type="secondary">选择左侧文档以预览内容</Text>
      </div>
    );
  }

  const fileUrl = `/api/notebooks/${notebookId}/documents/${document.id}/file`;

  // Filter chunks for current page
  const pageChunks = contentChunks.filter(
    (chunk) => chunk.page_number === currentPage || (!chunk.page_number && currentPage === 1)
  );

  const citedChunk = citation?.chunkIndex == null ? undefined : pageChunks.find(chunk => chunk.chunk_index === citation.chunkIndex);
  const displayChunk = (chunk: DocumentChunkResponse) => (
    <div key={chunk.id} ref={chunk === citedChunk ? highlighted : undefined}
      className={chunk === citedChunk ? 'aikg-cited-excerpt' : 'mb-4 leading-relaxed'}>
      {chunk.content}
    </div>
  );

  const tabItems = [
    {
      key: 'viewer',
      label: '文档预览',
      children: (
        <div className="aikg-doc-viewer">
          <Spin spinning={loading}>
            <div
              className="aikg-doc-page [max-width:100%]!"
              style={{ width: `${zoom}%` }}
            >
              {document.file_type === 'pdf' ? (
                <>
                  {citedChunk && displayChunk(citedChunk)}
                  <PdfPreview path={fileUrl} title={document.filename} page={currentPage} />
                </>
              ) : (
                <div className="p-6!">
                  {contentChunks.length > 0 ? (
                    <div>
                      {pageChunks.length > 0 ? (
                        pageChunks.map(displayChunk)
                      ) : (
                        contentChunks.map(displayChunk)
                      )}
                    </div>
                  ) : (
                    <Empty description="暂无文本内容" />
                  )}
                </div>
              )}
            </div>
          </Spin>
        </div>
      ),
    },
    {
      key: 'annotations',
      label: '标注与高亮',
      children: (
        <Spin spinning={annotationsQuery.isPending}>
          <div className="[padding:0_0_8px]!">
            <Button
              type="dashed"
              icon={<PlusOutlined />}
              size="small"
              onClick={() => setAddAnnotationModalVisible(true)}
              className="mb-3! w-full!"
            >
              添加标注
            </Button>
          </div>
          {annotations.length === 0 ? (
            <Empty description="暂无标注" />
          ) : (
            <List
              dataSource={annotations}
              renderItem={(annotation) => (
                <List.Item
                  actions={[
                    <Button
                      key="goto"
                      size="small"
                      onClick={() => goToPage(annotation.page)}
                    >
                      跳转
                    </Button>,
                    <Button
                      key="delete"
                      size="small"
                      danger
                      icon={<DeleteOutlined />}
                      onClick={() => handleDeleteAnnotation(annotation.id)}
                    />,
                  ]}
                >
                  <List.Item.Meta
                    avatar={<HighlightOutlined style={{ color: annotation.color }} />}
                    title={
                      <Space>
                        <Text>第 {annotation.page} 页</Text>
                      </Space>
                    }
                    description={<Text type="secondary">{annotation.content}</Text>}
                  />
                </List.Item>
              )}
            />
          )}
        </Spin>
      ),
    },
  ];

  return (
    <div className="h-full! flex! flex-col!">
      {/* 工具栏 */}
      <div
        className="[padding:8px_12px]! [border-bottom:1px_solid_#f0f0f0]! flex! justify-between! items-center!"
      >
        <Space>
          <Button
            size="small"
            icon={<LeftOutlined />}
            disabled={currentPage <= 1}
            onClick={() => goToPage(currentPage - 1)}
          />
          <Pagination
            simple
            current={currentPage}
            total={totalPages}
            pageSize={1}
            onChange={handlePageChange}
            size="small"
            showSizeChanger={false}
          />
          <Button
            size="small"
            icon={<RightOutlined />}
            disabled={currentPage >= totalPages}
            onClick={() => goToPage(currentPage + 1)}
          />
        </Space>

        <Space>
          <Button size="small" icon={<ZoomOutOutlined />} onClick={() => handleZoom(-10)} />
          <Text>{zoom}%</Text>
          <Button size="small" icon={<ZoomInOutlined />} onClick={() => handleZoom(10)} />
          {onClose && (
            <Button size="small" icon={<CloseOutlined />} onClick={onClose} />
          )}
        </Space>
      </div>

      {/* Tabs */}
      <Tabs activeKey={activeTab} onChange={tab => setManualTab({ citation, tab })} items={tabItems} size="small" className="flex-1!" tabBarStyle={{ margin: 0, padding: '0 12px' }} />

      {/* 添加标注 Modal */}
      <Modal
        title="添加标注"
        open={addAnnotationModalVisible}
        onOk={handleAddAnnotation}
        onCancel={() => {
          setAddAnnotationModalVisible(false);
          setNewAnnotationContent('');
        }}
        okText="添加"
        cancelText="取消"
      >
        <Input.TextArea
          value={newAnnotationContent}
          onChange={(e) => setNewAnnotationContent(e.target.value)}
          rows={4}
          placeholder="输入标注内容..."
        />
        <Text type="secondary" className="mt-2! block!">
          当前页码：{currentPage}
        </Text>
      </Modal>
    </div>
  );
};

export default DocumentViewer;
