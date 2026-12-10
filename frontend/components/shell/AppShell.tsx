"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Bot,
  FileText,
  LayoutDashboard,
  Map as MapIcon,
  Package,
  Pause,
  Play,
  RotateCcw,
  SkipForward,
  Truck,
  Wifi,
  WifiOff,
} from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { useReliefGridData } from "@/lib/events";
import { StatusBadge } from "@/components/ui/Badges";

const NAV_ITEMS = [
  { href: "/", label: "Command", icon: LayoutDashboard },
  { href: "/map", label: "Live Map", icon: MapIcon },
  { href: "/resources", label: "Resources", icon: Package },
  { href: "/allocation", label: "Allocation", icon: BarChart3 },
  { href: "/logistics", label: "Logistics", icon: Truck },
  { href: "/agents", label: "AI Agents", icon: Bot },
  { href: "/alerts", label: "Alerts", icon: Bell },
  { href: "/summary", label: "Summary", icon: FileText },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const queryClient = useQueryClient();
  const { snapshot, sseConnected, isError } = useReliefGridData();
  const [busy, setBusy] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);

  const sim = snapshot?.sim_state;
  const activeAlerts = snapshot?.alerts.filter((a) => a.status === "ACTIVE").length ?? 0;

  const runAction = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await fn();
      await queryClient.invalidateQueries({ queryKey: ["snapshot"] });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-[#0A0F1A] text-[#E5E7EB]">
      {/* Persistent Simulation Banner */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-500/30 bg-amber-950/40 px-3 py-1 text-[11px] font-medium text-amber-200">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
          <span className="font-mono font-semibold uppercase tracking-wider">
            SIMULATION: not for real emergency use
          </span>
          <span className="hidden text-amber-300/80 sm:inline">
            • Fictional demo data • No verified external road feed connected
          </span>
        </div>
        <div className="flex items-center gap-2 font-mono text-[11px]">
          {sseConnected ? (
            <span className="inline-flex items-center gap-1 text-emerald-400">
              <Wifi className="h-3 w-3" /> SSE LIVE
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 text-orange-400">
              <WifiOff className="h-3 w-3" /> {isError ? "BACKEND OFFLINE" : "POLLING"}
            </span>
          )}
        </div>
      </div>

      {/* Top Operations Bar */}
      <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-2 border-b border-[#1F2937] bg-[#111827]/95 px-3 py-2 backdrop-blur">
        <div className="flex items-center gap-3">
          <Link href="/" className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-sky-500/20 text-[#38BDF8] ring-1 ring-sky-500/40">
              <Activity className="h-4 w-4" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-white">ReliefGrid</div>
              <div className="text-[11px] text-slate-400">
                {snapshot?.scenario.name || "Brahmaputra Flood Response"}
              </div>
            </div>
          </Link>

          <div className="hidden items-center gap-2 border-l border-[#1F2937] pl-3 md:flex">
            <span className="font-mono text-xs text-slate-400">CLOCK</span>
            <span className="rounded bg-[#0A0F1A] px-2 py-0.5 font-mono text-sm font-semibold tabular-nums text-[#38BDF8] ring-1 ring-[#1F2937]">
              T+{Math.round(sim?.clock_min ?? 0)}m
            </span>
            {sim && <StatusBadge status={sim.status} />}
          </div>
        </div>

        {/* Simulation Controls */}
        <div className="flex flex-wrap items-center gap-1.5">
          {sim?.status !== "RUNNING" ? (
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                runAction(() => (sim?.status === "PAUSED" ? api.resumeSim() : api.startSim()))
              }
              className="inline-flex items-center gap-1.5 rounded bg-[#38BDF8] px-2.5 py-1.5 text-xs font-semibold text-slate-950 transition hover:bg-sky-300 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {sim?.status === "PAUSED" ? "Resume" : "Run Flood Simulation"}
            </button>
          ) : (
            <button
              type="button"
              disabled={busy}
              onClick={() => runAction(() => api.pauseSim())}
              className="inline-flex items-center gap-1.5 rounded border border-amber-500/40 bg-amber-950/60 px-2.5 py-1.5 text-xs font-semibold text-amber-200 hover:bg-amber-900/60 disabled:opacity-50"
            >
              <Pause className="h-3.5 w-3.5" />
              Pause
            </button>
          )}

          <button
            type="button"
            disabled={busy || sim?.status === "RUNNING"}
            onClick={() => runAction(() => api.stepSim())}
            title="Advance 2 simulated minutes"
            className="inline-flex items-center gap-1 rounded border border-[#1F2937] bg-[#0A0F1A] px-2 py-1.5 text-xs text-slate-200 hover:border-slate-600 disabled:opacity-40"
          >
            <SkipForward className="h-3.5 w-3.5" />
            Step
          </button>

          <select
            aria-label="Simulation speed"
            value={sim?.speed ?? 1}
            onChange={(e) => runAction(() => api.setSpeed(Number(e.target.value)))}
            className="rounded border border-[#1F2937] bg-[#0A0F1A] px-2 py-1.5 font-mono text-xs text-slate-200"
          >
            <option value={0.5}>0.5x</option>
            <option value={1}>1x</option>
            <option value={2}>2x</option>
            <option value={4}>4x</option>
          </select>

          <button
            type="button"
            disabled={busy}
            onClick={() =>
              runAction(() =>
                api.setAutonomy(sim?.autonomy_mode === "APPROVAL" ? "AUTONOMOUS" : "APPROVAL")
              )
            }
            className={`rounded border px-2 py-1.5 font-mono text-[11px] font-medium ${
              sim?.autonomy_mode === "APPROVAL"
                ? "border-yellow-500/40 bg-yellow-950/50 text-yellow-200"
                : "border-emerald-500/40 bg-emerald-950/40 text-emerald-300"
            }`}
            title="Toggle Autonomous vs Human Approval mode"
          >
            {sim?.autonomy_mode === "APPROVAL" ? "APPROVAL MODE" : "AUTONOMOUS"}
          </button>

          {!confirmReset ? (
            <button
              type="button"
              disabled={busy}
              onClick={() => setConfirmReset(true)}
              className="inline-flex items-center gap-1 rounded border border-[#1F2937] bg-[#0A0F1A] px-2 py-1.5 text-xs text-slate-300 hover:border-red-500/50 hover:text-red-300"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </button>
          ) : (
            <div className="flex items-center gap-1 rounded border border-red-500/50 bg-red-950/60 px-2 py-1">
              <span className="text-[11px] text-red-200">Reset all?</span>
              <button
                type="button"
                onClick={() => {
                  setConfirmReset(false);
                  runAction(() => api.resetSim());
                }}
                className="rounded bg-red-600 px-1.5 py-0.5 text-[11px] font-semibold text-white"
              >
                Confirm
              </button>
              <button
                type="button"
                onClick={() => setConfirmReset(false)}
                className="px-1 text-[11px] text-slate-300"
              >
                Cancel
              </button>
            </div>
          )}

          <Link
            href="/alerts"
            className="relative inline-flex items-center justify-center rounded border border-[#1F2937] bg-[#0A0F1A] p-1.5 text-slate-300 hover:border-slate-600"
            aria-label="Alerts"
          >
            <Bell className="h-4 w-4" />
            {activeAlerts > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#EF4444] px-1 font-mono text-[10px] font-bold text-white">
                {activeAlerts}
              </span>
            )}
          </Link>
        </div>
      </header>

      {/* Main Layout: Sidebar + Content */}
      <div className="flex flex-1">
        <aside className="hidden w-48 shrink-0 border-r border-[#1F2937] bg-[#111827]/70 p-2 md:block">
          <nav className="flex flex-col gap-1" aria-label="Main navigation">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center gap-2.5 rounded-md px-2.5 py-2 text-xs font-medium transition ${
                    active
                      ? "bg-sky-500/15 text-[#38BDF8] ring-1 ring-sky-500/30"
                      : "text-slate-300 hover:bg-slate-800/60 hover:text-white"
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                  {item.href === "/alerts" && activeAlerts > 0 && (
                    <span className="ml-auto rounded-full bg-red-500/20 px-1.5 py-0.5 font-mono text-[10px] text-red-300">
                      {activeAlerts}
                    </span>
                  )}
                </Link>
              );
            })}
          </nav>

          {snapshot?.weather && (
            <div className="mt-4 rounded-md border border-[#1F2937] bg-[#0A0F1A] p-2.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[10px] uppercase text-slate-400">Weather</span>
                <StatusBadge status={snapshot.weather.risk_level} />
              </div>
              <div className="mt-2 space-y-1 font-mono text-[11px] tabular-nums">
                <div className="flex justify-between">
                  <span className="text-slate-400">Rain</span>
                  <span>{snapshot.weather.rainfall_mm_hr.toFixed(1)} mm/h</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">River</span>
                  <span>{snapshot.weather.river_level_m.toFixed(2)} m</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Wind</span>
                  <span>{snapshot.weather.wind_kmh.toFixed(0)} km/h</span>
                </div>
              </div>
            </div>
          )}
        </aside>

        <main className="flex-1 overflow-x-hidden p-3 pb-20 md:p-4 md:pb-4">{children}</main>
      </div>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Mobile navigation"
        className="fixed bottom-0 left-0 right-0 z-30 flex items-center justify-around border-t border-[#1F2937] bg-[#111827] py-1.5 md:hidden"
      >
        {NAV_ITEMS.slice(0, 5).map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex flex-col items-center gap-0.5 px-2 py-1 text-[10px] ${
                active ? "text-[#38BDF8]" : "text-slate-400"
              }`}
            >
              <Icon className="h-4 w-4" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
