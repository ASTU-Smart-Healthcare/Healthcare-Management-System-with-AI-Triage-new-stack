"use client";

import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Inbox,
  Search,
  X,
} from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";

import { cn } from "@/lib/utils";
import { Button } from "./button";
import { Input } from "./form-controls";

export type SortDirection = "asc" | "desc" | null;

export interface DataTableColumn<T> {
  key: string;
  header: ReactNode;
  cell: (row: T) => ReactNode;
  /** Enables click-to-sort using the returned primitive value. */
  sortValue?: (row: T) => string | number | Date | boolean | null | undefined;
  /** Optional custom search text extractor for this column. */
  searchValue?: (row: T) => string | number | null | undefined;
  align?: "left" | "center" | "right";
  className?: string;
  headerClassName?: string;
}

export interface DataTableProps<T> {
  data: T[];
  columns: DataTableColumn<T>[];
  getRowKey: (row: T, index: number) => string;
  /** Enables the built-in client-side search input. */
  searchable?: boolean;
  searchPlaceholder?: string;
  /** Optional custom filter applied with the current search query. */
  filterFn?: (row: T, query: string) => boolean;
  /** Enables pagination footer. Defaults to true. */
  paginated?: boolean;
  defaultPageSize?: number;
  pageSizeOptions?: number[];
  /** Loading skeleton state. */
  isLoading?: boolean;
  loadingRows?: number;
  /** Row click handler (adds hover & pointer cursor). */
  onRowClick?: (row: T) => void;
  /** Slot rendered beside search (e.g., status filter chips). */
  filters?: ReactNode;
  /** Slot rendered on the top-right of the toolbar (e.g., primary CTA button). */
  actions?: ReactNode;
  /** Optional table title shown in the toolbar. */
  title?: string;
  description?: string;
  emptyTitle?: string;
  emptyDescription?: string;
  emptyState?: ReactNode;
  stickyHeader?: boolean;
  striped?: boolean;
  className?: string;
}

function compareValues(
  a: string | number | Date | boolean | null | undefined,
  b: string | number | Date | boolean | null | undefined,
): number {
  if (a == null && b == null) return 0;
  if (a == null) return 1;
  if (b == null) return -1;
  if (a instanceof Date && b instanceof Date) return a.getTime() - b.getTime();
  if (typeof a === "number" && typeof b === "number") return a - b;
  if (typeof a === "boolean" && typeof b === "boolean") return Number(a) - Number(b);
  return String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: "base" });
}

const ALIGN_CLASS = {
  left: "text-left",
  center: "text-center",
  right: "text-right",
};

const JUSTIFY_CLASS = {
  left: "justify-start",
  center: "justify-center",
  right: "justify-end",
};

export function DataTable<T>({
  data,
  columns,
  getRowKey,
  searchable = false,
  searchPlaceholder = "Search records...",
  filterFn,
  paginated = true,
  defaultPageSize = 8,
  pageSizeOptions = [5, 8, 15, 25],
  isLoading = false,
  loadingRows = 5,
  onRowClick,
  filters,
  actions,
  title,
  description,
  emptyTitle = "No matching records",
  emptyDescription = "Try adjusting your search or filter criteria.",
  emptyState,
  stickyHeader = false,
  striped = false,
  className,
}: DataTableProps<T>) {
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortDir, setSortDir] = useState<SortDirection>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(defaultPageSize);

  const filteredData = useMemo(() => {
    const trimmed = query.trim().toLowerCase();
    if (!trimmed) return data;

    if (filterFn) {
      return data.filter((row) => filterFn(row, trimmed));
    }

    return data.filter((row) =>
      columns.some((col) => {
        if (col.searchValue) {
          const val = col.searchValue(row);
          return val != null && String(val).toLowerCase().includes(trimmed);
        }
        if (col.sortValue) {
          const val = col.sortValue(row);
          return val != null && String(val).toLowerCase().includes(trimmed);
        }
        const record = row as Record<string, unknown>;
        const raw = record[col.key];
        return raw != null && String(raw).toLowerCase().includes(trimmed);
      }),
    );
  }, [data, query, filterFn, columns]);

  const sortedData = useMemo(() => {
    if (!sortKey || !sortDir) return filteredData;
    const activeCol = columns.find((col) => col.key === sortKey);
    if (!activeCol?.sortValue) return filteredData;
    const getter = activeCol.sortValue;
    const factor = sortDir === "asc" ? 1 : -1;

    return [...filteredData].sort((a, b) => compareValues(getter(a), getter(b)) * factor);
  }, [filteredData, sortKey, sortDir, columns]);

  const totalItems = sortedData.length;
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
  const currentPage = Math.min(page, totalPages);
  const startIndex = (currentPage - 1) * pageSize;

  const visibleRows = paginated ? sortedData.slice(startIndex, startIndex + pageSize) : sortedData;

  const handleSort = (colKey: string) => {
    if (sortKey !== colKey) {
      setSortKey(colKey);
      setSortDir("asc");
    } else if (sortDir === "asc") {
      setSortDir("desc");
    } else {
      setSortKey(null);
      setSortDir(null);
    }
    setPage(1);
  };

  const hasHeaderBar = Boolean(title || description || searchable || filters || actions);

  return (
    <div
      className={cn(
        "overflow-hidden rounded-2xl border border-surface-slate/80 bg-surface-card shadow-[var(--shadow-card)]",
        className,
      )}
    >
      {hasHeaderBar && (
        <div className="flex flex-col gap-3 border-b border-surface-mist px-5 py-4">
          {(title || description || actions) && (
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                {title && (
                  <h3 className="text-base font-semibold tracking-[-0.01em] text-text-primary">
                    {title}
                  </h3>
                )}
                {description && <p className="mt-0.5 text-sm text-text-muted">{description}</p>}
              </div>
              {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
            </div>
          )}

          {(searchable || filters) && (
            <div className="flex flex-wrap items-center justify-between gap-3">
              {searchable && (
                <div className="w-full sm:max-w-xs">
                  <Input
                    value={query}
                    onChange={(event) => {
                      setQuery(event.target.value);
                      setPage(1);
                    }}
                    placeholder={searchPlaceholder}
                    aria-label={searchPlaceholder}
                    leftIcon={<Search />}
                    rightElement={
                      query ? (
                        <button
                          type="button"
                          onClick={() => {
                            setQuery("");
                            setPage(1);
                          }}
                          aria-label="Clear search"
                          className="rounded-full p-1 text-text-subtle hover:bg-surface-mist hover:text-text-primary cursor-pointer"
                        >
                          <X className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      ) : undefined
                    }
                  />
                </div>
              )}
              {filters && <div className="flex flex-wrap items-center gap-2">{filters}</div>}
            </div>
          )}
        </div>
      )}

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-sm">
          <thead
            className={cn(
              "border-b border-surface-slate/70 bg-surface-canvas text-xs font-semibold uppercase tracking-[0.04em] text-text-muted",
              stickyHeader && "sticky top-0 z-10",
            )}
          >
            <tr>
              {columns.map((col) => {
                const align = col.align ?? "left";
                const isSortable = Boolean(col.sortValue);
                const isActive = sortKey === col.key && sortDir !== null;
                const ariaSort = isSortable
                  ? isActive
                    ? sortDir === "asc"
                      ? "ascending"
                      : "descending"
                    : "none"
                  : undefined;

                return (
                  <th
                    key={col.key}
                    scope="col"
                    aria-sort={ariaSort}
                    className={cn(
                      "px-5 py-3.5 whitespace-nowrap",
                      ALIGN_CLASS[align],
                      col.headerClassName,
                    )}
                  >
                    {isSortable ? (
                      <button
                        type="button"
                        onClick={() => handleSort(col.key)}
                        className={cn(
                          "inline-flex items-center gap-1.5 font-semibold uppercase tracking-[0.04em] transition-colors hover:text-brand-primary cursor-pointer",
                          isActive ? "text-brand-primary" : "text-text-muted",
                          JUSTIFY_CLASS[align],
                        )}
                      >
                        <span>{col.header}</span>
                        {isActive && sortDir === "asc" ? (
                          <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                        ) : isActive && sortDir === "desc" ? (
                          <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                        ) : (
                          <ArrowUpDown className="h-3.5 w-3.5 opacity-60" aria-hidden="true" />
                        )}
                      </button>
                    ) : (
                      col.header
                    )}
                  </th>
                );
              })}
            </tr>
          </thead>

          <tbody className="divide-y divide-surface-mist">
            {isLoading ? (
              Array.from({ length: loadingRows }).map((_, rowIdx) => (
                <tr key={`skeleton-${rowIdx}`} className="bg-surface-card">
                  {columns.map((col) => (
                    <td key={`${col.key}-${rowIdx}`} className="px-5 py-4">
                      <div className="h-4 w-3/4 animate-pulse rounded-md bg-surface-mist" />
                    </td>
                  ))}
                </tr>
              ))
            ) : visibleRows.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="px-6 py-12 text-center">
                  {emptyState ?? (
                    <div className="mx-auto flex max-w-sm flex-col items-center gap-2">
                      <div className="flex h-11 w-11 items-center justify-center rounded-full border border-surface-slate bg-surface-canvas text-text-subtle">
                        <Inbox className="h-5 w-5" aria-hidden="true" />
                      </div>
                      <p className="text-sm font-semibold text-text-primary">{emptyTitle}</p>
                      <p className="text-xs text-text-muted">{emptyDescription}</p>
                    </div>
                  )}
                </td>
              </tr>
            ) : (
              visibleRows.map((row, index) => (
                <tr
                  key={getRowKey(row, startIndex + index)}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={cn(
                    "transition-colors duration-100",
                    striped && index % 2 === 1 ? "bg-surface-canvas/50" : "bg-surface-card",
                    onRowClick
                      ? "cursor-pointer hover:bg-brand-tint/70"
                      : "hover:bg-surface-canvas/80",
                  )}
                >
                  {columns.map((col) => (
                    <td
                      key={col.key}
                      className={cn(
                        "px-5 py-3.5 text-text-body align-middle",
                        ALIGN_CLASS[col.align ?? "left"],
                        col.className,
                      )}
                    >
                      {col.cell(row)}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {paginated && !isLoading && totalItems > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-surface-mist bg-surface-canvas/60 px-5 py-3 text-xs text-text-muted">
          <div className="flex flex-wrap items-center gap-3">
            <span>
              Showing{" "}
              <strong className="font-semibold text-text-primary tabular-nums">
                {startIndex + 1}–{Math.min(startIndex + pageSize, totalItems)}
              </strong>{" "}
              of{" "}
              <strong className="font-semibold text-text-primary tabular-nums">{totalItems}</strong>
            </span>
            <label className="inline-flex items-center gap-1.5">
              <span>Rows</span>
              <select
                value={pageSize}
                onChange={(event) => {
                  setPageSize(Number(event.target.value));
                  setPage(1);
                }}
                aria-label="Rows per page"
                className="h-7 rounded-lg border border-surface-slate bg-surface-card px-2 text-xs font-medium text-text-primary focus:border-brand-primary focus:outline-none focus:ring-2 focus:ring-brand-primary/20 cursor-pointer"
              >
                {pageSizeOptions.map((size) => (
                  <option key={size} value={size}>
                    {size}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="flex items-center gap-1.5">
            <span className="mr-2 tabular-nums">
              Page <strong className="font-semibold text-text-primary">{currentPage}</strong> of{" "}
              <strong className="font-semibold text-text-primary">{totalPages}</strong>
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={currentPage <= 1}
              aria-label="Previous page"
              leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
            >
              Prev
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={currentPage >= totalPages}
              aria-label="Next page"
              rightIcon={<ChevronRight className="h-3.5 w-3.5" />}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
