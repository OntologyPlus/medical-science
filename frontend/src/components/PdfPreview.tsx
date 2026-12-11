import { useEffect, useState } from 'react';
import { Alert, Skeleton } from 'antd';
import { useQuery } from '@tanstack/react-query';
import { apiClient } from '../api/client';

export default function PdfPreview({ path, title, page = 1 }: { path: string; title: string; page?: number }) {
  const { data, isError } = useQuery({
    queryKey: ['pdf', path],
    queryFn: ({ signal }) => apiClient.get<Blob>(path, { responseType: 'blob', signal }).then(result => result.data),
  });
  const [file, setFile] = useState<{ blob: Blob; url: string }>();
  useEffect(() => {
    if (!data) return;
    const url = URL.createObjectURL(new Blob([data], { type: 'application/pdf' }));
    const frame = requestAnimationFrame(() => setFile({ blob: data, url }));
    return () => {
      cancelAnimationFrame(frame);
      URL.revokeObjectURL(url);
    };
  }, [data]);

  if (isError) return <Alert type="warning" message="原文暂时无法预览" />;
  if (!file || file.blob !== data) return <Skeleton active paragraph={{ rows: 5 }} />;
  return <iframe className="aikg-pdf-preview" src={`${file.url}#page=${page}`} title={title} />;
}
