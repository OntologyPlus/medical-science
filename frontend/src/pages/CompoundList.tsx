import { useClinicalTable } from '../hooks/useClinicalTable';
import { useSearchParams } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import React, { useState, useEffect, useCallback } from 'react';
import { App,
  Card,
  Tabs,
  Table,
  Button,
  Input,
  Modal,
  Form,
  Tag,
  Space,
  Spin,
  Typography,
  Select } from 'antd';
import {
  PlusOutlined,
  SearchOutlined,
  } from '@ant-design/icons';
import {
  listCompounds,
  createCompound,
  listSamples,
  createSample,
} from '../api/eln';
import type { Compound, Sample } from '../api/eln';
import FrozenRegistryBanner from '../components/FrozenRegistryBanner';

const { Text } = Typography;

const CompoundList: React.FC = () => {
  const { message } = App.useApp();
  const [params] = useSearchParams();
  const linkedQuery = params.get('q') ?? '';
  const [compounds, setCompounds] = useState<Compound[]>([]);
  const [samples, setSamples] = useState<Sample[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState('compounds');
  const [compoundSearch, setCompoundSearch] = useState(linkedQuery);
  const [addCompoundModalVisible, setAddCompoundModalVisible] = useState(false);
  const [addSampleModalVisible, setAddSampleModalVisible] = useState(false);
  const [compoundForm] = Form.useForm();
  const [sampleForm] = Form.useForm();

  const loadData = useCallback(async () => {
    try {
      const [compoundsData, samplesData] = await Promise.all([
        listCompounds(linkedQuery ? { search: linkedQuery } : undefined),
        listSamples(),
      ]);
      setCompounds(compoundsData);
      setSamples(samplesData);
    } catch {
      message.error('加载数据失败');
    } finally {
      setLoading(false);
    }
  }, [linkedQuery, message]);

  useEffect(() => {
    setCompoundSearch(linkedQuery);
    loadData();
  }, [linkedQuery, loadData]);

  const handleCreateCompound = async (values: {
    compound_id: string;
    name: string;
    smiles?: string;
    molecular_formula?: string;
    molecular_weight?: number;
  }) => {
    try {
      await createCompound(values);
      message.success('化合物创建成功');
      setAddCompoundModalVisible(false);
      compoundForm.resetFields();
      loadData();
    } catch {
      message.error('创建化合物失败');
    }
  };

  const handleCreateSample = async (values: {
    sample_id: string;
    name: string;
    sample_type?: string;
    batch_number?: string;
    quantity?: number;
    unit?: string;
    storage_location?: string;
  }) => {
    try {
      await createSample(values);
      message.success('样品创建成功');
      setAddSampleModalVisible(false);
      sampleForm.resetFields();
      loadData();
    } catch {
      message.error('创建样品失败');
    }
  };

  const filteredCompounds = compounds.filter((c) => {
    if (!compoundSearch) return true;
    const q = compoundSearch.toLowerCase();
    return (
      c.name.toLowerCase().includes(q) ||
      (c.smiles && c.smiles.toLowerCase().includes(q)) ||
      c.compound_id.toLowerCase().includes(q)
    );
  });

  const { tableProps, preferences } = useClinicalTable('compounds', [
    ['compound_id', '化合物ID'], ['name', '名称'], ['smiles', 'SMILES'], ['molecular_formula', '分子式'], ['molecular_weight', '分子量'], ['status', '状态'], ['actions', '操作'],
  ]);

  const compoundColumns = [
    {
      title: '化合物ID',
      dataIndex: 'compound_id',
      key: 'compound_id',
      width: 120,
      render: (t: string) => <Text code>{t}</Text>,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      ellipsis: true,
      render: (t: string) => <Text strong className="[color:var(--aikg-text-primary)]!">{t}</Text>,
    },
    {
      title: 'SMILES',
      dataIndex: 'smiles',
      key: 'smiles',
      ellipsis: true,
      render: (t: string) => (
        <Text className="[font-family:monospace]! text-xs!">{t || '-'}</Text>
      ),
    },
    {
      title: '分子式',
      dataIndex: 'molecular_formula',
      key: 'molecular_formula',
      width: 120,
      render: (t: string) => t || '-',
    },
    {
      title: '分子量',
      dataIndex: 'molecular_weight',
      key: 'molecular_weight',
      width: 100,
      render: (v: number) => v ? v.toFixed(2) : '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 80,
      render: (s: string) => <Tag color={s === 'active' ? 'green' : 'default'}>{s || '-'}</Tag>,
    },
    {
      title: '操作',
      key: 'actions',
      width: 80,
      render: () => (
        <Button type="link" size="small">详情</Button>
      ),
    },
  ];

  const sampleColumns = [
    {
      title: '样品ID',
      dataIndex: 'sample_id',
      key: 'sample_id',
      width: 120,
      render: (t: string) => <Text code>{t}</Text>,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      ellipsis: true,
      render: (t: string) => <Text strong className="[color:var(--aikg-text-primary)]!">{t}</Text>,
    },
    {
      title: '类型',
      dataIndex: 'sample_type',
      key: 'sample_type',
      width: 100,
      render: (t: string) => t ? <Tag>{t}</Tag> : '-',
    },
    {
      title: '批号',
      dataIndex: 'batch_number',
      key: 'batch_number',
      width: 120,
      render: (t: string) => t || '-',
    },
    {
      title: '数量',
      dataIndex: 'quantity',
      key: 'quantity',
      width: 80,
      render: (q: number) => q ?? '-',
    },
    {
      title: '单位',
      dataIndex: 'unit',
      key: 'unit',
      width: 60,
      render: (u: string) => u || '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 80,
      render: (s: string) => <Tag color={s === 'available' ? 'green' : s === 'expired' ? 'red' : 'default'}>{s || '-'}</Tag>,
    },
    {
      title: '存储位置',
      dataIndex: 'storage_location',
      key: 'storage_location',
      width: 140,
      render: (t: string) => t || '-',
    },
  ];

  const tabItems = [
    {
      key: 'compounds',
      label: '化合物',
      children: (
        <div>
          <div className="flex! justify-between! items-center! mb-4! flex-wrap! gap-3!">
            <Input
              placeholder="搜索名称 / SMILES / ID..."
              prefix={<SearchOutlined />}
              value={compoundSearch}
              onChange={(e) => setCompoundSearch(e.target.value)}
              allowClear
              className="[width:300px]!"
            />
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => setAddCompoundModalVisible(true)}
            >
              新建化合物
            </Button>
          </div>
          {preferences}
          <Table sticky size={tableProps.size} className={tableProps.className}
            dataSource={filteredCompounds}
            columns={compoundColumns.filter(column => tableProps.isVisible(column.key))}
            rowKey="id"

            pagination={{ pageSize: 10, showSizeChanger: true }}
          />
        </div>
      ),
    },
    {
      key: 'samples',
      label: '样品',
      children: (
        <div>
          <div className="flex! justify-end! mb-4!">
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => setAddSampleModalVisible(true)}
            >
              新建样品
            </Button>
          </div>
          <Table
            dataSource={samples}
            columns={sampleColumns}
            rowKey="id"
            size="small"
            pagination={{ pageSize: 10, showSizeChanger: true }}
          />
        </div>
      ),
    },
  ];

  return (
    <div className="aikg-page-inner">
      <FrozenRegistryBanner />
      {/* Header */}
      <PageHeader title="化合物与样品" description="统一查询化合物信息、样品与关联记录。" eyebrow="数据登记" />

      {/* Tabs */}
      <Card className="[border-radius:12px]!">
        <Spin spinning={loading}>
          <Tabs
            activeKey={activeTab}
            onChange={setActiveTab}
            items={tabItems}
            size="large"
          />
        </Spin>
      </Card>

      {/* Add Compound Modal */}
      <Modal
        title="新建化合物"
        open={addCompoundModalVisible}
        onCancel={() => setAddCompoundModalVisible(false)}
        onOk={() => compoundForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={compoundForm} layout="vertical" onFinish={handleCreateCompound}>
          <Form.Item
            name="compound_id"
            label="化合物ID"
            rules={[{ required: true, message: '请输入化合物ID' }]}
          >
            <Input placeholder="例如：CPD-001" />
          </Form.Item>
          <Form.Item
            name="name"
            label="名称"
            rules={[{ required: true, message: '请输入名称' }]}
          >
            <Input placeholder="化合物名称" />
          </Form.Item>
          <Form.Item name="smiles" label="SMILES">
            <Input placeholder="SMILES 字符串" />
          </Form.Item>
          <Form.Item name="molecular_formula" label="分子式">
            <Input placeholder="例如：C17H19N3O3" />
          </Form.Item>
          <Form.Item name="molecular_weight" label="分子量">
            <Input type="number" placeholder="分子量" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Add Sample Modal */}
      <Modal
        title="新建样品"
        open={addSampleModalVisible}
        onCancel={() => setAddSampleModalVisible(false)}
        onOk={() => sampleForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={sampleForm} layout="vertical" onFinish={handleCreateSample}>
          <Form.Item
            name="sample_id"
            label="样品ID"
            rules={[{ required: true, message: '请输入样品ID' }]}
          >
            <Input placeholder="例如：SAM-001" />
          </Form.Item>
          <Form.Item
            name="name"
            label="名称"
            rules={[{ required: true, message: '请输入名称' }]}
          >
            <Input placeholder="样品名称" />
          </Form.Item>
          <Form.Item name="sample_type" label="样品类型">
            <Select placeholder="选择类型">
              <Select.Option value="reference">对照品</Select.Option>
              <Select.Option value="test">测试样品</Select.Option>
              <Select.Option value="intermediate">中间体</Select.Option>
              <Select.Option value="bulk">原料</Select.Option>
            </Select>
          </Form.Item>
          <Form.Item name="batch_number" label="批号">
            <Input placeholder="批号" />
          </Form.Item>
          <Space size="middle">
            <Form.Item name="quantity" label="数量" className="mb-0!">
              <Input type="number" placeholder="数量" />
            </Form.Item>
            <Form.Item name="unit" label="单位" className="mb-0!">
              <Input placeholder="mg, g, mL" className="[width:100px]!" />
            </Form.Item>
          </Space>
          <Form.Item name="storage_location" label="存储位置">
            <Input placeholder="例如：冰箱A-2层-3号" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default CompoundList;
