import { apiFetch } from "@/lib/api/client";
import type { DataSourceMode, UrgencyLevel } from "@/features/triage/types";
import {
  MOCK_CLINICAL_QUEUE,
  MOCK_DRUG_CATALOG,
  MOCK_ICD10_CATALOG,
  MOCK_LAB_TESTS,
} from "./mockData";
import type {
  ClinicalQueueItem,
  ConsultationVisit,
  DrugCatalogItem,
  Icd10Code,
  LabOrder,
  LabTestCatalogItem,
  PrescriptionItem,
  QueueStatus,
  VisitStatus,
  VitalsInput,
  VitalsRecord,
} from "./types";

const QUEUE_STORAGE_KEY = "hms_mock_clinical_queue_v1";

const URGENCY_RANK: Record<UrgencyLevel, number> = {
  emergency: 0,
  same_day: 1,
  routine: 2,
};

function sortQueue(items: ClinicalQueueItem[]): ClinicalQueueItem[] {
  return [...items].sort((a, b) => {
    const rankDiff = URGENCY_RANK[a.urgency] - URGENCY_RANK[b.urgency];
    if (rankDiff !== 0) return rankDiff;
    return new Date(a.arrivedAt).getTime() - new Date(b.arrivedAt).getTime();
  });
}

function readMockQueue(): ClinicalQueueItem[] {
  if (typeof window === "undefined") return sortQueue(MOCK_CLINICAL_QUEUE);
  try {
    const raw = window.sessionStorage.getItem(QUEUE_STORAGE_KEY);
    if (!raw) return sortQueue(MOCK_CLINICAL_QUEUE);
    const parsed = JSON.parse(raw) as ClinicalQueueItem[];
    return Array.isArray(parsed) && parsed.length > 0
      ? sortQueue(parsed)
      : sortQueue(MOCK_CLINICAL_QUEUE);
  } catch {
    return sortQueue(MOCK_CLINICAL_QUEUE);
  }
}

export function writeMockQueue(items: ClinicalQueueItem[]): ClinicalQueueItem[] {
  const sorted = sortQueue(items);
  if (typeof window !== "undefined") {
    try {
      window.sessionStorage.setItem(QUEUE_STORAGE_KEY, JSON.stringify(sorted));
    } catch {
      // Ignore storage errors in private browsing mode.
    }
  }
  return sorted;
}

export async function fetchClinicalQueue(): Promise<{
  items: ClinicalQueueItem[];
  sourceMode: DataSourceMode;
}> {
  try {
    const items = await apiFetch<ClinicalQueueItem[]>("/api/v1/scheduling/queue");
    return { items: sortQueue(items), sourceMode: "api" };
  } catch {
    return { items: readMockQueue(), sourceMode: "mock" };
  }
}

export async function recordPatientVitals(
  queueEntryId: string,
  input: VitalsInput,
  currentItems: ClinicalQueueItem[],
): Promise<{ vitals: VitalsRecord; items: ClinicalQueueItem[]; sourceMode: DataSourceMode }> {
  try {
    const vitals = await apiFetch<VitalsRecord>(
      `/api/v1/clinical/queue-entries/${encodeURIComponent(queueEntryId)}/vitals`,
      {
        method: "POST",
        body: JSON.stringify(input),
      },
    );
    const updated = currentItems.map((item) =>
      item.queueEntryId === queueEntryId ? { ...item, vitals } : item,
    );
    return { vitals, items: sortQueue(updated), sourceMode: "api" };
  } catch {
    const vitals: VitalsRecord = {
      id: `vit-mock-${Math.random().toString(36).slice(2, 8)}`,
      queueEntryId,
      ...input,
      recordedBy: "Nurse (demo session)",
      recordedAt: new Date().toISOString(),
    };
    const updated = writeMockQueue(
      currentItems.map((item) => (item.queueEntryId === queueEntryId ? { ...item, vitals } : item)),
    );
    return { vitals, items: updated, sourceMode: "mock" };
  }
}

export async function transitionQueueStatus(
  queueEntryId: string,
  targetStatus: QueueStatus,
  currentItems: ClinicalQueueItem[],
): Promise<{ items: ClinicalQueueItem[]; sourceMode: DataSourceMode }> {
  try {
    await apiFetch(`/api/v1/scheduling/queue/${encodeURIComponent(queueEntryId)}/transition`, {
      method: "POST",
      body: JSON.stringify({ status: targetStatus }),
    });
    const updated = currentItems.map((item) =>
      item.queueEntryId === queueEntryId ? { ...item, status: targetStatus } : item,
    );
    return { items: sortQueue(updated), sourceMode: "api" };
  } catch {
    const updated = writeMockQueue(
      currentItems.map((item) => {
        if (item.queueEntryId !== queueEntryId) return item;
        const nextVisit: ConsultationVisit | null =
          item.visit ??
          (targetStatus === "ready_for_doctor" || targetStatus === "in_consultation"
            ? {
                id: `vis-mock-${Math.random().toString(36).slice(2, 8)}`,
                queueEntryId,
                status: targetStatus === "in_consultation" ? "in_consultation" : "open",
                chiefComplaint:
                  item.triageSession?.chiefComplaintConcept.replaceAll("_", " ") ?? "",
                subjectiveNote: "",
                objectiveNote: "",
                assessmentPlanNote: "",
                diagnoses: [],
                labOrders: [],
                prescriptions: [],
                updatedAt: new Date().toISOString(),
              }
            : null);

        return {
          ...item,
          status: targetStatus,
          visit:
            nextVisit && targetStatus === "in_consultation"
              ? { ...nextVisit, status: "in_consultation" }
              : nextVisit,
        };
      }),
    );
    return { items: updated, sourceMode: "mock" };
  }
}

export async function searchIcd10Codes(query: string): Promise<Icd10Code[]> {
  const trimmed = query.trim();
  if (!trimmed) return MOCK_ICD10_CATALOG.slice(0, 8);

  try {
    return await apiFetch<Icd10Code[]>(`/api/v1/clinical/icd10?q=${encodeURIComponent(trimmed)}`);
  } catch {
    const needle = trimmed.toLowerCase();
    return MOCK_ICD10_CATALOG.filter(
      (item) =>
        item.code.toLowerCase().includes(needle) ||
        item.description.toLowerCase().includes(needle) ||
        item.category.toLowerCase().includes(needle),
    ).slice(0, 10);
  }
}

export async function fetchLabTestCatalog(): Promise<LabTestCatalogItem[]> {
  try {
    return await apiFetch<LabTestCatalogItem[]>("/api/v1/lab/tests");
  } catch {
    return MOCK_LAB_TESTS;
  }
}

export async function fetchDrugCatalog(): Promise<DrugCatalogItem[]> {
  try {
    return await apiFetch<DrugCatalogItem[]>("/api/v1/pharmacy/drugs");
  } catch {
    return MOCK_DRUG_CATALOG;
  }
}

export async function saveConsultationVisit(
  queueEntryId: string,
  visit: ConsultationVisit,
  currentItems: ClinicalQueueItem[],
  options?: { nextVisitStatus?: VisitStatus; nextQueueStatus?: QueueStatus },
): Promise<{ items: ClinicalQueueItem[]; sourceMode: DataSourceMode }> {
  const nextVisit: ConsultationVisit = {
    ...visit,
    status: options?.nextVisitStatus ?? visit.status,
    updatedAt: new Date().toISOString(),
  };

  try {
    await apiFetch(`/api/v1/clinical/visits/${encodeURIComponent(visit.id)}`, {
      method: "PATCH",
      body: JSON.stringify(nextVisit),
    });
    const updated = currentItems.map((item) =>
      item.queueEntryId === queueEntryId
        ? {
            ...item,
            status: options?.nextQueueStatus ?? item.status,
            visit: nextVisit,
          }
        : item,
    );
    return { items: sortQueue(updated), sourceMode: "api" };
  } catch {
    const updated = writeMockQueue(
      currentItems.map((item) =>
        item.queueEntryId === queueEntryId
          ? {
              ...item,
              status: options?.nextQueueStatus ?? item.status,
              visit: nextVisit,
            }
          : item,
      ),
    );
    return { items: updated, sourceMode: "mock" };
  }
}

export function createDraftLabOrder(
  test: LabTestCatalogItem,
  priority: "routine" | "urgent",
  clinicalNotes: string,
): LabOrder {
  return {
    id: `lo-mock-${Math.random().toString(36).slice(2, 8)}`,
    testCode: test.code,
    testName: test.name,
    priority,
    status: "ordered",
    clinicalNotes: clinicalNotes.trim() || undefined,
    referenceRange: test.referenceRange,
    orderedAt: new Date().toISOString(),
  };
}

export function createDraftPrescriptionItem(
  drug: DrugCatalogItem,
  fields: { dose: string; frequency: string; duration: string; instructions?: string },
): PrescriptionItem {
  return {
    id: `rx-mock-${Math.random().toString(36).slice(2, 8)}`,
    drugCode: drug.code,
    drugName: drug.name,
    strength: drug.strength,
    dose: fields.dose.trim(),
    frequency: fields.frequency.trim(),
    duration: fields.duration.trim(),
    instructions: fields.instructions?.trim() || undefined,
    status: "issued",
    issuedAt: new Date().toISOString(),
  };
}
