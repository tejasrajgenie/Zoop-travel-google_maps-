from contextlib import asynccontextmanager
from fastapi import FastAPI
from .routes.routing import router as routing_router
from ..router import gmaps
from ..config import DEFAULT_REGION


@asynccontextmanager
async def lifespan(app: FastAPI):
    if gmaps is None:
        raise RuntimeError("Google Maps API client failed to initialize. Check GOOGLE_MAPS_API_KEY in .env")
    yield


app = FastAPI(
    title="Zoop Routing API",
    version="1.0.0",
    description="Google Maps routing backbone for Zoop travel execution system. "
                "Returns best route + alternatives with integration hooks for eSIM, "
                "ground transport, accommodation, and activities APIs.",
    lifespan=lifespan,
)

app.include_router(routing_router, prefix="/api/v1/routes", tags=["routing"])
