const messages = {
  invalid: "Sign-in could not be completed.",
  unavailable: "Authentication is temporarily unavailable.",
  rate_limited: "Too many sign-in attempts. Please wait and try again.",
} as const;

export function authErrorMessage(search: string): string | null {
  const error = new URLSearchParams(search).get("auth_error");
  if (error === "invalid" || error === "unavailable" || error === "rate_limited") {
    return messages[error];
  }
  return null;
}
