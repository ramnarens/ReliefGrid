"use client";

import React, { useMemo, useState } from "react";
import { Search } from "lucide-react";
import { api } from "@/lib/api";
import { useReliefGridData } from "@/lib/events";
import { OperationsMap } from "@/components/map/OperationsMap";
import { SourceBadge, StatusBadge } from "@/components/ui/Badges";
import { useQueryClient } from "@tanstack/react-query";

export default function FullMapPage() {
  const { snapshot, isLoading } = useReliefGridData();
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [focusCoords, setFocusCoords] = useState<{ lat: number; lng: number } | null>(null);
  const [selectedDeliveryId, setSelectedDeliveryId] = useState<string | null>(null);

  const matchingRoads = useMemo(() => {
    if (!snapshot) return [];
    const q = search.trim().toLowerCase();
    return snapshot.road_edges
      .filter((e) => !q || e.name.toLowerCase().includes(q) || e.status.toLowerCase().includes(q))
      .slice(0, 20);
  }, [snapshot, search]);

  if (isLoading || !snapshot) {
    return <div className="p-6 text-xs text-slate-400">Loading map...</div>;
  }

  const toggleRoad = async (id: string, status: string) => {
    if (status === "BLOCKED") await api.reopenRoad(id);
    else await api.blockRoad(id, "Manual operator blockage", 1.4);
    await queryClient.invalidateQueries({ queryKey: ["snapshot"] });
  };

  return (
    <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
      <div className="lg:col-span-9">
        <OperationsMap
          snapshot={snapshot}
          selectedDeliveryId={selectedDeliveryId}
          focusCoords={focusCoords}
          heightClass="h-[calc(100vh-190px)] min-h-[480px]"
        />
      </div>

      <div className="flex flex-col gap-3 rounded-lg border border-[#1F2937] bg-[#111827] p-3 lg:col-span-3">
        <div className="relative">
          <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search roads, camps..."
            className="w-full rounded border border-[#1F2937] bg-[#0A0F1A] py-1.5 pl-8 pr-2 text-xs text-white placeholder:text-slate-500"
          />
        </div>

        <div>
          <h3 className="mb-1.5 font-mono text-[11px] uppercase text-slate-400">Quick Focus</h3>
          <div className="flex flex-wrap gap-1">
            {snapshot.camps.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setFocusCoords({ lat: c.lat, lng: c.lng })}
                className="rounded border border-[#1F2937] bg-[#0A0F1A] px-2 py-1 text-[11px] text-slate-200 hover:border-[#38BDF8]"
              >
                {c.name.split(" ")[0]}
              </button>
            ))}
          </div>
        </div>

        <div className="flex-1 space-y-1.5 overflow-y-auto">
          <h3 className="font-mono text-[11px] uppercase text-slate-400">
            Road Segments ({matchingRoads.length})
          </h3>
          {matchingRoads.map((edge) => (
            <div
              key={edge.id}
              className="rounded border border-[#1F2937] bg-[#0A0F1A]/80 p-2 text-xs"
            >
              <div className="flex items-center justify-between gap-1">
                <span className="font-medium text-white">{edge.name}</span>
                <StatusBadge status={edge.status} />
              </div>
              <div className="mt-1 flex items-center justify-between text-[11px] text-slate-400">
                <SourceBadge source={edge.source} />
                <button
                  type="button"
                  onClick={() => toggleRoad(edge.id, edge.status)}
                  className={`rounded px-2 py-0.5 font-mono text-[10px] font-semibold ${
                    edge.status === "BLOCKED"
                      ? "bg-emerald-600/80 text-white"
                      : "bg-red-600/80 text-white"
                  }`}
                >
                  {edge.status === "BLOCKED" ? "Reopen" : "Block"}
                </button>
              </div>
            </div>
          ))}
        </div>

        {snapshot.deliveries.length > 0 && (
          <div>
            <h3 className="mb-1 font-mono text-[11px] uppercase text-slate-400">Highlight Route</h3>
            <select
              value={selectedDeliveryId || ""}
              onChange={(e) => setSelectedDeliveryId(e.target.value || null)}
              className="w-full rounded border border-[#1F2937] bg-[#0A0F1A] px-2 py-1.5 text-xs text-slate-200"
            >
              <option value="">None</option>
              {snapshot.deliveries.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.id} → {d.camp_id} ({d.status})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>
    </div>
  );
}
