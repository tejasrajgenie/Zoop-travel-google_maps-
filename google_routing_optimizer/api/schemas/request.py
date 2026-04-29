from pydantic import BaseModel, Field
from typing import Literal, Optional
from datetime import datetime


class Coordinate(BaseModel):
    lat: float
    lon: float
    label: Optional[str] = None


class Waypoint(Coordinate):
    dwell_seconds: int = 0
    mode: Optional[Literal["transit", "driving", "walking", "bicycling"]] = None  # per-leg mode override


class RouteQueryRequest(BaseModel):
    origin: Coordinate
    destination: Coordinate
    waypoints: list[Waypoint] = Field(default_factory=list)
    mode: Literal["transit", "driving", "walking", "bicycling"] = "transit"
    departure_time: Optional[datetime] = None
    alternatives: bool = True
    region: Optional[str] = None
    avoid: list[Literal["tolls", "highways", "ferries"]] = Field(default_factory=list)
    traffic_model: Literal["best_guess", "pessimistic", "optimistic"] = "best_guess"


class CompareModeRequest(BaseModel):
    origin: Coordinate
    destination: Coordinate
    waypoints: list[Waypoint] = Field(default_factory=list)
    departure_time: Optional[datetime] = None
    alternatives: bool = True
    region: Optional[str] = None
    avoid: list[Literal["tolls", "highways", "ferries"]] = Field(default_factory=list)


class OptimizeWaypointsRequest(BaseModel):
    """Reorder intermediate waypoints for the shortest total trip time."""
    origin: Coordinate
    destination: Coordinate
    waypoints: list[Waypoint]
    mode: Literal["transit", "driving", "walking", "bicycling"] = "driving"
    departure_time: Optional[datetime] = None
    avoid: list[Literal["tolls", "highways", "ferries"]] = Field(default_factory=list)
    traffic_model: Literal["best_guess", "pessimistic", "optimistic"] = "best_guess"


class DistanceMatrixRequest(BaseModel):
    """Get travel time and distance between every origin-destination pair."""
    origins: list[Coordinate]
    destinations: list[Coordinate]
    mode: Literal["transit", "driving", "walking", "bicycling"] = "driving"
    departure_time: Optional[datetime] = None
    avoid: list[Literal["tolls", "highways", "ferries"]] = Field(default_factory=list)
    traffic_model: Literal["best_guess", "pessimistic", "optimistic"] = "best_guess"


class GeocodeRequest(BaseModel):
    """Convert a place name or address to coordinates."""
    query: str
    region: Optional[str] = None


class MultiModalLeg(BaseModel):
    """A single leg in a multi-modal journey with its own travel mode."""
    origin: Coordinate
    destination: Coordinate
    mode: Literal["transit", "driving", "walking", "bicycling"] = "transit"
    dwell_seconds: int = 0  # time spent at destination before next leg


class MultiModalRequest(BaseModel):
    """Each leg of the journey can have its own travel mode."""
    legs: list[MultiModalLeg]
    departure_time: Optional[datetime] = None


class PlanStop(BaseModel):
    """A stop described by place name instead of coordinates."""
    name: str
    dwell_seconds: int = 0
    mode: Optional[Literal["transit", "driving", "walking", "bicycling"]] = None


class TripPlanRequest(BaseModel):
    """Plan a full trip using place names. Backend geocodes and routes automatically."""
    origin: str
    destination: str
    stops: list[PlanStop] = Field(default_factory=list)  # intermediate stops
    mode: Literal["transit", "driving", "walking", "bicycling"] = "transit"
    departure_time: Optional[datetime] = None
    avoid: list[Literal["tolls", "highways", "ferries"]] = Field(default_factory=list)
    traffic_model: Literal["best_guess", "pessimistic", "optimistic"] = "best_guess"
    region: Optional[str] = None
