import { createApiClient } from "@ai-career-agent/api-client";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.trim() || "http://localhost:8000";

export const api = createApiClient(API_BASE_URL);

type Denial = "invalid-request" | "other";

const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function requestIdFrom(response: Response): string | null {
  const value = response.headers.get("x-request-id");
  return value && UUID_PATTERN.test(value) ? value : null;
}

export class ApiError extends Error {
  constructor(readonly status: number, readonly denial: Denial = "other", readonly requestId: string | null = null) {
    super(errorMessage(status));
  }
}

export function appendReference(message: string, requestId: string | null): string {
  return requestId ? `${message} Reference: ${requestId}` : message;
}

export function withReference(message: string, error: unknown): string {
  return error instanceof ApiError && error.status !== 401
    ? appendReference(message, error.requestId) : message;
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
    throw new ApiError(result.response.status, invalidRequest ? "invalid-request" : "other",
      requestIdFrom(result.response));
  }
  return result.data;
}

export function requireData<T>(result: Result<T>): T {
  const data = checkResponse(result);
  if (data === undefined) throw new ApiError(500, "other", requestIdFrom(result.response));
  return data;
}
