export interface StopInput {
  name: string;
  dwell_seconds: number;
}

export interface PlanFormData {
  origin: string;
  destination: string;
  stops: StopInput[];
  mode: string;
  traffic_model: string;
  departure_time: string;
  avoid: string[];
}

export interface EsimHook {
  activation_required: boolean;
  country_iso: string;
  carrier_hint?: string;
  zone_entry_coord?: number[];
}

export interface GroundTransportHook {
  provider_hint?: string;
  vehicle_type?: string;
  bookable: boolean;
  booking_deep_link?: string;
}

export interface AccommodationHook {
  search_radius_meters: number;
  anchor_coord?: number[];
  checkin_window_start?: string;
}

export interface ActivitiesHook {
  search_radius_meters: number;
  anchor_coord?: number[];
  dwell_seconds: number;
}

export interface IntegrationHooks {
  esim: EsimHook;
  ground_transport: GroundTransportHook;
  accommodation: AccommodationHook;
  activities: ActivitiesHook;
}

export interface StepResult {
  html_instructions: string;
  distance_meters: number;
  duration_seconds: number;
  travel_mode: string;
  transit_line?: string;
  transit_vehicle?: string;
  departure_stop?: string;
  arrival_stop?: string;
}

export interface LegDescription {
  leg_index: number;
  mode: string;
  from_name: string;
  to_name: string;
  departure_time: string;
  arrival_time: string;
  duration_label: string;
  distance_label: string;
  steps: StepResult[];
  geometry: [number, number][];
  transit_lines: string[];
  integration_hooks: IntegrationHooks;
}

export interface ResolvedStop {
  name: string;
  formatted_address: string;
  lat: number;
  lon: number;
}

export interface TripPlanResponse {
  request_id: string;
  origin: ResolvedStop;
  destination: ResolvedStop;
  stops: ResolvedStop[];
  departure_time: string;
  arrival_time: string;
  total_duration_label: string;
  total_distance_label: string;
  total_duration_seconds: number;
  total_distance_meters: number;
  legs: LegDescription[];
  full_geometry: [number, number][];
  modes_used: string[];
}

export interface ScoreBreakdown {
  duration_weight: number;
  distance_weight: number;
  normalized_duration: number;
  normalized_distance: number;
}

export interface SegmentResult {
  segment_index: number;
  origin_label?: string;
  destination_label?: string;
  start_coord: number[];
  end_coord: number[];
  distance_meters: number;
  duration_seconds: number;
  departure_time?: string;
  arrival_time?: string;
  travel_mode: string;
  steps: StepResult[];
  geometry: [number, number][];
  integration_hooks: IntegrationHooks;
}

export interface RouteResult {
  route_index: number;
  score: number;
  score_breakdown: ScoreBreakdown;
  total_distance_meters: number;
  total_duration_seconds: number;
  summary_label: string;
  geometry: [number, number][];
  segments: SegmentResult[];
  integration_hooks: IntegrationHooks;
}

export interface RouteQueryResponse {
  request_id: string;
  origin: Record<string, unknown>;
  destination: Record<string, unknown>;
  mode: string;
  best_route: RouteResult;
  alternatives: RouteResult[];
  scored_at: string;
}

export interface CompareModeResponse {
  request_id: string;
  modes_compared: string[];
  results: Record<string, RouteQueryResponse>;
  recommended_mode: string;
  recommendation_reason: string;
}

export interface AutocompleteItem {
  description: string;
  main_text: string;
  secondary_text: string;
}

export interface LegOverride {
  mode: string;
  geometry: [number, number][];
  total_duration_seconds: number;
  total_distance_meters: number;
}
