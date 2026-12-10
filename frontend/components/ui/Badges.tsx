import React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Radio,
  ShieldAlert,
  Sparkles,
  UserCheck,
} from "lucide-react";
import type { DataSource, NarrativeSource } from "@/lib/types";

export function StatusBadge({ status }: { status: string }) {
  const s = status.toUpperCase();
  let cls = "border-slate-700 bg-slate-800/80 text-slate-300";
  if (["CRITICAL", "BLOCKED", "FAILED", "BROKEN_DOWN"].includes(s)) {
    cls = "border-red-500/40 bg-red-950/60 text-red-300";
  } else if (["HIGH", "RISKY", "ON_HOLD", "REROUTING"].includes(s)) {
    cls = "border-orange-500/40 bg-orange-950/60 text-orange-300";
  } else if (["WARNING", "MODERATE", "LOADING", "PROPOSED", "PAUSED"].includes(s)) {
    cls = "border-yellow-500/40 bg-yellow-950/60 text-yellow-200";
  } else if (["OPEN", "DELIVERED", "COMPLETED", "SAFE", "LOW", "RESOLVED", "RUNNING"].includes(s)) {
    cls = "border-emerald-500/40 bg-emerald-950/60 text-emerald-300";
  } else if (["EN_ROUTE", "IN_TRANSIT", "APPROVED", "RESERVED", "ACTIVE"].includes(s)) {
    cls = "border-sky-500/40 bg-sky-950/60 text-sky-300";
  }

  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[11px] font-medium uppercase tracking-wide ${cls}`}
    >
      {["CRITICAL", "BLOCKED", "FAILED"].includes(s) && <ShieldAlert className="h-3 w-3" />}
      {["HIGH", "RISKY", "WARNING"].includes(s) && <AlertTriangle className="h-3 w-3" />}
      {["OPEN", "DELIVERED", "COMPLETED", "RESOLVED"].includes(s) && (
        <CheckCircle2 className="h-3 w-3" />
      )}
      {s}
    </span>
  );
}

export function SourceBadge({ source }: { source: DataSource }) {
  const map: Record<DataSource, { label: string; cls: string; icon: React.ReactNode }> = {
    SIMULATED: {
      label: "SIMULATED",
      cls: "border-slate-600/60 bg-slate-800/70 text-slate-300",
      icon: <Cpu className="h-2.5 w-2.5" />,
    },
    LIVE_API: {
      label: "LIVE API",
      cls: "border-sky-500/50 bg-sky-950/60 text-sky-300",
      icon: <Radio className="h-2.5 w-2.5" />,
    },
    OPERATOR_REPORTED: {
      label: "OPERATOR REPORTED",
      cls: "border-amber-500/50 bg-amber-950/60 text-amber-300",
      icon: <UserCheck className="h-2.5 w-2.5" />,
    },
    VERIFIED: {
      label: "VERIFIED",
      cls: "border-emerald-500/50 bg-emerald-950/60 text-emerald-300",
      icon: <CheckCircle2 className="h-2.5 w-2.5" />,
    },
  };
  const cfg = map[source] || map.SIMULATED;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[10px] font-medium ${cfg.cls}`}
    >
      {cfg.icon}
      {cfg.label}
    </span>
  );
}

export function NarrativeBadge({ source }: { source: NarrativeSource }) {
  const isGemini = source === "Gemini";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 font-mono text-[10px] ${
        isGemini
          ? "border-purple-500/40 bg-purple-950/60 text-purple-200"
          : "border-slate-700 bg-slate-800/70 text-slate-400"
      }`}
    >
      <Sparkles className="h-2.5 w-2.5" />
      {source}
    </span>
  );
}
