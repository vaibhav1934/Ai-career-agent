import type { components } from "@ai-career-agent/api-client";
import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { QueryProvider } from "@/src/components/query-provider";
import { AuthHome } from "@/src/features/auth/auth-home";
import { SessionProvider, useSession } from "@/src/features/auth/session";
import { JobDetailPage } from "@/src/features/jobs/job-detail-page";
import { JobsPage } from "@/src/features/jobs/jobs-page";
import { ProfilePage } from "@/src/features/profile/profile-page";
import { getQueryClient } from "@/src/lib/query-client";
import { defaultUser, response, setupBackend } from "./backend";

type Job = components["schemas"]["JobResponse"];
const sourceId = "11111111-2222-3333-4444-555555555555";
const firstId = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa";
const secondId = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb";
const date = "2026-01-01T00:00:00Z";
const job = (id = firstId, title = "Synthetic job"): Job => ({
  id, title, organization: "Synthetic organization", location: "Remote", description: "Synthetic description",
  provider: "greenhouse", source_id: sourceId, external_id: "external-1", source_url: "https://example.invalid/job",
  first_seen_at: date, last_seen_at: date, source_updated_at: null, status: "active",
});
const page = (items: Job[], next_after: string | null = null) => ({ items, next_after });

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

function setupJobs(handler: (request: Request) => Promise<Response> | Response = () => response(page([job()]))) {
  const backend = setupBackend();
  const original = vi.mocked(globalThis.fetch).getMockImplementation()!;
  const requests: Request[] = [];
  vi.mocked(globalThis.fetch).mockImplementation((input, init) => {
    if (input instanceof Request && new URL(input.url).pathname.startsWith("/api/v1/jobs")) {
      requests.push(input);
      return Promise.resolve(handler(input));
    }
    return original(input, init);
  });
  return { backend, requests };
}

function Controls() {
  const { session, refresh, expire, logout } = useSession();
  return (
    <>
      <p data-testid="identity">{session.status === "authenticated" ? session.user.id : session.status}</p>
      <button onClick={() => void refresh()}>Test refresh</button>
      <button onClick={() => void refresh(false)}>Test silent refresh</button>
      <button onClick={expire}>Test expire</button>
      <button onClick={() => void logout()}>Test logout</button>
    </>
  );
}

function renderWithSession(content: React.ReactNode, controls = false) {
  return render(<SessionProvider><QueryProvider>{controls && <Controls />}{content}</QueryProvider></SessionProvider>);
}

afterEach(() => getQueryClient().clear());

describe("M03-F03B jobs", () => {
  it.each(["anonymous", "unverified"])("does not fetch jobs for an %s session", async (state) => {
    const { backend, requests } = setupJobs();
    if (state === "anonymous") backend.authenticated = false;
    else backend.user.email_verified = false;
    renderWithSession(<><JobsPage /><JobDetailPage jobId={firstId} /></>);
    await screen.findAllByText(state === "anonymous"
      ? "Please sign in to browse jobs." : "Verify your email address to access the application.");
    expect(requests).toHaveLength(0);
    expect(screen.queryByText("Synthetic job")).not.toBeInTheDocument();
  });

  it("shows loading, then an empty page using a no-store request with a signal", async () => {
    const pending = deferred<Response>();
    const dispatch = deferred<void>();
    const { requests } = setupJobs(() => pending.promise);
    const originalFetch = vi.mocked(globalThis.fetch).getMockImplementation()!;
    vi.mocked(globalThis.fetch).mockImplementation((input, init) => {
      if (input instanceof Request && new URL(input.url).pathname === "/api/v1/jobs") {
        return dispatch.promise.then(() => originalFetch(input, init));
      }
      return originalFetch(input, init);
    });
    renderWithSession(<JobsPage />);
    expect(await screen.findByText("Loading jobs…")).toBeInTheDocument();
    expect(requests).toHaveLength(0);
    dispatch.resolve();
    await waitFor(() => expect(requests).toHaveLength(1));
    expect(requests[0].cache).toBe("no-store");
    expect(requests[0].signal).toBeInstanceOf(AbortSignal);
    expect(new URL(requests[0].url).searchParams.get("limit")).toBe("50");
    await act(async () => pending.resolve(response(page([]))));
    expect(await screen.findByText("No jobs found.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /load more/i })).not.toBeInTheDocument();
  });

  it("applies only the supported filters, validates UUIDs and restarts the cursor", async () => {
    const { requests } = setupJobs(() => response(page([job()], firstId)));
    const user = userEvent.setup();
    renderWithSession(<JobsPage />);
    await screen.findByRole("link", { name: "Synthetic job" });
    expect(new URL(requests[0].url).searchParams.get("status")).toBe("active");
    await user.selectOptions(screen.getByLabelText("Status"), "stale");
    await waitFor(() => expect(requests).toHaveLength(2));
    await user.type(screen.getByLabelText("Source ID (optional UUID)"), "not-a-uuid");
    await user.click(screen.getByRole("button", { name: "Apply source filter" }));
    expect(screen.getByLabelText("Source ID (optional UUID)")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a UUID");
    expect(requests).toHaveLength(2);
    await user.clear(screen.getByLabelText("Source ID (optional UUID)"));
    await user.type(screen.getByLabelText("Source ID (optional UUID)"), sourceId.toUpperCase());
    await user.click(screen.getByRole("button", { name: "Apply source filter" }));
    await waitFor(() => expect(requests).toHaveLength(3));
    const params = new URL(requests[2].url).searchParams;
    expect(Object.fromEntries(params.entries())).toEqual({ limit: "50", status: "stale", source_id: sourceId });
    expect(screen.queryByRole("option", { name: /all/i })).not.toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Status"), "removed");
    await waitFor(() => expect(new URL(requests[3].url).searchParams.get("status")).toBe("removed"));
  });

  it("starts a new filter from the first page after loading a cursor", async () => {
    const { requests } = setupJobs((request) => new URL(request.url).searchParams.has("after")
      ? response(page([job(secondId, "Second job")])) : response(page([job()], firstId)));
    const user = userEvent.setup();
    renderWithSession(<JobsPage />);
    await user.click(await screen.findByRole("button", { name: "Load more" }));
    await screen.findByRole("link", { name: "Second job" });
    await user.selectOptions(screen.getByLabelText("Status"), "stale");
    await waitFor(() => expect(requests).toHaveLength(3));
    expect(new URL(requests[2].url).searchParams.has("after")).toBe(false);
    expect(screen.queryByRole("link", { name: "Second job" })).not.toBeInTheDocument();
  });

  it("disables pagination while fetching and preserves pages across a failed next page and retry", async () => {
    const next = deferred<Response>();
    let attempts = 0;
    const { requests } = setupJobs((request) => {
      if (!new URL(request.url).searchParams.has("after")) return response(page([job()], firstId));
      attempts += 1;
      if (attempts === 1) return next.promise;
      return response(page([job(secondId, "Second job")]));
    });
    const user = userEvent.setup();
    renderWithSession(<JobsPage />);
    await user.click(await screen.findByRole("button", { name: "Load more" }));
    expect(screen.getByRole("button", { name: "Loading more…" })).toBeDisabled();
    expect(new URL(requests[1].url).searchParams.get("after")).toBe(firstId);
    await act(async () => next.resolve(response({ detail: "private detail" }, 503)));
    expect(await screen.findByRole("alert")).toHaveTextContent("temporarily unavailable");
    expect(screen.getByRole("link", { name: "Synthetic job" })).toBeInTheDocument();
    expect(screen.queryByText("private detail")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry loading more" }));
    expect(await screen.findByRole("link", { name: "Second job" })).toBeInTheDocument();
    expect(requests).toHaveLength(3);
    expect(screen.queryByRole("button", { name: /load more/i })).not.toBeInTheDocument();
  });

  it("does not issue duplicate next-page requests for rapid repeated clicks", async () => {
    const pending = deferred<Response>();
    const { requests } = setupJobs((request) => new URL(request.url).searchParams.has("after")
      ? pending.promise : response(page([job()], firstId)));
    renderWithSession(<JobsPage />);
    const more = await screen.findByRole("button", { name: "Load more" });
    act(() => {
      fireEvent.click(more);
      fireEvent.click(more);
    });
    await waitFor(() => expect(requests).toHaveLength(2));
    await act(async () => pending.resolve(response(page([job(secondId, "Second job")]))));
    expect(await screen.findByRole("link", { name: "Second job" })).toBeInTheDocument();
  });

  it("renders provenance, freshness and hostile content as text with a safe external link", async () => {
    const hostile = "<img src=x onerror=alert(1)>\n<script>bad()</script>";
    const item = { ...job(), title: hostile, description: hostile, status: "removed" as const };
    const { requests } = setupJobs(() => response(item));
    renderWithSession(<JobDetailPage jobId={firstId} />);
    const heading = await screen.findByRole("heading", { level: 2 });
    expect(heading).toHaveTextContent("<img");
    expect(document.querySelector("img")).toBeNull();
    expect(document.querySelector("script")).toBeNull();
    expect(screen.getAllByText((text) => text.includes("<img src=x")).length).toBeGreaterThan(0);
    expect(screen.getByText("removed")).toBeInTheDocument();
    expect(screen.getByText(/locally observed missing, not that the position was filled/)).toBeInTheDocument();
    expect(screen.getByText(sourceId)).toBeInTheDocument();
    expect(screen.getByText("external-1")).toBeInTheDocument();
    expect(screen.getAllByText(date)).toHaveLength(2);
    expect(screen.getByText("Unknown")).toBeInTheDocument();
    const link = screen.getByRole("link", { name: "Open source page" });
    expect(link).toHaveAttribute("href", "https://example.invalid/job");
    expect(link).toHaveAttribute("target", "_blank");
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
    expect(requests[0].cache).toBe("no-store");
    expect(screen.queryByText(/match score|resume|apply now|verified job/i)).not.toBeInTheDocument();
  });

  it.each(["javascript:alert(1)", `https://${["user", "pass"].join(":")}@example.invalid/job`, null])(
    "does not link unsafe or missing source URL %s", async (url) => {
      setupJobs(() => response({ ...job(), source_url: url }));
      renderWithSession(<JobDetailPage jobId={firstId} />);
      expect(await screen.findByText("Source link unavailable")).toBeInTheDocument();
      expect(screen.queryByRole("link", { name: "Open source page" })).not.toBeInTheDocument();
    },
  );

  it("shows a provider update timestamp without substituting a fetch time", async () => {
    const updated = "2025-12-01T10:00:00Z";
    setupJobs(() => response({ ...job(), source_updated_at: updated, location: null }));
    renderWithSession(<JobDetailPage jobId={firstId} />);
    expect(await screen.findByText(updated)).toHaveAttribute("datetime", updated);
    expect(screen.queryByText("Remote")).not.toBeInTheDocument();
    expect(screen.queryByText("Unknown")).not.toBeInTheDocument();
  });

  it("reports and retries an initial list failure without disclosing response details", async () => {
    let fail = true;
    const { requests } = setupJobs(() => fail ? response({ detail: "internal detail" }, 503) : response(page([job()])));
    const user = userEvent.setup();
    renderWithSession(<JobsPage />);
    expect(await screen.findByRole("alert")).not.toHaveTextContent("internal detail");
    fail = false;
    await user.click(screen.getByRole("button", { name: "Retry loading jobs" }));
    await screen.findByRole("link", { name: "Synthetic job" });
    expect(requests).toHaveLength(2);
  });

  it.each([404, 422, 503])("shows a generic detail error for HTTP %s and permits retry", async (status) => {
    let failed = false;
    const { requests } = setupJobs(() => {
      if (!failed) { failed = true; return response({ detail: "secret internal detail" }, status); }
      return response(job());
    });
    const user = userEvent.setup();
    renderWithSession(<JobDetailPage jobId={firstId} />);
    expect(await screen.findByRole("alert")).not.toHaveTextContent("secret internal detail");
    await user.click(screen.getByRole("button", { name: "Retry loading job" }));
    expect(await screen.findByRole("heading", { name: "Synthetic job" })).toBeInTheDocument();
    expect(requests).toHaveLength(2);
  });

  it("hides results and starts no new query during revalidation, preserving filters afterward", async () => {
    const { requests } = setupJobs();
    const user = userEvent.setup();
    renderWithSession(<JobsPage />, true);
    await screen.findByRole("link", { name: "Synthetic job" });
    await user.selectOptions(screen.getByLabelText("Status"), "stale");
    await waitFor(() => expect(requests).toHaveLength(2));
    const pending = deferred<Response>();
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => pending.promise);
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    expect(await screen.findByText("Checking your session…")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Synthetic job" })).not.toBeInTheDocument();
    expect(requests).toHaveLength(2);
    await act(async () => pending.resolve(response(defaultUser)));
    expect(await screen.findByLabelText("Status")).toHaveValue("stale");
  });

  it("completes the gate when a silent refresh supersedes a pending visible refresh", async () => {
    setupJobs();
    const user = userEvent.setup();
    renderWithSession(<JobsPage />, true);
    await screen.findByRole("link", { name: "Synthetic job" });
    const pending = deferred<Response>();
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => pending.promise);
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    await screen.findByText("Checking your session…");
    await user.click(screen.getByRole("button", { name: "Test silent refresh" }));
    expect(await screen.findByRole("link", { name: "Synthetic job" })).toBeInTheDocument();
    await act(async () => pending.resolve(response({ ...defaultUser, id: "old-user" })));
    expect(screen.getByTestId("identity")).toHaveTextContent("user-1");
  });

  it("does not start a stale pagination click in the same event batch as revalidation", async () => {
    const pending = deferred<Response>();
    const { requests } = setupJobs(() => response(page([job()], firstId)));
    renderWithSession(<JobsPage />, true);
    const more = await screen.findByRole("button", { name: "Load more" });
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => pending.promise);
    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "Test refresh" }));
      fireEvent.click(more);
    });
    expect(requests).toHaveLength(1);
    expect(screen.queryByRole("link", { name: "Synthetic job" })).not.toBeInTheDocument();
    await act(async () => pending.resolve(response(defaultUser)));
    expect(await screen.findByRole("link", { name: "Synthetic job" })).toBeInTheDocument();
  });

  it.each([401, 403])("ignores delayed user A HTTP %s after switching to B", async (status) => {
    const pending = deferred<Response>();
    const { backend, requests } = setupJobs(() => requests.length === 1 ? pending.promise : response(page([job(secondId, "User B job")])));
    const user = userEvent.setup();
    renderWithSession(<JobsPage />, true);
    await waitFor(() => expect(requests).toHaveLength(1));
    backend.user = { ...backend.user, id: "user-2" };
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    expect(await screen.findByRole("link", { name: "User B job" })).toBeInTheDocument();
    expect(requests[0].signal.aborted).toBe(true);
    await act(async () => pending.resolve(response({ detail: "old denial" }, status)));
    expect(screen.getByTestId("identity")).toHaveTextContent("user-2");
    expect(screen.getByRole("link", { name: "User B job" })).toBeInTheDocument();
    expect(getQueryClient().getQueryData(["jobs", "list", "user-1", "active", null])).toBeUndefined();
  });

  it("does not publish a late successful response after a user switch", async () => {
    const pending = deferred<Response>();
    const { backend, requests } = setupJobs(() => requests.length === 1 ? pending.promise : response(page([job(secondId, "User B job")])));
    const user = userEvent.setup();
    renderWithSession(<JobsPage />, true);
    await waitFor(() => expect(requests).toHaveLength(1));
    backend.user = { ...backend.user, id: "user-2" };
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    await screen.findByRole("link", { name: "User B job" });
    await act(async () => pending.resolve(response(page([job(firstId, "User A old job")]))));
    expect(screen.queryByText("User A old job")).not.toBeInTheDocument();
    expect(getQueryClient().getQueryData(["jobs", "list", "user-1", "active", null])).toBeUndefined();
  });

  it("hides and clears cached results when session revalidation fails", async () => {
    setupJobs();
    const user = userEvent.setup();
    renderWithSession(<JobsPage />, true);
    await screen.findByRole("link", { name: "Synthetic job" });
    vi.mocked(globalThis.fetch).mockResolvedValueOnce(response({}, 503));
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    expect(await screen.findByText("Authentication is temporarily unavailable.")).toBeInTheDocument();
    expect(screen.queryByText("Synthetic job")).not.toBeInTheDocument();
    expect(getQueryClient().getQueryData(["jobs", "list", "user-1", "active", null])).toBeUndefined();
  });

  it("expires the current user on 401 and clears cached jobs", async () => {
    const { requests } = setupJobs(() => response({}, 401));
    renderWithSession(<JobsPage />, true);
    expect(await screen.findByText("Please sign in to browse jobs.")).toBeInTheDocument();
    expect(screen.getByTestId("identity")).toHaveTextContent("anonymous");
    expect(requests).toHaveLength(1);
    expect(getQueryClient().getQueryData(["jobs", "list", "user-1", "active", null])).toBeUndefined();
  });

  it("revalidates once on 403 and requires an explicit retry", async () => {
    let deny = true;
    const { backend, requests } = setupJobs(() => deny ? response({}, 403) : response(page([job()])));
    const user = userEvent.setup();
    renderWithSession(<JobsPage />);
    expect(await screen.findByRole("button", { name: "Retry loading jobs" })).toBeInTheDocument();
    await waitFor(() => expect(backend.log.filter((entry) => entry.path === "/api/v1/auth/me")).toHaveLength(2));
    expect(requests).toHaveLength(1);
    expect(screen.getByLabelText("Status")).toBeDisabled();
    expect(screen.getByLabelText("Source ID (optional UUID)")).toBeDisabled();
    deny = false;
    await user.click(screen.getByRole("button", { name: "Retry loading jobs" }));
    expect(await screen.findByRole("link", { name: "Synthetic job" })).toBeInTheDocument();
    expect(screen.getByLabelText("Status")).toBeEnabled();
    expect(requests).toHaveLength(2);
  });

  it("hides already loaded pages when a next-page request is denied", async () => {
    const { requests } = setupJobs((request) => new URL(request.url).searchParams.has("after")
      ? response({}, 403) : response(page([job()], firstId)));
    const user = userEvent.setup();
    renderWithSession(<JobsPage />);
    await user.click(await screen.findByRole("button", { name: "Load more" }));
    expect(await screen.findByRole("button", { name: "Retry loading jobs" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Synthetic job" })).not.toBeInTheDocument();
    expect(requests).toHaveLength(2);
  });

  it.each(["expire", "logout"])("clears results and cache on %s", async (action) => {
    setupJobs();
    const user = userEvent.setup();
    renderWithSession(<JobsPage />, true);
    await screen.findByRole("link", { name: "Synthetic job" });
    await user.click(screen.getByRole("button", { name: `Test ${action}` }));
    expect(await screen.findByText("Please sign in to browse jobs.")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Synthetic job" })).not.toBeInTheDocument();
    expect(getQueryClient().getQueryData(["jobs", "list", "user-1", "active", null])).toBeUndefined();
  });

  it("shows verified-user navigation from home and profile without changing their shells", async () => {
    setupJobs();
    renderWithSession(<><AuthHome authError={null} /><ProfilePage /></>);
    expect(screen.getByRole("heading", { name: "AI Career Agent" })).toBeInTheDocument();
    const links = await screen.findAllByRole("link", { name: "Browse jobs" });
    expect(links).toHaveLength(2);
    links.forEach((link) => expect(link).toHaveAttribute("href", "/jobs"));
    expect(screen.getByRole("heading", { name: "Candidate profile" })).toBeInTheDocument();
  });

  it("hides home and profile jobs links for unverified users", async () => {
    const { backend } = setupJobs();
    backend.user.email_verified = false;
    renderWithSession(<><AuthHome authError={null} /><ProfilePage /></>);
    await screen.findAllByText("Verify your email address to access the application.");
    expect(screen.queryByRole("link", { name: "Browse jobs" })).not.toBeInTheDocument();
  });

  it("hides home and profile jobs links while revalidating", async () => {
    setupJobs();
    const user = userEvent.setup();
    renderWithSession(<><AuthHome authError={null} /><ProfilePage /></>, true);
    await screen.findAllByRole("link", { name: "Browse jobs" });
    const pending = deferred<Response>();
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => pending.promise);
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    await waitFor(() => expect(screen.queryAllByRole("link", { name: "Browse jobs" })).toHaveLength(0));
    await act(async () => pending.resolve(response(defaultUser)));
    expect(await screen.findAllByRole("link", { name: "Browse jobs" })).toHaveLength(2);
  });
});
