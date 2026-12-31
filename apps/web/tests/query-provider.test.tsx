import { useQuery, useQueryClient } from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { QueryProvider } from "@/src/components/query-provider";
import { AuthHome } from "@/src/features/auth/auth-home";
import { SessionProvider, useSession } from "@/src/features/auth/session";
import { getQueryClient } from "@/src/lib/query-client";
import { response, setupBackend } from "./backend";

function Probe() {
  const client = useQueryClient();
  const { session, refresh, expire } = useSession();
  return (
    <>
      <p>{session.status === "authenticated" ? session.user.id : session.status}</p>
      <button onClick={() => client.setQueryData(["synthetic"], "old data")}>Cache data</button>
      <button onClick={() => void refresh()}>Refresh session</button>
      <button onClick={() => void refresh(false)}>Refresh silently</button>
      <button onClick={expire}>Expire session</button>
    </>
  );
}

function CacheObserver({ observe }: { observe: (identity: string, value: unknown) => void }) {
  const { session } = useSession();
  const client = useQueryClient();
  const identity = session.status === "authenticated" && session.user.email_verified
    ? session.user.id
    : session.status === "authenticated" ? "unverified" : session.status;
  observe(identity, client.getQueryData(["synthetic"]));
  return null;
}

function QueryObserver({ observe }: { observe: (identity: string, value: unknown) => void }) {
  const { session } = useSession();
  const { data } = useQuery({ queryKey: ["synthetic"], queryFn: async () => "new data", enabled: false });
  const identity = session.status === "authenticated" && session.user.email_verified
    ? session.user.id
    : session.status === "authenticated" ? "unverified" : session.status;
  observe(identity, data);
  return null;
}

afterEach(() => getQueryClient().clear());

describe("query provider", () => {
  it("uses fresh server clients and a stable browser client", () => {
    expect(getQueryClient()).toBe(getQueryClient());
    const browserWindow = window;
    try {
      vi.stubGlobal("window", undefined);
      expect(getQueryClient()).not.toBe(getQueryClient());
    } finally {
      vi.stubGlobal("window", browserWindow);
    }
  });

  it("clears cached data when the authenticated user changes or becomes unverified", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    const observations: Array<{ identity: string; value: unknown }> = [];
    const queryObservations: Array<{ identity: string; value: unknown }> = [];
    render(
      <SessionProvider><QueryProvider>
        <Probe />
        <AuthHome authError={null} />
        <CacheObserver observe={(identity, value) => observations.push({ identity, value })} />
        <QueryObserver observe={(identity, value) => queryObservations.push({ identity, value })} />
      </QueryProvider></SessionProvider>,
    );
    await screen.findByText("user-1");
    await user.click(screen.getByRole("button", { name: "Cache data" }));
    expect(getQueryClient().getQueryData(["synthetic"])).toBe("old data");
    backend.user = { ...backend.user, id: "user-2" };
    await user.click(screen.getByRole("button", { name: "Refresh session" }));
    await screen.findByText("user-2");
    await waitFor(() => expect(getQueryClient().getQueryData(["synthetic"])).toBeUndefined());
    expect(observations.some(({ identity, value }) => identity === "user-2" && value === "old data")).toBe(false);
    expect(queryObservations.some(({ identity, value }) => identity === "user-2" && value === "old data")).toBe(false);
    await user.click(screen.getByRole("button", { name: "Cache data" }));
    backend.user.email_verified = false;
    await user.click(screen.getByRole("button", { name: "Refresh session" }));
    await screen.findByText("Verify your email address to access the application.");
    await waitFor(() => expect(getQueryClient().getQueryData(["synthetic"])).toBeUndefined());
    expect(observations.some(({ identity, value }) => identity === "unverified" && value === "old data")).toBe(false);
    expect(queryObservations.some(({ identity, value }) => identity === "unverified" && value === "old data")).toBe(false);
  });

  it("isolates a pre-existing browser cache on provider mount", async () => {
    const backend = setupBackend();
    backend.authenticated = false;
    getQueryClient().setQueryData(["synthetic"], "old data");
    const observations: unknown[] = [];
    render(
      <SessionProvider><QueryProvider>
        <AuthHome authError={null} />
        <CacheObserver observe={(_identity, value) => observations.push(value)} />
      </QueryProvider></SessionProvider>,
    );
    await screen.findByText("Sign in or create an account to continue.");
    await waitFor(() => expect(getQueryClient().getQueryData(["synthetic"])).toBeUndefined());
    expect(observations).not.toContain("old data");
  });

  it.each(["http", "network"])("clears the cache if a silent refresh fails (%s)", async (failure) => {
    setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><QueryProvider><Probe /></QueryProvider></SessionProvider>);
    await screen.findByText("user-1");
    await user.click(screen.getByRole("button", { name: "Cache data" }));
    if (failure === "http") vi.mocked(globalThis.fetch).mockResolvedValueOnce(response({}, 503));
    else vi.mocked(globalThis.fetch).mockRejectedValueOnce(new Error("synthetic network failure"));
    await user.click(screen.getByRole("button", { name: "Refresh silently" }));
    await screen.findByText("unavailable");
    expect(getQueryClient().getQueryData(["synthetic"])).toBeUndefined();
  });

  it.each(["user", "verification"])("clears the cache after a silent %s change", async (change) => {
    const backend = setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><QueryProvider><Probe /></QueryProvider></SessionProvider>);
    await screen.findByText("user-1");
    await user.click(screen.getByRole("button", { name: "Cache data" }));
    backend.user = change === "user"
      ? { ...backend.user, id: "user-2" }
      : { ...backend.user, email_verified: false };
    await user.click(screen.getByRole("button", { name: "Refresh silently" }));
    await screen.findByText("unavailable");
    expect(getQueryClient().getQueryData(["synthetic"])).toBeUndefined();
  });

  it("preserves the cache after a successful silent refresh of the same identity", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><QueryProvider><Probe /></QueryProvider></SessionProvider>);
    await screen.findByText("user-1");
    await user.click(screen.getByRole("button", { name: "Cache data" }));
    await user.click(screen.getByRole("button", { name: "Refresh silently" }));
    await waitFor(() => expect(backend.log.filter(({ path }) => path === "/api/v1/auth/me")).toHaveLength(2));
    expect(screen.getByText("user-1")).toBeInTheDocument();
    expect(getQueryClient().getQueryData(["synthetic"])).toBe("old data");
  });

  it("clears the cache on session expiry", async () => {
    setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><QueryProvider><Probe /></QueryProvider></SessionProvider>);
    await screen.findByText("user-1");
    await user.click(screen.getByRole("button", { name: "Cache data" }));
    await user.click(screen.getByRole("button", { name: "Expire session" }));
    await screen.findByText("anonymous");
    expect(getQueryClient().getQueryData(["synthetic"])).toBeUndefined();
  });

  it("cancels pending work on logout and preserves the existing sign-out error UI", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    const observations: Array<{ identity: string; value: unknown }> = [];
    render(
      <SessionProvider><QueryProvider>
        <Probe />
        <AuthHome authError={null} />
        <QueryObserver observe={(identity, value) => observations.push({ identity, value })} />
      </QueryProvider></SessionProvider>,
    );
    await screen.findByText("user-1");
    await user.click(screen.getByRole("button", { name: "Cache data" }));
    let aborted = false;
    void getQueryClient().fetchQuery({
      queryKey: ["pending"],
      queryFn: ({ signal }) => new Promise<never>((_resolve, reject) => {
        signal.addEventListener("abort", () => {
          aborted = true;
          reject(new Error("cancelled"));
        });
      }),
    }).catch(() => undefined);
    backend.nextLogoutStatus = 503;
    await user.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Sign-out failed");
    await waitFor(() => expect(aborted).toBe(true));
    expect(getQueryClient().getQueryData(["pending"])).toBeUndefined();
    expect(observations.some(({ identity, value }) => identity === "anonymous" && value === "old data")).toBe(false);
    expect(screen.getByRole("button", { name: "Retry sign out" })).toBeInTheDocument();
    await act(async () => { await user.click(screen.getByRole("button", { name: "Retry sign out" })); });
    expect(await screen.findByText("Sign in or create an account to continue.")).toBeInTheDocument();
  });
});
