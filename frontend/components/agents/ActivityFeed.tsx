"use client";

import React, { useMemo, useState } from "react";
import {
  Bot,
  ChevronDown,
  ChevronRight,
  CloudRain,
  Navigation,
  Package,
  ShieldCheck,
  Truck,
} from "lucide-react";
import type { AgentMessage, AgentRun } from "@/lib/types";
import { NarrativeBadge, SourceBadge, StatusBadge } from "@/components/ui/Badges";

const AGENT_ICONS: Record<string, React.ReactNode> = {
  "Weather Monitoring": <CloudRain className="h-3.5 w-3.5 text-sky-400" />,
  "Supply Chain": <Package className="h-3.5 w-3.5 text-amber-400" />,
  "Route Optimisation": <Navigation className="h-3.5 w-3.5 text-emerald-400" />,
  "Resource Allocation": <Bot className="h-3.5 w-3.5 text-purple-400" />,
  "Vehicle Tracking": <Truck className="h-3.5 w-3.5 text-cyan-400" />,
  Coordination: <ShieldCheck className="h-3.5 w-3.5 text-rose-400" />,
};

export function ActivityFeed({
  messages,
  runs,
  onSelectMessage,
  compact = false,
}: {
  messages: AgentMessage[];
  runs: AgentRun[];
  onSelectMessage?: (msg: AgentMessage) => void;
  compact?: boolean;
}) {
  const [agentFilter, setAgentFilter] = useState<string>("ALL");
  const [runFilter, setRunFilter] = useState<string>("ALL");
  const [expandedId, setExpandedId] = useState<number | null>(null);

  const filtered = useMemo(() => {
    return [...messages]
      .reverse()
      .filter((m) => (agentFilter === "ALL" ? true : m.from_agent === agentFilter))
      .filter((m) => (runFilter === "ALL" ? true : m.run_id === runFilter));
  }, [messages, agentFilter, runFilter]);

  const agents = Array.from(new Set(messages.map((m) => m.from_agent)));

  return (
    <div className="flex h-full flex-col rounded-lg border border-[#1F2937] bg-[#111827]">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1F2937] px-3 py-2">
        <div className="flex items-center gap-2">
          <Bot className="h-4 w-4 text-[#38BDF8]" />
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
            AI Agent Activity Feed
          </h2>
        </div>
        <div className="flex items-center gap-1.5">
          <select
            aria-label="Filter by agent"
            value={agentFilter}
            onChange={(e) => setAgentFilter(e.target.value)}
            className="rounded border border-[#1F2937] bg-[#0A0F1A] px-1.5 py-1 text-[11px] text-slate-300"
          >
            <option value="ALL">All Agents</option>
            {agents.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by run"
            value={runFilter}
            onChange={(e) => setRunFilter(e.target.value)}
            className="rounded border border-[#1F2937] bg-[#0A0F1A] px-1.5 py-1 font-mono text-[11px] text-slate-300"
          >
            <option value="ALL">All Runs</option>
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.id} (T+{Math.round(r.started_sim_min)}m)
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className={`flex-1 space-y-2 overflow-y-auto p-2.5 ${compact ? "max-h-[420px]" : "max-h-[650px]"}`}>
        {filtered.length === 0 ? (
          <div className="py-8 text-center text-xs text-slate-400">
            No agent activity yet. Click <strong className="text-slate-200">Run Flood Simulation</strong> to start.
          </div>
        ) : (
          filtered.map((m) => {
            const isOpen = expandedId === m.id;
            return (
              <div
                key={m.id}
                onClick={() => onSelectMessage?.(m)}
                className="cursor-pointer rounded-md border border-[#1F2937] bg-[#0A0F1A]/80 p-2.5 transition hover:border-slate-600"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-100">
                    {AGENT_ICONS[m.from_agent] || <Bot className="h-3.5 w-3.5 text-sky-400" />}
                    <span>{m.from_agent}</span>
                    <span className="text-slate-500">→</span>
                    <span className="text-slate-300">{m.to_agent}</span>
                  </div>
                  <span className="font-mono text-[11px] tabular-nums text-slate-400">
                    T+{Math.round(m.sim_time_min)}m
                  </span>
                </div>

                <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{m.summary}</p>

                <div className="mt-2 flex flex-wrap items-center justify-between gap-1.5">
                  <div className="flex flex-wrap items-center gap-1">
                    <StatusBadge status={m.type} />
                    <SourceBadge source={m.data_source} />
                    <NarrativeBadge source={m.narrative_source} />
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      setExpandedId(isOpen ? null : m.id);
                    }}
                    className="inline-flex items-center gap-0.5 font-mono text-[11px] text-[#38BDF8] hover:underline"
                  >
                    {isOpen ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
                    Payload
                  </button>
                </div>

                {isOpen && (
                  <pre className="mt-2 max-h-48 overflow-auto rounded border border-[#1F2937] bg-[#111827] p-2 font-mono text-[10px] text-slate-300">
                    {JSON.stringify(m.payload, null, 2)}
                  </pre>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
