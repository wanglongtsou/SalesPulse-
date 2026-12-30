"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { api, fmtUSD } from "@/lib/api";

export default function CustomersPage() {
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<{ items: Record<string, any>[]; total: number; page_size: number } | null>(null);

  useEffect(() => {
    api
      .listCustomers({ search: search || undefined, page, page_size: 25 })
      .then(setData)
      .catch(() => setData({ items: [], total: 0, page_size: 25 }));
  }, [search, page]);

  const totalPages = Math.max(1, Math.ceil((data?.total ?? 0) / (data?.page_size ?? 25)));

  return (
    <AppShell>
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-navy-900">Customer Portfolio</h1>
          <p className="text-sm text-slate-500">
            Accounts assigned exclusively to your active representative session.
          </p>
        </div>
        <input
          type="search"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          placeholder="Search company or ID…"
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm shadow-sm focus:border-teal-600 focus:outline-none"
        />
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Account</th>
                <th className="px-4 py-3">Industry</th>
                <th className="px-4 py-3">Segment (RFM)</th>
                <th className="px-4 py-3 text-right">Recency</th>
                <th className="px-4 py-3 text-right">Orders</th>
                <th className="px-4 py-3 text-right">Net Sales (USD)</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.items ?? []).map((c) => (
                <tr key={c.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <Link href={`/customers/${c.id}`} className="font-medium text-navy-900 hover:text-teal-700 hover:underline">
                      {c.company_name}
                    </Link>
                    <div className="text-xs text-slate-400">
                      {c.customer_code} · {c.org_size}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-slate-700">{c.industry_name}</td>
                  <td className="px-4 py-3">
                    <span className="inline-flex rounded-full bg-navy-50 px-2.5 py-0.5 text-xs font-medium text-navy-900">
                      {c.segment_label}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right text-slate-700">{c.recency_days ?? "—"}d</td>
                  <td className="px-4 py-3 text-right text-slate-700">{c.frequency_events}</td>
                  <td className="px-4 py-3 text-right font-medium text-slate-900">{fmtUSD(c.monetary_value)}</td>
                  <td className="px-4 py-3 text-right text-slate-700">{c.action_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="flex items-center justify-between border-t border-slate-200 px-4 py-2.5 text-xs text-slate-600">
          <span>
            {data ? `${data.total.toLocaleString()} accounts · Page ${page} of ${totalPages}` : "Loading…"}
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
