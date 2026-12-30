"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { ContactStatusBadge, PriorityTierBadge } from "@/components/StatusBadge";
import { api, fmtUSD } from "@/lib/api";

const ACTION_STATUSES = ["New", "Acknowledged", "Scheduled", "In progress", "Completed", "Deferred", "Dismissed"];

export default function ActionsPage() {
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [items, setItems] = useState<Record<string, any>[]>([]);
  const [total, setTotal] = useState(0);
  const [toast, setToast] = useState<string | null>(null);

  function refresh() {
    api
      .listActions({ status: statusFilter || undefined, search: search || undefined, page: 1, page_size: 40 })
      .then((res) => {
        setItems(res.items);
        setTotal(res.total);
      })
      .catch(() => {
        setItems([]);
        setTotal(0);
      });
  }

  useEffect(() => {
    refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter, search]);

  async function handleStatusChange(actionCode: string, newStatus: string) {
    try {
      const res = await api.updateActionStatus(actionCode, newStatus);
      setToast(
        res.isolated_demo_session
          ? `Updated ${actionCode} → ${newStatus} (isolated demo session only)`
          : `Updated ${actionCode} → ${newStatus}`
      );
      refresh();
      setTimeout(() => setToast(null), 3500);
    } catch (e) {
      setToast(e instanceof Error ? e.message : "Failed to update action");
    }
  }

  return (
    <AppShell>
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-navy-900">My Action Center</h1>
          <p className="text-sm text-slate-500">
            Prioritized outreach heuristic (0–100 score, not a conversion probability). {total} total actions.
          </p>
        </div>
        <div className="flex gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm shadow-sm focus:border-teal-600 focus:outline-none"
          >
            <option value="">All statuses</option>
            {ACTION_STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search actions…"
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm shadow-sm focus:border-teal-600 focus:outline-none"
          />
        </div>
      </div>

      {toast && (
        <div className="mb-4 rounded-lg border border-teal-200 bg-teal-50 px-4 py-2 text-xs font-medium text-teal-800">
          {toast}
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Recommended Action</th>
                <th className="px-4 py-3">Contact Status</th>
                <th className="px-4 py-3 text-right">Hist. Sales</th>
                <th className="px-4 py-3">Workflow Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((a) => (
                <tr key={a.action_code} className="hover:bg-slate-50/70">
                  <td className="whitespace-nowrap px-4 py-3">
                    <PriorityTierBadge tier={a.priority_tier} score={a.priority_score} />
                  </td>
                  <td className="px-4 py-3">
                    <Link href={`/customers/${a.customer_id}`} className="font-medium text-navy-900 hover:text-teal-700 hover:underline">
                      {a.customer_name}
                    </Link>
                    <div className="text-xs text-slate-500">{a.industry}</div>
                  </td>
                  <td className="max-w-md px-4 py-3">
                    <div className="font-medium text-slate-900">{a.recommended_action}</div>
                    <div className="mt-0.5 text-xs text-slate-500">{a.explanation}</div>
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <ContactStatusBadge status={a.contact_status} />
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right font-medium text-slate-900">
                    {fmtUSD(a.historical_net_sales)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3">
                    <select
                      value={a.status}
                      onChange={(e) => handleStatusChange(a.action_code, e.target.value)}
                      aria-label={`Status for ${a.action_code}`}
                      className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs focus:border-teal-600 focus:outline-none"
                    >
                      {ACTION_STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </td>
                </tr>
              ))}
              {items.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-sm text-slate-500">
                    No actions match the selected filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </AppShell>
  );
}
