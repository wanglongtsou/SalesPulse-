"""Module 5 — Market Basket Analysis (FP-Growth Association Rules)."""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
from mlxtend.frequent_patterns import association_rules, fpgrowth
from mlxtend.preprocessing import TransactionEncoder


def mine_association_rules(
    lines_df: pd.DataFrame,
    ref_date: date,
    min_support: float = 0.002,
    min_confidence: float = 0.08,
    min_lift: float = 1.15,
    max_rules: int = 200,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Mine pair-wise complementary product rules from completed orders up to ``ref_date``.

    Disclosure: association rule confidence is an observed conditional frequency,
    NOT a calibrated probability of future customer purchase.
    """
    limitations = (
        "Association rule confidence is an observed co-occurrence frequency, "
        "not a causal effect or calibrated purchase probability."
    )
    hist = lines_df.loc[
        (lines_df["order_date"] <= ref_date) & (~lines_df["is_return"]) & (lines_df["quantity"] > 0)
    ]
    baskets_series = hist.groupby("sales_order_id")["product_id"].apply(lambda s: sorted(set(s.tolist())))
    total_orders = int(len(baskets_series))
    multi = [b for b in baskets_series.tolist() if len(b) >= 2]
    if total_orders < 20 or len(multi) < 10:
        return pd.DataFrame(), {
            "rules_count": 0,
            "total_orders": total_orders,
            "multi_item_orders": len(multi),
            "top_lift": 0.0,
            "limitations": limitations,
        }

    te = TransactionEncoder()
    te_arr = te.fit(baskets_series.tolist()).transform(baskets_series.tolist())
    basket_mat = pd.DataFrame(te_arr, columns=te.columns_)

    freq = fpgrowth(basket_mat, min_support=min_support, use_colnames=True, max_len=2)
    if freq.empty:
        return pd.DataFrame(), {
            "rules_count": 0,
            "total_orders": total_orders,
            "multi_item_orders": len(multi),
            "top_lift": 0.0,
            "limitations": limitations,
        }

    rules = association_rules(freq, metric="confidence", min_threshold=min_confidence)
    rules = rules.loc[
        (rules["lift"] >= min_lift)
        & (rules["antecedents"].apply(len) == 1)
        & (rules["consequents"].apply(len) == 1)
    ].copy()
    if rules.empty:
        return pd.DataFrame(), {
            "rules_count": 0,
            "total_orders": total_orders,
            "multi_item_orders": len(multi),
            "top_lift": 0.0,
            "limitations": limitations,
        }

    rules["antecedent_product_id"] = rules["antecedents"].apply(lambda s: int(next(iter(s))))
    rules["consequent_product_id"] = rules["consequents"].apply(lambda s: int(next(iter(s))))
    rules["support_count"] = (rules["support"] * total_orders).round().astype(int)
    rules = rules.sort_values(["lift", "support_count"], ascending=False).head(max_rules)

    out = rules[
        ["antecedent_product_id", "consequent_product_id", "support", "confidence", "lift", "support_count"]
    ].reset_index(drop=True)
    meta = {
        "total_orders": total_orders,
        "multi_item_orders": len(multi),
        "min_support": min_support,
        "min_confidence": min_confidence,
        "min_lift": min_lift,
        "rules_count": int(len(out)),
        "top_lift": round(float(out["lift"].max()), 3) if not out.empty else 0.0,
        "limitations": limitations,
    }
    return out, meta
