import type { ReactNode } from 'react';

interface PageHeaderProps {
  title: string;
  description?: string;
  eyebrow?: string;
  actions?: ReactNode;
}

export default function PageHeader({ title, description, eyebrow, actions }: PageHeaderProps) {
  return (
    <header className="aikg-page-header aikg-page-header--unified">
      <div className="aikg-page-header__text">
        {eyebrow && <div className="aikg-page-kicker">{eyebrow}</div>}
        <h1 className="aikg-page-title">{title}</h1>
        {description && <p className="aikg-page-desc">{description}</p>}
      </div>
      {actions && <div className="aikg-page-header__actions">{actions}</div>}
    </header>
  );
}
