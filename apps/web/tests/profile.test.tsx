import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { SessionProvider, useSession } from "@/src/features/auth/session";
import { ProfilePage } from "@/src/features/profile/profile-page";
import { makeEvidence, makeFact, response, setupBackend } from "./backend";

function renderProfile() {
  return render(<SessionProvider><ProfilePage /></SessionProvider>);
}

function LogoutProbe() {
  const { logout } = useSession();
  return <button type="button" onClick={() => void logout()}>Sign out from test</button>;
}

describe("profile workflows", () => {
  it("hides private profile data while account revalidation is pending", async () => {
    const backend = setupBackend();
    renderProfile();
    const input = await screen.findByDisplayValue("Synthetic Candidate");
    let finish: ((value: Response) => void) | undefined;
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    fireEvent.focus(window);
    await waitFor(() => expect(input).not.toBeVisible());
    backend.user = { ...backend.user, id: "user-2", email: "other@example.invalid", csrf_token: "y".repeat(64) };
    backend.profile = { ...backend.profile!, id: "profile-2", full_name: "Other synthetic candidate" };
    await act(async () => finish?.(response(backend.user)));
    expect(await screen.findByDisplayValue("Other synthetic candidate")).toBeVisible();
    expect(screen.queryByDisplayValue("Synthetic Candidate")).not.toBeInTheDocument();
  });

  it("does not start a profile write after logout during the pre-save read", async () => {
    setupBackend();
    const originalFetch = vi.mocked(globalThis.fetch).getMockImplementation()!;
    let delay = false;
    let release: (() => void) | undefined;
    let writeRequests = 0;
    vi.mocked(globalThis.fetch).mockImplementation(async (input, init) => {
      if (input instanceof Request && input.method === "PUT" && input.url.endsWith("/api/v1/profile")) writeRequests += 1;
      const result = await originalFetch(input, init);
      if (delay && input instanceof Request && input.method === "GET" && input.url.endsWith("/api/v1/profile")) {
        await new Promise<void>((resolve) => { release = resolve; });
      }
      return result;
    });
    const user = userEvent.setup();
    render(<SessionProvider><LogoutProbe /><ProfilePage /></SessionProvider>);
    await screen.findByRole("button", { name: "Save profile" });
    delay = true;
    await user.click(screen.getByRole("button", { name: "Save profile" }));
    await waitFor(() => expect(release).toBeDefined());
    await user.click(screen.getByRole("button", { name: "Sign out from test" }));
    await screen.findByText("Please sign in to manage your profile.");
    await act(async () => release?.());
    expect(writeRequests).toBe(0);
  });

  it("creates and updates all profile fields, then confirms hard deletion", async () => {
    const backend = setupBackend({ profile: null });
    const user = userEvent.setup();
    renderProfile();
    expect(await screen.findByText("No profile yet")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Full name"), "Synthetic Candidate");
    await user.selectOptions(screen.getByLabelText("Requires visa sponsorship"), "yes");
    await user.click(screen.getByRole("button", { name: "Save profile" }));
    await screen.findByRole("button", { name: "Delete profile" });
    expect(backend.log.find((entry) => entry.method === "PUT" && entry.path === "/api/v1/profile")?.body).toEqual({
      full_name: "Synthetic Candidate", headline: null, location_country: null, location_city: null,
      requires_visa_sponsorship: true,
    });
    await user.clear(screen.getByLabelText("Full name"));
    await user.type(screen.getByLabelText("Full name"), "Updated Candidate");
    await user.selectOptions(screen.getByLabelText("Requires visa sponsorship"), "unknown");
    await user.click(screen.getByRole("button", { name: "Save profile" }));
    await waitFor(() => expect(backend.profile?.full_name).toBe("Updated Candidate"));
    expect(backend.profile?.requires_visa_sponsorship).toBeNull();
    await user.click(screen.getByRole("button", { name: "Delete profile" }));
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent("permanently deletes your profile, all facts, evidence, and links");
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(backend.profile).not.toBeNull();
    await user.click(screen.getByRole("button", { name: "Delete profile" }));
    await user.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Permanently delete" }));
    expect(await screen.findByText("No profile yet")).toBeInTheDocument();
    expect(backend.profile).toBeNull();
  });

  it("creates, confirms, unconfirms, edits and deletes facts without inventing provenance", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    renderProfile();
    await screen.findByRole("heading", { name: "Facts" });
    await user.type(screen.getByLabelText("Fact label"), "Synthetic skill");
    await user.click(screen.getByRole("button", { name: "Add fact" }));
    await screen.findByRole("heading", { name: "Synthetic skill" });
    expect(backend.facts[0].provenance).toBe("candidate_entered");
    await user.click(screen.getByRole("button", { name: "Confirm fact" }));
    expect(await screen.findByText("Candidate confirmed")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Mark unconfirmed" }));
    expect(await screen.findByText("Unconfirmed")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Confirm fact" }));
    await screen.findByText("Candidate confirmed");
    await user.click(screen.getByRole("button", { name: "Edit Synthetic skill" }));
    expect(screen.getByText(/Editing content changes a candidate-confirmed fact/)).toBeInTheDocument();
    const article = screen.getByRole("heading", { name: "Synthetic skill" }).closest("article");
    expect(article).not.toBeNull();
    const edit = within(article!);
    await user.clear(edit.getByLabelText("Fact label"));
    await user.type(edit.getByLabelText("Fact label"), "Edited skill");
    await user.click(edit.getByRole("button", { name: "Save fact" }));
    await screen.findByRole("heading", { name: "Edited skill" });
    expect(screen.getByText("Unconfirmed")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Edit Edited skill" }));
    const editAgain = within(screen.getByRole("heading", { name: "Edited skill" }).closest("article")!);
    await user.click(editAgain.getByLabelText("Reconfirm this content"));
    await user.click(editAgain.getByRole("button", { name: "Save fact" }));
    expect(await screen.findByText("Candidate confirmed")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Delete Edited skill" }));
    await waitFor(() => expect(backend.facts).toHaveLength(0));
  });

  it("creates, edits, links, unlinks and deletes metadata-only evidence", async () => {
    const backend = setupBackend({ facts: [makeFact("fact-1", "Synthetic skill")] });
    const user = userEvent.setup();
    renderProfile();
    await screen.findByRole("heading", { name: "Facts" });
    await user.type(screen.getByLabelText("Evidence title"), "Synthetic reference");
    await user.type(screen.getByLabelText("Reference URL"), "https://example.invalid/work");
    await user.click(screen.getByRole("button", { name: "Add evidence" }));
    await screen.findByRole("heading", { name: "Synthetic reference" });
    const link = screen.getByRole("link", { name: "https://example.invalid/work" });
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    await user.selectOptions(screen.getByLabelText("Evidence for Synthetic skill"), "evidence-new");
    await user.click(screen.getByRole("button", { name: "Link evidence" }));
    expect(await screen.findByRole("button", { name: "Unlink Synthetic reference from Synthetic skill" })).toBeInTheDocument();
    expect(backend.facts[0].confirmation_state).toBe("unconfirmed");
    expect(backend.log.some((entry) => entry.method === "PUT" && entry.path.endsWith("/facts/fact-1/evidence/evidence-new"))).toBe(true);
    await user.click(screen.getByRole("button", { name: "Unlink Synthetic reference from Synthetic skill" }));
    await waitFor(() => expect(backend.links.get("fact-1")?.size).toBe(0));
    await user.click(screen.getByRole("button", { name: "Edit Synthetic reference" }));
    const editor = within(screen.getByRole("heading", { name: "Synthetic reference" }).closest("article")!);
    await user.clear(editor.getByLabelText("Evidence title"));
    await user.type(editor.getByLabelText("Evidence title"), "Updated reference");
    await user.click(editor.getByRole("button", { name: "Save evidence" }));
    await screen.findByRole("heading", { name: "Updated reference" });
    await user.click(screen.getByRole("button", { name: "Delete Updated reference" }));
    await waitFor(() => expect(backend.evidence).toHaveLength(0));
  });

  it("paginates facts and evidence with bounded requests", async () => {
    const backend = setupBackend({
      facts: Array.from({ length: 51 }, (_, index) => makeFact(String(index))),
      evidence: Array.from({ length: 51 }, (_, index) => makeEvidence(String(index))),
    });
    const user = userEvent.setup();
    renderProfile();
    await screen.findByRole("button", { name: "Load more facts" });
    expect(screen.queryByRole("heading", { name: "Fact 50" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Load more facts" }));
    expect(await screen.findByRole("heading", { name: "Fact 50" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Load more evidence" }));
    expect(await screen.findByRole("heading", { name: "Evidence 50" })).toBeInTheDocument();
    expect(backend.log.some((entry) => entry.path.endsWith("/facts") && entry.query.includes("limit=50") && entry.query.includes("offset=50"))).toBe(true);
    expect(backend.log.some((entry) => entry.path.endsWith("/evidence") && entry.query.includes("limit=50") && entry.query.includes("offset=50"))).toBe(true);
  });

  it("reports a saved fact separately from a failed refresh and blocks another write until reload", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    renderProfile();
    await screen.findByRole("heading", { name: "Facts" });
    await user.type(screen.getByLabelText("Fact label"), "Saved once");
    backend.nextProfileReadStatus = 503;
    await user.click(screen.getByRole("button", { name: "Add fact" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Your change was saved, but the view could not be refreshed.");
    expect(backend.facts).toHaveLength(1);
    expect(screen.getByRole("button", { name: "Add fact" })).toBeDisabled();
    expect(screen.getByLabelText("Fact label")).toHaveValue("");
    await user.click(screen.getByRole("button", { name: "Retry loading" }));
    await screen.findByRole("heading", { name: "Saved once" });
    expect(screen.getByRole("button", { name: "Add fact" })).toBeEnabled();
    expect(backend.log.filter((entry) => entry.method === "POST" && entry.path.endsWith("/facts"))).toHaveLength(1);
  });

  it("requires reconciliation when a fact write commits but its response is lost", async () => {
    const backend = setupBackend();
    const originalFetch = vi.mocked(globalThis.fetch).getMockImplementation()!;
    let loseResponse = true;
    vi.mocked(globalThis.fetch).mockImplementation(async (input, init) => {
      if (loseResponse && input instanceof Request && input.method === "POST" && input.url.endsWith("/api/v1/profile/facts")) {
        loseResponse = false;
        await originalFetch(input, init);
        throw new TypeError("Synthetic lost response");
      }
      return originalFetch(input, init);
    });
    const user = userEvent.setup();
    renderProfile();
    await screen.findByRole("heading", { name: "Facts" });
    await user.type(screen.getByLabelText("Fact label"), "Possibly saved");
    await user.click(screen.getByRole("button", { name: "Add fact" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The request may have completed. Refresh and check before retrying.");
    expect(screen.getByRole("button", { name: "Add fact" })).toBeDisabled();
    expect(backend.facts).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "Retry loading" }));
    await screen.findByRole("heading", { name: "Possibly saved" });
    expect(backend.log.filter((entry) => entry.method === "POST" && entry.path.endsWith("/facts"))).toHaveLength(1);
  });

  it("preserves dirty profile edits and blocks overwriting a refreshed server change", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    renderProfile();
    await screen.findByRole("heading", { name: "Facts" });
    await user.type(screen.getByLabelText("Headline"), "Local draft");
    backend.profile = { ...backend.profile!, location_city: "Updated elsewhere" };
    await user.type(screen.getByLabelText("Fact label"), "Refresh trigger");
    await user.click(screen.getByRole("button", { name: "Add fact" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Your profile changed elsewhere.");
    expect(screen.getByLabelText("Headline")).toHaveValue("Local draft");
    expect(screen.getByRole("button", { name: "Save profile" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Discard edits and load latest" }));
    expect(screen.getByLabelText("City")).toHaveValue("Updated elsewhere");
    expect(screen.getByRole("button", { name: "Save profile" })).toBeEnabled();
    expect(backend.log.filter((entry) => entry.method === "PUT" && entry.path === "/api/v1/profile")).toHaveLength(0);
  });

  it("updates an untouched profile form when a later reload returns new values", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    renderProfile();
    await screen.findByRole("heading", { name: "Facts" });
    backend.profile = { ...backend.profile!, location_city: "Updated elsewhere" };
    await user.type(screen.getByLabelText("Fact label"), "Refresh trigger");
    await user.click(screen.getByRole("button", { name: "Add fact" }));
    await waitFor(() => expect(screen.getByLabelText("City")).toHaveValue("Updated elsewhere"));
  });

  it("checks for server-side profile changes before saving an older draft", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    renderProfile();
    await screen.findByRole("button", { name: "Save profile" });
    await user.type(screen.getByLabelText("Headline"), "Local draft");
    backend.profile = { ...backend.profile!, location_city: "Updated elsewhere" };
    await user.click(screen.getByRole("button", { name: "Save profile" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Save profile" })).toBeDisabled());
    expect(screen.getByLabelText("Headline")).toHaveValue("Local draft");
    expect(backend.log.filter((entry) => entry.method === "PUT" && entry.path === "/api/v1/profile")).toHaveLength(0);
    await user.click(screen.getByRole("button", { name: "Discard edits and load latest" }));
    expect(screen.getByLabelText("City")).toHaveValue("Updated elsewhere");
  });

  it("shows a failed hard deletion inside the confirmation dialog", async () => {
    const backend = setupBackend();
    const user = userEvent.setup();
    renderProfile();
    await screen.findByRole("button", { name: "Delete profile" });
    await user.click(screen.getByRole("button", { name: "Delete profile" }));
    backend.nextWriteStatus = 503;
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Permanently delete" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("temporarily unavailable");
    expect(backend.profile).not.toBeNull();
    expect(within(dialog).getByRole("button", { name: "Permanently delete" })).toBeDisabled();
    await user.click(within(dialog).getByRole("button", { name: "Retry loading" }));
    await waitFor(() => expect(within(dialog).getByRole("button", { name: "Permanently delete" })).toBeEnabled());
  });

  it("reconciles an uncertain profile deletion within the dialog", async () => {
    const backend = setupBackend();
    const originalFetch = vi.mocked(globalThis.fetch).getMockImplementation()!;
    vi.mocked(globalThis.fetch).mockImplementation(async (input, init) => {
      if (input instanceof Request && input.method === "DELETE" && input.url.endsWith("/api/v1/profile")) {
        await originalFetch(input, init);
        throw new TypeError("Synthetic lost response");
      }
      return originalFetch(input, init);
    });
    const user = userEvent.setup();
    renderProfile();
    await user.click(await screen.findByRole("button", { name: "Delete profile" }));
    const dialog = screen.getByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: "Permanently delete" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("The request may have completed.");
    expect(backend.profile).toBeNull();
    await user.click(within(dialog).getByRole("button", { name: "Retry loading" }));
    expect(await within(dialog).findByText("The profile is no longer available. Close this dialog to continue.")).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "Permanently delete" })).toBeDisabled();
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    expect(screen.getByText("No profile yet")).toBeInTheDocument();
  });

  it("refreshes expanded fact links after linked evidence is edited or deleted", async () => {
    const backend = setupBackend({
      facts: [makeFact("fact-1", "Synthetic skill")],
      evidence: [makeEvidence("evidence-1", "Original reference")],
    });
    backend.links.set("fact-1", new Set(["evidence-1"]));
    const user = userEvent.setup();
    renderProfile();
    await screen.findByRole("heading", { name: "Facts" });
    await user.click(screen.getByRole("button", { name: "Show linked evidence" }));
    await screen.findByRole("button", { name: "Unlink Original reference from Synthetic skill" });
    await user.click(screen.getByRole("button", { name: "Edit Original reference" }));
    const editor = within(screen.getByRole("heading", { name: "Original reference" }).closest("article")!);
    await user.clear(editor.getByLabelText("Evidence title"));
    await user.type(editor.getByLabelText("Evidence title"), "Updated reference");
    await user.click(editor.getByRole("button", { name: "Save evidence" }));
    await screen.findByRole("button", { name: "Unlink Updated reference from Synthetic skill" });
    expect(screen.queryByRole("button", { name: "Unlink Original reference from Synthetic skill" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Delete Updated reference" }));
    await waitFor(() => {
      expect(backend.log.filter((entry) => entry.method === "GET" && entry.path.endsWith("/facts/fact-1/evidence")).length).toBeGreaterThanOrEqual(3);
      expect(screen.queryByText("Loading linked evidence…")).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "Unlink Updated reference from Synthetic skill" })).not.toBeInTheDocument();
    });
  });

  it("prevents concurrent linked-evidence page loads", async () => {
    const evidence = Array.from({ length: 51 }, (_, index) => makeEvidence(String(index)));
    const backend = setupBackend({ facts: [makeFact("fact-1")], evidence });
    backend.links.set("fact-1", new Set(evidence.map((item) => item.id)));
    const originalFetch = vi.mocked(globalThis.fetch).getMockImplementation()!;
    let release: (() => void) | undefined;
    let requests = 0;
    vi.mocked(globalThis.fetch).mockImplementation(async (input, init) => {
      if (input instanceof Request && input.url.includes("/facts/fact-1/evidence") && input.url.includes("offset=50")) {
        requests += 1;
        await new Promise<void>((resolve) => { release = resolve; });
      }
      return originalFetch(input, init);
    });
    const user = userEvent.setup();
    renderProfile();
    await screen.findByRole("heading", { name: "Facts" });
    await user.click(screen.getByRole("button", { name: "Show linked evidence" }));
    const more = await screen.findByRole("button", { name: "Load more linked evidence" });
    fireEvent.click(more);
    fireEvent.click(more);
    await waitFor(() => expect(requests).toBe(1));
    expect(more).toBeDisabled();
    release?.();
    await screen.findByRole("button", { name: "Unlink Evidence 50 from Fact fact-1" });
    expect(requests).toBe(1);
  });

  it.each(["facts", "evidence"] as const)("detects a shifted %s page and refreshes instead of appending", async (kind) => {
    const backend = setupBackend({
      facts: Array.from({ length: 51 }, (_, index) => makeFact(String(index))),
      evidence: Array.from({ length: 51 }, (_, index) => makeEvidence(String(index))),
    });
    const user = userEvent.setup();
    renderProfile();
    const more = await screen.findByRole("button", { name: `Load more ${kind}` });
    if (kind === "facts") backend.facts.unshift(makeFact("new"));
    else backend.evidence.unshift(makeEvidence("new"));
    await user.click(more);
    expect(await screen.findByRole("alert")).toHaveTextContent("The list changed while loading.");
    expect(screen.getByRole("heading", { name: kind === "facts" ? "Fact new" : "Evidence new" })).toBeInTheDocument();
  });

  it("detects a shifted boundary during a page request", async () => {
    const backend = setupBackend({ facts: Array.from({ length: 51 }, (_, index) => makeFact(String(index))) });
    const originalFetch = vi.mocked(globalThis.fetch).getMockImplementation()!;
    let shifted = false;
    vi.mocked(globalThis.fetch).mockImplementation(async (input, init) => {
      if (input instanceof Request && input.url.includes("/profile/facts?") && input.url.includes("offset=50") && !shifted) {
        shifted = true;
        backend.facts.shift();
      }
      return originalFetch(input, init);
    });
    const user = userEvent.setup();
    renderProfile();
    await user.click(await screen.findByRole("button", { name: "Load more facts" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("The list changed while loading.");
    expect(shifted).toBe(true);
    expect(screen.getByRole("heading", { name: "Fact 50" })).toBeInTheDocument();
  });

  it("renders invalid external URLs as plain text", async () => {
    const item = { ...makeEvidence("bad", "Unsafe synthetic reference"), reference_url: "javascript:alert(1)" };
    setupBackend({ evidence: [item] });
    renderProfile();
    await screen.findByRole("heading", { name: item.title });
    expect(screen.getByText("javascript:alert(1)").tagName).toBe("SPAN");
    expect(screen.queryByRole("link", { name: "javascript:alert(1)" })).not.toBeInTheDocument();
  });
});
