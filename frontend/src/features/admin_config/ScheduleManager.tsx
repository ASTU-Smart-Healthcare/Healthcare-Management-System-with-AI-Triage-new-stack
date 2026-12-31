"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { doctors } from "./api";

const days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"] as const;
const input = "mt-1 block w-full rounded border border-slate-300 bg-white p-2";

type Slot = {
  doctor: string;
  day: (typeof days)[number];
  start: string;
  end: string;
  minutes: number;
};

export function ScheduleManager() {
  const t = useTranslations("schedules");
  const [slots, setSlots] = useState<Slot[]>([]);
  const [error, setError] = useState(false);

  function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const slot: Slot = {
      doctor: String(f.get("doctor")),
      day: f.get("day") as Slot["day"],
      start: String(f.get("start")),
      end: String(f.get("end")),
      minutes: Number(f.get("minutes")),
    };
    const invalid =
      slot.end <= slot.start ||
      slots.some(
        (s) =>
          s.doctor === slot.doctor &&
          s.day === slot.day &&
          slot.start < s.end &&
          s.start < slot.end,
      );
    setError(invalid);
    if (!invalid) setSlots([...slots, slot]);
  }

  return (
    <main className="mx-auto max-w-3xl px-4 py-8">
      <h1 className="text-2xl font-bold">{t("title")}</h1>
      <p className="mt-2 text-sm text-amber-800">{t("mock")}</p>
      <form onSubmit={add} className="mt-4 grid gap-3 sm:grid-cols-3">
        <label>
          {t("doctor")}
          <select name="doctor" className={input}>
            {doctors.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </label>
        <label>
          {t("day")}
          <select name="day" className={input}>
            {days.map((d) => (
              <option key={d} value={d}>
                {t(d)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("minutes")}
          <input
            name="minutes"
            type="number"
            min={5}
            max={120}
            defaultValue={30}
            required
            className={input}
          />
        </label>
        <label>
          {t("start")}
          <input name="start" type="time" required className={input} />
        </label>
        <label>
          {t("end")}
          <input name="end" type="time" required className={input} />
        </label>
        <button className="self-end rounded bg-blue-700 p-2 text-white">{t("add")}</button>
      </form>
      {error && (
        <p role="alert" className="mt-3 text-red-700">
          {t("invalid")}
        </p>
      )}
      <ul className="mt-6 divide-y divide-slate-200">
        {slots.map((s, i) => (
          <li key={`${s.doctor}-${s.day}-${s.start}`} className="flex justify-between gap-2 py-2">
            <span>
              {s.doctor}: {t(s.day)} {s.start}–{s.end} ({s.minutes} min)
            </span>
            <button
              onClick={() => setSlots(slots.filter((_, j) => j !== i))}
              className="text-red-700"
            >
              {t("remove")}
            </button>
          </li>
        ))}
      </ul>
    </main>
  );
}
