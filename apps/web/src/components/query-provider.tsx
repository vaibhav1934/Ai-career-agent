"use client";

import { QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { clearQueryClient, getQueryClient } from "@/src/lib/query-client";

export function QueryProvider({ children }: { children: ReactNode }) {
  const client = getQueryClient();
  const [ready, setReady] = useState(() =>
    client.getQueryCache().getAll().length === 0 && client.getMutationCache().getAll().length === 0,
  );

  useEffect(() => {
    if (ready) return;
    clearQueryClient(client);
    let active = true;
    void Promise.resolve().then(() => { if (active) setReady(true); });
    return () => { active = false; };
  }, [client, ready]);

  useEffect(() => () => clearQueryClient(client), [client]);

  return (
    <QueryClientProvider client={client}>
      {ready ? children : <p role="status">Checking your session…</p>}
    </QueryClientProvider>
  );
}
