"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Download, Printer } from "lucide-react";
import { api } from "@/lib/api";
import { NarrativeBadge, StatusBadge } from "@/components/ui/Badges";

export default function SummaryPage() {
  const { data: summary, isLoading } = useQuery({
    queryKey: ["summary"],
    queryFn: api.getSummary,
    refetchInterval: 4000,
  });

  if (isLoading || !summary) {
    return <div className="p-6 text-xs text-slate-400">Generating operation summary...</div>;
  }

  const exportJson = () => {
    const blob = new Blob([JSON.stringify(summary, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `reliefgrid-summary-T+${Math.round(summary.sim_time_min)}m.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-bold text-white">After-Action Response Summary</h1>
          <div className="mt-1 flex items-center gap-2 text-xs text-slate-400">
            <StatusBadge status={summary.scenario_status} />
            <NarrativeBadge source={summary.narrative_source} />
            <span className="font-mono">Sim Clock: T+{Math.round(summary.sim_time_min)}m</span>
          </div>
        </div>
        <div className="flex items-center gap-2 print:hidden">
          <button
            type="button"
            onClick={exportJson}
            className="inline-flex items-center gap-1.5 rounded border border-[#1F2937] bg-[#111827] px-3 py-1.5 text-xs text-slate-200 hover:border-[#38BDF8]"
          >
            <Download className="h-3.5 w-3.5" /> Export JSON
          </button>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 rounded bg-[#38BDF8] px-3 py-1.5 text-xs font-semibold text-slate-950"
          >
            <Printer className="h-3.5 w-3.5" /> Print Report
          </button>
        </div>
      </div>

      {/* Executive Summary */}
      <div className="rounded-lg border border-sky-500/30 bg-sky-950/20 p-4 text-sm text-sky-100">
        {summary.executive_summary}
      </div>

      {/* Key Outcome Metrics */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {[
          { label: "People Reached", value: `${summary.people_reached.toLocaleString()} / ${summary.people_total.toLocaleString()}` },
          { label: "24h Coverage", value: `${summary.overall_coverage_pct}%` },
          { label: "Deliveries Completed", value: `${summary.deliveries_completed} / ${summary.deliveries_total}` },
          { label: "Live Reroutes", value: summary.reroutes_executed },
          { label: "Avg Delivery ETA", value: `${summary.avg_delivery_eta_min} min` },
          { label: "Agent Runs", value: summary.agent_runs_count },
        ].map((m) => (
          <div key={m.label} className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
            <div className="text-[11px] text-slate-400">{m.label}</div>
            <div className="mt-1 font-mono text-lg font-bold tabular-nums text-white">{m.value}</div>
          </div>
        ))}
      </div>

      {/* Camp Coverage Chart */}
      <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
          Camp 24h Demand Coverage (%)
        </h2>
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={summary.camp_coverages}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
              <XAxis dataKey="name" tick={{ fill: "#94A3B8", fontSize: 10 }} />
              <YAxis domain={[0, 100]} tick={{ fill: "#94A3B8", fontSize: 11 }} />
              <Tooltip contentStyle={{ backgroundColor: "#111827", borderColor: "#1F2937", fontSize: 12 }} />
              <Bar dataKey="coverage_pct" name="Coverage %" fill="#22C55E" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-3 text-xs">
        <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
          <h3 className="font-mono text-[11px] uppercase text-slate-400">Items Delivered</h3>
          <div className="mt-2 space-y-1 font-mono">
            {Object.keys(summary.items_delivered).length === 0 ? (
              <span className="text-slate-400">No completed deliveries yet.</span>
            ) : (
              Object.entries(summary.items_delivered).map(([k, v]) => (
                <div key={k} className="flex justify-between text-emerald-300">
                  <span>{k}</span>
                  <span>{v}</span>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
          <h3 className="font-mono text-[11px] uppercase text-slate-400">Remaining Unmet Needs</h3>
          <div className="mt-2 space-y-1 font-mono">
            {Object.keys(summary.unmet_needs).length === 0 ? (
              <span className="text-emerald-400">All 24h needs covered!</span>
            ) : (
              Object.entries(summary.unmet_needs).map(([k, v]) => (
                <div key={k} className="flex justify-between text-red-400">
                  <span>{k}</span>
                  <span>{v}</span>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
          <h3 className="font-mono text-[11px] uppercase text-slate-400">Recommended Next Actions</h3>
          <ul className="mt-2 list-disc space-y-1 pl-4 text-slate-300">
            {summary.next_actions.map((act, i) => (
              <li key={i}>{act}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
