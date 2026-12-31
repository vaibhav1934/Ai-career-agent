import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AppShell } from "@/src/components/app-shell";
import { QueryProvider } from "@/src/components/query-provider";
import { SessionProvider } from "@/src/features/auth/session";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Career Agent",
  description: "A focused workspace for truthful, evidence-aware career preparation.",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <SessionProvider>
          <QueryProvider>
            <AppShell>{children}</AppShell>
          </QueryProvider>
        </SessionProvider>
      </body>
    </html>
  );
}
