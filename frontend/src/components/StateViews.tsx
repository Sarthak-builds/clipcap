import type { ReactNode } from "react";

export function LoadingRows({ label, count = 4 }: { label: string; count?: number }) {
  return (
    <div aria-busy="true" className="stack">
      {Array.from({ length: count }, (_, i) => (
        // Static placeholders: index keys are safe here.
        // biome-ignore lint/suspicious/noArrayIndexKey: fixed skeleton list
        <div key={i} className="skeleton" />
      ))}
      <span className="sr-only" role="status">
        {label}
      </span>
    </div>
  );
}

export function EmptyState({
  title,
  action,
  children,
}: {
  title: string;
  action?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <div className="state">
      <h2>{title}</h2>
      {children ? <p className="muted">{children}</p> : null}
      {action}
    </div>
  );
}

export function ErrorState({
  title,
  detail,
  onRetry,
}: {
  title: string;
  detail: string;
  onRetry?: () => void;
}) {
  return (
    <div className="state state--error" role="alert">
      <h2>{title}</h2>
      <p>{detail}</p>
      {onRetry ? (
        <button type="button" className="pill pill--outline" onClick={onRetry}>
          Try again
        </button>
      ) : null}
    </div>
  );
}
