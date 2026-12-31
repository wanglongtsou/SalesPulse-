"""Reproducible generator for Phase 8 synthetic external triggers & collaborator links.

Creates ~140 simulated grants, funding rounds, clinical milestones, facility
expansions, new lab launches, and publications across all 4 rep portfolios,
computes keyword-matched starter product bundles & Seed & Grow scores using
each account's real whitespace, and links ~48 collaborator pairs.

All records are explicitly flagged ``is_synthetic=True``.
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
from sqlalchemy import Table, delete, select

from database.models import (
    Base,
    Customer,
    CustomerCollaborator,
    DatasetVersion,
    DataSource,
    ExternalSignal,
    Industry,
    OrderLineItem,
    Product,
    ProductCategory,
    RepAssignment,
    SalesOrder,
)
from database.session import get_engine, get_session_factory
from recommendation_engine.signal_matcher import (
    compute_seed_and_grow_score,
    match_signal_to_categories,
)

SIGNAL_TEMPLATES: dict[str, list[tuple[str, str, str]]] = {
    "government_grant": [
        (
            "Awarded Federal Grant for Next-Gen Oncology Biomarker Assay",
            "Research team received multi-year federal funding to develop an oncology biomarker immunoassay using monoclonal antibodies, cell culture models, and high-throughput screening workflows.",
            "Synthetic Grant Wire",
        ),
        (
            "Won Public Health Grant for Rapid Lateral Flow Diagnostic Panel",
            "Multi-site grant supporting nitrocellulose membrane lateral flow assay prototyping, multiplex PCR confirmation, and diagnostic reagent optimization.",
            "Synthetic Grant Wire",
        ),
        (
            "Received Genomics & mRNA Sample Prep Research Award",
            "Grant targets high-purity RNA extraction, NGS library sample preparation, and CRISPR functional genomics screening in primary cell lines.",
            "Synthetic Grant Wire",
        ),
        (
            "Funded for Infectious Disease & Antimicrobial Resistance Surveillance",
            "Epidemiology award focused on bacterial pathogen detection, selective agar microbiology testing, and rapid diagnostic reagent validation.",
            "Synthetic Grant Wire",
        ),
    ],
    "funding_round": [
        (
            "Closed Seed / Series A Round to Scale Biologics & Bioprocess Pipeline",
            "Fresh venture funding earmarked for single-use bioreactor scale-up, protein A purification, sterile filtration, and mammalian cell culture expansion.",
            "Synthetic Biotech Press",
        ),
        (
            "Raised Early-Stage Capital for Cancer Immunotherapy CAR-T Program",
            "Funding accelerates in vitro CAR-T cell culture, cytokine biomarker profiling, monoclonal antibody characterization, and cleanroom lab setup.",
            "Synthetic Biotech Press",
        ),
        (
            "Secured Financing for Metabolomics & LC-MS Discovery Platform",
            "Investment supports chromatography column workflows, mass spectrometry sample prep, analytical chemistry standards, and ultrapure water purification.",
            "Synthetic Biotech Press",
        ),
    ],
    "clinical_milestone": [
        (
            "Diagnostic Assay Program Advanced to Phase II Validation",
            "Clinical program enters expanded ELISA validation requiring capture antibodies, wash buffers, lateral flow membranes, and reproducible lab consumables.",
            "Synthetic Clinical Digest",
        ),
        (
            "Biologics Candidate Entered Preclinical Toxicology & PK Testing",
            "Program ramps up HPLC and LC-MS pharmacokinetics testing, peptide separation columns, calibration standards, and filtration consumables.",
            "Synthetic Clinical Digest",
        ),
    ],
    "new_lab_launch": [
        (
            "New Principal Investigator Lab Established in Molecular Oncology",
            "Newly launched academic lab outfitting benchtop molecular workflows: RNA extraction, PCR master mixes, pipette tips, cell culture plates, and antibodies.",
            "Synthetic Campus News",
        ),
        (
            "Opened Emerging Proteomics & Biomarker Core Lab",
            "Shared core facility launching mass spec proteomics, sample preparation spin columns, antibody validation, and ultrapure water purification systems.",
            "Synthetic Campus News",
        ),
    ],
    "facility_expansion": [
        (
            "Expanded QC & Analytical Chemistry Testing Suite",
            "Facility expansion adds HPLC titration, spectroscopy calibration standards, sterile filtration, and environmental residue safety testing capacity.",
            "Synthetic Industry Monitor",
        ),
        (
            "Commissioned Environmental & Water Quality Testing Wing",
            "New wing focuses on particulate sampling, microbial limit testing, water quality strips, industrial QA reagents, and lab water purification.",
            "Synthetic Industry Monitor",
        ),
    ],
    "publication_breakthrough": [
        (
            "Published High-Throughput Multiplex Screening Protocol",
            "Peer-reviewed protocol highlights reproducible 96-well immunoassay screening, diagnostic reagents, automated pipette consumables, and biomarker antibodies.",
            "Synthetic Science Feed",
        ),
    ],
}

INDUSTRY_SIGNAL_TYPES: dict[str, list[str]] = {
    "academia": ["government_grant", "new_lab_launch", "publication_breakthrough"],
    "pharma_biotech": ["funding_round", "clinical_milestone", "government_grant"],
    "diagnostics_mfg": ["clinical_milestone", "government_grant", "facility_expansion"],
    "hospitals_clinical": ["government_grant", "publication_breakthrough", "facility_expansion"],
    "gov_public_health": ["government_grant", "facility_expansion"],
    "industrial_testing": ["facility_expansion", "publication_breakthrough"],
    "dealers_distributors": ["facility_expansion"],
    "other": ["new_lab_launch", "government_grant"],
}

REL_TYPES = ["Co-PI Partner", "Sub-Award Lab", "Spinout", "Testing Partner"]


def generate_and_load_signals(
    database_url: str | None = None,
    seed: int = 42,
    target_signals: int = 140,
) -> dict[str, int]:
    """Generate and persist synthetic external signals & collaborator links idempotently."""
    rng = np.random.default_rng(seed)
    engine = get_engine(database_url)
    Base.metadata.create_all(
        engine,
        tables=[t for t in (ExternalSignal.__table__, CustomerCollaborator.__table__) if isinstance(t, Table)],
    )
    sf = get_session_factory(database_url)

    with sf() as session:
        ds = session.scalars(
            select(DataSource).where(DataSource.source_type == "synthetic").order_by(DataSource.id)
        ).first()
        if ds is None:
            raise RuntimeError("No synthetic DataSource found. Run ETL loader first.")
        dv = session.scalars(
            select(DatasetVersion)
            .where(DatasetVersion.data_source_id == ds.id)
            .order_by(DatasetVersion.id.desc())
        ).first()
        if dv is None:
            raise RuntimeError("No synthetic DatasetVersion found.")

        ref_date: date = dv.reference_date

        # Load customers with industry & rep assignment
        cust_rows = session.execute(
            select(
                Customer.id,
                Customer.company_name,
                Customer.org_size,
                Industry.code,
                RepAssignment.sales_rep_id,
            )
            .join(Industry, Industry.id == Customer.industry_id)
            .join(RepAssignment, RepAssignment.customer_id == Customer.id)
            .where(Customer.dataset_version_id == dv.id, RepAssignment.is_active.is_(True))
        ).all()

        # Load available products grouped by category code
        prod_rows = session.execute(
            select(Product.id, Product.sku, Product.name, ProductCategory.code, ProductCategory.name)
            .join(ProductCategory, ProductCategory.id == Product.category_id)
            .where(Product.dataset_version_id == dv.id, Product.is_available.is_(True))
        ).all()
        prods_by_cat: dict[str, list[dict[str, Any]]] = {}
        for pid, sku, pname, ccode, cname in prod_rows:
            prods_by_cat.setdefault(ccode, []).append(
                {"product_id": int(pid), "sku": sku, "name": pname, "category_name": cname}
            )

        # Load purchased categories & SKUs per customer for true whitespace calculation
        bought_rows = session.execute(
            select(OrderLineItem.customer_id, ProductCategory.code, OrderLineItem.product_id)
            .join(SalesOrder, SalesOrder.id == OrderLineItem.sales_order_id)
            .join(Product, Product.id == OrderLineItem.product_id)
            .join(ProductCategory, ProductCategory.id == Product.category_id)
            .where(
                OrderLineItem.dataset_version_id == dv.id,
                SalesOrder.is_cancellation.is_(False),
                OrderLineItem.is_return.is_(False),
            )
            .distinct()
        ).all()
        bought_cats: dict[int, set[str]] = {}
        bought_prods: dict[int, set[int]] = {}
        for cid, ccode, pid in bought_rows:
            if cid is None or pid is None:
                continue
            bought_cats.setdefault(int(cid), set()).add(ccode)
            bought_prods.setdefault(int(cid), set()).add(int(pid))

        # Prioritize small & mid-market labs slightly so Seed & Grow shines realistically
        weights = np.array(
            [1.6 if r[2] == "Small" else 1.1 if r[2] == "Mid-Market" else 0.7 for r in cust_rows],
            dtype=float,
        )
        weights /= weights.sum()
        n_pick = min(target_signals, len(cust_rows))
        chosen_idx = rng.choice(len(cust_rows), size=n_pick, replace=False, p=weights)

        session.execute(delete(CustomerCollaborator).where(CustomerCollaborator.dataset_version_id == dv.id))
        session.execute(delete(ExternalSignal).where(ExternalSignal.dataset_version_id == dv.id))

        signal_objs: list[dict[str, Any]] = []
        chosen_customers: list[tuple[int, str, str | None, str, int]] = []
        for seq, idx in enumerate(chosen_idx, start=1):
            cid, cname, org_size, ind_code, rep_id = cust_rows[int(idx)]
            chosen_customers.append((int(cid), str(cname), org_size, str(ind_code), int(rep_id)))

            st_options = INDUSTRY_SIGNAL_TYPES.get(ind_code, ["government_grant"])
            sig_type = str(rng.choice(st_options))
            templates = SIGNAL_TEMPLATES[sig_type]
            headline, summary, source_name = templates[int(rng.integers(0, len(templates)))]

            days_ago = int(rng.integers(3, 175))
            sig_date = ref_date - timedelta(days=days_ago)

            award_usd: float | None = None
            if sig_type == "government_grant":
                award_usd = round(float(np.exp(rng.uniform(np.log(250_000), np.log(6_500_000)))), -3)
            elif sig_type == "funding_round":
                award_usd = round(float(np.exp(rng.uniform(np.log(1_500_000), np.log(25_000_000)))), -4)

            matched_cats = match_signal_to_categories(f"{headline} {summary}", max_categories=3)
            cust_owned_cats = bought_cats.get(int(cid), set())
            cust_owned_prods = bought_prods.get(int(cid), set())

            if matched_cats:
                unbought = sum(1 for m in matched_cats if m["category_code"] not in cust_owned_cats)
                whitespace_ratio = unbought / len(matched_cats)
            else:
                whitespace_ratio = 0.5

            # Pick up to 4 starter SKUs from matched categories (preferring unpurchased items)
            starter_skus: list[dict[str, Any]] = []
            for mc in matched_cats:
                pool = prods_by_cat.get(mc["category_code"], [])
                unowned = [p for p in pool if p["product_id"] not in cust_owned_prods]
                picks = unowned if unowned else pool
                if picks:
                    choice = picks[int(rng.integers(0, len(picks)))]
                    starter_skus.append(
                        {
                            "product_id": choice["product_id"],
                            "sku": choice["sku"],
                            "name": choice["name"],
                            "category_name": choice["category_name"],
                            "is_new_to_customer": choice["product_id"] not in cust_owned_prods,
                        }
                    )
                if len(starter_skus) >= 4:
                    break

            sg_score, sg_tier, sg_components = compute_seed_and_grow_score(
                org_size=org_size,
                signal_type=sig_type,
                award_amount_usd=award_usd,
                matched_categories=matched_cats,
                whitespace_ratio=whitespace_ratio,
            )

            signal_objs.append(
                {
                    "signal_code": f"SIG-{seq:05d}",
                    "dataset_version_id": dv.id,
                    "customer_id": int(cid),
                    "signal_type": sig_type,
                    "headline": headline,
                    "summary": summary,
                    "source_name": source_name,
                    "signal_date": sig_date,
                    "award_amount_usd": Decimal(f"{award_usd:.2f}") if award_usd is not None else None,
                    "matched_categories_json": matched_cats,
                    "recommended_skus_json": starter_skus,
                    "seed_and_grow_score": sg_score,
                    "seed_and_grow_tier": sg_tier,
                    "score_components_json": sg_components,
                    "is_synthetic": True,
                }
            )

        session.bulk_insert_mappings(ExternalSignal.__mapper__, signal_objs)

        # Create collaborator network links from grant/funding/milestone accounts
        all_cust_ids = [int(r[0]) for r in cust_rows]
        small_mid_ids = [int(r[0]) for r in cust_rows if r[2] in {"Small", "Mid-Market"}]
        rep_by_cust = {int(r[0]): int(r[4]) for r in cust_rows}
        seen_pairs: set[tuple[int, int]] = set()
        collab_objs: list[dict[str, Any]] = []

        lead_candidates = [
            (s["customer_id"], s["headline"])
            for s in signal_objs
            if s["signal_type"] in {"government_grant", "funding_round", "clinical_milestone"}
        ][:45]

        for lead_id, headline in lead_candidates:
            lead_rep = rep_by_cust[lead_id]
            same_rep_pool = [cid for cid in small_mid_ids if rep_by_cust[cid] == lead_rep and cid != lead_id]
            other_pool = [cid for cid in all_cust_ids if cid != lead_id]

            n_links = 1 if rng.random() < 0.65 else 2
            for k in range(n_links):
                # 65% same-rep collaborator (actionable link), 35% cross-territory (tests anonymization!)
                id_pool = same_rep_pool if (k == 0 and same_rep_pool and rng.random() < 0.65) else other_pool
                partner_id = int(id_pool[int(rng.integers(0, len(id_pool)))])
                if (lead_id, partner_id) in seen_pairs or partner_id == lead_id:
                    continue
                seen_pairs.add((lead_id, partner_id))
                collab_objs.append(
                    {
                        "dataset_version_id": dv.id,
                        "lead_customer_id": lead_id,
                        "collaborator_customer_id": partner_id,
                        "relationship_type": REL_TYPES[int(rng.integers(0, len(REL_TYPES)))],
                        "shared_program_title": headline,
                    }
                )

        if collab_objs:
            session.bulk_insert_mappings(CustomerCollaborator.__mapper__, collab_objs)
        session.commit()

    return {"external_signals": len(signal_objs), "collaborator_links": len(collab_objs)}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Phase 8 synthetic external signals.")
    parser.add_argument("--database-url", type=str, default=None)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--count", type=int, default=140)
    args = parser.parse_args()
    out = generate_and_load_signals(
        database_url=args.database_url, seed=args.seed, target_signals=args.count
    )
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
