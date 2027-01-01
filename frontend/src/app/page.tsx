import {
  Activity,
  Building2,
  CalendarDays,
  ChevronRight,
  Globe,
  HeartPulse,
  ShieldCheck,
  Stethoscope,
  UserPlus,
} from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";

import { MiniCalendar } from "@/components/layout/MiniCalendar";
import { Card, StatusBadge } from "@/components/ui";

export default function HomePage() {
  const tNav = useTranslations("nav");

  const adminModules = [
    {
      href: "/admin/departments",
      title: tNav("departments"),
      subtitle: "Manage clinic units & codes",
      icon: <Building2 className="h-4 w-4" />,
      action: "Open",
    },
    {
      href: "/admin/roles",
      title: tNav("roles"),
      subtitle: "RBAC roles & access rules",
      icon: <ShieldCheck className="h-4 w-4" />,
      action: "Open",
    },
    {
      href: "/admin/schedules",
      title: tNav("schedules"),
      subtitle: "Doctor hours & slots",
      icon: <CalendarDays className="h-4 w-4" />,
      action: "Open",
    },
  ];

  return (
    <main className="mx-auto max-w-6xl">
      <div className="grid gap-6 xl:grid-cols-12">
        {/* Main Column */}
        <section className="flex flex-col gap-6 xl:col-span-7">
          {/* Two Hero Action Tiles (matching reference gradient + soft lavender pair) */}
          <div className="grid gap-4 sm:grid-cols-2">
            <Link
              href="/triage"
              className="bg-brand-gradient group relative flex min-h-[144px] flex-col justify-between overflow-hidden rounded-2xl p-5 text-white shadow-[var(--shadow-hero)] transition-transform duration-150 hover:-translate-y-0.5"
            >
              <div className="flex justify-end">
                <span className="flex h-10 w-10 items-center justify-center rounded-full bg-white text-brand-primary shadow-sm transition-transform duration-150 group-hover:scale-105">
                  <Activity className="h-5 w-5" aria-hidden="true" />
                </span>
              </div>
              <div>
                <p className="text-[16px] font-semibold tracking-[-0.01em]">{tNav("triage")}</p>
                <p className="mt-0.5 text-xs text-white/80">Rule-first red-flag screening</p>
              </div>
            </Link>

            <Link
              href="/register"
              className="group relative flex min-h-[144px] flex-col justify-between rounded-2xl border border-brand-primary/10 bg-brand-tint p-5 text-text-primary transition-all duration-150 hover:-translate-y-0.5 hover:bg-brand-tint-hover"
            >
              <div className="flex justify-end">
                <span className="flex h-10 w-10 items-center justify-center rounded-full bg-white text-brand-primary shadow-sm transition-transform duration-150 group-hover:scale-105">
                  <UserPlus className="h-5 w-5" aria-hidden="true" />
                </span>
              </div>
              <div>
                <p className="text-[16px] font-semibold tracking-[-0.01em] text-text-primary">
                  {tNav("register")}
                </p>
                <p className="mt-0.5 text-xs text-text-muted">Create walk-in patient record</p>
              </div>
            </Link>
          </div>

          {/* Live Calendar Widget */}
          <MiniCalendar />

          {/* Clinical Workspaces Card */}
          <div className="space-y-3">
            <div className="flex items-center justify-between px-1">
              <h2 className="text-[15px] font-semibold text-text-primary">Clinical Workspaces</h2>
              <StatusBadge status="active" size="sm">
                Synthetic Data
              </StatusBadge>
            </div>

            <Card className="p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-tint text-brand-primary">
                    <Stethoscope className="h-5 w-5" aria-hidden="true" />
                  </span>
                  <div>
                    <p className="text-sm font-semibold text-text-primary">
                      Patient Flow: Vitals &amp; Consultation
                    </p>
                    <p className="text-xs text-text-muted">
                      Record nurse desk vitals, override triage, and write SOAP notes.
                    </p>
                  </div>
                </div>
              </div>

              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                <Link
                  href="/nurse/vitals"
                  className="inline-flex h-10 items-center justify-center gap-2 rounded-xl bg-brand-tint px-4 text-sm font-medium text-brand-primary transition-colors hover:bg-brand-tint-hover"
                >
                  <HeartPulse className="h-4 w-4" aria-hidden="true" />
                  {tNav("vitals")}
                </Link>
                <Link
                  href="/doctor/consultation"
                  className="inline-flex h-10 items-center justify-center gap-2 rounded-xl bg-brand-primary px-4 text-sm font-medium text-white shadow-[var(--shadow-button)] transition-colors hover:bg-brand-primary-hover"
                >
                  <Stethoscope className="h-4 w-4" aria-hidden="true" />
                  {tNav("consultation")}
                </Link>
              </div>
            </Card>
          </div>
        </section>

        {/* Right Overview Column */}
        <aside className="flex flex-col gap-6 xl:col-span-5">
          {/* System Readiness Card */}
          <Card className="p-5 sm:p-6">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-[15px] font-semibold text-text-primary">Workspace Readiness</h2>
              <StatusBadge tone="info" size="sm" dot={false}>
                Phase 1 UI
              </StatusBadge>
            </div>

            <div className="mt-4 flex items-center gap-3.5">
              <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-brand-tint text-brand-primary">
                <Globe className="h-5 w-5" aria-hidden="true" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-xs text-text-muted">Multilingual &amp; RBAC Shell</p>
                <p className="text-sm font-semibold text-text-primary">EN · አማ · OM Active</p>
              </div>
              <span className="text-xs font-semibold text-brand-primary tabular-nums">3/3</span>
            </div>

            <div className="mt-4 h-2 w-full overflow-hidden rounded-full bg-brand-tint">
              <div className="bg-brand-gradient h-full w-full rounded-full" />
            </div>
            <p className="mt-2 text-center text-[11px] font-medium text-text-muted">
              Login, Dashboard Shell, Reusable UI Kit &amp; Departments ready
            </p>

            <Link
              href="/admin/departments"
              className="mt-4 inline-flex h-10 w-full items-center justify-center rounded-xl bg-brand-tint px-4 text-sm font-medium text-brand-primary transition-colors hover:bg-brand-tint-hover"
            >
              Manage Departments
            </Link>
          </Card>

          {/* Compact Administration List */}
          <Card className="p-5 sm:p-6">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-[15px] font-semibold text-text-primary">
                {tNav("administration")}
              </h2>
              <ChevronRight className="h-4 w-4 text-text-subtle" aria-hidden="true" />
            </div>

            <div className="space-y-2.5">
              {adminModules.map((mod) => (
                <Link
                  key={mod.href}
                  href={mod.href}
                  className="group flex items-center justify-between gap-3 rounded-2xl border border-surface-slate/70 bg-surface-canvas/60 px-4 py-3 transition-all hover:border-brand-primary/30 hover:bg-surface-card hover:shadow-sm"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-tint text-brand-primary">
                      {mod.icon}
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-text-primary">
                        {mod.title}
                      </p>
                      <p className="truncate text-xs text-text-muted">{mod.subtitle}</p>
                    </div>
                  </div>
                  <span className="shrink-0 text-xs font-semibold text-brand-primary transition-transform group-hover:translate-x-0.5">
                    {mod.action}
                  </span>
                </Link>
              ))}
            </div>
          </Card>
        </aside>
      </div>
    </main>
  );
}
