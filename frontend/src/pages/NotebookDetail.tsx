import { useState, useEffect, useRef } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import {
  Typography,
  Space,
  Button,
  Avatar,
  Tag,
  Spin,
  App, Tabs, Skeleton,
  Modal,
  Form,
  Input,
  Select,
  Tooltip,
  List,
} from 'antd';
import {
  ArrowLeftOutlined,
  TeamOutlined,
  PlusOutlined,
  DeleteOutlined,
  FileTextOutlined,
  ClockCircleOutlined,
  SoundOutlined,
  UploadOutlined,
  SafetyCertificateOutlined,
  BookOutlined,
} from '@ant-design/icons';
import SourcePanel from '../components/SourcePanel';
import ChatPanel, { type CitationTarget } from '../components/ChatPanel';
import WorkbenchPanels, { type WorkbenchPane } from '../components/WorkbenchPanels';
import EmptyState from '../components/EmptyState';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import DocumentViewer from '../components/DocumentViewer';
import TimelineView from '../components/TimelineView';
import AudioPlayer from '../components/AudioPlayer';
import CompletenessPanel from '../components/CompletenessPanel';
import WikiPanel from '../components/WikiPanel';
import * as notebookApi from '../api/notebook';
import * as chatApi from '../api/chat';
import * as aiApi from '../api/ai';
import * as documentApi from '../api/document';
import type { Document, ChatSession, ChatSessionDetail, ChatMessage, TimelineEvent } from '../api/types';

const { Title, Text } = Typography;

export default function NotebookDetailRoute() {
  const { id } = useParams<{ id: string }>();
  const [params] = useSearchParams();
  return <NotebookDetail key={`${id}:${params}`} notebookId={Number(id)} params={params} />;
}

function NotebookDetail({ notebookId, params }: { notebookId: number; params: URLSearchParams }) {
  const navigate = useNavigate();
  const { message: antMessage } = App.useApp();
  const queryClient = useQueryClient();
  const { data: notebook, isPending: loading, refetch: loadNotebook } = useQuery({
    queryKey: ['notebook', notebookId], queryFn: () => notebookApi.getDetail(notebookId),
  });
  const { data: sessions = [], isPending: sessionsLoading, refetch: loadSessions } = useQuery({
    queryKey: ['notebook-sessions', notebookId], queryFn: () => chatApi.listSessions(notebookId),
  });
  const [sessionId, setSessionId] = useState<number>();
  const currentSession = sessions.find(session => session.id === sessionId) ?? sessions[0] ?? null;
  const [creatingSession, setCreatingSession] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const activeStream = useRef<AbortController>(null);

  const wikiPageId = Number(params.get('wiki')) || undefined;
  const documentId = Number(params.get('document'));
  const [activePanel, setActivePanel] = useState<WorkbenchPane>(documentId || wikiPageId ? 'inspector' : 'main');
  const [activeInspector, setActiveInspector] = useState(wikiPageId ? 'wiki' : 'document');
  const [documentTarget, setDocumentTarget] = useState<CitationTarget | null>(
    documentId ? { documentId, page: Number(params.get('page')) || undefined } : null,
  );
  const [timelineEvents, setTimelineEvents] = useState<TimelineEvent[]>([]);
  const [timelineLoading, setTimelineLoading] = useState(false);
  const [addMemberModalVisible, setAddMemberModalVisible] = useState(false);
  const [addMemberForm] = Form.useForm();
  const { data: audioList = [], isFetching: loadingAudioList, refetch: loadAudio } = useQuery({
    queryKey: ['notebook', notebookId, 'audio'],
    queryFn: () => aiApi.listAudio(notebookId),
    enabled: activeInspector === 'audio',
  });
  const [audioLoading, setAudioLoading] = useState(false);
  const [activeAudioIndex, setActiveAudioIndex] = useState(0);
  const [notebookSummary, setNotebookSummary] = useState('');
  const [summaryLoading, setSummaryLoading] = useState(false);

  const currentId = sessionId ?? currentSession?.id;
  const sessionQuery = useQuery({
    queryKey: ['notebook-session', notebookId, currentId],
    queryFn: () => chatApi.getSession(notebookId, currentId!),
    enabled: currentId != null,
  });
  const messages = sessionQuery.data?.messages ?? [];
  const chatLoading = creatingSession || (currentId != null && sessionQuery.isPending);

  useEffect(() => {
    if (sessionQuery.isError) void antMessage.error('加载会话失败');
  }, [sessionQuery.isError, antMessage]);

  useEffect(() => () => activeStream.current?.abort(), []);

  const handleCreateSession = async () => {
    setCreatingSession(true);
    try {
      const session = await chatApi.createSession(notebookId);
      queryClient.setQueryData<ChatSessionDetail>(['notebook-session', notebookId, session.id], { ...session, messages: [] });
      setSessionId(session.id);
      void loadSessions();
    } catch {
      void antMessage.error('创建会话失败');
    } finally {
      setCreatingSession(false);
    }
  };

  const handleSendMessage = async (content: string) => {
    if (activeStream.current) return;
    const controller = new AbortController();
    activeStream.current = controller;
    const assistantId = Date.now() + 1;
    const created_at = new Date().toISOString();
    setStreaming(true);
    let activeSessionId: number | undefined = currentSession?.id;
    let newSession: ChatSession | undefined;
    let pendingTokens = '';
    let rafId: number | null = null;

    const patchMessages = (updater: (items: ChatMessage[]) => ChatMessage[]) => {
      if (activeSessionId == null) return;
      queryClient.setQueryData<ChatSessionDetail>(['notebook-session', notebookId, activeSessionId], prev => ({
        id: activeSessionId!,
        created_at: prev?.created_at ?? created_at,
        title: prev?.title,
        messages: updater(prev?.messages ?? []),
      }));
    };
    const updateReply = (update: (reply: ChatMessage) => ChatMessage) => {
      patchMessages(items => items.map(item => item.id === assistantId ? update(item) : item));
    };
    const flushTokens = () => {
      if (rafId !== null) {
        cancelAnimationFrame(rafId);
        rafId = null;
      }
      if (!pendingTokens) return;
      const chunk = pendingTokens;
      pendingTokens = '';
      updateReply(reply => ({ ...reply, content: reply.content + chunk }));
    };

    try {
      const session = currentSession ?? (newSession = await chatApi.createSession(notebookId));
      activeSessionId = session.id;
      if (controller.signal.aborted) return;
      if (newSession) {
        queryClient.setQueryData<ChatSessionDetail>(['notebook-session', notebookId, session.id], { ...session, messages: [] });
        setSessionId(session.id);
      }
      patchMessages(items => [
        ...items,
        { id: assistantId - 1, role: 'user', content, created_at },
        { id: assistantId, role: 'assistant', content: '', created_at },
      ]);
      for await (const token of chatApi.sendMessage(notebookId, session.id, content,
        sources => updateReply(reply => ({ ...reply, sources })), controller.signal)) {
        pendingTokens += token;
        if (rafId === null) {
          rafId = requestAnimationFrame(flushTokens);
        }
      }
      flushTokens();
    } catch {
      flushTokens();
      if (!controller.signal.aborted) void antMessage.error('发送消息失败');
    } finally {
      flushTokens();
      patchMessages(items => items.filter(item => item.id !== assistantId || !!item.content));
      setStreaming(false);
      activeStream.current = null;
      if (newSession) void loadSessions();
    }
  };

  const openInspector = (tab: string) => {
    setActiveInspector(tab);
    setActivePanel('inspector');
  };
  const viewDocument = (target: CitationTarget) => {
    setDocumentTarget(target);
    openInspector('document');
  };

  const handleGenerateTimeline = async () => {
    openInspector('timeline');
    setTimelineLoading(true);
    try {
      setTimelineEvents((await aiApi.generateTimeline(notebookId)).events);
    } catch {
      void antMessage.error('生成时间线失败');
    } finally {
      setTimelineLoading(false);
    }
  };

  const handleAddMember = async (values: { user_id: number; role: string }) => {
    try {
      await notebookApi.addMember(notebookId, values);
      antMessage.success('成员添加成功');
      setAddMemberModalVisible(false);
      addMemberForm.resetFields();
      loadNotebook();
    } catch {
      antMessage.error('添加成员失败');
    }
  };

  if (loading) {
    return (
      <div className="aikg-page-inner" aria-label="知识库加载中"><Skeleton active paragraph={{ rows: 8 }} /></div>
    );
  }

  if (!notebook) {
    return (
      <div className="p-6!">
        <Title level={3}>笔记本不存在</Title>
        <Button onClick={() => navigate('/')}>返回首页</Button>
      </div>
    );
  }

  return (
    <div className="aikg-workbench">
      {/* ====== Header ====== */}
      <div className="aikg-workbench__header">
        <Space size="middle">
          <Button type="text" aria-label="返回知识库" icon={<ArrowLeftOutlined />} onClick={() => navigate('/notebooks')} />
          <Title level={4} className="m-0! [font-size:18px]!">{notebook.name}</Title>
          {notebook.disease_area && <Tag color="blue">{notebook.disease_area}</Tag>}
          <Tooltip title="成员管理">
            <Button type="text" size="small" aria-label="成员管理" icon={<TeamOutlined />} onClick={() => openInspector('members')}>
              {notebook.members?.length || 0}
            </Button>
          </Tooltip>
        </Space>

        <Space size="small">
          <Button size="small" icon={<UploadOutlined />} onClick={() => {
            const input = document.createElement('input');
            input.type = 'file';
            input.multiple = true;
            input.onchange = async (e) => {
              const files = (e.target as HTMLInputElement).files;
              if (files) {
                try {
                  await documentApi.upload(notebookId, Array.from(files));
                  antMessage.success('文档上传成功');
                  loadNotebook();
                } catch {
                  antMessage.error('上传失败');
                }
              }
            };
            input.click();
          }}>
            上传
          </Button>
          <Button size="small" icon={<FileTextOutlined />} onClick={async () => {
            setSummaryLoading(true);
            openInspector('summary');
            try {
              const result = await aiApi.generateSummary(notebookId);
              setNotebookSummary(result.summary);
            } catch {
              antMessage.error('生成摘要失败');
            } finally {
              setSummaryLoading(false);
            }
          }}>
            摘要
          </Button>
          <Button size="small" icon={<ClockCircleOutlined />} onClick={handleGenerateTimeline}>
            时间线
          </Button>
          <Button size="small" icon={<SoundOutlined />} onClick={async () => {
            setAudioLoading(true);
            openInspector('audio');
            try {
              await aiApi.generateAudio(notebookId);
              await loadAudio();
              setActiveAudioIndex(0);
            } catch {
              antMessage.error('生成音频失败');
            } finally {
              setAudioLoading(false);
            }
          }}>
            音频
          </Button>
          <Tooltip title="完整性检查">
            <Button size="small" icon={<SafetyCertificateOutlined />} onClick={() => {
              openInspector('completeness');
            }}>
              完整性
            </Button>
          </Tooltip>
          <Button size="small" onClick={() => navigate(`/literature?notebook=${notebookId}`)}>文献</Button>
          <Button size="small" icon={<BookOutlined />} onClick={() => openInspector('wiki')}>
            知识库
          </Button>
        </Space>
      </div>

      <WorkbenchPanels id="notebook" active={activePanel} onChange={setActivePanel}
        labels={{ sources: '资料来源', main: '知识问答', inspector: '详情面板' }}
        sources={<SourcePanel notebookId={notebookId} documents={notebook.documents ?? []} loading={false} selectedDocId={documentTarget?.documentId ?? null}
          onSelectDocument={(doc: Document) => viewDocument({ documentId: doc.id })} />}
        main={<ChatPanel sessions={sessions} currentSession={currentSession} messages={messages}
          loading={chatLoading || sessionsLoading} streaming={streaming} onCreateSession={handleCreateSession}
          onSelectSession={id => { if (id !== currentId) setSessionId(id); }} onSendMessage={handleSendMessage} onStop={() => activeStream.current?.abort()}
          onViewDocument={viewDocument} />}
        inspector={<Tabs className="aikg-inspector" size="small" activeKey={activeInspector} onChange={setActiveInspector} items={[
          { key: 'document', label: '原文', children: <>
<DocumentViewer notebookId={notebookId} documentId={documentTarget?.documentId ?? null} citation={documentTarget} />
          </> },
          { key: 'wiki', label: 'Wiki', children: <>
<WikiPanel notebookId={notebookId} initialPageId={wikiPageId} />
          </> },
          { key: 'summary', label: '摘要', children: <>
<Spin spinning={summaryLoading}>
          {notebookSummary ? (
            <Typography.Paragraph className="text-base! [line-height:1.8]! whitespace-pre-wrap!">
              {notebookSummary}
            </Typography.Paragraph>
          ) : (
            !summaryLoading && <Text type="secondary">暂无摘要</Text>
          )}
        </Spin>
          </> },
          { key: 'timeline', label: '时间线', children: <>
<Spin spinning={timelineLoading}>{timelineEvents.length ? <TimelineView events={timelineEvents} /> : <EmptyState description="尚无时间线"><Button onClick={handleGenerateTimeline}>生成时间线</Button></EmptyState>}</Spin>
          </> },
          { key: 'completeness', label: '完整性', children: <>
<CompletenessPanel notebookId={notebookId} />
          </> },
          { key: 'audio', label: '音频', children: <>
<Spin spinning={audioLoading || loadingAudioList}>
          {audioList.length > 1 && (
            <div className="mb-3!">
              <Text type="secondary" className="mb-2! block!">选择音频：</Text>
              <List
                size="small"
                dataSource={audioList}
                renderItem={(audio, index) => (
                  <List.Item
                    className={`${index === activeAudioIndex ? 'aikg-list-item aikg-list-item--selected' : 'aikg-list-item'} [border-bottom:none]! [border-radius:4px]! [margin-bottom:2px]!`}
                    onClick={() => setActiveAudioIndex(index)}
                  >
                    <Space>
                      <SoundOutlined />
                      <Text strong={index === activeAudioIndex}>{audio.title}</Text>
                    </Space>
                  </List.Item>
                )}
              />
            </div>
          )}
          {audioList[activeAudioIndex] ? <AudioPlayer
            audioUrl={audioList[activeAudioIndex].audio_url}
            title={audioList[activeAudioIndex].title}
            duration={audioList[activeAudioIndex].duration}
          /> : <EmptyState description="暂无音频概览" />}
        </Spin>
          </> },
          { key: 'members', label: '成员', children: <>
<Button
          type="primary"
          icon={<PlusOutlined />}
          onClick={() => setAddMemberModalVisible(true)}
          className="mb-4! w-full!"
        >
          添加成员
        </Button>
        {notebook.members?.map((member) => (
          <div key={member.user_id} className="flex! justify-between! items-center! [padding:8px_0]! [border-bottom:1px_solid_var(--aikg-border-light)]!">
            <Space>
              <Avatar size="small">{String(member.user_id)[0]}</Avatar>
              <Text>用户 {member.user_id}</Text>
              <Tag color={member.role === 'owner' ? 'gold' : member.role === 'member' ? 'blue' : 'default'}>
                {member.role === 'owner' ? '所有者' : member.role === 'member' ? '成员' : '只读'}
              </Tag>
            </Space>
            {member.role !== 'owner' && (
              <Button
                danger
                type="text"
                size="small"
                icon={<DeleteOutlined />}
                onClick={async () => {
                  try {
                    await notebookApi.removeMember(notebookId, member.user_id);
                    antMessage.success('成员已移除');
                    loadNotebook();
                  } catch {
                    antMessage.error('移除成员失败');
                  }
                }}
              />
            )}
          </div>
        ))}
          </> },
        ]} />}
      />

      <Modal
        title="添加成员"
        open={addMemberModalVisible}
        onCancel={() => setAddMemberModalVisible(false)}
        onOk={() => addMemberForm.submit()}
        okText="添加"
        cancelText="取消"
      >
        <Form form={addMemberForm} layout="vertical" onFinish={handleAddMember}>
          <Form.Item name="user_id" label="用户ID" rules={[{ required: true, message: '请输入用户ID' }]}>
            <Input type="number" placeholder="输入用户ID" />
          </Form.Item>
          <Form.Item name="role" label="角色" rules={[{ required: true, message: '请选择角色' }]}>
            <Select>
              <Select.Option value="member">成员</Select.Option>
              <Select.Option value="readonly">只读</Select.Option>
            </Select>
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
