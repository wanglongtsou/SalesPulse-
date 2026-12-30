"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, Clock, PauseCircle, RefreshCw, Sparkles } from "lucide-react";

const STATUS_STYLES: Record<string, { bg: string; text: string; ring: string; Icon: React.ElementType }> = {
  "Contact Now": { bg: "bg-rose-50", text: "text-rose-800", ring: "ring-rose-200", Icon: AlertTriangle },
  "Contact Soon": { bg: "bg-amber-50", text: "text-amber-800", ring: "ring-amber-200", Icon: Clock },
  "Upcoming": { bg: "bg-sky-50", text: "text-sky-800", ring: "ring-sky-200", Icon: Sparkles },
  "Re-engage": { bg: "bg-violet-50", text: "text-violet-800", ring: "ring-violet-200", Icon: RefreshCw },
  "On Track": { bg: "bg-emerald-50", text: "text-emerald-800", ring: "ring-emerald-200", Icon: CheckCircle2 },
  "Nurture": { bg: "bg-slate-100", text: "text-slate-700", ring: "ring-slate-200", Icon: PauseCircle },
};

const TIER_STYLES: Record<string, string> = {
  Critical: "bg-rose-50 text-rose-800 ring-rose-200",
  High: "bg-amber-50 text-amber-800 ring-amber-200",
  Medium: "bg-sky-50 text-sky-800 ring-sky-200",
  Low: "bg-slate-100 text-slate-700 ring-slate-200",
};

export function ContactStatusBadge({ status }: { status: string }) {
  const cfg = STATUS_STYLES[status] ?? STATUS_STYLES["Nurture"];
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${cfg.bg} ${cfg.text} ${cfg.ring}`}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{status}</span>
    </span>
  );
}

export function PriorityTierBadge({ tier, score }: { tier: string; score?: number }) {
  const style = TIER_STYLES[tier] ?? TIER_STYLES.Low;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${style}`}
    >
      <span>{tier}</span>
      {score !== undefined && <span className="opacity-75">· {score.toFixed(0)}</span>}
    </span>
  );
}
