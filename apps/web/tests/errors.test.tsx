import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { SessionProvider } from "@/src/features/auth/session";
import { ProfilePage } from "@/src/features/profile/profile-page";
import { setupBackend } from "./backend";

describe("safe private error handling", () => {
  it("refreshes the session on 403 but never retries the mutation", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><ProfilePage /></SessionProvider>);
    await screen.findByRole("button", { name: "Save profile" });
    backend.nextWriteStatus = 403;
    await user.click(screen.getByRole("button", { name: "Save profile" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("security token or request origin was rejected");
    expect(backend.log.filter((entry) => entry.path === "/api/v1/profile" && entry.method === "PUT")).toHaveLength(1);
    expect(backend.log.filter((entry) => entry.path === "/api/v1/auth/me")).toHaveLength(2);
    expect(backend.log.find((entry) => entry.method === "PUT")?.csrf).toBe(backend.user.csrf_token);
    expect(screen.queryByText(/unsafe internal detail/)).not.toBeInTheDocument();
  });

  it("uses a separate fixed policy message for other 403 responses", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><ProfilePage /></SessionProvider>);
    await screen.findByRole("button", { name: "Save profile" });
    backend.nextWriteStatus = 403;
    backend.denialDetail = "<script>unsafe internal detail</script>";
    await user.click(screen.getByRole("button", { name: "Save profile" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("not permitted by the current policy");
    expect(screen.queryByText(/unsafe internal detail/)).not.toBeInTheDocument();
    expect(backend.log.filter((entry) => entry.path === "/api/v1/profile" && entry.method === "PUT")).toHaveLength(1);
  });

  it("distinguishes an unverified session after a 403 and hides private state", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><ProfilePage /></SessionProvider>);
    await screen.findByRole("button", { name: "Save profile" });
    backend.nextWriteStatus = 403;
    backend.unverifyOnFailure = true;
    await user.click(screen.getByRole("button", { name: "Save profile" }));
    expect(await screen.findByText("Verify your email address to access the application.")).toBeInTheDocument();
    expect(screen.queryByDisplayValue("Synthetic Candidate")).not.toBeInTheDocument();
    expect(backend.log.filter((entry) => entry.path === "/api/v1/profile" && entry.method === "PUT")).toHaveLength(1);
  });

  it("clears private state on 401 and never retries the write", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><ProfilePage /></SessionProvider>);
    await screen.findByRole("button", { name: "Save profile" });
    backend.nextWriteStatus = 401;
    await user.click(screen.getByRole("button", { name: "Save profile" }));
    expect(await screen.findByText("Please sign in to manage your profile.")).toBeInTheDocument();
    expect(screen.queryByDisplayValue("Synthetic Candidate")).not.toBeInTheDocument();
    expect(backend.log.filter((entry) => entry.path === "/api/v1/profile" && entry.method === "PUT")).toHaveLength(1);
  });

  it("does not apply a stale dashboard mutation to a newly signed-in account", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><ProfilePage /></SessionProvider>);
    await screen.findByRole("button", { name: "Delete profile" });
    const originalToken = backend.user.csrf_token;
    backend.user = { ...backend.user, id: "user-2", csrf_token: "y".repeat(64) };
    backend.profile = { ...backend.profile!, id: "profile-2", full_name: "Other synthetic candidate" };
    await user.click(screen.getByRole("button", { name: "Delete profile" }));
    await user.click(screen.getByRole("button", { name: "Permanently delete" }));
    await waitFor(() => expect(backend.log.some((entry) => entry.path === "/api/v1/profile" && entry.method === "DELETE")).toBe(true));
    expect(backend.profile?.full_name).toBe("Other synthetic candidate");
    expect(backend.log.find((entry) => entry.method === "DELETE")?.csrf).toBe(originalToken);
    expect(backend.log.filter((entry) => entry.path === "/api/v1/profile" && entry.method === "DELETE")).toHaveLength(1);
  });

  it.each([422, 500, 503])("shows a fixed safe message for %s", async (status) => {
    const backend = setupBackend();
    const user = userEvent.setup();
    render(<SessionProvider><ProfilePage /></SessionProvider>);
    await screen.findByRole("button", { name: "Save profile" });
    backend.nextWriteStatus = status;
    await user.click(screen.getByRole("button", { name: "Save profile" }));
    await waitFor(() => expect(screen.getByRole("alert")).toBeInTheDocument());
    expect(screen.queryByText(/unsafe internal detail/)).not.toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent(status === 422 ? "Please check your entries" : "temporarily unavailable");
  });
});
