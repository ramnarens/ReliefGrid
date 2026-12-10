"use client";

import React, { useState } from "react";
import dynamic from "next/dynamic";
import { useQueryClient } from "@tanstack/react-query";
import { Layers, X } from "lucide-react";
import { api } from "@/lib/api";
import type { Snapshot } from "@/lib/types";
import type { MapSelection } from "./LeafletMapInner";
import { SourceBadge, StatusBadge } from "@/components/ui/Badges";

const LeafletMapInner = dynamic(() => import("./LeafletMapInner"), {
  ssr: false,
  loading: () => (
    <div className="flex h-full w-full items-center justify-center rounded-lg border border-[#1F2937] bg-[#0A0F1A] text-xs text-slate-400">
      Loading Guwahati operational map...
    </div>
  ),
});

export function OperationsMap({
  snapshot,
  selectedDeliveryId,
  focusCoords,
  heightClass = "h-[430px]",
}: {
  snapshot: Snapshot;
  selectedDeliveryId?: string | null;
  focusCoords?: { lat: number; lng: number } | null;
  heightClass?: string;
}) {
  const queryClient = useQueryClient();
  const [selection, setSelection] = useState<MapSelection | null>(null);
  const [busy, setBusy] = useState(false);
  const [layers, setLayers] = useState({
    floods: true,
    roads: true,
    routes: true,
    camps: true,
    warehouses: true,
    suppliers: true,
    vehicles: true,
  });

  const toggleLayer = (key: keyof typeof layers) =>
    setLayers((prev) => ({ ...prev, [key]: !prev[key] }));

  const handleRoadToggle = async (edgeId: string, currentStatus: string) => {
    setBusy(true);
    try {
      if (currentStatus === "BLOCKED") {
        await api.reopenRoad(edgeId);
      } else {
        await api.blockRoad(edgeId, "Operator reported blockage on map", 1.4);
      }
      await queryClient.invalidateQueries({ queryKey: ["snapshot"] });
    } finally {
      setBusy(false);
    }
  };

  const selectedRoad =
    selection?.kind === "road"
      ? snapshot.road_edges.find((e) => e.id === selection.id)
      : null;
  const selectedCamp =
    selection?.kind === "camp"
      ? snapshot.camps.find((c) => c.id === selection.id)
      : null;
  const selectedVehicle =
    selection?.kind === "vehicle"
      ? snapshot.vehicles.find((v) => v.id === selection.id)
      : null;

  return (
    <div className="flex flex-col gap-2">
      {/* Layer Toggles & Legend */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#1F2937] bg-[#111827] px-2.5 py-1.5 text-[11px]">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1 font-mono text-slate-400">
            <Layers className="h-3.5 w-3.5" />
            LAYERS:
          </span>
          {(
            [
              ["floods", "Floods"],
              ["roads", "Roads"],
              ["routes", "Active Routes"],
              ["camps", "Camps"],
              ["warehouses", "Depots"],
              ["vehicles", "Vehicles"],
            ] as const
          ).map(([k, label]) => (
            <button
              key={k}
              type="button"
              onClick={() => toggleLayer(k)}
              className={`rounded px-1.5 py-0.5 font-medium transition ${
                layers[k]
                  ? "bg-sky-500/20 text-[#38BDF8] ring-1 ring-sky-500/40"
                  : "bg-[#0A0F1A] text-slate-500"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-3 font-mono text-[10px] text-slate-400">
          <span className="flex items-center gap-1">
            <span className="inline-block h-0.5 w-3 border-t-2 border-dashed border-red-500" /> Blocked
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block h-0.5 w-3 bg-yellow-400" /> Risky
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block h-0.5 w-3 bg-emerald-500" /> Safe Route
          </span>
          <span className="flex items-center gap-1">
            <span className="inline-block h-0.5 w-3 border-t-2 border-dashed border-sky-400" /> Alt
          </span>
          <span>Schematic simulated road network</span>
        </div>
      </div>

      {/* Map Container */}
      <div className={`relative w-full ${heightClass}`}>
        <LeafletMapInner
          snapshot={snapshot}
          selectedDeliveryId={selectedDeliveryId}
          focusCoords={focusCoords}
          onSelect={setSelection}
          layers={layers}
        />

        {/* Compact Detail Drawer */}
        {selection && (selectedRoad || selectedCamp || selectedVehicle) && (
          <div className="absolute bottom-3 left-3 z-[400] w-72 rounded-lg border border-[#1F2937] bg-[#111827]/95 p-3 text-xs shadow-xl backdrop-blur">
            <div className="flex items-start justify-between gap-2">
              <div className="font-semibold text-white">
                {selectedRoad?.name || selectedCamp?.name || selectedVehicle?.name}
              </div>
              <button
                type="button"
                onClick={() => setSelection(null)}
                aria-label="Close detail"
                className="text-slate-400 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {selectedRoad && (
              <div className="mt-2 space-y-2">
                <div className="flex items-center gap-1.5">
                  <StatusBadge status={selectedRoad.status} />
                  <SourceBadge source={selectedRoad.source} />
                </div>
                <div className="text-slate-300">
                  {selectedRoad.distance_km} km • {selectedRoad.mode} • Water{" "}
                  {selectedRoad.water_depth_m}m
                </div>
                {selectedRoad.reason && (
                  <div className="text-[11px] text-slate-400">{selectedRoad.reason}</div>
                )}
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => handleRoadToggle(selectedRoad.id, selectedRoad.status)}
                  className={`w-full rounded px-2.5 py-1.5 text-xs font-semibold ${
                    selectedRoad.status === "BLOCKED"
                      ? "bg-emerald-600 text-white hover:bg-emerald-500"
                      : "bg-red-600 text-white hover:bg-red-500"
                  }`}
                >
                  {selectedRoad.status === "BLOCKED" ? "Reopen Road" : "Report Road Blocked"}
                </button>
              </div>
            )}

            {selectedCamp && (
              <div className="mt-2 space-y-1 text-slate-300">
                <div>Population: {selectedCamp.population.toLocaleString()}</div>
                <div>
                  Medical Cases: {selectedCamp.medical_cases} • Vulnerable:{" "}
                  {selectedCamp.vulnerable_count}
                </div>
                <div>Severity: {selectedCamp.severity}/4</div>
              </div>
            )}

            {selectedVehicle && (
              <div className="mt-2 space-y-1 text-slate-300">
                <StatusBadge status={selectedVehicle.status} />
                <div>
                  {selectedVehicle.vehicle_type} ({selectedVehicle.mode})
                </div>
                <div>
                  Cap: {selectedVehicle.capacity_kg} kg / {selectedVehicle.capacity_m3} m³
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
