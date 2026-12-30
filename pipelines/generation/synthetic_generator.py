"""Independently generated synthetic B2B life sciences distributor dataset.

Produces realistic, reproducible CSV + Parquet artifacts under
``data/raw/synthetic/`` (or ``data/reference/ci_fixture/`` for CI).

Key integrity guarantees:
- Exact customer counts, representative assignments, and industry allocation matrix
  read from ``config/synthetic.yaml``.
- Coherent customer-level purchasing cadence, category preferences, co-purchase
  bundles, seasonality, growth/decline drift, delays, dormancy, returns, and
  cancellations.
- Restricted latent parameters & injected behavioral events are written ONLY to
  ``simulation_ground_truth.parquet`` / ``.csv`` and never merged into commercial
  customer or transaction tables.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

COMPANY_PREFIXES = [
    "Alder", "Apex", "Beacon", "Bridgewater", "Cascade", "Cedar", "Clearview",
    "Coastal", "Crestline", "Evergreen", "Harbor", "Highland", "Keystone",
    "Lakeview", "Landmark", "Meridian", "Northgate", "Oakridge", "Pacific",
    "Pinnacle", "Redwood", "Riverbend", "Seaboard", "Summit", "Trident",
    "Valley", "Vanguard", "Westbridge", "Willow", "Granite", "Sterling", "Harborview",
]

INDUSTRY_NOUNS: dict[str, list[str]] = {
    "academia": [
        "University BioLab", "Research Institute", "State Genomics Center",
        "Medical School Core", "Molecular Sciences Dept", "Life Sciences College",
    ],
    "pharma_biotech": [
        "Therapeutics", "Biopharma", "Biosciences", "Biologics",
        "Molecular Pharma", "BioDiscovery Labs",
    ],
    "diagnostics_mfg": [
        "Diagnostics", "Assay Systems", "In Vitro Tech", "BioTest Mfg",
        "Molecular Assays", "Diagnostic Solutions",
    ],
    "hospitals_clinical": [
        "Medical Center Lab", "Clinical Pathology", "Regional Hospital",
        "Health System Lab", "Reference Diagnostics", "Clinical Core Lab",
    ],
    "gov_public_health": [
        "Public Health Lab", "State Testing Agency", "Regional Health Bureau",
        "Municipal BioLab", "Environmental Health Dept", "Epidemiology Center",
    ],
    "industrial_testing": [
        "Analytical Testing", "Quality Labs", "Industrial Inspection",
        "Process Testing Group", "Materials Lab", "Environmental QA",
    ],
    "dealers_distributors": [
        "Scientific Supply", "Lab Distribution", "BioSupply Partners",
        "Regional Lab Supply", "Technical Distributors", "Apex Lab Wholesale",
    ],
    "other": [
        "Applied Science Group", "Specialty Labs", "Contract Analytics",
        "BioConsulting Lab", "Independent Testing", "Technical Ventures",
    ],
}

PRODUCT_TEMPLATES: dict[str, list[str]] = {
    "diagnostic_reagents": [
        "Lateral Flow Assay Buffer", "ELISA Substrate Solution", "PCR Master Mix",
        "Wash Buffer Concentrate", "Conjugate Diluent", "Blocking Solution",
    ],
    "antibodies_antigens": [
        "Monoclonal Capture Antibody", "Polyclonal Detection Antibody", "Recombinant Antigen",
        "Secondary HRP Conjugate", "Control Serum Standard", "Biotinylated Antibody",
    ],
    "diagnostic_membranes": [
        "Nitrocellulose Membrane Roll", "Cellulose Acetate Pad", "Sample Absorbent Pad",
        "Conjugate Release Pad", "Glass Fiber Filter Pad", "Backing Card Sheet",
    ],
    "filtration": [
        "Syringe Filter 0.22um", "Vacuum Bottle-Top Filter", "Sterile Capsule Filter",
        "Depth Filtration Cartridge", "PTFE Vent Filter", "Membrane Disc Filter",
    ],
    "sample_prep": [
        "Nucleic Acid Extraction Kit", "Spin Column Purification Set", "Magnetic Bead Prep Kit",
        "Homogenization Tube Pack", "Lysis Buffer Reagent", "Desalting Cartridge",
    ],
    "lab_consumables": [
        "Low-Retention Pipette Tips", "Microcentrifuge Tubes 1.5mL", "Deep-Well Plate 96",
        "Conical Centrifuge Tubes 50mL", "Nitrile Exam Gloves Box", "Cryogenic Vial Pack",
    ],
    "cell_culture": [
        "Basal Growth Medium", "Serum-Free Supplement", "Cell Culture Flask T75",
        "Multi-Well Tissue Plate", "Dissociation Reagent", "Phosphate Buffered Saline",
    ],
    "bioprocess": [
        "Single-Use Bioreactor Bag", "Protein A Affinity Resin", "Tangential Flow Cassette",
        "Sterile Tubing Assembly", "Bioprocess Media Powder", "Harvest Clarification Filter",
    ],
    "chromatography": [
        "C18 Analytical HPLC Column", "Ion Exchange Guard Column", "Mobile Phase Solvent",
        "Autosampler Vial Kit", "SPE Extraction Cartridge", "GPC Size-Exclusion Column",
    ],
    "analytical_chem": [
        "Calibration Standard Mix", "Volumetric Reagent Solution", "pH Buffer Reference Set",
        "Titration Indicator Pack", "Spectrophotometer Cuvette Box", "Conductivity Standard",
    ],
    "microbiology": [
        "Selective Agar Plate Pack", "Tryptic Soy Broth", "Biological Indicator Strip",
        "Sterile Swab Collection Kit", "Environmental Monitoring Plate", "Colony Counting Grid",
    ],
    "water_purification": [
        "RO Membrane Cartridge", "Deionization Polishing Pack", "UV Lamp Replacement",
        "Final Sterile Filter 0.2um", "Pre-Treatment Carbon Filter", "TOC Sensor Cartridge",
    ],
    "industrial_testing": [
        "Water Quality Test Strip", "Particulate Sampling Filter", "Process QC Reagent Kit",
        "Microbial Limit Test Kit", "Chemical Residue Assay", "Surface ATP Swab Pack",
    ],
}

CADENCE_DAYS: dict[str, tuple[float, float]] = {
    "monthly": (30.0, 0.22),
    "quarterly": (91.0, 0.24),
    "semiannual": (182.0, 0.25),
    "annual": (360.0, 0.22),
    "irregular": (68.0, 0.72),
    "one_time": (9999.0, 0.0),
}

# Realistic complementary product category bundles for multi-product baskets
COMPLEMENTARY_BUNDLES: list[list[str]] = [
    ["diagnostic_reagents", "diagnostic_membranes", "antibodies_antigens"],
    ["sample_prep", "lab_consumables", "filtration"],
    ["cell_culture", "filtration", "lab_consumables"],
    ["chromatography", "analytical_chem", "sample_prep"],
    ["bioprocess", "filtration", "cell_culture"],
    ["microbiology", "lab_consumables", "water_purification"],
    ["industrial_testing", "filtration", "analytical_chem"],
]


def load_config(config_path: Path) -> dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as fh:
        data: dict[str, Any] = yaml.safe_load(fh)
    return data


def _generate_products(
    cfg: dict[str, Any], rng: np.random.Generator, total_products: int
) -> pd.DataFrame:
    categories = cfg["product_categories"]
    base_total = sum(int(c["count"]) for c in categories)
    scale = total_products / base_total

    counts: list[int] = [max(2, round(int(c["count"]) * scale)) for c in categories]
    diff = total_products - sum(counts)
    idx = 0
    while diff != 0:
        if diff > 0:
            counts[idx % len(counts)] += 1
            diff -= 1
        elif counts[idx % len(counts)] > 2:
            counts[idx % len(counts)] -= 1
            diff += 1
        idx += 1

    rows: list[dict[str, Any]] = []
    prod_num = 1
    for cat, count in zip(categories, counts, strict=True):
        code = cat["code"]
        templates = PRODUCT_TEMPLATES[code]
        p_lo, p_hi = float(cat["price_range"][0]), float(cat["price_range"][1])
        m_lo, m_hi = float(cat["margin_range"][0]), float(cat["margin_range"][1])
        for i in range(count):
            tmpl = templates[i % len(templates)]
            variant = f"Series {chr(65 + (i // len(templates)) % 6)}{100 + ((prod_num * 7) % 899)}"
            sku = f"SP-{code[:3].upper()}-{prod_num:04d}"
            price = round(float(np.exp(rng.uniform(np.log(p_lo), np.log(p_hi)))), 2)
            margin = round(float(rng.uniform(m_lo, m_hi)), 4)
            cost = round(price * (1.0 - margin), 2)
            rows.append(
                {
                    "product_code": f"PROD-{prod_num:04d}",
                    "sku": sku,
                    "name": f"{tmpl} ({variant})",
                    "description": f"Synthetic {cat['name'].lower()} item for B2B laboratory workflows.",
                    "category_code": code,
                    "category_name": cat["name"],
                    "subcategory": tmpl,
                    "list_price": price,
                    "unit_cost": cost,
                    "gross_margin_pct": margin,
                    "currency": cfg["dataset"]["currency"],
                    "is_consumable": bool(cat["consumable"]),
                    "is_available": bool(rng.random() > 0.025),
                    "market_applications": cat["name"],
                }
            )
            prod_num += 1
    return pd.DataFrame(rows)


def _generate_customers(
    cfg: dict[str, Any],
    rng: np.random.Generator,
    ci_fixture: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    regions = [r["code"] for r in cfg["regions"]]
    period_start = date.fromisoformat(cfg["dataset"]["period_start"])
    period_end = date.fromisoformat(cfg["dataset"]["period_end"])
    industries = cfg["industries"]

    # Build exact allocation matrix (scaled proportionally only for CI fixture)
    alloc_rows: list[tuple[str, str]] = []
    if not ci_fixture:
        for ind in industries:
            for rep_code, cnt in ind["allocations"].items():
                alloc_rows.extend([(ind["code"], rep_code)] * int(cnt))
    else:
        target = int(cfg["ci_fixture"]["total_customers"])
        raw_total = sum(sum(ind["allocations"].values()) for ind in industries)
        for ind in industries:
            for rep_code, cnt in ind["allocations"].items():
                scaled = max(1, round(int(cnt) * target / raw_total))
                alloc_rows.extend([(ind["code"], rep_code)] * scaled)
        while len(alloc_rows) > target:
            alloc_rows.pop()
        while len(alloc_rows) < target:
            alloc_rows.append(("academia", "REP-01"))

    ind_map = {ind["code"]: ind for ind in industries}
    used_names: set[str] = set()
    cust_rows: list[dict[str, Any]] = []
    truth_rows: list[dict[str, Any]] = []

    for i, (ind_code, rep_code) in enumerate(alloc_rows, start=1):
        ind_cfg = ind_map[ind_code]
        nouns = INDUSTRY_NOUNS[ind_code]
        while True:
            prefix = COMPANY_PREFIXES[int(rng.integers(0, len(COMPANY_PREFIXES)))]
            noun = nouns[int(rng.integers(0, len(nouns)))]
            suffix = "" if i <= 320 else f" {chr(65 + (i % 26))}{i % 10}"
            name = f"{prefix} {noun}{suffix}"
            if name not in used_names:
                used_names.add(name)
                break

        region = regions[int(rng.integers(0, len(regions)))]
        org_size = str(rng.choice(["Small", "Mid-Market", "Enterprise"], p=[0.42, 0.40, 0.18]))
        size_mult = {"Small": 0.72, "Mid-Market": 1.0, "Enterprise": 1.65}[org_size]

        # Most accounts pre-exist the window; ~16% onboard during the 36 months
        if rng.random() < 0.84:
            created = period_start - timedelta(days=int(rng.integers(30, 1400)))
            active_start = period_start
        else:
            offset = int(rng.integers(30, 900))
            created = period_start + timedelta(days=offset)
            active_start = created

        cw = ind_cfg["cadence_weights"]
        cadence_names = list(cw.keys())
        cadence_probs = np.array(list(cw.values()), dtype=float)
        cadence_probs /= cadence_probs.sum()
        latent_cadence = str(rng.choice(cadence_names, p=cadence_probs))

        # Assign behavioral events for realistic variation & evaluation ground truth
        event_roll = rng.random()
        if latent_cadence == "one_time":
            event_type = "none"
            transition_date: date | None = None
            growth_rate = 0.0
        elif event_roll < 0.11:
            event_type = "growth"
            transition_date = period_start + timedelta(days=int(rng.integers(220, 820)))
            growth_rate = float(rng.uniform(0.35, 0.95))
        elif event_roll < 0.21:
            event_type = "decline"
            transition_date = period_start + timedelta(days=int(rng.integers(260, 860)))
            growth_rate = float(rng.uniform(-0.62, -0.28))
        elif event_roll < 0.29:
            event_type = "inactive"
            transition_date = period_start + timedelta(days=int(rng.integers(360, 900)))
            growth_rate = -1.0
        elif event_roll < 0.36:
            event_type = "delay"
            transition_date = period_end - timedelta(days=int(rng.integers(45, 160)))
            growth_rate = 0.0
        else:
            event_type = "none"
            transition_date = None
            growth_rate = float(rng.normal(0.03, 0.08))

        cust_code = f"CUST-{i:04d}"
        cust_rows.append(
            {
                "customer_code": cust_code,
                "company_name": name,
                "industry_code": ind_code,
                "industry_name": ind_cfg["name"],
                "region_code": region,
                "country": "United States",
                "org_size": org_size,
                "account_created_date": created.isoformat(),
                "assigned_rep_code": rep_code,
                "status": "active",  # observable status only; never leak latent inactivity
            }
        )
        truth_rows.append(
            {
                "customer_code": cust_code,
                "latent_cadence": latent_cadence,
                "latent_growth_rate": round(growth_rate, 4),
                "behavior_event_type": event_type,
                "transition_date": transition_date.isoformat() if transition_date else None,
                "active_start": active_start.isoformat(),
                "size_mult": round(size_mult, 3),
                "discount_sensitivity": round(float(rng.uniform(0.0, 0.14)), 4),
            }
        )

    return pd.DataFrame(cust_rows), pd.DataFrame(truth_rows)


def _generate_transactions(
    cfg: dict[str, Any],
    customers_df: pd.DataFrame,
    truth_df: pd.DataFrame,
    products_df: pd.DataFrame,
    rng: np.random.Generator,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    period_start = date.fromisoformat(cfg["dataset"]["period_start"])
    period_end = date.fromisoformat(cfg["dataset"]["period_end"])
    cancel_rate = float(cfg["targets"]["cancellation_rate"])
    return_line_rate = float(cfg["targets"]["return_line_rate"])
    currency = cfg["dataset"]["currency"]

    ind_map = {ind["code"]: ind for ind in cfg["industries"]}
    cat_products: dict[str, list[dict[str, Any]]] = {}
    for rec in products_df.to_dict("records"):
        cat_products.setdefault(rec["category_code"], []).append(rec)

    truth_map = {r["customer_code"]: r for r in truth_df.to_dict("records")}

    orders: list[dict[str, Any]] = []
    lines: list[dict[str, Any]] = []
    order_seq = 1
    line_seq = 1

    # Small price inflation step at mid-window (Jan 2025 & Jan 2026)
    def price_multiplier(d: date) -> float:
        if d >= date(2026, 1, 1):
            return 1.06
        if d >= date(2025, 1, 1):
            return 1.03
        return 1.0

    for cust in customers_df.to_dict("records"):
        cust_code = cust["customer_code"]
        ind_cfg = ind_map[cust["industry_code"]]
        tr = truth_map[cust_code]
        cadence = tr["latent_cadence"]
        event_type = tr["behavior_event_type"]
        trans_date = date.fromisoformat(tr["transition_date"]) if tr["transition_date"] else None
        active_start = date.fromisoformat(tr["active_start"])
        size_mult = float(tr["size_mult"])
        disc_sens = float(tr["discount_sensitivity"])
        seasonality = ind_cfg["seasonality"]
        pref_cats = ind_cfg["preferred_categories"]

        # Build customer's preferred core product portfolio (4 to 14 SKUs)
        n_core = int(rng.integers(4, 15))
        pool: list[dict[str, Any]] = []
        for cat_code in pref_cats:
            pool.extend(cat_products.get(cat_code, []))
        # Mix in 1 complementary bundle
        bundle = COMPLEMENTARY_BUNDLES[int(rng.integers(0, len(COMPLEMENTARY_BUNDLES)))]
        for b_cat in bundle:
            pool.extend(cat_products.get(b_cat, [])[:3])
        # Deduplicate while preserving order
        seen_sku: set[str] = set()
        unique_pool = []
        for p in pool:
            if p["sku"] not in seen_sku:
                seen_sku.add(p["sku"])
                unique_pool.append(p)
        core_indices = rng.choice(
            len(unique_pool), size=min(n_core, len(unique_pool)), replace=False
        )
        core_products = [unique_pool[int(k)] for k in core_indices]

        # Generate order dates across realistic account ordering streams
        # (e.g. multiple lab benches/departments inside Mid-Market/Enterprise accounts)
        order_dates: list[date] = []
        if cadence == "one_time":
            span = max(1, (period_end - active_start).days)
            order_dates.append(active_start + timedelta(days=int(rng.integers(0, span))))
        else:
            n_streams = {"Small": 2, "Mid-Market": 3, "Enterprise": 4}[cust["org_size"]]
            if cadence in {"semiannual", "annual"}:
                n_streams = max(1, n_streams - 1)
            mean_gap, cv = CADENCE_DAYS[cadence]
            for _stream in range(n_streams):
                cust_gap = max(10.0, mean_gap * float(rng.uniform(0.72, 1.28)))
                cur = active_start + timedelta(
                    days=int(rng.integers(0, min(60, max(1, int(cust_gap)))))
                )
                while cur <= period_end:
                    if event_type == "inactive" and trans_date and cur >= trans_date:
                        break
                    season_factor = float(seasonality[cur.month - 1])
                    gap_scale = 1.0 / max(0.65, season_factor)
                    if event_type == "decline" and trans_date and cur >= trans_date:
                        gap_scale *= 1.45
                    elif event_type == "growth" and trans_date and cur >= trans_date:
                        gap_scale *= 0.80
                    elif event_type == "delay" and trans_date and cur >= trans_date:
                        gap_scale *= 2.15

                    order_dates.append(cur)
                    sigma = max(0.12, cv)
                    mu = np.log(max(6.0, cust_gap * gap_scale)) - 0.5 * (sigma**2)
                    step_days = max(4, int(round(rng.lognormal(mu, sigma))))
                    cur = cur + timedelta(days=step_days)
            order_dates.sort()

        avg_lines = float(ind_cfg["avg_order_lines"])
        val_scale = float(ind_cfg["order_value_scale"]) * size_mult

        for od in order_dates:
            if od < period_start or od > period_end:
                continue
            is_cancelled = bool(rng.random() < cancel_rate)
            n_lines = max(1, min(9, int(rng.poisson(avg_lines - 1.0)) + 1))

            # Pick anchor product + correlated products from core portfolio
            selected: list[dict[str, Any]] = []
            probs = np.linspace(1.8, 0.5, len(core_products))
            probs /= probs.sum()
            chosen_idx = rng.choice(
                len(core_products), size=min(n_lines, len(core_products)), replace=False, p=probs
            )
            for ci in chosen_idx:
                selected.append(core_products[int(ci)])

            # Occasional cross-category discovery / substitution
            if rng.random() < 0.22 and len(selected) < n_lines:
                extra_cat = str(rng.choice(bundle))
                candidates = cat_products.get(extra_cat, [])
                if candidates:
                    selected.append(candidates[int(rng.integers(0, len(candidates)))])

            qty_mult = val_scale
            if event_type == "growth" and trans_date and od >= trans_date:
                qty_mult *= 1.0 + max(0.2, float(tr["latent_growth_rate"]))
            elif event_type == "decline" and trans_date and od >= trans_date:
                qty_mult *= max(0.35, 1.0 + float(tr["latent_growth_rate"]))

            order_code = f"ORD-{order_seq:06d}"
            order_seq += 1
            hour = int(rng.integers(8, 18))
            minute = int(rng.integers(0, 60))
            order_ts = datetime(od.year, od.month, od.day, hour, minute, tzinfo=UTC)

            gross_total = 0.0
            disc_total = 0.0
            net_total = 0.0
            cost_total = 0.0
            pm = price_multiplier(od)

            order_line_codes: list[str] = []
            for prod in selected:
                base_qty = max(1, int(round(rng.lognormal(np.log(max(1.2, 2.8 * qty_mult)), 0.55))))
                if cust["industry_code"] == "dealers_distributors":
                    base_qty = max(2, int(round(base_qty * 1.45)))
                unit_price = round(float(prod["list_price"]) * pm, 2)
                unit_cost = round(float(prod["unit_cost"]) * (1.0 + (pm - 1.0) * 0.7), 2)
                disc_pct = 0.0
                if base_qty >= 8 or rng.random() < 0.28:
                    disc_pct = round(min(0.22, float(rng.uniform(0.02, 0.08 + disc_sens))), 4)
                gross = round(base_qty * unit_price, 2)
                net = round(gross * (1.0 - disc_pct), 2)
                disc = round(gross - net, 2)

                l_code = f"LIN-{line_seq:07d}"
                line_seq += 1
                order_line_codes.append(l_code)
                lines.append(
                    {
                        "line_code": l_code,
                        "order_code": order_code,
                        "customer_code": cust_code,
                        "sku": prod["sku"],
                        "quantity": base_qty,
                        "unit_price": unit_price,
                        "discount_pct": disc_pct,
                        "gross_sales": gross,
                        "net_sales": net,
                        "unit_cost": unit_cost,
                        "is_return": False,
                        "original_line_code": None,
                    }
                )
                gross_total += gross
                disc_total += disc
                net_total += net
                cost_total += round(base_qty * unit_cost, 2)

                # Simulate partial/full return line on completed orders
                if not is_cancelled and rng.random() < return_line_rate:
                    ret_qty = -max(1, int(rng.integers(1, base_qty + 1)))
                    ret_gross = round(ret_qty * unit_price, 2)
                    ret_net = round(ret_gross * (1.0 - disc_pct), 2)
                    ret_code = f"LIN-{line_seq:07d}"
                    line_seq += 1
                    lines.append(
                        {
                            "line_code": ret_code,
                            "order_code": order_code,
                            "customer_code": cust_code,
                            "sku": prod["sku"],
                            "quantity": ret_qty,
                            "unit_price": unit_price,
                            "discount_pct": disc_pct,
                            "gross_sales": ret_gross,
                            "net_sales": ret_net,
                            "unit_cost": unit_cost,
                            "is_return": True,
                            "original_line_code": l_code,
                        }
                    )
                    gross_total += ret_gross
                    net_total += ret_net
                    cost_total += round(ret_qty * unit_cost, 2)

            orders.append(
                {
                    "order_code": order_code,
                    "customer_code": cust_code,
                    "order_date": od.isoformat(),
                    "order_timestamp": order_ts.isoformat(),
                    "status": "cancelled" if is_cancelled else "completed",
                    "is_cancellation": is_cancelled,
                    "currency": currency,
                    "gross_sales": round(gross_total, 2),
                    "discount_amount": round(disc_total, 2),
                    "net_sales": round(net_total, 2),
                    "total_cost": round(cost_total, 2),
                    "delivery_status": "cancelled" if is_cancelled else "delivered",
                    "country": "United States",
                }
            )

    return pd.DataFrame(orders), pd.DataFrame(lines)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def generate_synthetic_dataset(
    config_path: Path,
    output_dir: Path,
    seed: int | None = None,
    ci_fixture: bool = False,
) -> dict[str, Any]:
    """Generate all synthetic dataset artifacts reproducibly and return summary metadata."""
    cfg = load_config(config_path)
    use_seed = (
        seed
        if seed is not None
        else int(cfg["ci_fixture"]["seed"] if ci_fixture else cfg["dataset"]["seed"])
    )
    rng = np.random.default_rng(use_seed)

    total_products = int(
        cfg["ci_fixture"]["total_products"] if ci_fixture else cfg["targets"]["total_products"]
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    reps_df = pd.DataFrame(cfg["representatives"])
    products_df = _generate_products(cfg, rng, total_products)
    customers_df, truth_df = _generate_customers(cfg, rng, ci_fixture=ci_fixture)
    orders_df, lines_df = _generate_transactions(cfg, customers_df, truth_df, products_df, rng)

    tables = {
        "representatives": reps_df,
        "products": products_df,
        "customers": customers_df,
        "sales_orders": orders_df,
        "order_line_items": lines_df,
        "simulation_ground_truth": truth_df,
    }
    checksums: dict[str, str] = {}
    for name, df in tables.items():
        pq_path = output_dir / f"{name}.parquet"
        csv_path = output_dir / f"{name}.csv"
        df.to_parquet(pq_path, index=False)
        df.to_csv(csv_path, index=False)
        checksums[f"{name}.parquet"] = _sha256_file(pq_path)

    manifest = {
        "dataset_code": cfg["ci_fixture"]["code"] if ci_fixture else cfg["dataset"]["code"],
        "version": cfg["ci_fixture"]["version"] if ci_fixture else cfg["dataset"]["version"],
        "currency": cfg["dataset"]["currency"],
        "seed": use_seed,
        "period_start": cfg["dataset"]["period_start"],
        "period_end": cfg["dataset"]["period_end"],
        "reference_date": cfg["dataset"]["reference_date"],
        "is_ci_fixture": ci_fixture,
        "row_counts": {k: int(len(v)) for k, v in tables.items()},
        "checksums": checksums,
        "generated_at": datetime.now(UTC).isoformat(),
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate SalesPulse synthetic life sciences data.")
    parser.add_argument("--config", type=Path, default=Path("config/synthetic.yaml"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/synthetic"))
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--ci-fixture", action="store_true")
    args = parser.parse_args()

    out_dir = Path("data/reference/ci_fixture") if args.ci_fixture else args.output_dir
    manifest = generate_synthetic_dataset(
        config_path=args.config,
        output_dir=out_dir,
        seed=args.seed,
        ci_fixture=args.ci_fixture,
    )
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
