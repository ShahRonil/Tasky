"use client";

import { useEffect } from "react";

/** Browser-only hotkey when the tab is focused. Desktop app uses system-wide shortcut. */
export function useVoiceHotkey(onOpen: () => void, enabled = true) {
  useEffect(() => {
    if (!enabled || window.tasky?.isDesktop) return;

    const handler = (e: KeyboardEvent) => {
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.shiftKey && e.key.toLowerCase() === "k") {
        e.preventDefault();
        onOpen();
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [onOpen, enabled]);
}

/** System-wide hotkey via Electron — works when app is in tray/background. */
export function useDesktopVoiceBridge(onOpen: () => void) {
  useEffect(() => {
    if (!window.tasky?.isDesktop) return;
    return window.tasky.onOpenVoice(onOpen);
  }, [onOpen]);
}

export function isDesktopApp(): boolean {
  return Boolean(typeof window !== "undefined" && window.tasky?.isDesktop);
}
