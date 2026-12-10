"use client";

import React, { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useReliefGridData } from "@/lib/events";
import { NarrativeBadge, StatusBadge } from "@/components/ui/Badges";

export default function AllocationPage() {
  const { snapshot, isLoading } = useReliefGridData();
  const [selectedCampId, setSelectedCampId] = useState<string | null>(null);

  if (isLoading || !snapshot) {
    return <div className="p-6 text-xs text-slate-400">Loading allocation decisions...</div>;
  }

  const activeAlloc =
    snapshot.allocations.find((a) => a.camp_id === selectedCampId) || snapshot.allocations[0];
  const activeCamp = activeAlloc
    ? snapshot.camps.find((c) => c.id === activeAlloc.camp_id)
    : null;

  const factorChartData = activeAlloc
    ? Object.entries(activeAlloc.factors).map(([key, val]) => ({
        factor: key,
        contribution: Number(((activeAlloc.weights[key] || 0) * val * 100).toFixed(1)),
      }))
    : [];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-bold text-white">Priority Allocation &amp; Explainability</h1>
        <p className="text-xs text-slate-400">
          Formula: score = 100 × (0.25·S + 0.20·P + 0.20·U + 0.20·M + 0.10·G + 0.05·D) • Two-pass
          allocation (50% life-critical first).
        </p>
      </div>

      {snapshot.allocations.length === 0 ? (
        <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-8 text-center text-xs text-slate-400">
          No allocation run recorded yet. Click <strong>Run Flood Simulation</strong> to compute camp priorities.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          {/* Ranked Camps */}
          <div className="space-y-2 lg:col-span-5">
            {snapshot.allocations.map((a) => {
              const camp = snapshot.camps.find((c) => c.id === a.camp_id);
              const isSelected = activeAlloc?.camp_id === a.camp_id;
              return (
                <button
                  key={a.id}
                  type="button"
                  onClick={() => setSelectedCampId(a.camp_id)}
                  className={`w-full rounded-lg border p-3 text-left transition ${
                    isSelected
                      ? "border-[#38BDF8] bg-sky-950/30"
                      : "border-[#1F2937] bg-[#111827] hover:border-slate-600"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs font-bold text-[#38BDF8]">
                      RANK #{a.rank}
                    </span>
                    <span className="font-mono text-sm font-bold tabular-nums text-white">
                      {a.score.toFixed(1)} / 100
                    </span>
                  </div>
                  <div className="mt-1 text-sm font-semibold text-white">
                    {camp?.name || a.camp_id}
                  </div>
                  <div className="mt-1 flex flex-wrap gap-2 font-mono text-[11px] text-slate-400">
                    <span>Pop: {camp?.population.toLocaleString()}</span>
                    <span>Med: {camp?.medical_cases}</span>
                    <span>Sev: {camp?.severity}/4</span>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Why this camp? Panel */}
          {activeAlloc && (
            <div className="space-y-3 rounded-lg border border-[#1F2937] bg-[#111827] p-4 lg:col-span-7">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold text-white">
                    Why this camp? — {activeCamp?.name}
                  </h2>
                  <p className="text-xs text-slate-300">{activeAlloc.explanation}</p>
                </div>
                <NarrativeBadge source={activeAlloc.narrative_source} />
              </div>

              <div className="h-48 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={factorChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
                    <XAxis dataKey="factor" tick={{ fill: "#94A3B8", fontSize: 12 }} />
                    <YAxis tick={{ fill: "#94A3B8", fontSize: 11 }} />
                    <Tooltip contentStyle={{ backgroundColor: "#111827", borderColor: "#1F2937", fontSize: 12 }} />
                    <Bar dataKey="contribution" name="Score Points" fill="#38BDF8" />
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 text-xs">
                <div className="rounded border border-[#1F2937] bg-[#0A0F1A] p-2.5">
                  <div className="font-mono text-[11px] uppercase text-slate-400">
                    Allocated Quantities
                  </div>
                  <div className="mt-1.5 space-y-1 font-mono">
                    {Object.entries(activeAlloc.allocated).map(([k, v]) => (
                      <div key={k} className="flex justify-between text-emerald-300">
                        <span>{k}</span>
                        <span>{v}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded border border-[#1F2937] bg-[#0A0F1A] p-2.5">
                  <div className="font-mono text-[11px] uppercase text-slate-400">
                    Unmet Shortages
                  </div>
                  <div className="mt-1.5 space-y-1 font-mono">
                    {Object.keys(activeAlloc.unmet).length === 0 ? (
                      <span className="text-slate-400">None — 100% allocated</span>
                    ) : (
                      Object.entries(activeAlloc.unmet).map(([k, v]) => (
                        <div key={k} className="flex justify-between text-red-400">
                          <span>{k}</span>
                          <span>{v}</span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>

              <div className="rounded border border-[#1F2937] bg-[#0A0F1A] p-2.5 text-xs">
                <div className="font-mono text-[11px] uppercase text-slate-400">
                  Warehouse Selection: {activeAlloc.chosen_warehouse_id || "None"}
                </div>
                <div className="mt-1.5 space-y-1 text-slate-400">
                  {activeAlloc.rejected_options.map((ro) => (
                    <div key={ro.warehouse_id} className="flex items-center justify-between">
                      <span>{ro.name}</span>
                      <StatusBadge status={ro.reason} />
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
