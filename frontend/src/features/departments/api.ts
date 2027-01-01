import { apiFetch } from "@/lib/api/client";

/**
 * Mirrors backend `app.modules.admin_config.schemas.DepartmentOut`.
 */
export interface Department {
  id: string;
  code: string;
  name: string;
  is_active: boolean;
}

/**
 * Mirrors backend `app.modules.admin_config.schemas.DepartmentCreate`.
 */
export interface DepartmentCreateInput {
  code: string;
  name: string;
}

export type DepartmentsSource = "api" | "mock";

/**
 * Synthetic starter rows shown only when the backend API is unreachable
 * or has not yet merged the `/api/v1/admin/departments` endpoint.
 */
export const MOCK_DEPARTMENTS: Department[] = [
  { id: "dept-opd", code: "OPD", name: "General Outpatient", is_active: true },
  { id: "dept-er", code: "ER", name: "Emergency", is_active: true },
  { id: "dept-im", code: "IM", name: "Internal Medicine", is_active: true },
  { id: "dept-ped", code: "PED", name: "Pediatrics", is_active: true },
  { id: "dept-obgyn", code: "OBGYN", name: "Obstetrics & Gynecology", is_active: true },
  { id: "dept-card", code: "CARD", name: "Cardiology", is_active: true },
  { id: "dept-derm", code: "DERM", name: "Dermatology", is_active: false },
];

export async function fetchDepartments(token?: string): Promise<{
  items: Department[];
  source: DepartmentsSource;
}> {
  try {
    const items = await apiFetch<Department[]>("/api/v1/admin/departments", {
      token,
    });
    return { items, source: "api" };
  } catch {
    return { items: MOCK_DEPARTMENTS, source: "mock" };
  }
}

export async function createDepartment(
  payload: DepartmentCreateInput,
  token?: string,
): Promise<{ item: Department; source: DepartmentsSource }> {
  try {
    const item = await apiFetch<Department>("/api/v1/admin/departments", {
      method: "POST",
      body: JSON.stringify(payload),
      token,
    });
    return { item, source: "api" };
  } catch {
    const item: Department = {
      id: `dept-local-${Date.now()}`,
      code: payload.code,
      name: payload.name,
      is_active: true,
    };
    return { item, source: "mock" };
  }
}
