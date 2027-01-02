import { apiFetch } from "@/lib/api/client";

export type AppointmentScope = "all" | "upcoming" | "previous";
export type PortalDataSource = "api" | "mock";

export interface PortalDepartment {
  id: string;
  code: string;
  name: string;
}

export interface PortalDoctor {
  user_id: string;
  name: string | null;
}

export interface PatientAppointment {
  id: string;
  scheduled_at: string;
  slot_minutes: number;
  status: string;
  source: string;
  doctor: PortalDoctor;
  department: PortalDepartment;
}

export interface PatientAppointmentPage {
  total: number;
  items: PatientAppointment[];
}

export interface PortalDiagnosis {
  id: string;
  icd10_code: string;
  description: string;
  is_primary: boolean;
  notes: string | null;
}

export interface PortalPrescriptionItem {
  id: string;
  drug_name: string;
  dose: string;
  frequency: string;
  duration: string;
  instructions: string | null;
}

export interface PortalPrescription {
  id: string;
  status: string;
  notes: string | null;
  created_at: string;
  items: PortalPrescriptionItem[];
}

export interface PatientVisit {
  id: string;
  visit_date: string;
  status: string;
  doctor: PortalDoctor;
  department: PortalDepartment | null;
  chief_complaint: string | null;
  clinical_notes: string | null;
  diagnoses: PortalDiagnosis[];
  prescriptions: PortalPrescription[];
}

export interface PatientVisitPage {
  total: number;
  items: PatientVisit[];
}

export interface PatientProfile {
  id: string;
  mrn: string;
  first_name: string;
  father_name: string;
  date_of_birth: string;
  sex: string;
  phone: string;
}

const MOCK_APPOINTMENTS: PatientAppointment[] = [
  {
    id: "mock-appt-1",
    scheduled_at: new Date(Date.now() + 86_400_000 * 2).toISOString(),
    slot_minutes: 20,
    status: "booked",
    source: "online",
    doctor: { user_id: "doc-1", name: "Dr. Hana Tadesse" },
    department: { id: "dept-gen", code: "GEN", name: "General Medicine" },
  },
  {
    id: "mock-appt-2",
    scheduled_at: new Date(Date.now() - 86_400_000 * 5).toISOString(),
    slot_minutes: 15,
    status: "completed",
    source: "walk_in",
    doctor: { user_id: "doc-2", name: "Dr. Dawit Bekele" },
    department: { id: "dept-gen", code: "GEN", name: "General Medicine" },
  },
];

const MOCK_VISITS: PatientVisit[] = [
  {
    id: "mock-visit-1",
    visit_date: new Date(Date.now() - 86_400_000 * 5).toISOString(),
    status: "closed",
    doctor: { user_id: "doc-2", name: "Dr. Dawit Bekele" },
    department: { id: "dept-gen", code: "GEN", name: "General Medicine" },
    chief_complaint: "Sore throat and mild fever for 3 days",
    clinical_notes:
      "Mild pharyngeal erythema; chest clear bilaterally. Advised hydration and rest.",
    diagnoses: [
      {
        id: "mock-diag-1",
        icd10_code: "J06.9",
        description: "Acute upper respiratory infection, unspecified",
        is_primary: true,
        notes: "No signs of lower respiratory involvement.",
      },
    ],
    prescriptions: [
      {
        id: "mock-rx-1",
        status: "issued",
        notes: "Take with food and finish full course.",
        created_at: new Date(Date.now() - 86_400_000 * 5).toISOString(),
        items: [
          {
            id: "mock-rx-item-1",
            drug_name: "Amoxicillin 500mg",
            dose: "500mg",
            frequency: "3 times daily",
            duration: "7 days",
            instructions: "After meals",
          },
          {
            id: "mock-rx-item-2",
            drug_name: "Paracetamol 500mg",
            dose: "500mg",
            frequency: "Every 6 hours as needed",
            duration: "3 days",
            instructions: "For fever or throat pain",
          },
        ],
      },
    ],
  },
];

function isNetworkFailure(err: unknown): boolean {
  return err instanceof TypeError;
}

export async function fetchMyProfile(token: string): Promise<{
  profile: PatientProfile | null;
  notRegistered: boolean;
  source: PortalDataSource;
}> {
  try {
    const profile = await apiFetch<PatientProfile>("/api/v1/patients/me", { token });
    return { profile, notRegistered: false, source: "api" };
  } catch (err) {
    if (err instanceof Error && err.message.startsWith("API 404")) {
      return { profile: null, notRegistered: true, source: "api" };
    }
    if (isNetworkFailure(err)) {
      return {
        profile: {
          id: "mock-patient-1",
          mrn: "MRN-000101",
          first_name: "Bona",
          father_name: "Bekele",
          date_of_birth: "1994-03-12",
          sex: "male",
          phone: "+251911000101",
        },
        notRegistered: false,
        source: "mock",
      };
    }
    throw err;
  }
}

export async function fetchMyAppointments(
  token: string,
  scope: AppointmentScope = "all",
): Promise<{ page: PatientAppointmentPage; source: PortalDataSource }> {
  try {
    const page = await apiFetch<PatientAppointmentPage>(
      `/api/v1/patients/me/appointments?scope=${scope}&limit=50`,
      { token },
    );
    return { page, source: "api" };
  } catch (err) {
    if (err instanceof Error && err.message.startsWith("API 404")) {
      return { page: { total: 0, items: [] }, source: "api" };
    }
    if (isNetworkFailure(err)) {
      const now = Date.now();
      const filtered = MOCK_APPOINTMENTS.filter((appt) => {
        const ts = new Date(appt.scheduled_at).getTime();
        if (scope === "upcoming") return ts >= now && appt.status !== "completed";
        if (scope === "previous") return ts < now || appt.status === "completed";
        return true;
      });
      return { page: { total: filtered.length, items: filtered }, source: "mock" };
    }
    throw err;
  }
}

export async function fetchMyVisits(
  token: string,
): Promise<{ page: PatientVisitPage; source: PortalDataSource }> {
  try {
    const page = await apiFetch<PatientVisitPage>("/api/v1/patients/me/visits?limit=50", {
      token,
    });
    return { page, source: "api" };
  } catch (err) {
    if (err instanceof Error && err.message.startsWith("API 404")) {
      return { page: { total: 0, items: [] }, source: "api" };
    }
    if (isNetworkFailure(err)) {
      return { page: { total: MOCK_VISITS.length, items: MOCK_VISITS }, source: "mock" };
    }
    throw err;
  }
}

export async function fetchMyVisitDetail(
  token: string,
  visitId: string,
): Promise<{ visit: PatientVisit | null; source: PortalDataSource }> {
  try {
    const visit = await apiFetch<PatientVisit>(`/api/v1/patients/me/visits/${visitId}`, {
      token,
    });
    return { visit, source: "api" };
  } catch (err) {
    if (err instanceof Error && err.message.startsWith("API 404")) {
      return { visit: null, source: "api" };
    }
    if (isNetworkFailure(err)) {
      const found = MOCK_VISITS.find((v) => v.id === visitId) ?? null;
      return { visit: found, source: "mock" };
    }
    throw err;
  }
}
