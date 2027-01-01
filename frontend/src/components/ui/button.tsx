import { Loader2 } from "lucide-react";
import { forwardRef, type ButtonHTMLAttributes, type ReactNode } from "react";

import { cn } from "@/lib/utils";

export type ButtonVariant = "primary" | "secondary" | "navy" | "outline" | "ghost" | "danger";
export type ButtonSize = "sm" | "md" | "lg" | "icon";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  isLoading?: boolean;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
}

const VARIANT_CLASSES: Record<ButtonVariant, string> = {
  primary:
    "bg-brand-primary text-white shadow-[var(--shadow-button)] hover:bg-brand-primary-hover active:bg-brand-cobalt focus-visible:ring-brand-primary/35",
  secondary:
    "bg-brand-tint text-brand-primary border border-transparent hover:bg-brand-tint-hover active:bg-brand-primary/18 focus-visible:ring-brand-primary/25",
  navy: "bg-brand-navy text-white hover:bg-brand-navy-soft active:bg-brand-navy focus-visible:ring-brand-navy/35",
  outline:
    "bg-surface-card text-text-primary border border-surface-slate hover:bg-surface-canvas hover:border-brand-primary/35 active:bg-surface-mist focus-visible:ring-brand-primary/25",
  ghost:
    "bg-transparent text-text-body hover:bg-surface-mist hover:text-text-primary active:bg-surface-slate/60 focus-visible:ring-brand-primary/25",
  danger:
    "bg-[var(--status-danger)] text-white hover:opacity-90 active:opacity-85 focus-visible:ring-[var(--status-danger)]/35",
};

const SIZE_CLASSES: Record<ButtonSize, string> = {
  sm: "h-8.5 px-3.5 text-xs gap-1.5 rounded-xl",
  md: "h-10 px-4.5 text-sm gap-2 rounded-xl",
  lg: "h-11 px-5.5 text-sm gap-2.5 rounded-xl",
  icon: "h-9.5 w-9.5 rounded-xl p-0",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = "primary",
      size = "md",
      isLoading = false,
      disabled,
      leftIcon,
      rightIcon,
      children,
      type = "button",
      ...props
    },
    ref,
  ) => {
    const isDisabled = disabled || isLoading;

    return (
      <button
        ref={ref}
        type={type}
        disabled={isDisabled}
        aria-busy={isLoading || undefined}
        className={cn(
          "inline-flex shrink-0 items-center justify-center font-medium whitespace-nowrap transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-55 cursor-pointer",
          VARIANT_CLASSES[variant],
          SIZE_CLASSES[size],
          className,
        )}
        {...props}
      >
        {isLoading ? (
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
        ) : (
          leftIcon && (
            <span className="inline-flex shrink-0 items-center" aria-hidden="true">
              {leftIcon}
            </span>
          )
        )}
        {children}
        {!isLoading && rightIcon && (
          <span className="inline-flex shrink-0 items-center" aria-hidden="true">
            {rightIcon}
          </span>
        )}
      </button>
    );
  },
);

Button.displayName = "Button";
