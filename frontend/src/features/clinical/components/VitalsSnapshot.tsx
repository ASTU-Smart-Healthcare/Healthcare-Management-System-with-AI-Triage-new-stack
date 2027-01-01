"use client";

import { Activity, AlertTriangle } from "lucide-react";
import { cn } from "@/lib/utils";
import type { VitalsRecord } from "../types";
import { calculateBmi, detectVitalFlags } from "../utils/vitals";

export function VitalsSnapshot({ vitals }: { vitals: VitalsRecord | null }) {
  if (!vitals) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4 text-sm text-slate-600">
        No vitals recorded yet for this queue entry. Record vitals on the Nurse Vitals page before
        consultation.
      </div>
    );
  }

  const bmi = calculateBmi(vitals.weightKg, vitals.heightCm);
  const flags = detectVitalFlags(vitals);
  const flagMap = new Map(flags.map((f) => [f.field, f.severity]));

  const metrics: Array<{
    label: string;
    value: string;
    unit: string;
    severity?: "critical" | "warning";
  }> = [
    {
      label: "Blood Pressure",
      value: `${vitals.systolicBp}/${vitals.diastolicBp}`,
      unit: "mmHg",
      severity: flagMap.get("systolicBp"),
    },
    {
      label: "Heart Rate",
      value: String(vitals.heartRate),
      unit: "bpm",
      severity: flagMap.get("heartRate"),
    },
    {
      label: "Resp. Rate",
      value: String(vitals.respiratoryRate),
      unit: "breaths/min",
      severity: flagMap.get("respiratoryRate"),
    },
    {
      label: "Temperature",
      value: vitals.temperatureC.toFixed(1),
      unit: "°C",
      severity: flagMap.get("temperatureC"),
    },
    {
      label: "SpO₂",
      value: String(vitals.spo2Percent),
      unit: "%",
      severity: flagMap.get("spo2Percent"),
    },
    {
      label: "Pain Score",
      value: vitals.painScore !== undefined ? `${vitals.painScore}/10` : "—",
      unit: "numeric",
    },
    {
      label: "Weight / Height",
      value:
        vitals.weightKg !== undefined || vitals.heightCm !== undefined
          ? `${vitals.weightKg ?? "—"} / ${vitals.heightCm ?? "—"}`
          : "—",
      unit: "kg / cm",
    },
    {
      label: "BMI",
      value: bmi !== null ? bmi.toFixed(1) : "—",
      unit: "kg/m²",
    },
  ];

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
        <span className="inline-flex items-center gap-1.5 font-medium text-slate-700">
          <Activity className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
          Latest Vitals (Single Source of Truth)
        </span>
        <span>
          Recorded by {vitals.recordedBy} · {new Date(vitals.recordedAt).toLocaleTimeString()}
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        {metrics.map((metric) => (
          <div
            key={metric.label}
            className={cn(
              "rounded-xl border p-3",
              metric.severity === "critical"
                ? "border-red-300 bg-red-50"
                : metric.severity === "warning"
                  ? "border-amber-300 bg-amber-50"
                  : "border-slate-200 bg-white",
            )}
          >
            <p className="text-[11px] font-medium text-slate-500">{metric.label}</p>
            <p
              className={cn(
                "mt-0.5 text-base font-bold",
                metric.severity === "critical"
                  ? "text-red-800"
                  : metric.severity === "warning"
                    ? "text-amber-900"
                    : "text-slate-900",
              )}
            >
              {metric.value}
            </p>
            <p className="text-[10px] text-slate-500">{metric.unit}</p>
          </div>
        ))}
      </div>

      {flags.length > 0 && (
        <ul className="space-y-1.5">
          {flags.map((flag) => (
            <li
              key={flag.message}
              className={cn(
                "flex items-center gap-2 rounded-lg border px-3 py-1.5 text-xs font-medium",
                flag.severity === "critical"
                  ? "border-red-200 bg-red-50 text-red-900"
                  : "border-amber-200 bg-amber-50 text-amber-900",
              )}
            >
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              {flag.message}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
