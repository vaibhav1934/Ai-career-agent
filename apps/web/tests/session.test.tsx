import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLayoutEffect, useRef } from "react";
import { describe, expect, it, vi } from "vitest";
import { AuthHome } from "@/src/features/auth/auth-home";
import { authErrorMessage } from "@/src/features/auth/auth-error";
import { SessionProvider, useSession } from "@/src/features/auth/session";
import { defaultUser, response, setupBackend } from "./backend";

function Probe() {
  const { session, refresh } = useSession();
  return (
    <>
      <p>{session.status === "authenticated" ? session.user.email : session.status}</p>
      <button onClick={() => void refresh()}>Refresh</button>
    </>
  );
}

describe("session and authentication", () => {
  it("uses fixed error banners and GET authentication forms", async () => {
    const backend = setupBackend();
    backend.authenticated = false;
    expect(authErrorMessage("?auth_error=invalid")).toBe("Sign-in could not be completed.");
    expect(authErrorMessage("?auth_error=%3Cscript%3E")).toBeNull();
    render(<SessionProvider><AuthHome authError={authErrorMessage("?auth_error=invalid")} /></SessionProvider>);
    expect(await screen.findByText("Sign in or create an account to continue.")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Sign-in could not be completed.");
    const form = screen.getByRole("button", { name: "Sign in" }).closest("form");
    expect(form).toHaveAttribute("method", "get");
    expect(form).toHaveAttribute("action", "http://localhost:8000/api/v1/auth/oidc/start");
  });

  it("ignores an older response even if the request does not honor abort", async () => {
    const pending: Array<(value: Response) => void> = [];
    vi.mocked(globalThis.fetch).mockImplementation(() => new Promise((resolve) => pending.push(resolve)));
    render(<SessionProvider><Probe /></SessionProvider>);
    await waitFor(() => expect(pending).toHaveLength(1));
    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    await waitFor(() => expect(pending).toHaveLength(2));
    await act(async () => pending[1](response({ ...defaultUser, email: "new@example.invalid" })));
    expect(await screen.findByText("new@example.invalid")).toBeInTheDocument();
    await act(async () => pending[0](response({ ...defaultUser, email: "old@example.invalid" })));
    expect(screen.queryByText("old@example.invalid")).not.toBeInTheDocument();
    expect(screen.getByText("new@example.invalid")).toBeInTheDocument();
  });

  it("hides private identity while a session revalidation is pending", async () => {
    setupBackend();
    render(<SessionProvider><AuthHome authError={null} /></SessionProvider>);
    const identity = await screen.findByText("synthetic@example.invalid");
    let finish: ((value: Response) => void) | undefined;
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    fireEvent.focus(window);
    await waitFor(() => expect(identity).not.toBeVisible());
    await act(async () => finish?.(response({ ...defaultUser, id: "user-2", email: "other@example.invalid" })));
    expect(await screen.findByText("other@example.invalid")).toBeVisible();
    expect(screen.queryByText("synthetic@example.invalid")).not.toBeInTheDocument();
  });

  it("revalidates when focus arrives as the authenticated view is committed", async () => {
    setupBackend();
    const backendFetch = vi.mocked(globalThis.fetch).getMockImplementation()!;
    let finish: ((value: Response) => void) | undefined;
    let requests = 0;
    vi.mocked(globalThis.fetch).mockImplementation((input, init) => {
      if (++requests === 2) return new Promise((resolve) => { finish = resolve; });
      return backendFetch(input, init);
    });

    function FocusOnAuthentication() {
      const { session } = useSession();
      const fired = useRef(false);
      useLayoutEffect(() => {
        if (session.status === "authenticated" && !fired.current) {
          fired.current = true;
          window.dispatchEvent(new Event("focus"));
        }
      }, [session]);
      return null;
    }

    render(<SessionProvider><FocusOnAuthentication /><AuthHome authError={null} /></SessionProvider>);
    await waitFor(() => expect(requests).toBe(2));
    expect(screen.getByText("synthetic@example.invalid")).not.toBeVisible();
    expect(finish).toBeDefined();
    await act(async () => finish!(response({ ...defaultUser, id: "user-2", email: "other@example.invalid" })));
    expect(await screen.findByText("other@example.invalid")).toBeVisible();
  });

  it("clears the authenticated view immediately on logout", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><AuthHome authError={null} /></SessionProvider>);
    expect(await screen.findByText("synthetic@example.invalid")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Sign out" }));
    expect(screen.queryByText("synthetic@example.invalid")).not.toBeInTheDocument();
    expect(await screen.findByText("Sign in or create an account to continue.")).toBeInTheDocument();
    expect(backend.log.filter((entry) => entry.path === "/api/v1/auth/logout")).toHaveLength(1);
  });

  it("refreshes after a denied logout without retrying it", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><AuthHome authError={null} /></SessionProvider>);
    await screen.findByText("synthetic@example.invalid");
    backend.nextLogoutStatus = 403;
    await user.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("security token or request origin was rejected");
    expect(backend.log.filter((entry) => entry.path === "/api/v1/auth/logout")).toHaveLength(1);
    expect(backend.log.filter((entry) => entry.path === "/api/v1/auth/me")).toHaveLength(2);
    expect(screen.queryByText("synthetic@example.invalid")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Retry sign out" })).toBeInTheDocument();
  });

  it("keeps a failed logout private and offers an explicit retry", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><AuthHome authError={null} /></SessionProvider>);
    await screen.findByText("synthetic@example.invalid");
    backend.nextLogoutStatus = 503;
    await user.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Sign-out failed. Your session may still be active.");
    expect(screen.queryByText("synthetic@example.invalid")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sign in" })).not.toBeInTheDocument();
    expect(backend.authenticated).toBe(true);
    expect(backend.log.filter((entry) => entry.path === "/api/v1/auth/logout")).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "Retry sign out" }));
    expect(await screen.findByText("Sign in or create an account to continue.")).toBeInTheDocument();
    expect(backend.authenticated).toBe(false);
    expect(backend.log.filter((entry) => entry.path === "/api/v1/auth/logout")).toHaveLength(2);
  });

  it("offers a retry when logout fails before receiving a response", async () => {
    const backend = setupBackend();
    const originalFetch = vi.mocked(globalThis.fetch).getMockImplementation()!;
    let fail = true;
    vi.mocked(globalThis.fetch).mockImplementation(async (input, init) => {
      if (fail && input instanceof Request && input.url.endsWith("/api/v1/auth/logout")) {
        fail = false;
        throw new TypeError("Synthetic network error");
      }
      return originalFetch(input, init);
    });
    const user = userEvent.setup();
    render(<SessionProvider><AuthHome authError={null} /></SessionProvider>);
    await screen.findByText("synthetic@example.invalid");
    await user.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Sign-out failed.");
    expect(backend.authenticated).toBe(true);
    await user.click(screen.getByRole("button", { name: "Retry sign out" }));
    expect(await screen.findByText("Sign in or create an account to continue.")).toBeInTheDocument();
    expect(backend.authenticated).toBe(false);
  });
});
