import { randomBytes } from "node:crypto";
import { spawnSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(fileURLToPath(new URL("..", import.meta.url)));
const project = `quality-e2e-${randomBytes(12).toString("hex")}`;
const temporaryDirectory = mkdtempSync(resolve(tmpdir(), "quality-e2e-"));
const override = resolve(temporaryDirectory, "compose.yaml");
const key = () => randomBytes(32).toString("base64url");
const env = {
  ...process.env,
  APP_ENV: "development",
  POSTGRES_DB: "quality_browser_pytest",
  POSTGRES_USER: "quality_browser",
  POSTGRES_PASSWORD: key(),
  KEYCLOAK_DB: "keycloak",
  KEYCLOAK_DB_USER: "keycloak",
  KEYCLOAK_DB_PASSWORD: key(),
  KEYCLOAK_ADMIN: "quality_admin",
  KEYCLOAK_ADMIN_PASSWORD: key(),
  OIDC_CLIENT_ID: "ai-career-agent-web",
  OIDC_ISSUER_URL: "http://localhost:8080/realms/ai-career-agent",
  OIDC_DISCOVERY_URL: "http://keycloak:8080/realms/ai-career-agent/.well-known/openid-configuration",
  OIDC_REDIRECT_URI: "http://localhost:8000/api/v1/auth/oidc/callback",
  WEB_ORIGIN: "http://localhost:3000",
  OIDC_TRANSACTION_ENCRYPTION_KEY: `${key()}=`,
  AUTH_RATE_LIMIT_HMAC_KEY: key(),
  BACKEND_PORT: "8000",
  WEB_PORT: "3000",
  KEYCLOAK_PORT: "8080",
  MAILPIT_PORT: "8025",
  PLAYWRIGHT_BROWSERS_PATH: resolve(root, "node_modules", ".cache", "ms-playwright"),
  QUALITY_COMPOSE_PROJECT: project,
};
delete env.COMPOSE_FILE;
delete env.COMPOSE_PROFILES;

const composeArgs = [
  "compose", "--project-name", project,
  "--env-file", resolve(root, ".env.example"),
  "-f", resolve(root, "compose.yaml"),
  "-f", override,
];

function docker(args, timeout = 300_000) {
  const result = spawnSync("docker", args, { cwd: root, env, encoding: "utf8", timeout });
  if (result.status !== 0 || result.error) {
    throw new Error(`Docker command failed: ${args.slice(0, 3).join(" ")}`);
  }
  return result.stdout.trim();
}

async function checkPort(port) {
  await new Promise((accept, reject) => {
    const server = createServer();
    server.once("error", reject);
    server.listen(port, "127.0.0.1", () => server.close(accept));
  });
}

async function waitFor(url) {
  const deadline = Date.now() + 180_000;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(2_000) });
      if (response.ok) return;
    } catch {
      // Service startup is polled until the deadline.
    }
    await new Promise((accept) => setTimeout(accept, 1_000));
  }
  throw new Error("A required isolated service did not become ready.");
}

let mayHaveResources = false;
let failed = false;
try {
  writeFileSync(override, `services:\n  keycloak:\n    image: ${project}-keycloak:local\n`);
  docker(["info", "--format", "{{.ServerVersion}}"]);
  for (const resource of ["container", "network", "volume"]) {
    const found = docker([resource, "ls", "-q", "--filter", `label=com.docker.compose.project=${project}`]);
    if (found) throw new Error("Generated Compose project already exists.");
  }
  for (const port of [3000, 8000, 8025, 8080]) await checkPort(port);
  console.log("Starting a uniquely isolated browser-test Compose project.");
  mayHaveResources = true;
  docker([...composeArgs, "up", "--detach", "--build", "--wait", "--wait-timeout", "240"], 600_000);
  docker([...composeArgs, "exec", "-T", "backend", "sh", "-c",
    "cd /workspace/apps/backend && alembic -c alembic.ini upgrade head"]);
  await Promise.all([
    waitFor("http://localhost:3000"),
    waitFor("http://localhost:8000/health/ready"),
    waitFor("http://localhost:8080/realms/ai-career-agent/.well-known/openid-configuration"),
    waitFor("http://localhost:8025/api/v1/info"),
  ]);
  const result = spawnSync(process.execPath, [
    resolve(root, "node_modules", "@playwright", "test", "cli.js"),
    "test", "--config", resolve(root, "tests", "browser", "playwright.config.mjs"),
  ], { cwd: root, env, stdio: "inherit", timeout: 600_000 });
  if (result.status !== 0 || result.error) throw new Error("Browser tests did not pass.");
} catch (error) {
  failed = true;
  console.error(error instanceof Error ? error.message : "Browser test setup failed.");
} finally {
  if (mayHaveResources) {
    try {
      docker([...composeArgs, "down", "--volumes", "--remove-orphans"], 180_000);
      console.log("Removed the isolated browser-test project and its volume.");
    } catch {
      failed = true;
      console.error(`Cleanup failed for isolated project ${project}; inspect it before retrying.`);
    }
  }
  rmSync(temporaryDirectory, { recursive: true, force: true });
}
if (failed) process.exitCode = 1;
