"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";

import { AccessProvider, ToastProvider } from "@/components/ui";

export function AppProviders({ children }: { children: ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 15_000,
            retry: 1,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <AccessProvider user={null}>
        <ToastProvider>{children}</ToastProvider>
      </AccessProvider>
    </QueryClientProvider>
  );
}
