import { useQuery } from '@tanstack/react-query';
import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import PageHeader from '../components/PageHeader';
import { App,
  Alert,
  Button,
  Modal,
  Form,
  Input,
  Typography,
  Spin,
  Empty,
  Dropdown,
  Select,
  type MenuProps } from 'antd';
import {
  PlusOutlined,
  AppstoreOutlined,
  UnorderedListOutlined,
  MoreOutlined,
  SearchOutlined,
  BookOutlined,
  EditOutlined,
  DeleteOutlined,
} from '@ant-design/icons';
import * as notebookApi from '../api/notebook';
import type { Notebook, CreateNotebookData } from '../api/types';

const { Text } = Typography;


const NotebookList: React.FC = () => {
  const { message, modal } = App.useApp();
  const { data: notebooks = [], isPending: loading, isError: loadError, refetch: loadNotebooks } = useQuery({ queryKey: ['notebooks'], queryFn: notebookApi.getList });
  const [createModalVisible, setCreateModalVisible] = useState(false);
  const [form] = Form.useForm();
  const [searchText, setSearchText] = useState('');
  const [sortOrder, setSortOrder] = useState('newest');
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');

  const handleCreate = async (values: CreateNotebookData) => {
    try {
      await notebookApi.create(values);
      message.success('笔记本创建成功');
      setCreateModalVisible(false);
      form.resetFields();
      loadNotebooks();
    } catch {
      message.error('创建笔记本失败');
    }
  };

  const handleDelete = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    modal.confirm({
      title: '确认删除',
      content: '删除后将无法恢复，确定要删除此笔记本吗？',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          await notebookApi.remove(id);
          message.success('笔记本已删除');
          loadNotebooks();
        } catch {
          message.error('删除笔记本失败');
        }
      },
    });
  };

  const getActions = (notebook: Notebook): MenuProps['items'] => [
    {
      key: 'edit',
      icon: <EditOutlined />,
      label: '重命名',
      onClick: (e) => {
        e.domEvent.stopPropagation();
        let inputValue = notebook.name;
        modal.confirm({
          title: '重命名笔记本',
          content: (
            <Input
              defaultValue={notebook.name}
              onChange={(e) => { inputValue = e.target.value; }}
            />
          ),
          onOk: async () => {
            if (inputValue.trim()) {
              try {
                await notebookApi.update(notebook.id, { name: inputValue.trim() });
                message.success('更新成功');
                loadNotebooks();
              } catch {
                message.error('更新失败');
              }
            }
          },
        });
      },
    },
    {
      key: 'delete',
      icon: <DeleteOutlined />,
      label: '删除',
      danger: true,
      onClick: (e) => handleDelete(notebook.id, e.domEvent as unknown as React.MouseEvent),
    },
  ];

  const visibleNotebooks = notebooks.filter(n => `${n.name} ${n.description || ''} ${n.disease_area || ''}`.toLowerCase().includes(searchText.trim().toLowerCase())).sort((a, b) => sortOrder === 'name' ? a.name.localeCompare(b.name, 'zh-CN') : sortOrder === 'oldest' ? Date.parse(a.created_at) - Date.parse(b.created_at) : Date.parse(b.created_at) - Date.parse(a.created_at));

  return (
    <div className="aikg-page-inner aikg-page-inner--narrow">
      <PageHeader title="知识库" eyebrow="工作空间" description="整理研究资料、沉淀医学知识，让每个结论都有据可循。" actions={
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateModalVisible(true)}>新建笔记本</Button>
      } />
      <div className="aikg-toolbar">
        <div className="aikg-toolbar__group">
          <Input prefix={<SearchOutlined />} placeholder="搜索名称、描述或疾病领域" aria-label="搜索笔记本" allowClear value={searchText} onChange={e => setSearchText(e.target.value)} className="[width:280px]!" />
          <Select aria-label="笔记本排序" value={sortOrder} onChange={setSortOrder} className="[width:140px]!" options={[{ value: 'newest', label: '最新创建' }, { value: 'oldest', label: '最早创建' }, { value: 'name', label: '名称排序' }]} />
          <Text type="secondary">共 {visibleNotebooks.length} 个笔记本</Text>
        </div>
        <div className="aikg-toolbar__group [width:auto]!">
          <Button aria-label="网格视图" aria-pressed={viewMode === 'grid'} type={viewMode === 'grid' ? 'primary' : 'default'} icon={<AppstoreOutlined />} onClick={() => setViewMode('grid')} />
          <Button aria-label="列表视图" aria-pressed={viewMode === 'list'} type={viewMode === 'list' ? 'primary' : 'default'} icon={<UnorderedListOutlined />} onClick={() => setViewMode('list')} />
        </div>
      </div>
      {loadError && <Alert type="error" showIcon title="加载笔记本失败" description="暂时无法获取数据，请稍后重试。" className="mb-5!" action={<Button onClick={() => void loadNotebooks()}>重试</Button>} />}
      <Spin spinning={loading}>
        {loadError ? null : visibleNotebooks.length === 0 ? (
          <div className="aikg-empty-panel">
            <Empty description={searchText ? '没有匹配的笔记本，试试其他关键词' : '创建第一个笔记本，开始整理医学资料'} />
            {!searchText && <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateModalVisible(true)}>新建笔记本</Button>}
          </div>
        ) : (
          <div className={`aikg-collection-grid${viewMode === 'list' ? ' aikg-collection-grid--list' : ''}`}>
            {visibleNotebooks.map(notebook => (
              <article key={notebook.id} className="aikg-collection-card">
                <div className="aikg-collection-card__top">
                  <span className="aikg-collection-icon"><BookOutlined /></span>
                  <Dropdown menu={{ items: getActions(notebook) }} trigger={['click']}>
                    <Button type="text" size="small" aria-label={`管理笔记本：${notebook.name}`} icon={<MoreOutlined />} />
                  </Dropdown>
                </div>
                <Link className="aikg-collection-card__title" to={`/notebook/${notebook.id}`}>{notebook.name}</Link>
                <p className="aikg-collection-card__description">{notebook.description || '添加文档与研究资料，构建专属知识空间。'}</p>
                <div className="aikg-collection-card__meta">
                  {notebook.disease_area && <span className="aikg-badge aikg-badge--primary">{notebook.disease_area}</span>}
                  <span>创建于 {new Date(notebook.created_at).toLocaleDateString('zh-CN')}</span>
                </div>
              </article>
            ))}
          </div>
        )}
      </Spin>

      {/* Create Modal */}
      <Modal
        title="新建笔记本"
        open={createModalVisible}
        onCancel={() => setCreateModalVisible(false)}
        onOk={() => form.submit()}
        okText="创建"
        cancelText="取消"
        centered
      >
        <Form form={form} layout="vertical" onFinish={handleCreate}>
          <Form.Item
            name="name"
            label="笔记本名称"
            rules={[{ required: true, message: '请输入笔记本名称' }]}
          >
            <Input placeholder="例如：XX药物临床研究笔记" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={3} placeholder="简要描述此笔记本的用途..." />
          </Form.Item>
          <Form.Item name="disease_area" label="疾病领域">
            <Input placeholder="例如：肿瘤、心血管、神经..." />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default NotebookList;
