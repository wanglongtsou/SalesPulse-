"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";

export default function ModelsPage() {
  const [report, setReport] = useState<Record<string, any> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getModels()
      .then(setReport)
      .catch((e: Error) => setError(e.message));
  }, []);

  const mods = report?.modules ?? {};

  return (
    <AppShell>
      <div className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight text-navy-900">Model Insights &amp; Evaluation</h1>
        <p className="text-sm text-slate-500">
          Chronological out-of-time validation against transparent baselines. Synthetic dataset metrics only — not proof of real-world life sciences performance.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">{error}</div>
      )}

      {report && (
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm text-sm text-slate-700">
            <div className="grid gap-3 sm:grid-cols-4">
              <div>
                <div className="text-xs text-slate-500">Dataset</div>
                <div className="font-semibold text-navy-900">{report.dataset_code} v{report.dataset_version}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Training Snapshots</div>
                <div className="font-medium">{(report.train_snapshots ?? []).join(", ")}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Untouched Test Snapshot</div>
                <div className="font-semibold text-teal-700">{report.test_snapshot}</div>
              </div>
              <div>
                <div className="text-xs text-slate-500">Live Scoring Date</div>
                <div className="font-medium">{report.reference_date}</div>
              </div>
            </div>
          </div>

          {["reorder_30d", "inactivity_90d"].map((key) => {
            const mod = mods[key];
            if (!mod) return null;
            const title = key === "reorder_30d" ? "Module 2 — Reorder Prediction (30-Day Horizon)" : "Module 4 — Customer Inactivity Risk (90-Day Horizon)";
            return (
              <section key={key} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-base font-semibold text-navy-900">{title}</h2>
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
                <p className="mt-3 text-xs text-slate-500"><strong>Limitations:</strong> {mod.limitations}</p>
              </section>
            );
          })}

          {mods.next_best_product && (
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-base font-semibold text-navy-900">Module 6 — Next-Best-Product Recommendations</h2>
                <span className="rounded-full bg-teal-50 px-3 py-0.5 text-xs font-semibold text-teal-800 ring-1 ring-teal-200">
                  Selected: {mods.next_best_product.selected_model}
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Strategy</th>
                      <th className="px-3 py-2 text-right">Precision@5</th>
                      <th className="px-3 py-2 text-right">Recall@5</th>
                      <th className="px-3 py-2 text-right">NDCG@5</th>
                      <th className="px-3 py-2 text-right">HitRate@5</th>
                      <th className="px-3 py-2 text-right">Coverage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {Object.entries(mods.next_best_product.models ?? {}).map(([name, m]: [string, any]) => (
                      <tr key={name} className={name === mods.next_best_product.selected_model ? "bg-teal-50/40 font-semibold" : ""}>
                        <td className="px-3 py-2 font-mono text-xs">{name}</td>
                        <td className="px-3 py-2 text-right">{Number(m.precision_at_5).toFixed(4)}</td>
                        <td className="px-3 py-2 text-right">{Number(m.recall_at_5).toFixed(4)}</td>
                        <td className="px-3 py-2 text-right">{Number(m.ndcg_at_5).toFixed(4)}</td>
                        <td className="px-3 py-2 text-right">{Number(m.hit_rate_at_5).toFixed(4)}</td>
                        <td className="px-3 py-2 text-right">{Number(m.catalog_coverage).toFixed(4)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-3 text-xs text-slate-500"><strong>Limitations:</strong> {mods.next_best_product.limitations}</p>
            </section>
          )}
        </div>
      )}
    </AppShell>
  );
}
