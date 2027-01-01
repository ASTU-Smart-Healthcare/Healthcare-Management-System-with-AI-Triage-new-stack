import type { AccessUser } from "@/components/ui";
import { apiFetch } from "@/lib/api/client";

export const AUTH_STORAGE_KEY = "hms_auth_session_v1";

export type AuthSource = "api" | "demo";

export interface AuthSession {
  accessToken: string | null;
  user: AccessUser;
  source: AuthSource;
}

export interface RolePreset {
  value: string;
  label: string;
  permissions: string[];
  description: string;
}

/**
 * Local dev role presets aligned with `admin_config/seeds/roles.json`,
 * `triage`, and `clinical` permission keys.
 */
export const ROLE_PRESETS: RolePreset[] = [
  {
    value: "administrator",
    label: "Administrator",
    permissions: ["*"],
    description: "Full access to departments, roles, schedules, and clinical views.",
  },
  {
    value: "doctor",
    label: "Doctor",
    permissions: [
      "system:read",
      "department.read",
      "schedule.read",
      "patient.read",
      "triage:read",
      "triage:override",
      "clinical:read",
      "clinical:write",
    ],
    description: "Consultation notes, diagnoses, and triage overrides.",
  },
  {
    value: "nurse",
    label: "Nurse",
    permissions: [
      "system:read",
      "department.read",
      "schedule.read",
      "patient.read",
      "triage:read",
      "triage:write",
      "triage:override",
    ],
    description: "Triage intake, vitals entry, and emergency escalation.",
  },
  {
    value: "receptionist",
    label: "Receptionist",
    permissions: [
      "system:read",
      "department.read",
      "schedule.read",
      "patient.read",
      "patient.write",
    ],
    description: "Patient registration and appointment scheduling.",
  },
  {
    value: "patient",
    label: "Patient",
    permissions: ["system:read", "department.read", "schedule.read"],
    description: "Self-triage and personal appointment portal.",
  },
];

interface DevTokenResponse {
  access_token: string;
  token_type: string;
}

export function loadStoredSession(): AuthSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(AUTH_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as AuthSession;
    if (!parsed?.user?.user_id || !Array.isArray(parsed.user.roles)) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function saveStoredSession(session: AuthSession | null): void {
  if (typeof window === "undefined") return;
  try {
    if (!session) {
      window.localStorage.removeItem(AUTH_STORAGE_KEY);
    } else {
      window.localStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(session));
    }
  } catch {
    // Ignore storage quota or private browsing errors.
  }
}

export interface SignInParams {
  userId: string;
  displayName?: string;
  role: string;
}

/**
 * Signs in via the backend `POST /api/v1/dev/token` + `GET /api/v1/auth/me`
 * when running locally against FastAPI. Falls back cleanly to a local preview
 * session if the backend is offline.
 */
export async function signInLocalDev({
  userId,
  displayName,
  role,
}: SignInParams): Promise<AuthSession> {
  const preset = ROLE_PRESETS.find((r) => r.value === role) ?? ROLE_PRESETS[0];
  const trimmedId = userId.trim();
  const trimmedName = displayName?.trim() || preset.label;

  try {
    const tokenRes = await apiFetch<DevTokenResponse>("/api/v1/dev/token", {
      method: "POST",
      body: JSON.stringify({
        user_id: trimmedId,
        roles: [preset.value],
        permissions: preset.permissions,
      }),
    });

    const me = await apiFetch<AccessUser>("/api/v1/auth/me", {
      token: tokenRes.access_token,
    });

    const session: AuthSession = {
      accessToken: tokenRes.access_token,
      user: {
        ...me,
        full_name: me.full_name || trimmedName,
      },
      source: "api",
    };
    saveStoredSession(session);
    return session;
  } catch {
    const demoSession: AuthSession = {
      accessToken: null,
      user: {
        user_id: trimmedId,
        email: trimmedId.includes("@") ? trimmedId : null,
        full_name: trimmedName,
        roles: [preset.value],
        permissions: preset.permissions,
      },
      source: "demo",
    };
    saveStoredSession(demoSession);
    return demoSession;
  }
}
