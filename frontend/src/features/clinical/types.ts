import type { DataSourceMode, TriageSessionResult, UrgencyLevel } from "@/features/triage/types";

export type QueueStatus = "waiting" | "ready_for_doctor" | "in_consultation" | "done";

export type VisitStatus = "open" | "in_consultation" | "awaiting_lab" | "closed";

export type LabOrderStatus = "ordered" | "sample_collected" | "result_entered" | "reviewed";

export type PrescriptionStatus = "issued" | "partially_dispensed" | "dispensed" | "cancelled";

export interface PatientSummary {
  id: string;
  mrn: string;
  fullName: string;
  initials: string;
  ageYears: number;
  ageBand: string;
  sex: "female" | "male" | "other";
  allergies: string[];
  chronicConditions: string[];
}

export interface VitalsRecord {
  id: string;
  queueEntryId: string;
  systolicBp: number;
  diastolicBp: number;
  heartRate: number;
  respiratoryRate: number;
  temperatureC: number;
  spo2Percent: number;
  weightKg?: number;
  heightCm?: number;
  painScore?: number;
  recordedBy: string;
  recordedAt: string;
}

export interface VitalsInput {
  systolicBp: number;
  diastolicBp: number;
  heartRate: number;
  respiratoryRate: number;
  temperatureC: number;
  spo2Percent: number;
  weightKg?: number;
  heightCm?: number;
  painScore?: number;
}

export interface Icd10Code {
  code: string;
  description: string;
  category: string;
}

export interface VisitDiagnosis {
  id: string;
  icd10Code: string;
  description: string;
  isPrimary: boolean;
}

export interface LabTestCatalogItem {
  code: string;
  name: string;
  category: string;
  referenceRange: string;
  unit?: string;
}

export interface LabOrder {
  id: string;
  testCode: string;
  testName: string;
  priority: "routine" | "urgent";
  status: LabOrderStatus;
  clinicalNotes?: string;
  resultValue?: string;
  referenceRange?: string;
  isAbnormal?: boolean;
  orderedAt: string;
  resultEnteredAt?: string;
}

export interface DrugCatalogItem {
  code: string;
  name: string;
  form: string;
  strength: string;
  availableStock: number;
  lowStockThreshold: number;
  drugClass: string;
}

export interface PrescriptionItem {
  id: string;
  drugCode: string;
  drugName: string;
  strength: string;
  dose: string;
  frequency: string;
  duration: string;
  instructions?: string;
  status: PrescriptionStatus;
  issuedAt: string;
}

export interface VisitHistoryItem {
  id: string;
  visitDate: string;
  doctorName: string;
  departmentName: string;
  chiefComplaint: string;
  diagnoses: Array<{ icd10Code: string; description: string }>;
  summaryNote: string;
  prescriptionsSummary: string[];
  labResultsSummary: string[];
}

export interface ConsultationVisit {
  id: string;
  queueEntryId: string;
  status: VisitStatus;
  chiefComplaint: string;
  subjectiveNote: string;
  objectiveNote: string;
  assessmentPlanNote: string;
  followUpDate?: string;
  diagnoses: VisitDiagnosis[];
  labOrders: LabOrder[];
  prescriptions: PrescriptionItem[];
  updatedAt: string;
}

export interface ClinicalQueueItem {
  queueEntryId: string;
  queueNumber: string;
  source: "appointment" | "walk_in";
  status: QueueStatus;
  urgency: UrgencyLevel;
  departmentCode: string;
  departmentName: string;
  arrivedAt: string;
  patient: PatientSummary;
  triageSession: TriageSessionResult | null;
  vitals: VitalsRecord | null;
  visit: ConsultationVisit | null;
  pastVisits: VisitHistoryItem[];
  sourceMode: DataSourceMode;
}
