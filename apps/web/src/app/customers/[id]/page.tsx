"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ContactStatusBadge, PriorityTierBadge } from "@/components/StatusBadge";
import { api, fmtUSD } from "@/lib/api";

export default function CustomerDetailPage() {
  const params = useParams<{ id: string }>();
  const [data, setData] = useState<Record<string, any> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const id = Number(params.id);
    if (!id) return;
    api
      .getCustomer(id)
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, [params.id]);

  const c = data?.customer;

  return (
    <AppShell>
      <Link href="/customers" className="mb-4 inline-flex items-center gap-1.5 text-sm text-teal-700 hover:underline">
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Back to Customer Portfolio
      </Link>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {error}
        </div>
      )}

      {c && (
        <>
          <div className="mb-6 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="text-xs font-medium text-slate-400">{c.customer_code}</div>
                <h1 className="text-2xl font-semibold text-navy-900">{c.company_name}</h1>
                <p className="text-sm text-slate-600">
                  {c.industry} · {c.region} · {c.org_size} · Account since {c.account_created_date}
                </p>
              </div>
              <span className="rounded-full bg-navy-900 px-3 py-1 text-xs font-medium text-white">
                {c.segment_label} (RFM {c.rfm_score})
              </span>
            </div>
            <div className="mt-4 grid grid-cols-3 gap-4 border-t border-slate-100 pt-4 text-sm">
              <div>
                <div className="text-xs text-slate-500">Lifetime Net Sales</div>
                <div className="text-lg font-semibold text-navy-900">{fmtUSD(c.monetary_value)}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Completed Orders</div>
                <div className="text-lg font-semibold text-navy-900">{c.frequency_events}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Recency</div>
                <div className="text-lg font-semibold text-navy-900">{c.recency_days} days</div>
              </div>
            </div>
            {c.segment_explanation && (
              <p className="mt-3 rounded-lg bg-slate-50 p-3 text-xs text-slate-600">{c.segment_explanation}</p>
            )}
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-semibold text-navy-900">Prioritized Actions</h2>
              <div className="divide-y divide-slate-100">
                {(data.actions ?? []).map((a: Record<string, any>) => (
                  <div key={a.action_code} className="py-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-medium text-slate-900">{a.recommended_action}</span>
                      <PriorityTierBadge tier={a.priority_tier} score={a.priority_score} />
                    </div>
                    <p className="mt-1 text-xs text-slate-500">{a.explanation}</p>
                  </div>
                ))}
                {(data.actions ?? []).length === 0 && (
                  <p className="py-4 text-xs text-slate-500">No active actions for this account.</p>
                )}
              </div>
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="mb-3 text-sm font-semibold text-navy-900">Recent Orders</h2>
              <div className="divide-y divide-slate-100 text-sm">
                {(data.recent_orders ?? []).slice(0, 10).map((o: Record<string, any>) => (
                  <div key={o.order_code} className="flex items-center justify-between py-2">
                    <div>
                      <span className="font-medium text-slate-800">{o.order_code}</span>
                      <span className="ml-2 text-xs text-slate-500">{o.order_date}</span>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="text-xs capitalize text-slate-500">{o.status}</span>
                      <span className="font-medium text-slate-900">{fmtUSD(o.net_sales)}</span>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <section className="mt-5 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-sm font-semibold text-navy-900">Product Purchase Cycles</h2>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Product</th>
                    <th className="px-3 py-2">Last Purchase</th>
                    <th className="px-3 py-2 text-right">Events</th>
                    <th className="px-3 py-2 text-right">Median Cycle</th>
                    <th className="px-3 py-2">Status</th>
                    <th className="px-3 py-2">Explanation</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(data.reorders ?? []).map((r: Record<string, any>) => (
                    <tr key={r.product_id}>
                      <td className="px-3 py-2">
                        <div className="font-medium text-slate-900">{r.product_name}</div>
                        <div className="text-xs text-slate-400">{r.category}</div>
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-slate-600">{r.last_purchase_date}</td>
                      <td className="px-3 py-2 text-right">{r.event_count}</td>
                      <td className="px-3 py-2 text-right">{r.median_interval_days ? `${r.median_interval_days}d` : "—"}</td>
                      <td className="whitespace-nowrap px-3 py-2">
                        <ContactStatusBadge status={r.contact_status} />
                      </td>
                      <td className="px-3 py-2 text-xs text-slate-600">{r.explanation}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </AppShell>
  );
}
