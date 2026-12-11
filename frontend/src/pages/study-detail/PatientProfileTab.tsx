import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Alert, App, Button, Card, Col, Descriptions, Empty, List, Row, Select, Space, Spin, Table, Tag, Typography } from 'antd';
import { DownloadOutlined, ExportOutlined } from '@ant-design/icons';
import { downloadFile } from '../../api/client';
import * as api from '../../api/monitoring';
import UnifiedTimelineChart from '../../components/UnifiedTimelineChart';
import type { SubjectSelection } from './useStudyWorkspace';

const { Text } = Typography;
const PROFILE_BASIC_LABELS: Record<string, string> = {
  subject_number: '受试者编号',
  age: '年龄',
  gender: '性别',
  arm_group: '分组',
  enrollment_date: '入组日期',
  first_visit_date: '首次访视',
  last_visit_date: '末次访视',
  status: '状态',
  site_number: '中心编号',
  site_name: '研究中心',
};

const formatProfileValue = (val: unknown) => {
  if (val === null || val === undefined || val === '') return '-';
  if (typeof val === 'string' && /^\d{4}-\d{2}-\d{2}T/.test(val)) return val.slice(0, 10);
  return String(val);
};

export default function PatientProfileTab({ studyId, subjects, selectedSubject, setSelectedSubject }: Omit<SubjectSelection, 'active'>) {
  const { message } = App.useApp();
  const [autoSubject, setAutoSubject] = useState(selectedSubject);

  useEffect(() => {
    setAutoSubject(selectedSubject);
  }, [selectedSubject]);

  const profile = useQuery({
    queryKey: ['study', studyId, 'patient-profile', autoSubject],
    queryFn: () => api.getPatientProfile(studyId, Number(autoSubject)),
    enabled: !!autoSubject,
  });
  const patientProfileData = profile.data;
  const patientLoading = profile.isFetching;
  const timeline = patientProfileData?.unified_timeline as {
    events?: Array<Record<string, unknown>>;
    first_dose_date?: string;
    note?: string;
  } | undefined;

  return (
  <div>
    <div className="mb-4! flex! gap-3! items-center! justify-between! flex-wrap!">
      <div className="flex! gap-3! items-center!">
        <Text strong>受试者:</Text>
        <Select
          className="[width:180px]!"
          value={selectedSubject}
          onChange={(v) => { setSelectedSubject(v); setAutoSubject(v); }}
          options={subjects.map((s) => ({ value: s.subject_id, label: s.subject_number || `受试者 ${s.subject_id}` }))}
        />
      </div>
      <Space>
        <Button icon={<ExportOutlined />} onClick={() => {
          if (!selectedSubject || !studyId) { message.warning('请选择受试者'); return; }
          downloadFile(`/api/studies/${studyId}/profile/${selectedSubject}/export-pdf`, `patient_profile_${selectedSubject}.html`);
        }}>
          导出画像
        </Button>
        <Button icon={<DownloadOutlined />} onClick={() => {
          if (!studyId) return;
          downloadFile(`/api/studies/${studyId}/profile/export-all`, `patient_profiles_study_${studyId}.zip`);
        }}>
          批量导出全部画像
        </Button>
      </Space>
    </div>

    {profile.isError && <Alert className="mb-3" type="error" message="受试者数据加载失败" />}
    {!autoSubject && <Empty description="请选择受试者" />}
    <Spin spinning={patientLoading}>
      {patientProfileData && (
        <>
          <div className="mb-4!">
            <UnifiedTimelineChart
              events={(timeline?.events || []) as never[]}
              firstDoseDate={timeline?.first_dose_date || (patientProfileData.first_dose_date as string | undefined)}
              note={timeline?.note}
            />
          </div>
          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Card title="基本信息" size="small" className="mb-4!">
                <Descriptions size="small" column={2}>
                  {Object.entries(patientProfileData.basic_info || {}).map(([key, val]) => (
                    <Descriptions.Item key={key} label={PROFILE_BASIC_LABELS[key] || key}>
                      {formatProfileValue(val)}
                    </Descriptions.Item>
                  ))}
                </Descriptions>
              </Card>
            </Col>
            <Col xs={24} md={12}>
              <Card title="药物暴露" size="small" className="mb-4!">
                {patientProfileData.drug_exposure ? (
                  <Descriptions size="small" column={1}>
                    <Descriptions.Item label="治疗时长">
                      {patientProfileData.drug_exposure.treatment_duration
                        || (patientProfileData.drug_exposure.duration_days != null
                          ? `${patientProfileData.drug_exposure.duration_days} 天`
                          : '-')}
                    </Descriptions.Item>
                    <Descriptions.Item label="访视次数">
                      {patientProfileData.drug_exposure.visit_count
                        ?? patientProfileData.drug_exposure.total_visits
                        ?? '-'}
                    </Descriptions.Item>
                    <Descriptions.Item label="剂量调整">
                      {Array.isArray(patientProfileData.drug_exposure.dose_adjustments)
                        && patientProfileData.drug_exposure.dose_adjustments.length > 0
                        ? patientProfileData.drug_exposure.dose_adjustments
                          .map((a) => `${a.drug_name || ''} ${a.dose || ''} ${a.reason || ''}`.trim())
                          .join('；')
                        : '无'}
                    </Descriptions.Item>
                  </Descriptions>
                ) : <Empty description="暂无数据" image={Empty.PRESENTED_IMAGE_SIMPLE} />}
              </Card>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Card title="访视完成" size="small" className="mb-4!">
                {patientProfileData.visit_completion ? (
                  <>
                    <Text type="secondary">完成率: {patientProfileData.visit_completion.completion_rate?.toFixed(1)}%</Text>
                    <Table
                      dataSource={patientProfileData.visit_completion.visits || []}
                      columns={[
                        { title: '访视', dataIndex: 'visit_name', key: 'visit_name' },
                        { title: '计划日期', dataIndex: 'planned_date', key: 'planned_date' },
                        { title: '实际日期', dataIndex: 'actual_date', key: 'actual_date' },
                        {
                          title: '状态',
                          key: 'status',
                          render: (_: unknown, record) => (record.completed || record.status === 'completed')
                            ? <Tag color="success">完成</Tag>
                            : <Tag color="warning">未完成</Tag>,
                        },
                      ]}
                      size="small"
                      pagination={false}
                      rowKey="visit_name"
                    />
                  </>
                ) : <Empty description="暂无数据" image={Empty.PRESENTED_IMAGE_SIMPLE} />}
              </Card>
            </Col>
            <Col xs={24} md={12}>
              <Card title="疗效数据" size="small" className="mb-4!">
                {patientProfileData.efficacy_data && patientProfileData.efficacy_data.length > 0 ? (
                  <List
                    size="small"
                    dataSource={patientProfileData.efficacy_data}
                    renderItem={(ep) => (
                      <List.Item>
                        <Tag color="blue">{ep.endpoint || ep.endpoint_name}</Tag>
                        <Text>{ep.value}{ep.unit ? ` ${ep.unit}` : ''}</Text>
                        <Text type="secondary">{ep.visit || ep.visit_name}</Text>
                      </List.Item>
                    )}
                  />
                ) : <Empty description="暂无数据" image={Empty.PRESENTED_IMAGE_SIMPLE} />}
              </Card>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Card title="AE 记录" size="small" className="mb-4!">
                {patientProfileData.ae_records && patientProfileData.ae_records.length > 0 ? (
                  <List
                    size="small"
                    dataSource={patientProfileData.ae_records}
                    renderItem={(ae) => (
                      <List.Item>
                        <Tag color={(ae.serious || ae.is_sae) ? 'red' : ((ae.grade ?? 0) >= 3 ? 'orange' : 'green')}>
                          G{ae.grade || '-'}{(ae.serious || ae.is_sae) ? ' SAE' : ''}
                        </Tag>
                        <Text>{ae.term || ae.ae_name}</Text>
                        <Text type="secondary">{formatProfileValue(ae.onset_date)}</Text>
                      </List.Item>
                    )}
                  />
                ) : <Empty description="暂无数据" image={Empty.PRESENTED_IMAGE_SIMPLE} />}
              </Card>
            </Col>
            <Col xs={24} md={12}>
              <Card title="实验室异常" size="small" className="mb-4!">
                {patientProfileData.lab_abnormalities && patientProfileData.lab_abnormalities.length > 0 ? (
                  <List
                    size="small"
                    dataSource={patientProfileData.lab_abnormalities.slice(0, 20)}
                    renderItem={(lab) => (
                      <List.Item>
                        <Tag color={(lab.grade ?? 0) >= 3 ? 'red' : (lab.grade ?? 0) >= 2 ? 'orange' : 'yellow'}>
                          Grade {lab.grade ?? lab.ctcae_grade ?? '-'}
                        </Tag>
                        <Text>{lab.test_name}: {lab.value}{lab.unit ? ` ${lab.unit}` : ''}</Text>
                      </List.Item>
                    )}
                  />
                ) : <Empty description="暂无数据" image={Empty.PRESENTED_IMAGE_SIMPLE} />}
              </Card>
            </Col>
          </Row>
        </>
      )}
    </Spin>
  </div>
  );
}
