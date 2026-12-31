"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  BrainCircuit,
  CheckSquare,
  FlaskConical,
  LayoutDashboard,
  Radar,
  RefreshCcw,
  ShoppingBag,
  TrendingUp,
  Users,
  ArrowLeftRight,
} from "lucide-react";
import { api, Me } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/dashboard", label: "My Dashboard", icon: LayoutDashboard },
  { href: "/reorders", label: "Reorder Intelligence", icon: RefreshCcw },
  { href: "/frequency", label: "Purchase Frequency", icon: TrendingUp },
  { href: "/recommendations", label: "Recommendations", icon: ShoppingBag },
  { href: "/signals", label: "Signal Intelligence", icon: Radar },
  { href: "/customers", label: "Customer Portfolio", icon: Users },
  { href: "/actions", label: "My Action Center", icon: CheckSquare },
  { href: "/models", label: "Model Insights", icon: BrainCircuit },
  { href: "/benchmark", label: "Benchmark Lab (GBP)", icon: FlaskConical },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [me, setMe] = useState<Me | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getMe()
      .then(setMe)
      .catch(() => {
        setError("session");
        router.replace("/");
      });
  }, [router]);

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 md:flex-row">
      <aside className="w-full shrink-0 bg-navy-900 text-slate-100 md:sticky md:top-0 md:h-screen md:w-64 md:flex md:flex-col">
        <div className="flex items-center gap-3 border-b border-navy-800 px-5 py-4">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-teal-600 text-white shadow-sm">
            <Activity className="h-6 w-6" aria-hidden="true" />
          </div>
          <div>
            <div className="text-base font-bold tracking-tight text-white">SalesPulse</div>
            <div className="text-[11px] font-medium text-teal-100/80">Life Sciences Intelligence</div>
          </div>
        </div>

        <nav className="flex flex-wrap gap-1 px-3 py-3 md:flex-1 md:flex-col">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm font-medium transition ${
                  active
                    ? "bg-navy-800 text-teal-100 ring-1 ring-inset ring-teal-600/40"
                    : "text-slate-300 hover:bg-navy-800/70 hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{item.label}</span>
              </Link>
            );
          })}
          <div className="mt-auto hidden pt-4 md:block">
            <div className="rounded-lg bg-navy-950/70 p-3 text-xs text-slate-300">
              <div className="flex items-center gap-1.5 font-medium text-teal-100">
                <BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />
                Synthetic Demo (USD)
              </div>
              <p className="mt-1 leading-relaxed text-slate-400">
                Independent fictional data. Actions simulate in your isolated session only.
              </p>
            </div>
          </div>
        </nav>

        <div className="border-t border-navy-800 px-4 py-3">
          {me ? (
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="truncate text-sm font-medium text-white">{me.rep_name}</div>
                <div className="truncate text-xs text-slate-300">{me.specialization}</div>
              </div>
              <Link
                href="/"
                title="Switch Representative"
                className="rounded-md p-1.5 text-slate-300 hover:bg-navy-800 hover:text-white"
              >
                <ArrowLeftRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          ) : (
            <div className="text-xs text-slate-400">
              {error ? "Redirecting to persona selector…" : "Loading workspace…"}
            </div>
          )}
        </div>
      </aside>

      <main className="min-w-0 flex-1 p-4 md:p-8">
        <div className="mx-auto max-w-7xl">{children}</div>
      </main>
    </div>
  );
}
