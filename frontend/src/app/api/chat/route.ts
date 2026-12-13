import { buildForwardHeaders, getBackendBaseUrl } from "@/lib/bff";

export async function GET(req: Request): Promise<Response> {
  const upstream = await fetch(`${getBackendBaseUrl()}/api/chat`, {
    method: "GET",
    headers: buildForwardHeaders(req),
    cache: "no-store",
  });

  return new Response(await upstream.text(), {
    status: upstream.status,
    headers: {
      "content-type": upstream.headers.get("content-type") ?? "application/json",
      "cache-control": "no-store",
    },
  });
}

export async function POST(req: Request): Promise<Response> {
  const body = await req.text();
  const upstream = await fetch(`${getBackendBaseUrl()}/api/chat`, {
    method: "POST",
    headers: buildForwardHeaders(req, { "content-type": "application/json" }),
    body,
    cache: "no-store",
  });

  if (!upstream.ok || !upstream.body) {
    return new Response(await upstream.text(), {
      status: upstream.status,
      headers: {
        "content-type": upstream.headers.get("content-type") ?? "application/json",
        "cache-control": "no-store",
      },
    });
  }

  return new Response(upstream.body, {
    status: upstream.status,
    headers: {
      "content-type": "text/event-stream",
      "cache-control": "no-cache, no-store",
    },
  });
}
