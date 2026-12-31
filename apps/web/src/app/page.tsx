"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Activity, ArrowRight, ShieldCheck, Users } from "lucide-react";
import { api, Persona } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [loading, setLoading] = useState(true);
  const [selecting, setSelecting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listPersonas()
      .then(setPersonas)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  async function handleSelect(repCode: string) {
    setSelecting(repCode);
    setError(null);
    try {
      await api.selectPersona(repCode);
      router.push("/dashboard");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to start session");
      setSelecting(null);
    }
  }

  return (
    <div className="min-h-screen bg-gradient-to-b from-navy-900 via-navy-900 to-navy-950 text-white">
      <div className="mx-auto max-w-6xl px-6 py-10 md:py-12">
        <header className="mb-8 flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
          <div className="flex items-center gap-4">
            <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl bg-teal-600 shadow-lg ring-4 ring-teal-500/20">
              <Activity className="h-9 w-9 text-white" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-4xl font-bold tracking-tight text-white md:text-5xl">
                SalesPulse
              </h1>
              <p className="mt-1 text-base font-medium text-teal-100/90 md:text-lg">
                Proactive Sales Intelligence &amp; Decision Support for Life Sciences
              </p>
            </div>
          </div>
          <div className="inline-flex items-center gap-2 rounded-full bg-navy-800/80 px-4 py-2 text-xs font-medium text-teal-100 ring-1 ring-teal-500/30">
            <ShieldCheck className="h-4 w-4 text-teal-400" aria-hidden="true" />
            Independent Synthetic Demo (USD) · No Account Required
          </div>
        </header>

        <section className="mb-8 max-w-3xl">
          <h2 className="text-2xl font-semibold tracking-tight text-white md:text-3xl">
            Turn purchasing history into prioritized, explainable sales actions.
          </h2>
          <p className="mt-2.5 text-base leading-relaxed text-slate-300">
            Select a fictional sales representative below to explore an isolated customer portfolio
            spanning 1,000 synthetic life sciences accounts, 250 products, and 36 months of B2B
            transactions.
          </p>
        </section>

        {error && (
          <div className="mb-6 rounded-lg border border-rose-400/40 bg-rose-950/60 px-4 py-3 text-sm text-rose-100">
            {error}
          </div>
        )}

        {loading ? (
          <div className="grid gap-5 md:grid-cols-2">
            {[0, 1, 2, 3].map((i) => (
              <div key={i} className="h-44 animate-pulse rounded-2xl bg-navy-800/60" />
            ))}
          </div>
        ) : (
          <div className="grid gap-5 md:grid-cols-2">
            {personas.map((p) => (
              <button
                key={p.rep_code}
                type="button"
                disabled={selecting !== null}
                onClick={() => handleSelect(p.rep_code)}
                className="group flex flex-col justify-between rounded-2xl border border-slate-700/70 bg-white/5 p-6 text-left transition hover:border-teal-400/70 hover:bg-white/10 focus:outline-none focus:ring-2 focus:ring-teal-400 disabled:opacity-60"
              >
                <div>
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <span className="text-xs font-medium uppercase tracking-wider text-teal-300">
                        {p.rep_code}
                      </span>
                      <h3 className="mt-1 text-xl font-semibold text-white">{p.name}</h3>
                      <p className="text-sm font-medium text-slate-200">{p.specialization}</p>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-full bg-navy-800 px-3 py-1 text-xs font-medium text-slate-100">
                      <Users className="h-3.5 w-3.5 text-teal-400" aria-hidden="true" />
                      {p.assigned_customers} accounts
                    </span>
                  </div>
                  <p className="mt-3 text-sm leading-relaxed text-slate-300">{p.bio}</p>
                </div>

                <div className="mt-5 flex items-center gap-1.5 text-sm font-medium text-teal-300 group-hover:text-teal-200">
                  <span>{selecting === p.rep_code ? "Opening workspace…" : "Open portfolio"}</span>
                  <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" />
                </div>
              </button>
            ))}
          </div>
        )}

        <footer className="mt-14 flex flex-col gap-3 border-t border-slate-800 pt-6 text-xs leading-relaxed text-slate-400 sm:flex-row sm:items-center sm:justify-between">
          <p>
            SalesPulse is an independent predictive sales intelligence demonstration using synthetic
            life sciences data and publicly available transactional data. It is not affiliated with
            any former employer and does not contain proprietary company or customer information.
          </p>
          <div className="flex shrink-0 flex-wrap gap-4">
            <a
              href="/signals?tab=nih"
              className="font-medium text-teal-300 underline-offset-4 hover:text-teal-200 hover:underline"
            >
              Live NIH Grant Explorer →
            </a>
            <a
              href="/benchmark"
              className="font-medium text-teal-300 underline-offset-4 hover:text-teal-200 hover:underline"
            >
              UCI Benchmark Lab (GBP) →
            </a>
          </div>
        </footer>
      </div>
    </div>
  );
}
