import type {
  AppointmentRecord,
  DoctorOption,
  PatientRecord,
  QueueBoardItem,
  SchedulingDepartment,
  TimeSlot,
} from "./types";

function getTodayDateString(): string {
  const now = new Date();
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function getMinutesAgoIso(minutesAgo: number): string {
  return new Date(Date.now() - minutesAgo * 60_000).toISOString();
}

export const DEFAULT_TODAY = getTodayDateString();

export const MOCK_DEPARTMENTS: SchedulingDepartment[] = [
  {
    id: "dept-gen",
    code: "GEN",
    name: "General Medicine",
    description: "Adult primary care, fever, cough, and follow-up visits.",
  },
  {
    id: "dept-ped",
    code: "PED",
    name: "Pediatrics",
    description: "Child health, growth checks, and common childhood illnesses.",
  },
  {
    id: "dept-car",
    code: "CAR",
    name: "Cardiology",
    description: "Blood pressure, chest symptoms, and heart check-ups.",
  },
  {
    id: "dept-obg",
    code: "OBG",
    name: "Maternal & Women's Health",
    description: "Prenatal care, family planning, and gynecology visits.",
  },
];

export const MOCK_DOCTORS: DoctorOption[] = [
  {
    id: "doc-hana",
    fullName: "Dr. Hana Girma",
    specialty: "Internal Medicine",
    departmentId: "dept-gen",
    departmentCode: "GEN",
    departmentName: "General Medicine",
    roomNumber: "Room 101",
  },
  {
    id: "doc-dawit",
    fullName: "Dr. Dawit Tadesse",
    specialty: "Family Physician",
    departmentId: "dept-gen",
    departmentCode: "GEN",
    departmentName: "General Medicine",
    roomNumber: "Room 102",
  },
  {
    id: "doc-rahel",
    fullName: "Dr. Rahel Bekele",
    specialty: "Pediatrician",
    departmentId: "dept-ped",
    departmentCode: "PED",
    departmentName: "Pediatrics",
    roomNumber: "Room 201",
  },
  {
    id: "doc-samuel",
    fullName: "Dr. Samuel Alemu",
    specialty: "Cardiologist",
    departmentId: "dept-car",
    departmentCode: "CAR",
    departmentName: "Cardiology",
    roomNumber: "Room 301",
  },
  {
    id: "doc-marta",
    fullName: "Dr. Marta Wolde",
    specialty: "OB/GYN",
    departmentId: "dept-obg",
    departmentCode: "OBG",
    departmentName: "Maternal & Women's Health",
    roomNumber: "Room 205",
  },
];

export const MOCK_PATIENTS: PatientRecord[] = [
  {
    id: "pat-001",
    mrn: "MRN-2027-00101",
    fullName: "Abebe Kebede",
    phone: "+251 91 123 4567",
    ageYears: 34,
    sex: "male",
  },
  {
    id: "pat-002",
    mrn: "MRN-2027-00102",
    fullName: "Tigist Haile",
    phone: "+251 91 234 5678",
    ageYears: 28,
    sex: "female",
  },
  {
    id: "pat-003",
    mrn: "MRN-2027-00103",
    fullName: "Yonas Mekonnen",
    phone: "+251 92 345 6789",
    ageYears: 52,
    sex: "male",
  },
  {
    id: "pat-004",
    mrn: "MRN-2027-00104",
    fullName: "Selamawit Tesfaye",
    phone: "+251 93 456 7890",
    ageYears: 7,
    sex: "female",
  },
  {
    id: "pat-005",
    mrn: "MRN-2027-00105",
    fullName: "Biniyam Desta",
    phone: "+251 94 567 8901",
    ageYears: 41,
    sex: "male",
  },
  {
    id: "pat-006",
    mrn: "MRN-2027-00106",
    fullName: "Hanna Mulugeta",
    phone: "+251 91 678 9012",
    ageYears: 30,
    sex: "female",
  },
];

const BASE_TIME_WINDOWS: Array<{ start: string; end: string }> = [
  { start: "08:30", end: "09:00" },
  { start: "09:00", end: "09:30" },
  { start: "09:30", end: "10:00" },
  { start: "10:00", end: "10:30" },
  { start: "10:30", end: "11:00" },
  { start: "11:00", end: "11:30" },
  { start: "14:00", end: "14:30" },
  { start: "14:30", end: "15:00" },
  { start: "15:00", end: "15:30" },
  { start: "15:30", end: "16:00" },
];

export function buildMockTimeSlots(
  doctorId: string,
  appointmentDate: string,
  appointments: AppointmentRecord[],
): TimeSlot[] {
  const takenStarts = new Set(
    appointments
      .filter(
        (appt) =>
          appt.doctorId === doctorId &&
          appt.appointmentDate === appointmentDate &&
          appt.status !== "cancelled",
      )
      .map((appt) => appt.slotStart),
  );

  return BASE_TIME_WINDOWS.map((window, index) => ({
    id: `${doctorId}-${appointmentDate}-${window.start}`,
    startTime: window.start,
    endTime: window.end,
    // Also mark one afternoon slot busy on Dr. Hana so students can see disabled slots.
    isAvailable:
      !takenStarts.has(window.start) && !(doctorId === "doc-hana" && index === 6),
  }));
}

export const MOCK_APPOINTMENTS: AppointmentRecord[] = [
  {
    id: "appt-1001",
    confirmationCode: "APT-1001",
    patientId: "pat-001",
    patientMrn: "MRN-2027-00101",
    patientName: "Abebe Kebede",
    patientPhone: "+251 91 123 4567",
    departmentId: "dept-gen",
    departmentCode: "GEN",
    departmentName: "General Medicine",
    doctorId: "doc-hana",
    doctorName: "Dr. Hana Girma",
    roomNumber: "Room 101",
    appointmentDate: DEFAULT_TODAY,
    slotStart: "09:00",
    slotEnd: "09:30",
    source: "online",
    urgency: "same_day",
    status: "booked",
    notes: "Persistent fever and sore throat for 2 days.",
    createdAt: getMinutesAgoIso(180),
    sourceMode: "mock",
  },
  {
    id: "appt-1002",
    confirmationCode: "APT-1002",
    patientId: "pat-002",
    patientMrn: "MRN-2027-00102",
    patientName: "Tigist Haile",
    patientPhone: "+251 91 234 5678",
    departmentId: "dept-obg",
    departmentCode: "OBG",
    departmentName: "Maternal & Women's Health",
    doctorId: "doc-marta",
    doctorName: "Dr. Marta Wolde",
    roomNumber: "Room 205",
    appointmentDate: DEFAULT_TODAY,
    slotStart: "10:00",
    slotEnd: "10:30",
    source: "online",
    urgency: "routine",
    status: "booked",
    notes: "Routine prenatal follow-up.",
    createdAt: getMinutesAgoIso(240),
    sourceMode: "mock",
  },
  {
    id: "appt-1003",
    confirmationCode: "APT-1003",
    patientId: "pat-003",
    patientMrn: "MRN-2027-00103",
    patientName: "Yonas Mekonnen",
    patientPhone: "+251 92 345 6789",
    departmentId: "dept-car",
    departmentCode: "CAR",
    departmentName: "Cardiology",
    doctorId: "doc-samuel",
    doctorName: "Dr. Samuel Alemu",
    roomNumber: "Room 301",
    appointmentDate: DEFAULT_TODAY,
    slotStart: "08:30",
    slotEnd: "09:00",
    source: "online",
    urgency: "emergency",
    status: "checked_in",
    notes: "Mild chest tightness and elevated blood pressure.",
    queueEntryId: "q-2001",
    queueNumber: "Q-001",
    createdAt: getMinutesAgoIso(300),
    checkedInAt: getMinutesAgoIso(32),
    sourceMode: "mock",
  },
  {
    id: "appt-1004",
    confirmationCode: "APT-1004",
    patientId: "pat-004",
    patientMrn: "MRN-2027-00104",
    patientName: "Selamawit Tesfaye",
    patientPhone: "+251 93 456 7890",
    departmentId: "dept-ped",
    departmentCode: "PED",
    departmentName: "Pediatrics",
    doctorId: "doc-rahel",
    doctorName: "Dr. Rahel Bekele",
    roomNumber: "Room 201",
    appointmentDate: DEFAULT_TODAY,
    slotStart: "09:30",
    slotEnd: "10:00",
    source: "online",
    urgency: "routine",
    status: "checked_in",
    notes: "Annual vaccination and growth review.",
    queueEntryId: "q-2003",
    queueNumber: "Q-003",
    createdAt: getMinutesAgoIso(200),
    checkedInAt: getMinutesAgoIso(18),
    sourceMode: "mock",
  },
];

export const MOCK_QUEUE_ENTRIES: QueueBoardItem[] = [
  {
    queueEntryId: "q-2001",
    queueNumber: "Q-001",
    patientId: "pat-003",
    patientMrn: "MRN-2027-00103",
    patientName: "Yonas Mekonnen",
    departmentCode: "CAR",
    departmentName: "Cardiology",
    doctorId: "doc-samuel",
    doctorName: "Dr. Samuel Alemu",
    roomNumber: "Room 301",
    source: "online",
    urgency: "emergency",
    status: "in_consultation",
    arrivedAt: getMinutesAgoIso(32),
    notes: "Seen immediately after nurse vitals.",
    sourceMode: "mock",
  },
  {
    queueEntryId: "q-2002",
    queueNumber: "Q-002",
    patientId: "pat-005",
    patientMrn: "MRN-2027-00105",
    patientName: "Biniyam Desta",
    departmentCode: "GEN",
    departmentName: "General Medicine",
    doctorId: "doc-dawit",
    doctorName: "Dr. Dawit Tadesse",
    roomNumber: "Room 102",
    source: "walk_in",
    urgency: "same_day",
    status: "ready_for_doctor",
    arrivedAt: getMinutesAgoIso(25),
    notes: "Vitals recorded. Ready for consultation.",
    sourceMode: "mock",
  },
  {
    queueEntryId: "q-2003",
    queueNumber: "Q-003",
    patientId: "pat-004",
    patientMrn: "MRN-2027-00104",
    patientName: "Selamawit Tesfaye",
    departmentCode: "PED",
    departmentName: "Pediatrics",
    doctorId: "doc-rahel",
    doctorName: "Dr. Rahel Bekele",
    roomNumber: "Room 201",
    source: "online",
    urgency: "routine",
    status: "waiting",
    arrivedAt: getMinutesAgoIso(18),
    notes: "Waiting for nurse vitals check.",
    sourceMode: "mock",
  },
  {
    queueEntryId: "q-2004",
    queueNumber: "Q-004",
    patientId: "pat-006",
    patientMrn: "MRN-2027-00106",
    patientName: "Hanna Mulugeta",
    departmentCode: "GEN",
    departmentName: "General Medicine",
    doctorId: "doc-hana",
    doctorName: "Dr. Hana Girma",
    roomNumber: "Room 101",
    source: "walk_in",
    urgency: "routine",
    status: "waiting",
    arrivedAt: getMinutesAgoIso(9),
    notes: "Follow-up lab result discussion.",
    sourceMode: "mock",
  },
];