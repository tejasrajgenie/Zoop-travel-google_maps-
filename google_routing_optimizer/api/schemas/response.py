from pydantic import BaseModel
from typing import Optional, Any
from datetime import datetime


class EsimHook(BaseModel):
    activation_required: bool
    country_iso: str
    carrier_hint: Optional[str] = None
    zone_entry_coord: Optional[list[float]] = None


class GroundTransportHook(BaseModel):
    provider_hint: Optional[str] = None
    vehicle_type: Optional[str] = None
    bookable: bool = False
    booking_deep_link: Optional[str] = None


class AccommodationHook(BaseModel):
    search_radius_meters: int = 500
    anchor_coord: Optional[list[float]] = None
    checkin_window_start: Optional[str] = None


class ActivitiesHook(BaseModel):
    search_radius_meters: int = 1000
    anchor_coord: Optional[list[float]] = None
    dwell_seconds: int = 0


class IntegrationHooks(BaseModel):
    esim: EsimHook
    ground_transport: GroundTransportHook
    accommodation: AccommodationHook
    activities: ActivitiesHook


class ScoreBreakdown(BaseModel):
    duration_weight: float
    distance_weight: float
    normalized_duration: float
    normalized_distance: float


class StepResult(BaseModel):
    html_instructions: str
    distance_meters: int
    duration_seconds: int
    travel_mode: str
    transit_line: Optional[str] = None
    transit_vehicle: Optional[str] = None
    departure_stop: Optional[str] = None
    arrival_stop: Optional[str] = None


class SegmentResult(BaseModel):
    segment_index: int
    origin_label: Optional[str]
    destination_label: Optional[str]
    start_coord: list[float]
    end_coord: list[float]
    distance_meters: int
    duration_seconds: int
    departure_time: Optional[str]
    arrival_time: Optional[str] = None
    travel_mode: str
    steps: list[StepResult]
    geometry: list[list[float]]
    integration_hooks: IntegrationHooks


class RouteResult(BaseModel):
    route_index: int
    score: float
    score_breakdown: ScoreBreakdown
    total_distance_meters: int
    total_duration_seconds: int
    summary_label: str
    geometry: list[list[float]]
    segments: list[SegmentResult]
    integration_hooks: IntegrationHooks


class RouteQueryResponse(BaseModel):
    request_id: str
    origin: dict
    destination: dict
    mode: str
    best_route: RouteResult
    alternatives: list[RouteResult]
    scored_at: datetime


class CompareModeResponse(BaseModel):
    request_id: str
    modes_compared: list[str]
    results: dict[str, RouteQueryResponse]
    recommended_mode: str
    recommendation_reason: str


class HealthResponse(BaseModel):
    status: str
    gmaps_client_initialized: bool
    default_region: str
    timestamp: datetime


# --- New advanced response models ---

class OptimizedWaypointOrder(BaseModel):
    original_index: int
    label: Optional[str]
    lat: float
    lon: float


class OptimizeWaypointsResponse(BaseModel):
    request_id: str
    optimized_order: list[OptimizedWaypointOrder]
    total_distance_meters: int
    total_duration_seconds: int
    best_route: RouteResult
    optimization_saving_seconds: int  # time saved vs. original order


class DistanceMatrixCell(BaseModel):
    origin_index: int
    destination_index: int
    origin_label: Optional[str]
    destination_label: Optional[str]
    distance_meters: Optional[int]
    duration_seconds: Optional[int]
    duration_in_traffic_seconds: Optional[int] = None
    status: str  # OK, ZERO_RESULTS, NOT_FOUND etc.


class DistanceMatrixResponse(BaseModel):
    request_id: str
    mode: str
    cells: list[DistanceMatrixCell]
    origins: list[dict]
    destinations: list[dict]


class GeocodeResult(BaseModel):
    place_id: str
    formatted_address: str
    lat: float
    lon: float
    types: list[str]


class GeocodeResponse(BaseModel):
    request_id: str
    query: str
    results: list[GeocodeResult]


class MultiModalLegResult(BaseModel):
    leg_index: int
    mode: str
    origin_label: Optional[str]
    destination_label: Optional[str]
    start_coord: list[float]
    end_coord: list[float]
    distance_meters: int
    duration_seconds: int
    departure_time: Optional[str]
    arrival_time: Optional[str]
    steps: list[StepResult]
    geometry: list[list[float]]
    integration_hooks: IntegrationHooks


class MultiModalResponse(BaseModel):
    request_id: str
    legs: list[MultiModalLegResult]
    total_distance_meters: int
    total_duration_seconds: int
    full_geometry: list[list[float]]
    modes_used: list[str]
    scored_at: datetime


class ResolvedStop(BaseModel):
    name: str
    formatted_address: str
    lat: float
    lon: float


class LegDescription(BaseModel):
    leg_index: int
    mode: str
    from_name: str
    to_name: str
    departure_time: str
    arrival_time: str
    duration_label: str
    distance_label: str
    steps: list[StepResult]
    geometry: list[list[float]]
    transit_lines: list[str]  # transit line names used in this leg
    integration_hooks: IntegrationHooks


class TripPlanResponse(BaseModel):
    request_id: str
    origin: ResolvedStop
    destination: ResolvedStop
    stops: list[ResolvedStop]
    departure_time: str
    arrival_time: str
    total_duration_label: str
    total_distance_label: str
    total_duration_seconds: int
    total_distance_meters: int
    legs: list[LegDescription]
    full_geometry: list[list[float]]
    modes_used: list[str]
    map_html: Optional[str] = None  # inline Folium HTML for embedding
