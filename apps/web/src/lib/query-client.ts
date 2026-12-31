import { QueryClient } from "@tanstack/react-query";

export function createQueryClient() {
  return new QueryClient();
}

let browserClient: QueryClient | undefined;

export function getQueryClient() {
  if (typeof window === "undefined") return createQueryClient();
  browserClient ??= createQueryClient();
  return browserClient;
}

export function clearQueryClient(client: QueryClient) {
  void client.cancelQueries();
  client.clear();
}
