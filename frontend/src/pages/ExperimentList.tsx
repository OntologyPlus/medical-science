import PageHeader from '../components/PageHeader';
import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { App,
  Button,
  Card,
  Table,
  Tag,
  Space,
  Input,
  Select,
  Modal,
  Form,
  Spin,
  Typography } from 'antd';
import {
  PlusOutlined,
  SearchOutlined,
  } from '@ant-design/icons';
import {
  listRecords,
  createRecord,
  listTemplates,
} from '../api/eln';
import type { ExperimentRecord, ExperimentTemplate } from '../api/eln';
import FrozenRegistryBanner from '../components/FrozenRegistryBanner';

const { Text } = Typography;

const statusColors: Record<string, string> = {
  draft: 'blue',
  in_progress: 'orange',
  completed: 'green',
  reviewed: 'purple',
  approved: 'gold',
  voided: 'red',
};

const statusLabels: Record<string, string> = {
  draft: '草稿',
  in_progress: '进行中',
  completed: '已完成',
  reviewed: '已审核',
  approved: '已批准',
  voided: '已作废',
};

const statusOptions = Object.entries(statusLabels).map(([k, v]) => ({ value: k, label: v }));

const ExperimentList: React.FC = () => {
  const { message } = App.useApp();
  const navigate = useNavigate();
  const [records, setRecords] = useState<ExperimentRecord[]>([]);
  const [templates, setTemplates] = useState<ExperimentTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [createModalVisible, setCreateModalVisible] = useState(false);
  const [filterStatus, setFilterStatus] = useState<string | undefined>();
  const [searchText, setSearchText] = useState('');
  const [form] = Form.useForm();

  const loadData = useCallback(async () => {
    try {
      const [recordsData, templatesData] = await Promise.all([
        listRecords(),
        listTemplates(),
      ]);
      setRecords(recordsData);
      setTemplates(templatesData);
    } catch {
      message.error('加载实验记录失败');
    } finally {
      setLoading(false);
    }
  }, [message]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreate = async (values: {
    title: string;
    template_id: number;
    objective?: string;
    experiment_date?: string;
  }) => {
    try {
      await createRecord({
        title: values.title,
        template_id: values.template_id,
        objective: values.objective,
        experiment_date: values.experiment_date,
        status: 'draft',
      });
      message.success('实验记录创建成功');
      setCreateModalVisible(false);
      form.resetFields();
      loadData();
    } catch {
      message.error('创建实验记录失败');
    }
  };

  const filteredRecords = records.filter((r) => {
    if (filterStatus && r.status !== filterStatus) return false;
    if (searchText && !r.title.toLowerCase().includes(searchText.toLowerCase())) return false;
    return true;
  });

  const columns = [
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
      render: (text: string) => <Text strong className="[color:var(--aikg-text-primary)]!">{text}</Text>,
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 100,
      render: (status: string) => (
        <Tag color={statusColors[status] || 'default'}>{statusLabels[status] || status}</Tag>
      ),
    },
    {
      title: '实验日期',
      dataIndex: 'experiment_date',
      key: 'experiment_date',
      width: 120,
      render: (date: string) => date ? new Date(date).toLocaleDateString() : '-',
    },
    {
      title: '模板',
      dataIndex: 'template_id',
      key: 'template_id',
      width: 120,
      render: (id: number) => {
        const tpl = templates.find((t) => t.id === id);
        return tpl ? <Text>{tpl.name}</Text> : '-';
      },
    },
    {
      title: '版本',
      dataIndex: 'version',
      key: 'version',
      width: 70,
      render: (v: number) => `v${v}`,
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 160,
      render: (date: string) => date ? new Date(date).toLocaleString() : '-',
    },
    {
      title: '操作',
      key: 'actions',
      width: 80,
      render: (_: unknown, record: ExperimentRecord) => (
        <Button
          type="link"
          size="small"
          onClick={(e) => {
            e.stopPropagation();
            navigate(`/experiments/${record.id}`);
          }}
        >
          查看
        </Button>
      ),
    },
  ];

  return (
    <div className="aikg-page-inner">
      <FrozenRegistryBanner />
      {/* Header */}
      <PageHeader title="实验记录" description="管理实验过程与记录，追踪每一次研究进展。" eyebrow="数据登记" actions={<>
<Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => setCreateModalVisible(true)}

        >
          新建实验
        </Button>
        </>} />

      {/* Filters */}
      <Card className="[border-radius:12px]! mb-6!">
        <Space wrap size="middle">
          <Input
            placeholder="搜索实验标题..."
            prefix={<SearchOutlined />}
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            allowClear
            className="[width:260px]!"
          />
          <Select
            allowClear
            placeholder="状态筛选"
            className="[width:140px]!"
            value={filterStatus}
            onChange={setFilterStatus}
            options={statusOptions}
          />
        </Space>
      </Card>

      {/* Table */}
      <Card className="[border-radius:12px]!">
        <Spin spinning={loading}>
          <Table
            dataSource={filteredRecords}
            columns={columns}
            rowKey="id"
            pagination={{ pageSize: 10, showSizeChanger: true }}
            onRow={(record) => ({
              onClick: () => navigate(`/experiments/${record.id}`),
              style: { cursor: 'pointer' },
            })}
          />
        </Spin>
      </Card>

      {/* Create Modal */}
      <Modal
        title="新建实验记录"
        open={createModalVisible}
        onCancel={() => setCreateModalVisible(false)}
        onOk={() => form.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={form} layout="vertical" onFinish={handleCreate}>
          <Form.Item
            name="title"
            label="实验标题"
            rules={[{ required: true, message: '请输入实验标题' }]}
          >
            <Input placeholder="例如：化合物A体外活性测定" />
          </Form.Item>
          <Form.Item
            name="template_id"
            label="实验模板"
            rules={[{ required: true, message: '请选择实验模板' }]}
          >
            <Select placeholder="选择模板">
              {templates.map((t) => (
                <Select.Option key={t.id} value={t.id}>{t.name} (v{t.version})</Select.Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="objective" label="实验目的">
            <Input.TextArea rows={3} placeholder="描述实验目的..." />
          </Form.Item>
          <Form.Item name="experiment_date" label="实验日期">
            <Input type="date" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ExperimentList;
