import { buildForwardHeaders, getBackendBaseUrl } from "@/lib/bff";

export async function GET(req: Request): Promise<Response> {
  const upstream = await fetch(`${getBackendBaseUrl()}/api/documents`, {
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
  const formData = await req.formData();
  const upstream = await fetch(`${getBackendBaseUrl()}/api/documents`, {
    method: "POST",
    headers: buildForwardHeaders(req),
    body: formData,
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
