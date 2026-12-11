import { useEffect, useRef, useState } from 'react';
import { App, Button, Input, Popover, Select, Skeleton, type InputRef } from 'antd';
import { CopyOutlined, PlusOutlined, RedoOutlined, RobotOutlined, SendOutlined, StopOutlined } from '@ant-design/icons';
import type { ChatMessage, ChatSession, ChatMessageSource } from '../api/types';
import EmptyState from './EmptyState';
import ChatMarkdown from './ChatMarkdown';

const prompts = [
  { label: '提炼研究结论', value: '请总结主要研究结论、关键结果与局限，并标注证据来源。' },
  { label: '提取 PICO', value: '请按 PICO 提取研究人群、干预、对照与结局，并标注证据来源。' },
  { label: '梳理安全性', value: '请整理已报告的不良事件、严重程度与发生频率，并引用原文。' },
];

export type CitationTarget = { documentId: number; page?: number; chunkIndex?: number };

interface ChatPanelProps {
  sessions: ChatSession[];
  currentSession: ChatSession | null;
  messages: ChatMessage[];
  loading: boolean;
  streaming: boolean;
  onSelectSession: (id: number) => void;
  onCreateSession: () => void;
  onSendMessage: (content: string) => void;
  onStop: () => void;
  onViewDocument: (target: CitationTarget) => void;
}

export default function ChatPanel({ sessions, currentSession, messages, loading, streaming, onSelectSession,
  onCreateSession, onSendMessage, onStop, onViewDocument }: ChatPanelProps) {
  const { message } = App.useApp();
  const [input, setInput] = useState('');
  const composer = useRef<InputRef>(null);
  const feed = useRef<HTMLDivElement>(null);
  const last = messages.at(-1);
  const question = messages.findLast(item => item.role === 'user')?.content;

  useEffect(() => {
    const element = feed.current;
    if (element) element.scrollTop = element.scrollHeight;
  }, [last, streaming]);

  const send = () => {
    if (!input.trim() || loading || streaming) return;
    onSendMessage(input.trim());
    setInput('');
  };

  return <section className="aikg-chat" aria-label="知识问答">
    <div className="aikg-chat-bar">
      <Select aria-label="选择会话" className="min-w-0 flex-1" placeholder="选择会话" value={currentSession?.id}
        onChange={onSelectSession} disabled={streaming || loading}
        options={sessions.map(session => ({ value: session.id, label: session.title || `会话 ${session.id}` }))} />
      <Button icon={<PlusOutlined />} disabled={streaming || loading} onClick={onCreateSession}>新对话</Button>
    </div>
    <div ref={feed} className="aikg-chat-feed" aria-busy={loading}>
      {loading ? <Skeleton active paragraph={{ rows: 6 }} /> : messages.length === 0
        ? <EmptyState description="输入问题或选择提示词，开始与资料对话" />
        : messages.map(item => {
          if (item.role === 'user') return <article className="aikg-chat-question" key={item.id}>
            {item.content}
            {item === last && !streaming && <div><Button type="text" size="small" icon={<RedoOutlined />}
              onClick={() => onSendMessage(item.content)}>重试</Button></div>}
          </article>;
          if (item.role !== 'assistant') return null;
          const generating = streaming && item === last;
          if (!item.content && !generating) return null;
          const sources = item.sources ?? [];
          const reference = (id: number) =>
            sources.find(source => source.chunk_id === id)
            ?? sources.find(source => source.chunk_id == null && source.chunk_index === id);
          return <article className="aikg-chat-answer" key={item.id} aria-label="AI 回复">
            <header><RobotOutlined /> <strong>医学助手</strong></header>
            {item.content && <ChatMarkdown text={item.content} renderCitation={(id, raw) => {
              const source = reference(id);
              return source ? <CitationButton source={source} label={`[${id}]`} onView={onViewDocument} /> : raw;
            }} />}
            {generating && <span role="status"><span className="aikg-stream-caret" aria-hidden="true" />
              {!item.content && '正在检索证据并生成回答…'}</span>}
            {sources.length > 0 && <div className="aikg-chat-sources" aria-label="本轮证据来源">
              {sources.map((source, i) => <CitationButton key={source.chunk_id ?? i}
                source={source} label={source.document_name ?? source.filename ?? `来源 ${i + 1}`} onView={onViewDocument} />)}
            </div>}
            {!generating && <div className="aikg-chat-actions">
              <Button size="small" type="text" icon={<CopyOutlined />} onClick={async () => {
                try { await navigator.clipboard.writeText(item.content); void message.success('已复制 Markdown'); }
                catch { void message.error('无法访问剪贴板'); }
              }}>复制 Markdown</Button>
              {item === last && question && <Button size="small" type="text" icon={<RedoOutlined />}
                onClick={() => onSendMessage(question)}>重新生成</Button>}
            </div>}
          </article>;
        })}
    </div>
    <div className="aikg-chat-compose">
      <div className="aikg-chat-prompts">
        {prompts.map(prompt => <Button key={prompt.label} size="small" disabled={streaming} onClick={() => {
          setInput(prompt.value);
          composer.current?.focus();
        }}>{prompt.label}</Button>)}
      </div>
      <div className="flex items-end gap-2">
        <Input.TextArea ref={composer} aria-label="给医学助手发送消息" value={input} onChange={event => setInput(event.target.value)}
          placeholder="输入问题 · Enter 发送，Shift+Enter 换行" autoSize={{ minRows: 2, maxRows: 5 }} disabled={streaming}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              send();
            }
          }} />
        {streaming ? <Button icon={<StopOutlined />} onClick={onStop}>停止生成</Button>
          : <Button type="primary" icon={<SendOutlined />} onClick={send} disabled={!input.trim() || loading}>发送</Button>}
      </div>
    </div>
  </section>;
}

function CitationButton({ source, label, onView }: { source: ChatMessageSource; label: string; onView: (target: CitationTarget) => void }) {
  const page = source.page_number ?? source.page;
  const excerpt = source.content ?? source.text;
  const documentId = source.document_id;
  return <Popover trigger={['hover', 'focus']} title={source.document_name ?? source.filename ?? '引用来源'} content={
    <div className="aikg-citation-preview">
      <div className="text-muted text-xs">{[page && `第 ${page} 页`, source.section_title, source.confidence != null && `置信度 ${Math.round(source.confidence * 100)}%`].filter(Boolean).join(' · ')}</div>
      <p>{excerpt ? excerpt.slice(0, 480) : '此条引用暂无原文摘录'}</p>
    </div>
  }>
    <button className="aikg-citation-button" type="button" onClick={() => {
      if (documentId) onView({ documentId, page, chunkIndex: source.chunk_index });
    }}>{label}</button>
  </Popover>;
}
