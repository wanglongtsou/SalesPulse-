"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { ContactStatusBadge } from "@/components/StatusBadge";
import { api } from "@/lib/api";

const STATUSES = ["", "Contact Now", "Contact Soon", "Upcoming", "Re-engage", "On Track", "Nurture"];

export default function ReordersPage() {
  const [statusFilter, setStatusFilter] = useState("Contact Now");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<{ items: Record<string, any>[]; total: number; page_size: number } | null>(null);

  useEffect(() => {
    api
      .listReorders({ contact_status: statusFilter || undefined, search: search || undefined, page, page_size: 25 })
      .then(setData)
      .catch(() => setData({ items: [], total: 0, page_size: 25 }));
  }, [statusFilter, search, page]);

  const totalPages = Math.max(1, Math.ceil((data?.total ?? 0) / (data?.page_size ?? 25)));

  return (
    <AppShell>
      <div className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight text-navy-900">Reorder Intelligence</h1>
        <p className="text-sm text-slate-500">
          Customer-product replenishment timing (Phase 2 median-interval baseline; ML probabilities arrive in Phase 3).
        </p>
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-2">
        {STATUSES.map((s) => (
          <button
            key={s || "all"}
            type="button"
            onClick={() => {
              setStatusFilter(s);
              setPage(1);
            }}
            className={`rounded-full px-3 py-1 text-xs font-medium transition ${
              statusFilter === s
                ? "bg-navy-900 text-white"
                : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
            }`}
          >
            {s || "All"}
          </button>
        ))}
        <input
          type="search"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          placeholder="Search customer or product…"
          className="ml-auto rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm shadow-sm focus:border-teal-600 focus:outline-none"
        />
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Product</th>
                <th className="px-4 py-3">Last Purchase</th>
                <th className="px-4 py-3 text-right">Events</th>
                <th className="px-4 py-3 text-right">Typical Cycle</th>
                <th className="px-4 py-3 text-right">Days Since</th>
                <th className="px-4 py-3 text-right">30d Prob.</th>
                <th className="px-4 py-3">Contact Status</th>
                <th className="px-4 py-3">Explanation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.items ?? []).map((row, idx) => (
                <tr key={`${row.customer_id}-${row.product_id}-${idx}`} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-medium">
                    <Link href={`/customers/${row.customer_id}`} className="text-navy-900 hover:text-teal-700 hover:underline">
                      {row.customer_name}
                    </Link>
                    <div className="text-xs font-normal text-slate-500">{row.industry}</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="text-slate-900">{row.product_name}</div>
                    <div className="text-xs text-slate-400">{row.sku}</div>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-slate-600">{row.last_purchase_date}</td>
                  <td className="px-4 py-3 text-right text-slate-700">{row.event_count}</td>
                  <td className="px-4 py-3 text-right text-slate-700">
                    {row.median_interval_days ? `${row.median_interval_days}d` : "—"}
                  </td>
                  <td className="px-4 py-3 text-right text-slate-700">{row.days_since_last}d</td>
                  <td className="px-4 py-3 text-right font-medium text-navy-900">
                    {row.reorder_prob_30d !== null && row.reorder_prob_30d !== undefined
                      ? `${(Number(row.reorder_prob_30d) * 100).toFixed(0)}%`
                      : "—"}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <ContactStatusBadge status={row.contact_status} />
                  </td>
                  <td className="max-w-xs px-4 py-3 text-xs text-slate-600">{row.explanation}</td>
                </tr>
              ))}
              {data && data.items.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-8 text-center text-sm text-slate-500">
                    No customer-product pairs match the selected filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="flex items-center justify-between border-t border-slate-200 px-4 py-2.5 text-xs text-slate-600">
          <span>
            {data ? `${data.total.toLocaleString()} pairs · Page ${page} of ${totalPages}` : "Loading…"}
          </span>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="rounded border border-slate-300 px-2.5 py-1 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="rounded border border-slate-300 px-2.5 py-1 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
