"use client";

import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  FlaskConical,
  History,
  Loader2,
  Pill,
  Plus,
  RefreshCw,
  Save,
  Search,
  Stethoscope,
  Trash2,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useMemo, useState } from "react";
import { TriageNav } from "@/features/triage/components/TriageNav";
import { TriageResultCard } from "@/features/triage/components/TriageResultCard";
import { StatusBadge, UrgencyBadge, humanizeKey } from "@/features/triage/components/UrgencyBadge";
import type { DataSourceMode } from "@/features/triage/types";
import { cn } from "@/lib/utils";
import {
  createDraftLabOrder,
  createDraftPrescriptionItem,
  fetchClinicalQueue,
  fetchDrugCatalog,
  fetchLabTestCatalog,
  saveConsultationVisit,
  searchIcd10Codes,
  transitionQueueStatus,
} from "./api";
import { VitalsSnapshot } from "./components/VitalsSnapshot";
import { useVisiblePolling } from "./hooks/useVisiblePolling";
import type {
  ClinicalQueueItem,
  ConsultationVisit,
  DrugCatalogItem,
  Icd10Code,
  LabTestCatalogItem,
  VisitStatus,
} from "./types";
import { formatMinutesWaiting } from "./utils/vitals";

type TabId = "overview" | "notes" | "lab" | "prescriptions";
type QueueFilter = "all" | "ready_for_doctor" | "in_consultation" | "awaiting_lab" | "done";

function createEmptyVisit(item: ClinicalQueueItem): ConsultationVisit {
  return {
    id: `vis-mock-${item.queueEntryId}`,
    queueEntryId: item.queueEntryId,
    status: "in_consultation",
    chiefComplaint: item.triageSession?.chiefComplaintConcept.replaceAll("_", " ") ?? "",
    subjectiveNote: "",
    objectiveNote: "",
    assessmentPlanNote: "",
    diagnoses: [],
    labOrders: [],
    prescriptions: [],
    updatedAt: new Date().toISOString(),
  };
}

function hasAllergyConflict(allergies: string[], drug: DrugCatalogItem): boolean {
  const hay = `${drug.name} ${drug.drugClass}`.toLowerCase();
  return allergies.some((allergy) => {
    const token = allergy.trim().toLowerCase();
    return token.length > 2 && hay.includes(token);
  });
}

function visitStatusTone(status: VisitStatus) {
  if (status === "closed") return "emerald" as const;
  if (status === "awaiting_lab") return "amber" as const;
  if (status === "in_consultation") return "blue" as const;
  return "slate" as const;
}

export function DoctorConsultationPage() {
  const t = useTranslations("clinical");

  const [queueItems, setQueueItems] = useState<ClinicalQueueItem[]>([]);
  const [labCatalog, setLabCatalog] = useState<LabTestCatalogItem[]>([]);
  const [drugCatalog, setDrugCatalog] = useState<DrugCatalogItem[]>([]);
  const [sourceMode, setSourceMode] = useState<DataSourceMode>("mock");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const [selectedId, setSelectedId] = useState("");
  const [queueFilter, setQueueFilter] = useState<QueueFilter>("all");
  const [activeTab, setActiveTab] = useState<TabId>("overview");

  const [draftVisit, setDraftVisit] = useState<ConsultationVisit | null>(null);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<{ tone: "success" | "error"; text: string } | null>(
    null,
  );
  const [confirmCloseWithoutDx, setConfirmCloseWithoutDx] = useState(false);

  // ICD-10 search state
  const [icdQuery, setIcdQuery] = useState("");
  const [icdResults, setIcdResults] = useState<Icd10Code[]>([]);
  const [searchingIcd, setSearchingIcd] = useState(false);

  // Lab order form state
  const [selectedLabCode, setSelectedLabCode] = useState("");
  const [labPriority, setLabPriority] = useState<"routine" | "urgent">("routine");
  const [labClinicalNotes, setLabClinicalNotes] = useState("");

  // Prescription form state
  const [selectedDrugCode, setSelectedDrugCode] = useState("");
  const [rxDose, setRxDose] = useState("1 tablet");
  const [rxFrequency, setRxFrequency] = useState("Twice daily (BID)");
  const [rxDuration, setRxDuration] = useState("5 days");
  const [rxInstructions, setRxInstructions] = useState("");

  const loadData = useCallback(async (isInitial = false) => {
    if (isInitial) setLoading(true);
    else setRefreshing(true);

    try {
      const [queueRes, labs, drugs] = await Promise.all([
        fetchClinicalQueue(),
        fetchLabTestCatalog(),
        fetchDrugCatalog(),
      ]);
      setQueueItems(queueRes.items);
      setSourceMode(queueRes.sourceMode);
      setLabCatalog(labs);
      setDrugCatalog(drugs);
      setSelectedLabCode((prev) => prev || labs[0]?.code || "");
      setSelectedDrugCode((prev) => prev || drugs[0]?.code || "");
      setSelectedId((prev) => {
        if (prev) return prev;
        const firstReady = queueRes.items.find((i) => i.status === "ready_for_doctor");
        return firstReady?.queueEntryId ?? queueRes.items[0]?.queueEntryId ?? "";
      });
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadData(true);
  }, [loadData]);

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

  // Sync draftVisit only when switching selected patient.
  useEffect(() => {
    if (!selectedPatient) {
      setDraftVisit(null);
      return;
    }
    setDraftVisit(selectedPatient.visit ? structuredClone(selectedPatient.visit) : null);
    setFeedback(null);
    setConfirmCloseWithoutDx(false);
    setActiveTab("overview");
  }, [selectedPatient?.queueEntryId]); // eslint-disable-line react-hooks/exhaustive-deps

  // Debounced ICD-10 search
  useEffect(() => {
    let active = true;
    const timer = window.setTimeout(async () => {
      setSearchingIcd(true);
      try {
        const matches = await searchIcd10Codes(icdQuery);
        if (active) setIcdResults(matches);
      } finally {
        if (active) setSearchingIcd(false);
      }
    }, 200);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [icdQuery]);

  const filteredQueue = useMemo(() => {
    return queueItems.filter((item) => {
      if (queueFilter === "all") return true;
      if (queueFilter === "awaiting_lab") return item.visit?.status === "awaiting_lab";
      return item.status === queueFilter;
    });
  }, [queueItems, queueFilter]);

  const selectedDrug = useMemo(
    () => drugCatalog.find((d) => d.code === selectedDrugCode),
    [drugCatalog, selectedDrugCode],
  );

  const allergyAlertForSelectedDrug =
    selectedPatient && selectedDrug
      ? hasAllergyConflict(selectedPatient.patient.allergies, selectedDrug)
      : false;

  const isReadOnly = draftVisit?.status === "closed";

  async function handleStartConsultation() {
    if (!selectedPatient) return;
    setSaving(true);
    setFeedback(null);
    try {
      const res = await transitionQueueStatus(
        selectedPatient.queueEntryId,
        "in_consultation",
        queueItems,
      );
      setQueueItems(res.items);
      const updated = res.items.find((i) => i.queueEntryId === selectedPatient.queueEntryId);
      setDraftVisit(
        updated?.visit ? structuredClone(updated.visit) : createEmptyVisit(selectedPatient),
      );
      setActiveTab("notes");
      setFeedback({ tone: "success", text: t("consultationStarted") });
    } catch {
      setFeedback({ tone: "error", text: t("transitionError") });
    } finally {
      setSaving(false);
    }
  }

  function ensureDraftVisit(): ConsultationVisit | null {
    if (!selectedPatient) return null;
    if (draftVisit) return draftVisit;
    const fresh = createEmptyVisit(selectedPatient);
    setDraftVisit(fresh);
    return fresh;
  }

  function handleAddDiagnosis(code: Icd10Code) {
    const visit = ensureDraftVisit();
    if (!visit || isReadOnly) return;
    if (visit.diagnoses.some((d) => d.icd10Code === code.code)) return;

    const isPrimary = visit.diagnoses.length === 0;
    setDraftVisit({
      ...visit,
      diagnoses: [
        ...visit.diagnoses,
        {
          id: `dx-mock-${Math.random().toString(36).slice(2, 8)}`,
          icd10Code: code.code,
          description: code.description,
          isPrimary,
        },
      ],
    });
  }

  function handleSetPrimaryDiagnosis(id: string) {
    if (!draftVisit || isReadOnly) return;
    setDraftVisit({
      ...draftVisit,
      diagnoses: draftVisit.diagnoses.map((d) => ({ ...d, isPrimary: d.id === id })),
    });
  }

  function handleRemoveDiagnosis(id: string) {
    if (!draftVisit || isReadOnly) return;
    const remaining = draftVisit.diagnoses.filter((d) => d.id !== id);
    if (remaining.length > 0 && !remaining.some((d) => d.isPrimary)) {
      remaining[0] = { ...remaining[0], isPrimary: true };
    }
    setDraftVisit({ ...draftVisit, diagnoses: remaining });
  }

  function handleAddLabOrder() {
    const visit = ensureDraftVisit();
    const test = labCatalog.find((item) => item.code === selectedLabCode);
    if (!visit || !test || isReadOnly) return;

    const order = createDraftLabOrder(test, labPriority, labClinicalNotes);
    setDraftVisit({
      ...visit,
      labOrders: [order, ...visit.labOrders],
    });
    setLabClinicalNotes("");
  }

  function handleMarkLabReviewed(orderId: string) {
    if (!draftVisit || isReadOnly) return;
    setDraftVisit({
      ...draftVisit,
      labOrders: draftVisit.labOrders.map((order) =>
        order.id === orderId ? { ...order, status: "reviewed" } : order,
      ),
    });
  }

  function handleRemoveLabOrder(orderId: string) {
    if (!draftVisit || isReadOnly) return;
    setDraftVisit({
      ...draftVisit,
      labOrders: draftVisit.labOrders.filter((order) => order.id !== orderId),
    });
  }

  function handleAddPrescription() {
    const visit = ensureDraftVisit();
    if (!visit || !selectedDrug || isReadOnly) return;
    if (!rxDose.trim() || !rxFrequency.trim() || !rxDuration.trim()) return;

    const item = createDraftPrescriptionItem(selectedDrug, {
      dose: rxDose,
      frequency: rxFrequency,
      duration: rxDuration,
      instructions: rxInstructions,
    });
    setDraftVisit({
      ...visit,
      prescriptions: [item, ...visit.prescriptions],
    });
    setRxInstructions("");
  }

  function handleCancelPrescription(rxId: string) {
    if (!draftVisit || isReadOnly) return;
    setDraftVisit({
      ...draftVisit,
      prescriptions: draftVisit.prescriptions.map((rx) =>
        rx.id === rxId ? { ...rx, status: "cancelled" } : rx,
      ),
    });
  }

  async function persistVisit(options?: {
    nextVisitStatus?: VisitStatus;
    nextQueueStatus?: ClinicalQueueItem["status"];
    message?: string;
  }) {
    if (!selectedPatient) return;
    const current = draftVisit ?? createEmptyVisit(selectedPatient);

    if (
      options?.nextVisitStatus === "closed" &&
      current.diagnoses.length === 0 &&
      !confirmCloseWithoutDx
    ) {
      setConfirmCloseWithoutDx(true);
      setActiveTab("notes");
      return;
    }

    setSaving(true);
    setFeedback(null);
    setConfirmCloseWithoutDx(false);
    try {
      const res = await saveConsultationVisit(selectedPatient.queueEntryId, current, queueItems, {
        nextVisitStatus: options?.nextVisitStatus,
        nextQueueStatus: options?.nextQueueStatus,
      });
      setQueueItems(res.items);
      setSourceMode(res.sourceMode);
      const updated = res.items.find((i) => i.queueEntryId === selectedPatient.queueEntryId);
      if (updated?.visit) setDraftVisit(structuredClone(updated.visit));
      setFeedback({ tone: "success", text: options?.message ?? t("visitSaved") });
    } catch {
      setFeedback({ tone: "error", text: t("visitSaveError") });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <TriageNav />

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">{t("doctorTitle")}</h1>
            <p className="mt-1 text-sm text-slate-600">{t("doctorSubtitle")}</p>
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

        {loading ? (
          <div className="mt-6 flex items-center justify-center rounded-2xl border border-slate-200 bg-white p-16 text-sm text-slate-600">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-teal-700" aria-hidden="true" />
            {t("loadingQueue")}
          </div>
        ) : (
          <div className="mt-6 grid gap-6 lg:grid-cols-12">
            {/* Doctor queue sidebar */}
            <aside className="lg:col-span-4">
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
                <h2 className="text-sm font-semibold text-slate-900">
                  {t("doctorQueueHeading")} ({filteredQueue.length})
                </h2>

                <div className="mt-3 flex flex-wrap gap-1.5">
                  {(
                    [
                      ["all", "All"],
                      ["ready_for_doctor", "Ready"],
                      ["in_consultation", "In Consult"],
                      ["awaiting_lab", "Awaiting Lab"],
                      ["done", "Done"],
                    ] as const
                  ).map(([value, label]) => (
                    <button
                      key={value}
                      type="button"
                      onClick={() => setQueueFilter(value)}
                      className={cn(
                        "rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors",
                        queueFilter === value
                          ? "border-teal-700 bg-teal-700 text-white"
                          : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100",
                      )}
                    >
                      {label}
                    </button>
                  ))}
                </div>

                <ul className="mt-4 max-h-[680px] space-y-2 overflow-y-auto pr-1">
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
                            {item.triageSession && (
                              <p className="mt-1 line-clamp-1 text-[11px] text-slate-600">
                                Chief: {humanizeKey(item.triageSession.chiefComplaintConcept)}
                              </p>
                            )}
                            <div className="mt-2 flex flex-wrap items-center justify-between gap-1.5">
                              <StatusBadge
                                label={
                                  item.visit?.status === "awaiting_lab"
                                    ? "Awaiting Lab"
                                    : humanizeKey(item.status)
                                }
                                tone={
                                  item.visit?.status === "awaiting_lab"
                                    ? "amber"
                                    : item.status === "done"
                                      ? "emerald"
                                      : item.status === "in_consultation"
                                        ? "blue"
                                        : "teal"
                                }
                              />
                              <span className="text-[11px] text-slate-500">
                                {formatMinutesWaiting(item.arrivedAt)}
                              </span>
                            </div>
                          </button>
                        </li>
                      );
                    })
                  )}
                </ul>
              </div>
            </aside>

            {/* Right consultation workspace */}
            <section className="space-y-4 lg:col-span-8">
              {!selectedPatient ? (
                <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center text-sm text-slate-500">
                  {t("selectPatientPrompt")}
                </div>
              ) : (
                <>
                  {/* Patient banner */}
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
                          {draftVisit && (
                            <StatusBadge
                              label={`Visit: ${humanizeKey(draftVisit.status)}`}
                              tone={visitStatusTone(draftVisit.status)}
                            />
                          )}
                        </div>
                        <p className="mt-1 text-xs text-slate-600">
                          {selectedPatient.patient.mrn} · {selectedPatient.patient.ageYears}y ·{" "}
                          {humanizeKey(selectedPatient.patient.sex)} ·{" "}
                          {selectedPatient.departmentName}
                        </p>
                        {selectedPatient.patient.chronicConditions.length > 0 && (
                          <p className="mt-1 text-xs text-slate-600">
                            <span className="font-semibold">Chronic conditions:</span>{" "}
                            {selectedPatient.patient.chronicConditions.join(", ")}
                          </p>
                        )}
                      </div>

                      {selectedPatient.status === "ready_for_doctor" && (
                        <button
                          type="button"
                          onClick={() => void handleStartConsultation()}
                          disabled={saving}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                        >
                          <Stethoscope className="h-4 w-4" aria-hidden="true" />
                          {t("startConsultation")}
                        </button>
                      )}
                    </div>

                    {selectedPatient.patient.allergies.length > 0 && (
                      <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs font-medium text-red-900">
                        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <span>Allergy Alert:</span>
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

                  {/* Workspace tabs */}
                  <div className="rounded-2xl border border-slate-200 bg-white shadow-xs">
                    <div
                      role="tablist"
                      aria-label="Consultation sections"
                      className="flex flex-wrap gap-1 border-b border-slate-200 px-3 pt-2"
                    >
                      {(
                        [
                          { id: "overview", label: "Overview & Vitals", Icon: History },
                          {
                            id: "notes",
                            label: `Notes & Diagnosis (${draftVisit?.diagnoses.length ?? 0})`,
                            Icon: ClipboardList,
                          },
                          {
                            id: "lab",
                            label: `Lab Orders (${draftVisit?.labOrders.length ?? 0})`,
                            Icon: FlaskConical,
                          },
                          {
                            id: "prescriptions",
                            label: `Prescriptions (${draftVisit?.prescriptions.length ?? 0})`,
                            Icon: Pill,
                          },
                        ] as const
                      ).map(({ id, label, Icon }) => {
                        const active = activeTab === id;
                        return (
                          <button
                            key={id}
                            role="tab"
                            type="button"
                            aria-selected={active}
                            onClick={() => setActiveTab(id)}
                            className={cn(
                              "inline-flex items-center gap-1.5 border-b-2 px-3.5 py-2.5 text-xs font-semibold transition-colors sm:text-sm",
                              active
                                ? "border-teal-700 text-teal-800"
                                : "border-transparent text-slate-600 hover:text-slate-900",
                            )}
                          >
                            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                            {label}
                          </button>
                        );
                      })}
                    </div>

                    <div className="p-5">
                      {/* TAB 1: Overview & Vitals */}
                      {activeTab === "overview" && (
                        <div className="space-y-6">
                          <VitalsSnapshot vitals={selectedPatient.vitals} />

                          {selectedPatient.triageSession && (
                            <TriageResultCard
                              result={selectedPatient.triageSession}
                              showActions={false}
                            />
                          )}

                          <div>
                            <h3 className="text-sm font-semibold text-slate-900">
                              Previous Visit History
                            </h3>
                            {selectedPatient.pastVisits.length === 0 ? (
                              <p className="mt-2 rounded-xl border border-dashed border-slate-200 p-4 text-xs text-slate-500">
                                No prior visits recorded for this synthetic patient record.
                              </p>
                            ) : (
                              <ul className="mt-3 space-y-3">
                                {selectedPatient.pastVisits.map((past) => (
                                  <li
                                    key={past.id}
                                    className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs"
                                  >
                                    <div className="flex flex-wrap items-center justify-between gap-2">
                                      <span className="font-semibold text-slate-900">
                                        {past.visitDate} · {past.departmentName}
                                      </span>
                                      <span className="text-slate-500">{past.doctorName}</span>
                                    </div>
                                    <p className="mt-1 font-medium text-slate-800">
                                      {past.chiefComplaint}
                                    </p>
                                    <div className="mt-2 flex flex-wrap gap-1.5">
                                      {past.diagnoses.map((dx) => (
                                        <span
                                          key={dx.icd10Code}
                                          className="rounded bg-white px-2 py-0.5 font-mono text-[11px] font-semibold text-teal-800 ring-1 ring-teal-200"
                                        >
                                          {dx.icd10Code}: {dx.description}
                                        </span>
                                      ))}
                                    </div>
                                    <p className="mt-2 text-slate-600">{past.summaryNote}</p>
                                    {past.prescriptionsSummary.length > 0 && (
                                      <p className="mt-1.5 text-slate-700">
                                        <span className="font-semibold">Rx:</span>{" "}
                                        {past.prescriptionsSummary.join(" · ")}
                                      </p>
                                    )}
                                    {past.labResultsSummary.length > 0 && (
                                      <p className="mt-1 text-slate-700">
                                        <span className="font-semibold">Labs:</span>{" "}
                                        {past.labResultsSummary.join(" · ")}
                                      </p>
                                    )}
                                  </li>
                                ))}
                              </ul>
                            )}
                          </div>
                        </div>
                      )}

                      {/* TAB 2: Notes & ICD-10 Diagnosis */}
                      {activeTab === "notes" && (
                        <div className="space-y-5">
                          <div>
                            <label
                              htmlFor="doc-chief-complaint"
                              className="block text-xs font-semibold text-slate-800"
                            >
                              Chief Complaint
                            </label>
                            <input
                              id="doc-chief-complaint"
                              type="text"
                              disabled={isReadOnly}
                              value={draftVisit?.chiefComplaint ?? ""}
                              onChange={(e) => {
                                const visit = ensureDraftVisit();
                                if (visit)
                                  setDraftVisit({ ...visit, chiefComplaint: e.target.value });
                              }}
                              placeholder="Primary reason for consultation..."
                              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none disabled:bg-slate-100"
                            />
                          </div>

                          <div className="grid gap-4">
                            {(
                              [
                                [
                                  "subjectiveNote",
                                  "Subjective / History of Presenting Illness",
                                  "Symptom onset, progression, relevant history...",
                                ],
                                [
                                  "objectiveNote",
                                  "Objective / Physical Examination Findings",
                                  "General appearance, system exam findings...",
                                ],
                                [
                                  "assessmentPlanNote",
                                  "Assessment & Management Plan",
                                  "Clinical reasoning, counseling, safety netting...",
                                ],
                              ] as const
                            ).map(([field, label, placeholder]) => (
                              <div key={field}>
                                <label
                                  htmlFor={`doc-${field}`}
                                  className="block text-xs font-semibold text-slate-800"
                                >
                                  {label}
                                </label>
                                <textarea
                                  id={`doc-${field}`}
                                  rows={3}
                                  disabled={isReadOnly}
                                  value={draftVisit?.[field] ?? ""}
                                  onChange={(e) => {
                                    const visit = ensureDraftVisit();
                                    if (visit) setDraftVisit({ ...visit, [field]: e.target.value });
                                  }}
                                  placeholder={placeholder}
                                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-teal-600 focus:outline-none disabled:bg-slate-100"
                                />
                              </div>
                            ))}
                          </div>

                          {/* ICD-10 lookup */}
                          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                            <h3 className="text-sm font-semibold text-slate-900">
                              Diagnoses (ICD-10 Search — One Code per Row)
                            </h3>

                            {confirmCloseWithoutDx && (
                              <div
                                role="alert"
                                className="mt-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950"
                              >
                                No ICD-10 diagnosis is attached yet. Add at least one diagnosis
                                below, or click <strong>Close Visit</strong> again to confirm
                                closing without a diagnosis.
                              </div>
                            )}

                            {!isReadOnly && (
                              <div className="mt-3">
                                <div className="relative">
                                  <Search
                                    className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400"
                                    aria-hidden="true"
                                  />
                                  <input
                                    type="search"
                                    value={icdQuery}
                                    onChange={(e) => setIcdQuery(e.target.value)}
                                    placeholder="Search ICD-10 by code or keyword (e.g., J06, malaria, headache)..."
                                    className="w-full rounded-lg border border-slate-300 bg-white py-2 pr-3 pl-9 text-sm focus:border-teal-600 focus:outline-none"
                                  />
                                </div>
                                <div className="mt-2 max-h-44 overflow-y-auto rounded-lg border border-slate-200 bg-white divide-y divide-slate-100">
                                  {searchingIcd ? (
                                    <p className="p-3 text-xs text-slate-500">
                                      Searching ICD-10...
                                    </p>
                                  ) : icdResults.length === 0 ? (
                                    <p className="p-3 text-xs text-slate-500">
                                      No matching ICD-10 codes found.
                                    </p>
                                  ) : (
                                    icdResults.map((code) => (
                                      <button
                                        key={code.code}
                                        type="button"
                                        onClick={() => handleAddDiagnosis(code)}
                                        className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-xs hover:bg-teal-50"
                                      >
                                        <span>
                                          <span className="font-mono font-bold text-teal-800">
                                            {code.code}
                                          </span>{" "}
                                          — {code.description}
                                        </span>
                                        <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
                                          <Plus className="h-3 w-3" /> Add
                                        </span>
                                      </button>
                                    ))
                                  )}
                                </div>
                              </div>
                            )}

                            <ul className="mt-4 space-y-2">
                              {(draftVisit?.diagnoses ?? []).length === 0 ? (
                                <li className="text-xs text-slate-500">No diagnoses added yet.</li>
                              ) : (
                                (draftVisit?.diagnoses ?? []).map((dx) => (
                                  <li
                                    key={dx.id}
                                    className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs"
                                  >
                                    <div className="flex flex-wrap items-center gap-2">
                                      <span className="font-mono font-bold text-teal-800">
                                        {dx.icd10Code}
                                      </span>
                                      <span className="text-slate-900">{dx.description}</span>
                                      {dx.isPrimary ? (
                                        <StatusBadge label="Primary" tone="teal" />
                                      ) : (
                                        <StatusBadge label="Secondary" tone="slate" />
                                      )}
                                    </div>
                                    {!isReadOnly && (
                                      <div className="flex items-center gap-2">
                                        {!dx.isPrimary && (
                                          <button
                                            type="button"
                                            onClick={() => handleSetPrimaryDiagnosis(dx.id)}
                                            className="text-[11px] font-medium text-teal-700 hover:underline"
                                          >
                                            Make primary
                                          </button>
                                        )}
                                        <button
                                          type="button"
                                          onClick={() => handleRemoveDiagnosis(dx.id)}
                                          aria-label={`Remove ${dx.icd10Code}`}
                                          className="text-slate-400 hover:text-red-600"
                                        >
                                          <Trash2 className="h-3.5 w-3.5" />
                                        </button>
                                      </div>
                                    )}
                                  </li>
                                ))
                              )}
                            </ul>
                          </div>
                        </div>
                      )}

                      {/* TAB 3: Lab Orders */}
                      {activeTab === "lab" && (
                        <div className="space-y-5">
                          {!isReadOnly && (
                            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                              <h3 className="text-sm font-semibold text-slate-900">
                                Order Laboratory Test (from Catalog)
                              </h3>
                              <div className="mt-3 grid gap-3 sm:grid-cols-3">
                                <label className="text-xs font-medium text-slate-700 sm:col-span-2">
                                  Lab Test
                                  <select
                                    value={selectedLabCode}
                                    onChange={(e) => setSelectedLabCode(e.target.value)}
                                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                                  >
                                    {labCatalog.map((test) => (
                                      <option key={test.code} value={test.code}>
                                        {test.name} ({test.category})
                                      </option>
                                    ))}
                                  </select>
                                </label>
                                <label className="text-xs font-medium text-slate-700">
                                  Priority
                                  <select
                                    value={labPriority}
                                    onChange={(e) =>
                                      setLabPriority(e.target.value as "routine" | "urgent")
                                    }
                                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                                  >
                                    <option value="routine">Routine</option>
                                    <option value="urgent">Urgent</option>
                                  </select>
                                </label>
                              </div>
                              <div className="mt-3 flex flex-wrap gap-3">
                                <input
                                  type="text"
                                  value={labClinicalNotes}
                                  onChange={(e) => setLabClinicalNotes(e.target.value)}
                                  placeholder="Clinical indication / notes for lab technician..."
                                  className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                                />
                                <button
                                  type="button"
                                  onClick={handleAddLabOrder}
                                  className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800"
                                >
                                  <Plus className="h-3.5 w-3.5" /> Add Lab Order
                                </button>
                              </div>
                            </div>
                          )}

                          <ul className="space-y-3">
                            {(draftVisit?.labOrders ?? []).length === 0 ? (
                              <li className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
                                No lab orders created for this visit yet.
                              </li>
                            ) : (
                              (draftVisit?.labOrders ?? []).map((order) => (
                                <li
                                  key={order.id}
                                  className="rounded-xl border border-slate-200 bg-white p-4 text-xs"
                                >
                                  <div className="flex flex-wrap items-start justify-between gap-2">
                                    <div>
                                      <p className="text-sm font-semibold text-slate-900">
                                        {order.testName}
                                      </p>
                                      <p className="text-[11px] text-slate-500">
                                        Code: <span className="font-mono">{order.testCode}</span> ·
                                        Ordered {new Date(order.orderedAt).toLocaleTimeString()}
                                      </p>
                                    </div>
                                    <div className="flex flex-wrap items-center gap-1.5">
                                      <StatusBadge
                                        label={humanizeKey(order.priority)}
                                        tone={order.priority === "urgent" ? "red" : "slate"}
                                      />
                                      <StatusBadge
                                        label={humanizeKey(order.status)}
                                        tone={
                                          order.status === "reviewed"
                                            ? "emerald"
                                            : order.status === "result_entered"
                                              ? "purple"
                                              : "blue"
                                        }
                                      />
                                    </div>
                                  </div>

                                  {order.clinicalNotes && (
                                    <p className="mt-2 text-slate-600">
                                      Note: {order.clinicalNotes}
                                    </p>
                                  )}

                                  {order.resultValue && (
                                    <div
                                      className={cn(
                                        "mt-3 rounded-lg border p-3",
                                        order.isAbnormal
                                          ? "border-amber-300 bg-amber-50 text-amber-950"
                                          : "border-emerald-200 bg-emerald-50 text-emerald-950",
                                      )}
                                    >
                                      <p className="font-semibold">
                                        Result: {order.resultValue}
                                        {order.isAbnormal ? " (Flagged Abnormal)" : ""}
                                      </p>
                                      {order.referenceRange && (
                                        <p className="mt-0.5 text-[11px]">
                                          Reference range: {order.referenceRange}
                                        </p>
                                      )}
                                    </div>
                                  )}

                                  {!isReadOnly && (
                                    <div className="mt-3 flex justify-end gap-2">
                                      {order.status === "result_entered" && (
                                        <button
                                          type="button"
                                          onClick={() => handleMarkLabReviewed(order.id)}
                                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-emerald-800"
                                        >
                                          <CheckCircle2 className="h-3.5 w-3.5" /> Mark Reviewed
                                        </button>
                                      )}
                                      {order.status === "ordered" && (
                                        <button
                                          type="button"
                                          onClick={() => handleRemoveLabOrder(order.id)}
                                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-[11px] font-medium text-red-700 hover:bg-red-50"
                                        >
                                          <Trash2 className="h-3.5 w-3.5" /> Remove
                                        </button>
                                      )}
                                    </div>
                                  )}
                                </li>
                              ))
                            )}
                          </ul>
                        </div>
                      )}

                      {/* TAB 4: Prescriptions */}
                      {activeTab === "prescriptions" && (
                        <div className="space-y-5">
                          {!isReadOnly && (
                            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4">
                              <h3 className="text-sm font-semibold text-slate-900">
                                Add Prescription Item (from Pharmacy Stock Catalog)
                              </h3>

                              <div className="mt-3 grid gap-3 sm:grid-cols-2">
                                <label className="text-xs font-medium text-slate-700 sm:col-span-2">
                                  Medication
                                  <select
                                    value={selectedDrugCode}
                                    onChange={(e) => setSelectedDrugCode(e.target.value)}
                                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                                  >
                                    {drugCatalog.map((drug) => (
                                      <option key={drug.code} value={drug.code}>
                                        {drug.name} {drug.strength} ({drug.form}) — Stock:{" "}
                                        {drug.availableStock}
                                        {drug.availableStock <= drug.lowStockThreshold
                                          ? " [Low]"
                                          : ""}
                                      </option>
                                    ))}
                                  </select>
                                </label>

                                {allergyAlertForSelectedDrug && selectedDrug && (
                                  <div
                                    role="alert"
                                    className="flex items-start gap-2 rounded-lg border border-red-300 bg-red-50 p-3 text-xs font-semibold text-red-900 sm:col-span-2"
                                  >
                                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                                    Allergy safety warning: {selectedDrug.name} (
                                    {selectedDrug.drugClass}) may conflict with documented patient
                                    allergies ({selectedPatient.patient.allergies.join(", ")}).
                                  </div>
                                )}

                                <label className="text-xs font-medium text-slate-700">
                                  Dose
                                  <input
                                    type="text"
                                    value={rxDose}
                                    onChange={(e) => setRxDose(e.target.value)}
                                    placeholder="e.g. 1 capsule"
                                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                                  />
                                </label>
                                <label className="text-xs font-medium text-slate-700">
                                  Frequency
                                  <input
                                    type="text"
                                    value={rxFrequency}
                                    onChange={(e) => setRxFrequency(e.target.value)}
                                    placeholder="e.g. Twice daily"
                                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                                  />
                                </label>
                                <label className="text-xs font-medium text-slate-700">
                                  Duration
                                  <input
                                    type="text"
                                    value={rxDuration}
                                    onChange={(e) => setRxDuration(e.target.value)}
                                    placeholder="e.g. 7 days"
                                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                                  />
                                </label>
                                <label className="text-xs font-medium text-slate-700">
                                  Instructions (optional)
                                  <input
                                    type="text"
                                    value={rxInstructions}
                                    onChange={(e) => setRxInstructions(e.target.value)}
                                    placeholder="e.g. Take after meals"
                                    className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                                  />
                                </label>
                              </div>

                              <div className="mt-3 flex justify-end">
                                <button
                                  type="button"
                                  onClick={handleAddPrescription}
                                  className="inline-flex items-center gap-1.5 rounded-lg bg-teal-700 px-4 py-2 text-xs font-semibold text-white hover:bg-teal-800"
                                >
                                  <Plus className="h-3.5 w-3.5" /> Add Prescription
                                </button>
                              </div>
                            </div>
                          )}

                          <ul className="space-y-2.5">
                            {(draftVisit?.prescriptions ?? []).length === 0 ? (
                              <li className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500">
                                No prescriptions issued for this visit yet.
                              </li>
                            ) : (
                              (draftVisit?.prescriptions ?? []).map((rx) => (
                                <li
                                  key={rx.id}
                                  className={cn(
                                    "rounded-xl border p-4 text-xs",
                                    rx.status === "cancelled"
                                      ? "border-slate-200 bg-slate-50 opacity-70"
                                      : "border-slate-200 bg-white",
                                  )}
                                >
                                  <div className="flex flex-wrap items-start justify-between gap-2">
                                    <div>
                                      <p className="text-sm font-semibold text-slate-900">
                                        {rx.drugName} {rx.strength}
                                      </p>
                                      <p className="mt-0.5 text-slate-700">
                                        {rx.dose} · {rx.frequency} · {rx.duration}
                                      </p>
                                      {rx.instructions && (
                                        <p className="mt-0.5 text-slate-500">
                                          Instructions: {rx.instructions}
                                        </p>
                                      )}
                                    </div>
                                    <div className="flex items-center gap-2">
                                      <StatusBadge
                                        label={humanizeKey(rx.status)}
                                        tone={
                                          rx.status === "cancelled"
                                            ? "red"
                                            : rx.status === "dispensed"
                                              ? "emerald"
                                              : "blue"
                                        }
                                      />
                                      {!isReadOnly && rx.status === "issued" && (
                                        <button
                                          type="button"
                                          onClick={() => handleCancelPrescription(rx.id)}
                                          className="text-[11px] font-medium text-red-700 hover:underline"
                                        >
                                          Cancel
                                        </button>
                                      )}
                                    </div>
                                  </div>
                                </li>
                              ))
                            )}
                          </ul>
                        </div>
                      )}
                    </div>

                    {/* Visit action footer */}
                    <div className="flex flex-wrap items-end justify-between gap-4 border-t border-slate-200 bg-slate-50/70 px-5 py-4 rounded-b-2xl">
                      <label className="text-xs font-medium text-slate-700">
                        Optional Follow-up Date
                        <input
                          type="date"
                          disabled={isReadOnly}
                          value={draftVisit?.followUpDate ?? ""}
                          onChange={(e) => {
                            const visit = ensureDraftVisit();
                            if (visit) {
                              setDraftVisit({
                                ...visit,
                                followUpDate: e.target.value || undefined,
                              });
                            }
                          }}
                          className="mt-1 block rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs disabled:bg-slate-100"
                        />
                      </label>

                      {!isReadOnly ? (
                        <div className="flex flex-wrap items-center gap-2">
                          <button
                            type="button"
                            disabled={saving}
                            onClick={() => void persistVisit({ message: t("visitSaved") })}
                            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-60"
                          >
                            <Save className="h-3.5 w-3.5" /> Save Progress
                          </button>

                          <button
                            type="button"
                            disabled={saving || (draftVisit?.labOrders.length ?? 0) === 0}
                            onClick={() =>
                              void persistVisit({
                                nextVisitStatus: "awaiting_lab",
                                message: t("visitAwaitingLab"),
                              })
                            }
                            className="inline-flex items-center gap-1.5 rounded-xl bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700 disabled:cursor-not-allowed disabled:opacity-50"
                          >
                            <FlaskConical className="h-3.5 w-3.5" /> Awaiting Lab
                          </button>

                          <button
                            type="button"
                            disabled={saving}
                            onClick={() =>
                              void persistVisit({
                                nextVisitStatus: "closed",
                                nextQueueStatus: "done",
                                message: t("visitClosedSuccess"),
                              })
                            }
                            className="inline-flex items-center gap-1.5 rounded-xl bg-teal-700 px-5 py-2 text-xs font-semibold text-white hover:bg-teal-800 disabled:opacity-60"
                          >
                            {saving ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <CheckCircle2 className="h-3.5 w-3.5" />
                            )}
                            Close Visit
                          </button>
                        </div>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-900">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Visit closed and queued summary ready for patient portal
                        </span>
                      )}
                    </div>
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
