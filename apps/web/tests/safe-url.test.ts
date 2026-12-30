import { describe, expect, it } from "vitest";
import { safeReferenceUrl } from "@/src/lib/safe-url";

describe("safe reference URLs", () => {
  it("allows ordinary HTTPS links", () => {
    expect(safeReferenceUrl("https://example.invalid/path?q=one")).toBe("https://example.invalid/path?q=one");
  });

  it.each([
    "javascript:alert(1)",
    "http://example.invalid",
    ["https://", "user", "@example.invalid"].join(""),
    ["https://", "user", ":", "secret", "@example.invalid"].join(""),
    "https://example.invalid\\evil",
    "https://example.invalid/path with spaces",
    "https://example.invalid/\u0000",
    "https://example.invalid/\u200b",
    `https://example.invalid/${"a".repeat(2048)}`,
  ])("rejects unsafe input", (url) => {
    expect(safeReferenceUrl(url)).toBeNull();
  });
});
