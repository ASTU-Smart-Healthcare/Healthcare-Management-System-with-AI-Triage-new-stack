"use client";

import {
  Activity,
  Building2,
  CalendarCheck,
  CalendarDays,
  ClipboardCheck,
  HeartPulse,
  LayoutDashboard,
  ListOrdered,
  LogIn,
  LogOut,
  Menu,
  ShieldCheck,
  Stethoscope,
  User,
  UserPlus,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";

import { useAuth } from "@/features/auth/AuthContext";
import { cn } from "@/lib/utils";
import { LanguageSwitcher } from "./LanguageSwitcher";

interface NavItem {
  href: string;
  labelKey: string;
  icon: ReactNode;
}

interface NavGroup {
  titleKey: string;
  items: NavItem[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    titleKey: "overview",
    items: [
      { href: "/", labelKey: "dashboard", icon: <LayoutDashboard className="h-[18px] w-[18px]" /> },
    ],
  },
  {
    titleKey: "patientCare",
    items: [
      { href: "/portal", labelKey: "portal", icon: <User className="h-[18px] w-[18px]" /> },
      { href: "/register", labelKey: "register", icon: <UserPlus className="h-[18px] w-[18px]" /> },
      {
        href: "/appointments/book",
        labelKey: "bookAppointment",
        icon: <CalendarCheck className="h-[18px] w-[18px]" />,
      },
      {
        href: "/reception/check-in",
        labelKey: "checkIn",
        icon: <ClipboardCheck className="h-[18px] w-[18px]" />,
      },
      {
        href: "/queue",
        labelKey: "queueBoard",
        icon: <ListOrdered className="h-[18px] w-[18px]" />,
      },
      { href: "/triage", labelKey: "triage", icon: <Activity className="h-[18px] w-[18px]" /> },
      {
        href: "/nurse/vitals",
        labelKey: "vitals",
        icon: <HeartPulse className="h-[18px] w-[18px]" />,
      },
      {
        href: "/doctor/consultation",
        labelKey: "consultation",
        icon: <Stethoscope className="h-[18px] w-[18px]" />,
      },
    ],
  },
  {
    titleKey: "administration",
    items: [
      {
        href: "/admin/departments",
        labelKey: "departments",
        icon: <Building2 className="h-[18px] w-[18px]" />,
      },
      {
        href: "/admin/roles",
        labelKey: "roles",
        icon: <ShieldCheck className="h-[18px] w-[18px]" />,
      },
      {
        href: "/admin/schedules",
        labelKey: "schedules",
        icon: <CalendarDays className="h-[18px] w-[18px]" />,
      },
    ],
  },
];

const FLAT_NAV_ITEMS = NAV_GROUPS.flatMap((group) => group.items);

export function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const tNav = useTranslations("nav");
  const tCommon = useTranslations("common");
  const { user, isAuthenticated, signOut } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  // Full-bleed layout for the login route.
  if (pathname === "/login") {
    return <>{children}</>;
  }

  const isRouteActive = (href: string) => {
    if (href === "/") return pathname === "/";
    return pathname === href || pathname.startsWith(`${href}/`);
  };

  const activeItem = FLAT_NAV_ITEMS.find((item) => isRouteActive(item.href));
  const pageTitle = activeItem ? tNav(activeItem.labelKey) : tNav("dashboard");

  const handleSignOut = () => {
    signOut();
    setMobileOpen(false);
    router.push("/login");
  };

  const initials = (user?.full_name || user?.user_id || "")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");

  const sidebarContent = (
    <div className="flex h-full flex-col border-r border-surface-slate/80 bg-surface-card">
      {/* Brand Header */}
      <div className="flex h-[72px] items-center justify-between gap-3 px-6">
        <Link
          href="/"
          onClick={() => setMobileOpen(false)}
          className="flex items-center gap-2.5 focus-visible:outline-none"
        >
          <span className="bg-brand-gradient flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-white shadow-[var(--shadow-button)]">
            <HeartPulse className="h-[18px] w-[18px]" aria-hidden="true" />
          </span>
          <span className="truncate text-[16px] font-bold tracking-[-0.02em] text-text-primary">
            {tCommon("shortName")}
          </span>
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          aria-label={tNav("closeMenu")}
          className="inline-flex h-8 w-8 items-center justify-center rounded-xl text-text-muted hover:bg-surface-mist hover:text-text-primary lg:hidden cursor-pointer"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>

      {/* Navigation Links */}
      <nav aria-label="Main navigation" className="flex-1 space-y-5 overflow-y-auto px-4 pt-2 pb-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.titleKey}>
            <p className="mb-1.5 px-3 text-[11px] font-medium uppercase tracking-[0.06em] text-text-subtle">
              {tNav(group.titleKey)}
            </p>
            <ul className="space-y-1">
              {group.items.map((item) => {
                const active = isRouteActive(item.href);
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      onClick={() => setMobileOpen(false)}
                      aria-current={active ? "page" : undefined}
                      className={cn(
                        "flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-[13.5px] font-medium transition-all duration-150",
                        active
                          ? "bg-brand-primary text-white shadow-[var(--shadow-button)]"
                          : "text-text-muted hover:bg-brand-tint/70 hover:text-brand-primary",
                      )}
                    >
                      <span
                        className={cn(
                          "inline-flex shrink-0 items-center justify-center",
                          active ? "text-white" : "text-text-subtle",
                        )}
                        aria-hidden="true"
                      >
                        {item.icon}
                      </span>
                      <span className="truncate">{tNav(item.labelKey)}</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      {/* Bottom Auth Action & Profile Card (single place — not duplicated in header) */}
      <div className="space-y-2.5 border-t border-surface-mist px-4 py-4">
        {isAuthenticated && user ? (
          <>
            <button
              type="button"
              onClick={handleSignOut}
              className="flex w-full items-center gap-3 rounded-xl px-3.5 py-2 text-[13.5px] font-medium text-text-muted transition-colors hover:bg-[var(--status-danger-bg)] hover:text-[var(--status-danger)] cursor-pointer"
            >
              <LogOut className="h-[18px] w-[18px]" aria-hidden="true" />
              <span>{tNav("signOut")}</span>
            </button>

            <div className="flex items-center gap-3 rounded-2xl border border-surface-slate/70 bg-surface-canvas/80 px-3 py-2.5">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand-tint text-xs font-bold text-brand-primary">
                {initials || <User className="h-4 w-4" aria-hidden="true" />}
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-[13px] font-semibold text-text-primary">
                  {user.full_name || user.user_id}
                </p>
                <p className="truncate text-[11px] font-medium text-text-muted capitalize">
                  {user.roles[0] ?? "user"}
                </p>
              </div>
            </div>
          </>
        ) : (
          <Link
            href="/login"
            onClick={() => setMobileOpen(false)}
            className="flex items-center gap-3 rounded-xl border border-surface-slate/70 bg-surface-canvas/90 px-3 py-2.5 transition-all hover:border-brand-primary/35 hover:bg-brand-tint/60"
          >
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand-primary text-white shadow-[var(--shadow-button)]">
              <LogIn className="h-4 w-4" aria-hidden="true" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-[13px] font-semibold text-text-primary">
                {tNav("signIn")}
              </p>
              <p className="truncate text-[11px] text-text-muted">{tNav("signedOut")}</p>
            </div>
          </Link>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-[calc(100vh-30px)] bg-surface-canvas">
      {/* Desktop Sidebar */}
      <aside className="hidden w-[252px] shrink-0 lg:sticky lg:top-0 lg:block lg:h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer Sidebar */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-brand-navy/40 backdrop-blur-[2px]"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 h-full w-[268px] max-w-[85vw] shadow-2xl">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Clean Header — ONLY page title + single LanguageSwitcher */}
        <header className="sticky top-0 z-30 flex h-[72px] items-center justify-between gap-4 bg-surface-canvas/90 px-5 backdrop-blur-md sm:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label={tNav("openMenu")}
              className="inline-flex h-9.5 w-9.5 shrink-0 items-center justify-center rounded-xl border border-surface-slate bg-surface-card text-text-primary shadow-sm hover:bg-surface-mist lg:hidden cursor-pointer"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>
            <h1 className="truncate text-2xl font-bold tracking-[-0.025em] text-text-primary">
              {pageTitle}
            </h1>
          </div>

          <LanguageSwitcher variant="light" />
        </header>

        <div className="flex-1 px-5 pb-10 sm:px-8">{children}</div>
      </div>
    </div>
  );
}