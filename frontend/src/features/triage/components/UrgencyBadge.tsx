import { AlertTriangle, CheckCircle2, Clock } from "lucide-react";
import { cn } from "@/lib/utils";
import type { UrgencyLevel } from "../types";

const URGENCY_STYLES: Record<
  UrgencyLevel,
  { label: string; className: string; dotClass: string; Icon: typeof AlertTriangle }
> = {
  emergency: {
    label: "Emergency",
    className: "border-red-200 bg-red-50 text-red-800",
    dotClass: "bg-red-600",
    Icon: AlertTriangle,
  },
  same_day: {
    label: "Same-day",
    className: "border-amber-200 bg-amber-50 text-amber-900",
    dotClass: "bg-amber-500",
    Icon: Clock,
  },
  routine: {
    label: "Routine",
    className: "border-emerald-200 bg-emerald-50 text-emerald-800",
    dotClass: "bg-emerald-600",
    Icon: CheckCircle2,
  },
};

export function UrgencyBadge({
  urgency,
  size = "md",
  className,
}: {
  urgency: UrgencyLevel;
  size?: "sm" | "md" | "lg";
  className?: string;
}) {
  const meta = URGENCY_STYLES[urgency];
  const Icon = meta.Icon;

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border font-semibold whitespace-nowrap",
        meta.className,
        size === "sm" && "px-2 py-0.5 text-[11px]",
        size === "md" && "px-2.5 py-1 text-xs",
        size === "lg" && "px-3.5 py-1.5 text-sm",
        className,
      )}
    >
      <Icon
        className={cn(size === "sm" ? "h-3 w-3" : size === "md" ? "h-3.5 w-3.5" : "h-4 w-4")}
        aria-hidden="true"
      />
      {meta.label}
    </span>
  );
}

export function StatusBadge({
  label,
  tone = "slate",
  className,
}: {
  label: string;
  tone?: "slate" | "blue" | "teal" | "amber" | "emerald" | "red" | "purple";
  className?: string;
}) {
  const toneClasses: Record<typeof tone, string> = {
    slate: "border-slate-200 bg-slate-100 text-slate-700",
    blue: "border-blue-200 bg-blue-50 text-blue-800",
    teal: "border-teal-200 bg-teal-50 text-teal-800",
    amber: "border-amber-200 bg-amber-50 text-amber-900",
    emerald: "border-emerald-200 bg-emerald-50 text-emerald-800",
    red: "border-red-200 bg-red-50 text-red-800",
    purple: "border-purple-200 bg-purple-50 text-purple-800",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium whitespace-nowrap",
        toneClasses[tone],
        className,
      )}
    >
      {label}
    </span>
  );
}

export function humanizeKey(value: string): string {
  return value.replaceAll("_", " ").replace(/\b\w/g, (ch) => ch.toUpperCase());
}
