import type { components } from "@ai-career-agent/api-client";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { QueryProvider } from "@/src/components/query-provider";
import { AuthHome } from "@/src/features/auth/auth-home";
import { SessionProvider, useSession } from "@/src/features/auth/session";
import { JobDetailPage } from "@/src/features/jobs/job-detail-page";
import { JobsPage } from "@/src/features/jobs/jobs-page";
import { MatchesPage } from "@/src/features/matches/matches-page";
import { ProfilePage } from "@/src/features/profile/profile-page";
import { ApiError, requestIdFrom, withReference } from "@/src/lib/api";
import { getQueryClient } from "@/src/lib/query-client";
import { defaultUser, response, setupBackend } from "./backend";

const requestId = "3f2b8c1e-9a4d-4e7b-8c2a-1d5f6e7a8b9c";
const runId = "11111111-2222-3333-4444-555555555555";
const jobId = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa";
const reference = `Reference: ${requestId}`;

const failure = (status: number, header = requestId, extra: Record<string, string> = {}) =>
  new Response(JSON.stringify({ detail: "private internal detail" }), {
    status, headers: { "content-type": "application/json", "X-ReQuEsT-Id": header, ...extra },
  });

const job: components["schemas"]["JobResponse"] = {
  id: jobId, title: "Synthetic job", organization: "Example", location: "Remote",
  description: "Synthetic description", status: "active", provider: "greenhouse",
  source_id: runId, source_url: null, external_id: "job-1",
  first_seen_at: "2026-01-01T00:00:00Z", last_seen_at: "2026-01-01T00:00:00Z", source_updated_at: null,
};

function intercept(handler: (method: string, path: string) => Response | null) {
  const backend = setupBackend();
  const original = vi.mocked(globalThis.fetch).getMockImplementation()!;
  vi.mocked(globalThis.fetch).mockImplementation((input, init) => {
    if (input instanceof Request) {
      const result = handler(input.method, new URL(input.url).pathname);
      if (result) return Promise.resolve(result);
    }
    return original(input, init);
  });
  return backend;
}

const renderPage = (content: React.ReactNode) =>
  render(<SessionProvider><QueryProvider>{content}</QueryProvider></SessionProvider>);

const createdBody = () => ({
  run_id: runId, rubric_version: "v1", created_at: "2026-01-01T00:00:00Z",
  expires_at: new Date(Date.now() + 3_600_000).toISOString(), count: 0, next_after: null,
});
const created = () => response(createdBody(), 201);

function Recheck() {
  const { refresh } = useSession();
  return <button onClick={() => void refresh()}>Check session</button>;
}

afterEach(() => getQueryClient().clear());

describe("request reference", () => {
  it("is added only for non-401 API errors with a valid UUID", () => {
    expect(withReference("Failed.", new ApiError(503, "other", requestId))).toBe(`Failed. ${reference}`);
    expect(withReference("Failed.", new ApiError(401, "other", requestId))).toBe("Failed.");
    expect(withReference("Failed.", new ApiError(503))).toBe("Failed.");
    expect(withReference("Failed.", new TypeError("network"))).toBe("Failed.");
    expect(requestIdFrom(failure(503))).toBe(requestId);
    expect(requestIdFrom(failure(503, "<script>alert(1)</script>"))).toBeNull();
    expect(requestIdFrom(failure(503, `${requestId} extra`))).toBeNull();
    expect(requestIdFrom(new Response(null))).toBeNull();
  });

  it("appears on the jobs list and job detail errors", async () => {
    intercept((_method, path) => path.startsWith("/api/v1/jobs") ? failure(503) : null);
    const view = renderPage(<JobsPage />);
    expect(await screen.findByRole("alert")).toHaveTextContent(reference);
    view.unmount();
    getQueryClient().clear();
    renderPage(<JobDetailPage jobId={jobId} />);
    expect(await screen.findByRole("alert")).toHaveTextContent(reference);
  });

  it("is omitted when the header is malformed", async () => {
    intercept((_method, path) => path.startsWith("/api/v1/jobs") ? failure(503, "not-a-uuid") : null);
    renderPage(<JobsPage />);
    const alert = await screen.findByRole("alert");
    expect(alert).not.toHaveTextContent("Reference:");
    expect(alert).not.toHaveTextContent("not-a-uuid");
  });

  it("appears when the profile cannot load", async () => {
    intercept((method, path) => method === "GET" && path === "/api/v1/profile" ? failure(503) : null);
    renderPage(<ProfilePage />);
    expect(await screen.findByRole("alert")).toHaveTextContent(reference);
  });

  it("appears when saving the profile fails", async () => {
    intercept((method, path) => method === "PUT" && path === "/api/v1/profile" ? failure(500) : null);
    const user = userEvent.setup();
    renderPage(<ProfilePage />);
    await user.click(await screen.findByRole("button", { name: "Save profile" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(reference));
  });

  it("appears on a rate-limited match request alongside the wait time", async () => {
    intercept((method, path) => method === "POST" && path === "/api/v1/job-matches"
      ? failure(429, requestId, { "Retry-After": "9" }) : null);
    const user = userEvent.setup();
    renderPage(<MatchesPage />);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Wait 9 seconds");
    expect(alert).toHaveTextContent(reference);
  });

  it("appears when match results cannot load", async () => {
    intercept((method, path) => {
      if (method === "POST" && path === "/api/v1/job-matches") return created();
      return path === `/api/v1/job-matches/${runId}/jobs` ? failure(503) : null;
    });
    const user = userEvent.setup();
    renderPage(<MatchesPage />);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(reference);
  });

  it("appears when a match explanation cannot load", async () => {
    intercept((_method, path) => {
      if (path === `/api/v1/jobs/${jobId}`) return response(job);
      return path === `/api/v1/job-matches/${runId}/jobs/${jobId}` ? failure(503) : null;
    });
    renderPage(<JobDetailPage jobId={jobId} runId={runId} />);
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(reference));
  });

  it.each([
    ["home", <AuthHome key="home" authError={null} />],
    ["profile", <ProfilePage key="profile" />],
    ["jobs", <JobsPage key="jobs" />],
  ])("appears on the %s page when authentication is unavailable", async (_name, page) => {
    intercept((_method, path) => path === "/api/v1/auth/me" ? failure(503) : null);
    renderPage(page);
    expect(await screen.findByRole("alert"))
      .toHaveTextContent(`Authentication is temporarily unavailable. ${reference}`);
  });

  it("appears on the profile changed-elsewhere conflict", async () => {
    const backend = intercept((method, path) => method === "GET" && path === "/api/v1/profile"
      ? new Response(JSON.stringify(backend.profile), {
        headers: { "content-type": "application/json", "X-Request-Id": requestId },
      }) : null);
    const user = userEvent.setup();
    renderPage(<ProfilePage />);
    const save = await screen.findByRole("button", { name: "Save profile" });
    backend.profile = { ...backend.profile!, location_city: "Updated elsewhere" };
    await user.click(save);
    await waitFor(() => expect(screen.getByRole("alert"))
      .toHaveTextContent(`Review the latest values before saving. ${reference}`));
  });

  it.each([
    ["succeeds", () => new Response(JSON.stringify(createdBody()), {
      status: 201, headers: { "content-type": "application/json", "X-Request-Id": requestId },
    })],
    ["fails", () => failure(500)],
  ])("appears when a match request %s during a session check", async (_name, result) => {
    let finishRequest!: (value: Response) => void;
    let finishCheck!: (value: Response) => void;
    setupBackend();
    const original = vi.mocked(globalThis.fetch).getMockImplementation()!;
    vi.mocked(globalThis.fetch).mockImplementation((input, init) =>
      input instanceof Request && new URL(input.url).pathname === "/api/v1/job-matches"
        ? new Promise<Response>((done) => { finishRequest = done; }) : original(input, init));
    const user = userEvent.setup();
    renderPage(<><Recheck /><MatchesPage /></>);
    await user.click(await screen.findByRole("button", { name: "Find matching jobs" }));
    vi.mocked(globalThis.fetch).mockImplementationOnce(() => new Promise<Response>((done) => { finishCheck = done; }));
    await user.click(screen.getByRole("button", { name: "Check session" }));
    await act(async () => finishRequest(result()));
    await act(async () => finishCheck(response(defaultUser)));
    expect(await screen.findByRole("alert"))
      .toHaveTextContent(`while your session was being checked. Check before trying again. ${reference}`);
  });
});
