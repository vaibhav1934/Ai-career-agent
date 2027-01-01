"use client";

import type { components } from "@ai-career-agent/api-client";
import { useInfiniteQuery, useMutation, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api, ApiError, requestIdFrom, requireData } from "@/src/lib/api";
import { useJobsAccess } from "@/src/features/jobs/jobs-access";

export type MatchCreate = components["schemas"]["MatchCreate"];
export type MatchItem = components["schemas"]["MatchItem"];
export type MatchCreated = components["schemas"]["MatchCreated"];
export const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export class SessionNotReady extends Error {}

export class MatchRateError extends ApiError {
  constructor(readonly retryAfter: number | null, requestId: string | null) {
    super(429, "other", requestId);
  }
}

export function useExpired(expiresAt: string) {
  const [expired, setExpired] = useState(() =>
    !Number.isFinite(Date.parse(expiresAt)) || Date.now() >= Date.parse(expiresAt));
  useEffect(() => {
    let timer: number;
    const check = () => {
      const remaining = Date.parse(expiresAt) - Date.now();
      if (!Number.isFinite(remaining) || remaining <= 0) setExpired(true);
      else timer = window.setTimeout(check, Math.min(remaining, 2_147_483_647));
    };
    const remaining = Date.parse(expiresAt) - Date.now();
    timer = window.setTimeout(check, Number.isFinite(remaining) ? Math.min(Math.max(0, remaining), 2_147_483_647) : 0);
    return () => window.clearTimeout(timer);
  }, [expiresAt]);
  return expired;
}

function requireCurrent(canRequest: () => boolean) {
  if (!canRequest()) throw new SessionNotReady();
}

export function useCreateMatch() {
  const { canRequest } = useJobsAccess();
  return useMutation({
    retry: false,
    mutationFn: async ({ body, csrf }: { body: MatchCreate; csrf: string }) => {
      requireCurrent(canRequest);
      const result = await api.POST("/api/v1/job-matches", {
        body, headers: { "x-csrf-token": csrf }, cache: "no-store",
      });
      if (result.response.status === 429) {
        const header = result.response.headers.get("Retry-After");
        const seconds = header && /^\d+$/.test(header) ? Number(header) : null;
        throw new MatchRateError(seconds !== null && Number.isSafeInteger(seconds) && seconds > 0 ? seconds : null,
          requestIdFrom(result.response));
      }
      return { run: requireData(result), requestId: requestIdFrom(result.response) };
    },
  });
}

export function useMatchPages(runId: string, active: boolean) {
  const { userId, enabled, canRequest } = useJobsAccess();
  return useInfiniteQuery({
    queryKey: ["matches", "list", userId, runId],
    initialPageParam: null as string | null,
    queryFn: async ({ pageParam, signal }) => {
      requireCurrent(canRequest);
      const result = await api.GET("/api/v1/job-matches/{run_id}/jobs", {
        params: { path: { run_id: runId }, query: { limit: 50, ...(pageParam ? { after: pageParam } : {}) } },
        cache: "no-store", signal,
      });
      requireCurrent(canRequest);
      return requireData(result);
    },
    getNextPageParam: (page) => page.next_after ?? undefined,
    enabled: enabled && active,
    retry: false,
    retryOnMount: false,
  });
}

export function useMatchDetail(runId: string, jobId: string, valid: boolean) {
  const { userId, enabled, canRequest } = useJobsAccess();
  return useQuery({
    queryKey: ["matches", "detail", userId, runId, jobId],
    queryFn: async ({ signal }) => {
      requireCurrent(canRequest);
      const result = await api.GET("/api/v1/job-matches/{run_id}/jobs/{job_id}", {
        params: { path: { run_id: runId, job_id: jobId } }, cache: "no-store", signal,
      });
      requireCurrent(canRequest);
      return requireData(result);
    },
    enabled: enabled && valid,
    retry: false,
    retryOnMount: false,
  });
}
