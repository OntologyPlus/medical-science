import React, { useState, useEffect, useCallback } from 'react';
import { Progress, Tag, Table, Alert, Button, Skeleton, Typography, Empty } from 'antd';
import { ReloadOutlined } from '@ant-design/icons';
import { getNotebookCompleteness, checkCompleteness } from '../api/completeness';
import type { NotebookCompleteness } from '../api/completeness';

const { Text } = Typography;

interface CompletenessPanelProps {
  notebookId: number;
}

const CompletenessPanel: React.FC<CompletenessPanelProps> = ({ notebookId }) => {
  const [data, setData] = useState<NotebookCompleteness | null>(null);
  const [loading, setLoading] = useState(false);
  const [checking, setChecking] = useState(false);

  const fetchData = useCallback(async () => {
    setLoading(true);
    try {
      const result = await getNotebookCompleteness(notebookId);
      setData(result);
    } catch {
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [notebookId]);

  const handleCheck = async () => {
    setChecking(true);
    try {
      const result = await checkCompleteness(notebookId);
      setData(result);
    } catch {
      // ignore
    } finally {
      setChecking(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [fetchData]);

  if (loading) {
    return (
      <div className="text-center! p-15!">
        <Skeleton active paragraph={{ rows: 5 }} />
      </div>
    );
  }

  if (!data) {
    return (
      <div className="text-center! p-10!">
        <Empty description="暂无完整性数据" />
        <Button type="primary" icon={<ReloadOutlined />} onClick={handleCheck} loading={checking} className="mt-4!">
          开始检查
        </Button>
      </div>
    );
  }

  const scoreColor = data.overall_score >= 80 ? '#52c41a' : data.overall_score >= 60 ? '#faad14' : '#ff4d4f';

  // Category coverage tags
  const categoryEntries = Object.entries(data.category_coverage || {});

  // Document score table columns
  const columns = [
    {
      title: '文件名',
      dataIndex: 'filename',
      key: 'filename',
      ellipsis: true,
      render: (text: string) => <Text ellipsis className="[max-width:200px]!">{text}</Text>,
    },
    {
      title: '评分',
      dataIndex: 'score',
      key: 'score',
      width: 80,
      render: (score: number) => (
        <Text strong style={{ color: score >= 80 ? 'var(--aikg-success)' : score >= 60 ? 'var(--aikg-warning)' : 'var(--aikg-error)' }}>
          {score}
        </Text>
      ),
    },
    {
      title: '状态',
      key: 'status',
      width: 80,
      render: (_: unknown, record: { score: number }) => {
        if (record.score >= 80) return <Tag color="success">良好</Tag>;
        if (record.score >= 60) return <Tag color="warning">一般</Tag>;
        return <Tag color="error">不足</Tag>;
      },
    },
  ];

  // Sort suggestions by severity
  const sortedSuggestions = [...(data.suggestions || [])].sort((a, b) => {
    const severity = (s: string) => {
      if (s.includes('缺失') || s.includes('缺少') || s.includes('未')) return 0;
      if (s.includes('建议') || s.includes('可以')) return 2;
      return 1;
    };
    return severity(a) - severity(b);
  });

  const suggestionType = (s: string) => {
    if (s.includes('缺失') || s.includes('缺少') || s.includes('未')) return 'error' as const;
    if (s.includes('建议') || s.includes('可以')) return 'info' as const;
    return 'warning' as const;
  };

  return (
    <div className="flex! flex-col! gap-5!">
      {/* Top: Overall score */}
      <div className="text-center! [padding:16px_0]!">
        <Progress
          type="circle"
          percent={data.overall_score}
          size={120}
          strokeColor={scoreColor}
          format={(percent) => (
            <span className="[font-size:28px]! font-bold!" style={{ color: data.overall_score >= 80 ? 'var(--aikg-success)' : data.overall_score >= 60 ? 'var(--aikg-warning)' : 'var(--aikg-error)' }}>{percent}</span>
          )}
        />
        <div className="mt-3!">
          <Text type="secondary">共 {data.document_count} 份文档</Text>
        </div>
      </div>

      {/* Category coverage */}
      {categoryEntries.length > 0 && (
        <div>
          <Text strong className="text-base! block! mb-2!">文档类别覆盖</Text>
          <div className="flex! flex-wrap! [gap:6px]!">
            {categoryEntries.map(([category, info]) => {
              const isMissing = info.count === 0;
              return (
                <Tag
                  key={category}
                  color={isMissing ? 'error' : 'blue'}
                  className="text-xs!"
                >
                  {category}: {info.count}份
                  {info.with_summary > 0 && ` (摘要${info.with_summary})`}
                  {info.indexed > 0 && ` (索引${info.indexed})`}
                </Tag>
              );
            })}
          </div>
        </div>
      )}

      {/* Document score table */}
      {data.document_scores && data.document_scores.length > 0 && (
        <div>
          <Text strong className="text-base! block! mb-2!">文档评分</Text>
          <Table
            dataSource={data.document_scores}
            columns={columns}
            rowKey="document_id"
            size="small"
            pagination={false}
            scroll={{ y: 240 }}
          />
        </div>
      )}

      {/* Suggestions */}
      {sortedSuggestions.length > 0 && (
        <div>
          <Text strong className="text-base! block! mb-2!">改进建议</Text>
          <div className="flex! flex-col! gap-2!">
            {sortedSuggestions.map((suggestion, index) => (
              <Alert
                key={index}
                message={suggestion}
                type={suggestionType(suggestion)}
                showIcon
                className="[padding:8px_12px]!"
              />
            ))}
          </div>
        </div>
      )}

      {/* Re-check button */}
      <Button
        type="primary"
        icon={<ReloadOutlined />}
        onClick={handleCheck}
        loading={checking}
        block
      >
        重新检查
      </Button>
    </div>
  );
};

export default CompletenessPanel;
