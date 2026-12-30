"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";

export default function RecommendationsPage() {
  const [search, setSearch] = useState("");
  const [data, setData] = useState<Record<string, any> | null>(null);

  useEffect(() => {
    api
      .getRecommendations({ search: search || undefined, page_size: 30 })
      .then(setData)
      .catch(() => setData({ items: [], total: 0, association_rules: [] }));
  }, [search]);

  return (
    <AppShell>
      <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-navy-900">Product Recommendations</h1>
          <p className="text-sm text-slate-500">
            Cross-sell recommendations (hybrid cosine co-purchase + popularity; excludes already-purchased items) and FP-Growth market basket rules.
          </p>
        </div>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search customer or product…"
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm shadow-sm focus:border-teal-600 focus:outline-none"
        />
      </div>

      <section className="mb-6 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-200 px-5 py-3">
          <h2 className="text-sm font-semibold text-navy-900">Customer Cross-Sell Opportunities</h2>
          <p className="text-xs text-slate-500">Scores are similarity ranking signals, not calibrated purchase probabilities.</p>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Recommended Product</th>
                <th className="px-4 py-3">Based On</th>
                <th className="px-4 py-3 text-right">Score</th>
                <th className="px-4 py-3">Evidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.items ?? []).map((r: Record<string, any>, idx: number) => (
                <tr key={`${r.customer_id}-${r.recommended_product_id}-${idx}`} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <Link href={`/customers/${r.customer_id}`} className="font-medium text-navy-900 hover:text-teal-700 hover:underline">
                      {r.customer_name}
                    </Link>
                    <div className="text-xs text-slate-500">{r.industry}</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-900">{r.recommended_product_name}</div>
                    <div className="text-xs text-slate-400">{r.recommended_sku} · Rank #{r.rank}</div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{r.originating_product_name ?? "Catalog popularity"}</td>
                  <td className="px-4 py-3 text-right font-mono text-xs text-navy-900">{Number(r.score).toFixed(3)}</td>
                  <td className="max-w-xs px-4 py-3 text-xs text-slate-500">{r.explanation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
        <div className="border-b border-slate-200 px-5 py-3">
          <h2 className="text-sm font-semibold text-navy-900">Market Basket Association Rules (FP-Growth)</h2>
          <p className="text-xs text-slate-500">
            Observed conditional frequency (confidence), NOT causal or guaranteed future purchase probability.
          </p>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-4 py-3">If Customer Buys</th>
                <th className="px-4 py-3">Frequently Also Buys</th>
                <th className="px-4 py-3 text-right">Support</th>
                <th className="px-4 py-3 text-right">Confidence</th>
                <th className="px-4 py-3 text-right">Lift</th>
                <th className="px-4 py-3 text-right">Orders</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.association_rules ?? []).map((rule: Record<string, any>, idx: number) => (
                <tr key={idx} className="hover:bg-slate-50/70">
                  <td className="px-4 py-2.5 text-slate-900">{rule.antecedent_name}</td>
                  <td className="px-4 py-2.5 font-medium text-teal-700">{rule.consequent_name}</td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs">{(rule.support * 100).toFixed(2)}%</td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs">{(rule.confidence * 100).toFixed(1)}%</td>
                  <td className="px-4 py-2.5 text-right font-mono text-xs font-semibold text-navy-900">
                    {Number(rule.lift).toFixed(2)}×
                  </td>
                  <td className="px-4 py-2.5 text-right text-xs text-slate-600">{rule.support_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </AppShell>
  );
}
