import type { HTMLAttributes, ReactNode } from "react";

import { cn } from "@/lib/utils";

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-2xl border border-surface-slate/70 bg-surface-card shadow-[var(--shadow-card)]",
        className,
      )}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("flex flex-col gap-1 px-6 pt-5 pb-4", className)} {...props} />;
}

export function CardTitle({ className, ...props }: HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3
      className={cn("text-base font-semibold tracking-[-0.01em] text-text-primary", className)}
      {...props}
    />
  );
}

export function CardDescription({ className, ...props }: HTMLAttributes<HTMLParagraphElement>) {
  return <p className={cn("text-sm text-text-muted", className)} {...props} />;
}

export function CardContent({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("px-6 pb-5", className)} {...props} />;
}

export function CardFooter({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "flex items-center justify-between gap-3 border-t border-surface-mist px-6 py-4",
        className,
      )}
      {...props}
    />
  );
}

export interface StatCardProps {
  label: string;
  value: string | number;
  icon: ReactNode;
  hint?: string;
  trend?: {
    label: string;
    direction: "up" | "down" | "neutral";
  };
  tone?: "primary" | "navy" | "success" | "warning" | "danger";
  className?: string;
}

const STAT_ICON_TONES = {
  primary: "bg-brand-tint text-brand-primary border-brand-primary/15",
  navy: "bg-brand-navy/8 text-brand-navy border-brand-navy/15",
  success:
    "bg-[var(--status-success-bg)] text-[var(--status-success)] border-[var(--status-success-border)]",
  warning:
    "bg-[var(--status-warning-bg)] text-[var(--status-warning)] border-[var(--status-warning-border)]",
  danger:
    "bg-[var(--status-danger-bg)] text-[var(--status-danger)] border-[var(--status-danger-border)]",
};

const TREND_CLASSES = {
  up: "bg-[var(--status-success-bg)] text-[var(--status-success)]",
  down: "bg-[var(--status-danger-bg)] text-[var(--status-danger)]",
  neutral: "text-text-muted bg-surface-mist",
};

export function StatCard({
  label,
  value,
  icon,
  hint,
  trend,
  tone = "primary",
  className,
}: StatCardProps) {
  return (
    <Card className={cn("p-5 transition-colors hover:border-brand-primary/30", className)}>
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-[0.04em] text-text-muted">{label}</p>
          <p className="mt-2 text-2xl font-bold tracking-[-0.02em] text-text-primary tabular-nums">
            {value}
          </p>
          {(trend || hint) && (
            <div className="mt-2.5 flex flex-wrap items-center gap-2">
              {trend && (
                <span
                  className={cn(
                    "inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold",
                    TREND_CLASSES[trend.direction],
                  )}
                >
                  {trend.label}
                </span>
              )}
              {hint && <span className="text-xs text-text-subtle">{hint}</span>}
            </div>
          )}
        </div>
        <div
          className={cn(
            "flex h-11 w-11 shrink-0 items-center justify-center rounded-full border",
            STAT_ICON_TONES[tone],
          )}
          aria-hidden="true"
        >
          {icon}
        </div>
      </div>
    </Card>
  );
}
