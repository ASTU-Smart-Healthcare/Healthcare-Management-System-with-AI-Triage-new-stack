import Link from "next/link";
import { useTranslations } from "next-intl";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui";

export default function HomePage() {
  const t = useTranslations("common");

  return (
    <main className="mx-auto max-w-4xl px-6 py-16">
      <h1 className="text-3xl font-bold tracking-tight text-text-primary">{t("appName")}</h1>
      <p className="mt-4 text-text-muted">
        Phase 0 foundation initialized. Connect your FastAPI backend and start building feature pods
        under <code className="rounded bg-surface-mist px-1.5 py-0.5 text-sm">src/features/</code>.
      </p>

      <Card className="mt-8 max-w-md">
        <CardHeader>
          <CardTitle>Departments (Starter)</CardTitle>
          <CardDescription>
            Reference list and create modal wired to <code>/api/v1/admin/departments</code> with
            safe preview fallback.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Link
            href="/admin/departments"
            className="inline-flex h-10 items-center justify-center rounded-xl bg-brand-primary px-4 text-sm font-medium text-white shadow-[var(--shadow-button)] transition-colors hover:bg-brand-primary-hover"
          >
            Open Departments
          </Link>
        </CardContent>
      </Card>
    </main>
  );
}
