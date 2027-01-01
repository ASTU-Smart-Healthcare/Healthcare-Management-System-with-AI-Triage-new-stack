"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { initialRoles, permissions } from "./api";

export function RolesManager() {
  const t = useTranslations("roles");
  const [roles, setRoles] = useState(initialRoles);
  const [name, setName] = useState("");

  function addRole(e: FormEvent) {
    e.preventDefault();
    const value = name.trim();
    if (!value || roles.some((r) => r.name.toLowerCase() === value.toLowerCase())) return;
    setRoles([...roles, { name: value, permissions: [] }]);
    setName("");
  }

  function toggle(role: string, key: string) {
    setRoles(
      roles.map((r) =>
        r.name !== role
          ? r
          : {
              ...r,
              permissions: r.permissions.includes(key)
                ? r.permissions.filter((p) => p !== key)
                : [...r.permissions, key],
            },
      ),
    );
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      <p className="mt-2 text-sm text-amber-800">{t("mock")}</p>
      <form onSubmit={addRole} className="mt-4 flex gap-2">
        <input
          aria-label={t("name")}
          placeholder={t("name")}
          value={name}
          onChange={(e) => setName(e.target.value)}
          className="flex-1 rounded border border-slate-300 bg-white p-2"
        />
        <button className="rounded bg-blue-700 px-4 text-white">{t("add")}</button>
      </form>
      {roles.map((role) => (
        <fieldset key={role.name} className="mt-4 rounded border border-slate-300 bg-white p-4">
          <legend className="px-1 font-semibold">{role.name}</legend>
          {permissions.map((key) => (
            <label key={key} className="mr-4 inline-flex items-center gap-1 text-sm">
              <input
                type="checkbox"
                checked={role.permissions.includes(key)}
                onChange={() => toggle(role.name, key)}
              />
              {key}
            </label>
          ))}
        </fieldset>
      ))}
    </main>
  );
}
