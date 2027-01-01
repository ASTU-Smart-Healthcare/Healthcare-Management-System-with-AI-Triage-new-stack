import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getMessages, getTranslations } from "next-intl/server";
import type { ReactNode } from "react";

import "./globals.css";
import { AppProviders } from "./providers";

export const metadata: Metadata = {
  title: "Healthcare Management System with AI Triage",
  description: "Academic capstone prototype using synthetic data only.",
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const locale = await getLocale();
  const messages = await getMessages();
  const t = await getTranslations("common");

  return (
    <html lang={locale}>
      <body className="min-h-screen bg-surface-canvas font-sans text-text-body antialiased">
        <div className="bg-amber-100 px-4 py-1.5 text-center text-xs font-semibold text-amber-900 border-b border-amber-200">
          {t("syntheticBanner")}
        </div>
        <NextIntlClientProvider messages={messages}>
          <AppProviders>{children}</AppProviders>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
