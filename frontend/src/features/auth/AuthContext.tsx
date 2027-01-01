"use client";

import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import { AccessProvider, type AccessUser } from "@/components/ui";
import {
  AUTH_STORAGE_KEY,
  loadStoredSession,
  saveStoredSession,
  signInLocalDev,
  type AuthSession,
  type AuthSource,
  type SignInParams,
} from "./auth";

interface AuthContextValue {
  user: AccessUser | null;
  accessToken: string | null;
  authSource: AuthSource | null;
  isAuthenticated: boolean;
  signIn: (params: SignInParams) => Promise<AuthSession>;
  signOut: () => void;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  accessToken: null,
  authSource: null,
  isAuthenticated: false,
  signIn: async () => {
    throw new Error("AuthProvider is not mounted.");
  },
  signOut: () => {},
});

const listeners = new Set<() => void>();
let cachedRaw: string | null | undefined = undefined;
let cachedSession: AuthSession | null = null;

function notifyListeners() {
  listeners.forEach((listener) => listener());
}

function subscribe(callback: () => void): () => void {
  listeners.add(callback);
  const handleStorage = (event: StorageEvent) => {
    if (event.key === AUTH_STORAGE_KEY) {
      cachedRaw = undefined;
      callback();
    }
  };
  if (typeof window !== "undefined") {
    window.addEventListener("storage", handleStorage);
  }
  return () => {
    listeners.delete(callback);
    if (typeof window !== "undefined") {
      window.removeEventListener("storage", handleStorage);
    }
  };
}

function getClientSnapshot(): AuthSession | null {
  if (typeof window === "undefined") return null;
  let raw: string | null = null;
  try {
    raw = window.localStorage.getItem(AUTH_STORAGE_KEY);
  } catch {
    return null;
  }
  if (raw === cachedRaw) return cachedSession;
  cachedRaw = raw;
  cachedSession = loadStoredSession();
  return cachedSession;
}

function getServerSnapshot(): AuthSession | null {
  return null;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const session = useSyncExternalStore(subscribe, getClientSnapshot, getServerSnapshot);

  const signIn = useCallback(async (params: SignInParams) => {
    const next = await signInLocalDev(params);
    cachedRaw = undefined;
    notifyListeners();
    return next;
  }, []);

  const signOut = useCallback(() => {
    saveStoredSession(null);
    cachedRaw = undefined;
    notifyListeners();
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user: session?.user ?? null,
      accessToken: session?.accessToken ?? null,
      authSource: session?.source ?? null,
      isAuthenticated: Boolean(session?.user),
      signIn,
      signOut,
    }),
    [session, signIn, signOut],
  );

  return (
    <AuthContext.Provider value={value}>
      <AccessProvider user={session?.user ?? null}>{children}</AccessProvider>
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  return useContext(AuthContext);
}
