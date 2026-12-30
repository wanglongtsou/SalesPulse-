"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  Line,
  LineChart,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { ContactStatusBadge, PriorityTierBadge } from "@/components/StatusBadge";
import { api, fmtUSD } from "@/lib/api";

function KpiCard({ label, value, unit }: { label: string; value: string | number; unit: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <div className="text-xs font-medium text-slate-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold tracking-tight text-navy-900">{value}</div>
      <div className="mt-0.5 text-[11px] text-slate-400">{unit}</div>
    </div>
  );
}

export default function DashboardPage() {
  const [industry, setIndustry] = useState<string>("");
  const [data, setData] = useState<Record<string, any> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getDashboard(industry || undefined)
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, [industry]);

  const kpis = data?.kpis ?? {};
  const leaderboards = data?.leaderboards ?? {};

  return (
    <AppShell>
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-navy-900">My Dashboard</h1>
          <p className="text-sm text-slate-500">
            {data
              ? `${data.rep_name} (${data.rep_code}) · Reference date ${data.reference_date} · Synthetic USD`
              : "Loading representative portfolio…"}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor="industry-filter" className="text-xs font-medium text-slate-600">
            Industry
          </label>
          <select
            id="industry-filter"
            value={industry}
            onChange={(e) => setIndustry(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-800 shadow-sm focus:border-teal-600 focus:outline-none"
          >
            <option value="">All assigned industries</option>
            {(data?.industries ?? []).map((ind: { code: string; name: string; count: number }) => (
              <option key={ind.code} value={ind.code}>
                {ind.name} ({ind.count})
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-800">
          {error}
        </div>
      )}

      {data && (
        <>
          <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
            <KpiCard label="Assigned Customers" value={kpis.assigned_customers ?? 0} unit="accounts" />
            <KpiCard
              label="Active Customers (90d)"
              value={kpis.active_customers_90d ?? 0}
              unit="accounts with completed order"
            />
            <KpiCard label="Total Net Sales" value={fmtUSD(kpis.total_net_sales)} unit="USD (36 mo, completed)" />
            <KpiCard
              label="Recent Net Sales (90d)"
              value={fmtUSD(kpis.recent_net_sales_90d)}
              unit="USD (trailing 90 days)"
            />
            <KpiCard label="Avg Order Value" value={fmtUSD(kpis.average_order_value)} unit="USD / completed order" />
            <KpiCard label="Contact Now" value={kpis.contact_now_pairs ?? 0} unit="customer-product pairs" />
            <KpiCard label="Contact Soon" value={kpis.contact_soon_pairs ?? 0} unit="customer-product pairs" />
            <KpiCard label="Re-engage" value={kpis.reengage_pairs ?? 0} unit="dormant customer-product pairs" />
          </div>

          <div className="mb-6 grid gap-5 lg:grid-cols-2">
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-1 text-sm font-semibold text-navy-900">Net Sales Trend (Trailing 18 Months)</h2>
              <p className="mb-4 text-xs text-slate-500">Completed orders, USD</p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.revenue_trend ?? []}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v: number) => fmtUSD(v)} />
                    <Line type="monotone" dataKey="net_sales" stroke="#0891b2" strokeWidth={2.2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-1 text-sm font-semibold text-navy-900">Net Sales by Industry</h2>
              <p className="mb-4 text-xs text-slate-500">Assigned portfolio breakdown, USD</p>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={(data.industry_breakdown ?? []).slice(0, 6)} layout="vertical" margin={{ left: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" tickFormatter={(v) => `$${(v / 1000000).toFixed(1)}M`} tick={{ fontSize: 11 }} />
                    <YAxis type="category" dataKey="name" width={135} tick={{ fontSize: 11 }} />
                    <Tooltip formatter={(v: number) => fmtUSD(v)} />
                    <Bar dataKey="net_sales" fill="#392266" radius={[0, 4, 4, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-navy-900">Top 5 Immediate Attention</h2>
                <Link href="/actions" className="text-xs font-medium text-teal-700 hover:underline">
                  View all →
                </Link>
              </div>
              <div className="divide-y divide-slate-100">
                {(leaderboards.immediate_attention ?? []).map((item: Record<string, any>) => (
                  <div key={item.action_code} className="flex items-start justify-between gap-3 py-2.5">
                    <div className="min-w-0">
                      <Link
                        href={`/customers/${item.customer_id}`}
                        className="text-sm font-medium text-navy-900 hover:text-teal-700 hover:underline"
                      >
                        {item.customer_name}
                      </Link>
                      <div className="truncate text-xs text-slate-500">
                        {item.product_name} · {item.industry}
                      </div>
                    </div>
                    <PriorityTierBadge tier={item.priority_tier} score={item.priority_score} />
                  </div>
                ))}
                {(leaderboards.immediate_attention ?? []).length === 0 && (
                  <p className="py-4 text-xs text-slate-500">No immediate attention actions in this filter.</p>
                )}
              </div>
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-navy-900">Top 5 Overdue Recurring Products</h2>
                <Link href="/reorders" className="text-xs font-medium text-teal-700 hover:underline">
                  Open Reorder Intel →
                </Link>
              </div>
              <div className="divide-y divide-slate-100">
                {(leaderboards.overdue_products ?? []).map((item: Record<string, any>, idx: number) => (
                  <div key={`${item.customer_id}-${idx}`} className="flex items-start justify-between gap-3 py-2.5">
                    <div className="min-w-0">
                      <Link
                        href={`/customers/${item.customer_id}`}
                        className="text-sm font-medium text-navy-900 hover:text-teal-700 hover:underline"
                      >
                        {item.customer_name}
                      </Link>
                      <div className="truncate text-xs text-slate-500">
                        {item.product_name} ({item.sku})
                      </div>
                    </div>
                    <ContactStatusBadge status="Contact Now" />
                  </div>
                ))}
                {(leaderboards.overdue_products ?? []).length === 0 && (
                  <p className="py-4 text-xs text-slate-500">No overdue recurring products in this filter.</p>
                )}
              </div>
            </section>
          </div>
        </>
      )}
    </AppShell>
  );
}
