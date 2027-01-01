"use client";

import {
  AlertTriangle,
  ArrowRight,
  Building2,
  Cpu,
  History,
  Info,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { cn } from "@/lib/utils";
import type { TriageSessionResult } from "../types";
import { StatusBadge, UrgencyBadge, humanizeKey } from "./UrgencyBadge";

export function TriageResultCard({
  result,
  onReset,
  showActions = true,
}: {
  result: TriageSessionResult;
  onReset?: () => void;
  showActions?: boolean;
}) {
  const t = useTranslations("triage");

  const cardBorder =
    result.finalUrgency === "emergency"
      ? "border-red-300 bg-red-50/40"
      : result.finalUrgency === "same_day"
        ? "border-amber-300 bg-amber-50/40"
        : "border-emerald-300 bg-emerald-50/40";

  const sourceLabel =
    result.decisionSource === "red_flag_rule"
      ? t("sourceRedFlag")
      : result.decisionSource === "conservative_fallback"
        ? t("sourceFallback")
        : t("sourceLlm");

  return (
    <section
      aria-live="polite"
      className={cn("rounded-2xl border-2 p-5 shadow-sm sm:p-6", cardBorder)}
    >
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1.5">
          <p className="text-xs font-semibold tracking-wide text-slate-600 uppercase">
            {t("resultHeading")}
          </p>
          <div className="flex flex-wrap items-center gap-2">
            <UrgencyBadge urgency={result.finalUrgency} size="lg" />
            {result.status === "overridden" && (
              <StatusBadge label={t("statusOverridden")} tone="purple" />
            )}
            {result.flaggedForNurseReview && (
              <StatusBadge label={t("flaggedNurseReview")} tone="amber" />
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-right shadow-xs">
          <p className="text-[11px] font-medium text-slate-500">{t("ruleSetVersion")}</p>
          <p className="font-mono text-xs font-semibold text-slate-900">{result.ruleSetVersion}</p>
          <p className="mt-0.5 text-[11px] text-slate-500">
            ID: <span className="font-mono">{result.id}</span>
          </p>
        </div>
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-3.5">
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
            <Building2 className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
            {t("suggestedDepartment")}
          </div>
          <p className="mt-1 text-sm font-semibold text-slate-900">{result.finalDepartmentName}</p>
          <p className="font-mono text-[11px] text-slate-500">{result.finalDepartmentCode}</p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-3.5">
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
            {result.decisionSource === "red_flag_rule" ? (
              <ShieldAlert className="h-3.5 w-3.5 text-red-600" aria-hidden="true" />
            ) : (
              <Cpu className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
            )}
            {t("decisionSource")}
          </div>
          <p className="mt-1 text-sm font-semibold text-slate-900">{sourceLabel}</p>
          <p className="text-[11px] text-slate-500">
            {result.llmCalled ? t("llmCalledYes") : t("llmCalledNo")}
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-3.5">
          <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
            <ShieldCheck className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
            {t("confidenceLabel")}
          </div>
          <p className="mt-1 text-sm font-semibold text-slate-900">
            {typeof result.confidence === "number"
              ? `${Math.round(result.confidence * 100)}%`
              : result.decisionSource === "red_flag_rule"
                ? t("deterministic")
                : t("notApplicable")}
          </p>
          <p className="text-[11px] text-slate-500">
            {t("ageSexSummary", { ageBand: result.ageBand, sex: humanizeKey(result.sex) })}
          </p>
        </div>
      </div>

      {result.matchedRules.length > 0 && (
        <div className="mt-4 rounded-xl border border-red-200 bg-red-50 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-red-900">
            <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
            {t("matchedRedFlags")}
          </div>
          <ul className="mt-2 space-y-2">
            {result.matchedRules.map((rule) => (
              <li
                key={rule.code}
                className="rounded-lg border border-red-200/80 bg-white/80 px-3 py-2 text-xs text-red-900"
              >
                <span className="font-mono font-semibold">{rule.code}</span> —{" "}
                <span className="font-semibold">{rule.name}:</span> {rule.description}
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-4 rounded-xl border border-slate-200 bg-white p-4">
        <p className="text-xs font-semibold text-slate-700">{t("reasoningHeading")}</p>
        <p className="mt-1 text-sm leading-relaxed text-slate-700">{result.reasoningSummary}</p>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {result.selectedConcepts.map((concept) => (
            <span
              key={concept}
              className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-700"
            >
              {humanizeKey(concept)}
            </span>
          ))}
        </div>
      </div>

      {result.overrideHistory.length > 0 && (
        <div className="mt-4 rounded-xl border border-purple-200 bg-purple-50/70 p-4">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-purple-900">
            <History className="h-3.5 w-3.5" aria-hidden="true" />
            {t("overrideHistory")}
          </div>
          <ul className="mt-2 space-y-2">
            {result.overrideHistory.map((item) => (
              <li
                key={item.id}
                className="rounded-lg border border-purple-200 bg-white px-3 py-2 text-xs text-slate-700"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 font-semibold text-slate-900">
                  <span>
                    {humanizeKey(item.previousUrgency)} → {humanizeKey(item.newUrgency)} (
                    {item.newDepartmentCode})
                  </span>
                  <span className="text-[11px] font-normal text-slate-500">
                    {item.overriddenBy} · {new Date(item.overriddenAt).toLocaleTimeString()}
                  </span>
                </div>
                <p className="mt-1 text-slate-700">{item.reason}</p>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-4 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-950">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
        <p>{t("disclaimer")}</p>
      </div>

      {result.sourceMode === "mock" && (
        <p className="mt-2 text-[11px] text-slate-500">{t("mockPreviewNotice")}</p>
      )}

      {showActions && (
        <div className="mt-5 flex flex-wrap items-center gap-3">
          {onReset && (
            <button
              type="button"
              onClick={onReset}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              {t("startNew")}
            </button>
          )}
          <Link
            href={`/nurse/vitals?sessionId=${encodeURIComponent(result.id)}`}
            className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white hover:bg-teal-800"
          >
            {t("openNurseReview")}
            <ArrowRight className="h-4 w-4" aria-hidden="true" />
          </Link>
        </div>
      )}
    </section>
  );
}
