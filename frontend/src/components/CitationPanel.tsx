import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Button, Spin, Typography, Empty } from 'antd';
import { FileTextOutlined, CloseOutlined, ArrowRightOutlined } from '@ant-design/icons';
import * as documentApi from '../api/document';
import type { DocumentChunkResponse } from '../api/types';

const { Text } = Typography;

interface CitationPanelProps {
  notebookId: number;
  documentId: number;
  chunkId: number;
  documentName: string;
  pageNumber?: number;
  sectionTitle?: string;
  onClose: () => void;
  onViewDocument: (documentId: number, pageNumber?: number) => void;
}

const CONTEXT_WINDOW = 2; // 前后各显示2个chunk

const CitationPanel: React.FC<CitationPanelProps> = ({
  notebookId,
  documentId,
  chunkId,
  documentName,
  pageNumber,
  sectionTitle,
  onClose,
  onViewDocument,
}) => {
  const [chunks, setChunks] = useState<DocumentChunkResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const citedChunkRef = useRef<HTMLDivElement>(null);

  const fetchChunks = useCallback(async () => {
    setLoading(true);
    try {
      const data = await documentApi.getContent(notebookId, documentId);
      // 为每个chunk添加id（使用chunk_index作为id）
      const chunksWithId = data.map((chunk, idx) => ({
        ...chunk,
        id: chunk.chunk_index ?? idx,
        document_id: documentId,
      }));
      setChunks(chunksWithId);
    } catch {
      setChunks([]);
    } finally {
      setLoading(false);
    }
  }, [notebookId, documentId]);

  useEffect(() => {
    fetchChunks();
  }, [fetchChunks]);

  // 自动滚动到被引用chunk
  useEffect(() => {
    if (!loading && chunks.length > 0) {
      setTimeout(() => {
        citedChunkRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }, 100);
    }
  }, [loading, chunks]);

  // 找到被引用chunk的索引
  const citedIndex = chunks.findIndex(
    (chunk) => (chunk.chunk_index ?? chunk.id) === chunkId
  );

  // 计算上下文窗口范围
  const contextStart = Math.max(0, citedIndex - CONTEXT_WINDOW);
  const contextEnd = Math.min(chunks.length - 1, citedIndex + CONTEXT_WINDOW);
  const visibleChunks = citedIndex >= 0 ? chunks.slice(contextStart, contextEnd + 1) : chunks;

  return (
    <div className="flex! flex-col! h-full!">
      {/* Header */}
      <div className="[padding:12px_16px]! [border-bottom:1px_solid_var(--aikg-bg-muted)]! flex! justify-between! items-start! shrink-0!">
        <div className="flex-1! min-w-0!">
          <div className="flex! items-center! [gap:6px]! mb-1!">
            <FileTextOutlined className="[color:var(--aikg-primary)]!" />
            <Text strong ellipsis className="text-base!">{documentName}</Text>
          </div>
          <div className="flex! gap-2! flex-wrap!">
            {pageNumber && (
              <Text type="secondary" className="text-xs!">第 {pageNumber} 页</Text>
            )}
            {sectionTitle && (
              <Text type="secondary" className="text-xs!">{sectionTitle}</Text>
            )}
          </div>
        </div>
        <Button
          type="text"
          size="small"
          icon={<CloseOutlined />}
          onClick={onClose}
        />
      </div>

      {/* Content */}
      <div className="flex-1! overflow-auto! [padding:8px_12px]!">
        <Spin spinning={loading}>
          {chunks.length === 0 && !loading ? (
            <Empty description="暂无文档内容" />
          ) : (
            visibleChunks.map((chunk, idx) => {
              const isCited = (chunk.chunk_index ?? chunk.id) === chunkId;

              return (
                <div
                  key={chunk.chunk_index ?? idx}
                  ref={isCited ? citedChunkRef : undefined}
                  style={{
                    padding: '10px 12px',
                    marginBottom: 8,
                    borderRadius: 6,
                    fontSize: 13,
                    lineHeight: 1.7,
                    whiteSpace: 'pre-wrap',
                    wordBreak: 'break-word',
                    ...(isCited
                      ? {
                          backgroundColor: 'var(--aikg-primary-bg)',
                          border: '2px solid var(--aikg-primary)',
                          boxShadow: '0 2px 8px rgba(24,144,255,0.15)',
                        }
                      : {
                          backgroundColor: 'var(--aikg-bg-muted)',
                          border: '1px solid var(--aikg-bg-muted)',
                          opacity: 0.6,
                        }),
                  }}
                >
                  {isCited && (
                    <div className="flex! items-center! gap-1! [margin-bottom:6px]! [font-size:11px]! [color:var(--aikg-primary)]! font-semibold!">
                      <FileTextOutlined />
                      引用来源
                      {chunk.page_number && ` · 第${chunk.page_number}页`}
                      {chunk.section_title && ` · ${chunk.section_title}`}
                    </div>
                  )}
                  {chunk.content}
                </div>
              );
            })
          )}
        </Spin>
      </div>

      {/* Footer */}
      <div className="[padding:10px_16px]! [border-top:1px_solid_var(--aikg-bg-muted)]! shrink-0!">
        <Button
          type="primary"
          icon={<ArrowRightOutlined />}
          onClick={() => onViewDocument(documentId, pageNumber)}
          block
          size="small"
        >
          查看完整文档
        </Button>
      </div>
    </div>
  );
};

export default CitationPanel;
