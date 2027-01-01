import type { HTMLAttributes, ReactNode } from "react";

import { cn } from "@/lib/utils";

export type StatusTone = "primary" | "info" | "success" | "warning" | "danger" | "neutral" | "navy";

export interface StatusPreset {
  label: string;
  tone: StatusTone;
  pulse?: boolean;
}

/**
 * Shared semantic mappings for Healthcare Management System workflows:
 * triage urgency, appointments, visits, queue entries, prescriptions, and records.
 */
export const STATUS_PRESETS: Record<string, StatusPreset> = {
  // Triage urgency
  emergency: { label: "Emergency", tone: "danger", pulse: true },
  emergency_escalated: { label: "Emergency Escalated", tone: "danger", pulse: true },
  urgent: { label: "Urgent", tone: "warning" },
  same_day: { label: "Same-Day", tone: "warning" },
  moderate: { label: "Moderate", tone: "info" },
  routine: { label: "Routine", tone: "success" },
  low: { label: "Low", tone: "success" },

  // Triage & Clinical lifecycle
  in_progress: { label: "In Progress", tone: "info" },
  triaged: { label: "Triaged", tone: "primary" },
  open: { label: "Open", tone: "info" },
  in_consultation: { label: "In Consultation", tone: "primary", pulse: true },
  awaiting_lab: { label: "Awaiting Lab", tone: "warning" },
  waiting: { label: "Waiting", tone: "warning" },
  checked_in: { label: "Checked In", tone: "info" },
  booked: { label: "Booked", tone: "primary" },
  completed: { label: "Completed", tone: "success" },
  closed: { label: "Closed", tone: "navy" },

  // Pharmacy & Orders
  issued: { label: "Issued", tone: "primary" },
  partially_dispensed: { label: "Partially Dispensed", tone: "warning" },
  dispensed: { label: "Dispensed", tone: "success" },

  // Generic records
  active: { label: "Active", tone: "success" },
  inactive: { label: "Inactive", tone: "neutral" },
  pending: { label: "Pending", tone: "warning" },
  draft: { label: "Draft", tone: "neutral" },
  cancelled: { label: "Cancelled", tone: "neutral" },
  no_show: { label: "No-Show", tone: "danger" },
};

export type KnownStatus = keyof typeof STATUS_PRESETS;

const TONE_CLASSES: Record<StatusTone, { wrapper: string; dot: string }> = {
  primary: {
    wrapper: "bg-brand-tint text-brand-primary border-brand-primary/15",
    dot: "bg-brand-primary",
  },
  info: {
    wrapper:
      "bg-[var(--status-info-bg)] text-[var(--status-info)] border-[var(--status-info-border)]",
    dot: "bg-[var(--status-info)]",
  },
  success: {
    wrapper:
      "bg-[var(--status-success-bg)] text-[var(--status-success)] border-[var(--status-success-border)]",
    dot: "bg-[var(--status-success)]",
  },
  warning: {
    wrapper:
      "bg-[var(--status-warning-bg)] text-[var(--status-warning)] border-[var(--status-warning-border)]",
    dot: "bg-[var(--status-warning)]",
  },
  danger: {
    wrapper:
      "bg-[var(--status-danger-bg)] text-[var(--status-danger)] border-[var(--status-danger-border)]",
    dot: "bg-[var(--status-danger)]",
  },
  neutral: {
    wrapper: "bg-surface-mist text-text-muted border-surface-slate",
    dot: "bg-text-subtle",
  },
  navy: {
    wrapper: "bg-brand-navy text-white border-brand-navy",
    dot: "bg-brand-sky",
  },
};

const SIZE_CLASSES = {
  sm: "px-2 py-0.5 text-[11px] gap-1.5",
  md: "px-2.5 py-1 text-xs gap-1.5",
};

function formatStatusFallback(status: string): string {
  return status
    .replaceAll("_", " ")
    .replaceAll("-", " ")
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export interface StatusBadgeProps extends HTMLAttributes<HTMLSpanElement> {
  /** Predefined workflow status key (e.g. "emergency", "checked_in", "completed"). */
  status?: string;
  /** Override semantic color tone. */
  tone?: StatusTone;
  size?: "sm" | "md";
  /** Show leading indicator dot. Defaults to true. */
  dot?: boolean;
  /** Animate the indicator dot for live or critical states. */
  pulse?: boolean;
  /** Optional icon rendered instead of the dot. */
  icon?: ReactNode;
}

export function StatusBadge({
  status,
  tone,
  size = "md",
  dot = true,
  pulse,
  icon,
  children,
  className,
  ...props
}: StatusBadgeProps) {
  const normalizedKey = status?.trim().toLowerCase().replaceAll("-", "_").replaceAll(" ", "_");
  const preset = normalizedKey ? STATUS_PRESETS[normalizedKey] : undefined;

  const resolvedTone: StatusTone = tone ?? preset?.tone ?? "neutral";
  const resolvedPulse = pulse ?? preset?.pulse ?? false;
  const label = children ?? preset?.label ?? (status ? formatStatusFallback(status) : null);
  const styles = TONE_CLASSES[resolvedTone];

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border font-medium leading-none whitespace-nowrap tracking-[0.01em]",
        styles.wrapper,
        SIZE_CLASSES[size],
        className,
      )}
      {...props}
    >
      {icon ? (
        <span className="inline-flex shrink-0 items-center" aria-hidden="true">
          {icon}
        </span>
      ) : (
        dot && (
          <span className="relative inline-flex h-1.5 w-1.5 shrink-0" aria-hidden="true">
            {resolvedPulse && (
              <span
                className={cn(
                  "absolute inline-flex h-full w-full animate-ping rounded-full opacity-75",
                  styles.dot,
                )}
              />
            )}
            <span className={cn("relative inline-flex h-1.5 w-1.5 rounded-full", styles.dot)} />
          </span>
        )
      )}
      {label}
    </span>
  );
}
