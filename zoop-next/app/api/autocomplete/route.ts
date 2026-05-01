const FASTAPI = process.env.FASTAPI_URL ?? "http://localhost:8000";

export async function GET(req: Request) {
  const { searchParams } = new URL(req.url);
  const q            = searchParams.get("q") ?? "";
  const region       = searchParams.get("region") ?? "";
  const sessionToken = searchParams.get("session_token") ?? "";

  if (q.length < 2) return Response.json([]);

  try {
    const params = new URLSearchParams({ q });
    if (region) params.set("region", region);
    if (sessionToken) params.set("session_token", sessionToken);
    const upstream = await fetch(`${FASTAPI}/api/v1/routes/autocomplete?${params}`, { signal: AbortSignal.timeout(5000) });
    const data = await upstream.json();
    return Response.json(data);
  } catch {
    return Response.json([]);
  }
}
