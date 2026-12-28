import createClient from "openapi-fetch";
import type { paths } from "./generated";

export type { components, operations, paths } from "./generated";
export type ApiClient = ReturnType<typeof createApiClient>;

export function createApiClient(baseUrl: string) {
  return createClient<paths>({ baseUrl, credentials: "include" });
}
