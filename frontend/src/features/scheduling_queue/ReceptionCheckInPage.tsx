"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Clock, Search, UserCheck, UserPlus } from "lucide-react";
import Link from "next/link";
import { useMemo, useState, type FormEvent } from "react";

import {
  Alert,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  FormField,
  Input,
  Select,
  Skeleton,
  StatusBadge,
  Textarea,
} from "@/components/ui";
import { cn } from "@/lib/utils";
import {
  checkInBookedAppointment,
  checkInWalkIn,
  fetchAppointments,
  fetchDepartments,
  fetchDoctors,
  fetchPatients,
} from "./api";
import type { AppointmentRecord, CheckInResult, UrgencyLevel } from "./types";

type CheckInMode = "booked" | "walk_in";

interface WalkInErrors {
  departmentId?: string;
  doctorId?: string;
}

export function ReceptionCheckInPage() {
  const queryClient = useQueryClient();

  const [mode, setMode] = useState<CheckInMode>("booked");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedPatientId, setSelectedPatientId] = useState<string>("");
  const [lastCheckIn, setLastCheckIn] = useState<CheckInResult | null>(null);

  // Walk-in form state
  const [walkInDepartmentId, setWalkInDepartmentId] = useState("");
  const [walkInDoctorId, setWalkInDoctorId] = useState("");
  const [walkInUrgency, setWalkInUrgency] = useState<UrgencyLevel>("routine");
  const [walkInNotes, setWalkInNotes] = useState("");
  const [walkInErrors, setWalkInErrors] = useState<WalkInErrors>({});

  const patientsQuery = useQuery({
    queryKey: ["scheduling", "patients", searchQuery],
    queryFn: () => fetchPatients(searchQuery),
  });

  const appointmentsQuery = useQuery({
    queryKey: ["scheduling", "appointments"],
    queryFn: fetchAppointments,
  });

  const departmentsQuery = useQuery({
    queryKey: ["scheduling", "departments"],
    queryFn: fetchDepartments,
  });

  const walkInDoctorsQuery = useQuery({
    queryKey: ["scheduling", "doctors", walkInDepartmentId],
    queryFn: () => fetchDoctors(walkInDepartmentId),
    enabled: Boolean(walkInDepartmentId),
  });

  const bookedCheckInMutation = useMutation({
    mutationFn: checkInBookedAppointment,
    onSuccess: (result) => {
      setLastCheckIn(result);
      queryClient.invalidateQueries({ queryKey: ["scheduling", "appointments"] });
      queryClient.invalidateQueries({ queryKey: ["scheduling", "queue"] });
    },
  });

  const walkInMutation = useMutation({
    mutationFn: checkInWalkIn,
    onSuccess: (result) => {
      setLastCheckIn(result);
      setWalkInDepartmentId("");
      setWalkInDoctorId("");
      setWalkInUrgency("routine");
      setWalkInNotes("");
      setWalkInErrors({});
      queryClient.invalidateQueries({ queryKey: ["scheduling", "queue"] });
    },
  });

  const patients = useMemo(() => patientsQuery.data?.items ?? [], [patientsQuery.data]);
  const appointments = useMemo(
    () => appointmentsQuery.data?.items ?? [],
    [appointmentsQuery.data],
  );
  const departments = departmentsQuery.data?.items ?? [];
  const walkInDoctors = walkInDoctorsQuery.data?.items ?? [];

  const isMockMode =
    patientsQuery.data?.sourceMode === "mock" ||
    appointmentsQuery.data?.sourceMode === "mock" ||
    lastCheckIn?.sourceMode === "mock";

  const selectedPatient = useMemo(
    () => patients.find((p) => p.id === selectedPatientId) ?? null,
    [patients, selectedPatientId],
  );

  const patientAppointments = useMemo((): AppointmentRecord[] => {
    if (!selectedPatientId) return [];
    return appointments.filter((appt) => appt.patientId === selectedPatientId);
  }, [appointments, selectedPatientId]);

  const upcomingBooked = useMemo(
    () => appointments.filter((appt) => appt.status === "booked"),
    [appointments],
  );

  const activeError =
    (bookedCheckInMutation.isError && bookedCheckInMutation.error) ||
    (walkInMutation.isError && walkInMutation.error) ||
    null;

  const handleSelectPatient = (patientId: string) => {
    setSelectedPatientId(patientId);
    setLastCheckIn(null);
    bookedCheckInMutation.reset();
    walkInMutation.reset();
    setWalkInErrors({});
  };

  const handleBookedCheckIn = (appointmentId: string) => {
    setLastCheckIn(null);
    walkInMutation.reset();
    bookedCheckInMutation.mutate(appointmentId);
  };

  const handleWalkInSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedPatientId) return;

    const nextErrors: WalkInErrors = {};
    if (!walkInDepartmentId) nextErrors.departmentId = "Please choose a department.";
    if (!walkInDoctorId) nextErrors.doctorId = "Please choose a doctor.";
    setWalkInErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setLastCheckIn(null);
    bookedCheckInMutation.reset();
    walkInMutation.mutate({
      patientId: selectedPatientId,
      departmentId: walkInDepartmentId,
      doctorId: walkInDoctorId,
      urgency: walkInUrgency,
      notes: walkInNotes,
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-text-muted">
          Search arriving patients, check in booked appointments, or register walk-in arrivals.
        </p>
        {isMockMode && (
          <StatusBadge tone="warning" dot>
            Mock Data Mode
          </StatusBadge>
        )}
      </div>

      {isMockMode && (
        <Alert tone="info" title="Working with mock clinic data">
          Appointments booked on /appointments/book appear here automatically, and check-ins add
          patients straight into the Live Queue Board.
        </Alert>
      )}

      {activeError && (
        <Alert tone="danger" title="Check-in failed">
          {activeError instanceof Error ? activeError.message : "Please try again."}
        </Alert>
      )}

      {lastCheckIn && (
        <Alert
          tone="success"
          title={`Check-in confirmed — Queue Number ${lastCheckIn.queueEntry.queueNumber}`}
          onDismiss={() => setLastCheckIn(null)}
          action={
            <Link
              href="/queue"
              className="inline-flex h-8 items-center justify-center rounded-lg border border-[var(--status-success-border)] bg-white px-3 text-xs font-semibold text-[var(--status-success)] hover:bg-[var(--status-success-bg)]"
            >
              Open Live Queue Board
            </Link>
          }
        >
          <strong>{lastCheckIn.queueEntry.patientName}</strong> ({lastCheckIn.queueEntry.patientMrn}
          ) is now in the queue as <strong>waiting</strong> for{" "}
          <strong>{lastCheckIn.queueEntry.doctorName}</strong> (
          {lastCheckIn.queueEntry.roomNumber}).
          {lastCheckIn.appointment && (
            <> Appointment {lastCheckIn.appointment.confirmationCode} is now checked in.</>
          )}
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Left: Patient Search */}
        <Card className="lg:col-span-1">
          <CardHeader>
            <CardTitle>Find Patient</CardTitle>
            <CardDescription>Search by name, MRN, or phone number.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Input
              aria-label="Search patients"
              placeholder="e.g. Abebe, MRN-2027, 91 123..."
              value={searchQuery}
              leftIcon={<Search />}
              onChange={(e) => setSearchQuery(e.target.value)}
            />

            {patientsQuery.isLoading ? (
              <div className="space-y-2.5">
                {Array.from({ length: 4 }).map((_, idx) => (
                  <Skeleton key={idx} className="h-16 w-full rounded-xl" />
                ))}
              </div>
            ) : patients.length === 0 ? (
              <EmptyState
                title="No matching patients"
                description="Try searching with a different name, MRN, or phone number."
              />
            ) : (
              <ul className="space-y-2">
                {patients.map((patient) => {
                  const isSelected = patient.id === selectedPatientId;
                  const hasBooked = appointments.some(
                    (a) => a.patientId === patient.id && a.status === "booked",
                  );

                  return (
                    <li key={patient.id}>
                      <button
                        type="button"
                        onClick={() => handleSelectPatient(patient.id)}
                        className={cn(
                          "w-full rounded-xl border p-3 text-left transition-all cursor-pointer",
                          isSelected
                            ? "border-brand-primary bg-brand-tint/60 shadow-sm"
                            : "border-surface-slate bg-surface-card hover:border-brand-primary/50 hover:bg-surface-canvas",
                        )}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <p className="truncate text-sm font-semibold text-text-primary">
                              {patient.fullName}
                            </p>
                            <p className="text-xs text-text-muted">{patient.mrn}</p>
                            <p className="text-xs text-text-subtle">{patient.phone}</p>
                          </div>
                          {hasBooked && (
                            <StatusBadge status="booked" size="sm">
                              Booked
                            </StatusBadge>
                          )}
                        </div>
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </CardContent>
        </Card>

        {/* Right: Selected Patient Details + Check-in Action */}
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <CardTitle>
                    {selectedPatient ? selectedPatient.fullName : "Patient Check-in"}
                  </CardTitle>
                  <CardDescription>
                    {selectedPatient
                      ? `${selectedPatient.mrn} • ${selectedPatient.phone} • ${selectedPatient.ageYears} yrs (${selectedPatient.sex})`
                      : "Select a patient from the search list on the left to check them in."}
                  </CardDescription>
                </div>

                {selectedPatient && (
                  <div className="inline-flex rounded-xl border border-surface-slate bg-surface-canvas p-1">
                    <button
                      type="button"
                      onClick={() => setMode("booked")}
                      className={cn(
                        "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer",
                        mode === "booked"
                          ? "bg-brand-primary text-white"
                          : "text-text-muted hover:text-text-primary",
                      )}
                    >
                      <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                      Booked
                    </button>
                    <button
                      type="button"
                      onClick={() => setMode("walk_in")}
                      className={cn(
                        "inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer",
                        mode === "walk_in"
                          ? "bg-brand-primary text-white"
                          : "text-text-muted hover:text-text-primary",
                      )}
                    >
                      <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
                      Walk-in
                    </button>
                  </div>
                )}
              </div>
            </CardHeader>

            <CardContent>
              {!selectedPatient ? (
                <EmptyState
                  icon={<UserCheck />}
                  title="No patient selected"
                  description="Choose a patient on the left to view their appointments or register a walk-in visit."
                />
              ) : mode === "booked" ? (
                patientAppointments.length === 0 ? (
                  <EmptyState
                    icon={<Clock />}
                    title="No booked appointments found"
                    description={`${selectedPatient.fullName} does not have any appointments yet. You can check them in as a walk-in instead.`}
                    action={
                      <Button type="button" onClick={() => setMode("walk_in")}>
                        Switch to Walk-in Check-in
                      </Button>
                    }
                  />
                ) : (
                  <div className="space-y-3">
                    {patientAppointments.map((appt) => (
                      <div
                        key={appt.id}
                        className="flex flex-col gap-4 rounded-xl border border-surface-slate bg-surface-canvas/50 p-4 sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div className="space-y-1.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-sm font-bold text-text-primary">
                              {appt.confirmationCode}
                            </span>
                            <StatusBadge status={appt.status} size="sm" />
                            <StatusBadge status={appt.urgency} size="sm" />
                          </div>
                          <p className="text-sm font-medium text-text-primary">
                            {appt.departmentName} — {appt.doctorName} ({appt.roomNumber})
                          </p>
                          <p className="text-xs text-text-muted">
                            {appt.appointmentDate} • {appt.slotStart} – {appt.slotEnd}
                          </p>
                          {appt.notes && (
                            <p className="text-xs text-text-subtle">Notes: {appt.notes}</p>
                          )}
                          {appt.queueNumber && (
                            <div className="flex items-center gap-2 pt-1 text-xs font-medium text-[var(--status-success)]">
                              <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                              Assigned Queue Number: <strong>{appt.queueNumber}</strong>
                            </div>
                          )}
                        </div>

                        <div className="shrink-0">
                          {appt.status === "booked" ? (
                            <Button
                              type="button"
                              disabled={bookedCheckInMutation.isPending}
                              onClick={() => handleBookedCheckIn(appt.id)}
                            >
                              {bookedCheckInMutation.isPending ? "Checking in..." : "Check In"}
                            </Button>
                          ) : (
                            <StatusBadge status={appt.status} />
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )
              ) : (
                <form onSubmit={handleWalkInSubmit} className="space-y-4" noValidate>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <FormField
                      label="Department"
                      htmlFor="walkin-department"
                      required
                      error={walkInErrors.departmentId}
                    >
                      <Select
                        id="walkin-department"
                        value={walkInDepartmentId}
                        hasError={Boolean(walkInErrors.departmentId)}
                        placeholder="Select department"
                        onChange={(e) => {
                          setWalkInDepartmentId(e.target.value);
                          setWalkInDoctorId("");
                          setWalkInErrors({});
                        }}
                        options={departments.map((d) => ({
                          value: d.id,
                          label: `${d.name} (${d.code})`,
                        }))}
                      />
                    </FormField>

                    <FormField
                      label="Doctor"
                      htmlFor="walkin-doctor"
                      required
                      error={walkInErrors.doctorId}
                    >
                      <Select
                        id="walkin-doctor"
                        value={walkInDoctorId}
                        hasError={Boolean(walkInErrors.doctorId)}
                        placeholder={
                          !walkInDepartmentId ? "Select a department first" : "Select doctor"
                        }
                        disabled={!walkInDepartmentId || walkInDoctorsQuery.isLoading}
                        onChange={(e) => {
                          setWalkInDoctorId(e.target.value);
                          setWalkInErrors((prev) => ({ ...prev, doctorId: undefined }));
                        }}
                        options={walkInDoctors.map((d) => ({
                          value: d.id,
                          label: `${d.fullName} — ${d.roomNumber}`,
                        }))}
                      />
                    </FormField>
                  </div>

                  <FormField
                    label="Urgency"
                    htmlFor="walkin-urgency"
                    hint="Higher urgency patients are placed ahead in the priority queue."
                  >
                    <Select
                      id="walkin-urgency"
                      value={walkInUrgency}
                      onChange={(e) => setWalkInUrgency(e.target.value as UrgencyLevel)}
                      options={[
                        { value: "routine", label: "Routine" },
                        { value: "same_day", label: "Same-day" },
                        { value: "emergency", label: "Emergency" },
                      ]}
                    />
                  </FormField>

                  <FormField label="Arrival Notes (optional)" htmlFor="walkin-notes">
                    <Textarea
                      id="walkin-notes"
                      rows={3}
                      value={walkInNotes}
                      placeholder="Brief reason for walk-in visit..."
                      onChange={(e) => setWalkInNotes(e.target.value)}
                    />
                  </FormField>

                  <div className="flex justify-end">
                    <Button type="submit" disabled={walkInMutation.isPending}>
                      {walkInMutation.isPending ? "Checking in..." : "Check In Walk-in"}
                    </Button>
                  </div>
                </form>
              )}
            </CardContent>
          </Card>

          {/* Quick list of waiting booked appointments */}
          <Card>
            <CardHeader>
              <CardTitle>Pending Booked Arrivals ({upcomingBooked.length})</CardTitle>
              <CardDescription>
                Appointments currently in booked status waiting to check in.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {appointmentsQuery.isLoading ? (
                <Skeleton className="h-24 w-full rounded-xl" />
              ) : upcomingBooked.length === 0 ? (
                <EmptyState
                  title="All booked patients have checked in"
                  description="New bookings from /appointments/book will appear here automatically."
                />
              ) : (
                <div className="space-y-2.5">
                  {upcomingBooked.map((appt) => (
                    <div
                      key={appt.id}
                      className="flex flex-col gap-3 rounded-xl border border-surface-slate/70 bg-surface-canvas/40 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-semibold text-text-primary">
                            {appt.patientName}
                          </span>
                          <span className="text-xs text-text-subtle">{appt.patientMrn}</span>
                          <StatusBadge status={appt.urgency} size="sm" />
                        </div>
                        <p className="text-xs text-text-muted">
                          {appt.confirmationCode} • {appt.departmentName} • {appt.doctorName} •{" "}
                          {appt.appointmentDate} {appt.slotStart}
                        </p>
                      </div>
                      <Button
                        type="button"
                        disabled={bookedCheckInMutation.isPending}
                        onClick={() => handleBookedCheckIn(appt.id)}
                      >
                        Check In
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}