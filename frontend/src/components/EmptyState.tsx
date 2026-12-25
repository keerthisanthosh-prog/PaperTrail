import React from "react";
import { AlertCircle, Loader2 } from "lucide-react";

interface EmptyStateProps {
  title: string;
  description: string;
  action?: React.ReactNode;
}

export const EmptyState: React.FC<EmptyStateProps> = ({ title, description, action }) => (
  <div className="pt-card p-8 text-center max-w-xl mx-auto my-6">
    <h3 className="text-base font-medium text-[#20303C] mb-1.5">{title}</h3>
    <p className="text-sm text-[#808080] mb-4">{description}</p>
    {action && <div className="flex justify-center">{action}</div>}
  </div>
);

export const LoadingState: React.FC<{ message?: string }> = ({ message = "Loading..." }) => (
  <div
    className="pt-card p-6 flex items-center gap-3 text-sm text-[#808080]"
    role="status"
    aria-live="polite"
  >
    <Loader2 className="w-4 h-4 animate-spin text-[#20303C]" aria-hidden="true" />
    <span>{message}</span>
  </div>
);

export const ErrorBanner: React.FC<{ message: string; onDismiss?: () => void }> = ({
  message,
  onDismiss,
}) => (
  <div
    className="p-3.5 rounded-[6px] border flex items-start justify-between gap-3 text-sm"
    style={{
      backgroundColor: "var(--pt-red-bg)",
      borderColor: "var(--pt-red-border)",
      color: "var(--pt-red-text)",
    }}
    role="alert"
  >
    <div className="flex items-start gap-2.5">
      <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" aria-hidden="true" />
      <span>{message}</span>
    </div>
    {onDismiss && (
      <button
        type="button"
        onClick={onDismiss}
        className="text-xs underline shrink-0 cursor-pointer"
        aria-label="Dismiss error"
      >
        Dismiss
      </button>
    )}
  </div>
);
