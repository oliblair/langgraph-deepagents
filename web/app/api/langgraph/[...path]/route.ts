/**
 * Streaming pass-through to the LangGraph Agent Server, so the browser only talks to
 * this origin and any API key stays server-side.
 */
const TARGET = process.env.LANGGRAPH_API_URL ?? "http://127.0.0.1:2024";
const API_KEY = process.env.LANGSMITH_API_KEY;

const HOP_BY_HOP = ["host", "connection", "content-length", "accept-encoding", "transfer-encoding"];

async function forward(req: Request, ctx: RouteContext<"/api/langgraph/[...path]">) {
  const { path } = await ctx.params;
  const url = new URL(req.url);
  const target = `${TARGET}/${path.map(encodeURIComponent).join("/")}${url.search}`;

  const headers = new Headers(req.headers);
  HOP_BY_HOP.forEach((h) => headers.delete(h));
  if (API_KEY) headers.set("x-api-key", API_KEY);

  const hasBody = !["GET", "HEAD"].includes(req.method);
  const upstream = await fetch(target, {
    method: req.method,
    headers,
    body: hasBody ? req.body : undefined,
    signal: req.signal,
    // Required by Node's fetch when streaming a request body.
    ...(hasBody ? { duplex: "half" } : {}),
  } as RequestInit);

  const resHeaders = new Headers(upstream.headers);
  ["content-encoding", "content-length", "transfer-encoding", "connection"].forEach((h) => resHeaders.delete(h));
  return new Response(upstream.body, { status: upstream.status, statusText: upstream.statusText, headers: resHeaders });
}

export const dynamic = "force-dynamic";
export const GET = forward;
export const POST = forward;
export const PUT = forward;
export const PATCH = forward;
export const DELETE = forward;
