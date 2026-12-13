/** Shared server-side BFF helpers keeping BACKEND_URL and session cookies off client code. */

export function getBackendBaseUrl(): string {
  return process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
}

export function buildForwardHeaders(
  req: Request,
  extra?: Record<string, string>,
): Headers {
  const headers = new Headers(extra);
  const cookie = req.headers.get("cookie");
  if (cookie) {
    headers.set("cookie", cookie);
  }
  const csrf = req.headers.get("x-csrf-token");
  if (csrf) {
    headers.set("x-csrf-token", csrf);
  }
  return headers;
}

export function copySetCookieHeaders(upstream: Response, target: Headers): void {
  const getSetCookie = (
    upstream.headers as Headers & { getSetCookie?: () => string[] }
  ).getSetCookie;
  if (typeof getSetCookie === "function") {
    for (const value of getSetCookie.call(upstream.headers)) {
      target.append("set-cookie", value);
    }
    return;
  }
  const raw = upstream.headers.get("set-cookie");
  if (raw) {
    target.set("set-cookie", raw);
  }
}
