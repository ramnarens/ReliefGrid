"use client";

import React, { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Play } from "lucide-react";
import { api } from "@/lib/api";
import { useReliefGridData } from "@/lib/events";
import { ActivityFeed } from "@/components/agents/ActivityFeed";
import { StatusBadge } from "@/components/ui/Badges";

const WORKFLOW_NODES = [
  "Weather Monitoring",
  "Route Optimisation",
  "Supply Chain",
  "Resource Allocation",
  "Vehicle Tracking",
  "Coordination",
];

export default function AgentsPage() {
  const { snapshot, isLoading } = useReliefGridData();
  const queryClient = useQueryClient();
  const [running, setRunning] = useState(false);

  if (isLoading || !snapshot) {
    return <div className="p-6 text-xs text-slate-400">Loading agent telemetry...</div>;
  }

  const latestMsg = snapshot.agent_messages[snapshot.agent_messages.length - 1];

  const handleRunAgents = async () => {
    setRunning(true);
    try {
      await api.triggerAgents("MANUAL_OPERATOR_RUN");
      await queryClient.invalidateQueries({ queryKey: ["snapshot"] });
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-bold text-white">LangGraph Multi-Agent Orchestration</h1>
          <p className="text-xs text-slate-400">
            Blackboard coordination with deterministic services and up to 2 constraint-feedback loops.
          </p>
        </div>
        <button
          type="button"
          disabled={running}
          onClick={handleRunAgents}
          className="inline-flex items-center gap-1.5 rounded bg-[#38BDF8] px-3 py-1.5 text-xs font-semibold text-slate-950 disabled:opacity-50"
        >
          <Play className="h-3.5 w-3.5" /> {running ? "Running..." : "Run Planning Cycle"}
        </button>
      </div>

      {/* Workflow Graph */}
      <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
          Agent Workflow Pipeline
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          {WORKFLOW_NODES.map((node, i) => {
            const isActive = latestMsg?.from_agent === node;
            return (
              <React.Fragment key={node}>
                <div
                  className={`rounded-md border px-3 py-2 text-xs font-medium ${
                    isActive
                      ? "border-[#38BDF8] bg-sky-500/20 text-[#38BDF8]"
                      : "border-[#1F2937] bg-[#0A0F1A] text-slate-200"
                  }`}
                >
                  {node}
                </div>
                {i < WORKFLOW_NODES.length - 1 && <span className="text-slate-500">→</span>}
              </React.Fragment>
            );
          })}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <ActivityFeed messages={snapshot.agent_messages} runs={snapshot.agent_runs} />
        </div>

        <div className="space-y-4 lg:col-span-5">
          {/* Weather & River Trend Chart */}
          <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
            <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
              Rainfall &amp; River Level Trend
            </h2>
            <div className="h-48 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={snapshot.weather_history}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
                  <XAxis dataKey="sim_time_min" tick={{ fill: "#94A3B8", fontSize: 11 }} />
                  <YAxis tick={{ fill: "#94A3B8", fontSize: 11 }} />
                  <Tooltip contentStyle={{ backgroundColor: "#111827", borderColor: "#1F2937", fontSize: 12 }} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Line type="monotone" dataKey="rainfall_mm_hr" name="Rain (mm/h)" stroke="#38BDF8" strokeWidth={2} />
                  <Line type="monotone" dataKey="river_level_m" name="River (m)" stroke="#EF4444" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Replan History */}
          <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
            <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
              Replan History ({snapshot.agent_runs.length})
            </h2>
            <div className="max-h-64 space-y-2 overflow-y-auto text-xs">
              {snapshot.agent_runs.map((r) => (
                <div key={r.id} className="rounded border border-[#1F2937] bg-[#0A0F1A] p-2">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[#38BDF8]">{r.id}</span>
                    <StatusBadge status={r.status} />
                  </div>
                  <div className="mt-1 font-medium text-slate-200">{r.trigger}</div>
                  <div className="mt-0.5 font-mono text-[11px] text-slate-400">
                    T+{Math.round(r.started_sim_min)}m • {r.summary}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
