import { apiFetch } from "@/lib/api/client";
import {
  MOCK_APPOINTMENTS,
  MOCK_DEPARTMENTS,
  MOCK_DOCTORS,
  MOCK_PATIENTS,
  MOCK_QUEUE_ENTRIES,
  buildMockTimeSlots,
} from "./mockData";
import type {
  AppointmentRecord,
  BookAppointmentInput,
  CheckInResult,
  DataSourceMode,
  DoctorOption,
  PatientRecord,
  QueueBoardItem,
  SchedulingDepartment,
  TimeSlot,
  UrgencyLevel,
  WalkInCheckInInput,
} from "./types";

const APPOINTMENTS_STORAGE_KEY = "hms_mock_appointments_v1";
const QUEUE_STORAGE_KEY = "hms_mock_queue_board_v1";

const URGENCY_RANK: Record<UrgencyLevel, number> = {
  emergency: 0,
  same_day: 1,
  routine: 2,
};

function sortQueue(items: QueueBoardItem[]): QueueBoardItem[] {
  return [...items].sort((a, b) => {
    const rankDiff = URGENCY_RANK[a.urgency] - URGENCY_RANK[b.urgency];
    if (rankDiff !== 0) return rankDiff;
    return new Date(a.arrivedAt).getTime() - new Date(b.arrivedAt).getTime();
  });
}

function readStorage<T>(key: string, fallback: T): T {
  if (typeof window === "undefined") return fallback;
  try {
    const raw = window.sessionStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

function writeStorage<T>(key: string, value: T): void {
  if (typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Ignore storage errors (e.g. private browsing quota).
  }
}

function readMockAppointments(): AppointmentRecord[] {
  const saved = readStorage<AppointmentRecord[] | null>(APPOINTMENTS_STORAGE_KEY, null);
  return Array.isArray(saved) && saved.length > 0 ? saved : MOCK_APPOINTMENTS;
}

function readMockQueue(): QueueBoardItem[] {
  const saved = readStorage<QueueBoardItem[] | null>(QUEUE_STORAGE_KEY, null);
  return Array.isArray(saved) && saved.length > 0
    ? sortQueue(saved)
    : sortQueue(MOCK_QUEUE_ENTRIES);
}

function nextQueueNumber(items: QueueBoardItem[]): string {
  const maxNum = items.reduce((max, item) => {
    const match = item.queueNumber.match(/(\d+)$/);
    const value = match ? Number(match[1]) : 0;
    return value > max ? value : max;
  }, 0);
  return `Q-${String(maxNum + 1).padStart(3, "0")}`;
}

/**
 * NOTE: Endpoints below follow the team's /api/v1/... convention.
 * Confirm exact paths & payloads with Person 5 (feature/scheduling-queue-api)
 * before switching off mock fallback.
 */

export async function fetchDepartments(): Promise<{
  items: SchedulingDepartment[];
  sourceMode: DataSourceMode;
}> {
  try {
    const items = await apiFetch<SchedulingDepartment[]>("/api/v1/departments");
    return { items, sourceMode: "api" };
  } catch {
    return { items: MOCK_DEPARTMENTS, sourceMode: "mock" };
  }
}

export async function fetchDoctors(departmentId?: string): Promise<{
  items: DoctorOption[];
  sourceMode: DataSourceMode;
}> {
  try {
    const query = departmentId ? `?department_id=${encodeURIComponent(departmentId)}` : "";
    const items = await apiFetch<DoctorOption[]>(`/api/v1/scheduling/doctors${query}`);
    return { items, sourceMode: "api" };
  } catch {
    const filtered = departmentId
      ? MOCK_DOCTORS.filter((doc) => doc.departmentId === departmentId)
      : MOCK_DOCTORS;
    return { items: filtered, sourceMode: "mock" };
  }
}

export async function fetchPatients(search = ""): Promise<{
  items: PatientRecord[];
  sourceMode: DataSourceMode;
}> {
  const trimmed = search.trim();
  try {
    const query = trimmed ? `?q=${encodeURIComponent(trimmed)}` : "";
    const items = await apiFetch<PatientRecord[]>(`/api/v1/patients${query}`);
    return { items, sourceMode: "api" };
  } catch {
    if (!trimmed) return { items: MOCK_PATIENTS, sourceMode: "mock" };
    const needle = trimmed.toLowerCase();
    const filtered = MOCK_PATIENTS.filter(
      (patient) =>
        patient.fullName.toLowerCase().includes(needle) ||
        patient.mrn.toLowerCase().includes(needle) ||
        patient.phone.toLowerCase().includes(needle),
    );
    return { items: filtered, sourceMode: "mock" };
  }
}

export async function fetchAvailableSlots(
  doctorId: string,
  appointmentDate: string,
): Promise<{
  items: TimeSlot[];
  sourceMode: DataSourceMode;
}> {
  try {
    const params = new URLSearchParams({
      doctor_id: doctorId,
      date: appointmentDate,
    });
    const items = await apiFetch<TimeSlot[]>(`/api/v1/scheduling/slots?${params.toString()}`);
    return { items, sourceMode: "api" };
  } catch {
    const appointments = readMockAppointments();
    return {
      items: buildMockTimeSlots(doctorId, appointmentDate, appointments),
      sourceMode: "mock",
    };
  }
}

export async function fetchAppointments(): Promise<{
  items: AppointmentRecord[];
  sourceMode: DataSourceMode;
}> {
  try {
    const items = await apiFetch<AppointmentRecord[]>("/api/v1/scheduling/appointments");
    return { items, sourceMode: "api" };
  } catch {
    return { items: readMockAppointments(), sourceMode: "mock" };
  }
}

export async function bookAppointment(input: BookAppointmentInput): Promise<{
  appointment: AppointmentRecord;
  sourceMode: DataSourceMode;
}> {
  try {
    const appointment = await apiFetch<AppointmentRecord>("/api/v1/scheduling/appointments", {
      method: "POST",
      body: JSON.stringify(input),
    });
    return { appointment, sourceMode: "api" };
  } catch {
    const patient = MOCK_PATIENTS.find((p) => p.id === input.patientId);
    const department = MOCK_DEPARTMENTS.find((d) => d.id === input.departmentId);
    const doctor = MOCK_DOCTORS.find((d) => d.id === input.doctorId);

    if (!patient || !department || !doctor) {
      throw new Error("Please select a valid patient, department, and doctor.");
    }

    const appointments = readMockAppointments();
    const slotTaken = appointments.some(
      (appt) =>
        appt.doctorId === input.doctorId &&
        appt.appointmentDate === input.appointmentDate &&
        appt.slotStart === input.slotStart &&
        appt.status !== "cancelled",
    );

    if (slotTaken) {
      throw new Error("That time slot was just booked. Please pick another time.");
    }

    const codeNum = 1001 + appointments.length;
    const newAppointment: AppointmentRecord = {
      id: `appt-mock-${Date.now()}`,
      confirmationCode: `APT-${codeNum}`,
      patientId: patient.id,
      patientMrn: patient.mrn,
      patientName: patient.fullName,
      patientPhone: patient.phone,
      departmentId: department.id,
      departmentCode: department.code,
      departmentName: department.name,
      doctorId: doctor.id,
      doctorName: doctor.fullName,
      roomNumber: doctor.roomNumber,
      appointmentDate: input.appointmentDate,
      slotStart: input.slotStart,
      slotEnd: input.slotEnd,
      source: "online",
      urgency: input.urgency ?? "routine",
      status: "booked",
      notes: input.notes?.trim() || undefined,
      createdAt: new Date().toISOString(),
      sourceMode: "mock",
    };

    writeStorage(APPOINTMENTS_STORAGE_KEY, [newAppointment, ...appointments]);
    return { appointment: newAppointment, sourceMode: "mock" };
  }
}

export async function checkInBookedAppointment(appointmentId: string): Promise<CheckInResult> {
  try {
    const result = await apiFetch<CheckInResult>(
      `/api/v1/scheduling/appointments/${encodeURIComponent(appointmentId)}/check-in`,
      { method: "POST" },
    );
    return { ...result, sourceMode: "api" };
  } catch {
    const appointments = readMockAppointments();
    const target = appointments.find((appt) => appt.id === appointmentId);

    if (!target) {
      throw new Error("Appointment not found.");
    }
    if (target.status === "checked_in") {
      throw new Error("This patient is already checked in.");
    }
    if (target.status === "cancelled" || target.status === "completed") {
      throw new Error("Only booked appointments can be checked in.");
    }

    const queue = readMockQueue();
    const queueEntry: QueueBoardItem = {
      queueEntryId: `q-mock-${Date.now()}`,
      queueNumber: nextQueueNumber(queue),
      patientId: target.patientId,
      patientMrn: target.patientMrn,
      patientName: target.patientName,
      departmentCode: target.departmentCode,
      departmentName: target.departmentName,
      doctorId: target.doctorId,
      doctorName: target.doctorName,
      roomNumber: target.roomNumber,
      source: "online",
      urgency: target.urgency,
      status: "waiting",
      arrivedAt: new Date().toISOString(),
      notes: target.notes,
      sourceMode: "mock",
    };

    const updatedAppointment: AppointmentRecord = {
      ...target,
      status: "checked_in",
      queueEntryId: queueEntry.queueEntryId,
      queueNumber: queueEntry.queueNumber,
      checkedInAt: queueEntry.arrivedAt,
    };

    const updatedAppointments = appointments.map((appt) =>
      appt.id === appointmentId ? updatedAppointment : appt,
    );

    writeStorage(APPOINTMENTS_STORAGE_KEY, updatedAppointments);
    writeStorage(QUEUE_STORAGE_KEY, sortQueue([...queue, queueEntry]));

    return {
      appointment: updatedAppointment,
      queueEntry,
      sourceMode: "mock",
    };
  }
}

export async function checkInWalkIn(input: WalkInCheckInInput): Promise<CheckInResult> {
  try {
    const result = await apiFetch<CheckInResult>("/api/v1/scheduling/walk-ins", {
      method: "POST",
      body: JSON.stringify(input),
    });
    return { ...result, sourceMode: "api" };
  } catch {
    const patient = MOCK_PATIENTS.find((p) => p.id === input.patientId);
    const department = MOCK_DEPARTMENTS.find((d) => d.id === input.departmentId);
    const doctor = MOCK_DOCTORS.find((d) => d.id === input.doctorId);

    if (!patient || !department || !doctor) {
      throw new Error("Please select a valid patient, department, and doctor.");
    }

    const queue = readMockQueue();
    const queueEntry: QueueBoardItem = {
      queueEntryId: `q-mock-${Date.now()}`,
      queueNumber: nextQueueNumber(queue),
      patientId: patient.id,
      patientMrn: patient.mrn,
      patientName: patient.fullName,
      departmentCode: department.code,
      departmentName: department.name,
      doctorId: doctor.id,
      doctorName: doctor.fullName,
      roomNumber: doctor.roomNumber,
      source: "walk_in",
      urgency: input.urgency,
      status: "waiting",
      arrivedAt: new Date().toISOString(),
      notes: input.notes?.trim() || undefined,
      sourceMode: "mock",
    };

    writeStorage(QUEUE_STORAGE_KEY, sortQueue([...queue, queueEntry]));

    return {
      appointment: null,
      queueEntry,
      sourceMode: "mock",
    };
  }
}

/**
 * Matches the existing frontend queue endpoint convention from clinical/api.ts:
 * GET /api/v1/scheduling/queue
 */
export async function fetchQueueBoard(): Promise<{
  items: QueueBoardItem[];
  sourceMode: DataSourceMode;
}> {
  try {
    const items = await apiFetch<QueueBoardItem[]>("/api/v1/scheduling/queue");
    return { items: sortQueue(items), sourceMode: "api" };
  } catch {
    return { items: readMockQueue(), sourceMode: "mock" };
  }
}