import { useEffect, useState } from 'react';
import { Alert, App, Button, Card, Progress, Result, Space, Tag, Typography, Upload } from 'antd';
import { CheckCircleOutlined, CloseCircleOutlined, ExclamationCircleOutlined, InboxOutlined } from '@ant-design/icons';
import * as studyApi from '../../api/monitoring';
import type { EnrollmentCriterion } from '../../api/types';
const { Text, Paragraph } = Typography;
const { Dragger } = Upload;

export default function EnrollmentTab({ studyId, active }: { studyId: number; active: boolean }) {
  const { message } = App.useApp();
  // Enrollment check state
  const [enrollmentResults, setEnrollmentResults] = useState<EnrollmentCriterion[]>([]);
  const [enrollmentSummary, setEnrollmentSummary] = useState<string>('');
  const [enrollmentStatus, setEnrollmentStatus] = useState<'idle' | 'processing' | 'completed' | 'failed'>('idle');
  const [enrollmentProgress, setEnrollmentProgress] = useState(0);
  const [uploading, setUploading] = useState(false);
  // Load enrollment results when tab is selected
  useEffect(() => {
    if (active && studyId) {
      studyApi.getEnrollmentResults(studyId)
        .then((payload) => {
          const list = Array.isArray(payload) ? payload : (payload?.criteria || []);
          setEnrollmentResults(list);
          setEnrollmentSummary(!Array.isArray(payload) ? (payload.summary || '') : '');
        })
        .catch(() => message.error('加载入组标准分析结果失败'));
    }
  }, [active, studyId, message]);

  // Enrollment upload handler
  const handleEnrollmentUpload = async (file: File) => {
    if (!studyId) return false;
    setUploading(true);
    setEnrollmentStatus('processing');
    setEnrollmentProgress(0);
    try {
      const { task_id } = await studyApi.uploadEnrollmentDoc(studyId, file);

      const pollStatus = async () => {
        try {
          const result = await studyApi.getEnrollmentStatus(task_id);
          setEnrollmentProgress(result.progress);
          if (result.status === 'completed') {
            setEnrollmentStatus('completed');
            setEnrollmentResults(result.criteria || []);
            setEnrollmentSummary(result.summary || '');
            setUploading(false);
          } else if (result.status === 'failed') {
            setEnrollmentStatus('failed');
            setUploading(false);
          } else {
            setTimeout(pollStatus, 2000);
          }
        } catch {
          setUploading(false);
        }
      };
      setTimeout(pollStatus, 1500);
    } catch {
      setUploading(false);
      setEnrollmentStatus('failed');
      message.error('文件上传失败');
    }
    return false;
  };
  return (
  <div>
    <Card title="入排监察" size="small" className="[border-radius:8px]! mb-4!">
      <Alert
        type="warning"
        showIcon
        className="mb-3!"
        message="OCR 虚拟路径"
        description="无统一病历模板且未配置视觉识别时，上传不会识别影像文字。结论来自已导入 Listing，页码为样本占位，界面会标明【虚拟】。"
      />
      <Space wrap className="mb-3!">
        <Button
          type="primary"
          onClick={async () => {
            if (!studyId) return;
            setEnrollmentStatus('processing');
            try {
              const payload = await studyApi.checkEnrollmentListing(studyId);
              setEnrollmentResults(payload.criteria || []);
              setEnrollmentSummary(payload.summary || '');
              setEnrollmentStatus('idle');
              message.success('已按 Listing 复核');
            } catch {
              setEnrollmentStatus('failed');
              message.error('Listing 入排复核失败');
            }
          }}
        >
          按已导入 Listing 复核
        </Button>
      </Space>
      {enrollmentSummary && (
        <Paragraph type="secondary" className="mb-0!">{enrollmentSummary}</Paragraph>
      )}
    </Card>

    <Card title="源文件上传（OCR，需配置视觉识别）" size="small" className="[border-radius:8px]! mb-4!">
      <Dragger
        accept=".pdf,.jpg,.jpeg,.png,.doc,.docx"
        customRequest={({ file }) => handleEnrollmentUpload(file as File)}
        showUploadList={false}
        disabled={uploading}
      >
        <p className="ant-upload-drag-icon">
          <InboxOutlined />
        </p>
        <p className="ant-upload-text">点击或拖拽文件到此区域上传</p>
        <p className="ant-upload-hint">PDF/图片/Word。无 OCR 时走虚拟路径（Listing 结论 + 页码占位）。</p>
      </Dragger>
    </Card>

    {/* Progress */}
    {enrollmentStatus === 'processing' && (
      <Card size="small" className="[border-radius:8px]! mb-4!">
        <Space direction="vertical" className="w-full!">
          <Text>正在按 Listing 规则核对入排条款…</Text>
          <Progress percent={enrollmentProgress} status="active" />
        </Space>
      </Card>
    )}

    {enrollmentStatus === 'failed' && (
      <Result status="error" title="处理失败" subTitle="请检查文件并重试" className="[padding:20px_0]!" />
    )}

    {/* Results checklist */}
    {enrollmentStatus === 'completed' && enrollmentResults.length > 0 && (
      <Card title="入排标准检查结果" size="small" className="[border-radius:8px]!">
        {enrollmentResults.map((c, i) => {
          const statusIcon =
            c.status === 'met' ? (
              <CheckCircleOutlined className="[color:var(--aikg-success)]!" />
            ) : c.status === 'not_met' ? (
              <CloseCircleOutlined className="[color:var(--aikg-error)]!" />
            ) : (
              <ExclamationCircleOutlined className="[color:var(--aikg-warning)]!" />
            );
          const statusLabel =
            c.status === 'met' ? '符合' : c.status === 'not_met' ? '不符合' : '待确认';
          const tagColor =
            c.status === 'met' ? 'success' : c.status === 'not_met' ? 'error' : 'warning';

          return (
            <div key={c.criterion_id || i} className="py-2.5 not-last:[border-bottom:1px_solid_var(--aikg-bg-muted)]">
              <div className="flex! items-start! gap-2!">
                {statusIcon}
                <div className="flex-1!">
                  <div className="flex! items-center! gap-2! mb-1!">
                    <Tag color={c.type === 'inclusion' ? 'blue' : 'orange'}>
                      {c.type === 'inclusion' ? '纳入' : '排除'}
                    </Tag>
                    <Tag color={tagColor}>{statusLabel}</Tag>
                  </div>
                  <Text>{c.text}</Text>
                  {c.reason && (
                    <div className="mt-1!">
                      <Text type="secondary" className="text-xs!">原因: {c.reason}</Text>
                    </div>
                  )}
                  {c.evidence && (
                    <div className="[margin-top:2px]!">
                      <Tag color="gold">虚拟</Tag>
                      <Text type="secondary" className="text-xs!">{c.evidence}</Text>
                    </div>
                  )}
                  {c.source_page && (
                    <div className="[margin-top:2px]!">
                      <Text type="secondary" className="text-xs!">来源页码: {c.source_page}</Text>
                    </div>
                  )}
                </div>
              </div>
            </div>
          );
        })}
      </Card>
    )}

    {/* Previous results */}
    {enrollmentStatus === 'idle' && enrollmentResults.length > 0 && (
      <Card title="历史检查结果" size="small" className="[border-radius:8px]!">
        {enrollmentResults.map((c, i) => {
          const statusIcon =
            c.status === 'met' ? <CheckCircleOutlined className="[color:var(--aikg-success)]!" /> :
            c.status === 'not_met' ? <CloseCircleOutlined className="[color:var(--aikg-error)]!" /> :
            <ExclamationCircleOutlined className="[color:var(--aikg-warning)]!" />;
          const tagColor =
            c.status === 'met' ? 'success' : c.status === 'not_met' ? 'error' : 'warning';
          const statusLabel =
            c.status === 'met' ? '符合' : c.status === 'not_met' ? '不符合' : '待确认';
          return (
            <div key={c.criterion_id || i} className="[padding:8px_0]! [border-bottom:1px_solid_var(--aikg-bg-muted)]!">
              <div className="flex! items-center! gap-2!">
                {statusIcon}
                <Tag color={c.type === 'inclusion' ? 'blue' : 'orange'}>
                  {c.type === 'inclusion' ? '纳入' : '排除'}
                </Tag>
                <Tag color={tagColor}>{statusLabel}</Tag>
                <Text className="flex-1!">{c.text}</Text>
              </div>
            </div>
          );
        })}
      </Card>
    )}
  </div>
  );
}
