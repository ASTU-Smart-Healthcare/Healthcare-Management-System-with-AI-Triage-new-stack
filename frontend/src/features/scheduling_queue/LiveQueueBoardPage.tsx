"use client";

import { useQuery } from "@tanstack/react-query";
import { Activity, Clock, RefreshCw, Search, Stethoscope, Users } from "lucide-react";
import Link from "next/link";
import { useCallback, useMemo, useState } from "react";

import {
  Alert,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  Input,
  Select,
  Skeleton,
  StatusBadge,
} from "@/components/ui";
import { useVisiblePolling } from "@/features/clinical/hooks/useVisiblePolling";
import { cn } from "@/lib/utils";
import { fetchQueueBoard } from "./api";
import type { QueueBoardItem, QueueStatus } from "./types";

function formatArrivalTime(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "--:--";
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

const STATUS_META: Record<
  Exclude<QueueStatus, "done">,
  { title: string; subtitle: string; emptyText: string; badgeLabel: string }
> = {
  in_consultation: {
    title: "In Consultation",
    subtitle: "Currently being seen by a doctor",
    emptyText: "No patients are currently in consultation.",
    badgeLabel: "In Consultation",
  },
  ready_for_doctor: {
    title: "Ready for Doctor",
    subtitle: "Vitals complete — next to be called",
    emptyText: "No patients are currently waiting for a doctor.",
    badgeLabel: "Ready for Doctor",
  },
  waiting: {
    title: "Waiting",
    subtitle: "Checked in — awaiting triage / nurse vitals",
    emptyText: "No patients are currently waiting.",
    badgeLabel: "Waiting",
  },
};

function QueueEntryCard({ item }: { item: QueueBoardItem }) {
  const isEmergency = item.urgency === "emergency";
  const isActive = item.status === "in_consultation";

  return (
    <div
      className={cn(
        "rounded-2xl border p-4 transition-all",
        isActive
          ? "border-brand-primary/40 bg-brand-tint/40 shadow-sm"
          : isEmergency
            ? "border-[var(--status-danger-border)] bg-[var(--status-danger-bg)]/40"
            : "border-surface-slate bg-surface-card",
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-2xl font-extrabold tracking-tight text-text-primary">
            {item.queueNumber}
          </p>
          <p className="text-sm font-semibold text-text-primary">{item.patientName}</p>
          <p className="text-xs text-text-subtle">{item.patientMrn}</p>
        </div>
        <div className="flex flex-col items-end gap-1.5">
          <StatusBadge status={item.urgency} size="sm" />
          <span className="rounded-md bg-surface-mist px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-text-muted">
            {item.source === "walk_in" ? "Walk-in" : "Booked"}
          </span>
        </div>
      </div>

      <div className="mt-3 space-y-1 border-t border-surface-slate/60 pt-2.5 text-xs text-text-muted">
        <p className="font-medium text-text-primary">
          {item.doctorName} • {item.roomNumber}
        </p>
        <div className="flex items-center justify-between gap-2">
          <span>
            {item.departmentName} ({item.departmentCode})
          </span>
          <span className="inline-flex items-center gap-1 text-text-subtle">
            <Clock className="h-3 w-3" aria-hidden="true" />
            {formatArrivalTime(item.arrivedAt)}
          </span>
        </div>
      </div>
    </div>
  );
}

export function LiveQueueBoardPage() {
  const [departmentFilter, setDepartmentFilter] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");

  const queueQuery = useQuery({
    queryKey: ["scheduling", "queue"],
    queryFn: fetchQueueBoard,
  });

  const { refetch } = queueQuery;
  const handleAutoRefresh = useCallback(() => {
    void refetch();
  }, [refetch]);

  // Polls every 20 seconds ONLY while this browser tab is visible (SRS 4.11).
  const isTabVisible = useVisiblePolling(handleAutoRefresh, 20_000);

  const rawItems = useMemo(() => queueQuery.data?.items ?? [], [queueQuery.data]);
  const sourceMode = queueQuery.data?.sourceMode ?? "mock";

  const departments = useMemo(() => {
    const map = new Map<string, string>();
    rawItems.forEach((item) => map.set(item.departmentCode, item.departmentName));
    return Array.from(map.entries()).map(([code, name]) => ({ code, name }));
  }, [rawItems]);

  const filteredItems = useMemo(() => {
    const needle = searchQuery.trim().toLowerCase();
    return rawItems.filter((item) => {
      if (item.status === "done") return false;
      if (departmentFilter !== "all" && item.departmentCode !== departmentFilter) return false;
      if (!needle) return true;
      return (
        item.queueNumber.toLowerCase().includes(needle) ||
        item.patientName.toLowerCase().includes(needle) ||
        item.patientMrn.toLowerCase().includes(needle) ||
        item.doctorName.toLowerCase().includes(needle) ||
        item.departmentName.toLowerCase().includes(needle)
      );
    });
  }, [rawItems, departmentFilter, searchQuery]);

  const grouped = useMemo(() => {
    return {
      in_consultation: filteredItems.filter((i) => i.status === "in_consultation"),
      ready_for_doctor: filteredItems.filter((i) => i.status === "ready_for_doctor"),
      waiting: filteredItems.filter((i) => i.status === "waiting"),
    };
  }, [filteredItems]);

  const completedCount = useMemo(
    () => rawItems.filter((i) => i.status === "done").length,
    [rawItems],
  );

  const lastUpdatedLabel = queueQuery.dataUpdatedAt
    ? new Date(queueQuery.dataUpdatedAt).toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      })
    : "--:--:--";

  const columns: Array<{ key: Exclude<QueueStatus, "done">; items: QueueBoardItem[] }> = [
    { key: "in_consultation", items: grouped.in_consultation },
    { key: "ready_for_doctor", items: grouped.ready_for_doctor },
    { key: "waiting", items: grouped.waiting },
  ];

  return (
    <div className="space-y-6">
      {/* Top status bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5 text-sm text-text-muted">
          <StatusBadge tone={isTabVisible ? "success" : "neutral"} pulse={isTabVisible} size="sm">
            {isTabVisible ? "Auto-refresh: 20s" : "Refresh Paused"}
          </StatusBadge>
          <span className="text-xs text-text-subtle">Last updated: {lastUpdatedLabel}</span>
          {sourceMode === "mock" && (
            <StatusBadge tone="warning" size="sm">
              Mock Data Mode
            </StatusBadge>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            type="button"
            disabled={queueQuery.isFetching}
            onClick={() => void queueQuery.refetch()}
          >
            <RefreshCw
              className={cn("mr-1.5 h-4 w-4", queueQuery.isFetching && "animate-spin")}
              aria-hidden="true"
            />
            {queueQuery.isFetching ? "Refreshing..." : "Refresh Queue"}
          </Button>
          <Link
            href="/reception/check-in"
            className="inline-flex h-10 items-center justify-center rounded-xl border border-surface-slate bg-surface-card px-4 text-sm font-medium text-text-primary transition-colors hover:bg-surface-mist"
          >
            Reception Check-in
          </Link>
        </div>
      </div>

      {sourceMode === "mock" && (
        <Alert tone="info" title="Showing mock queue data">
          The backend queue endpoint (GET /api/v1/scheduling/queue) is not connected yet. Patients
          you check in on /reception/check-in will appear here automatically.
        </Alert>
      )}

      {queueQuery.isError && (
        <Alert tone="danger" title="Could not load live queue">
          {queueQuery.error instanceof Error
            ? queueQuery.error.message
            : "Please try refreshing the board."}
        </Alert>
      )}

      {/* Summary metric cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="flex items-center justify-between pt-5">
            <div>
              <p className="text-xs font-medium text-text-subtle">Active in Queue</p>
              <p className="mt-1 text-3xl font-bold text-text-primary">{filteredItems.length}</p>
            </div>
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-tint text-brand-primary">
              <Users className="h-5 w-5" aria-hidden="true" />
            </span>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-center justify-between pt-5">
            <div>
              <p className="text-xs font-medium text-text-subtle">In Consultation</p>
              <p className="mt-1 text-3xl font-bold text-text-primary">
                {grouped.in_consultation.length}
              </p>
            </div>
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-tint text-brand-primary">
              <Stethoscope className="h-5 w-5" aria-hidden="true" />
            </span>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-center justify-between pt-5">
            <div>
              <p className="text-xs font-medium text-text-subtle">Ready for Doctor</p>
              <p className="mt-1 text-3xl font-bold text-text-primary">
                {grouped.ready_for_doctor.length}
              </p>
            </div>
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--status-info-bg)] text-[var(--status-info)]">
              <Activity className="h-5 w-5" aria-hidden="true" />
            </span>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="flex items-center justify-between pt-5">
            <div>
              <p className="text-xs font-medium text-text-subtle">Waiting</p>
              <p className="mt-1 text-3xl font-bold text-text-primary">{grouped.waiting.length}</p>
              {completedCount > 0 && (
                <p className="text-[11px] text-text-subtle">{completedCount} completed today</p>
              )}
            </div>
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--status-warning-bg)] text-[var(--status-warning)]">
              <Clock className="h-5 w-5" aria-hidden="true" />
            </span>
          </CardContent>
        </Card>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="grid gap-4 pt-5 sm:grid-cols-2">
          <Input
            aria-label="Search queue"
            placeholder="Search queue number, patient, MRN, or doctor..."
            value={searchQuery}
            leftIcon={<Search />}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          <Select
            aria-label="Filter by department"
            value={departmentFilter}
            onChange={(e) => setDepartmentFilter(e.target.value)}
            options={[
              { value: "all", label: "All Departments" },
              ...departments.map((dept) => ({
                value: dept.code,
                label: `${dept.name} (${dept.code})`,
              })),
            ]}
          />
        </CardContent>
      </Card>

      {/* Queue Board Columns */}
      {queueQuery.isLoading ? (
        <div className="grid gap-6 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, idx) => (
            <Skeleton key={idx} className="h-72 w-full rounded-2xl" />
          ))}
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-3">
          {columns.map(({ key, items }) => {
            const meta = STATUS_META[key];
            return (
              <Card key={key} className="flex flex-col">
                <CardHeader className="pb-3">
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="text-base">{meta.title}</CardTitle>
                    <StatusBadge
                      status={key}
                      tone={key === "ready_for_doctor" ? "info" : undefined}
                      size="sm"
                    >
                      {items.length}
                    </StatusBadge>
                  </div>
                  <CardDescription>{meta.subtitle}</CardDescription>
                </CardHeader>

                <CardContent className="flex-1 space-y-3">
                  {items.length === 0 ? (
                    <EmptyState title="Empty" description={meta.emptyText} />
                  ) : (
                    items.map((item) => <QueueEntryCard key={item.queueEntryId} item={item} />)
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}