"use client";

import React, { useMemo, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Plus, Search } from "lucide-react";
import { api } from "@/lib/api";
import { useReliefGridData } from "@/lib/events";
import { StatusBadge } from "@/components/ui/Badges";

export default function ResourcesPage() {
  const { snapshot, isLoading } = useReliefGridData();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [whFilter, setWhFilter] = useState("ALL");
  const [repWh, setRepWh] = useState("wh-guwahati-central");
  const [repSup, setRepSup] = useState("sup-nalbari");
  const [repRes, setRepRes] = useState("medical_kit");
  const [repQty, setRepQty] = useState(40);
  const [msg, setMsg] = useState("");

  const chartData = useMemo(() => {
    if (!snapshot) return [];
    const totalPop = snapshot.camps.reduce((s, c) => s + c.population, 0);
    const totalSev = snapshot.camps.reduce((s, c) => s + c.severity, 0);

    return snapshot.resources.map((r) => {
      let demand = 0;
      if (r.planning_basis === "per_person") demand = totalPop * r.planning_rate;
      else if (r.planning_basis === "per_100_people") demand = Math.ceil((totalPop / 100) * r.planning_rate);
      else if (r.planning_basis === "per_20_people") demand = Math.ceil((totalPop / 20) * r.planning_rate);
      else if (r.planning_basis === "per_severity") demand = totalSev * r.planning_rate;

      const available = snapshot.warehouses.reduce(
        (s, w) => s + (w.inventory.find((i) => i.resource_id === r.id)?.available || 0),
        0
      );
      return {
        name: r.name,
        demand: Math.round(demand),
        available: Math.round(available),
      };
    });
  }, [snapshot]);

  if (isLoading || !snapshot) {
    return <div className="p-6 text-xs text-slate-400">Loading resources...</div>;
  }

  const handleAdjust = async (whId: string, resId: string, delta: number) => {
    await api.adjustInventory(whId, resId, delta);
    await queryClient.invalidateQueries({ queryKey: ["snapshot"] });
  };

  const handleReplenish = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.createReplenishment(repSup, repWh, repRes, repQty);
    setMsg(`Replenishment order placed for ${repQty} ${repRes}.`);
    await queryClient.invalidateQueries({ queryKey: ["snapshot"] });
  };

  const rows = snapshot.warehouses
    .filter((w) => whFilter === "ALL" || w.id === whFilter)
    .flatMap((w) =>
      w.inventory.map((i) => ({
        whId: w.id,
        whName: w.name,
        ...i,
        resName: snapshot.resources.find((r) => r.id === i.resource_id)?.name || i.resource_id,
        unit: snapshot.resources.find((r) => r.id === i.resource_id)?.unit || "",
      }))
    )
    .filter(
      (row) =>
        !search.trim() ||
        row.resName.toLowerCase().includes(search.toLowerCase()) ||
        row.whName.toLowerCase().includes(search.toLowerCase())
    );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-bold text-white">Resources &amp; Warehouse Inventory</h1>
          <p className="text-xs text-slate-400">{snapshot.config.planning_assumptions_note}</p>
        </div>
      </div>

      {/* Warehouse Capacity Bars */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {snapshot.warehouses.map((w) => {
          const pct = Math.min(100, Math.round((w.used_m3 / w.capacity_m3) * 100));
          return (
            <div key={w.id} className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-white">{w.name}</span>
                {w.has_jetty && <StatusBadge status="BOAT JETTY" />}
              </div>
              <div className="mt-2 flex justify-between font-mono text-xs text-slate-400">
                <span>Volume Used</span>
                <span>
                  {w.used_m3} / {w.capacity_m3} m³ ({pct}%)
                </span>
              </div>
              <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-[#0A0F1A]">
                <div className="h-full bg-[#38BDF8]" style={{ width: `${pct}%` }} />
              </div>
            </div>
          );
        })}
      </div>

      {/* Demand vs Available Chart */}
      <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
        <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
          24h Gross Demand vs Warehouse Available Stock
        </h2>
        <div className="h-56 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1F2937" />
              <XAxis dataKey="name" tick={{ fill: "#94A3B8", fontSize: 11 }} />
              <YAxis tick={{ fill: "#94A3B8", fontSize: 11 }} />
              <Tooltip contentStyle={{ backgroundColor: "#111827", borderColor: "#1F2937", fontSize: 12 }} />
              <Legend wrapperStyle={{ fontSize: 11 }} />
              <Bar dataKey="demand" name="24h Demand" fill="#F97316" />
              <Bar dataKey="available" name="Warehouse Available" fill="#38BDF8" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Filters & Inventory Table */}
      <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search resource or warehouse..."
              className="w-full rounded border border-[#1F2937] bg-[#0A0F1A] py-1.5 pl-8 pr-2 text-xs text-white"
            />
          </div>
          <select
            value={whFilter}
            onChange={(e) => setWhFilter(e.target.value)}
            className="rounded border border-[#1F2937] bg-[#0A0F1A] px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value="ALL">All Warehouses</option>
            {snapshot.warehouses.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
          </select>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#1F2937] font-mono text-[11px] text-slate-400">
              <tr>
                <th className="py-2 pr-3">Warehouse</th>
                <th className="py-2 pr-3">Resource</th>
                <th className="py-2 pr-3">On Hand</th>
                <th className="py-2 pr-3">Reserved</th>
                <th className="py-2 pr-3">Available</th>
                <th className="py-2 pr-3">Reorder</th>
                <th className="py-2">Adjust</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1F2937]/60">
              {rows.map((r) => (
                <tr key={`${r.whId}-${r.resource_id}`} className="hover:bg-slate-800/30">
                  <td className="py-2 pr-3 text-slate-300">{r.whName}</td>
                  <td className="py-2 pr-3 font-medium text-white">{r.resName}</td>
                  <td className="py-2 pr-3 font-mono tabular-nums">
                    {r.on_hand} {r.unit}
                  </td>
                  <td className="py-2 pr-3 font-mono tabular-nums text-amber-300">{r.reserved}</td>
                  <td className="py-2 pr-3 font-mono font-semibold tabular-nums text-[#38BDF8]">
                    {r.available}
                  </td>
                  <td className="py-2 pr-3 font-mono tabular-nums">
                    {r.available <= r.reorder_level ? (
                      <StatusBadge status="LOW" />
                    ) : (
                      <span className="text-slate-400">{r.reorder_level}</span>
                    )}
                  </td>
                  <td className="py-2">
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => handleAdjust(r.whId, r.resource_id, 50)}
                        className="rounded border border-[#1F2937] bg-[#0A0F1A] px-2 py-0.5 font-mono text-[11px] text-emerald-300 hover:border-emerald-500"
                      >
                        +50
                      </button>
                      <button
                        type="button"
                        onClick={() => handleAdjust(r.whId, r.resource_id, -10)}
                        className="rounded border border-[#1F2937] bg-[#0A0F1A] px-2 py-0.5 font-mono text-[11px] text-slate-300 hover:border-slate-500"
                      >
                        -10
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Suppliers & Manual Replenishment */}
      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <div className="rounded-lg border border-[#1F2937] bg-[#111827] p-3">
          <h2 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-300">
            Regional Suppliers &amp; Active Replenishments
          </h2>
          <div className="space-y-2 text-xs">
            {snapshot.suppliers.map((s) => (
              <div key={s.id} className="rounded border border-[#1F2937] bg-[#0A0F1A] p-2">
                <div className="flex justify-between font-semibold text-white">
                  <span>{s.name}</span>
                  <span className="font-mono text-[#38BDF8]">
                    Lead {s.lead_time_min}m • {Math.round(s.reliability * 100)}% rel
                  </span>
                </div>
                <div className="mt-1 font-mono text-[11px] text-slate-400">
                  MedKits: {s.stock.medical_kit || 0} • Water: {s.stock.water_litre || 0}L • Food:{" "}
                  {s.stock.food_packet || 0}
                </div>
              </div>
            ))}
          </div>
        </div>

        <form onSubmit={handleReplenish} className="rounded-lg border border-[#1F2937] bg-[#111827] p-3 space-y-2.5">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Order Supplier Replenishment
          </h2>
          <div className="grid grid-cols-2 gap-2 text-xs">
            <select
              value={repSup}
              onChange={(e) => setRepSup(e.target.value)}
              className="rounded border border-[#1F2937] bg-[#0A0F1A] p-1.5 text-white"
            >
              {snapshot.suppliers.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
            <select
              value={repWh}
              onChange={(e) => setRepWh(e.target.value)}
              className="rounded border border-[#1F2937] bg-[#0A0F1A] p-1.5 text-white"
            >
              {snapshot.warehouses.map((w) => (
                <option key={w.id} value={w.id}>{w.name}</option>
              ))}
            </select>
            <select
              value={repRes}
              onChange={(e) => setRepRes(e.target.value)}
              className="rounded border border-[#1F2937] bg-[#0A0F1A] p-1.5 text-white"
            >
              {snapshot.resources.map((r) => (
                <option key={r.id} value={r.id}>{r.name}</option>
              ))}
            </select>
            <input
              type="number"
              min={1}
              value={repQty}
              onChange={(e) => setRepQty(Number(e.target.value))}
              className="rounded border border-[#1F2937] bg-[#0A0F1A] p-1.5 font-mono text-white"
            />
          </div>
          <button
            type="submit"
            className="inline-flex items-center gap-1 rounded bg-[#38BDF8] px-3 py-1.5 text-xs font-semibold text-slate-950"
          >
            <Plus className="h-3.5 w-3.5" /> Dispatch Replenishment Order
          </button>
          {msg && <p className="text-xs text-emerald-400">{msg}</p>}
        </form>
      </div>
    </div>
  );
}
