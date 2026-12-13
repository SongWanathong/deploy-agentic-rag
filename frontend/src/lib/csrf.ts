/** Read the non-HttpOnly CSRF cookie so the client can attach X-CSRF-Token on POSTs. */
export function getCsrfToken(): string {
  if (typeof document === "undefined") {
    return "";
  }
  const pairs = document.cookie.split(";");
  for (const pair of pairs) {
    const [rawKey, ...rest] = pair.trim().split("=");
    if (rawKey === "csrf_token") {
      return decodeURIComponent(rest.join("="));
    }
  }
  return "";
}
