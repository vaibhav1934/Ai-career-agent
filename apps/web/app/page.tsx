import { createApiClient } from "@ai-career-agent/api-client";

const api = createApiClient(
  process.env.BACKEND_API_BASE_URL ?? "http://127.0.0.1:8000",
);

export default async function Home() {
  const { data, error, response } = await api.GET("/health/ready", {
    cache: "no-store",
  });
  const status = data?.status ?? error?.status ?? `HTTP ${response.status}`;

  return (
    <main>
      <h1>AI Career Agent</h1>
      <p>Development scaffold. Application features are not available yet.</p>
      <p>Backend readiness: {status}</p>
    </main>
  );
}
