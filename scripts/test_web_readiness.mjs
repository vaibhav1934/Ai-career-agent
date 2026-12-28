import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { setTimeout as delay } from "node:timers/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const webDirectory = resolve(root, "apps/web");
const nextExecutable = resolve(webDirectory, "node_modules/next/dist/bin/next");
const requestTimeoutMs = 2_000;
let backendMode = "healthy";
let backendAbortedResponses = 0;
const backend = createServer((request, response) => {
  if (request.url !== "/health/ready") {
    response.writeHead(404).end();
    return;
  }

  if (backendMode === "slow") {
    const timer = setTimeout(() => {
      if (!response.destroyed) {
        response.writeHead(200, { "content-type": "application/json" });
        response.end('{"status":"ok"}');
      }
    }, requestTimeoutMs + 2_000);
    response.on("close", () => {
      if (!response.writableEnded) {
        backendAbortedResponses += 1;
        clearTimeout(timer);
      }
    });
    return;
  }

  if (backendMode === "malformed") {
    response.writeHead(200, { "content-type": "application/json" });
    response.end("{not-json");
    return;
  }

  const replies = {
    healthy: [200, '{"status":"ok"}'],
    unavailable: [503, '{"status":"unavailable"}'],
    unexpected_error: [500, '{"detail":"synthetic failure"}'],
    unexpected_shape: [200, '{"status":"unknown"}'],
  };
  const [statusCode, body] = replies[backendMode];
  response.writeHead(statusCode, { "content-type": "application/json" });
  response.end(body);
});

function listen(server, port = 0) {
  return new Promise((resolveListen, reject) => {
    server.once("error", reject);
    server.listen(port, "127.0.0.1", () => {
      server.removeListener("error", reject);
      resolveListen(server.address().port);
    });
  });
}

function close(server) {
  return new Promise((resolveClose, reject) => {
    server.close((error) => (error ? reject(error) : resolveClose()));
  });
}

async function unusedPort() {
  const probe = createServer();
  const port = await listen(probe);
  await close(probe);
  return port;
}

async function startNext(baseUrl) {
  const port = await unusedPort();
  const child = spawn(
    process.execPath,
    [nextExecutable, "start", "--hostname", "127.0.0.1", "--port", String(port)],
    {
      cwd: webDirectory,
      env: {
        ...process.env,
        BACKEND_API_BASE_URL: baseUrl,
        NEXT_TELEMETRY_DISABLED: "1",
      },
      stdio: ["ignore", "pipe", "pipe"],
    },
  );
  let logs = "";
  child.stdout.setEncoding("utf8").on("data", (chunk) => (logs += chunk));
  child.stderr.setEncoding("utf8").on("data", (chunk) => (logs += chunk));

  try {
    const readyBy = Date.now() + 30_000;
    while (Date.now() < readyBy) {
      if (child.exitCode !== null) {
        throw new Error(`Next.js exited during startup:\n${logs}`);
      }
      try {
        const response = await fetch(`http://127.0.0.1:${port}/`, {
          signal: AbortSignal.timeout(1_000),
          cache: "no-store",
        });
        await response.arrayBuffer();
        if (response.status === 200) {
          return { child, url: `http://127.0.0.1:${port}/`, logs: () => logs };
        }
      } catch {
        await delay(200);
      }
    }
    throw new Error(`Next.js did not become ready:\n${logs}`);
  } catch (error) {
    await stopNext({ child, logs: () => logs });
    throw error;
  }
}

async function stopNext(instance) {
  if (instance.child.exitCode !== null || instance.child.signalCode !== null) return;
  await new Promise((resolveExit, reject) => {
    const timer = setTimeout(() => {
      instance.child.kill();
      reject(new Error(`Next.js did not stop cleanly:\n${instance.logs()}`));
    }, 5_000);
    instance.child.once("exit", () => {
      clearTimeout(timer);
      resolveExit();
    });
    instance.child.kill();
  });
}

function visibleText(html) {
  return html
    .replace(/<!--[\s\S]*?-->|<[^>]*>/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&quot;/g, '"')
    .replace(/&#x27;/g, "'")
    .replace(/\s+/g, " ");
}

async function assertReadiness(instance, expected, label) {
  const response = await fetch(instance.url, {
    signal: AbortSignal.timeout(7_000),
    cache: "no-store",
  });
  const html = await response.text();
  const text = visibleText(html);
  assert.equal(response.status, 200, `${label}: homepage should stay available`);
  assert.match(text, new RegExp(`Backend readiness:\\s*${expected}`), label);
  assert.doesNotMatch(
    html,
    /127\\.0\\.0\\.1|f04-backend\\.invalid|stack trace|ECONN|ENOTFOUND|synthetic failure/i,
    label,
  );
  console.log(`${label}: HTTP ${response.status}, readiness=${expected}`);
}

async function assertBoundedReadiness(instance, expected, label) {
  const started = Date.now();
  await assertReadiness(instance, expected, label);
  const elapsed = Date.now() - started;
  assert.ok(elapsed < 6_000, `${label}: homepage took ${elapsed}ms`);
  console.log(`${label}: completed in ${elapsed}ms`);
}

let mainNext;
let refusedNext;
let dnsNext;
let invalidUrlNext;
let backendListening = false;
try {
  const backendPort = await listen(backend);
  backendListening = true;
  mainNext = await startNext(`http://127.0.0.1:${backendPort}`);
  backendMode = "healthy";
  await assertReadiness(mainNext, "ok", "healthy HTTP 200");

  backendMode = "unavailable";
  await assertReadiness(mainNext, "unavailable", "HTTP 503");

  backendMode = "unexpected_error";
  await assertReadiness(mainNext, "unavailable", "unexpected HTTP 500");

  backendMode = "malformed";
  await assertReadiness(mainNext, "unavailable", "malformed JSON");

  backendMode = "unexpected_shape";
  await assertReadiness(mainNext, "unavailable", "unexpected response shape");

  backendMode = "slow";
  await assertBoundedReadiness(mainNext, "unavailable", "backend exceeds timeout");
  assert.ok(backendAbortedResponses > 0, "timed-out backend request should be aborted");

  await close(backend);
  backendListening = false;
  await assertReadiness(mainNext, "unavailable", "backend stopped");

  const refusedPort = await unusedPort();
  refusedNext = await startNext(`http://127.0.0.1:${refusedPort}`);
  await assertBoundedReadiness(refusedNext, "unavailable", "connection refused");

  dnsNext = await startNext("http://f04-backend.invalid:54321");
  await assertBoundedReadiness(dnsNext, "unavailable", "DNS failure");

  invalidUrlNext = await startNext("not-a-valid-backend-url");
  await assertReadiness(invalidUrlNext, "unavailable", "invalid backend base URL");

  await listen(backend, backendPort);
  backendListening = true;
  backendMode = "healthy";
  await assertReadiness(mainNext, "ok", "backend recovery");
  console.log("readiness integration scenarios: all passed");
} finally {
  if (invalidUrlNext) await stopNext(invalidUrlNext);
  if (dnsNext) await stopNext(dnsNext);
  if (refusedNext) await stopNext(refusedNext);
  if (mainNext) await stopNext(mainNext);
  if (backendListening) await close(backend);
}
