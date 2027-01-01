"use client";

import { AlertCircle, AlertTriangle, CheckCircle2, Inbox, Info, Loader2, X } from "lucide-react";
import {
  createContext,
  useCallback,
  useContext,
  useRef,
  useState,
  type HTMLAttributes,
  type ReactNode,
} from "react";

import { cn } from "@/lib/utils";

/* -------------------------------------------------------------------------- */
/*                                    Alert                                   */
/* -------------------------------------------------------------------------- */

export type AlertTone = "info" | "success" | "warning" | "danger";

const ALERT_STYLES: Record<AlertTone, { wrapper: string; icon: ReactNode }> = {
  info: {
    wrapper: "bg-[var(--status-info-bg)] border-[var(--status-info-border)] text-text-primary",
    icon: <Info className="h-4 w-4 text-[var(--status-info)]" />,
  },
  success: {
    wrapper:
      "bg-[var(--status-success-bg)] border-[var(--status-success-border)] text-[var(--status-success)]",
    icon: <CheckCircle2 className="h-4 w-4 text-[var(--status-success)]" />,
  },
  warning: {
    wrapper:
      "bg-[var(--status-warning-bg)] border-[var(--status-warning-border)] text-[var(--status-warning)]",
    icon: <AlertTriangle className="h-4 w-4 text-[var(--status-warning)]" />,
  },
  danger: {
    wrapper:
      "bg-[var(--status-danger-bg)] border-[var(--status-danger-border)] text-[var(--status-danger)]",
    icon: <AlertCircle className="h-4 w-4 text-[var(--status-danger)]" />,
  },
};

export interface AlertProps extends HTMLAttributes<HTMLDivElement> {
  tone?: AlertTone;
  title?: string;
  onDismiss?: () => void;
  action?: ReactNode;
}

export function Alert({
  tone = "info",
  title,
  onDismiss,
  action,
  children,
  className,
  ...props
}: AlertProps) {
  const styles = ALERT_STYLES[tone];

  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={cn(
        "flex items-start gap-3 rounded-xl border px-4 py-3 text-sm",
        styles.wrapper,
        className,
      )}
      {...props}
    >
      <span className="mt-0.5 shrink-0" aria-hidden="true">
        {styles.icon}
      </span>
      <div className="min-w-0 flex-1">
        {title && <p className="font-semibold leading-snug">{title}</p>}
        {children && (
          <div className={cn("text-xs leading-relaxed", title && "mt-0.5")}>{children}</div>
        )}
        {action && <div className="mt-2">{action}</div>}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss notification"
          className="rounded-lg p-1 opacity-70 transition-opacity hover:opacity-100 cursor-pointer"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/*                                 EmptyState                                 */
/* -------------------------------------------------------------------------- */

export interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}

export function EmptyState({ icon, title, description, action, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-2.5 rounded-2xl border border-dashed border-surface-slate bg-surface-canvas/60 px-6 py-12 text-center",
        className,
      )}
    >
      <div
        className="flex h-12 w-12 items-center justify-center rounded-full border border-surface-slate bg-surface-card text-brand-primary shadow-sm [&_svg]:h-5 [&_svg]:w-5"
        aria-hidden="true"
      >
        {icon ?? <Inbox />}
      </div>
      <div className="max-w-sm">
        <h4 className="text-sm font-semibold text-text-primary">{title}</h4>
        {description && (
          <p className="mt-1 text-xs leading-relaxed text-text-muted">{description}</p>
        )}
      </div>
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/*                             Skeleton & Spinner                             */
/* -------------------------------------------------------------------------- */

export function Skeleton({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      aria-hidden="true"
      className={cn("animate-pulse rounded-lg bg-surface-mist", className)}
      {...props}
    />
  );
}

export interface SpinnerProps {
  size?: "sm" | "md" | "lg";
  label?: string;
  className?: string;
}

const SPINNER_SIZE = {
  sm: "h-4 w-4",
  md: "h-5 w-5",
  lg: "h-7 w-7",
};

export function Spinner({ size = "md", label = "Loading...", className }: SpinnerProps) {
  return (
    <span className="inline-flex items-center gap-2" role="status">
      <Loader2
        className={cn("animate-spin text-brand-primary", SPINNER_SIZE[size], className)}
        aria-hidden="true"
      />
      <span className="sr-only">{label}</span>
    </span>
  );
}

/* -------------------------------------------------------------------------- */
/*                                    Tabs                                    */
/* -------------------------------------------------------------------------- */

export interface TabItem {
  value: string;
  label: string;
  count?: number;
  icon?: ReactNode;
  disabled?: boolean;
}

export interface TabsProps {
  items: TabItem[];
  value: string;
  onChange: (value: string) => void;
  variant?: "pills" | "underline";
  className?: string;
}

export function Tabs({ items, value, onChange, variant = "pills", className }: TabsProps) {
  if (variant === "underline") {
    return (
      <div
        role="tablist"
        className={cn("flex flex-wrap gap-1 border-b border-surface-slate", className)}
      >
        {items.map((item) => {
          const isActive = item.value === value;
          return (
            <button
              key={item.value}
              type="button"
              role="tab"
              aria-selected={isActive}
              disabled={item.disabled}
              onClick={() => onChange(item.value)}
              className={cn(
                "-mb-px inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-medium transition-colors disabled:opacity-50 cursor-pointer",
                isActive
                  ? "border-brand-primary text-brand-primary"
                  : "border-transparent text-text-muted hover:border-surface-slate hover:text-text-primary",
              )}
            >
              {item.icon && (
                <span
                  className="inline-flex items-center [&_svg]:h-4 [&_svg]:w-4"
                  aria-hidden="true"
                >
                  {item.icon}
                </span>
              )}
              <span>{item.label}</span>
              {item.count !== undefined && (
                <span
                  className={cn(
                    "rounded-full px-2 py-0.5 text-[11px] font-semibold tabular-nums",
                    isActive
                      ? "bg-brand-tint text-brand-primary"
                      : "bg-surface-mist text-text-muted",
                  )}
                >
                  {item.count}
                </span>
              )}
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <div
      role="tablist"
      className={cn(
        "inline-flex flex-wrap items-center gap-1 rounded-full border border-surface-slate/80 bg-surface-canvas p-1",
        className,
      )}
    >
      {items.map((item) => {
        const isActive = item.value === value;
        return (
          <button
            key={item.value}
            type="button"
            role="tab"
            aria-selected={isActive}
            disabled={item.disabled}
            onClick={() => onChange(item.value)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-medium transition-all disabled:opacity-50 cursor-pointer",
              isActive
                ? "bg-brand-primary text-white shadow-sm"
                : "text-text-muted hover:bg-surface-card hover:text-text-primary",
            )}
          >
            {item.icon && (
              <span
                className="inline-flex items-center [&_svg]:h-3.5 [&_svg]:w-3.5"
                aria-hidden="true"
              >
                {item.icon}
              </span>
            )}
            <span>{item.label}</span>
            {item.count !== undefined && (
              <span
                className={cn(
                  "rounded-full px-1.5 py-0.5 text-[10px] font-semibold tabular-nums",
                  isActive ? "bg-white/20 text-white" : "bg-surface-mist text-text-muted",
                )}
              >
                {item.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/*                               Toast Provider                               */
/* -------------------------------------------------------------------------- */

export interface ToastOptions {
  title: string;
  description?: string;
  tone?: AlertTone;
  durationMs?: number;
}

interface ToastEntry extends ToastOptions {
  id: string;
  tone: AlertTone;
}

interface ToastContextValue {
  toast: (options: ToastOptions) => void;
  dismiss: (id: string) => void;
}

const ToastContext = createContext<ToastContextValue>({
  toast: () => {},
  dismiss: () => {},
});

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastEntry[]>([]);
  const counterRef = useRef(0);

  const dismiss = useCallback((id: string) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const toast = useCallback(
    ({ title, description, tone = "info", durationMs = 4000 }: ToastOptions) => {
      counterRef.current += 1;
      const id = `toast-${counterRef.current}`;
      setToasts((prev) => [...prev.slice(-4), { id, title, description, tone }]);

      if (durationMs > 0) {
        window.setTimeout(() => {
          setToasts((prev) => prev.filter((item) => item.id !== id));
        }, durationMs);
      }
    },
    [],
  );

  return (
    <ToastContext.Provider value={{ toast, dismiss }}>
      {children}
      {toasts.length > 0 && (
        <div
          aria-live="polite"
          aria-label="Notifications"
          className="pointer-events-none fixed right-4 bottom-4 z-[60] flex w-[calc(100%-2rem)] max-w-sm flex-col gap-2.5"
        >
          {toasts.map((item) => (
            <div key={item.id} className="pointer-events-auto">
              <Alert
                tone={item.tone}
                title={item.title}
                onDismiss={() => dismiss(item.id)}
                className="shadow-[var(--shadow-modal)]"
              >
                {item.description}
              </Alert>
            </div>
          ))}
        </div>
      )}
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  return useContext(ToastContext);
}
