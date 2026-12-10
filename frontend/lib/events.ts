"use client";

import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { API_BASE, api } from "./api";
import type { Snapshot } from "./types";

export function useReliefGridData() {
  const queryClient = useQueryClient();
  const [sseConnected, setSseConnected] = useState(false);

  const query = useQuery<Snapshot>({
    queryKey: ["snapshot"],
    queryFn: api.getSnapshot,
    refetchInterval: sseConnected ? false : 4000,
    retry: 2,
  });

  useEffect(() => {
    const es = new EventSource(`${API_BASE}/api/events`);

    const refresh = () => {
      queryClient.invalidateQueries({ queryKey: ["snapshot"] });
    };

    es.addEventListener("connected", () => {
      setSseConnected(true);
      refresh();
    });
    es.addEventListener("sim_tick", refresh);
    es.addEventListener("agent_run", refresh);
    es.addEventListener("road_updated", refresh);
    es.addEventListener("order_updated", refresh);
    es.addEventListener("alert_updated", refresh);
    es.addEventListener("inventory_updated", refresh);
    es.addEventListener("replenishment_created", refresh);
    es.addEventListener("vehicle_updated", refresh);
    es.addEventListener("sim_status", refresh);
    es.addEventListener("sim_reset", refresh);

    es.onerror = () => {
      setSseConnected(false);
    };

    return () => {
      es.close();
    };
  }, [queryClient]);

  return {
    snapshot: query.data,
    isLoading: query.isLoading,
    isError: query.isError,
    error: query.error,
    sseConnected,
    refetch: query.refetch,
  };
}
