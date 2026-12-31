"use client";

import { BriefcaseBusiness, ChartNoAxesCombined, House, LogOut, UserRound } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Button } from "@/src/components/ui/button";
import { sessionError, useSession } from "@/src/features/auth/session";

const navigation = [
  { href: "/", label: "Home", icon: House },
  { href: "/profile", label: "Profile", icon: UserRound },
  { href: "/jobs", label: "Jobs", icon: BriefcaseBusiness },
  { href: "/matches", label: "Matches", icon: ChartNoAxesCombined },
] as const;

function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { session, revalidating, refresh, expire, logout } = useSession();
  const [logoutBusy, setLogoutBusy] = useState(false);
  const [logoutError, setLogoutError] = useState<string | null>(null);
  const verified = session.status === "authenticated" && session.user.email_verified && !revalidating;
  const authenticated = session.status === "authenticated" && !revalidating;
  const showAccount = authenticated && pathname !== "/";

  const signOut = async () => {
    if (logoutBusy) return;
    setLogoutBusy(true);
    setLogoutError(null);
    try {
      await logout();
    } catch (error) {
      const detail = await sessionError(error, { refresh: () => refresh(false), expire });
      setLogoutError(`Sign-out failed. Your session may still be active. ${detail}`);
    } finally {
      setLogoutBusy(false);
    }
  };

  return (
    <>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="app-header">
        <div className="app-header-inner">
          <Link className="brand" href="/" aria-label="AI Career Agent home">
            <span className="brand-mark" aria-hidden="true"><BriefcaseBusiness size={19} /></span>
            <span>Career Agent</span>
          </Link>
          {verified && (
            <nav className="primary-nav" aria-label="Primary navigation">
              {navigation.map(({ href, label, icon: Icon }) => {
                const active = isActive(pathname, href);
                return (
                  <Link
                    key={href}
                    href={href}
                    aria-current={active ? "page" : undefined}
                    className={`nav-link${active ? " nav-link-active" : ""}`}
                  >
                    <Icon size={16} aria-hidden="true" />
                    {label}
                  </Link>
                );
              })}
            </nav>
          )}
          {showAccount && session.status === "authenticated" && (
            <div className="account-controls">
              <span className="account-email">{session.user.email}</span>
              <Button variant="outline" size="sm" disabled={logoutBusy} onClick={() => void signOut()}>
                <LogOut size={16} aria-hidden="true" />
                {logoutBusy ? "Signing out…" : "Sign out"}
              </Button>
            </div>
          )}
        </div>
        {logoutError && (
          <div className="logout-recovery" role="alert">
            <span>{logoutError}</span>
            {session.status !== "authenticated" && (
              <>
                <Button variant="outline" size="sm" disabled={logoutBusy} onClick={() => void signOut()}>
                  Retry sign out
                </Button>
                <Button variant="ghost" size="sm" disabled={logoutBusy} onClick={() => {
                  void refresh().then((user) => { if (user) setLogoutError(null); });
                }}>
                  Check current session
                </Button>
              </>
            )}
          </div>
        )}
      </header>
      <div id="main-content" tabIndex={-1} className="app-content">
        {children}
      </div>
    </>
  );
}
