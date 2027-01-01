import { cookies } from "next/headers";
import type { AbstractIntlMessages } from "next-intl";
import { getRequestConfig } from "next-intl/server";

export const locales = ["en", "am", "om"] as const;
export type Locale = (typeof locales)[number];
export const LOCALE_COOKIE_NAME = "NEXT_LOCALE";

type MessageTree = AbstractIntlMessages;

function mergeMessages(base: MessageTree, override: MessageTree): MessageTree {
  const result: MessageTree = { ...base };
  for (const [key, value] of Object.entries(override)) {
    const baseVal = base[key];
    if (
      value &&
      typeof value === "object" &&
      !Array.isArray(value) &&
      baseVal &&
      typeof baseVal === "object" &&
      !Array.isArray(baseVal)
    ) {
      result[key] = mergeMessages(baseVal as MessageTree, value as MessageTree);
    } else if (value !== undefined) {
      result[key] = value;
    }
  }
  return result;
}

export default getRequestConfig(async () => {
  const cookieStore = await cookies();
  const rawLocale = cookieStore.get(LOCALE_COOKIE_NAME)?.value;
  const locale: Locale = locales.includes(rawLocale as Locale) ? (rawLocale as Locale) : "en";

  const enMessages = (await import("../../messages/en.json")).default as MessageTree;
  if (locale === "en") {
    return { locale, messages: enMessages };
  }

  const localeMessages = (await import(`../../messages/${locale}.json`)).default as MessageTree;
  return {
    locale,
    messages: mergeMessages(enMessages, localeMessages),
  };
});
