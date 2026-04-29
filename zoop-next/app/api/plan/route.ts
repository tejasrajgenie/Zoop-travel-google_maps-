const FASTAPI = process.env.FASTAPI_URL ?? "http://localhost:8000";

export async function POST(req: Request) {
  const body = await req.json();

  // FastAPI expects Optional[datetime] — strip empty string so it gets null
  if (!body.departure_time) delete body.departure_time;

  try {
    const upstream = await fetch(`${FASTAPI}/api/v1/routes/plan`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await upstream.json();
    return Response.json(data, { status: upstream.status });
  } catch {
    return Response.json({ error: "Cannot reach FastAPI backend on port 8000." }, { status: 502 });
  }
}
