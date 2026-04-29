const FASTAPI = process.env.FASTAPI_URL ?? "http://localhost:8000";

export async function POST(req: Request) {
  const body = await req.json();

  // Translate from the frontend shape to the FastAPI shape
  const payload = {
    origin:      { lat: body.origin_lat,  lon: body.origin_lon },
    destination: { lat: body.dest_lat,    lon: body.dest_lon },
    avoid:       body.avoid ?? [],
    ...(body.departure_time ? { departure_time: body.departure_time } : {}),
  };

  try {
    const upstream = await fetch(`${FASTAPI}/api/v1/routes/compare-modes`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await upstream.json();
    return Response.json(data, { status: upstream.status });
  } catch {
    return Response.json({ error: "Cannot reach FastAPI backend on port 8000." }, { status: 502 });
  }
}
