import type { components } from "@ai-career-agent/api-client";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { QueryProvider } from "@/src/components/query-provider";
import { AuthHome } from "@/src/features/auth/auth-home";
import { SessionProvider, useSession } from "@/src/features/auth/session";
import { JobDetailPage } from "@/src/features/jobs/job-detail-page";
import { JobsPage } from "@/src/features/jobs/jobs-page";
import { MatchesPage } from "@/src/features/matches/matches-page";
import { ProfilePage } from "@/src/features/profile/profile-page";
import { getQueryClient } from "@/src/lib/query-client";
import { defaultUser, response, setupBackend } from "./backend";

type Created = components["schemas"]["MatchCreated"];
type Item = components["schemas"]["MatchItem"];
type Job = components["schemas"]["JobResponse"];
const runId = "11111111-2222-3333-4444-555555555555";
const jobId = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa";
const sourceId = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb";
const date = "2026-01-01T00:00:00Z";
const created = (): Created => ({
  run_id: runId, rubric_version: "v1", created_at: date,
  expires_at: new Date(Date.now() + 60 * 60 * 1000).toISOString(), count: 1, next_after: null,
});
const job = (): Job => ({
  id: jobId, title: "Synthetic job", organization: "Example", location: "Remote",
  description: "Synthetic job description", status: "active", provider: "greenhouse",
  source_id: sourceId, source_url: "https://example.invalid/job", external_id: "job-1",
  first_seen_at: date, last_seen_at: date, source_updated_at: null,
});
const item = (): Item => ({
  job_id: jobId, rank: 1, eligibility: "unknown", snapshot_status: "active",
  current_job: { ...job(), updated_at: date },
  analysis: {
    mandatory_coverage: { total: 3, supported_with_evidence: 1, candidate_asserted_only: 1, not_documented_in_profile: 1, uncertain_requirement: 1 },
    preferred_coverage: { total: 0, supported_with_evidence: 0, candidate_asserted_only: 0, not_documented_in_profile: 0, uncertain_requirement: 0 },
    unknown_priority_count: 1,
    findings: [
      { term_code: "python", priority: "mandatory", gap_category: "supported_with_evidence", matched_fact_ids: [], evidence_reference_ids: [] },
      { term_code: "sql", priority: "mandatory", gap_category: "candidate_asserted_only", matched_fact_ids: [], evidence_reference_ids: [] },
      { term_code: "react", priority: "mandatory", gap_category: "not_documented_in_profile", matched_fact_ids: [], evidence_reference_ids: [] },
      { term_code: "unrecognized", priority: "unknown", gap_category: "uncertain_requirement", matched_fact_ids: [], evidence_reference_ids: [] },
    ],
  },
});
const page = (items: Item[], next_after: string | null = null) => ({ items, next_after });
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}
function setupMatches(handler?: (request: Request) => Promise<Response> | Response) {
  const backend = setupBackend();
  const original = vi.mocked(globalThis.fetch).getMockImplementation()!;
  const requests: Request[] = [];
  vi.mocked(globalThis.fetch).mockImplementation((input, init) => {
    if (input instanceof Request) {
      const path = new URL(input.url).pathname;
      if (path.startsWith("/api/v1/job-matches")) {
        requests.push(input);
        return Promise.resolve(handler ? handler(input) :
          input.method === "POST" ? response(created(), 201) :
          path.endsWith("/jobs") ? response(page([item()])) :
          response({ run_id: runId, rubric_version: "v1", expires_at: created().expires_at, item: item() }));
      }
      if (path === `/api/v1/jobs/${jobId}`) return Promise.resolve(response(job()));
      if (path === "/api/v1/jobs") return Promise.resolve(response({ items: [job()], next_after: null }));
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
      <button onClick={expire}>Test expire</button>
      <button onClick={() => void logout()}>Test logout</button>
    </>
  );
}
function renderSession(content: React.ReactNode, controls = false) {
  return render(<SessionProvider><QueryProvider>{controls && <Controls />}{content}</QueryProvider></SessionProvider>);
}
afterEach(() => getQueryClient().clear());

describe("M04-F03 matches", () => {
  it.each(["anonymous", "unverified"])("does not fetch or allow creation for %s sessions", async (state) => {
    const { backend, requests } = setupMatches();
    if (state === "anonymous") backend.authenticated = false;
    else backend.user.email_verified = false;
    renderSession(<><MatchesPage /><JobDetailPage jobId={jobId} runId={runId} /></>);
    await screen.findAllByText(state === "anonymous" ? "Please sign in to browse jobs." : "Verify your email address to access the application.");
    expect(requests).toHaveLength(0);
    expect(screen.queryByRole("button", { name: "Find matching jobs" })).not.toBeInTheDocument();
  });

  it("creates with CSRF and validated filters, then loads ranked pages with no-store", async () => {
    const { requests } = setupMatches();
    const user = userEvent.setup();
    renderSession(<MatchesPage />);
    await user.selectOptions(await screen.findByLabelText("Status"), "stale");
    await user.type(screen.getByLabelText("Source ID (optional UUID)"), "invalid");
    await user.click(screen.getByRole("button", { name: "Find matching jobs" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Enter a UUID");
    expect(requests).toHaveLength(0);
    await user.clear(screen.getByLabelText("Source ID (optional UUID)"));
    await user.type(screen.getByLabelText("Source ID (optional UUID)"), sourceId.toUpperCase());
    await user.click(screen.getByRole("button", { name: "Find matching jobs" }));
    await screen.findByRole("link", { name: "Synthetic job" });
    expect(requests[0].method).toBe("POST");
    expect(requests[0].headers.get("x-csrf-token")).toBe(defaultUser.csrf_token);
    expect(await requests[0].clone().json()).toEqual({ status: "stale", source_id: sourceId });
    expect(requests[1].cache).toBe("no-store");
    expect(requests[1].signal).toBeInstanceOf(AbortSignal);
    expect(new URL(requests[1].url).searchParams.get("limit")).toBe("50");
    expect(screen.getByRole("link", { name: "Synthetic job" })).toHaveAttribute("href", `/jobs/${jobId}?runId=${runId}`);
    expect(screen.getByText(/snapshot count: 1/)).toBeInTheDocument();
  });

  it("shows rank, rubric, expiry and provenance on list and detail", async () => {
    const run = created();
    const ranked = { ...item(), rank: 7 };
    const updated = "2026-01-02T00:00:00Z";
    ranked.current_job = { ...ranked.current_job!, source_updated_at: updated };
    setupMatches((request) => {
      if (request.method === "POST") return response(run, 201);
      if (new URL(request.url).pathname.endsWith("/jobs")) return response(page([ranked]));
      return response({ run_id: runId, rubric_version: "v1", expires_at: run.expires_at, item: ranked });
    });
    const user = userEvent.setup();
    const view = renderSession(<MatchesPage />);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    await screen.findByRole("link", { name: "Synthetic job" });

    const assertMetadata = (section: HTMLElement) => {
      expect(within(section).getByText(/Rubric: v1/)).toHaveTextContent(run.expires_at);
      expect(within(section).getByText(/Rank: 7/)).toBeInTheDocument();
      expect(within(section).getByText("Provider").nextElementSibling).toHaveTextContent("greenhouse");
      expect(within(section).getByText("Source ID").nextElementSibling).toHaveTextContent(sourceId);
      expect(within(section).getByText("External ID").nextElementSibling).toHaveTextContent("job-1");
      expect(within(section).getByText("First seen").nextElementSibling).toHaveTextContent(date);
      expect(within(section).getByText("Last seen").nextElementSibling).toHaveTextContent(date);
      expect(within(section).getByText("Source updated").nextElementSibling).toHaveTextContent(updated);
      expect(section.querySelector(`time[datetime="${run.expires_at}"]`)).not.toBeNull();
    };
    assertMetadata(screen.getByRole("heading", { name: "Ranked matches" }).closest("section")!);
    view.rerender(<SessionProvider><QueryProvider><JobDetailPage jobId={jobId} runId={runId} /></QueryProvider></SessionProvider>);
    const heading = await screen.findByRole("heading", { name: "Match explanation" });
    assertMetadata(heading.closest("section")!);
  });

  it.each([
    [404, "No profile was found"],
    [409, "matching scope is too large"],
    [429, "Please wait before trying again"],
  ])("shows safe POST guidance for %s", async (status, message) => {
    setupMatches(() => response({ detail: "private internal data" }, status));
    const user = userEvent.setup();
    renderSession(<MatchesPage />);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(message);
    expect(alert).not.toHaveTextContent("private internal data");
    if (status === 404) expect(screen.getByRole("link", { name: "Manage your profile" })).toHaveAttribute("href", "/profile");
  });

  it("uses accessible Retry-After and guards rapid POST clicks", async () => {
    const pending = deferred<Response>();
    const { requests } = setupMatches(() => pending.promise);
    renderSession(<MatchesPage />);
    const button = await screen.findByRole("button", { name: "Find matching jobs" });
    act(() => { fireEvent.click(button); fireEvent.click(button); });
    await waitFor(() => expect(requests).toHaveLength(1));
    await act(async () => pending.resolve(new Response(JSON.stringify({ detail: "Too many requests" }), {
      status: 429, headers: { "content-type": "application/json", "Retry-After": "9" },
    })));
    expect(await screen.findByRole("alert")).toHaveTextContent("Wait 9 seconds");
    expect(requests).toHaveLength(1);
  });

  it("warns that a failed network request may have completed", async () => {
    setupMatches(() => Promise.reject(new TypeError("network secret")));
    const user = userEvent.setup();
    renderSession(<MatchesPage />);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("request may have completed");
    expect(screen.getByRole("alert")).not.toHaveTextContent("network secret");
  });

  it("revalidates on a POST 403 and requires explicit retry", async () => {
    let denied = true;
    const { backend, requests } = setupMatches((request) =>
      request.method === "POST" ? denied ? response({ detail: "Invalid request" }, 403) : response(created(), 201)
        : response(page([item()])));
    const user = userEvent.setup();
    renderSession(<MatchesPage />);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    await screen.findByRole("button", { name: "Retry matching" });
    await waitFor(() => expect(backend.log.filter((entry) => entry.path === "/api/v1/auth/me")).toHaveLength(2));
    expect(requests).toHaveLength(1);
    denied = false;
    await user.click(screen.getByRole("button", { name: "Retry matching" }));
    await user.click(screen.getByRole("button", { name: "Find matching jobs" }));
    expect(await screen.findByRole("link", { name: "Synthetic job" })).toBeInTheDocument();
  });

  it("paginates once on rapid clicks and preserves the first page on error and retry", async () => {
    const next = deferred<Response>();
    let attempts = 0;
    const second = { ...item(), job_id: "cccccccc-cccc-cccc-cccc-cccccccccccc", current_job: { ...item().current_job!, title: "Second job" }, rank: 2 };
    const { requests } = setupMatches((request) => {
      if (request.method === "POST") return response(created(), 201);
      if (!new URL(request.url).searchParams.has("after")) return response(page([item()], "opaque-cursor"));
      attempts += 1;
      return attempts === 1 ? next.promise : response(page([second]));
    });
    const user = userEvent.setup();
    renderSession(<MatchesPage />);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    const more = await screen.findByRole("button", { name: "Load more" });
    act(() => { fireEvent.click(more); fireEvent.click(more); });
    await waitFor(() => expect(requests).toHaveLength(3));
    expect(new URL(requests[2].url).searchParams.get("after")).toBe("opaque-cursor");
    await act(async () => next.resolve(response({}, 503)));
    expect(await screen.findByText("Could not load more matches.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Synthetic job" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry loading more" }));
    expect(await screen.findByRole("link", { name: "Second job" })).toBeInTheDocument();
    expect(requests).toHaveLength(4);
  });

  it("renders truthful snapshot findings, current status and safe hostile job text", async () => {
    const hostile = "<img src=x onerror=alert(1)><script>bad()</script>";
    const current = item();
    current.current_job = { ...current.current_job!, title: hostile, description: hostile, status: "stale" };
    setupMatches((request) => new URL(request.url).pathname.startsWith("/api/v1/job-matches")
      ? response({ run_id: runId, rubric_version: "v1", expires_at: created().expires_at, item: current })
      : response(job()));
    renderSession(<JobDetailPage jobId={jobId} runId={runId} />);
    expect(await screen.findByText(/Candidate-asserted; reference not independently verified/)).toBeInTheDocument();
    expect(screen.getAllByText(/Candidate-asserted only/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Not documented in profile/).length).toBeGreaterThan(0);
    expect(screen.getByText(/Uncertain requirement/)).toBeInTheDocument();
    expect(screen.getByText(/Eligibility is unknown/)).toBeInTheDocument();
    expect(screen.getByText("No classified requirements")).toBeInTheDocument();
    expect(screen.getByText(/Current status differs/)).toBeInTheDocument();
    expect(screen.getByText(/content may have changed/)).toBeInTheDocument();
    expect(screen.getByText(hostile)).toBeInTheDocument();
    expect(document.querySelector("img")).toBeNull();
    expect(document.querySelector("script")).toBeNull();
    const links = screen.getAllByRole("link", { name: "Open source page" });
    expect(links[0]).toHaveAttribute("rel", "noopener noreferrer");
    expect(screen.queryByText(/lacks skill|guaranteed fit|resume omission/i)).not.toBeInTheDocument();
  });

  it.each(["eligible", "ineligible", "unknown"] as const)("shows %s eligibility without guessing", async (eligibility) => {
    const evaluated = { ...item(), eligibility };
    setupMatches(() => response({ run_id: runId, rubric_version: "v1", expires_at: created().expires_at, item: evaluated }));
    renderSession(<JobDetailPage jobId={jobId} runId={runId} />);
    expect((await screen.findAllByText(eligibility)).length).toBeGreaterThan(0);
    if (eligibility === "unknown") {
      expect(screen.getByText(/job source does not provide structured work-authorization or visa-sponsorship/i)).toBeInTheDocument();
      expect(screen.getByText(/never inferred from job descriptions/i)).toBeInTheDocument();
    }
    expect(screen.queryByText(/sponsorship is guaranteed|legally authorized/i)).not.toBeInTheDocument();
  });

  it("handles absent current catalog data without inventing a job", async () => {
    setupMatches(() => response({
      run_id: runId, rubric_version: "v1", expires_at: created().expires_at,
      item: { ...item(), current_job: null },
    }));
    renderSession(<JobDetailPage jobId={jobId} runId={runId} />);
    expect(await screen.findByText("Current catalog data is unavailable.")).toBeInTheDocument();
  });

  it.each(["javascript:alert(1)", `https://${["user", "pass"].join(":")}@example.invalid`, null])("does not link unsafe current source %s", async (url) => {
    const unsafe = item();
    unsafe.current_job = { ...unsafe.current_job!, source_url: url };
    setupMatches(() => response({ run_id: runId, rubric_version: "v1", expires_at: created().expires_at, item: unsafe }));
    renderSession(<JobDetailPage jobId={jobId} runId={runId} />);
    expect(await screen.findByText("Source link unavailable")).toBeInTheDocument();
  });

  it("avoids a match request for invalid run IDs and treats revoked detail as unavailable", async () => {
    const { requests } = setupMatches(() => response({}, 404));
    const view = renderSession(<JobDetailPage jobId={jobId} runId="bad" />);
    expect(await screen.findByText("Match analysis is unavailable.")).toBeInTheDocument();
    expect(requests).toHaveLength(0);
    view.rerender(<SessionProvider><QueryProvider><JobDetailPage jobId={jobId} runId={runId} /></QueryProvider></SessionProvider>);
    expect(await screen.findByText("Match analysis is unavailable or expired.")).toBeInTheDocument();
    expect(requests).toHaveLength(1);
  });

  it("hides results and starts no mutation or pagination during session revalidation", async () => {
    const pending = deferred<Response>();
    const { requests } = setupMatches((request) => request.method === "POST"
      ? response(created(), 201) : response(page([item()], "cursor")));
    const user = userEvent.setup();
    renderSession(<MatchesPage />, true);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    const more = await screen.findByRole("button", { name: "Load more" });
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => pending.promise);
    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "Test refresh" }));
      fireEvent.click(more);
    });
    expect(screen.queryByRole("link", { name: "Synthetic job" })).not.toBeInTheDocument();
    expect(requests).toHaveLength(2);
    await act(async () => pending.resolve(response(defaultUser)));
    expect(await screen.findByRole("link", { name: "Synthetic job" })).toBeInTheDocument();
  });

  it("does not start a mutation in the same event batch as revalidation", async () => {
    const pending = deferred<Response>();
    const { requests } = setupMatches();
    renderSession(<MatchesPage />, true);
    const button = await screen.findByRole("button", { name: "Find matching jobs" });
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => pending.promise);
    act(() => {
      fireEvent.click(screen.getByRole("button", { name: "Test refresh" }));
      fireEvent.click(button);
    });
    expect(requests).toHaveLength(0);
    await act(async () => pending.resolve(response(defaultUser)));
    expect(await screen.findByRole("button", { name: "Find matching jobs" })).toBeEnabled();
  });

  it("warns when a POST completes during same-user session revalidation", async () => {
    const request = deferred<Response>();
    const refresh = deferred<Response>();
    setupMatches(() => request.promise);
    const user = userEvent.setup();
    renderSession(<MatchesPage />, true);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => refresh.promise);
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    await act(async () => request.resolve(response(created(), 201)));
    expect(screen.queryByText("Ranked matches")).not.toBeInTheDocument();
    await act(async () => refresh.resolve(response(defaultUser)));
    expect(await screen.findByRole("alert")).toHaveTextContent("may have completed while your session was being checked");
    expect(screen.queryByText("Ranked matches")).not.toBeInTheDocument();
  });

  it.each([200, 401, 403])("ignores delayed user A POST %s after switching to B", async (status) => {
    const pending = deferred<Response>();
    const { backend, requests } = setupMatches(() => pending.promise);
    const user = userEvent.setup();
    renderSession(<MatchesPage />, true);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    await waitFor(() => expect(requests).toHaveLength(1));
    backend.user = { ...backend.user, id: "user-2" };
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    await waitFor(() => expect(screen.getByTestId("identity")).toHaveTextContent("user-2"));
    await act(async () => pending.resolve(response(status === 200 ? created() : { detail: "old denial" }, status)));
    expect(screen.getByTestId("identity")).toHaveTextContent("user-2");
    expect(screen.queryByText("Ranked matches")).not.toBeInTheDocument();
    expect(getQueryClient().getQueryData(["matches", "list", "user-1", runId])).toBeUndefined();
  });

  it("does not publish an old A response after A to B to A", async () => {
    const pending = deferred<Response>();
    const { backend } = setupMatches(() => pending.promise);
    const user = userEvent.setup();
    renderSession(<MatchesPage />, true);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    backend.user = { ...backend.user, id: "user-2" };
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    await waitFor(() => expect(screen.getByTestId("identity")).toHaveTextContent("user-2"));
    backend.user = { ...backend.user, id: "user-1" };
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    await waitFor(() => expect(screen.getByTestId("identity")).toHaveTextContent("user-1"));
    await act(async () => pending.resolve(response(created(), 201)));
    expect(screen.queryByText("Ranked matches")).not.toBeInTheDocument();
    expect(getQueryClient().getQueryData(["matches", "run", "user-1"])).toBeUndefined();
  });

  it.each([200, 401, 403])("ignores delayed user A list %s after switching to B", async (status) => {
    const pending = deferred<Response>();
    const { backend, requests } = setupMatches((request) =>
      request.method === "POST" ? response(created(), 201) : pending.promise);
    const user = userEvent.setup();
    renderSession(<MatchesPage />, true);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    await waitFor(() => expect(requests).toHaveLength(2));
    backend.user = { ...backend.user, id: "user-2" };
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    await waitFor(() => expect(screen.getByTestId("identity")).toHaveTextContent("user-2"));
    expect(requests[1].signal.aborted).toBe(true);
    await act(async () => pending.resolve(response(status === 200 ? page([item()]) : { detail: "old denial" }, status)));
    expect(screen.getByTestId("identity")).toHaveTextContent("user-2");
    expect(screen.queryByRole("link", { name: "Synthetic job" })).not.toBeInTheDocument();
    expect(getQueryClient().getQueryData(["matches", "list", "user-1", runId])).toBeUndefined();
  });

  it.each([200, 401, 403])("ignores delayed user A detail %s after switching to B", async (status) => {
    const pending = deferred<Response>();
    const { backend, requests } = setupMatches(() => requests.length === 1 ? pending.promise :
      response({ run_id: runId, rubric_version: "v1", expires_at: created().expires_at, item: item() }));
    const user = userEvent.setup();
    renderSession(<JobDetailPage jobId={jobId} runId={runId} />, true);
    await waitFor(() => expect(requests).toHaveLength(1));
    backend.user = { ...backend.user, id: "user-2" };
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    await waitFor(() => expect(screen.getByTestId("identity")).toHaveTextContent("user-2"));
    expect(await screen.findByText(/Candidate-asserted; reference not independently verified/)).toBeInTheDocument();
    await act(async () => pending.resolve(response(status === 200
      ? { run_id: runId, rubric_version: "v1", expires_at: created().expires_at, item: item() }
      : { detail: "old denial" }, status)));
    expect(screen.getByTestId("identity")).toHaveTextContent("user-2");
    expect(getQueryClient().getQueryData(["matches", "detail", "user-1", runId, jobId])).toBeUndefined();
  });

  it("hides stale match results when an unavailable run is refetched", async () => {
    let available = true;
    setupMatches((request) => request.method === "POST" ? response(created(), 201)
      : available ? response(page([item()])) : response({}, 404));
    const user = userEvent.setup();
    renderSession(<MatchesPage />, true);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    await screen.findByRole("link", { name: "Synthetic job" });
    available = false;
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    expect(await screen.findByText(/Match analysis is unavailable or expired/)).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Synthetic job" })).not.toBeInTheDocument();
  });

  it("restores a user-scoped run after visiting its job without creating a second run", async () => {
    const { requests } = setupMatches();
    const user = userEvent.setup();
    const view = renderSession(<MatchesPage />);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    await screen.findByRole("link", { name: "Synthetic job" });
    view.rerender(<SessionProvider><QueryProvider><JobDetailPage jobId={jobId} runId={runId} /></QueryProvider></SessionProvider>);
    expect(await screen.findByRole("link", { name: "Back to matches" })).toHaveAttribute("href", "/matches");
    view.rerender(<SessionProvider><QueryProvider><MatchesPage /></QueryProvider></SessionProvider>);
    expect(await screen.findByRole("link", { name: "Synthetic job" })).toBeInTheDocument();
    expect(requests.filter((request) => request.method === "POST")).toHaveLength(1);
  });

  it.each(["expire", "logout"])("clears match results on %s", async (action) => {
    setupMatches();
    const user = userEvent.setup();
    renderSession(<MatchesPage />, true);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    await screen.findByRole("link", { name: "Synthetic job" });
    await user.click(screen.getByRole("button", { name: `Test ${action}` }));
    expect(await screen.findByText("Please sign in to browse jobs.")).toBeInTheDocument();
    expect(getQueryClient().getQueryData(["matches", "list", "user-1", runId])).toBeUndefined();
  });

  it("provides verified navigation on home, profile and jobs", async () => {
    setupMatches();
    renderSession(<><AuthHome authError={null} /><ProfilePage /><JobsPage /></>);
    const links = await screen.findAllByRole("link", { name: "Find matching jobs" });
    expect(links).toHaveLength(3);
    links.forEach((link) => expect(link).toHaveAttribute("href", "/matches"));
  });

  it("hides match navigation for unverified and revalidating users", async () => {
    const { backend } = setupMatches();
    backend.user.email_verified = false;
    const user = userEvent.setup();
    renderSession(<><AuthHome authError={null} /><ProfilePage /><JobsPage /></>, true);
    await screen.findAllByText("Verify your email address to access the application.");
    expect(screen.queryByRole("link", { name: "Find matching jobs" })).not.toBeInTheDocument();
    backend.user.email_verified = true;
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    await screen.findAllByRole("link", { name: "Find matching jobs" });
    const pending = deferred<Response>();
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => pending.promise);
    await user.click(screen.getByRole("button", { name: "Test refresh" }));
    expect(screen.queryByRole("link", { name: "Find matching jobs" })).not.toBeInTheDocument();
    await act(async () => pending.resolve(response({ ...defaultUser })));
    expect(await screen.findAllByRole("link", { name: "Find matching jobs" })).toHaveLength(3);
  });

  it("does not fetch an already expired created run", async () => {
    const { requests } = setupMatches(() => response({
      ...created(), expires_at: new Date(Date.now() - 1000).toISOString(),
    }, 201));
    const user = userEvent.setup();
    renderSession(<MatchesPage />);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    expect(await screen.findByText("Match analysis is unavailable or expired.")).toBeInTheDocument();
    expect(requests).toHaveLength(1);
  });
});
