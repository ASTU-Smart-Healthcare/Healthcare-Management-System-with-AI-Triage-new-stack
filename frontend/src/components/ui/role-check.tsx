"use client";

import { Lock, ShieldAlert } from "lucide-react";
import { createContext, useContext, useMemo, type ReactNode } from "react";

import { cn } from "@/lib/utils";
import { Card } from "./card";

/**
 * Matches the backend `GET /api/v1/auth/me` response shape.
 */
export interface AccessUser {
  user_id: string;
  email?: string | null;
  full_name?: string | null;
  roles: string[];
  permissions: string[];
}

export interface AccessContextValue {
  user: AccessUser | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  hasRole: (role: string) => boolean;
  hasAnyRole: (roles: string[]) => boolean;
  hasAllRoles: (roles: string[]) => boolean;
  hasPermission: (permission: string) => boolean;
  hasAnyPermission: (permissions: string[]) => boolean;
  hasAllPermissions: (permissions: string[]) => boolean;
}

function normalize(value: string): string {
  return value.trim().toLowerCase();
}

export function hasRoleAccess(
  userRoles: readonly string[],
  requiredRoles: readonly string[],
  requireAll = false,
): boolean {
  if (requiredRoles.length === 0) return true;
  const held = new Set(userRoles.map(normalize));
  return requireAll
    ? requiredRoles.every((role) => held.has(normalize(role)))
    : requiredRoles.some((role) => held.has(normalize(role)));
}

export function hasPermissionAccess(
  userPermissions: readonly string[],
  requiredPermissions: readonly string[],
  requireAll = false,
): boolean {
  if (requiredPermissions.length === 0) return true;
  const held = new Set(userPermissions.map(normalize));
  if (held.has("*")) return true;
  return requireAll
    ? requiredPermissions.every((perm) => held.has(normalize(perm)))
    : requiredPermissions.some((perm) => held.has(normalize(perm)));
}

const DEFAULT_CONTEXT: AccessContextValue = {
  user: null,
  isLoading: false,
  isAuthenticated: false,
  hasRole: () => false,
  hasAnyRole: () => false,
  hasAllRoles: () => false,
  hasPermission: () => false,
  hasAnyPermission: () => false,
  hasAllPermissions: () => false,
};

const AccessContext = createContext<AccessContextValue>(DEFAULT_CONTEXT);

export interface AccessProviderProps {
  user: AccessUser | null;
  isLoading?: boolean;
  children: ReactNode;
}

export function AccessProvider({ user, isLoading = false, children }: AccessProviderProps) {
  const value = useMemo<AccessContextValue>(() => {
    const roles = user?.roles ?? [];
    const permissions = user?.permissions ?? [];

    return {
      user,
      isLoading,
      isAuthenticated: Boolean(user),
      hasRole: (role) => hasRoleAccess(roles, [role]),
      hasAnyRole: (req) => hasRoleAccess(roles, req, false),
      hasAllRoles: (req) => hasRoleAccess(roles, req, true),
      hasPermission: (perm) => hasPermissionAccess(permissions, [perm]),
      hasAnyPermission: (req) => hasPermissionAccess(permissions, req, false),
      hasAllPermissions: (req) => hasPermissionAccess(permissions, req, true),
    };
  }, [user, isLoading]);

  return <AccessContext.Provider value={value}>{children}</AccessContext.Provider>;
}

export function useAccess(): AccessContextValue {
  return useContext(AccessContext);
}

export interface AccessDeniedStateProps {
  title?: string;
  description?: string;
  requiredLabel?: string;
  icon?: ReactNode;
  action?: ReactNode;
  className?: string;
}

export function AccessDeniedState({
  title = "Access restricted",
  description = "You do not have permission to view this section. Contact a clinic administrator if you believe this is a mistake.",
  requiredLabel,
  icon,
  action,
  className,
}: AccessDeniedStateProps) {
  return (
    <Card
      role="alert"
      className={cn(
        "flex flex-col items-center gap-3 border-surface-slate bg-surface-canvas/80 px-6 py-8 text-center",
        className,
      )}
    >
      <div
        className="flex h-12 w-12 items-center justify-center rounded-full border border-brand-navy/15 bg-brand-navy/8 text-brand-navy"
        aria-hidden="true"
      >
        {icon ?? <Lock className="h-5 w-5" />}
      </div>
      <div className="max-w-md">
        <h4 className="text-sm font-semibold text-text-primary">{title}</h4>
        <p className="mt-1 text-xs leading-relaxed text-text-muted">{description}</p>
      </div>
      {requiredLabel && (
        <span className="inline-flex items-center gap-1.5 rounded-full border border-surface-slate bg-surface-card px-2.5 py-1 text-[11px] font-medium text-text-muted">
          <ShieldAlert className="h-3.5 w-3.5 text-brand-primary" aria-hidden="true" />
          Requires: {requiredLabel}
        </span>
      )}
      {action && <div className="mt-1">{action}</div>}
    </Card>
  );
}

export interface RoleGateProps {
  /** Allowed role names (case-insensitive). */
  roles: string[];
  /** Require every listed role instead of any one role. */
  requireAll?: boolean;
  /** Optional explicit role list overriding `AccessProvider`. */
  currentRoles?: string[];
  /** Custom fallback rendered when access is denied. Defaults to `null`. */
  fallback?: ReactNode;
  /** Render the standard `AccessDeniedState` card when denied and no `fallback` is given. */
  showDeniedState?: boolean;
  deniedTitle?: string;
  deniedDescription?: string;
  children: ReactNode;
}

export function RoleGate({
  roles,
  requireAll = false,
  currentRoles,
  fallback,
  showDeniedState = false,
  deniedTitle,
  deniedDescription,
  children,
}: RoleGateProps) {
  const access = useAccess();
  const effectiveRoles = currentRoles ?? access.user?.roles ?? [];

  if (!currentRoles && access.isLoading) {
    return null;
  }

  const allowed = hasRoleAccess(effectiveRoles, roles, requireAll);
  if (allowed) {
    return <>{children}</>;
  }

  if (fallback !== undefined) {
    return <>{fallback}</>;
  }

  if (showDeniedState) {
    return (
      <AccessDeniedState
        title={deniedTitle}
        description={deniedDescription}
        requiredLabel={roles.join(requireAll ? " + " : " or ")}
      />
    );
  }

  return null;
}

export interface PermissionGateProps {
  /** Required permission keys (respects wildcard `"*"`). */
  permissions: string[];
  /** Require every listed permission instead of any one permission. */
  requireAll?: boolean;
  /** Optional explicit permission list overriding `AccessProvider`. */
  currentPermissions?: string[];
  /** Custom fallback rendered when access is denied. Defaults to `null`. */
  fallback?: ReactNode;
  /** Render the standard `AccessDeniedState` card when denied and no `fallback` is given. */
  showDeniedState?: boolean;
  deniedTitle?: string;
  deniedDescription?: string;
  children: ReactNode;
}

export function PermissionGate({
  permissions,
  requireAll = false,
  currentPermissions,
  fallback,
  showDeniedState = false,
  deniedTitle,
  deniedDescription,
  children,
}: PermissionGateProps) {
  const access = useAccess();
  const effectivePermissions = currentPermissions ?? access.user?.permissions ?? [];

  if (!currentPermissions && access.isLoading) {
    return null;
  }

  const allowed = hasPermissionAccess(effectivePermissions, permissions, requireAll);
  if (allowed) {
    return <>{children}</>;
  }

  if (fallback !== undefined) {
    return <>{fallback}</>;
  }

  if (showDeniedState) {
    return (
      <AccessDeniedState
        title={deniedTitle}
        description={deniedDescription}
        requiredLabel={permissions.join(requireAll ? " + " : " or ")}
      />
    );
  }

  return null;
}
