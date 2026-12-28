import { createApiClient } from "@ai-career-agent/api-client";

const READINESS_TIMEOUT_MS = 2_000;
const UNAVAILABLE_STATUS = "unavailable" as const;

async function getBackendReadiness(): Promise<"ok" | typeof UNAVAILABLE_STATUS> {
  const apiBaseUrl =
    process.env.BACKEND_API_BASE_URL?.trim() || "http://127.0.0.1:8000";

  try {
    const api = createApiClient(apiBaseUrl);
    const { data, response } = await api.GET("/health/ready", {
      cache: "no-store",
      signal: AbortSignal.timeout(READINESS_TIMEOUT_MS),
    });

    if (
      response.status !== 200 ||
      typeof data !== "object" ||
      data === null ||
      !("status" in data) ||
      data.status !== "ok"
    ) {
      return UNAVAILABLE_STATUS;
    }

    return "ok";
  } catch {
    return UNAVAILABLE_STATUS;
  }
}

export default async function Home() {
  const status = await getBackendReadiness();

  return (
    <main>
      <h1>AI Career Agent</h1>
      <p>Development scaffold. Application features are not available yet.</p>
      <p>Backend readiness: {status}</p>
    </main>
  );
}
