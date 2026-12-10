"use client";

import React, { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useReliefGridData } from "@/lib/events";
import { StatusBadge } from "@/components/ui/Badges";

export default function LogisticsPage() {
  const { snapshot, isLoading } = useReliefGridData();
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [confirmCancelId, setConfirmCancelId] = useState<string | null>(null);

  if (isLoading || !snapshot) {
    return <div className="p-6 text-xs text-slate-400">Loading logistics &amp; fleet...</div>;
  }

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["snapshot"] });

  const filteredOrders = snapshot.orders.filter(
    (o) => statusFilter === "ALL" || o.status === statusFilter
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-lg font-bold text-white">Logistics, Orders &amp; Fleet</h1>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded border border-[#1F2937] bg-[#111827] px-2.5 py-1.5 text-xs text-slate-200"
        >
          <option value="ALL">All Order Statuses</option>
          {["PROPOSED", "APPROVED", "RESERVED", "LOADING", "EN_ROUTE", "DELIVERED", "ON_HOLD", "CANCELLED"].map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
      </div>

      {/* Vehicle Cards */}
      <div>
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
          Fleet Status ({snapshot.vehicles.length} Vehicles)
        </h2>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-5">
          {snapshot.vehicles.map((v) => {
            const activeDel = snapshot.deliveries.find((d) => d.id === v.current_delivery_id);
            return (
              <div key={v.id} className="rounded-lg border border-[#1F2937] bg-[#111827] p-2.5 text-xs">
                <div className="flex items-center justify-between gap-1">
                  <span className="font-semibold text-white">
                    {v.mode === "WATER" ? "🚤 " : "🚛 "}
                    {v.name}
                  </span>
                </div>
                <div className="mt-1 flex items-center justify-between">
                  <span className="text-[11px] text-slate-400">{v.vehicle_type}</span>
                  <StatusBadge status={v.status} />
                </div>
                <div className="mt-1.5 font-mono text-[11px] text-slate-400">
                  {v.capacity_kg} kg • {v.capacity_m3} m³ • Wade {v.max_wading_depth_m}m
                </div>
                {activeDel && (
                  <div className="mt-1 font-mono text-[11px] text-[#38BDF8]">
                    → {activeDel.camp_id} ({activeDel.progress_pct.toFixed(0)}%, ETA {activeDel.eta_min}m)
                  </div>
                )}
                <div className="mt-2">
                  {v.status !== "BROKEN_DOWN" ? (
                    <button
                      type="button"
                      onClick={async () => {
                        await api.vehicleBreakdown(v.id);
                        await refresh();
                      }}
                      className="w-full rounded border border-red-500/40 bg-red-950/30 py-1 font-mono text-[10px] text-red-300 hover:bg-red-950/60"
                    >
                      Simulate Breakdown
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={async () => {
                        await api.vehicleRestore(v.id);
                        await refresh();
                      }}
                      className="w-full rounded border border-emerald-500/40 bg-emerald-950/30 py-1 font-mono text-[10px] text-emerald-300"
                    >
                      Restore Vehicle
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Orders & Deliveries */}
      <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
          Relief Orders ({filteredOrders.length})
        </h2>
        <div className="space-y-2">
          {filteredOrders.length === 0 ? (
            <div className="py-6 text-center text-xs text-slate-400">No relief orders match filter.</div>
          ) : (
            filteredOrders.map((o) => {
              const camp = snapshot.camps.find((c) => c.id === o.camp_id);
              const dels = snapshot.deliveries.filter((d) => d.order_id === o.id);
              return (
                <div key={o.id} className="rounded border border-[#1F2937] bg-[#0A0F1A] p-3 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[#38BDF8]">{o.id}</span>
                      <span className="font-semibold text-white">{camp?.name || o.camp_id}</span>
                      <StatusBadge status={o.status} />
                      <span className="font-mono text-[11px] text-slate-400">
                        Priority {o.priority_score}
                      </span>
                    </div>

                    <div className="flex items-center gap-1.5">
                      {o.status === "PROPOSED" && (
                        <button
                          type="button"
                          onClick={async () => {
                            await api.approveOrder(o.id);
                            await refresh();
                          }}
                          className="rounded bg-emerald-600 px-2 py-1 text-[11px] font-semibold text-white"
                        >
                          Approve
                        </button>
                      )}
                      {["RESERVED", "LOADING", "EN_ROUTE"].includes(o.status) && (
                        <button
                          type="button"
                          onClick={async () => {
                            await api.holdOrder(o.id);
                            await refresh();
                          }}
                          className="rounded border border-amber-500/40 bg-amber-950/40 px-2 py-1 text-[11px] text-amber-200"
                        >
                          Hold
                        </button>
                      )}
                      {o.status === "ON_HOLD" && (
                        <button
                          type="button"
                          onClick={async () => {
                            await api.resumeOrder(o.id);
                            await refresh();
                          }}
                          className="rounded bg-sky-600 px-2 py-1 text-[11px] font-semibold text-white"
                        >
                          Resume
                        </button>
                      )}
                      {!["DELIVERED", "CANCELLED", "FAILED"].includes(o.status) && (
                        confirmCancelId === o.id ? (
                          <div className="flex items-center gap-1">
                            <button
                              type="button"
                              onClick={async () => {
                                await api.cancelOrder(o.id);
                                setConfirmCancelId(null);
                                await refresh();
                              }}
                              className="rounded bg-red-600 px-2 py-1 text-[11px] font-semibold text-white"
                            >
                              Confirm Cancel
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmCancelId(null)}
                              className="px-1 text-[11px] text-slate-400"
                            >
                              Keep
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setConfirmCancelId(o.id)}
                            className="rounded border border-red-500/40 px-2 py-1 text-[11px] text-red-300"
                          >
                            Cancel
                          </button>
                        )
                      )}
                    </div>
                  </div>

                  {/* Deliveries inside order */}
                  {dels.length > 0 && (
                    <div className="mt-2 grid grid-cols-1 gap-1.5 md:grid-cols-2">
                      {dels.map((d) => (
                        <div key={d.id} className="rounded border border-[#1F2937] bg-[#111827] p-2">
                          <div className="flex justify-between">
                            <span className="font-mono text-[11px] text-slate-200">
                              {d.vehicle_id} ({d.warehouse_id})
                            </span>
                            <StatusBadge status={d.status} />
                          </div>
                          <div className="mt-1 font-mono text-[10px] text-slate-400">
                            {d.total_distance_km} km • ETA {d.eta_min}m • {d.progress_pct.toFixed(0)}%
                          </div>
                          {d.avoid_reason && (
                            <div className="mt-1 text-[10px] text-amber-300">{d.avoid_reason}</div>
                          )}
                          <div className="mt-1 flex flex-wrap gap-1 font-mono text-[10px] text-slate-500">
                            {d.status_history.map((h, i) => (
                              <span key={i}>
                                {h.status}@T+{Math.round(h.sim_time_min)}m
                                {i < d.status_history.length - 1 ? " → " : ""}
                              </span>
                            ))}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
