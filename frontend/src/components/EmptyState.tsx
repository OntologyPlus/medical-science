import { Empty } from 'antd';
import type { ReactNode } from 'react';

export default function EmptyState({ description, children }: { description: ReactNode; children?: ReactNode }) {
  return <div className="aikg-empty-panel"><Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={description}>{children}</Empty></div>;
}
