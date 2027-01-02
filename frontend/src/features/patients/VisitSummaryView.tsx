"use client";

import { Calendar, FileText, Pill, Stethoscope } from "lucide-react";
import { useTranslations } from "next-intl";

import { Card, CardContent, CardHeader, CardTitle, EmptyState, StatusBadge } from "@/components/ui";
import type { PatientVisit } from "./portalApi";

function formatDateTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function VisitSummaryView({ visit }: { visit: PatientVisit }) {
  const t = useTranslations("portal");

  return (
    <div className="space-y-4">
      <div className="grid gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-4 sm:grid-cols-2">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
            {t("visitDate")}
          </p>
          <p className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-slate-900">
            <Calendar className="h-4 w-4 text-slate-400" />
            {formatDateTime(visit.visit_date)}
          </p>
        </div>
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
            {t("status")}
          </p>
          <div className="mt-1">
            <StatusBadge status={visit.status} />
          </div>
        </div>
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
            {t("doctor")}
          </p>
          <p className="mt-1 text-sm font-medium text-slate-800">
            {visit.doctor.name ?? visit.doctor.user_id}
          </p>
        </div>
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
            {t("department")}
          </p>
          <p className="mt-1 text-sm font-medium text-slate-800">
            {visit.department ? `${visit.department.name} (${visit.department.code})` : "—"}
          </p>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <FileText className="h-4 w-4 text-sky-600" />
            {t("clinicalSummary")}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-sm">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              {t("chiefComplaint")}
            </p>
            <p className="mt-1 text-slate-800">{visit.chief_complaint || "—"}</p>
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              {t("clinicalNotes")}
            </p>
            <p className="mt-1 whitespace-pre-line text-slate-700">
              {visit.clinical_notes || "—"}
            </p>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Stethoscope className="h-4 w-4 text-sky-600" />
            {t("diagnoses")}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {visit.diagnoses.length === 0 ? (
            <EmptyState title={t("noDiagnoses")} />
          ) : (
            <ul className="space-y-2">
              {visit.diagnoses.map((diag) => (
                <li
                  key={diag.id}
                  className="rounded-lg border border-slate-200 bg-white px-3.5 py-2.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-xs font-semibold text-sky-700">
                      {diag.icd10_code}
                    </span>
                    {diag.is_primary && <StatusBadge status="primary" />}
                  </div>
                  <p className="mt-1 text-sm font-medium text-slate-900">{diag.description}</p>
                  {diag.notes && <p className="mt-1 text-xs text-slate-600">{diag.notes}</p>}
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Pill className="h-4 w-4 text-sky-600" />
            {t("prescriptions")}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {visit.prescriptions.length === 0 ? (
            <EmptyState title={t("noPrescriptions")} />
          ) : (
            <div className="space-y-3">
              {visit.prescriptions.map((rx) => (
                <div key={rx.id} className="rounded-lg border border-slate-200 p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
                    <span className="text-xs text-slate-500">
                      {formatDateTime(rx.created_at)}
                    </span>
                    <StatusBadge status={rx.status} />
                  </div>
                  {rx.notes && <p className="mt-2 text-xs text-slate-600">{rx.notes}</p>}
                  <div className="mt-2.5 divide-y divide-slate-100">
                    {rx.items.map((item) => (
                      <div key={item.id} className="py-2 text-sm">
                        <p className="font-semibold text-slate-900">{item.drug_name}</p>
                        <p className="text-xs text-slate-600">
                          {item.dose} · {item.frequency} · {item.duration}
                        </p>
                        {item.instructions && (
                          <p className="mt-0.5 text-xs text-slate-500">{item.instructions}</p>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
