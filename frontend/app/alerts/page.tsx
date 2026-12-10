"use client";

import React, { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useReliefGridData } from "@/lib/events";
import { SourceBadge, StatusBadge } from "@/components/ui/Badges";

export default function AlertsPage() {
  const { snapshot, isLoading } = useReliefGridData();
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState("ALL");

  if (isLoading || !snapshot) {
    return <div className="p-6 text-xs text-slate-400">Loading alerts...</div>;
  }

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["snapshot"] });

  const alerts = snapshot.alerts.filter((a) => filter === "ALL" || a.status === filter);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-lg font-bold text-white">Operational Alerts</h1>
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="rounded border border-[#1F2937] bg-[#111827] px-2.5 py-1.5 text-xs text-slate-200"
        >
          <option value="ALL">All Statuses</option>
          <option value="ACTIVE">Active</option>
          <option value="ACKNOWLEDGED">Acknowledged</option>
          <option value="RESOLVED">Resolved</option>
        </select>
      </div>

      {alerts.length === 0 ? (
        <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-8 text-center text-xs text-slate-400">
          No alerts matching filter.
        </div>
      ) : (
        <div className="space-y-2">
          {alerts.map((a) => (
            <div
              key={a.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#1F2937] bg-[#111827] p-3 text-xs"
            >
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusBadge status={a.severity} />
                  <StatusBadge status={a.status} />
                  <SourceBadge source={a.source} />
                  <span className="font-mono text-[11px] text-slate-400">
                    T+{Math.round(a.sim_time_min)}m • {a.region}
                  </span>
                </div>
                <div className="text-sm font-semibold text-white">{a.title}</div>
                <p className="text-slate-300">{a.message}</p>
              </div>

              <div className="flex items-center gap-2">
                {a.status === "ACTIVE" && (
                  <button
                    type="button"
                    onClick={async () => {
                      await api.ackAlert(a.id);
                      await refresh();
                    }}
                    className="rounded border border-amber-500/40 bg-amber-950/40 px-2.5 py-1 font-medium text-amber-200 hover:bg-amber-950/70"
                  >
                    Acknowledge
                  </button>
                )}
                {a.status !== "RESOLVED" && (
                  <button
                    type="button"
                    onClick={async () => {
                      await api.resolveAlert(a.id);
                      await refresh();
                    }}
                    className="rounded bg-emerald-600 px-2.5 py-1 font-medium text-white hover:bg-emerald-500"
                  >
                    Resolve
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
