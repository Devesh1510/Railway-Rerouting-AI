// src/api/railwayApi.ts
// ============================================================
// API SERVICE LAYER
//
// Every function tries the real backend first.
// If the backend is unreachable it falls back to mock data
// so the UI always works.
// ============================================================

export const API_BASE = "http://127.0.0.1:8000";
export const WS_URL   = "ws://127.0.0.1:8000/ws";

// ============================================================
// TYPES
// ============================================================

export type TrainStatus = "ON TIME" | "DELAYED" | "REROUTED" | "ARRIVED";

export interface Train {
  id: string;
  name: string;
  origin: string;
  destination: string;
  position: string;
  status: TrainStatus;
  state: string;
  delay_minutes: number;
  rerouted: boolean;
  reroute_reason: string | null;
  current_route: string[];
  planned_route: string[];
  current_section: { from: string; to: string } | null;
  remaining_travel_time: number;
}

export interface Section {
  id: string;
  from: string;
  to: string;
  status: "OPEN" | "BLOCKED" | "RESTRICTED";
  distance_km: number | null;
  travel_time: number | null;
  capacity: number | null;
}

export interface Incident {
  incident_id: string;
  type: string;
  from: string;
  to: string;
  severity: string;
  active: boolean;
}

export interface NetworkState {
  simulation_time: string;
  trains: Train[];
  sections: Section[];
  incidents: Incident[];
  conflicts: unknown[];
}

export interface AiDecision {
  train_no: string;
  decision: "HOLD" | "REROUTE" | "NO_ACTION";
  section?: string;
  reason: string;
  confidence: number;
  alternative_route?: string[];
  additional_time?: number;
}

export interface AiAnalysis {
  status: string;
  held_train_count?: number;
  decisions: AiDecision[];
  message?: string;
}

// ============================================================
// MOCK FALLBACK DATA
// ============================================================

const MOCK_TRAINS: Train[] = [
  {
    id: "12115",
    name: "Siddheshwar Express",
    origin: "Solapur",
    destination: "Pune",
    position: "Daund",
    status: "ON TIME",
    state: "RUNNING",
    delay_minutes: 0,
    rerouted: false,
    reroute_reason: null,
    current_route: ["Solapur", "Daund", "Uruli", "Hadapsar", "Pune"],
    planned_route: ["Solapur", "Daund", "Uruli", "Hadapsar", "Pune"],
    current_section: { from: "Daund", to: "Uruli" },
    remaining_travel_time: 87,
  },
  {
    id: "11020",
    name: "Konark Express",
    origin: "Daund",
    destination: "Pune",
    position: "Uruli",
    status: "ON TIME",
    state: "RUNNING",
    delay_minutes: 0,
    rerouted: false,
    reroute_reason: null,
    current_route: ["Daund", "Uruli", "Hadapsar", "Pune"],
    planned_route: ["Daund", "Uruli", "Hadapsar", "Pune"],
    current_section: { from: "Uruli", to: "Hadapsar" },
    remaining_travel_time: 37,
  },
  {
    id: "12163",
    name: "Chennai Express",
    origin: "Solapur",
    destination: "Kalyan",
    position: "Solapur",
    status: "ON TIME",
    state: "WAITING",
    delay_minutes: 0,
    rerouted: false,
    reroute_reason: null,
    current_route: ["Solapur", "Daund", "DDCC", "Ahilyanagar", "Manmad", "Kalyan"],
    planned_route: ["Solapur", "Daund", "DDCC", "Ahilyanagar", "Manmad", "Kalyan"],
    current_section: null,
    remaining_travel_time: 555,
  },
  {
    id: "22106",
    name: "Indrayani Express",
    origin: "Daund",
    destination: "Pune",
    position: "Daund",
    status: "ON TIME",
    state: "WAITING",
    delay_minutes: 0,
    rerouted: false,
    reroute_reason: null,
    current_route: ["Daund", "Uruli", "Hadapsar", "Pune"],
    planned_route: ["Daund", "Uruli", "Hadapsar", "Pune"],
    current_section: null,
    remaining_travel_time: 87,
  },
];

const MOCK_SECTIONS: Section[] = [
  { id: "Solapur-Daund",    from: "Solapur",    to: "Daund",       status: "OPEN", distance_km: 75,  travel_time: 70,  capacity: 2 },
  { id: "Daund-Uruli",      from: "Daund",      to: "Uruli",       status: "OPEN", distance_km: 55,  travel_time: 50,  capacity: 2 },
  { id: "Uruli-Hadapsar",   from: "Uruli",      to: "Hadapsar",    status: "OPEN", distance_km: 30,  travel_time: 25,  capacity: 2 },
  { id: "Hadapsar-Pune",    from: "Hadapsar",   to: "Pune",        status: "OPEN", distance_km: 10,  travel_time: 12,  capacity: 3 },
  { id: "Daund-DDCC",       from: "Daund",      to: "DDCC",        status: "OPEN", distance_km: 35,  travel_time: 35,  capacity: 2 },
  { id: "DDCC-Ahilyanagar", from: "DDCC",       to: "Ahilyanagar", status: "OPEN", distance_km: 120, travel_time: 120, capacity: 2 },
  { id: "Ahilyanagar-Manmad",from:"Ahilyanagar",to: "Manmad",      status: "OPEN", distance_km: 150, travel_time: 150, capacity: 2 },
  { id: "Manmad-Kalyan",    from: "Manmad",     to: "Kalyan",      status: "OPEN", distance_km: 180, travel_time: 180, capacity: 3 },
  { id: "Kalyan-Pune",      from: "Kalyan",     to: "Pune",        status: "OPEN", distance_km: 120, travel_time: 130, capacity: 2 },
];

export const MOCK_STATE: NetworkState = {
  simulation_time: new Date().toISOString(),
  trains: MOCK_TRAINS,
  sections: MOCK_SECTIONS,
  incidents: [],
  conflicts: [],
};

// ============================================================
// HELPERS
// ============================================================

async function apiFetch<T>(
  path: string,
  options?: RequestInit
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers ?? {}),
    },
  });

  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status} ${body}`);
  }

  return res.json() as Promise<T>;
}

// ============================================================
// API FUNCTIONS WITH FALLBACK
// ============================================================

/** Full network state snapshot */
export async function fetchNetworkState(): Promise<{
  data: NetworkState;
  live: boolean;
}> {
  try {
    const data = await apiFetch<NetworkState>("/api/status");
    return { data, live: true };
  } catch {
    return { data: MOCK_STATE, live: false };
  }
}

/** Ping to check if backend is reachable */
export async function checkBackendHealth(): Promise<boolean> {
  try {
    await apiFetch<unknown>("/");
    return true;
  } catch {
    return false;
  }
}

/** Trigger a manual simulation step */
export async function stepSimulation(): Promise<NetworkState | null> {
  try {
    const res = await apiFetch<{ state: NetworkState }>("/api/simulate/step", {
      method: "POST",
    });
    return res.state;
  } catch {
    return null;
  }
}

/** Reset the simulation */
export async function resetSimulation(): Promise<NetworkState | null> {
  try {
    const res = await apiFetch<{ state: NetworkState }>("/api/simulate/reset", {
      method: "POST",
    });
    return res.state;
  } catch {
    return null;
  }
}

/** Create an incident */
export async function createIncident(
  from_station: string,
  to_station: string,
  incident_type = "TRACK_BLOCKAGE",
  severity = "HIGH"
): Promise<{ success: boolean; incident?: Incident; ai_response?: AiAnalysis }> {
  try {
    return await apiFetch("/api/incidents", {
      method: "POST",
      body: JSON.stringify({ from_station, to_station, incident_type, severity }),
    });
  } catch {
    return { success: false };
  }
}

/** Resolve an incident */
export async function resolveIncident(
  incident_id: string
): Promise<boolean> {
  try {
    await apiFetch(`/api/incidents/${incident_id}`, { method: "DELETE" });
    return true;
  } catch {
    return false;
  }
}

/** Fetch AI decisions */
export async function fetchDecisions(): Promise<AiAnalysis | null> {
  try {
    return await apiFetch<AiAnalysis>("/api/decisions");
  } catch {
    return null;
  }
}

/** Apply AI decisions */
export async function applyDecisions(): Promise<unknown> {
  try {
    return await apiFetch("/api/decisions/apply", { method: "POST" });
  } catch {
    return null;
  }
}
