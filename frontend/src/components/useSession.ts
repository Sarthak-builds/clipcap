"use client";

import { useSyncExternalStore } from "react";
import type { EditorSession, SessionState } from "../lib/session";

export function useSessionState(session: EditorSession): SessionState {
  return useSyncExternalStore(
    (fn) => session.subscribe(fn),
    () => session.getState(),
    () => session.getState(),
  );
}
