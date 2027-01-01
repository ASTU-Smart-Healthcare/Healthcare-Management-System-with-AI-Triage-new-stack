"use client";

import { useEffect, useState } from "react";

/**
 * Smart polling helper matching SRS 4.11:
 * Polls every `intervalMs` (default 20s) ONLY while the browser tab is visible.
 */
export function useVisiblePolling(callback: () => void, intervalMs = 20_000): boolean {
  const [isVisible, setIsVisible] = useState(true);

  useEffect(() => {
    const updateVisibility = () => {
      setIsVisible(document.visibilityState === "visible");
    };
    updateVisibility();
    document.addEventListener("visibilitychange", updateVisibility);
    return () => document.removeEventListener("visibilitychange", updateVisibility);
  }, []);

  useEffect(() => {
    if (!isVisible) return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        callback();
      }
    }, intervalMs);
    return () => window.clearInterval(timer);
  }, [callback, intervalMs, isVisible]);

  return isVisible;
}
