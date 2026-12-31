"use client";

import type { components } from "@ai-career-agent/api-client";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useSession } from "@/src/features/auth/session";
import { api, ApiError, requireData } from "@/src/lib/api";

export type Job = components["schemas"]["JobResponse"];
export type JobStatus = Job["status"];

export function isAuthError(error: unknown): error is ApiError {
  return error instanceof ApiError && (error.status === 401 || error.status === 403);
}

export function useJobs(userId: string, status: JobStatus, sourceId: string | null, enabled: boolean) {
  const { isCurrentVerifiedUser } = useSession();
  return useInfiniteQuery({
    queryKey: ["jobs", "list", userId, status, sourceId],
    initialPageParam: null as string | null,
    queryFn: async ({ pageParam, signal }) => {
      if (!isCurrentVerifiedUser(userId)) throw new Error("Session is not ready.");
      return requireData(await api.GET("/api/v1/jobs", {
        params: { query: {
          limit: 50, status,
          ...(sourceId ? { source_id: sourceId } : {}),
          ...(pageParam ? { after: pageParam } : {}),
        } },
        cache: "no-store",
        signal,
      }));
    },
    getNextPageParam: (page) => page.next_after ?? undefined,
    enabled,
    retry: false,
    retryOnMount: false,
  });
}

export function useJob(userId: string, jobId: string, enabled: boolean) {
  const { isCurrentVerifiedUser } = useSession();
  return useQuery({
    queryKey: ["jobs", "detail", userId, jobId],
    queryFn: async ({ signal }) => {
      if (!isCurrentVerifiedUser(userId)) throw new Error("Session is not ready.");
      return requireData(await api.GET("/api/v1/jobs/{job_id}", {
        params: { path: { job_id: jobId } },
        cache: "no-store",
        signal,
      }));
    },
    enabled,
    retry: false,
    retryOnMount: false,
  });
}
