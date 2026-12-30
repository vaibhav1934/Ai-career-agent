export function safeReferenceUrl(value: string): string | null {
  if (
    value.length > 2048 ||
    !value.startsWith("https://") ||
    /[\s\\\p{C}]/u.test(value) ||
    value.slice(8).split(/[/?#]/, 1)[0].includes("@")
  ) return null;

  try {
    const url = new URL(value);
    return url.protocol === "https:" && url.hostname && !url.username && !url.password
      ? value
      : null;
  } catch {
    return null;
  }
}
