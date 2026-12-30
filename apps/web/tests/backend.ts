import type { components } from "@ai-career-agent/api-client";
import { vi } from "vitest";

type User = components["schemas"]["CurrentUserResponse"];
type Profile = components["schemas"]["ProfileResponse"];
type Fact = components["schemas"]["FactResponse"];
type Evidence = components["schemas"]["EvidenceResponse"];
type ProfileWrite = components["schemas"]["ProfileWrite"];
type FactCreate = components["schemas"]["FactCreate"];
type FactPatch = components["schemas"]["FactPatch"];
type EvidenceCreate = components["schemas"]["EvidenceCreate"];
type EvidencePatch = components["schemas"]["EvidencePatch"];
type Log = { method: string; path: string; query: string; body: unknown; csrf: string | null };

const date = "2026-01-01T00:00:00Z";
export const defaultUser: User = {
  id: "user-1", email: "synthetic@example.invalid", email_verified: true, status: "active", csrf_token: "x".repeat(64),
};
export const defaultProfile: Profile = {
  id: "profile-1", full_name: "Synthetic Candidate", headline: null, location_country: null,
  location_city: null, requires_visa_sponsorship: null, created_at: date, updated_at: date,
};
export const makeFact = (id: string, label = `Fact ${id}`): Fact => ({
  id, profile_id: "profile-1", fact_type: "skill", label, detail: null,
  provenance: "candidate_entered", confirmation_state: "unconfirmed", confirmed_at: null,
  created_at: date, updated_at: date,
});
export const makeEvidence = (id: string, title = `Evidence ${id}`): Evidence => ({
  id, profile_id: "profile-1", evidence_type: "portfolio_url", title,
  summary: null, reference_url: null, created_at: date, updated_at: date,
});

export function response(data: unknown, status = 200): Response {
  return new Response(status === 204 ? null : JSON.stringify(data), {
    status, headers: { "content-type": "application/json" },
  });
}

export function setupBackend(options: { profile?: Profile | null; facts?: Fact[]; evidence?: Evidence[] } = {}) {
  const state = {
    user: { ...defaultUser },
    authenticated: true,
    profile: options.profile === undefined ? { ...defaultProfile } : options.profile,
    facts: options.facts ?? [] as Fact[],
    evidence: options.evidence ?? [] as Evidence[],
    links: new Map<string, Set<string>>(),
    log: [] as Log[],
    nextWriteStatus: 0,
    nextProfileReadStatus: 0,
    nextLogoutStatus: 0,
    unverifyOnFailure: false,
    denialDetail: "Invalid request",
  };
  vi.mocked(globalThis.fetch).mockImplementation(async (input) => {
    if (!(input instanceof Request)) throw new Error("Expected Request");
    const url = new URL(input.url);
    const path = url.pathname;
    const method = input.method;
    const body: unknown = ["POST", "PUT", "PATCH"].includes(method) && input.body
      ? await input.clone().json() : undefined;
    state.log.push({ method, path, query: url.search, body, csrf: input.headers.get("x-csrf-token") });
    if (path === "/api/v1/auth/me") return state.authenticated ? response(state.user) : response({}, 401);
    if (path === "/api/v1/auth/csrf") return state.authenticated ? response({ token: state.user.csrf_token }) : response({}, 401);
    if (path === "/api/v1/auth/logout") {
      if (state.nextLogoutStatus) {
        const status = state.nextLogoutStatus;
        state.nextLogoutStatus = 0;
        if (state.unverifyOnFailure) state.user.email_verified = false;
        return response({ detail: state.denialDetail }, status);
      }
      if (input.headers.get("x-csrf-token") !== state.user.csrf_token) {
        return response({ detail: "Invalid request" }, 403);
      }
      state.authenticated = false;
      return response(null, 204);
    }
    if (!state.authenticated) return response({}, 401);
    if (method !== "GET" && input.headers.get("x-csrf-token") !== state.user.csrf_token) {
      return response({ detail: "Invalid request" }, 403);
    }
    if (method !== "GET" && state.nextWriteStatus) {
      const status = state.nextWriteStatus;
      state.nextWriteStatus = 0;
      if (state.unverifyOnFailure) state.user.email_verified = false;
      return response({ detail: status === 403 ? state.denialDetail : "<script>unsafe internal detail</script>" }, status);
    }
    const page = <T>(items: T[]) => items.slice(Number(url.searchParams.get("offset") ?? 0),
      Number(url.searchParams.get("offset") ?? 0) + Number(url.searchParams.get("limit") ?? 50));
    if (path === "/api/v1/profile") {
      if (method === "GET") {
        if (state.nextProfileReadStatus) {
          const status = state.nextProfileReadStatus;
          state.nextProfileReadStatus = 0;
          return response({}, status);
        }
        return state.profile ? response(state.profile) : response({}, 404);
      }
      if (method === "PUT") {
        state.profile = { ...defaultProfile, ...(body as ProfileWrite) };
        return response(state.profile);
      }
      if (method === "DELETE") {
        state.profile = null;
        state.facts = [];
        state.evidence = [];
        state.links.clear();
        return response(null, 204);
      }
    }
    if (path === "/api/v1/profile/facts") {
      if (method === "GET") return response(page(state.facts));
      if (method === "POST") {
        const fact: Fact = { ...makeFact("fact-new"), ...(body as FactCreate), detail: (body as FactCreate).detail ?? null };
        state.facts.push(fact);
        return response(fact, 201);
      }
    }
    if (path === "/api/v1/profile/evidence") {
      if (method === "GET") return response(page(state.evidence));
      if (method === "POST") {
        const create = body as EvidenceCreate;
        const item: Evidence = { ...makeEvidence("evidence-new"), ...create,
          summary: create.summary ?? null, reference_url: create.reference_url ?? null };
        state.evidence.push(item);
        return response(item, 201);
      }
    }
    const factPath = path.match(/^\/api\/v1\/profile\/facts\/([^/]+)$/);
    if (factPath) {
      const index = state.facts.findIndex((item) => item.id === factPath[1]);
      if (index < 0) return response({}, 404);
      if (method === "DELETE") {
        state.facts.splice(index, 1);
        return response(null, 204);
      }
      if (method === "PATCH") {
        const patch = body as FactPatch;
        const original = state.facts[index];
        const changed = (patch.label !== undefined && patch.label !== original.label) ||
          (patch.fact_type !== undefined && patch.fact_type !== original.fact_type) ||
          (patch.detail !== undefined && patch.detail !== original.detail);
        const confirmation = patch.confirmation_state ?? (changed ? "unconfirmed" : original.confirmation_state);
        state.facts[index] = { ...original, ...patch, confirmation_state: confirmation,
          confirmed_at: confirmation === "candidate_confirmed" ? date : null };
        return response(state.facts[index]);
      }
    }
    const evidencePath = path.match(/^\/api\/v1\/profile\/evidence\/([^/]+)$/);
    if (evidencePath) {
      const index = state.evidence.findIndex((item) => item.id === evidencePath[1]);
      if (index < 0) return response({}, 404);
      if (method === "DELETE") {
        state.evidence.splice(index, 1);
        return response(null, 204);
      }
      if (method === "PATCH") {
        state.evidence[index] = { ...state.evidence[index], ...(body as EvidencePatch) };
        return response(state.evidence[index]);
      }
    }
    const linkPath = path.match(/^\/api\/v1\/profile\/facts\/([^/]+)\/evidence(?:\/([^/]+))?$/);
    if (linkPath) {
      const links = state.links.get(linkPath[1]) ?? new Set<string>();
      state.links.set(linkPath[1], links);
      if (method === "GET") return response(page(state.evidence.filter((item) => links.has(item.id))));
      if (method === "PUT") links.add(linkPath[2]);
      if (method === "DELETE") links.delete(linkPath[2]);
      return response(null, 204);
    }
    throw new Error(`Unexpected synthetic request: ${method} ${path}`);
  });
  return state;
}
