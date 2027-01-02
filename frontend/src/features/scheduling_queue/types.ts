import type { ClinicalQueueItem, QueueStatus } from "@/features/clinical/types";
import type { DataSourceMode, UrgencyLevel } from "@/features/triage/types";

// Re-export shared types so all scheduling & queue files import from one place.
export type { ClinicalQueueItem, DataSourceMode, QueueStatus, UrgencyLevel };

/**
 * Appointment statuses (different from QueueStatus!).
 * Follows the SRS state machine: booked -> checked_in -> completed (or cancelled / no_show).
 */
export type AppointmentStatus = "booked" | "checked_in" | "completed" | "cancelled" | "no_show";

export type AppointmentSource = "online" | "walk_in";

export interface SchedulingDepartment {
  id: string;
  code: string;
  name: string;
  description: string;
}

export interface DoctorOption {
  id: string;
  fullName: string;
  specialty: string;
  departmentId: string;
  departmentCode: string;
  departmentName: string;
  roomNumber: string;
}

export interface PatientRecord {
  id: string;
  mrn: string;
  fullName: string;
  phone: string;
  ageYears: number;
  sex: "female" | "male" | "other";
}

export interface TimeSlot {
  id: string;
  startTime: string; // e.g. "09:00"
  endTime: string; // e.g. "09:30"
  isAvailable: boolean;
}

export interface AppointmentRecord {
  id: string;
  confirmationCode: string;
  patientId: string;
  patientMrn: string;
  patientName: string;
  patientPhone: string;
  departmentId: string;
  departmentCode: string;
  departmentName: string;
  doctorId: string;
  doctorName: string;
  roomNumber: string;
  appointmentDate: string; // YYYY-MM-DD
  slotStart: string; // e.g. "09:00"
  slotEnd: string; // e.g. "09:30"
  source: AppointmentSource;
  urgency: UrgencyLevel;
  status: AppointmentStatus;
  notes?: string;
  queueEntryId?: string;
  queueNumber?: string;
  createdAt: string;
  checkedInAt?: string;
  sourceMode: DataSourceMode;
}

export interface BookAppointmentInput {
  patientId: string;
  departmentId: string;
  doctorId: string;
  appointmentDate: string;
  slotStart: string;
  slotEnd: string;
  urgency?: UrgencyLevel;
  notes?: string;
}

export interface WalkInCheckInInput {
  patientId: string;
  departmentId: string;
  doctorId: string;
  urgency: UrgencyLevel;
  notes?: string;
}

export interface CheckInResult {
  appointment: AppointmentRecord | null;
  queueEntry: QueueBoardItem;
  sourceMode: DataSourceMode;
}

/**
 * Queue board item shown on /queue.
 * Uses the exact same QueueStatus values as clinical/types.ts.
 */
export interface QueueBoardItem {
  queueEntryId: string;
  queueNumber: string;
  patientId: string;
  patientMrn: string;
  patientName: string;
  departmentCode: string;
  departmentName: string;
  doctorId: string;
  doctorName: string;
  roomNumber: string;
  source: AppointmentSource;
  urgency: UrgencyLevel;
  status: QueueStatus;
  arrivedAt: string;
  notes?: string;
  sourceMode: DataSourceMode;
}