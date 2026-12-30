import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { setTimeout as delay } from "node:timers/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { authErrorMessage } from "../apps/web/src/features/auth/auth-error.ts";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const webDirectory = resolve(root, "apps/web");
const nextExecutable = resolve(webDirectory, "node_modules/next/dist/bin/next");

function listen(server) {
  return new Promise((resolveListen, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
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

async function startNext() {
  const probe = createServer();
  const port = await listen(probe);
  await close(probe);
  const child = spawn(
    process.execPath,
    [nextExecutable, "start", "--hostname", "127.0.0.1", "--port", String(port)],
    {
      cwd: webDirectory,
      env: { ...process.env, NEXT_TELEMETRY_DISABLED: "1" },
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

let next;
try {
  assert.equal(authErrorMessage("?auth_error=invalid"), "Sign-in could not be completed.");
  assert.equal(
    authErrorMessage("?auth_error=unavailable"),
    "Authentication is temporarily unavailable.",
  );
  assert.equal(
    authErrorMessage("?auth_error=rate_limited"),
    "Too many sign-in attempts. Please wait and try again.",
  );
  assert.equal(authErrorMessage("?auth_error=synthetic-untrusted-detail"), null);
  assert.equal(authErrorMessage(""), null);
  console.log("authentication error mapping: fixed messages only");
  next = await startNext();
  const response = await fetch(next.url, {
    signal: AbortSignal.timeout(7_000),
    cache: "no-store",
  });
  const html = await response.text();
  assert.equal(response.status, 200, "homepage remains available");
  assert.match(html, /AI Career Agent/, "application shell is rendered");
  assert.match(html, /Checking your session/, "authentication starts in a loading state");
  assert.doesNotMatch(
    html,
    /access_token|refresh_token|id_token|traceback|stack trace|ECONN|ENOTFOUND/i,
    "server-rendered page does not expose credentials or internal errors",
  );
  console.log("production homepage smoke test: HTTP 200, auth shell present");
} finally {
  if (next) await stopNext(next);
}
