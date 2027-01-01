"use client";

import { Globe } from "lucide-react";
import { useRouter } from "next/navigation";
import { useLocale, useTranslations } from "next-intl";

import { cn } from "@/lib/utils";

const LOCALE_COOKIE = "NEXT_LOCALE";
const LOCALE_OPTIONS = [
  { code: "en", short: "EN" },
  { code: "am", short: "አማ" },
  { code: "om", short: "OM" },
] as const;

export interface LanguageSwitcherProps {
  variant?: "light" | "dark";
  className?: string;
}

export function LanguageSwitcher({ variant = "light", className }: LanguageSwitcherProps) {
  const locale = useLocale();
  const router = useRouter();
  const t = useTranslations("lang");

  const handleSwitch = (nextLocale: string) => {
    if (nextLocale === locale) return;
    document.cookie = `${LOCALE_COOKIE}=${nextLocale}; path=/; max-age=31536000; SameSite=Lax`;
    router.refresh();
  };

  return (
    <div
      role="group"
      aria-label={t("label")}
      className={cn(
        "inline-flex items-center gap-1 rounded-full border p-1",
        variant === "dark"
          ? "border-white/20 bg-white/10 backdrop-blur-sm"
          : "border-surface-slate bg-surface-card",
        className,
      )}
    >
      <span
        className={cn(
          "ml-1.5 inline-flex items-center",
          variant === "dark" ? "text-white/75" : "text-text-subtle",
        )}
        aria-hidden="true"
      >
        <Globe className="h-3.5 w-3.5" />
      </span>
      {LOCALE_OPTIONS.map((opt) => {
        const isActive = opt.code === locale;
        return (
          <button
            key={opt.code}
            type="button"
            title={t(opt.code)}
            aria-pressed={isActive}
            onClick={() => handleSwitch(opt.code)}
            className={cn(
              "rounded-full px-2.5 py-1 text-[11px] font-semibold transition-all cursor-pointer",
              variant === "dark"
                ? isActive
                  ? "bg-white text-brand-primary shadow-sm"
                  : "text-white/80 hover:bg-white/15 hover:text-white"
                : isActive
                  ? "bg-brand-primary text-white shadow-sm"
                  : "text-text-muted hover:bg-surface-mist hover:text-text-primary",
            )}
          >
            {opt.short}
          </button>
        );
      })}
    </div>
  );
}
