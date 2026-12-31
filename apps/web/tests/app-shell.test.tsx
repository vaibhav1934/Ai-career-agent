import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AppShell } from "@/src/components/app-shell";
import { SessionProvider } from "@/src/features/auth/session";
import { defaultUser, response, setupBackend } from "./backend";

vi.mock("next/navigation", () => ({ usePathname: () => "/profile" }));

describe("shared application shell", () => {
  it("shows private navigation only for a verified, non-revalidating session", async () => {
    setupBackend();
    render(
      <SessionProvider>
        <AppShell><main>Profile content</main></AppShell>
      </SessionProvider>,
    );

    const navigation = await screen.findByRole("navigation", { name: "Primary navigation" });
    expect(screen.getByRole("link", { name: "Home" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "Profile" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Jobs" })).toHaveAttribute("href", "/jobs");
    expect(screen.getByRole("link", { name: "Matches" })).toHaveAttribute("href", "/matches");
    expect(screen.getByRole("button", { name: "Sign out" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Skip to content" })).toHaveAttribute("href", "#main-content");

    let finish: ((value: Response) => void) | undefined;
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    fireEvent.focus(window);
    await waitFor(() => expect(navigation).not.toBeVisible());
    expect(screen.queryByText("synthetic@example.invalid")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Sign out" })).not.toBeInTheDocument();

    await act(async () => finish?.(response(defaultUser)));
    expect(await screen.findByRole("navigation", { name: "Primary navigation" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Sign out" })).toBeInTheDocument();
  });
});
