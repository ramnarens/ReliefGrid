export type DataSource = "SIMULATED" | "LIVE_API" | "OPERATOR_REPORTED" | "VERIFIED";
export type NarrativeSource = "Gemini" | "Rule-based";

export interface SimState {
  clock_min: number;
  speed: number;
  status: "READY" | "RUNNING" | "PAUSED" | "COMPLETED";
  seed: number;
  autonomy_mode: "AUTONOMOUS" | "APPROVAL";
  weather_mode: string;
}

export interface WeatherReading {
  rainfall_mm_hr: number;
  wind_kmh: number;
  river_level_m: number;
  forecast_summary: string;
  risk_level: "LOW" | "MODERATE" | "HIGH" | "CRITICAL";
  source: DataSource;
  observed_at: string | null;
  confidence: number;
}

export interface WeatherHistoryPoint {
  sim_time_min: number;
  rainfall_mm_hr: number;
  wind_kmh: number;
  river_level_m: number;
  risk_level: string;
  source: DataSource;
}

export interface ResourceType {
  id: string;
  name: string;
  unit: string;
  kg_per_unit: number;
  m3_per_unit: number;
  life_critical: boolean;
  planning_rate: number;
  planning_basis: string;
}

export interface Camp {
  id: string;
  name: string;
  node_id: string;
  lat: number;
  lng: number;
  population: number;
  medical_cases: number;
  vulnerable_count: number;
  severity: number;
  needs_alternative_access: boolean;
  status: string;
  on_hand: Record<string, number>;
}

export interface WarehouseInventoryItem {
  resource_id: string;
  on_hand: number;
  reserved: number;
  available: number;
  reorder_level: number;
}

export interface Warehouse {
  id: string;
  name: string;
  node_id: string;
  lat: number;
  lng: number;
  capacity_m3: number;
  used_m3: number;
  has_jetty: boolean;
  inventory: WarehouseInventoryItem[];
}

export interface Supplier {
  id: string;
  name: string;
  node_id: string;
  lat: number;
  lng: number;
  lead_time_min: number;
  reliability: number;
  stock: Record<string, number>;
}

export interface Vehicle {
  id: string;
  name: string;
  vehicle_type: string;
  capacity_kg: number;
  capacity_m3: number;
  max_wading_depth_m: number;
  mode: "ROAD" | "WATER";
  home_node_id: string;
  current_node_id: string;
  lat: number;
  lng: number;
  status: "IDLE" | "LOADING" | "EN_ROUTE" | "RETURNING" | "BROKEN_DOWN";
  current_delivery_id: string | null;
}

export interface RoadNode {
  id: string;
  name: string;
  lat: number;
  lng: number;
  node_type: string;
  elevation_m: number;
}

export interface RoadEdge {
  id: string;
  name: string;
  from_node_id: string;
  to_node_id: string;
  geometry: [number, number][];
  distance_km: number;
  speed_kmh: number;
  mode: "ROAD" | "WATER";
  water_depth_m: number;
  status: "OPEN" | "RISKY" | "BLOCKED";
  source: DataSource;
  reason: string;
  observed_at: string | null;
  confidence: number;
}

export interface FloodZone {
  id: string;
  name: string;
  severity: number;
  stage: number;
  active: boolean;
  geojson: { type: string; coordinates: number[][][] };
  source: DataSource;
  observed_at: string | null;
  confidence: number;
}

export interface AlertItem {
  id: string;
  severity: "CRITICAL" | "HIGH" | "WARNING" | "INFO";
  region: string;
  title: string;
  message: string;
  status: "ACTIVE" | "ACKNOWLEDGED" | "RESOLVED";
  source: DataSource;
  observed_at: string | null;
  confidence: number;
  sim_time_min: number;
}

export interface OrderItem {
  resource_id: string;
  requested_qty: number;
  allocated_qty: number;
  delivered_qty: number;
  unmet_qty: number;
}

export interface ReliefOrder {
  id: string;
  camp_id: string;
  priority_score: number;
  status: string;
  autonomy_mode: string;
  created_sim_min: number;
  items: OrderItem[];
}

export interface Delivery {
  id: string;
  order_id: string;
  vehicle_id: string;
  warehouse_id: string;
  camp_id: string;
  route_nodes: string[];
  route_edges: string[];
  route_geometry: [number, number][];
  alternative_route: {
    route_nodes?: string[];
    route_edges?: string[];
    geometry?: [number, number][];
    distance_km?: number;
    eta_min?: number;
  };
  total_distance_km: number;
  eta_min: number;
  progress_pct: number;
  status: string;
  risk_level: string;
  avoid_reason: string;
  status_history: { status: string; sim_time_min: number; note: string }[];
  cargo: Record<string, number>;
  created_sim_min: number;
}

export interface ReplenishmentOrder {
  id: string;
  supplier_id: string;
  warehouse_id: string;
  resource_id: string;
  quantity: number;
  status: string;
  eta_min: number;
  created_sim_min: number;
}

export interface AllocationDecision {
  id: string;
  run_id: string;
  camp_id: string;
  factors: Record<string, number>;
  weights: Record<string, number>;
  score: number;
  rank: number;
  chosen_warehouse_id: string | null;
  rejected_options: { warehouse_id: string; name: string; reason: string }[];
  allocated: Record<string, number>;
  unmet: Record<string, number>;
  explanation: string;
  narrative_source: NarrativeSource;
}

export interface AgentRun {
  id: string;
  trigger: string;
  status: string;
  iteration_count: number;
  started_sim_min: number;
  finished_sim_min: number | null;
  summary: string;
}

export interface AgentMessage {
  id: number;
  run_id: string;
  sequence: number;
  from_agent: string;
  to_agent: string;
  type: "OBSERVATION" | "PROPOSAL" | "CONSTRAINT" | "DECISION" | "ESCALATION" | "ERROR";
  summary: string;
  payload: Record<string, unknown>;
  data_source: DataSource;
  narrative_source: NarrativeSource;
  duration_ms: number;
  sim_time_min: number;
  timestamp: string | null;
}

export interface Snapshot {
  scenario: {
    id: string;
    name: string;
    region: string;
    description: string;
    center_lat: number;
    center_lng: number;
  };
  config: {
    priority_weights: Record<string, number>;
    planning_assumptions_note: string;
    verified_road_feed_connected: boolean;
  };
  sim_state: SimState;
  weather: WeatherReading;
  weather_history: WeatherHistoryPoint[];
  resources: ResourceType[];
  camps: Camp[];
  warehouses: Warehouse[];
  suppliers: Supplier[];
  vehicles: Vehicle[];
  road_nodes: RoadNode[];
  road_edges: RoadEdge[];
  flood_zones: FloodZone[];
  alerts: AlertItem[];
  orders: ReliefOrder[];
  deliveries: Delivery[];
  replenishments: ReplenishmentOrder[];
  allocations: AllocationDecision[];
  agent_runs: AgentRun[];
  agent_messages: AgentMessage[];
}

export interface SummaryReport {
  scenario_status: string;
  sim_time_min: number;
  people_total: number;
  people_reached: number;
  overall_coverage_pct: number;
  orders_total: number;
  deliveries_total: number;
  deliveries_completed: number;
  reroutes_executed: number;
  avg_delivery_eta_min: number;
  items_delivered: Record<string, number>;
  unmet_needs: Record<string, number>;
  camp_coverages: {
    camp_id: string;
    name: string;
    population: number;
    severity: number;
    coverage_pct: number;
    needs_alternative_access: boolean;
  }[];
  agent_runs_count: number;
  next_actions: string[];
  narrative_source: NarrativeSource;
  executive_summary: string;
}
