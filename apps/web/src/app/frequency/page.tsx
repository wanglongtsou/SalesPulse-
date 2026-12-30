"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { TrendingDown, TrendingUp } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api, fmtUSD } from "@/lib/api";

export default function FrequencyPage() {
  const [direction, setDirection] = useState("");
  const [search, setSearch] = useState("");
  const [anomalies, setAnomalies] = useState<Record<string, any>[]>([]);
  const [total, setTotal] = useState(0);
  const [inactivity, setInactivity] = useState<Record<string, any>[]>([]);

  useEffect(() => {
    api
      .listAnomalies({ direction: direction || undefined, search: search || undefined, page_size: 40 })
      .then((res) => {
        setAnomalies(res.items);
        setTotal(res.total);
      })
      .catch(() => {
        setAnomalies([]);
        setTotal(0);
      });
  }, [direction, search]);

  useEffect(() => {
    api
      .listInactivity({ page_size: 10 })
      .then((res) => setInactivity(res.items))
      .catch(() => setInactivity([]));
  }, []);

  return (
    <AppShell>
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-navy-900">
            Purchase Frequency &amp; Anomaly Intelligence
          </h1>
          <p className="text-sm text-slate-500">
            Statistical deviations (robust z-score / MAD &amp; Isolation Forest) and 90-day inactivity risk. {total} alerts in your portfolio.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {["", "positive", "negative"].map((d) => (
            <button
              key={d || "all"}
              type="button"
              onClick={() => setDirection(d)}
              className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                direction === d
                  ? "bg-navy-900 text-white"
                  : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              {d === "positive" ? "Growth surges" : d === "negative" ? "Deviations / declines" : "All alerts"}
            </button>
          ))}
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search accounts…"
            className="rounded-lg border border-slate-300 bg-white px-3 py-1 text-sm shadow-sm focus:border-teal-600 focus:outline-none"
          />
        </div>
      </div>

      <div className="mb-6 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Signal</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Alert Type</th>
                <th className="px-4 py-3 text-right">Observed</th>
                <th className="px-4 py-3 text-right">Expected</th>
                <th className="px-4 py-3">Explanation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {anomalies.map((a) => {
                const pos = a.direction === "positive";
                const isGap = String(a.anomaly_type).includes("Gap");
                return (
                  <tr key={a.id} className="hover:bg-slate-50/70">
                    <td className="whitespace-nowrap px-4 py-3">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${
                          pos
                            ? "bg-emerald-50 text-emerald-800 ring-emerald-200"
                            : "bg-rose-50 text-rose-800 ring-rose-200"
                        }`}
                      >
                        {pos ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
                        {pos ? "Growth" : a.severity}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <Link href={`/customers/${a.customer_id}`} className="font-medium text-navy-900 hover:text-teal-700 hover:underline">
                        {a.customer_name}
                      </Link>
                      <div className="text-xs text-slate-500">{a.industry}</div>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-700">{a.anomaly_type}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-right font-medium text-slate-900">
                      {isGap ? `${a.observed_value}d` : fmtUSD(a.observed_value)}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right text-slate-600">
                      {isGap ? `${a.expected_value}d` : fmtUSD(a.expected_value)}
                    </td>
                    <td className="max-w-md px-4 py-3 text-xs text-slate-600">{a.explanation}</td>
                  </tr>
                );
              })}
              {anomalies.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-sm text-slate-500">
                    No frequency deviations found for the selected filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-1 text-sm font-semibold text-navy-900">Top 10 Highest 90-Day Inactivity Risk Accounts</h2>
        <p className="mb-3 text-xs text-slate-500">
          Estimated probability of no completed purchase in the next 90 days (not confirmed churn). Attributions are non-causal SHAP values.
        </p>
        <div className="divide-y divide-slate-100 text-sm">
          {inactivity.map((ip) => (
            <div key={ip.customer_id} className="flex flex-col gap-1 py-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="min-w-0">
                <Link href={`/customers/${ip.customer_id}`} className="font-medium text-navy-900 hover:text-teal-700 hover:underline">
                  {ip.customer_name}
                </Link>
                <span className="ml-2 text-xs text-slate-500">{ip.industry}</span>
                <div className="text-xs text-slate-600">{ip.explanation}</div>
              </div>
              <span className="shrink-0 rounded-full bg-rose-50 px-3 py-1 text-xs font-semibold text-rose-800 ring-1 ring-rose-200">
                {(ip.inactivity_prob * 100).toFixed(0)}% · {ip.risk_tier}
              </span>
            </div>
          ))}
        </div>
      </section>
    </AppShell>
  );
}
