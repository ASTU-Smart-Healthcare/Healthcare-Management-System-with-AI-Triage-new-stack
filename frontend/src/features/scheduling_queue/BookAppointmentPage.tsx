"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Calendar, CheckCircle2, Clock, Stethoscope, User } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import {
  Alert,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  FormField,
  Input,
  Select,
  Skeleton,
  StatusBadge,
  Textarea,
} from "@/components/ui";
import { cn } from "@/lib/utils";
import {
  bookAppointment,
  fetchAvailableSlots,
  fetchDepartments,
  fetchDoctors,
  fetchPatients,
} from "./api";
import { DEFAULT_TODAY } from "./mockData";
import type { AppointmentRecord, TimeSlot, UrgencyLevel } from "./types";

interface FormErrors {
  patientId?: string;
  departmentId?: string;
  doctorId?: string;
  appointmentDate?: string;
  slot?: string;
}

export function BookAppointmentPage() {
  const queryClient = useQueryClient();

  const [patientId, setPatientId] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [doctorId, setDoctorId] = useState("");
  const [appointmentDate, setAppointmentDate] = useState(DEFAULT_TODAY);
  const [selectedSlot, setSelectedSlot] = useState<TimeSlot | null>(null);
  const [urgency, setUrgency] = useState<UrgencyLevel>("routine");
  const [notes, setNotes] = useState("");
  const [errors, setErrors] = useState<FormErrors>({});
  const [confirmed, setConfirmed] = useState<AppointmentRecord | null>(null);

  const departmentsQuery = useQuery({
    queryKey: ["scheduling", "departments"],
    queryFn: fetchDepartments,
  });

  const patientsQuery = useQuery({
    queryKey: ["scheduling", "patients", ""],
    queryFn: () => fetchPatients(""),
  });

  const doctorsQuery = useQuery({
    queryKey: ["scheduling", "doctors", departmentId],
    queryFn: () => fetchDoctors(departmentId),
    enabled: Boolean(departmentId),
  });

  const slotsQuery = useQuery({
    queryKey: ["scheduling", "slots", doctorId, appointmentDate],
    queryFn: () => fetchAvailableSlots(doctorId, appointmentDate),
    enabled: Boolean(doctorId && appointmentDate),
  });

  const bookingMutation = useMutation({
    mutationFn: bookAppointment,
    onSuccess: (result) => {
      setConfirmed(result.appointment);
      setSelectedSlot(null);
      setErrors({});
      queryClient.invalidateQueries({ queryKey: ["scheduling", "slots"] });
      queryClient.invalidateQueries({ queryKey: ["scheduling", "appointments"] });
    },
  });

  const departments = departmentsQuery.data?.items ?? [];
  const patients = patientsQuery.data?.items ?? [];
  const doctors = doctorsQuery.data?.items ?? [];
  const slots = slotsQuery.data?.items ?? [];

  const isMockMode =
    departmentsQuery.data?.sourceMode === "mock" ||
    patientsQuery.data?.sourceMode === "mock" ||
    confirmed?.sourceMode === "mock";

  const selectedPatient = patients.find((p) => p.id === patientId);
  const selectedDepartment = departments.find((d) => d.id === departmentId);
  const selectedDoctor = doctors.find((d) => d.id === doctorId);

  const handleDepartmentChange = (nextDepartmentId: string) => {
    setDepartmentId(nextDepartmentId);
    setDoctorId("");
    setSelectedSlot(null);
    setErrors((prev) => ({ ...prev, departmentId: undefined, doctorId: undefined, slot: undefined }));
  };

  const handleDoctorChange = (nextDoctorId: string) => {
    setDoctorId(nextDoctorId);
    setSelectedSlot(null);
    setErrors((prev) => ({ ...prev, doctorId: undefined, slot: undefined }));
  };

  const handleDateChange = (nextDate: string) => {
    setAppointmentDate(nextDate);
    setSelectedSlot(null);
    setErrors((prev) => ({ ...prev, appointmentDate: undefined, slot: undefined }));
  };

  const validate = (): FormErrors => {
    const nextErrors: FormErrors = {};
    if (!patientId) nextErrors.patientId = "Please select a patient.";
    if (!departmentId) nextErrors.departmentId = "Please choose a department.";
    if (!doctorId) nextErrors.doctorId = "Please choose a doctor.";
    if (!appointmentDate) nextErrors.appointmentDate = "Please pick an appointment date.";
    if (!selectedSlot) nextErrors.slot = "Please choose an available time slot.";
    return nextErrors;
  };

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    bookingMutation.reset();

    const nextErrors = validate();
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0 || !selectedSlot) return;

    bookingMutation.mutate({
      patientId,
      departmentId,
      doctorId,
      appointmentDate,
      slotStart: selectedSlot.startTime,
      slotEnd: selectedSlot.endTime,
      urgency,
      notes,
    });
  };

  const handleBookAnother = () => {
    setConfirmed(null);
    setPatientId("");
    setDepartmentId("");
    setDoctorId("");
    setAppointmentDate(DEFAULT_TODAY);
    setSelectedSlot(null);
    setUrgency("routine");
    setNotes("");
    setErrors({});
    bookingMutation.reset();
  };

  if (confirmed) {
    return (
      <div className="mx-auto max-w-2xl space-y-6">
        <Alert tone="success" title="Appointment booked successfully">
          Confirmation code <strong>{confirmed.confirmationCode}</strong> has been created.
          {confirmed.sourceMode === "mock" &&
            " (Saved in browser demo storage while backend API is disconnected.)"}
        </Alert>

        <Card>
          <CardHeader className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="flex h-11 w-11 items-center justify-center rounded-full bg-[var(--status-success-bg)] text-[var(--status-success)]">
                  <CheckCircle2 className="h-6 w-6" aria-hidden="true" />
                </span>
                <div>
                  <CardTitle>Booking Confirmation</CardTitle>
                  <CardDescription>Reference: {confirmed.confirmationCode}</CardDescription>
                </div>
              </div>
              <StatusBadge status={confirmed.status} />
            </div>
          </CardHeader>

          <CardContent className="space-y-4">
            <div className="grid gap-4 rounded-xl border border-surface-slate/70 bg-surface-canvas/60 p-4 sm:grid-cols-2">
              <div>
                <p className="text-xs text-text-subtle">Patient</p>
                <p className="font-semibold text-text-primary">{confirmed.patientName}</p>
                <p className="text-xs text-text-muted">{confirmed.patientMrn}</p>
              </div>
              <div>
                <p className="text-xs text-text-subtle">Department</p>
                <p className="font-semibold text-text-primary">{confirmed.departmentName}</p>
                <p className="text-xs text-text-muted">{confirmed.roomNumber}</p>
              </div>
              <div>
                <p className="text-xs text-text-subtle">Doctor</p>
                <p className="font-semibold text-text-primary">{confirmed.doctorName}</p>
              </div>
              <div>
                <p className="text-xs text-text-subtle">Date &amp; Time</p>
                <p className="font-semibold text-text-primary">{confirmed.appointmentDate}</p>
                <p className="text-xs text-text-muted">
                  {confirmed.slotStart} – {confirmed.slotEnd}
                </p>
              </div>
              <div>
                <p className="text-xs text-text-subtle">Urgency</p>
                <div className="mt-1">
                  <StatusBadge status={confirmed.urgency} size="sm" />
                </div>
              </div>
              {confirmed.notes && (
                <div>
                  <p className="text-xs text-text-subtle">Notes</p>
                  <p className="text-sm text-text-body">{confirmed.notes}</p>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-2">
              <Button type="button" onClick={handleBookAnother}>
                Book Another Appointment
              </Button>
              <Link
                href="/reception/check-in"
                className="inline-flex h-10 items-center justify-center rounded-xl border border-surface-slate bg-surface-card px-4 text-sm font-medium text-text-primary transition-colors hover:bg-surface-mist"
              >
                Go to Reception Check-in
              </Link>
              <Link
                href="/queue"
                className="inline-flex h-10 items-center justify-center rounded-xl border border-surface-slate bg-surface-card px-4 text-sm font-medium text-text-primary transition-colors hover:bg-surface-mist"
              >
                View Live Queue
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-sm text-text-muted">
            Select a patient, department, doctor, date, and available time slot to schedule a visit.
          </p>
        </div>
        {isMockMode && (
          <StatusBadge tone="warning" dot>
            Mock Data Mode
          </StatusBadge>
        )}
      </div>

      {isMockMode && (
        <Alert tone="info" title="Working with mock clinic data">
          The backend scheduling API is not connected yet. Bookings are saved in your browser
          session so you can test Reception Check-in and the Live Queue Board end to end.
        </Alert>
      )}

      {bookingMutation.isError && (
        <Alert tone="danger" title="Could not book appointment">
          {bookingMutation.error instanceof Error
            ? bookingMutation.error.message
            : "Something went wrong. Please try again."}
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Appointment Details</CardTitle>
            <CardDescription>Fields marked with * are required.</CardDescription>
          </CardHeader>

          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-5" noValidate>
              <div className="grid gap-5 sm:grid-cols-2">
                <FormField
                  label="Patient"
                  htmlFor="book-patient"
                  required
                  error={errors.patientId}
                  hint="Select a registered patient (by name and MRN)."
                >
                  <Select
                    id="book-patient"
                    value={patientId}
                    hasError={Boolean(errors.patientId)}
                    placeholder={patientsQuery.isLoading ? "Loading patients..." : "Select patient"}
                    disabled={patientsQuery.isLoading}
                    onChange={(e) => {
                      setPatientId(e.target.value);
                      setErrors((prev) => ({ ...prev, patientId: undefined }));
                    }}
                    options={patients.map((p) => ({
                      value: p.id,
                      label: `${p.fullName} (${p.mrn})`,
                    }))}
                  />
                </FormField>

                <FormField
                  label="Department"
                  htmlFor="book-department"
                  required
                  error={errors.departmentId}
                >
                  <Select
                    id="book-department"
                    value={departmentId}
                    hasError={Boolean(errors.departmentId)}
                    placeholder={
                      departmentsQuery.isLoading ? "Loading departments..." : "Select department"
                    }
                    disabled={departmentsQuery.isLoading}
                    onChange={(e) => handleDepartmentChange(e.target.value)}
                    options={departments.map((d) => ({
                      value: d.id,
                      label: `${d.name} (${d.code})`,
                    }))}
                  />
                </FormField>

                <FormField label="Doctor" htmlFor="book-doctor" required error={errors.doctorId}>
                  <Select
                    id="book-doctor"
                    value={doctorId}
                    hasError={Boolean(errors.doctorId)}
                    placeholder={
                      !departmentId
                        ? "Select a department first"
                        : doctorsQuery.isLoading
                          ? "Loading doctors..."
                          : "Select doctor"
                    }
                    disabled={!departmentId || doctorsQuery.isLoading}
                    onChange={(e) => handleDoctorChange(e.target.value)}
                    options={doctors.map((d) => ({
                      value: d.id,
                      label: `${d.fullName} — ${d.roomNumber}`,
                    }))}
                  />
                </FormField>

                <FormField
                  label="Appointment Date"
                  htmlFor="book-date"
                  required
                  error={errors.appointmentDate}
                >
                  <Input
                    id="book-date"
                    type="date"
                    min={DEFAULT_TODAY}
                    value={appointmentDate}
                    hasError={Boolean(errors.appointmentDate)}
                    onChange={(e) => handleDateChange(e.target.value)}
                  />
                </FormField>
              </div>

              <FormField label="Available Time Slots" required error={errors.slot}>
                {!doctorId || !appointmentDate ? (
                  <p className="rounded-xl border border-dashed border-surface-slate bg-surface-canvas/60 px-4 py-5 text-center text-sm text-text-muted">
                    Choose a doctor and date to see available time slots.
                  </p>
                ) : slotsQuery.isLoading ? (
                  <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                    {Array.from({ length: 8 }).map((_, idx) => (
                      <Skeleton key={idx} className="h-11 w-full rounded-xl" />
                    ))}
                  </div>
                ) : slots.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-surface-slate bg-surface-canvas/60 px-4 py-5 text-center text-sm text-text-muted">
                    No slots found for this doctor and date. Please choose another date.
                  </p>
                ) : (
                  <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                    {slots.map((slot) => {
                      const isSelected = selectedSlot?.id === slot.id;
                      return (
                        <button
                          key={slot.id}
                          type="button"
                          disabled={!slot.isAvailable}
                          onClick={() => {
                            setSelectedSlot(slot);
                            setErrors((prev) => ({ ...prev, slot: undefined }));
                          }}
                          className={cn(
                            "flex flex-col items-center justify-center rounded-xl border px-3 py-2.5 text-sm font-medium transition-all",
                            !slot.isAvailable &&
                              "cursor-not-allowed border-surface-slate/60 bg-surface-mist/70 text-text-subtle line-through",
                            slot.isAvailable &&
                              !isSelected &&
                              "cursor-pointer border-surface-slate bg-surface-card text-text-primary hover:border-brand-primary hover:bg-brand-tint/50",
                            isSelected &&
                              "cursor-pointer border-brand-primary bg-brand-primary text-white shadow-sm",
                          )}
                        >
                          <span>{slot.startTime}</span>
                          <span
                            className={cn(
                              "text-[11px]",
                              isSelected ? "text-white/85" : "text-text-subtle",
                            )}
                          >
                            {slot.isAvailable ? slot.endTime : "Booked"}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                )}
              </FormField>

              <div className="grid gap-5 sm:grid-cols-2">
                <FormField
                  label="Visit Urgency"
                  htmlFor="book-urgency"
                  hint="Emergency patients are prioritized first in the queue."
                >
                  <Select
                    id="book-urgency"
                    value={urgency}
                    onChange={(e) => setUrgency(e.target.value as UrgencyLevel)}
                    options={[
                      { value: "routine", label: "Routine" },
                      { value: "same_day", label: "Same-day" },
                      { value: "emergency", label: "Emergency" },
                    ]}
                  />
                </FormField>
              </div>

              <FormField
                label="Appointment Notes (optional)"
                htmlFor="book-notes"
                hint="Brief reason for visit or special notes for reception."
              >
                <Textarea
                  id="book-notes"
                  rows={3}
                  value={notes}
                  placeholder="e.g. Follow-up check, persistent cough for 3 days..."
                  onChange={(e) => setNotes(e.target.value)}
                />
              </FormField>

              <div className="flex flex-wrap items-center justify-end gap-3 pt-2">
                <Button type="submit" disabled={bookingMutation.isPending}>
                  {bookingMutation.isPending ? "Booking..." : "Confirm Appointment"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        {/* Live Summary Card */}
        <Card className="h-fit">
          <CardHeader>
            <CardTitle>Booking Summary</CardTitle>
            <CardDescription>Review your selections before confirming.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 text-sm">
            <div className="flex items-start gap-3">
              <User className="mt-0.5 h-4 w-4 shrink-0 text-brand-primary" aria-hidden="true" />
              <div>
                <p className="text-xs text-text-subtle">Patient</p>
                <p className="font-medium text-text-primary">
                  {selectedPatient ? selectedPatient.fullName : "Not selected yet"}
                </p>
                {selectedPatient && (
                  <p className="text-xs text-text-muted">{selectedPatient.mrn}</p>
                )}
              </div>
            </div>

            <div className="flex items-start gap-3">
              <Stethoscope
                className="mt-0.5 h-4 w-4 shrink-0 text-brand-primary"
                aria-hidden="true"
              />
              <div>
                <p className="text-xs text-text-subtle">Department &amp; Doctor</p>
                <p className="font-medium text-text-primary">
                  {selectedDepartment ? selectedDepartment.name : "Not selected yet"}
                </p>
                {selectedDoctor && (
                  <p className="text-xs text-text-muted">
                    {selectedDoctor.fullName} • {selectedDoctor.roomNumber}
                  </p>
                )}
              </div>
            </div>

            <div className="flex items-start gap-3">
              <Calendar className="mt-0.5 h-4 w-4 shrink-0 text-brand-primary" aria-hidden="true" />
              <div>
                <p className="text-xs text-text-subtle">Date</p>
                <p className="font-medium text-text-primary">{appointmentDate || "Not chosen"}</p>
              </div>
            </div>

            <div className="flex items-start gap-3">
              <Clock className="mt-0.5 h-4 w-4 shrink-0 text-brand-primary" aria-hidden="true" />
              <div>
                <p className="text-xs text-text-subtle">Time Slot</p>
                <p className="font-medium text-text-primary">
                  {selectedSlot
                    ? `${selectedSlot.startTime} – ${selectedSlot.endTime}`
                    : "Not chosen"}
                </p>
              </div>
            </div>

            <div className="border-t border-surface-mist pt-3">
              <p className="mb-1.5 text-xs text-text-subtle">Urgency</p>
              <StatusBadge status={urgency} size="sm" />
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}