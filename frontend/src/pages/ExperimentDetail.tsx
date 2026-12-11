import React, { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { App,
  Card,
  Descriptions,
  Tabs,
  Table,
  Button,
  Modal,
  Form,
  Input,
  Tag,
  Space,
  Spin,
  Typography,
  Select } from 'antd';
import {
  ArrowLeftOutlined,
  ExperimentOutlined,
  PlusOutlined,
} from '@ant-design/icons';
import {
  getRecord,
  updateRecord,
} from '../api/eln';
import type { ExperimentRecord, ExperimentSection, ExperimentMaterial } from '../api/eln';
import FrozenRegistryBanner from '../components/FrozenRegistryBanner';

const { Text, Title } = Typography;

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

const statusWorkflow: Record<string, string | null> = {
  draft: 'in_progress',
  in_progress: 'completed',
  completed: 'reviewed',
  reviewed: 'approved',
  approved: null,
  voided: null,
};

const workflowButtonLabels: Record<string, string> = {
  draft: '开始实验',
  in_progress: '标记完成',
  completed: '提交审核',
  reviewed: '批准',
};

const ExperimentDetail: React.FC = () => {
  const { message } = App.useApp();
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const recordId = Number(id);

  const [record, setRecord] = useState<ExperimentRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('sections');
  const [addSectionModalVisible, setAddSectionModalVisible] = useState(false);
  const [addMaterialModalVisible, setAddMaterialModalVisible] = useState(false);
  const [sectionForm] = Form.useForm();
  const [materialForm] = Form.useForm();

  const loadRecord = useCallback(async () => {
    try {
      const data = await getRecord(recordId);
      setRecord(data);
    } catch {
      message.error('加载实验记录失败');
    } finally {
      setLoading(false);
    }
  }, [recordId, message]);

  useEffect(() => {
    if (!recordId) return;
    loadRecord();
  }, [recordId, loadRecord]);

  const handleStatusTransition = async () => {
    if (!record) return;
    const nextStatus = statusWorkflow[record.status];
    if (!nextStatus) return;
    try {
      const updated = await updateRecord(recordId, { status: nextStatus });
      setRecord(updated);
      message.success(`状态已更新为「${statusLabels[nextStatus]}」`);
    } catch {
      message.error('更新状态失败');
    }
  };

  const handleAddSection = async (values: { section_type: string; title: string; content?: string }) => {
    if (!record) return;
    try {
      const newSection: ExperimentSection = {
        id: Date.now(),
        section_type: values.section_type,
        title: values.title,
        content: values.content,
        section_order: (record.sections?.length || 0) + 1,
      };
      const updated = await updateRecord(recordId, {
        sections: [...(record.sections || []), newSection],
      });
      setRecord(updated);
      message.success('章节已添加');
      setAddSectionModalVisible(false);
      sectionForm.resetFields();
    } catch {
      message.error('添加章节失败');
    }
  };

  const handleAddMaterial = async (values: { name: string; material_type: string; quantity?: string; unit?: string; supplier?: string }) => {
    if (!record) return;
    try {
      const newMaterial: ExperimentMaterial = {
        id: Date.now(),
        name: values.name,
        material_type: values.material_type,
        quantity: values.quantity,
        unit: values.unit,
        supplier: values.supplier,
      };
      const updated = await updateRecord(recordId, {
        materials: [...(record.materials || []), newMaterial],
      });
      setRecord(updated);
      message.success('材料已添加');
      setAddMaterialModalVisible(false);
      materialForm.resetFields();
    } catch {
      message.error('添加材料失败');
    }
  };

  const sectionColumns = [
    {
      title: '类型',
      dataIndex: 'section_type',
      key: 'section_type',
      width: 120,
      render: (t: string) => <Tag color="blue">{t}</Tag>,
    },
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
      render: (t: string) => <Text strong className="[color:var(--aikg-text-primary)]!">{t}</Text>,
    },
    {
      title: '内容',
      dataIndex: 'content',
      key: 'content',
      ellipsis: true,
      render: (c: string) => c || '-',
    },
  ];

  const materialColumns = [
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      render: (t: string) => <Text strong className="[color:var(--aikg-text-primary)]!">{t}</Text>,
    },
    {
      title: '类型',
      dataIndex: 'material_type',
      key: 'material_type',
      width: 100,
      render: (t: string) => <Tag>{t}</Tag>,
    },
    {
      title: '数量',
      dataIndex: 'quantity',
      key: 'quantity',
      width: 100,
      render: (q: string) => q || '-',
    },
    {
      title: '单位',
      dataIndex: 'unit',
      key: 'unit',
      width: 80,
      render: (u: string) => u || '-',
    },
    {
      title: '供应商',
      dataIndex: 'supplier',
      key: 'supplier',
      width: 140,
      render: (s: string) => s || '-',
    },
  ];

  const tabItems = [
    {
      key: 'sections',
      label: '章节',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => setAddSectionModalVisible(true)}
            >
              添加章节
            </Button>
          </div>
          <Table
            dataSource={record?.sections || []}
            columns={sectionColumns}
            rowKey="id"
            size="small"
            pagination={false}
          />
        </div>
      ),
    },
    {
      key: 'materials',
      label: '材料',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => setAddMaterialModalVisible(true)}
            >
              添加材料
            </Button>
          </div>
          <Table
            dataSource={record?.materials || []}
            columns={materialColumns}
            rowKey="id"
            size="small"
            pagination={false}
          />
        </div>
      ),
    },
    {
      key: 'instrument_data',
      label: '仪器数据',
      children: (
        <div>
          {record?.instrument_data && record.instrument_data.length > 0 ? (
            <Table
              dataSource={record.instrument_data}
              columns={[
                { title: '仪器', dataIndex: 'instrument', key: 'instrument' },
                { title: '方法', dataIndex: 'method', key: 'method' },
                { title: '结果', dataIndex: 'result', key: 'result' },
              ]}
              rowKey="id"
              size="small"
              pagination={false}
            />
          ) : (
            <div className="text-center! p-10!">
              <Text type="secondary">暂无仪器数据</Text>
            </div>
          )}
        </div>
      ),
    },
    {
      key: 'versions',
      label: '版本历史',
      children: (
        <div className="text-center! p-10!">
          <Text type="secondary">版本历史功能开发中</Text>
        </div>
      ),
    },
  ];

  return (
    <div className="aikg-page-inner">
      <FrozenRegistryBanner />
      <Spin spinning={loading}>
        {/* Header */}
        <div className="mb-6!">
          <Button
            type="link"
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate('/experiments')}
            className="p-0! mb-2!"
          >
            返回列表
          </Button>
          <div className="flex! items-center! justify-between! flex-wrap! gap-3!">
            <div className="flex! items-center! gap-3!">
              <ExperimentOutlined className="[font-size:28px]! [color:var(--aikg-primary)]!" />
              <div>
                <Title level={4} className="m-0!">{record?.title}</Title>
                <Space className="mt-1!">
                  <Tag color={statusColors[record?.status || 'draft']}>
                    {statusLabels[record?.status || 'draft']}
                  </Tag>
                  <Text type="secondary">v{record?.version || 1}</Text>
                  {record?.experiment_date && (
                    <Text type="secondary">{new Date(record.experiment_date).toLocaleDateString()}</Text>
                  )}
                </Space>
              </div>
            </div>
            <Space>
              {record && statusWorkflow[record.status] && (
                <Button type="primary" onClick={handleStatusTransition}>
                  {workflowButtonLabels[record.status]}
                </Button>
              )}
            </Space>
          </div>
        </div>

        {/* Basic Info */}
        <Card className="[border-radius:12px]! mb-6!">
          <Descriptions size="small" column={{ xs: 1, sm: 2, md: 3 }}>
            <Descriptions.Item label="实验日期">
              {record?.experiment_date ? new Date(record.experiment_date).toLocaleDateString() : '-'}
            </Descriptions.Item>
            <Descriptions.Item label="版本">v{record?.version || 1}</Descriptions.Item>
            <Descriptions.Item label="创建时间">
              {record?.created_at ? new Date(record.created_at).toLocaleString() : '-'}
            </Descriptions.Item>
            <Descriptions.Item label="实验目的" span={3}>
              {record?.objective || '-'}
            </Descriptions.Item>
            <Descriptions.Item label="结论" span={3}>
              {record?.conclusion || '-'}
            </Descriptions.Item>
          </Descriptions>
        </Card>

        {/* Tabs */}
        <Card className="[border-radius:12px]!">
          <Tabs
            activeKey={activeTab}
            onChange={setActiveTab}
            items={tabItems}
            size="large"
          />
        </Card>
      </Spin>

      {/* Add Section Modal */}
      <Modal
        title="添加章节"
        open={addSectionModalVisible}
        onCancel={() => setAddSectionModalVisible(false)}
        onOk={() => sectionForm.submit()}
        okText="添加"
        cancelText="取消"
        centered
      >
        <Form form={sectionForm} layout="vertical" onFinish={handleAddSection}>
          <Form.Item
            name="section_type"
            label="章节类型"
            rules={[{ required: true, message: '请输入章节类型' }]}
          >
            <Select placeholder="选择章节类型">
              <Select.Option value="introduction">引言</Select.Option>
              <Select.Option value="procedure">实验步骤</Select.Option>
              <Select.Option value="results">结果</Select.Option>
              <Select.Option value="discussion">讨论</Select.Option>
              <Select.Option value="conclusion">结论</Select.Option>
              <Select.Option value="appendix">附录</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item
            name="title"
            label="标题"
            rules={[{ required: true, message: '请输入标题' }]}
          >
            <Input placeholder="章节标题" />
          </Form.Item>
          <Form.Item name="content" label="内容">
            <Input.TextArea rows={4} placeholder="章节内容..." />
          </Form.Item>
        </Form>
      </Modal>

      {/* Add Material Modal */}
      <Modal
        title="添加材料"
        open={addMaterialModalVisible}
        onCancel={() => setAddMaterialModalVisible(false)}
        onOk={() => materialForm.submit()}
        okText="添加"
        cancelText="取消"
        centered
      >
        <Form form={materialForm} layout="vertical" onFinish={handleAddMaterial}>
          <Form.Item
            name="name"
            label="名称"
            rules={[{ required: true, message: '请输入材料名称' }]}
          >
            <Input placeholder="材料名称" />
          </Form.Item>
          <Form.Item
            name="material_type"
            label="类型"
            rules={[{ required: true, message: '请选择材料类型' }]}
          >
            <Select placeholder="选择类型">
              <Select.Option value="reagent">试剂</Select.Option>
              <Select.Option value="solvent">溶剂</Select.Option>
              <Select.Option value="sample">样品</Select.Option>
              <Select.Option value="standard">标准品</Select.Option>
              <Select.Option value="consumable">耗材</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="quantity" label="数量">
            <Input placeholder="数量" />
          </Form.Item>
          <Form.Item name="unit" label="单位">
            <Input placeholder="例如：mg, mL, μL" />
          </Form.Item>
          <Form.Item name="supplier" label="供应商">
            <Input placeholder="供应商名称" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ExperimentDetail;
