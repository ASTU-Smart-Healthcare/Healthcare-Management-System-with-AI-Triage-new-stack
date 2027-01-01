"use client";

import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ClipboardCheck,
  History,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
  UserCheck,
} from "lucide-react";
import { useTranslations } from "next-intl";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { fetchDepartments, loadMockSession, overrideTriageSession } from "@/features/triage/api";
import { TriageNav } from "@/features/triage/components/TriageNav";
import { StatusBadge, UrgencyBadge, humanizeKey } from "@/features/triage/components/UrgencyBadge";
import type {
  DataSourceMode,
  DepartmentRef,
  TriageSessionResult,
  UrgencyLevel,
} from "@/features/triage/types";
import { cn } from "@/lib/utils";
import {
  fetchClinicalQueue,
  recordPatientVitals,
  transitionQueueStatus,
  writeMockQueue,
} from "./api";
import { useVisiblePolling } from "./hooks/useVisiblePolling";
import type { ClinicalQueueItem, VitalsInput } from "./types";
import {
  calculateBmi,
  detectVitalFlags,
  formatMinutesWaiting,
  validateVitals,
} from "./utils/vitals";

type VitalsFormState = {
  systolicBp: string;
  diastolicBp: string;
  heartRate: string;
  respiratoryRate: string;
  temperatureC: string;
  spo2Percent: string;
  weightKg: string;
  heightCm: string;
  painScore: string;
};

const EMPTY_VITALS_FORM: VitalsFormState = {
  systolicBp: "",
  diastolicBp: "",
  heartRate: "",
  respiratoryRate: "",
  temperatureC: "",
  spo2Percent: "",
  weightKg: "",
  heightCm: "",
  painScore: "",
};

function toFormState(item: ClinicalQueueItem | undefined): VitalsFormState {
  if (!item?.vitals) return EMPTY_VITALS_FORM;
  const v = item.vitals;
  return {
    systolicBp: String(v.systolicBp),
    diastolicBp: String(v.diastolicBp),
    heartRate: String(v.heartRate),
    respiratoryRate: String(v.respiratoryRate),
    temperatureC: String(v.temperatureC),
    spo2Percent: String(v.spo2Percent),
    weightKg: v.weightKg !== undefined ? String(v.weightKg) : "",
    heightCm: v.heightCm !== undefined ? String(v.heightCm) : "",
    painScore: v.painScore !== undefined ? String(v.painScore) : "",
  };
}

function parseOptionalNumber(raw: string): number | undefined {
  if (raw.trim() === "") return undefined;
  const num = Number(raw);
  return Number.isNaN(num) ? undefined : num;
}

function queueStatusTone(status: ClinicalQueueItem["status"]) {
  if (status === "ready_for_doctor") return "teal" as const;
  if (status === "in_consultation") return "blue" as const;
  if (status === "done") return "emerald" as const;
  return "amber" as const;
}

export function NurseVitalsPage() {
  const t = useTranslations("clinical");
  const searchParams = useSearchParams();
  const linkedSessionId = searchParams.get("sessionId");

  const [queueItems, setQueueItems] = useState<ClinicalQueueItem[]>([]);
  const [departments, setDepartments] = useState<DepartmentRef[]>([]);
  const [sourceMode, setSourceMode] = useState<DataSourceMode>("mock");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const [selectedId, setSelectedId] = useState<string>("");
  const [searchQuery, setSearchQuery] = useState("");
  const [urgencyFilter, setUrgencyFilter] = useState<"all" | UrgencyLevel>("all");

  const [vitalsForm, setVitalsForm] = useState<VitalsFormState>(EMPTY_VITALS_FORM);
  const [vitalsErrors, setVitalsErrors] = useState<Record<string, string>>({});
  const [savingVitals, setSavingVitals] = useState(false);

  const [overrideUrgency, setOverrideUrgency] = useState<UrgencyLevel>("same_day");
  const [overrideDepartment, setOverrideDepartment] = useState("GENERAL_OPD");
  const [overrideReason, setOverrideReason] = useState("");
  const [confirmRedFlagDowngrade, setConfirmRedFlagDowngrade] = useState(false);
  const [savingOverride, setSavingOverride] = useState(false);
  const [overrideError, setOverrideError] = useState("");

  const [transitioning, setTransitioning] = useState(false);
  const [feedback, setFeedback] = useState<{ tone: "success" | "error"; text: string } | null>(
    null,
  );
  const [linkedSessionBanner, setLinkedSessionBanner] = useState<TriageSessionResult | null>(null);

  const loadData = useCallback(async (isInitial = false) => {
    if (isInitial) setLoading(true);
    else setRefreshing(true);

    try {
      const [queueRes, deptRes] = await Promise.all([fetchClinicalQueue(), fetchDepartments()]);
      setQueueItems(queueRes.items);
      setDepartments(deptRes.departments);
      setSourceMode(queueRes.sourceMode);
      setSelectedId((prev) => prev || queueRes.items[0]?.queueEntryId || "");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadData(true);
  }, [loadData]);

  useEffect(() => {
    if (!linkedSessionId) {
      setLinkedSessionBanner(null);
      return;
    }
    const found = loadMockSession(linkedSessionId);
    if (found) {
      setLinkedSessionBanner(found);
    }
  }, [linkedSessionId]);

  const isPollingActive = useVisiblePolling(
    useCallback(() => {
      void loadData(false);
    }, [loadData]),
    20_000,
  );

  const selectedPatient = useMemo(
    () => queueItems.find((item) => item.queueEntryId === selectedId),
    [queueItems, selectedId],
  );

  useEffect(() => {
    setVitalsForm(toFormState(selectedPatient));
    setVitalsErrors({});
    setFeedback(null);
    setOverrideError("");
    setOverrideReason("");
    setConfirmRedFlagDowngrade(false);

    if (selectedPatient?.triageSession) {
      setOverrideUrgency(selectedPatient.triageSession.finalUrgency);
      setOverrideDepartment(selectedPatient.triageSession.finalDepartmentCode);
    } else if (selectedPatient) {
      setOverrideUrgency(selectedPatient.urgency);
      setOverrideDepartment(selectedPatient.departmentCode);
    }
  }, [selectedPatient]);

  const filteredQueue = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return queueItems.filter((item) => {
      if (urgencyFilter !== "all" && item.urgency !== urgencyFilter) return false;
      if (!q) return true;
      return (
        item.queueNumber.toLowerCase().includes(q) ||
        item.patient.fullName.toLowerCase().includes(q) ||
        item.patient.mrn.toLowerCase().includes(q) ||
        item.departmentName.toLowerCase().includes(q)
      );
    });
  }, [queueItems, searchQuery, urgencyFilter]);

  const parsedVitalsPreview: Partial<VitalsInput> = useMemo(
    () => ({
      systolicBp: parseOptionalNumber(vitalsForm.systolicBp),
      diastolicBp: parseOptionalNumber(vitalsForm.diastolicBp),
      heartRate: parseOptionalNumber(vitalsForm.heartRate),
      respiratoryRate: parseOptionalNumber(vitalsForm.respiratoryRate),
      temperatureC: parseOptionalNumber(vitalsForm.temperatureC),
      spo2Percent: parseOptionalNumber(vitalsForm.spo2Percent),
      weightKg: parseOptionalNumber(vitalsForm.weightKg),
      heightCm: parseOptionalNumber(vitalsForm.heightCm),
      painScore: parseOptionalNumber(vitalsForm.painScore),
    }),
    [vitalsForm],
  );

  const liveFlags = useMemo(() => detectVitalFlags(parsedVitalsPreview), [parsedVitalsPreview]);
  const liveBmi = calculateBmi(parsedVitalsPreview.weightKg, parsedVitalsPreview.heightCm);

  const isRedFlagEmergencyDowngrade =
    selectedPatient?.triageSession?.decisionSource === "red_flag_rule" &&
    selectedPatient.triageSession.suggestedUrgency === "emergency" &&
    overrideUrgency !== "emergency";

  async function handleSaveVitals(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!selectedPatient) return;

    const errors = validateVitals(parsedVitalsPreview);
    if (Object.keys(errors).length > 0) {
      setVitalsErrors(errors);
      setFeedback({ tone: "error", text: t("nurseVitalsValidationError") });
      return;
    }

    setVitalsErrors({});
    setSavingVitals(true);
    setFeedback(null);
    try {
      const payload = parsedVitalsPreview as VitalsInput;
      const res = await recordPatientVitals(selectedPatient.queueEntryId, payload, queueItems);
      setQueueItems(res.items);
      setSourceMode(res.sourceMode);
      setFeedback({
        tone: "success",
        text: t("nurseVitalsSaved", { name: selectedPatient.patient.fullName }),
      });
    } catch {
      setFeedback({ tone: "error", text: t("nurseSaveError") });
    } finally {
      setSavingVitals(false);
    }
  }

  async function handleOverrideSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!selectedPatient?.triageSession) return;

    const reasonTrimmed = overrideReason.trim();
    if (reasonTrimmed.length < 10) {
      setOverrideError(t("overrideReasonMinError"));
      return;
    }
    if (isRedFlagEmergencyDowngrade && !confirmRedFlagDowngrade) {
      setOverrideError(t("overrideRedFlagConfirmError"));
      return;
    }

    setOverrideError("");
    setSavingOverride(true);
    setFeedback(null);
    try {
      const updatedSession = await overrideTriageSession(
        selectedPatient.triageSession,
        {
          newUrgency: overrideUrgency,
          newDepartmentCode: overrideDepartment,
          reason: reasonTrimmed,
        },
        departments,
      );

      const updatedQueue = queueItems.map((item) =>
        item.queueEntryId === selectedPatient.queueEntryId
          ? {
              ...item,
              urgency: updatedSession.finalUrgency,
              departmentCode: updatedSession.finalDepartmentCode,
              departmentName: updatedSession.finalDepartmentName,
              triageSession: updatedSession,
            }
          : item,
      );

      const finalQueue =
        updatedSession.sourceMode === "mock" ? writeMockQueue(updatedQueue) : updatedQueue;
      setQueueItems(finalQueue);
      setOverrideReason("");
      setConfirmRedFlagDowngrade(false);
      setFeedback({ tone: "success", text: t("overrideSaved") });
    } catch {
      setOverrideError(t("overrideSaveError"));
    } finally {
      setSavingOverride(false);
    }
  }

  async function handleMarkReady() {
    if (!selectedPatient || !selectedPatient.vitals) return;
    setTransitioning(true);
    setFeedback(null);
    try {
      const res = await transitionQueueStatus(
        selectedPatient.queueEntryId,
        "ready_for_doctor",
        queueItems,
      );
      setQueueItems(res.items);
      setFeedback({
        tone: "success",
        text: t("markedReadySuccess", { name: selectedPatient.patient.fullName }),
      });
    } catch {
      setFeedback({ tone: "error", text: t("transitionError") });
    } finally {
      setTransitioning(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <TriageNav />

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">{t("nurseTitle")}</h1>
            <p className="mt-1 text-sm text-slate-600">{t("nurseSubtitle")}</p>
          </div>

          <div className="flex items-center gap-2">
            <span
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium",
                isPollingActive
                  ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                  : "border-slate-200 bg-slate-100 text-slate-600",
              )}
            >
              <span
                className={cn(
                  "h-2 w-2 rounded-full",
                  isPollingActive ? "bg-emerald-500" : "bg-slate-400",
                )}
              />
              {isPollingActive ? t("pollingActive") : t("pollingPaused")}
            </span>
            <button
              type="button"
              onClick={() => void loadData(false)}
              disabled={refreshing}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              <RefreshCw className={cn("h-3.5 w-3.5", refreshing && "animate-spin")} />
              {t("refresh")}
            </button>
          </div>
        </div>

        {sourceMode === "mock" && (
          <div
            role="note"
            className="mt-4 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-950"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <span>{t("offlineFallbackBanner")}</span>
          </div>
        )}

        {linkedSessionBanner && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-teal-200 bg-teal-50 px-4 py-3 text-xs text-teal-950">
            <div>
              <p className="font-semibold">
                Recent triage submission received:{" "}
                <span className="font-mono">{linkedSessionBanner.id}</span>
              </p>
              <p className="mt-0.5">
                Suggested:{" "}
                <span className="font-semibold">
                  {humanizeKey(linkedSessionBanner.finalUrgency)}
                </span>{" "}
                → {linkedSessionBanner.finalDepartmentName} ({linkedSessionBanner.ruleSetVersion})
              </p>
            </div>
            <Link
              href="/triage"
              className="font-semibold text-teal-800 underline hover:text-teal-950"
            >
              Back to Triage Form
            </Link>
          </div>
        )}

        {loading ? (
          <div className="mt-6 flex items-center justify-center rounded-2xl border border-slate-200 bg-white p-16 text-sm text-slate-600">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-teal-700" aria-hidden="true" />
            {t("loadingQueue")}
          </div>
        ) : (
          <div className="mt-6 grid gap-6 lg:grid-cols-12">
            {/* Queue list sidebar */}
            <aside className="lg:col-span-4">
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-slate-900">
                    {t("queueHeading")} ({filteredQueue.length})
                  </h2>
                  <span className="text-[11px] text-slate-500">{t("urgencySortedHint")}</span>
                </div>

                <div className="relative mt-3">
                  <Search
                    className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400"
                    aria-hidden="true"
                  />
                  <input
                    type="search"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder={t("searchQueuePlaceholder")}
                    className="w-full rounded-lg border border-slate-300 bg-white py-2 pr-3 pl-9 text-sm focus:border-teal-600 focus:outline-none"
                  />
                </div>

                <div className="mt-3 flex flex-wrap gap-1.5">
                  {(["all", "emergency", "same_day", "routine"] as const).map((lvl) => (
                    <button
                      key={lvl}
                      type="button"
                      onClick={() => setUrgencyFilter(lvl)}
                      className={cn(
                        "rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors",
                        urgencyFilter === lvl
                          ? "border-teal-700 bg-teal-700 text-white"
                          : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100",
                      )}
                    >
                      {lvl === "all" ? "All" : humanizeKey(lvl)}
                    </button>
                  ))}
                </div>

                <ul className="mt-4 max-h-[640px] space-y-2 overflow-y-auto pr-1">
                  {filteredQueue.length === 0 ? (
                    <li className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
                      {t("emptyQueue")}
                    </li>
                  ) : (
                    filteredQueue.map((item) => {
                      const active = item.queueEntryId === selectedId;
                      return (
                        <li key={item.queueEntryId}>
                          <button
                            type="button"
                            onClick={() => setSelectedId(item.queueEntryId)}
                            className={cn(
                              "w-full rounded-xl border p-3 text-left transition-all",
                              active
                                ? "border-teal-600 bg-teal-50/70 ring-1 ring-teal-600"
                                : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50",
                            )}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono text-xs font-bold text-slate-900">
                                {item.queueNumber}
                              </span>
                              <UrgencyBadge urgency={item.urgency} size="sm" />
                            </div>
                            <p className="mt-1 text-sm font-semibold text-slate-900">
                              {item.patient.fullName}
                            </p>
                            <p className="text-[11px] text-slate-500">
                              {item.patient.mrn} · {item.departmentName}
                            </p>
                            <div className="mt-2 flex flex-wrap items-center justify-between gap-1.5">
                              <StatusBadge
                                label={humanizeKey(item.status)}
                                tone={queueStatusTone(item.status)}
                              />
                              <span className="text-[11px] text-slate-500">
                                Wait {formatMinutesWaiting(item.arrivedAt)}
                              </span>
                            </div>
                            {!item.vitals && item.status === "waiting" && (
                              <p className="mt-1.5 text-[11px] font-medium text-amber-800">
                                • Vitals pending
                              </p>
                            )}
                          </button>
                        </li>
                      );
                    })
                  )}
                </ul>
              </div>
            </aside>

            {/* Right workspace */}
            <section className="space-y-5 lg:col-span-8">
              {!selectedPatient ? (
                <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center text-sm text-slate-500">
                  {t("selectPatientPrompt")}
                </div>
              ) : (
                <>
                  {/* Patient header */}
                  <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded-md bg-slate-900 px-2 py-0.5 font-mono text-xs font-bold text-white">
                            {selectedPatient.queueNumber}
                          </span>
                          <h2 className="text-lg font-bold text-slate-900">
                            {selectedPatient.patient.fullName}
                          </h2>
                          <UrgencyBadge urgency={selectedPatient.urgency} size="sm" />
                          <StatusBadge
                            label={humanizeKey(selectedPatient.status)}
                            tone={queueStatusTone(selectedPatient.status)}
                          />
                        </div>
                        <p className="mt-1 text-xs text-slate-600">
                          {selectedPatient.patient.mrn} · {selectedPatient.patient.ageYears}y ·{" "}
                          {humanizeKey(selectedPatient.patient.sex)} ·{" "}
                          {selectedPatient.departmentName}
                        </p>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        {selectedPatient.status === "waiting" ? (
                          <button
                            type="button"
                            onClick={() => void handleMarkReady()}
                            disabled={!selectedPatient.vitals || transitioning}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            {transitioning ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <UserCheck className="h-3.5 w-3.5" />
                            )}
                            {t("markReadyForDoctor")}
                          </button>
                        ) : (
                          <Link
                            href="/doctor/consultation"
                            className="inline-flex items-center gap-1.5 rounded-xl border border-teal-700 bg-teal-50 px-4 py-2 text-xs font-semibold text-teal-800 hover:bg-teal-100"
                          >
                            Open in Doctor Consultation
                            <ArrowRight className="h-3.5 w-3.5" />
                          </Link>
                        )}
                      </div>
                    </div>

                    {selectedPatient.patient.allergies.length > 0 && (
                      <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-900">
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span>Known Allergies:</span>
                        {selectedPatient.patient.allergies.map((allergy) => (
                          <span
                            key={allergy}
                            className="rounded bg-white px-2 py-0.5 font-semibold text-red-800"
                          >
                            {allergy}
                          </span>
                        ))}
                      </div>
                    )}

                    {!selectedPatient.vitals && selectedPatient.status === "waiting" && (
                      <p className="mt-2 text-[11px] text-slate-500">{t("markReadyHint")}</p>
                    )}

                    {feedback && (
                      <div
                        role={feedback.tone === "error" ? "alert" : "status"}
                        className={cn(
                          "mt-3 flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium",
                          feedback.tone === "success"
                            ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                            : "border-red-200 bg-red-50 text-red-900",
                        )}
                      >
                        <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                        {feedback.text}
                      </div>
                    )}
                  </div>

                  {/* Vitals recording form */}
                  <form
                    onSubmit={handleSaveVitals}
                    className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Activity className="h-4 w-4 text-teal-700" aria-hidden="true" />
                        <h3 className="text-base font-semibold text-slate-900">
                          {t("recordVitalsHeading")}
                        </h3>
                      </div>
                      {liveBmi !== null && (
                        <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">
                          BMI: {liveBmi.toFixed(1)} kg/m²
                        </span>
                      )}
                    </div>

                    <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
                      {(
                        [
                          ["systolicBp", "Systolic BP (mmHg) *", "120", "1"],
                          ["diastolicBp", "Diastolic BP (mmHg) *", "80", "1"],
                          ["heartRate", "Heart Rate (bpm) *", "78", "1"],
                          ["respiratoryRate", "Resp. Rate (/min) *", "16", "1"],
                          ["temperatureC", "Temperature (°C) *", "36.8", "0.1"],
                          ["spo2Percent", "SpO₂ (%) *", "98", "1"],
                          ["weightKg", "Weight (kg)", "68", "0.1"],
                          ["heightCm", "Height (cm)", "170", "0.5"],
                          ["painScore", "Pain Score (0–10)", "0", "1"],
                        ] as const
                      ).map(([field, label, placeholder, step]) => (
                        <div key={field}>
                          <label
                            htmlFor={`vital-${field}`}
                            className="block text-xs font-medium text-slate-700"
                          >
                            {label}
                          </label>
                          <input
                            id={`vital-${field}`}
                            type="number"
                            step={step}
                            placeholder={placeholder}
                            value={vitalsForm[field]}
                            onChange={(e) =>
                              setVitalsForm((prev) => ({ ...prev, [field]: e.target.value }))
                            }
                            className={cn(
                              "mt-1 w-full rounded-lg border bg-white px-3 py-2 text-sm text-slate-900 focus:border-teal-600 focus:outline-none",
                              vitalsErrors[field] ? "border-red-400" : "border-slate-300",
                            )}
                          />
                          {vitalsErrors[field] && (
                            <p className="mt-1 text-[11px] text-red-700">{vitalsErrors[field]}</p>
                          )}
                        </div>
                      ))}
                    </div>

                    {liveFlags.length > 0 && (
                      <ul className="mt-4 space-y-1.5">
                        {liveFlags.map((flag) => (
                          <li
                            key={flag.message}
                            className={cn(
                              "flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium",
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

                    <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                      <p className="text-[11px] text-slate-500">
                        {selectedPatient.vitals
                          ? `Last saved by ${selectedPatient.vitals.recordedBy} at ${new Date(selectedPatient.vitals.recordedAt).toLocaleTimeString()}`
                          : "No vitals saved yet for this visit."}
                      </p>
                      <button
                        type="submit"
                        disabled={savingVitals}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
                      >
                        {savingVitals ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <ClipboardCheck className="h-3.5 w-3.5" />
                        )}
                        {selectedPatient.vitals ? t("updateVitals") : t("saveVitals")}
                      </button>
                    </div>
                  </form>

                  {/* Triage review & override */}
                  <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <ShieldAlert className="h-4 w-4 text-purple-700" aria-hidden="true" />
                        <h3 className="text-base font-semibold text-slate-900">
                          {t("triageOverrideHeading")}
                        </h3>
                      </div>
                      {selectedPatient.triageSession && (
                        <StatusBadge
                          label={`Triage: ${humanizeKey(selectedPatient.triageSession.status)}`}
                          tone={
                            selectedPatient.triageSession.status === "overridden"
                              ? "purple"
                              : "blue"
                          }
                        />
                      )}
                    </div>

                    {!selectedPatient.triageSession ? (
                      <p className="mt-3 text-sm text-slate-500">
                        No triage session linked to this queue entry yet.
                      </p>
                    ) : (
                      <>
                        <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-semibold text-slate-700">
                              Original suggestion:
                            </span>
                            <UrgencyBadge
                              urgency={selectedPatient.triageSession.suggestedUrgency}
                              size="sm"
                            />
                            <span className="text-slate-600">
                              → {selectedPatient.triageSession.suggestedDepartmentName}
                            </span>
                            <span className="ml-auto font-mono text-[11px] text-slate-500">
                              {selectedPatient.triageSession.ruleSetVersion}
                            </span>
                          </div>
                          <p className="mt-2 text-slate-700">
                            {selectedPatient.triageSession.reasoningSummary}
                          </p>
                          <div className="mt-2.5 flex flex-wrap gap-1.5">
                            {selectedPatient.triageSession.selectedConcepts.map((concept) => (
                              <span
                                key={concept}
                                className="rounded-full bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600 ring-1 ring-slate-200"
                              >
                                {humanizeKey(concept)}
                              </span>
                            ))}
                          </div>
                        </div>

                        <form onSubmit={handleOverrideSubmit} className="mt-4 space-y-4">
                          <div className="grid gap-4 sm:grid-cols-2">
                            <div>
                              <label
                                htmlFor="override-urgency"
                                className="block text-xs font-medium text-slate-700"
                              >
                                Final Urgency Level
                              </label>
                              <select
                                id="override-urgency"
                                value={overrideUrgency}
                                onChange={(e) => setOverrideUrgency(e.target.value as UrgencyLevel)}
                                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-purple-600 focus:outline-none"
                              >
                                <option value="emergency">Emergency</option>
                                <option value="same_day">Same-day</option>
                                <option value="routine">Routine</option>
                              </select>
                            </div>

                            <div>
                              <label
                                htmlFor="override-dept"
                                className="block text-xs font-medium text-slate-700"
                              >
                                Final Department
                              </label>
                              <select
                                id="override-dept"
                                value={overrideDepartment}
                                onChange={(e) => setOverrideDepartment(e.target.value)}
                                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-purple-600 focus:outline-none"
                              >
                                {departments.map((dept) => (
                                  <option key={dept.code} value={dept.code}>
                                    {dept.name}
                                  </option>
                                ))}
                              </select>
                            </div>
                          </div>

                          {isRedFlagEmergencyDowngrade && (
                            <div className="rounded-xl border border-red-300 bg-red-50 p-3.5 text-xs text-red-950">
                              <p className="font-semibold">
                                Safety Warning: Downgrading a Red-Flag Emergency
                              </p>
                              <p className="mt-0.5">
                                This session matched a deterministic red-flag rule. Downgrading
                                requires senior clinical judgment and is permanently audit-logged.
                              </p>
                              <label className="mt-2 flex items-center gap-2 font-medium">
                                <input
                                  type="checkbox"
                                  checked={confirmRedFlagDowngrade}
                                  onChange={(e) => setConfirmRedFlagDowngrade(e.target.checked)}
                                />
                                I confirm I have clinically assessed this patient and accept
                                responsibility for downgrading from Emergency.
                              </label>
                            </div>
                          )}

                          <div>
                            <label
                              htmlFor="override-reason"
                              className="block text-xs font-medium text-slate-700"
                            >
                              Clinical Override Reason (required for audit log & AI evaluation) *
                            </label>
                            <textarea
                              id="override-reason"
                              rows={3}
                              value={overrideReason}
                              onChange={(e) => setOverrideReason(e.target.value)}
                              placeholder="Document clinical findings, vitals rationale, or department correction..."
                              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-purple-600 focus:outline-none"
                            />
                          </div>

                          {overrideError && (
                            <p role="alert" className="text-xs font-medium text-red-700">
                              {overrideError}
                            </p>
                          )}

                          <div className="flex justify-end">
                            <button
                              type="submit"
                              disabled={savingOverride}
                              className="inline-flex items-center gap-1.5 rounded-xl bg-purple-700 px-5 py-2 text-xs font-semibold text-white hover:bg-purple-800 disabled:opacity-60"
                            >
                              {savingOverride && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                              {t("saveOverride")}
                            </button>
                          </div>
                        </form>

                        {selectedPatient.triageSession.overrideHistory.length > 0 && (
                          <div className="mt-5 border-t border-slate-200 pt-4">
                            <h4 className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                              <History className="h-3.5 w-3.5" aria-hidden="true" />
                              Override Audit History
                            </h4>
                            <ul className="mt-2 space-y-2">
                              {selectedPatient.triageSession.overrideHistory.map((entry) => (
                                <li
                                  key={entry.id}
                                  className="rounded-lg border border-purple-200 bg-purple-50/60 px-3 py-2 text-xs"
                                >
                                  <div className="flex flex-wrap justify-between gap-2 font-semibold text-slate-900">
                                    <span>
                                      {humanizeKey(entry.previousUrgency)} →{" "}
                                      {humanizeKey(entry.newUrgency)} ({entry.newDepartmentCode})
                                    </span>
                                    <span className="font-normal text-slate-500">
                                      {entry.overriddenBy} ·{" "}
                                      {new Date(entry.overriddenAt).toLocaleTimeString()}
                                    </span>
                                  </div>
                                  <p className="mt-1 text-slate-700">{entry.reason}</p>
                                </li>
                              ))}
                            </ul>
                          </div>
                        )}
                      </>
                    )}
                  </div>
                </>
              )}
            </section>
          </div>
        )}
      </main>
    </div>
  );
}
