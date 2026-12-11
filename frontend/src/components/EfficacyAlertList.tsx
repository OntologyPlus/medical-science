import type { AlertItem } from '../api/studyDetails';
import React from 'react';
import { Card, Table, Tag, Typography, Alert, Space } from 'antd';
import { ExclamationCircleOutlined } from '@ant-design/icons';

const { Text } = Typography;



interface EfficacyAlertListProps {
  alerts: AlertItem[];
  loading: boolean;
}

const TYPE_LABELS: Record<string, string> = {
  single_threshold_violation: '单次超阈值',
  continuous_deterioration: '连续恶化',
  missing_endpoint: '关键终点缺失',
};

const EfficacyAlertList: React.FC<EfficacyAlertListProps> = ({ alerts, loading }) => {
  const columns = [
    {
      title: '受试者',
      dataIndex: 'subject_number',
      key: 'subject_number',
      width: 100,
    },
    {
      title: '终点指标',
      dataIndex: 'endpoint_name',
      key: 'endpoint_name',
      width: 140,
      render: (name: string) => {
        const labels: Record<string, string> = {
          primary_endpoint: '主要终点',
          secondary_endpoint: '次要终点',
          tumor_size: '肿瘤大小',
          biomarker: '生物标志物',
        };
        return <Tag color="blue">{labels[name] || name}</Tag>;
      },
    },
    {
      title: '访视',
      dataIndex: 'visit',
      key: 'visit',
      width: 80,
    },
    {
      title: '预警类型',
      dataIndex: 'alert_type',
      key: 'alert_type',
      width: 120,
      render: (type: string) => (
        <Tag color={type === 'continuous_deterioration' ? 'red' : type === 'missing_endpoint' ? 'orange' : 'yellow'}>
          {TYPE_LABELS[type] || type}
        </Tag>
      ),
    },
    {
      title: '值',
      dataIndex: 'value',
      key: 'value',
      width: 80,
      render: (v: number) => <Text strong>{v}</Text>,
    },
    {
      title: '预警信息',
      dataIndex: 'message',
      key: 'message',
      ellipsis: true,
    },
    {
      title: '识别时间',
      dataIndex: 'identified_at',
      key: 'identified_at',
      width: 140,
      render: (t: string) => t ? new Date(t).toLocaleString('zh-CN') : '-',
    },
  ];

  const criticalCount = alerts.filter(a => a.severity === 'critical').length;
  const warningCount = alerts.filter(a => a.severity === 'warning').length;

  return (
    <Card title="异常预警" size="small" className="[border-radius:8px]!">
      {(criticalCount > 0 || warningCount > 0) && (
        <Space direction="vertical" className="w-full! mb-3!">
          {criticalCount > 0 && (
            <Alert
              message={`${criticalCount} 条严重预警`}
              description="连续 2 个访视节点持续恶化，需立即关注"
              type="error"
              showIcon
              icon={<ExclamationCircleOutlined />}
            />
          )}
          {warningCount > 0 && (
            <Alert
              message={`${warningCount} 条一般预警`}
              description="单次变化超过阈值或关键终点缺失"
              type="warning"
              showIcon
            />
          )}
        </Space>
      )}

      <Table
        dataSource={alerts}
        columns={columns}
        rowKey={(r) => `${r.subject_id}-${r.endpoint_name}-${r.visit}-${r.identified_at}`}
        pagination={{ pageSize: 10 }}
        size="small"
        loading={loading}
        locale={{ emptyText: '暂无异常预警' }}
      />
    </Card>
  );
};

export default EfficacyAlertList;
