"use client";

import { Building2, CheckCircle2, PauseCircle, Plus, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import {
  Alert,
  Button,
  DataTable,
  FormField,
  FormModal,
  Input,
  PermissionGate,
  StatCard,
  StatusBadge,
  Tabs,
  useAccess,
  useToast,
  type DataTableColumn,
} from "@/components/ui";
import { createDepartment, fetchDepartments, type Department, type DepartmentsSource } from "./api";

const CODE_PATTERN = /^[A-Z0-9_]{2,16}$/;

export function DepartmentsPage() {
  const { toast } = useToast();
  const { isAuthenticated } = useAccess();

  const [departments, setDepartments] = useState<Department[]>([]);
  const [source, setSource] = useState<DepartmentsSource>("api");
  const [isLoading, setIsLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState<"all" | "active" | "inactive">("all");

  // Create department modal state
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const loadDepartments = useCallback(async () => {
    setIsLoading(true);
    const result = await fetchDepartments();
    setDepartments(result.items);
    setSource(result.source);
    setIsLoading(false);
  }, []);

  useEffect(() => {
    let active = true;
    fetchDepartments().then((result) => {
      if (!active) return;
      setDepartments(result.items);
      setSource(result.source);
      setIsLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

  const filteredDepartments = useMemo(() => {
    if (statusFilter === "active") return departments.filter((d) => d.is_active);
    if (statusFilter === "inactive") return departments.filter((d) => !d.is_active);
    return departments;
  }, [departments, statusFilter]);

  const activeCount = useMemo(() => departments.filter((d) => d.is_active).length, [departments]);
  const inactiveCount = departments.length - activeCount;

  const columns: DataTableColumn<Department>[] = [
    {
      key: "code",
      header: "Code",
      sortValue: (row) => row.code,
      cell: (row) => (
        <span className="inline-flex rounded-lg border border-brand-primary/20 bg-brand-tint px-2.5 py-1 text-xs font-semibold tracking-wide text-brand-primary tabular-nums">
          {row.code}
        </span>
      ),
    },
    {
      key: "name",
      header: "Department Name",
      sortValue: (row) => row.name,
      cell: (row) => <span className="font-medium text-text-primary">{row.name}</span>,
    },
    {
      key: "is_active",
      header: "Status",
      sortValue: (row) => (row.is_active ? 0 : 1),
      cell: (row) => <StatusBadge status={row.is_active ? "active" : "inactive"} />,
    },
  ];

  const handleCloseModal = () => {
    setIsCreateOpen(false);
    setCode("");
    setName("");
    setFormError(null);
  };

  const handleCreateSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const normalizedCode = code.trim().toUpperCase();
    const trimmedName = name.trim();

    if (!CODE_PATTERN.test(normalizedCode)) {
      setFormError("Code must be 2–16 uppercase letters, digits, or underscores (e.g. CARD).");
      return;
    }
    if (trimmedName.length < 2 || trimmedName.length > 100) {
      setFormError("Department name must be between 2 and 100 characters.");
      return;
    }
    if (departments.some((d) => d.code.toUpperCase() === normalizedCode)) {
      setFormError(`Department code "${normalizedCode}" already exists.`);
      return;
    }

    setFormError(null);
    setIsSubmitting(true);
    const result = await createDepartment({ code: normalizedCode, name: trimmedName });
    setDepartments((prev) => [...prev, result.item].sort((a, b) => a.name.localeCompare(b.name)));
    setIsSubmitting(false);
    handleCloseModal();
    toast({
      tone: result.source === "api" ? "success" : "info",
      title: result.source === "api" ? "Department created" : "Added in preview mode",
      description: `${result.item.name} (${result.item.code}) is now listed.`,
    });
  };

  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-6 px-6 py-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <span className="inline-flex items-center rounded-full border border-brand-primary/20 bg-brand-tint px-3 py-1 text-xs font-medium text-brand-primary">
            Admin Configuration
          </span>
          <h1 className="mt-3 text-3xl font-bold tracking-[-0.025em] text-text-primary">
            Departments
          </h1>
          <p className="mt-1.5 max-w-2xl text-sm text-text-muted">
            Manage clinic departments used by triage routing, doctor schedules, and visits.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            variant="outline"
            leftIcon={<RefreshCw className="h-4 w-4" />}
            onClick={() => void loadDepartments()}
            disabled={isLoading}
          >
            Refresh
          </Button>
          {isAuthenticated ? (
            <PermissionGate permissions={["schedule.manage"]}>
              <Button leftIcon={<Plus className="h-4 w-4" />} onClick={() => setIsCreateOpen(true)}>
                New Department
              </Button>
            </PermissionGate>
          ) : (
            <Button leftIcon={<Plus className="h-4 w-4" />} onClick={() => setIsCreateOpen(true)}>
              New Department
            </Button>
          )}
        </div>
      </header>

      {source === "mock" && !isLoading && (
        <Alert tone="warning" title="Preview mode (synthetic departments)">
          Could not reach authenticated <code>GET /api/v1/admin/departments</code>. Showing sample
          records so you can test the starter UI. Changes made here stay in local page state only.
        </Alert>
      )}

      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label="Total Departments"
          value={departments.length}
          icon={<Building2 className="h-5 w-5" />}
          tone="primary"
        />
        <StatCard
          label="Active"
          value={activeCount}
          icon={<CheckCircle2 className="h-5 w-5" />}
          tone="success"
        />
        <StatCard
          label="Inactive"
          value={inactiveCount}
          icon={<PauseCircle className="h-5 w-5" />}
          tone="navy"
        />
      </section>

      <DataTable
        title="Clinic Departments"
        description="Reference list synced with /api/v1/admin/departments."
        data={filteredDepartments}
        columns={columns}
        getRowKey={(row) => row.id}
        isLoading={isLoading}
        searchable
        searchPlaceholder="Search by code or department name..."
        defaultPageSize={10}
        emptyTitle="No departments found"
        emptyDescription="Add a department or adjust the active filter."
        filters={
          <Tabs
            value={statusFilter}
            onChange={(val) => setStatusFilter(val as "all" | "active" | "inactive")}
            items={[
              { value: "all", label: "All", count: departments.length },
              { value: "active", label: "Active", count: activeCount },
              { value: "inactive", label: "Inactive", count: inactiveCount },
            ]}
          />
        }
      />

      <FormModal
        open={isCreateOpen}
        onClose={handleCloseModal}
        onSubmit={handleCreateSubmit}
        title="Create Department"
        description="Matches backend schema: uppercase code (2–16 chars) and department name."
        submitLabel="Create Department"
        isSubmitting={isSubmitting}
        error={formError}
      >
        <FormField
          label="Department code"
          htmlFor="dept-code"
          hint="Uppercase letters, digits, or underscores only (2–16 chars)."
          required
        >
          <Input
            id="dept-code"
            placeholder="e.g. ORTHO"
            maxLength={16}
            value={code}
            onChange={(event) => setCode(event.target.value.toUpperCase())}
          />
        </FormField>

        <FormField label="Department name" htmlFor="dept-name" required>
          <Input
            id="dept-name"
            placeholder="e.g. Orthopedics"
            maxLength={100}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </FormField>
      </FormModal>
    </main>
  );
}
