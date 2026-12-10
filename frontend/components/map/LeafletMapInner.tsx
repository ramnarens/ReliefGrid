"use client";

import React, { useEffect, useState } from "react";
import {
  CircleMarker,
  MapContainer,
  Polygon,
  Polyline,
  Popup,
  TileLayer,
  useMap,
} from "react-leaflet";
import "leaflet/dist/leaflet.css";
import type { LatLngBoundsExpression } from "leaflet";
import { Maximize2 } from "lucide-react";
import type { Camp, Delivery, FloodZone, RoadEdge, Snapshot, Supplier, Vehicle, Warehouse } from "@/lib/types";
import { SourceBadge, StatusBadge } from "@/components/ui/Badges";

export interface MapSelection {
  kind: "camp" | "warehouse" | "supplier" | "vehicle" | "road" | "delivery";
  id: string;
}

function FitOperationButton({ camps, warehouses }: { camps: Camp[]; warehouses: Warehouse[] }) {
  const map = useMap();
  const handleFit = () => {
    const pts: [number, number][] = [
      ...camps.map((c) => [c.lat, c.lng] as [number, number]),
      ...warehouses.map((w) => [w.lat, w.lng] as [number, number]),
    ];
    if (pts.length > 0) {
      map.fitBounds(pts as LatLngBoundsExpression, { padding: [30, 30] });
    }
  };
  return (
    <button
      type="button"
      onClick={handleFit}
      className="absolute right-3 top-3 z-[400] inline-flex items-center gap-1 rounded border border-[#1F2937] bg-[#111827]/95 px-2.5 py-1.5 text-xs font-medium text-slate-200 shadow hover:border-[#38BDF8]"
    >
      <Maximize2 className="h-3.5 w-3.5 text-[#38BDF8]" />
      Fit to active operation
    </button>
  );
}

function FocusTarget({ lat, lng }: { lat?: number; lng?: number }) {
  const map = useMap();
  useEffect(() => {
    if (lat !== undefined && lng !== undefined) {
      map.panTo([lat, lng], { animate: true });
    }
  }, [lat, lng, map]);
  return null;
}

export default function LeafletMapInner({
  snapshot,
  selectedDeliveryId,
  focusCoords,
  onSelect,
  layers,
}: {
  snapshot: Snapshot;
  selectedDeliveryId?: string | null;
  focusCoords?: { lat: number; lng: number } | null;
  onSelect?: (sel: MapSelection) => void;
  layers: {
    floods: boolean;
    roads: boolean;
    routes: boolean;
    camps: boolean;
    warehouses: boolean;
    suppliers: boolean;
    vehicles: boolean;
  };
}) {
  const [tileError, setTileError] = useState(false);

  const selectedDelivery = snapshot.deliveries.find((d) => d.id === selectedDeliveryId);

  return (
    <div className="relative h-full w-full overflow-hidden rounded-lg border border-[#1F2937] bg-[#0A0F1A]">
      <style jsx global>{`
        .reliefgrid-tiles {
          filter: brightness(0.55) invert(1) contrast(1.1) hue-rotate(200deg) saturate(0.35);
        }
        .leaflet-container {
          background: #0a0f1a !important;
          font-family: inherit;
        }
        .leaflet-popup-content-wrapper,
        .leaflet-popup-tip {
          background: #111827 !important;
          color: #e5e7eb !important;
          border: 1px solid #1f2937;
        }
      `}</style>

      <MapContainer
        center={[snapshot.scenario.center_lat || 26.158, snapshot.scenario.center_lng || 91.742]}
        zoom={12}
        className="h-full w-full"
        zoomControl={true}
      >
        {!tileError && (
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            className="reliefgrid-tiles"
            eventHandlers={{
              tileerror: () => setTileError(true),
            }}
          />
        )}

        <FitOperationButton camps={snapshot.camps} warehouses={snapshot.warehouses} />
        {focusCoords && <FocusTarget lat={focusCoords.lat} lng={focusCoords.lng} />}

        {/* Flood Zones */}
        {layers.floods &&
          snapshot.flood_zones
            .filter((fz) => fz.active)
            .map((fz: FloodZone) => {
              const coords = (fz.geojson?.coordinates?.[0] || []) as [number, number][];
              const color =
                fz.severity >= 4 ? "#EF4444" : fz.severity === 3 ? "#F97316" : "#FACC15";
              return (
                <Polygon
                  key={fz.id}
                  positions={coords}
                  pathOptions={{
                    color,
                    fillColor: color,
                    fillOpacity: 0.22,
                    weight: 1.5,
                    dashArray: "4 4",
                  }}
                >
                  <Popup>
                    <div className="space-y-1 text-xs">
                      <div className="font-semibold">{fz.name}</div>
                      <div>Severity: {fz.severity}/4 • Stage {fz.stage}</div>
                      <SourceBadge source={fz.source} />
                    </div>
                  </Popup>
                </Polygon>
              );
            })}

        {/* Road & Water Network */}
        {layers.roads &&
          snapshot.road_edges.map((edge: RoadEdge) => {
            let color = "#334155";
            let dashArray: string | undefined = undefined;
            let weight = 2;

            if (edge.mode === "WATER") {
              color = "#0EA5E9";
              dashArray = "3 6";
              weight = 2.5;
            } else if (edge.status === "BLOCKED") {
              color = "#EF4444";
              dashArray = "6 6";
              weight = 3;
            } else if (edge.status === "RISKY") {
              color = "#FACC15";
              weight = 2.5;
            }

            return (
              <Polyline
                key={edge.id}
                positions={edge.geometry}
                pathOptions={{ color, weight, dashArray, opacity: 0.85 }}
                eventHandlers={{
                  click: () => onSelect?.({ kind: "road", id: edge.id }),
                }}
              >
                <Popup>
                  <div className="space-y-1 text-xs">
                    <div className="font-semibold">{edge.name}</div>
                    <div className="flex items-center gap-1.5">
                      <StatusBadge status={edge.status} />
                      <SourceBadge source={edge.source} />
                    </div>
                    <div>
                      {edge.distance_km} km • {edge.mode} • Depth {edge.water_depth_m}m
                    </div>
                    {edge.reason && <div className="text-slate-300">{edge.reason}</div>}
                  </div>
                </Popup>
              </Polyline>
            );
          })}

        {/* Active Delivery Routes & Alternative Routes */}
        {layers.routes &&
          snapshot.deliveries
            .filter((d: Delivery) => ["LOADING", "EN_ROUTE", "REROUTING", "RESERVED"].includes(d.status))
            .map((d: Delivery) => {
              const isSelected = d.id === selectedDeliveryId;
              return (
                <React.Fragment key={d.id}>
                  {d.route_geometry.length > 1 && (
                    <Polyline
                      positions={d.route_geometry}
                      pathOptions={{
                        color: "#22C55E",
                        weight: isSelected ? 5 : 3.5,
                        opacity: isSelected ? 1 : 0.8,
                      }}
                      eventHandlers={{
                        click: () => onSelect?.({ kind: "delivery", id: d.id }),
                      }}
                    />
                  )}
                  {isSelected && d.alternative_route?.geometry && d.alternative_route.geometry.length > 1 && (
                    <Polyline
                      positions={d.alternative_route.geometry}
                      pathOptions={{
                        color: "#38BDF8",
                        weight: 3,
                        dashArray: "6 6",
                        opacity: 0.85,
                      }}
                    />
                  )}
                </React.Fragment>
              );
            })}

        {/* Suppliers */}
        {layers.suppliers &&
          snapshot.suppliers.map((s: Supplier) => (
            <CircleMarker
              key={s.id}
              center={[s.lat, s.lng]}
              radius={6}
              pathOptions={{ color: "#A855F7", fillColor: "#A855F7", fillOpacity: 0.85, weight: 2 }}
              eventHandlers={{ click: () => onSelect?.({ kind: "supplier", id: s.id }) }}
            >
              <Popup>
                <div className="text-xs">
                  <div className="font-semibold">{s.name}</div>
                  <div>Supplier • Lead {s.lead_time_min}m • Rel {Math.round(s.reliability * 100)}%</div>
                </div>
              </Popup>
            </CircleMarker>
          ))}

        {/* Warehouses */}
        {layers.warehouses &&
          snapshot.warehouses.map((w: Warehouse) => (
            <CircleMarker
              key={w.id}
              center={[w.lat, w.lng]}
              radius={8}
              pathOptions={{ color: "#38BDF8", fillColor: "#0284C7", fillOpacity: 0.9, weight: 2 }}
              eventHandlers={{ click: () => onSelect?.({ kind: "warehouse", id: w.id }) }}
            >
              <Popup>
                <div className="text-xs">
                  <div className="font-semibold">{w.name}</div>
                  <div>
                    Depot {w.has_jetty ? "• Boat Jetty" : ""} • {w.used_m3}/{w.capacity_m3} m³
                  </div>
                </div>
              </Popup>
            </CircleMarker>
          ))}

        {/* Relief Camps */}
        {layers.camps &&
          snapshot.camps.map((c: Camp) => {
            const isDest = selectedDelivery?.camp_id === c.id;
            const fill =
              c.severity >= 4 ? "#EF4444" : c.severity === 3 ? "#F97316" : "#FACC15";
            return (
              <CircleMarker
                key={c.id}
                center={[c.lat, c.lng]}
                radius={isDest ? 11 : 8}
                pathOptions={{
                  color: isDest ? "#FFFFFF" : fill,
                  fillColor: fill,
                  fillOpacity: 0.9,
                  weight: isDest ? 3 : 2,
                }}
                eventHandlers={{ click: () => onSelect?.({ kind: "camp", id: c.id }) }}
              >
                <Popup>
                  <div className="space-y-1 text-xs">
                    <div className="font-semibold">{c.name}</div>
                    <div>
                      Pop: {c.population.toLocaleString()} • Med: {c.medical_cases} • Sev: {c.severity}/4
                    </div>
                    {c.needs_alternative_access && (
                      <StatusBadge status="NEEDS_ALTERNATIVE_ACCESS" />
                    )}
                  </div>
                </Popup>
              </CircleMarker>
            );
          })}

        {/* Vehicles (Trucks & Boats) */}
        {layers.vehicles &&
          snapshot.vehicles.map((v: Vehicle) => {
            const isBoat = v.mode === "WATER";
            const active = ["EN_ROUTE", "LOADING", "RETURNING"].includes(v.status);
            const color =
              v.status === "BROKEN_DOWN"
                ? "#EF4444"
                : isBoat
                  ? "#06B6D4"
                  : active
                    ? "#22C55E"
                    : "#94A3B8";
            return (
              <CircleMarker
                key={v.id}
                center={[v.lat, v.lng]}
                radius={active ? 7 : 5}
                pathOptions={{ color: "#0A0F1A", fillColor: color, fillOpacity: 1, weight: 2 }}
                eventHandlers={{ click: () => onSelect?.({ kind: "vehicle", id: v.id }) }}
              >
                <Popup>
                  <div className="space-y-1 text-xs">
                    <div className="font-semibold">
                      {isBoat ? "🚤 " : "🚛 "}
                      {v.name}
                    </div>
                    <StatusBadge status={v.status} />
                    <div>
                      {v.vehicle_type} • {v.capacity_kg} kg / {v.capacity_m3} m³
                    </div>
                  </div>
                </Popup>
              </CircleMarker>
            );
          })}
      </MapContainer>

      {tileError && (
        <div className="pointer-events-none absolute bottom-2 left-2 z-[400] rounded bg-[#111827]/90 px-2 py-1 font-mono text-[10px] text-slate-400">
          Offline dark grid (OSM tiles unavailable; overlays active)
        </div>
      )}
    </div>
  );
}
