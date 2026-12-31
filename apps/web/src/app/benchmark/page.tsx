"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, FlaskConical } from "lucide-react";
import { api } from "@/lib/api";

function fmtGBP(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  return new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency: "GBP",
    maximumFractionDigits: 0,
  }).format(val);
}

export default function BenchmarkPage() {
  const [data, setData] = useState<Record<string, any> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getBenchmark()
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, []);

  const qa = data?.data_quality;
  const ev = data?.evaluation;
  const mods = ev?.modules ?? {};

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-navy-900 text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-5">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-600">
              <FlaskConical className="h-5 w-5 text-white" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-xl font-semibold tracking-tight">UCI Benchmark Lab (GBP)</h1>
              <p className="text-xs text-slate-300">
                Online Retail II · CC BY 4.0 · Strictly isolated from Synthetic Life Sciences (USD)
              </p>
            </div>
          </div>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-lg bg-navy-800 px-3 py-1.5 text-xs font-medium text-teal-100 hover:bg-navy-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            Back to SalesPulse
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-8">
        <div className="mb-6 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs leading-relaxed text-amber-900">
          <strong>Disclosure:</strong> All monetary figures in this Benchmark Lab are in{" "}
          <strong>GBP (£)</strong> from genuine historical UK online retail transactions (Daqing
          Chen, 2012, DOI: <code>10.24432/C5CG6D</code>). No fictional industries, sales reps, or
          COGS are assigned. Performance here must <strong>not</strong> be represented as proof of
          equivalent performance in the life sciences industry.
        </div>

        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
            {error}
          </div>
        )}

        {data && !data.available && (
          <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-700 shadow-sm">
            <h2 className="mb-2 text-base font-semibold text-navy-900">
              UCI Online Retail II has not been ingested locally yet.
            </h2>
            <p className="mb-3 text-slate-600">
              Run these two commands in PowerShell to download, audit, and benchmark the official
              dataset:
            </p>
            <pre className="overflow-x-auto rounded-lg bg-slate-900 p-4 text-xs text-slate-100">
{`uv run python -m pipelines.ingestion.uci_adapter
uv run python -m ml.train_uci`}
            </pre>
          </div>
        )}

        {qa && (
          <section className="mb-6 rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="mb-3 text-base font-semibold text-navy-900">
              Data Quality &amp; Audit Summary
            </h2>
            <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4 text-sm">
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">Raw Rows</div>
                <div className="text-lg font-semibold text-navy-900">
                  {Number(qa.raw_row_count).toLocaleString()}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">Clean Customer Rows</div>
                <div className="text-lg font-semibold text-navy-900">
                  {Number(qa.customer_clean_summary?.rows ?? 0).toLocaleString()}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">Unique Customers</div>
                <div className="text-lg font-semibold text-navy-900">
                  {Number(qa.customer_clean_summary?.unique_customers ?? 0).toLocaleString()}
                </div>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <div className="text-xs text-slate-500">Completed Revenue (GBP)</div>
                <div className="text-lg font-semibold text-navy-900">
                  {fmtGBP(qa.customer_clean_summary?.completed_revenue_gbp)}
                </div>
              </div>
            </div>
            <p className="text-xs text-slate-500">{qa.notes}</p>
          </section>
        )}

        {ev && (
          <div className="space-y-5">
            {["reorder_30d", "inactivity_90d"].map((key) => {
              const mod = mods[key];
              if (!mod) return null;
              return (
                <section key={key} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                    <h2 className="text-base font-semibold text-navy-900">
                      {key === "reorder_30d"
                        ? `Reorder Prediction (30d) — Backtest ${ev.backtest_snapshot}`
                        : `Inactivity Risk (90d) — Backtest ${ev.backtest_snapshot}`}
                    </h2>
                    <span className="rounded-full bg-teal-50 px-3 py-0.5 text-xs font-semibold text-teal-800 ring-1 ring-teal-200">
                      Selected: {mod.selected_model}
                    </span>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="min-w-full divide-y divide-slate-200 text-sm">
                      <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                        <tr>
                          <th className="px-3 py-2">Model</th>
                          <th className="px-3 py-2 text-right">ROC-AUC</th>
                          <th className="px-3 py-2 text-right">PR-AUC</th>
                          <th className="px-3 py-2 text-right">Brier Score</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {Object.entries(mod.models ?? {}).map(([name, m]: [string, any]) => (
                          <tr key={name} className={name === mod.selected_model ? "bg-teal-50/40 font-semibold" : ""}>
                            <td className="px-3 py-2 font-mono text-xs">{name}</td>
                            <td className="px-3 py-2 text-right">{Number(m.roc_auc).toFixed(4)}</td>
                            <td className="px-3 py-2 text-right">{Number(m.pr_auc).toFixed(4)}</td>
                            <td className="px-3 py-2 text-right">{Number(m.brier_score).toFixed(4)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              );
            })}
          </div>
        )}
      </main>
    </div>
  );
}
