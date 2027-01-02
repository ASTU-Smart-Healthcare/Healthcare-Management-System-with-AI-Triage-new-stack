"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, LogIn } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useTranslations } from "next-intl";

import { Alert, Button, Card, CardContent, CardHeader, CardTitle, EmptyState, Spinner } from "@/components/ui";
import { useAuth } from "@/features/auth/AuthContext";
import { fetchMyVisitDetail } from "@/features/patients/portalApi";
import { VisitSummaryView } from "@/features/patients/VisitSummaryView";

export default function PortalVisitDetailPage() {
  const params = useParams<{ visitId: string }>();
  const visitId = params?.visitId;
  const t = useTranslations("portal");
  const { accessToken, isAuthenticated } = useAuth();

  const visitQuery = useQuery({
    queryKey: ["portal-visit-detail", accessToken, visitId],
    queryFn: () => fetchMyVisitDetail(accessToken!, visitId),
    enabled: Boolean(accessToken && visitId),
  });

  if (!isAuthenticated || !accessToken) {
    return (
      <div className="mx-auto max-w-2xl py-10">
        <Card>
          <CardHeader>
            <CardTitle>{t("visitSummaryTitle")}</CardTitle>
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

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <div className="flex items-center justify-between gap-4">
        <div>
          <Link
            href="/portal"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-sky-700 hover:text-sky-800"
          >
            <ArrowLeft className="h-4 w-4" />
            {t("backToPortal")}
          </Link>
          <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
            {t("visitSummaryTitle")}
          </h1>
        </div>
      </div>

      {visitQuery.isLoading ? (
        <div className="flex items-center gap-2 py-12 text-sm text-slate-500">
          <Spinner />
          {t("loadingVisitDetail")}
        </div>
      ) : visitQuery.data?.visit ? (
        <VisitSummaryView visit={visitQuery.data.visit} />
      ) : (
        <EmptyState
          title={t("visitNotFound")}
          action={
            <Link href="/portal">
              <Button size="sm" variant="secondary">
                {t("backToPortal")}
              </Button>
            </Link>
          }
        />
      )}
    </div>
  );
}
