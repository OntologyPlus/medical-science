import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { getStudy, listSubjects } from '../../api/monitoring';

type Subject = { subject_id: string; subject_number?: string; status: string };

export interface SubjectSelection {
  studyId: number;
  active: boolean;
  subjects: Subject[];
  selectedSubject: string;
  setSelectedSubject: (value: string) => void;
}

export function useStudyWorkspace(studyId: number) {
  const studyQuery = useQuery({ queryKey: ['study', studyId], queryFn: () => getStudy(studyId) });
  const { data: subjects = [] } = useQuery({
    queryKey: ['study', studyId, 'subjects'],
    queryFn: () => listSubjects(studyId),
    enabled: studyQuery.isSuccess,
  });
  const [subject, setSelectedSubject] = useState<string>();
  return { studyQuery, subjects, selectedSubject: subject ?? subjects[0]?.subject_id ?? '', setSelectedSubject };
}
