import type { ButtonHTMLAttributes, HTMLAttributes, ReactNode } from "react";

import { cn } from "@/lib/utils";

export interface MenuIconPillProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  icon: ReactNode;
  label: string;
  active?: boolean;
  /** "glass" matches the translucent white pills over blue gradients in the reference design. */
  variant?: "glass" | "light" | "solid";
  size?: "sm" | "md" | "lg";
}

const PILL_SIZE = {
  sm: "h-9 w-9",
  md: "h-11 w-11",
  lg: "h-13 w-13",
};

const PILL_VARIANT = {
  glass: {
    base: "bg-white/15 text-white border border-white/25 backdrop-blur-md hover:bg-white/25",
    active: "bg-white text-brand-primary border-white shadow-lg shadow-brand-navy/20",
  },
  light: {
    base: "bg-surface-mist text-text-body border border-surface-slate hover:bg-brand-tint hover:text-brand-primary hover:border-brand-primary/30",
    active: "bg-brand-primary text-white border-brand-primary shadow-[var(--shadow-button)]",
  },
  solid: {
    base: "bg-brand-navy text-white/85 border border-white/10 hover:bg-brand-navy-soft hover:text-white",
    active: "bg-brand-primary text-white border-brand-primary shadow-[var(--shadow-button)]",
  },
};

/**
 * Circular translucent icon button directly styled after the design reference menu strip.
 */
export function MenuIconPill({
  icon,
  label,
  active = false,
  variant = "glass",
  size = "md",
  className,
  type = "button",
  ...props
}: MenuIconPillProps) {
  const styles = PILL_VARIANT[variant];

  return (
    <button
      type={type}
      title={label}
      aria-label={label}
      aria-pressed={active || undefined}
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-full transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/80 focus-visible:ring-offset-2 focus-visible:ring-offset-brand-primary cursor-pointer",
        PILL_SIZE[size],
        active ? styles.active : styles.base,
        className,
      )}
      {...props}
    >
      <span className="inline-flex items-center justify-center [&_svg]:h-5 [&_svg]:w-5 [&_svg]:stroke-[1.75]">
        {icon}
      </span>
    </button>
  );
}

export interface IconBadgeProps extends HTMLAttributes<HTMLDivElement> {
  icon: ReactNode;
  tone?: "primary" | "navy" | "glass" | "success" | "warning" | "danger" | "neutral";
  size?: "sm" | "md" | "lg";
}

const BADGE_SIZE = {
  sm: "h-8 w-8 [&_svg]:h-4 [&_svg]:w-4",
  md: "h-10 w-10 [&_svg]:h-5 [&_svg]:w-5",
  lg: "h-12 w-12 [&_svg]:h-6 [&_svg]:w-6",
};

const BADGE_TONE = {
  primary: "bg-brand-tint text-brand-primary border-brand-primary/15",
  navy: "bg-brand-navy text-white border-brand-navy",
  glass: "bg-white/15 text-white border-white/25 backdrop-blur-md",
  success:
    "bg-[var(--status-success-bg)] text-[var(--status-success)] border-[var(--status-success-border)]",
  warning:
    "bg-[var(--status-warning-bg)] text-[var(--status-warning)] border-[var(--status-warning-border)]",
  danger:
    "bg-[var(--status-danger-bg)] text-[var(--status-danger)] border-[var(--status-danger-border)]",
  neutral: "bg-surface-mist text-text-muted border-surface-slate",
};

export function IconBadge({
  icon,
  tone = "primary",
  size = "md",
  className,
  ...props
}: IconBadgeProps) {
  return (
    <div
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-full border [&_svg]:stroke-[1.75]",
        BADGE_SIZE[size],
        BADGE_TONE[tone],
        className,
      )}
      aria-hidden="true"
      {...props}
    >
      {icon}
    </div>
  );
}
