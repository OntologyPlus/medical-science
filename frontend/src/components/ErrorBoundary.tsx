import { Component, type ReactNode } from 'react';

interface Props {
  children: ReactNode;
  fallback?: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    console.error('[ErrorBoundary]', error, errorInfo);
  }

  handleReset = () => {
    this.setState({ hasError: false, error: null });
  };

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }
      return (
        <div
          className="flex! flex-col! items-center! justify-center! [min-height:100vh]! [padding:48px_24px]! text-center! [background:var(--aikg-bg)]! [color:var(--aikg-text-primary)]!"
        >
          <div
            className="[font-size:48px]! mb-4! [color:var(--aikg-error)]!"
          >
            ⚠️
          </div>
          <h2
            className="text-xl! font-semibold! mb-2! [color:var(--aikg-text-primary)]!"
          >
            页面出错了
          </h2>
          <p
            className="text-muted! mb-6! [max-width:400px]!"
          >
            {this.state.error?.message || '发生了未知错误'}
          </p>
          <button
            onClick={this.handleReset}
            className="[padding:8px_24px]! [border-radius:var(--aikg-radius-sm)]! [background:var(--aikg-primary)]! [color:#fff]! [border:none]! [cursor:pointer]! text-base! [font-weight:500]!"
          >
            重试
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
