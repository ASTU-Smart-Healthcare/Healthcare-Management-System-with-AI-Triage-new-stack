"use client";

import { ChevronDown } from "lucide-react";
import {
  forwardRef,
  useId,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";

import { cn } from "@/lib/utils";

export interface FormFieldProps {
  label?: string;
  htmlFor?: string;
  hint?: string;
  error?: string;
  required?: boolean;
  className?: string;
  children: ReactNode;
}

export function FormField({
  label,
  htmlFor,
  hint,
  error,
  required,
  className,
  children,
}: FormFieldProps) {
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      {label && (
        <label htmlFor={htmlFor} className="text-sm font-medium text-text-primary leading-snug">
          {label}
          {required && (
            <span className="ml-0.5 text-[var(--status-danger)]" aria-hidden="true">
              *
            </span>
          )}
        </label>
      )}
      {children}
      {error ? (
        <p role="alert" className="text-xs font-medium text-[var(--status-danger)]">
          {error}
        </p>
      ) : (
        hint && <p className="text-xs text-text-subtle">{hint}</p>
      )}
    </div>
  );
}

const CONTROL_BASE =
  "w-full rounded-xl border bg-surface-card text-sm text-text-body placeholder:text-text-subtle transition-all duration-150 focus:outline-none focus:ring-2 focus:ring-brand-primary/25 focus:border-brand-primary disabled:cursor-not-allowed disabled:bg-surface-mist/70 disabled:text-text-muted";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  hasError?: boolean;
  leftIcon?: ReactNode;
  rightElement?: ReactNode;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ className, hasError, leftIcon, rightElement, type = "text", ...props }, ref) => {
    const borderClass = hasError
      ? "border-[var(--status-danger)] focus:border-[var(--status-danger)] focus:ring-[var(--status-danger)]/20"
      : "border-surface-slate hover:border-brand-primary/40";

    if (leftIcon || rightElement) {
      return (
        <div className="relative flex items-center">
          {leftIcon && (
            <span
              className="pointer-events-none absolute left-3 inline-flex items-center text-text-subtle [&_svg]:h-4 [&_svg]:w-4"
              aria-hidden="true"
            >
              {leftIcon}
            </span>
          )}
          <input
            ref={ref}
            type={type}
            aria-invalid={hasError || undefined}
            className={cn(
              CONTROL_BASE,
              borderClass,
              "h-10",
              leftIcon ? "pl-9" : "pl-3.5",
              rightElement ? "pr-10" : "pr-3.5",
              className,
            )}
            {...props}
          />
          {rightElement && (
            <span className="absolute right-2.5 inline-flex items-center">{rightElement}</span>
          )}
        </div>
      );
    }

    return (
      <input
        ref={ref}
        type={type}
        aria-invalid={hasError || undefined}
        className={cn(CONTROL_BASE, borderClass, "h-10 px-3.5", className)}
        {...props}
      />
    );
  },
);

Input.displayName = "Input";

export interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  hasError?: boolean;
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ className, hasError, rows = 3, ...props }, ref) => {
    const borderClass = hasError
      ? "border-[var(--status-danger)] focus:border-[var(--status-danger)] focus:ring-[var(--status-danger)]/20"
      : "border-surface-slate hover:border-brand-primary/40";

    return (
      <textarea
        ref={ref}
        rows={rows}
        aria-invalid={hasError || undefined}
        className={cn(CONTROL_BASE, borderClass, "min-h-[88px] resize-y px-3.5 py-2.5", className)}
        {...props}
      />
    );
  },
);

Textarea.displayName = "Textarea";

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  hasError?: boolean;
  options?: SelectOption[];
  placeholder?: string;
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(
  ({ className, hasError, options, placeholder, children, ...props }, ref) => {
    const borderClass = hasError
      ? "border-[var(--status-danger)] focus:border-[var(--status-danger)] focus:ring-[var(--status-danger)]/20"
      : "border-surface-slate hover:border-brand-primary/40";

    return (
      <div className="relative flex items-center">
        <select
          ref={ref}
          aria-invalid={hasError || undefined}
          className={cn(
            CONTROL_BASE,
            borderClass,
            "h-10 appearance-none pl-3.5 pr-9 cursor-pointer",
            className,
          )}
          {...props}
        >
          {placeholder && (
            <option value="" disabled>
              {placeholder}
            </option>
          )}
          {options
            ? options.map((opt) => (
                <option key={opt.value} value={opt.value} disabled={opt.disabled}>
                  {opt.label}
                </option>
              ))
            : children}
        </select>
        <ChevronDown
          className="pointer-events-none absolute right-3 h-4 w-4 text-text-subtle"
          aria-hidden="true"
        />
      </div>
    );
  },
);

Select.displayName = "Select";

export interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "type"> {
  label?: ReactNode;
  description?: string;
}

export const Checkbox = forwardRef<HTMLInputElement, CheckboxProps>(
  ({ className, label, description, id, ...props }, ref) => {
    const generatedId = useId();
    const inputId = id ?? generatedId;

    return (
      <label
        htmlFor={inputId}
        className={cn(
          "inline-flex items-start gap-2.5 select-none",
          props.disabled ? "cursor-not-allowed opacity-60" : "cursor-pointer",
          className,
        )}
      >
        <input
          ref={ref}
          id={inputId}
          type="checkbox"
          className="mt-0.5 h-4 w-4 shrink-0 rounded border-surface-slate text-brand-primary accent-brand-primary focus:ring-2 focus:ring-brand-primary/30 cursor-pointer disabled:cursor-not-allowed"
          {...props}
        />
        {(label || description) && (
          <span className="flex flex-col gap-0.5">
            {label && <span className="text-sm font-medium text-text-primary">{label}</span>}
            {description && <span className="text-xs text-text-muted">{description}</span>}
          </span>
        )}
      </label>
    );
  },
);

Checkbox.displayName = "Checkbox";

export interface SwitchProps {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  label?: string;
  description?: string;
  disabled?: boolean;
  id?: string;
  className?: string;
}

export function Switch({
  checked,
  onCheckedChange,
  label,
  description,
  disabled = false,
  id,
  className,
}: SwitchProps) {
  const generatedId = useId();
  const controlId = id ?? generatedId;

  return (
    <div className={cn("inline-flex items-center justify-between gap-3", className)}>
      {(label || description) && (
        <label
          htmlFor={controlId}
          className={cn(
            "flex flex-col gap-0.5",
            disabled ? "cursor-not-allowed opacity-60" : "cursor-pointer",
          )}
        >
          {label && <span className="text-sm font-medium text-text-primary">{label}</span>}
          {description && <span className="text-xs text-text-muted">{description}</span>}
        </label>
      )}
      <button
        id={controlId}
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onCheckedChange(!checked)}
        className={cn(
          "relative inline-flex h-6 w-11 shrink-0 items-center rounded-full border-2 border-transparent transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-primary/35 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-55 cursor-pointer",
          checked ? "bg-brand-primary" : "bg-surface-slate",
        )}
      >
        <span
          className={cn(
            "pointer-events-none inline-block h-5 w-5 rounded-full bg-white shadow-sm transition-transform duration-150",
            checked ? "translate-x-5" : "translate-x-0",
          )}
        />
      </button>
    </div>
  );
}
