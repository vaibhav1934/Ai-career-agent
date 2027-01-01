"use client";

import type { components } from "@ai-career-agent/api-client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, checkResponse, requestIdFrom, requireData, withReference } from "@/src/lib/api";
import { nextPage, PAGE_SIZE } from "@/src/lib/pagination";
import { sessionError, useSession } from "@/src/features/auth/session";

export type Profile = components["schemas"]["ProfileResponse"];
export type ProfileWrite = components["schemas"]["ProfileWrite"];
export type Fact = components["schemas"]["FactResponse"];
export type FactCreate = components["schemas"]["FactCreate"];
export type FactPatch = components["schemas"]["FactPatch"];
export type Evidence = components["schemas"]["EvidenceResponse"];
export type EvidenceCreate = components["schemas"]["EvidenceCreate"];
export type EvidencePatch = components["schemas"]["EvidencePatch"];
type Headers = { "x-csrf-token": string };

class ProfileChangedError extends ApiError {
  constructor(requestId: string | null) {
    super(409, "other", requestId);
  }
}

function sameProfile(left: Profile | null, right: Profile | null): boolean {
  if (!left || !right) return left === right;
  return left.id === right.id && left.updated_at === right.updated_at &&
    left.full_name === right.full_name && left.headline === right.headline &&
    left.location_country === right.location_country && left.location_city === right.location_city &&
    left.requires_visa_sponsorship === right.requires_visa_sponsorship;
}

export function useProfile() {
  const { session, expire, refresh } = useSession();
  const csrfToken = session.status === "authenticated" ? session.user.csrf_token : null;
  const [profile, setProfile] = useState<Profile | null | undefined>(undefined);
  const [facts, setFacts] = useState<Fact[]>([]);
  const [evidence, setEvidence] = useState<Evidence[]>([]);
  const [moreFacts, setMoreFacts] = useState(false);
  const [moreEvidence, setMoreEvidence] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [refreshRequired, setRefreshRequired] = useState(false);
  const busyRef = useRef(false);
  const mounted = useRef(false);
  const generation = useRef(0);

  const fail = useCallback(async (cause: unknown, prefix = "") => {
    if (!mounted.current) return;
    if (cause instanceof ProfileChangedError) {
      setError(withReference("Your profile changed elsewhere. Review the latest values before saving.", cause));
      return;
    }
    const message = await sessionError(cause, { expire, refresh });
    if (mounted.current) setError(`${prefix}${message}`);
  }, [expire, refresh]);

  const reload = useCallback(async () => {
    const sequence = ++generation.current;
    try {
      const response = await api.GET("/api/v1/profile", { cache: "no-store" });
      if (!mounted.current || sequence !== generation.current) return;
      if (response.response.status === 404) {
        setProfile(null);
        setFacts([]);
        setEvidence([]);
        setMoreFacts(false);
        setMoreEvidence(false);
        return;
      }
      const nextProfile = requireData(response);
      const [nextFacts, nextEvidence] = await Promise.all([
        api.GET("/api/v1/profile/facts", { params: { query: { limit: PAGE_SIZE, offset: 0 } }, cache: "no-store" }).then(requireData),
        api.GET("/api/v1/profile/evidence", { params: { query: { limit: PAGE_SIZE, offset: 0 } }, cache: "no-store" }).then(requireData),
      ]);
      if (!mounted.current || sequence !== generation.current) return;
      setProfile(nextProfile);
      setFacts(nextFacts);
      setEvidence(nextEvidence);
      setMoreFacts(nextFacts.length === PAGE_SIZE);
      setMoreEvidence(nextEvidence.length === PAGE_SIZE);
    } catch (cause) {
      if (mounted.current && sequence === generation.current) throw cause;
    }
  }, []);

  useEffect(() => {
    mounted.current = true;
    let cancelled = false;
    void Promise.resolve().then(() => {
      if (!cancelled) void reload().catch(fail);
    });
    return () => {
      cancelled = true;
      mounted.current = false;
      generation.current += 1;
    };
  }, [fail, reload]);

  const mutate = useCallback(async (
    operation: (headers: Headers) => Promise<void>,
  ): Promise<boolean> => {
    if (busyRef.current || refreshRequired || !csrfToken) return false;
    busyRef.current = true;
    setBusy(true);
    setError(null);
    try {
      await operation({ "x-csrf-token": csrfToken });
      if (!mounted.current) return false;
      try {
        await reload();
      } catch (cause) {
        if (mounted.current) setRefreshRequired(true);
        await fail(cause, "Your change was saved, but the view could not be refreshed. ");
      }
      return true;
    } catch (cause) {
      if (!(cause instanceof ProfileChangedError) && (!(cause instanceof ApiError) || cause.status >= 500)) {
        if (mounted.current) setRefreshRequired(true);
        await fail(cause, "The request may have completed. Refresh and check before retrying. ");
      } else {
        await fail(cause);
      }
      return false;
    } finally {
      busyRef.current = false;
      if (mounted.current) setBusy(false);
    }
  }, [csrfToken, fail, refreshRequired, reload]);

  const loadMoreFacts = async () => {
    if (busyRef.current || refreshRequired) return;
    busyRef.current = true;
    setBusy(true);
    setError(null);
    try {
      const result = await nextPage(facts, async (offset) => requireData(await api.GET("/api/v1/profile/facts", {
        params: { query: { limit: PAGE_SIZE, offset } }, cache: "no-store",
      })));
      if (!mounted.current) return;
      if (result.changed) {
        await reload();
        if (mounted.current) setError("The list changed while loading. It was refreshed; load more again.");
      } else {
        setFacts(result.items);
        setMoreFacts(result.more);
      }
    } catch (cause) {
      await fail(cause);
    } finally {
      busyRef.current = false;
      if (mounted.current) setBusy(false);
    }
  };

  const loadMoreEvidence = async () => {
    if (busyRef.current || refreshRequired) return;
    busyRef.current = true;
    setBusy(true);
    setError(null);
    try {
      const result = await nextPage(evidence, async (offset) => requireData(await api.GET("/api/v1/profile/evidence", {
        params: { query: { limit: PAGE_SIZE, offset } }, cache: "no-store",
      })));
      if (!mounted.current) return;
      if (result.changed) {
        await reload();
        if (mounted.current) setError("The list changed while loading. It was refreshed; load more again.");
      } else {
        setEvidence(result.items);
        setMoreEvidence(result.more);
      }
    } catch (cause) {
      await fail(cause);
    } finally {
      busyRef.current = false;
      if (mounted.current) setBusy(false);
    }
  };

  const retry = async () => {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    setError(null);
    try {
      await reload();
      if (mounted.current) setRefreshRequired(false);
    } catch (cause) {
      await fail(cause);
    } finally {
      busyRef.current = false;
      if (mounted.current) setBusy(false);
    }
  };

  return {
    profile, facts, evidence, moreFacts, moreEvidence, error, busy: busy || refreshRequired, retryBusy: busy, fail,
    loadMoreFacts, loadMoreEvidence,
    retry: () => void retry(),
    clearError: () => setError(null),
    saveProfile: (body: ProfileWrite) => mutate(async (headers) => {
      const current = await api.GET("/api/v1/profile", { cache: "no-store" });
      if (!mounted.current) return;
      const latest = current.response.status === 404 ? null : requireData(current);
      if (!sameProfile(profile ?? null, latest)) {
        if (profile && latest && profile.id === latest.id && mounted.current) setProfile(latest);
        throw new ProfileChangedError(requestIdFrom(current.response));
      }
      checkResponse(await api.PUT("/api/v1/profile", { body, headers }));
    }),
    deleteProfile: () => mutate(async (headers) => {
      checkResponse(await api.DELETE("/api/v1/profile", { headers }));
    }),
    createFact: (body: FactCreate) => mutate(async (headers) => {
      checkResponse(await api.POST("/api/v1/profile/facts", { body, headers }));
    }),
    updateFact: (id: string, body: FactPatch) => mutate(async (headers) => {
      checkResponse(await api.PATCH("/api/v1/profile/facts/{fact_id}", { params: { path: { fact_id: id } }, body, headers }));
    }),
    deleteFact: (id: string) => mutate(async (headers) => {
      checkResponse(await api.DELETE("/api/v1/profile/facts/{fact_id}", { params: { path: { fact_id: id } }, headers }));
    }),
    createEvidence: (body: EvidenceCreate) => mutate(async (headers) => {
      checkResponse(await api.POST("/api/v1/profile/evidence", { body, headers }));
    }),
    updateEvidence: (id: string, body: EvidencePatch) => mutate(async (headers) => {
      checkResponse(await api.PATCH("/api/v1/profile/evidence/{evidence_id}", { params: { path: { evidence_id: id } }, body, headers }));
    }),
    deleteEvidence: (id: string) => mutate(async (headers) => {
      checkResponse(await api.DELETE("/api/v1/profile/evidence/{evidence_id}", { params: { path: { evidence_id: id } }, headers }));
    }),
    setLink: (factId: string, evidenceId: string, linked: boolean) => mutate(async (headers) => {
      const params = { path: { fact_id: factId, evidence_id: evidenceId } };
      if (linked) checkResponse(await api.PUT("/api/v1/profile/facts/{fact_id}/evidence/{evidence_id}", { params, headers }));
      else checkResponse(await api.DELETE("/api/v1/profile/facts/{fact_id}/evidence/{evidence_id}", { params, headers }));
    }),
  };
}

export type ProfileActions = ReturnType<typeof useProfile>;
