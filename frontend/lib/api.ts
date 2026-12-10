import type { Snapshot, SummaryReport } from "./types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ??
  (typeof window !== "undefined" && window.location.hostname === "localhost"
    ? "http://localhost:8000"
    : "");

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.message) msg = body.message;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getSnapshot: () => request<Snapshot>("/api/state/snapshot"),
  getSummary: () => request<SummaryReport>("/api/summary"),
  startSim: () => request("/api/simulation/start", { method: "POST" }),
  pauseSim: () => request("/api/simulation/pause", { method: "POST" }),
  resumeSim: () => request("/api/simulation/resume", { method: "POST" }),
  stepSim: () => request("/api/simulation/step", { method: "POST" }),
  setSpeed: (speed: number) =>
    request("/api/simulation/speed", { method: "POST", body: JSON.stringify({ speed }) }),
  setAutonomy: (autonomy_mode: "AUTONOMOUS" | "APPROVAL") =>
    request("/api/simulation/autonomy", {
      method: "POST",
      body: JSON.stringify({ autonomy_mode }),
    }),
  resetSim: () => request("/api/simulation/reset", { method: "POST" }),
  triggerAgents: (trigger = "MANUAL_OPERATOR_RUN") =>
    request("/api/agents/run", { method: "POST", body: JSON.stringify({ trigger }) }),
  ackAlert: (id: string) => request(`/api/alerts/${id}/acknowledge`, { method: "POST" }),
  resolveAlert: (id: string) => request(`/api/alerts/${id}/resolve`, { method: "POST" }),
  approveOrder: (id: string) => request(`/api/orders/${id}/approve`, { method: "POST" }),
  holdOrder: (id: string) => request(`/api/orders/${id}/hold`, { method: "POST" }),
  resumeOrder: (id: string) => request(`/api/orders/${id}/resume`, { method: "POST" }),
  cancelOrder: (id: string) => request(`/api/orders/${id}/cancel`, { method: "POST" }),
  blockRoad: (id: string, reason = "Operator reported blockage", water_depth_m = 1.4) =>
    request(`/api/roads/${id}/block`, {
      method: "POST",
      body: JSON.stringify({ reason, water_depth_m }),
    }),
  reopenRoad: (id: string) => request(`/api/roads/${id}/reopen`, { method: "POST" }),
  adjustInventory: (owner_id: string, resource_id: string, delta: number, owner_type = "WAREHOUSE") =>
    request("/api/inventory/adjust", {
      method: "POST",
      body: JSON.stringify({ owner_type, owner_id, resource_id, delta }),
    }),
  createReplenishment: (supplier_id: string, warehouse_id: string, resource_id: string, quantity: number) =>
    request("/api/replenishments", {
      method: "POST",
      body: JSON.stringify({ supplier_id, warehouse_id, resource_id, quantity }),
    }),
  vehicleBreakdown: (id: string) => request(`/api/vehicles/${id}/breakdown`, { method: "POST" }),
  vehicleRestore: (id: string) => request(`/api/vehicles/${id}/restore`, { method: "POST" }),
};
