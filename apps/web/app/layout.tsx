import type { Metadata } from "next";
import type { ReactNode } from "react";
import { QueryProvider } from "@/src/components/query-provider";
import { SessionProvider } from "@/src/features/auth/session";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Career Agent",
  description: "Local development scaffold",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en">
      <body><SessionProvider><QueryProvider>{children}</QueryProvider></SessionProvider></body>
    </html>
  );
}
