"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Bell,
  CheckCircle2,
  Droplets,
  MapPin,
  Package,
  Play,
  Sparkles,
  Truck,
  Users,
} from "lucide-react";
import { api } from "@/lib/api";
import { useReliefGridData } from "@/lib/events";
import { OperationsMap } from "@/components/map/OperationsMap";
import { ActivityFeed } from "@/components/agents/ActivityFeed";
import { StatusBadge } from "@/components/ui/Badges";
import type { AgentMessage } from "@/lib/types";

function getGuidedCaption(clockMin: number, status: string): string {
  if (status === "READY" && clockMin === 0) {
    return "0:00 — Baseline Operations: 6 Guwahati camps (~8,000 residents), 3 depots, 4 suppliers, and 10 vehicles ready. Click 'Run Flood Simulation' to begin.";
  }
  if (clockMin < 8) {
    return "0:25 — Monsoon Squall Intensifies: Weather Monitoring Agent detects rising rainfall and river levels above danger mark.";
  }
  if (clockMin < 16) {
    return "0:50 — Stage 2 Flood Surge: Roads submerge; agents collaborate, detect Medical Kit shortage, raise supplier order, and dispatch boats to North Bank Char.";
  }
  if (clockMin < 24) {
    return "1:30 — Priority & Safe Routing: Inspect 'Why this camp?' on /allocation or click any green delivery route to compare detours around blocked roads.";
  }
  if (clockMin < 36) {
    return "2:00 — Mid-Route Road Failure: VIP Road culvert collapses while trucks are en route — Route Optimisation triggers a live reroute.";
  }
  if (clockMin < 54) {
    return "2:40 — Replenishment & Second Wave: Regional supplier convoy arrives; inventory updates and remaining orders dispatch.";
  }
  return "3:10 — Operation Summary Ready: Open /summary to inspect before/after camp coverage, items delivered, reroutes, and remaining unmet needs.";
}

export default function CommandCenterPage() {
  const { snapshot, isLoading, isError, refetch } = useReliefGridData();
  const [selectedDeliveryId, setSelectedDeliveryId] = useState<string | null>(null);
  const [focusCoords, setFocusCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [mobileTab, setMobileTab] = useState<"map" | "feed">("map");
  const [guidedDemo, setGuidedDemo] = useState(true);

  if (isLoading) {
    return (
      <div className="flex h-96 items-center justify-center text-sm text-slate-400">
        Connecting to ReliefGrid Operations Server...
      </div>
    );
  }

  if (isError || !snapshot) {
    return (
      <div className="mx-auto max-w-lg rounded-lg border border-red-500/40 bg-red-950/30 p-6 text-center">
        <AlertTriangle className="mx-auto h-8 w-8 text-red-400" />
        <h2 className="mt-2 text-base font-semibold text-white">Backend Connection Lost</h2>
        <p className="mt-1 text-xs text-slate-300">
          Ensure the FastAPI server is running on localhost:8000.
        </p>
        <button
          type="button"
          onClick={() => refetch()}
          className="mt-4 rounded bg-[#38BDF8] px-4 py-1.5 text-xs font-semibold text-slate-950"
        >
          Retry Connection
        </button>
      </div>
    );
  }

  const totalPeople = snapshot.camps.reduce((acc, c) => acc + c.population, 0);
  const activeZones = snapshot.flood_zones.filter((z) => z.active).length;
  const activeVehicles = snapshot.vehicles.filter((v) =>
    ["LOADING", "EN_ROUTE", "RETURNING"].includes(v.status)
  ).length;
  const pendingOrders = snapshot.orders.filter((o) =>
    ["PROPOSED", "APPROVED", "RESERVED", "LOADING", "EN_ROUTE"].includes(o.status)
  ).length;
  const completedDeliveries = snapshot.deliveries.filter((d) => d.status === "DELIVERED").length;
  const activeAlerts = snapshot.alerts.filter((a) => a.status === "ACTIVE").length;

  const waterAvail = snapshot.warehouses.reduce(
    (s, w) => s + (w.inventory.find((i) => i.resource_id === "water_litre")?.available || 0),
    0
  );
  const unmetCount = snapshot.allocations.filter((a) => Object.keys(a.unmet).length > 0).length;

  const kpis = [
    { label: "Affected People", value: totalPeople.toLocaleString(), icon: Users, tone: "text-sky-400" },
    { label: "Emergency Zones", value: activeZones, icon: Droplets, tone: "text-orange-400" },
    { label: "Water Available", value: `${Math.round(waterAvail).toLocaleString()} L`, icon: Package, tone: "text-cyan-400" },
    { label: "Active Vehicles", value: `${activeVehicles}/${snapshot.vehicles.length}`, icon: Truck, tone: "text-emerald-400" },
    { label: "Pending Orders", value: pendingOrders, icon: MapPin, tone: "text-yellow-400" },
    { label: "Completed Deliveries", value: completedDeliveries, icon: CheckCircle2, tone: "text-emerald-400" },
    { label: "Camps w/ Shortages", value: unmetCount, icon: AlertTriangle, tone: "text-red-400" },
    { label: "Active Alerts", value: activeAlerts, icon: Bell, tone: activeAlerts > 0 ? "text-red-400" : "text-slate-400" },
  ];

  const handleSelectFeedMsg = (msg: AgentMessage) => {
    const p = msg.payload || {};
    const topCampId = typeof p.top_camp === "string" ? p.top_camp : null;
    if (topCampId) {
      const camp = snapshot.camps.find((c) => c.id === topCampId);
      if (camp) setFocusCoords({ lat: camp.lat, lng: camp.lng });
    }
  };

  return (
    <div className="space-y-3">
      {/* Guided Demo Caption Bar */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-sky-500/30 bg-sky-950/30 px-3 py-2 text-xs">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 shrink-0 text-[#38BDF8]" />
          {guidedDemo ? (
            <span className="text-sky-100">
              {getGuidedCaption(snapshot.sim_state.clock_min, snapshot.sim_state.status)}
            </span>
          ) : (
            <span className="text-slate-400">Guided Demo captions hidden.</span>
          )}
        </div>
        <div className="flex items-center gap-2">
          {snapshot.sim_state.status === "READY" && (
            <button
              type="button"
              onClick={() => api.startSim()}
              className="inline-flex items-center gap-1 rounded bg-[#38BDF8] px-2.5 py-1 text-xs font-semibold text-slate-950"
            >
              <Play className="h-3 w-3" /> Run Flood Simulation
            </button>
          )}
          <button
            type="button"
            onClick={() => setGuidedDemo((v) => !v)}
            className="font-mono text-[11px] text-sky-300 hover:underline"
          >
            {guidedDemo ? "Hide Guide" : "Guided Demo"}
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-8">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <div
              key={k.label}
              className="rounded-lg border border-[#1F2937] bg-[#111827] px-2.5 py-2"
            >
              <div className="flex items-center justify-between text-[11px] text-slate-400">
                <span className="truncate">{k.label}</span>
                <Icon className={`h-3.5 w-3.5 shrink-0 ${k.tone}`} />
              </div>
              <div className="mt-1 font-mono text-lg font-bold tabular-nums text-white">
                {k.value}
              </div>
            </div>
          );
        })}
      </div>

      {/* Mobile Tab Switcher */}
      <div className="flex gap-2 md:hidden">
        <button
          type="button"
          onClick={() => setMobileTab("map")}
          className={`flex-1 rounded py-1.5 text-xs font-semibold ${
            mobileTab === "map" ? "bg-[#38BDF8] text-slate-950" : "bg-[#111827] text-slate-300"
          }`}
        >
          Operational Map
        </button>
        <button
          type="button"
          onClick={() => setMobileTab("feed")}
          className={`flex-1 rounded py-1.5 text-xs font-semibold ${
            mobileTab === "feed" ? "bg-[#38BDF8] text-slate-950" : "bg-[#111827] text-slate-300"
          }`}
        >
          AI Feed ({snapshot.agent_messages.length})
        </button>
      </div>

      {/* Center Map + Right AI Activity Feed */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
        <div className={`lg:col-span-8 ${mobileTab === "map" ? "block" : "hidden md:block"}`}>
          <OperationsMap
            snapshot={snapshot}
            selectedDeliveryId={selectedDeliveryId}
            focusCoords={focusCoords}
            heightClass="h-[440px]"
          />
        </div>
        <div className={`lg:col-span-4 ${mobileTab === "feed" ? "block" : "hidden md:block"}`}>
          <ActivityFeed
            messages={snapshot.agent_messages}
            runs={snapshot.agent_runs}
            onSelectMessage={handleSelectFeedMsg}
            compact
          />
        </div>
      </div>

      {/* Bottom: Priority Camp Queue + Active Deliveries */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        {/* Priority Camp Queue */}
        <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
              Priority Camp Queue
            </h2>
            <Link href="/allocation" className="font-mono text-[11px] text-[#38BDF8] hover:underline">
              Why this camp? →
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#1F2937] font-mono text-[11px] text-slate-400">
                <tr>
                  <th className="py-1.5 pr-2">Rank</th>
                  <th className="py-1.5 pr-2">Camp</th>
                  <th className="py-1.5 pr-2">Pop</th>
                  <th className="py-1.5 pr-2">Sev</th>
                  <th className="py-1.5 pr-2">Score</th>
                  <th className="py-1.5">Access</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1F2937]/70">
                {(snapshot.allocations.length > 0
                  ? snapshot.allocations.map((a) => {
                      const c = snapshot.camps.find((x) => x.id === a.camp_id);
                      return {
                        id: a.camp_id,
                        rank: a.rank,
                        name: c?.name || a.camp_id,
                        pop: c?.population || 0,
                        sev: c?.severity || 0,
                        score: a.score,
                        isolated: c?.needs_alternative_access || false,
                        lat: c?.lat,
                        lng: c?.lng,
                      };
                    })
                  : snapshot.camps.map((c, idx) => ({
                      id: c.id,
                      rank: idx + 1,
                      name: c.name,
                      pop: c.population,
                      sev: c.severity,
                      score: 0,
                      isolated: c.needs_alternative_access,
                      lat: c.lat,
                      lng: c.lng,
                    }))
                ).map((row) => (
                  <tr
                    key={row.id}
                    onClick={() =>
                      row.lat && row.lng && setFocusCoords({ lat: row.lat, lng: row.lng })
                    }
                    className="cursor-pointer hover:bg-slate-800/40"
                  >
                    <td className="py-1.5 pr-2 font-mono text-[#38BDF8]">#{row.rank}</td>
                    <td className="py-1.5 pr-2 font-medium text-white">{row.name}</td>
                    <td className="py-1.5 pr-2 font-mono tabular-nums">
                      {row.pop.toLocaleString()}
                    </td>
                    <td className="py-1.5 pr-2 font-mono">{row.sev}/4</td>
                    <td className="py-1.5 pr-2 font-mono font-semibold tabular-nums">
                      {row.score > 0 ? row.score.toFixed(1) : "—"}
                    </td>
                    <td className="py-1.5">
                      {row.isolated ? (
                        <StatusBadge status="CRITICAL" />
                      ) : (
                        <StatusBadge status="OPEN" />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Active Deliveries */}
        <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
              Active Deliveries (Click to highlight route)
            </h2>
            <Link href="/logistics" className="font-mono text-[11px] text-[#38BDF8] hover:underline">
              All Logistics →
            </Link>
          </div>
          <div className="max-h-64 space-y-1.5 overflow-y-auto">
            {snapshot.deliveries.length === 0 ? (
              <div className="py-6 text-center text-xs text-slate-400">
                No deliveries dispatched yet.
              </div>
            ) : (
              snapshot.deliveries.slice(0, 10).map((d) => {
                const veh = snapshot.vehicles.find((v) => v.id === d.vehicle_id);
                const camp = snapshot.camps.find((c) => c.id === d.camp_id);
                const selected = selectedDeliveryId === d.id;
                return (
                  <div
                    key={d.id}
                    onClick={() => setSelectedDeliveryId(selected ? null : d.id)}
                    className={`cursor-pointer rounded border p-2 text-xs transition ${
                      selected
                        ? "border-[#38BDF8] bg-sky-950/30"
                        : "border-[#1F2937] bg-[#0A0F1A]/70 hover:border-slate-600"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-white">
                        {veh?.mode === "WATER" ? "🚤 " : "🚛 "}
                        {veh?.name || d.vehicle_id} → {camp?.name || d.camp_id}
                      </span>
                      <StatusBadge status={d.status} />
                    </div>
                    <div className="mt-1 flex items-center justify-between font-mono text-[11px] tabular-nums text-slate-400">
                      <span>
                        {d.total_distance_km} km • ETA {d.eta_min}m
                      </span>
                      <span>{d.progress_pct.toFixed(0)}%</span>
                    </div>
                    {d.avoid_reason && (
                      <div className="mt-1 text-[11px] text-amber-300">{d.avoid_reason}</div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
