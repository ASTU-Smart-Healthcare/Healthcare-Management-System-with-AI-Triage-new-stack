"use client";

import { Activity, ArrowRight, Globe, HeartPulse, Lock, ShieldCheck, User } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";

import { LanguageSwitcher } from "@/components/layout/LanguageSwitcher";
import {
  Alert,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  FormField,
  IconBadge,
  Input,
  Select,
  useToast,
} from "@/components/ui";
import { ROLE_PRESETS } from "./auth";
import { useAuth } from "./AuthContext";

export function LoginPage() {
  const t = useTranslations("login");
  const tCommon = useTranslations("common");
  const router = useRouter();
  const { signIn } = useAuth();
  const { toast } = useToast();

  const [userId, setUserId] = useState("dev-admin-1");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("administrator");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const selectedPreset = ROLE_PRESETS.find((item) => item.value === role) ?? ROLE_PRESETS[0];

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!userId.trim()) {
      setError(t("errorRequired"));
      return;
    }

    setError(null);
    setIsSubmitting(true);
    try {
      const session = await signIn({
        userId: userId.trim(),
        displayName: displayName.trim() || undefined,
        role,
      });
      toast({
        tone: session.source === "api" ? "success" : "info",
        title: t("signedInToast", { name: session.user.full_name ?? session.user.user_id }),
        description:
          session.source === "api"
            ? "Authenticated with FastAPI local dev token."
            : "Backend unreachable — signed in with local preview session.",
      });
      router.push("/");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="grid min-h-[calc(100vh-30px)] lg:grid-cols-12">
      {/* Left Brand Panel */}
      <section className="bg-menu-backdrop relative hidden flex-col justify-between overflow-hidden px-12 py-12 text-white lg:col-span-5 lg:flex">
        <div className="relative z-10 flex items-center gap-3">
          <IconBadge icon={<HeartPulse />} tone="glass" size="md" />
          <div>
            <p className="text-base font-semibold tracking-tight">{tCommon("shortName")}</p>
            <p className="text-xs text-white/75">{t("badge")}</p>
          </div>
        </div>

        <div className="relative z-10 max-w-md space-y-6">
          <h1 className="text-3xl leading-tight font-bold tracking-[-0.025em]">{t("heroTitle")}</h1>
          <p className="text-sm leading-relaxed text-white/85">{t("heroSubtitle")}</p>

          <ul className="space-y-3.5 pt-2 text-sm text-white/90">
            <li className="flex items-start gap-3">
              <IconBadge icon={<Activity />} tone="glass" size="sm" />
              <span className="pt-1">{t("heroPoint1")}</span>
            </li>
            <li className="flex items-start gap-3">
              <IconBadge icon={<ShieldCheck />} tone="glass" size="sm" />
              <span className="pt-1">{t("heroPoint2")}</span>
            </li>
            <li className="flex items-start gap-3">
              <IconBadge icon={<Globe />} tone="glass" size="sm" />
              <span className="pt-1">{t("heroPoint3")}</span>
            </li>
          </ul>
        </div>

        <p className="relative z-10 text-xs text-white/65">{tCommon("appName")}</p>
      </section>

      {/* Right Form Panel */}
      <section className="flex flex-col justify-between bg-surface-canvas px-6 py-8 sm:px-10 lg:col-span-7">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 lg:hidden">
            <span className="bg-brand-gradient flex h-9 w-9 items-center justify-center rounded-xl text-white shadow-[var(--shadow-button)]">
              <HeartPulse className="h-[18px] w-[18px]" aria-hidden="true" />
            </span>
            <span className="text-sm font-bold text-text-primary">{tCommon("shortName")}</span>
          </div>
          <div className="ml-auto">
            <LanguageSwitcher variant="light" />
          </div>
        </div>

        <div className="mx-auto my-8 w-full max-w-md">
          <Card>
            <CardHeader>
              <span className="mb-1 inline-flex w-fit items-center rounded-full border border-brand-primary/20 bg-brand-tint px-2.5 py-0.5 text-[11px] font-medium text-brand-primary">
                {t("badge")}
              </span>
              <CardTitle className="text-xl font-bold">{t("title")}</CardTitle>
              <CardDescription>{t("subtitle")}</CardDescription>
            </CardHeader>

            <CardContent>
              <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
                {error && <Alert tone="danger">{error}</Alert>}

                <FormField label={t("userIdLabel")} htmlFor="login-user-id" required>
                  <Input
                    id="login-user-id"
                    value={userId}
                    onChange={(event) => setUserId(event.target.value)}
                    placeholder={t("userIdPlaceholder")}
                    leftIcon={<User />}
                    autoComplete="username"
                  />
                </FormField>

                <FormField label={t("displayNameLabel")} htmlFor="login-display-name">
                  <Input
                    id="login-display-name"
                    value={displayName}
                    onChange={(event) => setDisplayName(event.target.value)}
                    placeholder={t("displayNamePlaceholder")}
                  />
                </FormField>

                <FormField
                  label={t("roleLabel")}
                  htmlFor="login-role"
                  hint={selectedPreset.description}
                >
                  <Select
                    id="login-role"
                    value={role}
                    onChange={(event) => setRole(event.target.value)}
                    options={ROLE_PRESETS.map((item) => ({
                      value: item.value,
                      label: item.label,
                    }))}
                  />
                </FormField>

                <FormField
                  label={t("passwordLabel")}
                  htmlFor="login-password"
                  hint={t("passwordHint")}
                >
                  <Input
                    id="login-password"
                    type="password"
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    placeholder="••••••••"
                    leftIcon={<Lock />}
                    autoComplete="current-password"
                  />
                </FormField>

                <Button
                  type="submit"
                  size="lg"
                  isLoading={isSubmitting}
                  rightIcon={<ArrowRight className="h-4 w-4" />}
                  className="mt-1 w-full"
                >
                  {isSubmitting ? t("submitting") : t("submit")}
                </Button>
              </form>

              <div className="mt-5 border-t border-surface-mist pt-4 text-center">
                <Link
                  href="/"
                  className="text-xs font-medium text-brand-primary transition-colors hover:text-brand-cobalt hover:underline"
                >
                  {t("backToDashboard")}
                </Link>
              </div>
            </CardContent>
          </Card>
        </div>

        <p className="text-center text-xs text-text-subtle">{tCommon("syntheticBanner")}</p>
      </section>
    </div>
  );
}
