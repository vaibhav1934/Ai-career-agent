import { createApiClient } from "@ai-career-agent/api-client";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.trim() || "http://localhost:8000";

export const api = createApiClient(API_BASE_URL);

type Denial = "invalid-request" | "other";

export class ApiError extends Error {
  constructor(readonly status: number, readonly denial: Denial = "other") {
    super(errorMessage(status));
  }
}

export function errorMessage(status: number): string {
  if (status === 401) return "Your session has expired. Please sign in again.";
  if (status === 403) return "Request denied. Refresh your session and try again.";
  if (status === 404) return "The requested item is no longer available.";
  if (status === 422) return "Please check your entries and try again.";
  return "The service is temporarily unavailable. Please try again.";
}

type Result<T> = { data?: T; error?: unknown; response: Response };

export function checkResponse<T>(result: Result<T>): T | undefined {
  if (!result.response.ok) {
    const invalidRequest = result.response.status === 403 &&
      typeof result.error === "object" && result.error !== null &&
      "detail" in result.error && result.error.detail === "Invalid request";
    throw new ApiError(result.response.status, invalidRequest ? "invalid-request" : "other");
  }
  return result.data;
}

export function requireData<T>(result: Result<T>): T {
  const data = checkResponse(result);
  if (data === undefined) throw new ApiError(500);
  return data;
}
