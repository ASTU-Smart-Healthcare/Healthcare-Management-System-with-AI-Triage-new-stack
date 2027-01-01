"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useMemo, useState } from "react";

import { Card } from "@/components/ui";
import { cn } from "@/lib/utils";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function MiniCalendar() {
  const today = useMemo(() => new Date(), []);
  const [viewYear, setViewYear] = useState(today.getFullYear());
  const [viewMonth, setViewMonth] = useState(today.getMonth());

  const monthLabel = useMemo(
    () =>
      new Intl.DateTimeFormat("en-US", { month: "long", year: "numeric" }).format(
        new Date(viewYear, viewMonth, 1),
      ),
    [viewYear, viewMonth],
  );

  const cells = useMemo(() => {
    const firstOfMonth = new Date(viewYear, viewMonth, 1);
    const startOffset = (firstOfMonth.getDay() + 6) % 7; // Monday = 0
    const daysInMonth = new Date(viewYear, viewMonth + 1, 0).getDate();
    const daysInPrev = new Date(viewYear, viewMonth, 0).getDate();

    const items: { day: number; inMonth: boolean; isToday: boolean; key: string }[] = [];

    for (let i = startOffset - 1; i >= 0; i--) {
      const d = daysInPrev - i;
      items.push({ day: d, inMonth: false, isToday: false, key: `prev-${d}` });
    }
    for (let d = 1; d <= daysInMonth; d++) {
      const isToday =
        viewYear === today.getFullYear() && viewMonth === today.getMonth() && d === today.getDate();
      items.push({ day: d, inMonth: true, isToday, key: `cur-${d}` });
    }
    const remainder = (7 - (items.length % 7)) % 7;
    for (let d = 1; d <= remainder; d++) {
      items.push({ day: d, inMonth: false, isToday: false, key: `next-${d}` });
    }
    return items;
  }, [viewYear, viewMonth, today]);

  const shiftMonth = (delta: number) => {
    const next = new Date(viewYear, viewMonth + delta, 1);
    setViewYear(next.getFullYear());
    setViewMonth(next.getMonth());
  };

  return (
    <Card className="p-5 sm:p-6">
      <div className="mb-4 flex items-center justify-between gap-2">
        <h3 className="text-[15px] font-semibold text-text-primary">{monthLabel}</h3>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => shiftMonth(-1)}
            aria-label="Previous month"
            className="inline-flex h-8 w-8 items-center justify-center rounded-xl text-text-muted transition-colors hover:bg-brand-tint hover:text-brand-primary cursor-pointer"
          >
            <ChevronLeft className="h-4 w-4" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => shiftMonth(1)}
            aria-label="Next month"
            className="inline-flex h-8 w-8 items-center justify-center rounded-xl text-text-muted transition-colors hover:bg-brand-tint hover:text-brand-primary cursor-pointer"
          >
            <ChevronRight className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="grid grid-cols-7 gap-y-2 text-center">
        {WEEKDAYS.map((day) => (
          <span key={day} className="pb-1 text-[11px] font-semibold text-text-subtle">
            {day}
          </span>
        ))}
        {cells.map((cell) => (
          <div key={cell.key} className="flex items-center justify-center">
            <span
              className={cn(
                "inline-flex h-8 w-8 items-center justify-center rounded-xl text-xs font-medium tabular-nums transition-colors",
                cell.isToday
                  ? "bg-brand-primary font-semibold text-white shadow-[var(--shadow-button)]"
                  : cell.inMonth
                    ? "text-text-primary hover:bg-surface-mist"
                    : "text-text-subtle/60",
              )}
            >
              {cell.day}
            </span>
          </div>
        ))}
      </div>
    </Card>
  );
}
