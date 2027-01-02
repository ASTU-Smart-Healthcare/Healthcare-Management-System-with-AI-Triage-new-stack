"use client";

import { useQuery } from "@tanstack/react-query";
import { CalendarCheck, ClipboardList, ExternalLink, LogIn, UserPlus } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useState } from "react";

import {
  Alert,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DataTable,
  EmptyState,
  Modal,
  Spinner,
  StatCard,
  StatusBadge,
  Tabs,
  type DataTableColumn,
} from "@/components/ui";
import { useAuth } from "@/features/auth/AuthContext";
import {
  fetchMyAppointments,
  fetchMyProfile,
  fetchMyVisitDetail,
  fetchMyVisits,
  type AppointmentScope,
  type PatientAppointment,
  type PatientVisit,
} from "./portalApi";
import { VisitSummaryView } from "./VisitSummaryView";

function formatDateTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function PatientPortalPage() {
  const t = useTranslations("portal");
  const { accessToken, isAuthenticated } = useAuth();
  const [scope, setScope] = useState<AppointmentScope>("upcoming");
  const [selectedVisitId, setSelectedVisitId] = useState<string | null>(null);

  const profileQuery = useQuery({
    queryKey: ["portal-profile", accessToken],
    queryFn: () => fetchMyProfile(accessToken!),
    enabled: Boolean(accessToken),
  });

  const appointmentsQuery = useQuery({
    queryKey: ["portal-appointments", accessToken, scope],
    queryFn: () => fetchMyAppointments(accessToken!, scope),
    enabled: Boolean(accessToken),
  });

  const visitsQuery = useQuery({
    queryKey: ["portal-visits", accessToken],
    queryFn: () => fetchMyVisits(accessToken!),
    enabled: Boolean(accessToken),
  });

  const visitDetailQuery = useQuery({
    queryKey: ["portal-visit-detail", accessToken, selectedVisitId],
    queryFn: () => fetchMyVisitDetail(accessToken!, selectedVisitId!),
    enabled: Boolean(accessToken && selectedVisitId),
  });

  if (!isAuthenticated || !accessToken) {
    return (
      <div className="mx-auto max-w-2xl py-10">
        <Card>
          <CardHeader>
            <CardTitle>{t("title")}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <Alert tone="info" title={t("signInRequiredTitle")}>
              {t("signInRequiredDesc")}
            </Alert>
            <Link href="/login">
              <Button>
                <LogIn className="h-4 w-4" />
                {t("goToLogin")}
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  const profileData = profileQuery.data;
  const appointments = appointmentsQuery.data?.page.items ?? [];
  const visits = visitsQuery.data?.page.items ?? [];
  const isMock =
    profileData?.source === "mock" ||
    appointmentsQuery.data?.source === "mock" ||
    visitsQuery.data?.source === "mock";

  const appointmentColumns: DataTableColumn<PatientAppointment>[] = [
    {
      key: "scheduled_at",
      header: t("scheduledAt"),
      sortValue: (row) => row.scheduled_at,
      cell: (row) => (
        <span className="font-medium text-slate-900">{formatDateTime(row.scheduled_at)}</span>
      ),
    },
    {
      key: "department",
      header: t("department"),
      cell: (row) => (
        <span>
          {row.department.name}{" "}
          <span className="text-xs text-slate-400">({row.department.code})</span>
        </span>
      ),
    },
    {
      key: "doctor",
      header: t("doctor"),
      cell: (row) => row.doctor.name ?? row.doctor.user_id,
    },
    {
      key: "source",
      header: t("source"),
      cell: (row) => <StatusBadge status={row.source} />,
    },
    {
      key: "status",
      header: t("status"),
      cell: (row) => <StatusBadge status={row.status} />,
    },
  ];

  const visitColumns: DataTableColumn<PatientVisit>[] = [
    {
      key: "visit_date",
      header: t("visitDate"),
      sortValue: (row) => row.visit_date,
      cell: (row) => (
        <span className="font-medium text-slate-900">{formatDateTime(row.visit_date)}</span>
      ),
    },
    {
      key: "department",
      header: t("department"),
      cell: (row) => (row.department ? row.department.name : "—"),
    },
    {
      key: "chief_complaint",
      header: t("chiefComplaint"),
      cell: (row) => (
        <span className="line-clamp-1 max-w-xs text-slate-700">
          {row.chief_complaint || "—"}
        </span>
      ),
    },
    {
      key: "status",
      header: t("status"),
      cell: (row) => <StatusBadge status={row.status} />,
    },
    {
      key: "actions",
      header: "",
      align: "right",
      cell: (row) => (
        <div className="flex items-center justify-end gap-2">
          <Button size="sm" variant="secondary" onClick={() => setSelectedVisitId(row.id)}>
            {t("viewSummary")}
          </Button>
          <Link href={`/portal/visits/${row.id}`}>
            <Button size="sm" variant="ghost" aria-label={t("openFullPage")}>
              <ExternalLink className="h-3.5 w-3.5" />
            </Button>
          </Link>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">{t("title")}</h1>
          <p className="mt-1 text-sm text-slate-600">{t("subtitle")}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link href="/triage">
            <Button variant="secondary" size="sm">
              {t("startTriage")}
            </Button>
          </Link>
          <Link href="/appointments/book">
            <Button size="sm">
              <CalendarCheck className="h-4 w-4" />
              {t("bookAppointment")}
            </Button>
          </Link>
        </div>
      </div>

      {isMock && (
        <Alert tone="warning" title={t("mockNoticeTitle")}>
          {t("mockNoticeDesc")}
        </Alert>
      )}

      {profileData?.notRegistered && (
        <Alert tone="info" title={t("notRegisteredTitle")}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>{t("notRegisteredDesc")}</span>
            <Link href="/register">
              <Button size="sm">
                <UserPlus className="h-4 w-4" />
                {t("registerNow")}
              </Button>
            </Link>
          </div>
        </Alert>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label={t("mrnLabel")}
          value={profileData?.profile?.mrn ?? "—"}
          hint={
            profileData?.profile
              ? `${profileData.profile.first_name} ${profileData.profile.father_name}`
              : t("noRecordYet")
          }
          icon={<ClipboardList className="h-5 w-5" />}
        />
        <StatCard
          label={t("appointmentsCount")}
          value={appointmentsQuery.data?.page.total ?? 0}
          hint={t(`scope_${scope}`)}
          icon={<CalendarCheck className="h-5 w-5" />}
        />
        <StatCard
          label={t("visitsCount")}
          value={visitsQuery.data?.page.total ?? 0}
          hint={t("visitsCountHint")}
          icon={<ClipboardList className="h-5 w-5" />}
        />
      </div>

      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>{t("myAppointments")}</CardTitle>
          </div>
          <Tabs
            value={scope}
            onChange={(val) => setScope(val as AppointmentScope)}
            items={[
              { value: "upcoming", label: t("scope_upcoming") },
              { value: "previous", label: t("scope_previous") },
              { value: "all", label: t("scope_all") },
            ]}
          />
        </CardHeader>
        <CardContent>
          {appointmentsQuery.isLoading ? (
            <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
              <Spinner />
              {t("loadingAppointments")}
            </div>
          ) : appointments.length === 0 ? (
            <EmptyState
              title={t("noAppointmentsTitle")}
              description={t("noAppointmentsDesc")}
              action={
                <Link href="/appointments/book">
                  <Button size="sm">{t("bookAppointment")}</Button>
                </Link>
              }
            />
          ) : (
            <DataTable<PatientAppointment>
              columns={appointmentColumns}
              data={appointments}
              getRowKey={(row) => row.id}
            />
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>{t("myVisits")}</CardTitle>
        </CardHeader>
        <CardContent>
          {visitsQuery.isLoading ? (
            <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
              <Spinner />
              {t("loadingVisits")}
            </div>
          ) : visits.length === 0 ? (
            <EmptyState title={t("noVisitsTitle")} description={t("noVisitsDesc")} />
          ) : (
            <DataTable<PatientVisit>
              columns={visitColumns}
              data={visits}
              getRowKey={(row) => row.id}
            />
          )}
        </CardContent>
      </Card>

      <Modal
        open={Boolean(selectedVisitId)}
        onClose={() => setSelectedVisitId(null)}
        title={t("visitSummaryTitle")}
        size="lg"
      >
        {visitDetailQuery.isLoading ? (
          <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
            <Spinner />
            {t("loadingVisitDetail")}
          </div>
        ) : visitDetailQuery.data?.visit ? (
          <VisitSummaryView visit={visitDetailQuery.data.visit} />
        ) : (
          <EmptyState title={t("visitNotFound")} />
        )}
      </Modal>
    </div>
  );
}
