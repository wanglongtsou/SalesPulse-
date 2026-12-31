"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  ArrowLeft,
  ExternalLink,
  Landmark,
  Network,
  Radar,
  Search,
  Sprout,
} from "lucide-react";
import { api, fmtUSD } from "@/lib/api";

const SIGNAL_TYPE_LABELS: Record<string, string> = {
  government_grant: "Government Grant",
  funding_round: "Funding Round",
  clinical_milestone: "Clinical Milestone",
  new_lab_launch: "New Lab Launch",
  facility_expansion: "Facility Expansion",
  publication_breakthrough: "Publication",
};

const QUICK_NIH_TOPICS = [
  "cancer immunotherapy",
  "lateral flow diagnostic",
  "CRISPR screening",
  "mRNA extraction",
  "LC-MS metabolomics",
];

function tierBadge(tier: string) {
  if (tier === "High Potential Seed") {
    return "bg-emerald-50 text-emerald-800 ring-emerald-200";
  }
  if (tier === "Emerging Growth") {
    return "bg-teal-50 text-teal-800 ring-teal-200";
  }
  return "bg-slate-100 text-slate-700 ring-slate-200";
}

function SignalsContent() {
  const searchParams = useSearchParams();
  const initialTab = searchParams.get("tab") === "nih" ? "nih" : "portfolio";
  const [tab, setTab] = useState<"portfolio" | "nih">(initialTab);

  // Tab 1: Portfolio Signals (Option A)
  const [sigType, setSigType] = useState("");
  const [smallOnly, setSmallOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [portfolioData, setPortfolioData] = useState<Record<string, any> | null>(null);
  const [portfolioErr, setPortfolioErr] = useState<string | null>(null);

  // Tab 2: Live NIH RePORTER Explorer (Option B)
  const [nihQuery, setNihQuery] = useState("cancer immunotherapy");
  const [nihData, setNihData] = useState<Record<string, any> | null>(null);
  const [nihLoading, setNihLoading] = useState(false);
  const [nihErr, setNihErr] = useState<string | null>(null);

  useEffect(() => {
    if (tab !== "portfolio") return;
    setPortfolioErr(null);
    api
      .listSignals({
        signal_type: sigType || undefined,
        small_only: smallOnly,
        search: search || undefined,
      })
      .then(setPortfolioData)
      .catch((e: Error) => {
        setPortfolioData(null);
        setPortfolioErr(e.message);
      });
  }, [tab, sigType, smallOnly, search]);

  async function runNihSearch(queryText: string) {
    const clean = queryText.trim();
    if (clean.length < 2) return;
    setNihLoading(true);
    setNihErr(null);
    try {
      const res = await api.searchNihGrants(clean, 100000, 8);
      setNihData(res);
    } catch (e) {
      setNihErr(e instanceof Error ? e.message : "Failed to query NIH RePORTER.");
    } finally {
      setNihLoading(false);
    }
  }

  useEffect(() => {
    if (tab === "nih" && !nihData && !nihLoading) {
      void runNihSearch(nihQuery);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  const kpis = portfolioData?.kpis ?? {};

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-navy-900 text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-5">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-600">
              <Radar className="h-5 w-5 text-white" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-xl font-semibold tracking-tight">
                Signal Intelligence &amp; Seed &amp; Grow
              </h1>
              <p className="text-xs text-slate-300">
                Proactive external trigger discovery, collaborator networks &amp; starter product matching
              </p>
            </div>
          </div>
          <div className="flex gap-2">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-1.5 rounded-lg bg-navy-800 px-3 py-1.5 text-xs font-medium text-teal-100 hover:bg-navy-700"
            >
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Dashboard
            </Link>
            <Link
              href="/"
              className="inline-flex items-center rounded-lg bg-navy-800 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-navy-700"
            >
              Switch Persona
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-7">
        <div className="mb-6 flex flex-wrap gap-2 border-b border-slate-200 pb-3">
          <button
            type="button"
            onClick={() => setTab("portfolio")}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
              tab === "portfolio"
                ? "bg-navy-900 text-white shadow-sm"
                : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            }`}
          >
            <Sprout className="h-4 w-4" aria-hidden="true" />
            Portfolio Signals &amp; Seed &amp; Grow
            <span className="rounded bg-white/15 px-1.5 py-0.5 text-[10px]">Synthetic</span>
          </button>
          <button
            type="button"
            onClick={() => setTab("nih")}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition ${
              tab === "nih"
                ? "bg-teal-700 text-white shadow-sm"
                : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
            }`}
          >
            <Landmark className="h-4 w-4" aria-hidden="true" />
            Live NIH Grant Explorer
            <span className="rounded bg-white/15 px-1.5 py-0.5 text-[10px]">Real Public Data</span>
          </button>
        </div>

        {tab === "portfolio" && (
          <div>
            <div className="mb-5 rounded-xl border border-navy-100 bg-navy-50/70 p-3.5 text-xs text-navy-900">
              <strong>Synthetic Signal Demo:</strong> Simulated grants, funding rounds, and lab
              launches for your assigned fictional portfolio. The{" "}
              <strong>Seed &amp; Grow score (0–100)</strong> is a transparent heuristic prioritizing
              small, early-stage labs with high recurring consumable upside—not a guaranteed growth
              probability. Partner labs in other reps&apos; territories are anonymized.
            </div>

            {portfolioErr && (
              <div className="mb-5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
                {portfolioErr}{" "}
                <Link href="/" className="font-semibold underline">
                  Select a representative persona →
                </Link>
              </div>
            )}

            {portfolioData && (
              <>
                <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
                  <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div className="text-xs text-slate-500">Portfolio Trigger Signals</div>
                    <div className="mt-1 text-2xl font-semibold text-navy-900">{kpis.total_signals ?? 0}</div>
                    <div className="text-[11px] text-slate-400">assigned accounts</div>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div className="text-xs text-slate-500">High Potential Seeds</div>
                    <div className="mt-1 text-2xl font-semibold text-emerald-700">{kpis.high_potential_seeds ?? 0}</div>
                    <div className="text-[11px] text-slate-400">Seed &amp; Grow score ≥ 75</div>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div className="text-xs text-slate-500">Small-Lab Triggers</div>
                    <div className="mt-1 text-2xl font-semibold text-teal-700">{kpis.small_lab_signals ?? 0}</div>
                    <div className="text-[11px] text-slate-400">early-stage lab opportunities</div>
                  </div>
                  <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div className="text-xs text-slate-500">Collaborator Links</div>
                    <div className="mt-1 text-2xl font-semibold text-navy-900">{kpis.collaborator_links ?? 0}</div>
                    <div className="text-[11px] text-slate-400">partner / co-PI network leads</div>
                  </div>
                </div>

                <div className="mb-5 flex flex-wrap items-center gap-2">
                  <select
                    value={sigType}
                    onChange={(e) => setSigType(e.target.value)}
                    className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm shadow-sm focus:border-teal-600 focus:outline-none"
                  >
                    <option value="">All trigger types</option>
                    {Object.entries(SIGNAL_TYPE_LABELS).map(([k, label]) => (
                      <option key={k} value={k}>
                        {label}
                      </option>
                    ))}
                  </select>
                  <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700 shadow-sm">
                    <input
                      type="checkbox"
                      checked={smallOnly}
                      onChange={(e) => setSmallOnly(e.target.checked)}
                      className="rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                    />
                    Small Labs Only (Seed &amp; Grow)
                  </label>
                  <input
                    type="search"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search labs or keywords…"
                    className="ml-auto rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm shadow-sm focus:border-teal-600 focus:outline-none"
                  />
                </div>

                <div className="grid gap-4 lg:grid-cols-2">
                  {(portfolioData.items ?? []).map((sig: Record<string, any>) => (
                    <article
                      key={sig.signal_code}
                      className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
                    >
                      <div>
                        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-700">
                              {SIGNAL_TYPE_LABELS[sig.signal_type] ?? sig.signal_type}
                            </span>
                            <span className="rounded-full bg-navy-50 px-2 py-0.5 text-[11px] font-medium text-navy-900">
                              {sig.org_size}
                            </span>
                            {sig.award_amount_usd && (
                              <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800">
                                {fmtUSD(sig.award_amount_usd)}
                              </span>
                            )}
                          </div>
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ring-1 ring-inset ${tierBadge(
                              sig.seed_and_grow_tier
                            )}`}
                          >
                            {sig.seed_and_grow_tier} · {Number(sig.seed_and_grow_score).toFixed(0)}
                          </span>
                        </div>

                        <Link
                          href={`/customers/${sig.customer_id}`}
                          className="text-base font-semibold text-navy-900 hover:text-teal-700 hover:underline"
                        >
                          {sig.customer_name}
                        </Link>
                        <div className="text-xs text-slate-500">
                          {sig.industry} · {sig.signal_date} · {sig.source_name}
                        </div>

                        <h3 className="mt-2 text-sm font-semibold text-slate-900">{sig.headline}</h3>
                        <p className="mt-1 text-xs leading-relaxed text-slate-600">{sig.summary}</p>

                        {(sig.matched_categories ?? []).length > 0 && (
                          <div className="mt-3 rounded-lg bg-slate-50 p-3">
                            <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                              Matched Starter Categories (Keyword Evidence)
                            </div>
                            <div className="space-y-1">
                              {sig.matched_categories.map((mc: Record<string, any>) => (
                                <div key={mc.category_code} className="text-xs text-slate-700">
                                  <span className="font-semibold text-teal-800">{mc.category_name}</span>{" "}
                                  <span className="text-slate-500">
                                    via: {(mc.matched_keywords ?? []).join(", ")}
                                  </span>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {(sig.recommended_skus ?? []).length > 0 && (
                          <div className="mt-2.5 flex flex-wrap gap-1.5">
                            {sig.recommended_skus.map((sku: Record<string, any>) => (
                              <span
                                key={sku.sku}
                                className="rounded border border-teal-200 bg-teal-50/70 px-2 py-0.5 text-[11px] text-teal-900"
                              >
                                {sku.name}{" "}
                                {sku.is_new_to_customer && (
                                  <span className="font-semibold text-teal-700">(New)</span>
                                )}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>

                      {(sig.collaborators ?? []).length > 0 && (
                        <div className="mt-3 border-t border-slate-100 pt-2.5">
                          <div className="mb-1 flex items-center gap-1 text-[11px] font-semibold text-slate-600">
                            <Network className="h-3.5 w-3.5 text-navy-700" aria-hidden="true" />
                            Collaborator Network
                          </div>
                          <div className="space-y-1 text-xs">
                            {sig.collaborators.map((c: Record<string, any>, idx: number) => (
                              <div key={idx} className="flex items-center justify-between gap-2">
                                {c.is_in_my_portfolio && c.collaborator_customer_id ? (
                                  <Link
                                    href={`/customers/${c.collaborator_customer_id}`}
                                    className="font-medium text-teal-700 hover:underline"
                                  >
                                    {c.collaborator_name} ({c.org_size})
                                  </Link>
                                ) : (
                                  <span className="text-slate-600">
                                    {c.collaborator_name} · {c.territory_note}
                                  </span>
                                )}
                                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600">
                                  {c.relationship_type}
                                </span>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              </>
            )}
          </div>
        )}

        {tab === "nih" && (
          <div>
            <div className="mb-5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
              <strong>Live Public Record (NIH RePORTER v2):</strong> Results below are fetched live
              and read-only from the free U.S. federal NIH RePORTER API (no API key, \$0/mo). They
              are <strong>strictly separate</strong> from SalesPulse&apos;s fictional synthetic
              accounts. Matched product categories are generated transparently via keyword ontology.
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                void runNihSearch(nihQuery);
              }}
              className="mb-3 flex flex-wrap gap-2"
            >
              <div className="relative min-w-[260px] flex-1">
                <Search
                  className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400"
                  aria-hidden="true"
                />
                <input
                  type="text"
                  value={nihQuery}
                  onChange={(e) => setNihQuery(e.target.value)}
                  placeholder="Search live NIH grants (e.g., cancer biomarker, CRISPR)…"
                  className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm shadow-sm focus:border-teal-600 focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={nihLoading}
                className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-medium text-white shadow-sm hover:bg-teal-600 disabled:opacity-60"
              >
                {nihLoading ? "Searching NIH…" : "Search Live Grants"}
              </button>
            </form>

            <div className="mb-5 flex flex-wrap gap-1.5">
              {QUICK_NIH_TOPICS.map((topic) => (
                <button
                  key={topic}
                  type="button"
                  onClick={() => {
                    setNihQuery(topic);
                    void runNihSearch(topic);
                  }}
                  className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs text-slate-700 hover:bg-slate-100"
                >
                  {topic}
                </button>
              ))}
            </div>

            {nihErr && (
              <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
                {nihErr}
              </div>
            )}

            {nihData && (
              <>
                <div className="mb-3 text-xs text-slate-500">
                  Showing top <strong>{nihData.returned}</strong> active awards (of{" "}
                  {Number(nihData.total_matches ?? 0).toLocaleString()} matching NIH grants) for{" "}
                  <code>&quot;{nihData.query}&quot;</code>
                  {nihData.cached ? " · served from 15-min cache" : " · live response"}
                </div>
                <div className="space-y-4">
                  {(nihData.results ?? []).map((g: Record<string, any>) => (
                    <article
                      key={g.appl_id ?? g.project_num}
                      className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
                    >
                      <div className="mb-1.5 flex flex-wrap items-start justify-between gap-2">
                        <div>
                          <div className="text-xs font-medium text-teal-700">
                            {g.organization_name}
                            {g.location ? ` · ${g.location}` : ""} · {g.agency} (FY{g.fiscal_year})
                          </div>
                          <h3 className="mt-0.5 text-base font-semibold text-navy-900">{g.title}</h3>
                        </div>
                        <div className="shrink-0 text-right">
                          <div className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800 ring-1 ring-emerald-200">
                            {fmtUSD(g.award_amount_usd)}
                          </div>
                          {g.project_url && (
                            <a
                              href={g.project_url}
                              target="_blank"
                              rel="noreferrer"
                              className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-teal-700 hover:underline"
                            >
                              {g.project_num} <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                        </div>
                      </div>
                      {(g.principal_investigators ?? []).length > 0 && (
                        <div className="mb-2 text-xs text-slate-500">
                          PI(s): {g.principal_investigators.join(", ")}
                        </div>
                      )}
                      {g.abstract_preview && (
                        <p className="text-xs leading-relaxed text-slate-600">{g.abstract_preview}</p>
                      )}
                      {(g.matched_categories ?? []).length > 0 && (
                        <div className="mt-3 rounded-lg bg-slate-50 p-3">
                          <div className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                            Suggested Starter Product Categories (Keyword Match)
                          </div>
                          <div className="flex flex-wrap gap-2">
                            {g.matched_categories.map((mc: Record<string, any>) => (
                              <span
                                key={mc.category_code}
                                className="rounded-full border border-teal-200 bg-teal-50 px-2.5 py-0.5 text-xs text-teal-900"
                              >
                                <strong>{mc.category_name}</strong>{" "}
                                <span className="text-teal-700">
                                  ({(mc.matched_keywords ?? []).join(", ")})
                                </span>
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </article>
                  ))}
                </div>
              </>
            )}
          </div>
        )}
      </main>
    </div>
  );
}

export default function SignalsPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-slate-500">Loading Signal Intelligence…</div>}>
      <SignalsContent />
    </Suspense>
  );
}
