import type { Metadata } from "next";
import type { ReactNode } from "react";
import { SessionProvider } from "@/src/features/auth/session";
import "./globals.css";

export const metadata: Metadata = {
  title: "AI Career Agent",
  description: "Local development scaffold",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en">
      <body><SessionProvider>{children}</SessionProvider></body>
    </html>
  );
}
