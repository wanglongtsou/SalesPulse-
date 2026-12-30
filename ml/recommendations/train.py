"""Module 6 — Next-Best-Product Cross-Selling Recommendations.

Compares:
1. Global popularity baseline.
2. Item-to-item cosine co-purchase + popularity hybrid.

Strictly excludes previously purchased products from cross-sell candidates.
Evaluated chronologically with Precision@5, Recall@5, NDCG@5, HitRate@5, Coverage.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd


def _ndcg_at_k(hits: list[int], k: int) -> float:
    dcg = sum(h / np.log2(i + 2) for i, h in enumerate(hits[:k]))
    ideal = sum(1.0 / np.log2(i + 2) for i in range(min(sum(hits), k)))
    return float(dcg / ideal) if ideal > 0 else 0.0


def build_and_evaluate_recommendations(
    lines_df: pd.DataFrame,
    ref_date: date,
    eval_ref_date: date,
    top_k: int = 5,
    horizon_days: int = 90,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Evaluate popularity vs co-purchase hybrid on held-out future purchases & score live."""
    pos = lines_df.loc[(~lines_df["is_return"]) & (lines_df["quantity"] > 0)].copy()

    def _fit_co_purchase(df_hist: pd.DataFrame) -> tuple[dict[int, int], dict[int, dict[int, float]], dict[int, set[int]]]:
        pop = df_hist.groupby("product_id")["customer_id"].nunique().to_dict()
        purchased = df_hist.groupby("customer_id")["product_id"].apply(set).to_dict()
        # Order co-occurrence counts
        order_prods = df_hist.groupby("sales_order_id")["product_id"].apply(lambda s: sorted(set(s.tolist())))
        co: dict[int, dict[int, float]] = {}
        item_cnt: dict[int, int] = {}
        for basket in order_prods:
            for p in basket:
                item_cnt[p] = item_cnt.get(p, 0) + 1
            for i in range(len(basket)):
                a = basket[i]
                co_a = co.setdefault(a, {})
                for j in range(len(basket)):
                    if i == j:
                        continue
                    b = basket[j]
                    co_a[b] = co_a.get(b, 0.0) + 1.0
        # Cosine similarity
        sim: dict[int, dict[int, float]] = {}
        for a, nbrs in co.items():
            da = np.sqrt(item_cnt.get(a, 1))
            sim[a] = {b: cnt / (da * np.sqrt(item_cnt.get(b, 1))) for b, cnt in nbrs.items()}
        return pop, sim, purchased

    def _recommend_for_customer(
        cid: int,
        pop: dict[int, int],
        sim: dict[int, dict[int, float]],
        purchased: dict[int, set[int]],
        use_hybrid: bool,
    ) -> list[tuple[int, float, int | None]]:
        owned = purchased.get(cid, set())
        max_pop = max(pop.values()) if pop else 1
        scores: dict[int, float] = {}
        origin: dict[int, int] = {}
        if use_hybrid and owned:
            for a in owned:
                for b, sv in sim.get(a, {}).items():
                    if b in owned:
                        continue
                    if sv > scores.get(b, -1.0):
                        origin[b] = a
                    scores[b] = scores.get(b, 0.0) + sv
            # Light popularity blend for cold-tail tie breaking
            for p, cnt in pop.items():
                if p not in owned:
                    scores[p] = scores.get(p, 0.0) + 0.12 * (cnt / max_pop)
        else:
            for p, cnt in pop.items():
                if p not in owned:
                    scores[p] = cnt / max_pop
        ranked = sorted(scores.items(), key=lambda x: -x[1])[:top_k]
        return [(pid, round(float(sc), 4), origin.get(pid)) for pid, sc in ranked]

    # Chronological evaluation at eval_ref_date -> (eval_ref_date, eval_ref_date + 90d]
    hist_ev = pos.loc[pos["order_date"] <= eval_ref_date]
    fut_end = eval_ref_date + timedelta(days=horizon_days)
    fut_ev = pos.loc[(pos["order_date"] > eval_ref_date) & (pos["order_date"] <= fut_end)]
    pop_ev, sim_ev, pur_ev = _fit_co_purchase(hist_ev)

    eval_truth: dict[int, set[int]] = {}
    for cid, grp in fut_ev.groupby("customer_id"):
        new_items = set(grp["product_id"].tolist()) - pur_ev.get(int(cid), set())
        if new_items:
            eval_truth[int(cid)] = new_items

    def _eval_strategy(use_hybrid: bool) -> dict[str, float]:
        precs, recs, ndcgs, hits_any = [], [], [], []
        rec_items: set[int] = set()
        for cid, truth_set in eval_truth.items():
            ranked = [r[0] for r in _recommend_for_customer(cid, pop_ev, sim_ev, pur_ev, use_hybrid)]
            rec_items.update(ranked)
            h = [1 if p in truth_set else 0 for p in ranked]
            precs.append(sum(h) / top_k)
            recs.append(sum(h) / len(truth_set))
            ndcgs.append(_ndcg_at_k(h, top_k))
            hits_any.append(1.0 if sum(h) > 0 else 0.0)
        catalog_size = max(1, len(pop_ev))
        return {
            f"precision_at_{top_k}": round(float(np.mean(precs)), 4) if precs else 0.0,
            f"recall_at_{top_k}": round(float(np.mean(recs)), 4) if recs else 0.0,
            f"ndcg_at_{top_k}": round(float(np.mean(ndcgs)), 4) if ndcgs else 0.0,
            f"hit_rate_at_{top_k}": round(float(np.mean(hits_any)), 4) if hits_any else 0.0,
            "catalog_coverage": round(len(rec_items) / catalog_size, 4),
        }

    pop_metrics = _eval_strategy(use_hybrid=False)
    hyb_metrics = _eval_strategy(use_hybrid=True)
    use_hybrid_live = hyb_metrics[f"ndcg_at_{top_k}"] >= pop_metrics[f"ndcg_at_{top_k}"]

    # Live recommendations at ref_date
    hist_live = pos.loc[pos["order_date"] <= ref_date]
    pop_l, sim_l, pur_l = _fit_co_purchase(hist_live)
    rec_rows = []
    for cid in sorted(pur_l.keys()):
        recs = _recommend_for_customer(int(cid), pop_l, sim_l, pur_l, use_hybrid_live)
        for rank, (pid, sc, orig) in enumerate(recs, start=1):
            rec_rows.append(
                {
                    "customer_id": int(cid),
                    "originating_product_id": orig,
                    "recommended_product_id": pid,
                    "rec_type": "cross_sell",
                    "rank": rank,
                    "score": sc,
                    "score_type": "hybrid_cosine_popularity" if use_hybrid_live else "popularity",
                    "explanation": (
                        "Frequently co-purchased with products already in this customer's order history "
                        "(similarity score, not a purchase probability)."
                        if use_hybrid_live and orig is not None
                        else "Popular catalog item not yet purchased by this customer."
                    ),
                }
            )

    report = {
        "module": "next_best_product",
        "eval_ref_date": eval_ref_date.isoformat(),
        "eval_customers_with_new_purchases": len(eval_truth),
        "selected_model": "hybrid_cosine_popularity" if use_hybrid_live else "popularity_baseline",
        "models": {
            "popularity_baseline": pop_metrics,
            "hybrid_cosine_popularity": hyb_metrics,
        },
        "limitations": (
            "Similarity and hybrid scores are ranking signals, not calibrated purchase probabilities. "
            "Previously purchased products are excluded from cross-sell recommendations."
        ),
    }
    return pd.DataFrame(rec_rows), report
