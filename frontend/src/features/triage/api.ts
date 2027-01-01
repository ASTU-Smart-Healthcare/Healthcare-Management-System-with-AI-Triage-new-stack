import { apiFetch } from "@/lib/api/client";
import { MOCK_DEPARTMENTS, MOCK_TRIAGE_RULE_SET, evaluateTriageLocally } from "./mockData";
import type {
  DataSourceMode,
  DepartmentRef,
  TriageOverridePayload,
  TriageOverrideRecord,
  TriageRuleSet,
  TriageSessionResult,
  TriageSubmitPayload,
} from "./types";

const SESSION_STORAGE_KEY = "hms_mock_triage_sessions_v1";

function saveMockSession(session: TriageSessionResult): void {
  if (typeof window === "undefined") return;
  try {
    const raw = window.sessionStorage.getItem(SESSION_STORAGE_KEY);
    const existing: Record<string, TriageSessionResult> = raw ? JSON.parse(raw) : {};
    existing[session.id] = session;
    window.sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(existing));
  } catch {
    // Ignore storage quota or private browsing errors in fallback mode.
  }
}

export function loadMockSession(sessionId: string): TriageSessionResult | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    const existing: Record<string, TriageSessionResult> = JSON.parse(raw);
    return existing[sessionId] ?? null;
  } catch {
    return null;
  }
}

export async function fetchActiveTriageRuleSet(): Promise<{
  ruleSet: TriageRuleSet;
  sourceMode: DataSourceMode;
}> {
  try {
    const ruleSet = await apiFetch<TriageRuleSet>("/api/v1/triage/rule-sets/active");
    return { ruleSet, sourceMode: "api" };
  } catch {
    return { ruleSet: MOCK_TRIAGE_RULE_SET, sourceMode: "mock" };
  }
}

export async function fetchDepartments(): Promise<{
  departments: DepartmentRef[];
  sourceMode: DataSourceMode;
}> {
  try {
    const departments = await apiFetch<DepartmentRef[]>("/api/v1/admin/departments");
    return { departments, sourceMode: "api" };
  } catch {
    return { departments: MOCK_DEPARTMENTS, sourceMode: "mock" };
  }
}

export async function submitTriageSession(
  payload: TriageSubmitPayload,
  ruleSet: TriageRuleSet,
): Promise<TriageSessionResult> {
  try {
    const result = await apiFetch<TriageSessionResult>("/api/v1/triage/sessions", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return { ...result, sourceMode: "api" };
  } catch {
    const mockResult = evaluateTriageLocally(payload, ruleSet);
    saveMockSession(mockResult);
    return mockResult;
  }
}

export async function overrideTriageSession(
  session: TriageSessionResult,
  payload: TriageOverridePayload,
  departments: DepartmentRef[],
): Promise<TriageSessionResult> {
  try {
    const updated = await apiFetch<TriageSessionResult>(
      `/api/v1/triage/sessions/${encodeURIComponent(session.id)}/override`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    );
    return { ...updated, sourceMode: "api" };
  } catch {
    const newDeptName =
      departments.find((d) => d.code === payload.newDepartmentCode)?.name ??
      payload.newDepartmentCode;
    const record: TriageOverrideRecord = {
      id: `ovr-mock-${Math.random().toString(36).slice(2, 8)}`,
      previousUrgency: session.finalUrgency,
      newUrgency: payload.newUrgency,
      previousDepartmentCode: session.finalDepartmentCode,
      newDepartmentCode: payload.newDepartmentCode,
      reason: payload.reason.trim(),
      overriddenBy: payload.overriddenBy ?? "Nurse (demo session)",
      overriddenAt: new Date().toISOString(),
    };
    const updated: TriageSessionResult = {
      ...session,
      status: "overridden",
      finalUrgency: payload.newUrgency,
      finalDepartmentCode: payload.newDepartmentCode,
      finalDepartmentName: newDeptName,
      overrideHistory: [record, ...session.overrideHistory],
      sourceMode: "mock",
    };
    saveMockSession(updated);
    return updated;
  }
}
