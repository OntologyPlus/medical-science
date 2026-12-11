import { lazy, Suspense, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Alert, Button, Skeleton, Tabs } from 'antd';
import { ArrowLeftOutlined } from '@ant-design/icons';
import PageHeader from '../components/PageHeader';
import MonitorQueuePanel from '../components/MonitorQueuePanel';


import type { EfficacySubTab } from './study-detail/EfficacyTab';
import type { SafetySubTab } from './study-detail/SafetyTab';
import { useStudyWorkspace } from './study-detail/useStudyWorkspace';

const OverviewTab = lazy(() => import('./study-detail/OverviewTab'));
const EfficacyTab = lazy(() => import('./study-detail/EfficacyTab'));
const SafetyTab = lazy(() => import('./study-detail/SafetyTab'));
const LabTab = lazy(() => import('./study-detail/LabTab'));
const PatientProfileTab = lazy(() => import('./study-detail/PatientProfileTab'));
const EnrollmentTab = lazy(() => import('./study-detail/EnrollmentTab'));
const EdcImportTab = lazy(() => import('./study-detail/EdcImportTab'));
const PDTab = lazy(() => import('./study-detail/PDTab'));
const ClinicalReviewTab = lazy(() => import('./study-detail/ClinicalReviewTab'));
const AeListingTab = lazy(() => import('./study-detail/AeListingTab'));

export default function StudyDetailRoute() {
  const { id } = useParams();
  return <StudyDetail key={id} studyId={Number(id)} />;
}

function StudyDetail({ studyId }: { studyId: number }) {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('ae-listing');
  const [safetySubTab, setSafetySubTab] = useState<SafetySubTab>('summary');
  const [efficacySubTab, setEfficacySubTab] = useState<EfficacySubTab>('subject');
  const { studyQuery, subjects, selectedSubject, setSelectedSubject } = useStudyWorkspace(studyId);
  const study = studyQuery.data;
  const selection = { studyId, subjects, selectedSubject, setSelectedSubject };
  const back = <Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/studies')}>返回研究列表</Button>;

  return <div className="aikg-page-inner">
    <PageHeader title={study?.name ?? '医学监察'} description={[study?.phase, study?.disease_area, study?.protocol_number].filter(Boolean).join(' · ')} actions={back} />
    {studyQuery.isPending ? <Skeleton active paragraph={{ rows: 8 }} /> : !study ? <Alert type="error" showIcon message="无法读取研究信息" /> :
      <Tabs activeKey={activeTab} onChange={setActiveTab} items={[
        { key: 'ae-listing', label: 'AE/SAE 清单', children: <AeListingTab studyId={studyId} active={activeTab === 'ae-listing'}
          onOpenSubject={(subjectId) => { setSelectedSubject(subjectId); setActiveTab('patient'); }} /> },
        { key: 'queue', label: '待办与 Query', children: <MonitorQueuePanel studyId={studyId} active={activeTab === 'queue'} onOpen={(tab, subjectId) => {
          setActiveTab(tab === 'safety' ? 'ae-listing' : tab);
          if (subjectId) setSelectedSubject(subjectId);
          if (tab === 'safety') setSafetySubTab('subject');
          if (tab === 'efficacy') setEfficacySubTab('alerts');
        }} /> },
        { key: 'overview', label: '研究概览', children: <OverviewTab study={study} /> },
        { key: 'safety', label: '安全性汇总', children: <SafetyTab {...selection} active={activeTab === 'safety'}
          safetySubTab={safetySubTab} setSafetySubTab={setSafetySubTab} /> },
        { key: 'patient', label: '个例视图', children: <PatientProfileTab {...selection} /> },
        { key: 'efficacy', label: '疗效监测', children: <EfficacyTab {...selection} active={activeTab === 'efficacy'}
          efficacySubTab={efficacySubTab} setEfficacySubTab={setEfficacySubTab} studyBlindStatus={study.blind_status === 'blinded' ? 'blinded' : 'unblinded'} /> },
        { key: 'lab', label: '实验室检查', children: <LabTab {...selection} active={activeTab === 'lab'} /> },
        { key: 'enrollment', label: '入排标准分析', children: <EnrollmentTab studyId={studyId} active={activeTab === 'enrollment'} /> },
        { key: 'pd', label: '方案偏离', children: <PDTab studyId={studyId} active={activeTab === 'pd'} /> },
        { key: 'clinical', label: '临床监察', children: <ClinicalReviewTab studyId={studyId} /> },
        { key: 'edc', label: '数据导入', children: <EdcImportTab studyId={studyId} /> },
      ].map(item => ({ ...item, children: <Suspense fallback={<Skeleton active paragraph={{ rows: 6 }} />}>{item.children}</Suspense> }))} />}
  </div>;
}
