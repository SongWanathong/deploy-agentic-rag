import {
  buildForwardHeaders,
  copySetCookieHeaders,
  getBackendBaseUrl,
} from "@/lib/bff";

export async function POST(req: Request): Promise<Response> {
  const upstream = await fetch(`${getBackendBaseUrl()}/api/sessions`, {
    method: "POST",
    headers: buildForwardHeaders(req),
    cache: "no-store",
  });

  const headers = new Headers({
    "content-type": upstream.headers.get("content-type") ?? "application/json",
    "cache-control": "no-store",
  });
  copySetCookieHeaders(upstream, headers);

  return new Response(await upstream.text(), {
    status: upstream.status,
    headers,
  });
}
