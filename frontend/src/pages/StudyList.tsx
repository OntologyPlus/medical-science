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
  Select,
  Tag,
  Badge,
  Typography,
  Spin,
  Empty,
  Dropdown,
  type MenuProps } from 'antd';
import {
  PlusOutlined,
  AppstoreOutlined,
  UnorderedListOutlined,
  MoreOutlined,
  SearchOutlined,
  DeleteOutlined,
  ExperimentOutlined,
} from '@ant-design/icons';
import * as studyApi from '../api/monitoring';
import type { Study } from '../api/types';
import { studyStatusLabels as statusLabels } from '../lib/constants/study';

const { Text } = Typography;
const { Option } = Select;

const phaseOptions = ['I期', 'I/II期', 'II期', 'II/III期', 'III期', 'IV期'];
const badgeStatuses: Record<string, 'success' | 'processing' | 'default' | 'error' | 'warning'> = { active: 'processing', completed: 'success', suspended: 'warning', terminated: 'error' };
const diseaseOptions = ['肿瘤', '心血管', '神经', '内分泌', '呼吸', '消化', '免疫', '血液', '其他'];

const StudyList: React.FC = () => {
  const { message, modal } = App.useApp();
  const { data: studies = [], isPending: loading, isError: loadError, refetch: loadStudies } = useQuery({ queryKey: ['studies'], queryFn: studyApi.listStudies });
  const [createModalVisible, setCreateModalVisible] = useState(false);
  const [form] = Form.useForm();
  const [searchText, setSearchText] = useState('');
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [filterDisease, setFilterDisease] = useState<string | undefined>();
  const [filterPhase, setFilterPhase] = useState<string | undefined>();
  const [filterStatus, setFilterStatus] = useState<string | undefined>();

  const handleCreate = async (values: {
    name: string;
    disease_area: string;
    phase: string;
    design?: string;
    blind_status?: string;
  }) => {
    try {
      await studyApi.createStudy({
        name: values.name,
        disease_area: values.disease_area,
        phase: values.phase,
        status: 'planning',
        subject_count: 0,
      });
      message.success('研究创建成功');
      setCreateModalVisible(false);
      form.resetFields();
      loadStudies();
    } catch {
      message.error('创建研究失败');
    }
  };

  const handleDelete = async (id: number, e: React.MouseEvent) => {
    e.stopPropagation();
    modal.confirm({
      title: '确认删除',
      content: '删除后将无法恢复，确定要删除此研究吗？',
      okButtonProps: { danger: true },
      onOk: async () => {
        try {
          await studyApi.deleteStudy(id);
          message.success('研究已删除');
          loadStudies();
        } catch {
          message.error('删除研究失败');
        }
      },
    });
  };

  const getActions = (study: Study): MenuProps['items'] => [
    {
      key: 'delete',
      icon: <DeleteOutlined />,
      label: '删除',
      danger: true,
      onClick: (e) => handleDelete(study.id, e.domEvent as unknown as React.MouseEvent),
    },
  ];

  const filteredStudies = studies.filter((s) => {
    if (!s.name.toLowerCase().includes(searchText.trim().toLowerCase())) return false;
    if (filterDisease && s.disease_area !== filterDisease) return false;
    if (filterPhase && s.phase !== filterPhase) return false;
    if (filterStatus && (s.status === 'planning' ? 'planned' : s.status) !== filterStatus) return false;
    return true;
  });

  return (
    <div className="aikg-page-inner aikg-page-inner--narrow">
      <PageHeader title="医学监察" eyebrow="医学业务" description="按研究组织医学监察工作，持续关注受试者安全与研究进展。" actions={
        <Button type="primary" icon={<PlusOutlined />} onClick={() => setCreateModalVisible(true)}>新建研究</Button>
      } />
      {/* Filters */}
      <div className="aikg-toolbar aikg-filterbar">
        <Input prefix={<SearchOutlined />} placeholder="搜索研究名称" aria-label="搜索研究" allowClear value={searchText} onChange={e => setSearchText(e.target.value)} className="[width:240px]!" />
        <Select
          allowClear
          placeholder="疾病领域"
          className="[width:140px]!"
          value={filterDisease}
          onChange={setFilterDisease}
          options={diseaseOptions.map((d) => ({ value: d, label: d }))}
        />
        <Select
          allowClear
          placeholder="试验阶段"
          className="[width:120px]!"
          value={filterPhase}
          onChange={setFilterPhase}
          options={phaseOptions.map((p) => ({ value: p, label: p }))}
        />
        <Select
          allowClear
          placeholder="状态"
          className="[width:120px]!"
          value={filterStatus}
          onChange={setFilterStatus}
          options={Object.entries(statusLabels).map(([k, v]) => ({ value: k, label: v }))}
        />
              <div className="flex! gap-2!">
          <Button aria-label="网格视图" aria-pressed={viewMode === 'grid'} type={viewMode === 'grid' ? 'primary' : 'default'} icon={<AppstoreOutlined />} onClick={() => setViewMode('grid')} />
          <Button aria-label="列表视图" aria-pressed={viewMode === 'list'} type={viewMode === 'list' ? 'primary' : 'default'} icon={<UnorderedListOutlined />} onClick={() => setViewMode('list')} />
        </div>
      </div>

      {loadError && <Alert type="error" showIcon title="加载研究失败" description="暂时无法获取数据，请稍后重试。" className="mb-5!" action={<Button onClick={() => void loadStudies()}>重试</Button>} />}
      <Spin spinning={loading}>
        {loadError ? null : filteredStudies.length === 0 ? (
          <div className="aikg-empty-panel"><Empty description={searchText || filterDisease || filterPhase || filterStatus ? '没有匹配的研究，请调整筛选条件' : '暂无研究，创建研究以开始医学监察'} /></div>
        ) : (
          <div className={`aikg-collection-grid${viewMode === 'list' ? ' aikg-collection-grid--list' : ''}`}>
            {filteredStudies.map(study => (
              <article key={study.id} className="aikg-collection-card">
                <div className="aikg-collection-card__top">
                  <span className="aikg-collection-icon"><ExperimentOutlined /></span>
                  <Dropdown menu={{ items: getActions(study) }} trigger={['click']}><Button type="text" size="small" aria-label={`管理研究：${study.name}`} icon={<MoreOutlined />} /></Dropdown>
                </div>
                <Link className="aikg-collection-card__title" to={`/studies/${study.id}`}>{study.name}</Link>
                <div className="aikg-collection-card__meta mb-5!">
                  <Tag>{study.disease_area || '未分类'}</Tag><Tag color="blue">{study.phase}</Tag>
                  <Badge status={badgeStatuses[study.status] || 'default'} text={statusLabels[study.status === 'planning' ? 'planned' : study.status] || study.status} />
                </div>
                <div className="aikg-collection-card__meta"><span>受试者 <Text strong>{study.subject_count ?? 0}</Text> 人</span></div>
              </article>
            ))}
          </div>
        )}
      </Spin>

      {/* Create Modal */}
      <Modal
        title="新建临床研究"
        open={createModalVisible}
        onCancel={() => setCreateModalVisible(false)}
        onOk={() => form.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={520}
      >
        <Form form={form} layout="vertical" onFinish={handleCreate}>
          <Form.Item
            name="name"
            label="研究名称"
            rules={[{ required: true, message: '请输入研究名称' }]}
          >
            <Input placeholder="例如：XX药物III期多中心随机对照试验" />
          </Form.Item>
          <Form.Item
            name="disease_area"
            label="疾病领域"
            rules={[{ required: true, message: '请选择疾病领域' }]}
          >
            <Select placeholder="选择疾病领域">
              {diseaseOptions.map(d => <Option key={d} value={d}>{d}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item
            name="phase"
            label="试验阶段"
            rules={[{ required: true, message: '请选择试验阶段' }]}
          >
            <Select placeholder="选择阶段">
              {phaseOptions.map(p => <Option key={p} value={p}>{p}</Option>)}
            </Select>
          </Form.Item>
          <Form.Item name="design" label="试验设计">
            <Input placeholder="例如：随机、双盲、安慰剂对照、多中心" />
          </Form.Item>
          <Form.Item name="blind_status" label="盲法">
            <Select placeholder="选择盲法">
              <Option value="双盲">双盲</Option>
              <Option value="单盲">单盲</Option>
              <Option value="开放">开放标签</Option>
            </Select>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default StudyList;
