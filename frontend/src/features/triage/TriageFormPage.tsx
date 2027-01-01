"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardCheck,
  Loader2,
  Lock,
  ShieldAlert,
  Stethoscope,
  UserRound,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState, type FormEvent } from "react";
import { cn } from "@/lib/utils";
import { fetchActiveTriageRuleSet, submitTriageSession } from "./api";
import { TriageNav } from "./components/TriageNav";
import { TriageResultCard } from "./components/TriageResultCard";
import type {
  TriageMode,
  TriageSessionResult,
  TriageSubmitPayload,
  TriageVitalsInput,
} from "./types";

const AGE_BANDS: Array<TriageSubmitPayload["ageBand"]> = ["0-5", "6-17", "18-39", "40-64", "65+"];

const SEX_OPTIONS: Array<{ value: TriageSubmitPayload["sex"]; labelKey: string }> = [
  { value: "female", labelKey: "sexFemale" },
  { value: "male", labelKey: "sexMale" },
  { value: "other", labelKey: "sexOther" },
];

export function TriageFormPage() {
  const t = useTranslations("triage");

  const { data, isLoading } = useQuery({
    queryKey: ["triage-rule-set-active"],
    queryFn: fetchActiveTriageRuleSet,
  });

  const ruleSet = data?.ruleSet;
  const sourceMode = data?.sourceMode ?? "mock";

  const [mode, setMode] = useState<TriageMode>("patient");
  const [ageBand, setAgeBand] = useState<TriageSubmitPayload["ageBand"] | "">("");
  const [sex, setSex] = useState<TriageSubmitPayload["sex"] | "">("");
  const [answers, setAnswers] = useState<Record<string, string[]>>({});
  const [optionalNote, setOptionalNote] = useState("");
  const [vitals, setVitals] = useState<TriageVitalsInput>({});
  const [formError, setFormError] = useState("");
  const [result, setResult] = useState<TriageSessionResult | null>(null);

  const orderedQuestions = useMemo(
    () => (ruleSet ? [...ruleSet.questions].sort((a, b) => a.displayOrder - b.displayOrder) : []),
    [ruleSet],
  );

  const requiredQuestions = useMemo(
    () => orderedQuestions.filter((q) => q.required),
    [orderedQuestions],
  );

  const answeredRequiredCount = useMemo(() => {
    let count = 0;
    if (ageBand) count += 1;
    if (sex) count += 1;
    requiredQuestions.forEach((q) => {
      if ((answers[q.code] ?? []).length > 0) count += 1;
    });
    return count;
  }, [ageBand, sex, requiredQuestions, answers]);

  const totalRequiredCount = 2 + requiredQuestions.length;
  const progressPercent =
    totalRequiredCount > 0 ? Math.round((answeredRequiredCount / totalRequiredCount) * 100) : 0;

  const submitMutation = useMutation({
    mutationFn: (payload: TriageSubmitPayload) => {
      if (!ruleSet) {
        throw new Error("Triage rule set is not loaded.");
      }
      return submitTriageSession(payload, ruleSet);
    },
    onSuccess: (sessionResult) => {
      setResult(sessionResult);
      setFormError("");
      window.scrollTo({ top: 0, behavior: "smooth" });
    },
    onError: () => {
      setFormError(t("submitError"));
    },
  });

  function toggleOption(
    questionCode: string,
    conceptKey: string,
    inputType: "single_select" | "multi_select",
  ) {
    setAnswers((prev) => {
      const current = prev[questionCode] ?? [];
      if (inputType === "single_select") {
        return { ...prev, [questionCode]: [conceptKey] };
      }
      return {
        ...prev,
        [questionCode]: current.includes(conceptKey)
          ? current.filter((item) => item !== conceptKey)
          : [...current, conceptKey],
      };
    });
  }

  function updateVital(field: keyof TriageVitalsInput, rawValue: string) {
    setVitals((prev) => ({
      ...prev,
      [field]: rawValue === "" ? undefined : Number(rawValue),
    }));
  }

  function handleReset() {
    setResult(null);
    setAgeBand("");
    setSex("");
    setAnswers({});
    setOptionalNote("");
    setVitals({});
    setFormError("");
  }

  function handleSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!ruleSet) return;

    if (!ageBand || !sex) {
      setFormError(t("errorDemographics"));
      return;
    }

    const missingRequired = requiredQuestions.find((q) => (answers[q.code] ?? []).length === 0);
    if (missingRequired) {
      setFormError(t("errorMissingQuestion", { question: missingRequired.prompt }));
      return;
    }

    if (
      mode === "nurse" &&
      vitals.spo2Percent !== undefined &&
      (vitals.spo2Percent < 50 || vitals.spo2Percent > 100)
    ) {
      setFormError(t("errorInvalidSpo2"));
      return;
    }

    const chiefComplaintConcept = answers.chief_complaint?.[0] ?? "";
    const cleanVitals =
      mode === "nurse"
        ? Object.fromEntries(
            Object.entries(vitals).filter(
              ([, val]) => typeof val === "number" && !Number.isNaN(val),
            ),
          )
        : undefined;

    submitMutation.mutate({
      mode,
      ruleSetVersion: ruleSet.version,
      ageBand,
      sex,
      chiefComplaintConcept,
      answers,
      optionalNote: optionalNote.trim() || undefined,
      vitals: cleanVitals && Object.keys(cleanVitals).length > 0 ? cleanVitals : undefined,
    });
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <TriageNav />

      <main className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              {t("title")}
            </h1>
            <p className="mt-1.5 max-w-2xl text-sm text-slate-600">{t("subtitle")}</p>
          </div>

          {ruleSet && (
            <div className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs shadow-xs">
              <p className="text-slate-500">{t("activeRuleSet")}</p>
              <p className="font-mono font-semibold text-slate-900">{ruleSet.version}</p>
            </div>
          )}
        </div>

        {sourceMode === "mock" && (
          <div
            role="note"
            className="mt-4 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <span>{t("offlineFallbackBanner")}</span>
          </div>
        )}

        <div className="mt-6">
          {isLoading ? (
            <div className="flex items-center justify-center rounded-2xl border border-slate-200 bg-white p-12 text-sm text-slate-600">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-teal-700" aria-hidden="true" />
              {t("loadingQuestions")}
            </div>
          ) : result ? (
            <TriageResultCard result={result} onReset={handleReset} />
          ) : (
            <form onSubmit={handleSubmit} className="space-y-6">
              {/* Mode selector: Patient home intake vs Nurse desk intake */}
              <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-sm font-semibold text-slate-900">{t("intakeModeLabel")}</h2>
                    <p className="text-xs text-slate-500">{t("intakeModeHelp")}</p>
                  </div>

                  <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-1">
                    <button
                      type="button"
                      onClick={() => setMode("patient")}
                      className={cn(
                        "inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-colors",
                        mode === "patient"
                          ? "bg-white text-teal-800 shadow-xs"
                          : "text-slate-600 hover:text-slate-900",
                      )}
                    >
                      <UserRound className="h-3.5 w-3.5" aria-hidden="true" />
                      {t("modePatient")}
                    </button>
                    <button
                      type="button"
                      onClick={() => setMode("nurse")}
                      className={cn(
                        "inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-colors",
                        mode === "nurse"
                          ? "bg-white text-teal-800 shadow-xs"
                          : "text-slate-600 hover:text-slate-900",
                      )}
                    >
                      <Stethoscope className="h-3.5 w-3.5" aria-hidden="true" />
                      {t("modeNurse")}
                    </button>
                  </div>
                </div>

                {/* Progress bar */}
                <div className="mt-4">
                  <div className="flex items-center justify-between text-xs text-slate-600">
                    <span>{t("progressLabel")}</span>
                    <span className="font-semibold text-teal-800">{progressPercent}%</span>
                  </div>
                  <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-teal-600 transition-all duration-300"
                      style={{ width: `${progressPercent}%` }}
                    />
                  </div>
                </div>
              </section>

              {/* Privacy / data minimization notice + age band & sex */}
              <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs sm:p-6">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h2 className="text-base font-semibold text-slate-900">
                      {t("demographicsHeading")}
                    </h2>
                    <p className="mt-0.5 text-xs text-slate-500">{t("demographicsHelp")}</p>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2.5 py-1 text-[11px] font-medium text-teal-800">
                    <Lock className="h-3 w-3" aria-hidden="true" />
                    {t("privacyPill")}
                  </span>
                </div>

                <div className="mt-4 grid gap-4 sm:grid-cols-2">
                  <div>
                    <label
                      htmlFor="triage-age-band"
                      className="block text-sm font-medium text-slate-800"
                    >
                      {t("ageBandLabel")} *
                    </label>
                    <select
                      id="triage-age-band"
                      value={ageBand}
                      onChange={(e) =>
                        setAgeBand(e.target.value as TriageSubmitPayload["ageBand"] | "")
                      }
                      className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
                    >
                      <option value="">{t("chooseOption")}</option>
                      {AGE_BANDS.map((band) => (
                        <option key={band} value={band}>
                          {band} years
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <span className="block text-sm font-medium text-slate-800">
                      {t("sexLabel")} *
                    </span>
                    <div className="mt-1.5 grid grid-cols-3 gap-2">
                      {SEX_OPTIONS.map((opt) => {
                        const selected = sex === opt.value;
                        return (
                          <button
                            key={opt.value}
                            type="button"
                            onClick={() => setSex(opt.value)}
                            aria-pressed={selected}
                            className={cn(
                              "rounded-lg border px-3 py-2 text-sm font-medium transition-colors",
                              selected
                                ? "border-teal-700 bg-teal-50 text-teal-900 ring-1 ring-teal-700"
                                : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50",
                            )}
                          >
                            {t(opt.labelKey)}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              </section>

              {/* Guided DB-driven questions */}
              {orderedQuestions.map((question, idx) => {
                const selectedValues = answers[question.code] ?? [];
                const isDangerSection = question.category === "risk_factor";

                return (
                  <section
                    key={question.id}
                    className={cn(
                      "rounded-2xl border p-5 shadow-xs sm:p-6",
                      isDangerSection ? "border-red-200 bg-red-50/30" : "border-slate-200 bg-white",
                    )}
                  >
                    <div className="flex items-start gap-3">
                      <span
                        className={cn(
                          "mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-bold",
                          isDangerSection ? "bg-red-100 text-red-800" : "bg-teal-100 text-teal-800",
                        )}
                      >
                        {idx + 1}
                      </span>
                      <div className="flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <h2 className="text-base font-semibold text-slate-900">
                            {question.prompt}
                            {question.required && <span className="ml-1 text-red-600">*</span>}
                          </h2>
                          {isDangerSection && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2 py-0.5 text-[11px] font-semibold text-red-800">
                              <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                              {t("redFlagScreenLabel")}
                            </span>
                          )}
                        </div>
                        {question.helpText && (
                          <p className="mt-0.5 text-xs text-slate-600">{question.helpText}</p>
                        )}

                        <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
                          {question.options.map((opt) => {
                            const selected = selectedValues.includes(opt.conceptKey);
                            return (
                              <button
                                key={`${question.code}-${opt.value}`}
                                type="button"
                                aria-pressed={selected}
                                onClick={() =>
                                  toggleOption(question.code, opt.conceptKey, question.inputType)
                                }
                                className={cn(
                                  "flex items-start justify-between gap-2 rounded-xl border p-3.5 text-left transition-all",
                                  selected
                                    ? isDangerSection
                                      ? "border-red-600 bg-red-50 text-red-950 ring-1 ring-red-600"
                                      : "border-teal-700 bg-teal-50 text-teal-950 ring-1 ring-teal-700"
                                    : "border-slate-200 bg-white text-slate-800 hover:border-slate-300 hover:bg-slate-50",
                                )}
                              >
                                <div>
                                  <span className="block text-sm font-medium">{opt.label}</span>
                                  {opt.description && (
                                    <span className="mt-0.5 block text-xs text-slate-500">
                                      {opt.description}
                                    </span>
                                  )}
                                </div>
                                {selected && (
                                  <CheckCircle2
                                    className={cn(
                                      "mt-0.5 h-4 w-4 shrink-0",
                                      isDangerSection ? "text-red-700" : "text-teal-700",
                                    )}
                                    aria-hidden="true"
                                  />
                                )}
                              </button>
                            );
                          })}
                        </div>
                      </div>
                    </div>
                  </section>
                );
              })}

              {/* Optional vitals section when Nurse mode is selected */}
              {mode === "nurse" && (
                <section className="rounded-2xl border border-teal-200 bg-teal-50/40 p-5 shadow-xs sm:p-6">
                  <h2 className="text-base font-semibold text-slate-900">
                    {t("nurseVitalsHeading")}
                  </h2>
                  <p className="mt-0.5 text-xs text-slate-600">{t("nurseVitalsHelp")}</p>

                  <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
                    <label className="text-xs font-medium text-slate-700">
                      SpO₂ (%)
                      <input
                        type="number"
                        min={50}
                        max={100}
                        placeholder="e.g. 98"
                        value={vitals.spo2Percent ?? ""}
                        onChange={(e) => updateVital("spo2Percent", e.target.value)}
                        className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
                      />
                    </label>
                    <label className="text-xs font-medium text-slate-700">
                      Temperature (°C)
                      <input
                        type="number"
                        step="0.1"
                        min={30}
                        max={45}
                        placeholder="e.g. 37.2"
                        value={vitals.temperatureC ?? ""}
                        onChange={(e) => updateVital("temperatureC", e.target.value)}
                        className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
                      />
                    </label>
                    <label className="text-xs font-medium text-slate-700">
                      Heart Rate (bpm)
                      <input
                        type="number"
                        min={20}
                        max={250}
                        placeholder="e.g. 82"
                        value={vitals.heartRate ?? ""}
                        onChange={(e) => updateVital("heartRate", e.target.value)}
                        className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
                      />
                    </label>
                    <label className="text-xs font-medium text-slate-700">
                      Systolic BP (mmHg)
                      <input
                        type="number"
                        min={40}
                        max={300}
                        placeholder="e.g. 120"
                        value={vitals.systolicBp ?? ""}
                        onChange={(e) => updateVital("systolicBp", e.target.value)}
                        className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
                      />
                    </label>
                    <label className="text-xs font-medium text-slate-700">
                      Diastolic BP (mmHg)
                      <input
                        type="number"
                        min={20}
                        max={200}
                        placeholder="e.g. 80"
                        value={vitals.diastolicBp ?? ""}
                        onChange={(e) => updateVital("diastolicBp", e.target.value)}
                        className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
                      />
                    </label>
                    <label className="text-xs font-medium text-slate-700">
                      Resp. Rate (/min)
                      <input
                        type="number"
                        min={4}
                        max={80}
                        placeholder="e.g. 16"
                        value={vitals.respiratoryRate ?? ""}
                        onChange={(e) => updateVital("respiratoryRate", e.target.value)}
                        className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-teal-600 focus:outline-none"
                      />
                    </label>
                  </div>
                  {typeof vitals.spo2Percent === "number" && vitals.spo2Percent < 90 && (
                    <p
                      role="alert"
                      className="mt-3 flex items-center gap-1.5 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-semibold text-red-900"
                    >
                      <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                      {t("lowSpo2Warning")}
                    </p>
                  )}
                </section>
              )}

              {/* Optional brief context note (no names/identifiers!) */}
              <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs sm:p-6">
                <label
                  htmlFor="triage-optional-note"
                  className="block text-sm font-semibold text-slate-900"
                >
                  {t("optionalNoteLabel")}
                </label>
                <p className="mt-0.5 text-xs text-slate-500">{t("optionalNoteHelp")}</p>
                <textarea
                  id="triage-optional-note"
                  rows={3}
                  maxLength={300}
                  value={optionalNote}
                  onChange={(e) => setOptionalNote(e.target.value)}
                  placeholder={t("optionalNotePlaceholder")}
                  className="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-600 focus:ring-2 focus:ring-teal-600/20 focus:outline-none"
                />
                <p className="mt-1 text-right text-[11px] text-slate-400">
                  {optionalNote.length}/300
                </p>
              </section>

              {formError && (
                <p
                  role="alert"
                  className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm font-medium text-red-800"
                >
                  {formError}
                </p>
              )}

              <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
                <p className="max-w-md text-xs text-slate-500">{t("disclaimer")}</p>
                <button
                  type="submit"
                  disabled={submitMutation.isPending}
                  className="inline-flex items-center gap-2 rounded-xl bg-teal-700 px-6 py-2.5 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-60"
                >
                  {submitMutation.isPending ? (
                    <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  ) : (
                    <ClipboardCheck className="h-4 w-4" aria-hidden="true" />
                  )}
                  {submitMutation.isPending ? t("submitting") : t("submit")}
                </button>
              </div>
            </form>
          )}
        </div>
      </main>
    </div>
  );
}
