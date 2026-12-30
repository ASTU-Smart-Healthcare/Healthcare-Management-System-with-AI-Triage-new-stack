import { useTranslations } from "next-intl";

export default function HomePage() {
  const t = useTranslations("common");

  return (
    <main className="mx-auto max-w-4xl px-6 py-16">
      <h1 className="text-3xl font-bold tracking-tight text-slate-900">{t("appName")}</h1>
      <p className="mt-4 text-slate-600">
        Phase 0 foundation initialized. Connect your FastAPI backend and start building feature pods
        under <code className="rounded bg-slate-200 px-1.5 py-0.5 text-sm">src/features/</code>.
      </p>
    </main>
  );
}
