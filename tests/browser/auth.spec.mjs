import { randomBytes } from "node:crypto";
import { spawnSync } from "node:child_process";
import { expect, test } from "@playwright/test";

for (const [code, message] of [
  ["invalid", "Sign-in could not be completed."],
  ["unavailable", "Authentication is temporarily unavailable."],
  ["rate_limited", "Too many sign-in attempts. Please wait and try again."],
]) {
  test(`auth error ${code} displays a retry`, async ({ page }) => {
    await page.goto(`/?auth_error=${code}`);
    await expect(page.getByRole("alert").filter({ hasText: message })).toHaveText(message);
    await expect(page.getByRole("button", { name: "Try signing in again" })).toBeVisible();
    await expect(page.getByText("Checking your session")).not.toBeVisible();
  });
}

test("registration, verification, sign in, sign out and accelerated session expiry", async ({
  page, request, context,
}) => {
  const project = process.env.QUALITY_COMPOSE_PROJECT;
  if (!project || !/^quality-e2e-[a-f0-9]{24}$/.test(project) ||
      process.env.POSTGRES_DB !== "quality_browser_pytest") {
    throw new Error("An isolated browser-test database is required.");
  }
  const email = `browser-${randomBytes(12).toString("hex")}@example.test`;
  const password = `${randomBytes(24).toString("base64url")}aA1!`;

  console.log("Browser stage: register and request verification.");
  await page.goto("/");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.locator("#firstName").fill("Synthetic");
  await page.locator("#lastName").fill("Browser");
  await page.locator("#email").fill(email);
  if (await page.locator("#username").isVisible()) await page.locator("#username").fill(email);
  await page.getByRole("button", { name: /register/i }).click();

  let verificationUrl;
  await expect.poll(async () => {
    const messages = await (await request.get("http://localhost:8025/api/v1/messages")).json();
    for (const message of messages.messages ?? []) {
      if (!(message.To ?? []).some((recipient) => recipient.Address === email)) continue;
      const detail = await (await request.get(`http://localhost:8025/api/v1/message/${message.ID}`)).json();
      const links = [...(detail.HTML ?? "").matchAll(/href="([^"]+)"/g)];
      const link = links.map((match) => match[1].replaceAll("&amp;", "&"))
        .find((value) => value.startsWith("http://localhost:8080/realms/ai-career-agent/login-actions/action-token"));
      if (link) {
        verificationUrl = link;
        return true;
      }
    }
    return false;
  }, { timeout: 60_000 }).toBe(true);
  console.log("Browser stage: verify email and set initial password.");
  await page.goto(verificationUrl);
  const continueLogin = page.getByRole("link", { name: /continue login process/i });
  if (await continueLogin.isVisible()) await continueLogin.click();
  await page.locator("#password-new").fill(password);
  await page.locator("#password-confirm").fill(password);
  await page.getByRole("button", { name: /submit/i }).click();
  await expect(page.getByText("Signed in as")).toBeVisible();
  console.log("Browser stage: sign out and sign in.");
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("button", { name: "Sign in", exact: true })).toBeVisible();

  await context.clearCookies();
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await page.locator("#username").fill(email);
  await page.locator("#password").fill(password);
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByText("Signed in as")).toBeVisible();

  console.log("Browser stage: expire the isolated session.");
  const result = spawnSync("docker", [
    "compose", "--project-name", project,
    "exec", "-T", "db", "psql", "-U", "quality_browser", "-d", "quality_browser_pytest",
    "-v", "ON_ERROR_STOP=1", "-v", `email=${email}`,
  ], {
    encoding: "utf8",
    timeout: 30_000,
    input: "UPDATE app_session SET idle_expires_at = now() - interval '1 second' WHERE user_id = (SELECT id FROM app_user WHERE email = :'email') AND revoked_at IS NULL;\n",
  });
  expect(result.status).toBe(0);
  expect(result.stdout.trim()).toBe("UPDATE 1");
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(page.getByText(/Your session has expired/)).toBeVisible();
});
