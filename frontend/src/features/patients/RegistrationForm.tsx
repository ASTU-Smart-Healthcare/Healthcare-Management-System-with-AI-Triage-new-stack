"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { registerPatient } from "./api";

const fields = [
  ["firstName", "text", true],
  ["lastName", "text", true],
  ["dateOfBirth", "date", true],
  ["sex", "select", true],
  ["phone", "tel", true],
  ["email", "email", false],
  ["address", "text", false],
  ["emergencyName", "text", true],
  ["emergencyPhone", "tel", true],
  ["allergies", "text", false],
  ["chronicConditions", "text", false],
] as const;

const input = "mt-1 w-full rounded border border-slate-300 bg-white p-2";

export function RegistrationForm() {
  const t = useTranslations("patients");
  const [mrn, setMrn] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const today = new Date().toLocaleDateString("en-CA");

  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    setBusy(true);
    setFailed(false);
    setMrn("");
    try {
      const data = Object.fromEntries(new FormData(form)) as Record<string, string>;
      setMrn((await registerPatient(data)).mrn);
      form.reset();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-2xl px-4 py-8">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      {mrn && (
        <p role="status" className="mt-4 rounded bg-green-100 p-3">
          {t("success", { mrn })}
        </p>
      )}
      {failed && (
        <p role="alert" className="mt-4 rounded bg-red-100 p-3">
          {t("error")}
        </p>
      )}
      <form onSubmit={submit} className="mt-6 grid gap-4 sm:grid-cols-2">
        {fields.map(([name, type, required]) => (
          <label key={name} className="text-sm font-medium">
            {t(name)}
            {required && " *"}
            {type === "select" ? (
              <select name={name} required className={input} defaultValue="">
                <option value="" disabled>
                  {t("choose")}
                </option>
                <option value="female">{t("female")}</option>
                <option value="male">{t("male")}</option>
              </select>
            ) : (
              <input
                name={name}
                type={type}
                required={required}
                max={type === "date" ? today : undefined}
                pattern={type === "tel" ? "\\+?[0-9]{9,14}" : undefined}
                className={input}
              />
            )}
          </label>
        ))}
        <button
          disabled={busy}
          className="rounded bg-blue-700 p-2 font-semibold text-white sm:col-span-2"
        >
          {t("submit")}
        </button>
      </form>
    </main>
  );
}
