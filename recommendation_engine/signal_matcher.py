"""Zero-cost, explainable life-sciences signal-to-product matcher & Seed & Grow scorer.

Shared between:
- Option A: Synthetic external trigger events inside rep portfolios
- Option B: Live read-only NIH RePORTER v2 grant abstracts

Design guarantees:
- 100% deterministic and auditable (no paid LLM calls, no hallucinated matches).
- Every matched product category includes the exact keywords that triggered it.
- Seed & Grow score (0-100) is explicitly a business heuristic, NOT a probability.
"""

from __future__ import annotations

import re
from typing import Any

# Curated life-sciences ontology: category_code -> (display_name, sticky_consumable_weight, keywords)
CATEGORY_ONTOLOGY: dict[str, tuple[str, float, list[str]]] = {
    "antibodies_antigens": (
        "Antibodies & Antigens",
        0.95,
        [
            "antibody", "antibodies", "antigen", "oncology", "cancer", "tumor",
            "immunotherapy", "car-t", "immunoassay", "biomarker", "monoclonal",
            "polyclonal", "checkpoint", "cytokine", "western blot", "ihc", "elisa",
        ],
    ),
    "diagnostic_reagents": (
        "Diagnostic Reagents",
        0.92,
        [
            "diagnostic", "assay", "reagent", "pcr", "qpcr", "rt-pcr", "elisa",
            "biomarker", "screening", "detection", "biosensor", "multiplex",
            "point-of-care", "clinical test", "master mix", "buffer",
        ],
    ),
    "diagnostic_membranes": (
        "Diagnostic Membranes",
        0.88,
        [
            "lateral flow", "membrane", "nitrocellulose", "rapid test",
            "strip test", "point-of-care", "cellulose acetate", "diagnostic pad",
        ],
    ),
    "cell_culture": (
        "Cell Culture Supplies",
        0.93,
        [
            "cell culture", "stem cell", "organoid", "primary cell", "mammalian cell",
            "car-t", "cancer", "oncology", "tumor", "in vitro", "tissue",
            "cell line", "media", "serum-free", "differentiation", "crispr",
        ],
    ),
    "sample_prep": (
        "Sample Preparation Supplies",
        0.85,
        [
            "extraction", "sample prep", "dna", "rna", "mrna", "genomics",
            "sequencing", "ngs", "transcriptomic", "proteomic", "nucleic acid",
            "lysis", "spin column", "magnetic bead", "purification", "biopsy",
        ],
    ),
    "lab_consumables": (
        "Laboratory Consumables",
        0.78,
        [
            "high-throughput", "screening", "pipette", "microplate", "tube",
            "bench", "laboratory", "workflow", "crispr", "assay", "pcr",
            "genomics", "sequencing", "new lab", "molecular",
        ],
    ),
    "bioprocess": (
        "Bioprocess Materials",
        0.96,
        [
            "bioprocess", "bioreactor", "scale-up", "manufacturing", "gmp",
            "upstream", "downstream", "protein a", "biologics", "mab",
            "viral vector", "gene therapy", "cell therapy", "series a", "vaccine",
        ],
    ),
    "filtration": (
        "Filtration Products",
        0.80,
        [
            "filtration", "filter", "sterile", "clarification", "bioprocess",
            "scale-up", "manufacturing", "tangential flow", "syringe filter",
            "membrane", "particulate", "water quality", "environmental",
        ],
    ),
    "chromatography": (
        "Chromatography Consumables",
        0.90,
        [
            "chromatography", "hplc", "lc-ms", "mass spec", "mass spectrometry",
            "metabolomics", "proteomics", "analytical", "separation", "column",
            "small molecule", "pharmacokinetics", "peptide", "lipidomics",
        ],
    ),
    "analytical_chem": (
        "Analytical Chemistry Supplies",
        0.76,
        [
            "analytical", "chemistry", "calibration", "standard", "titration",
            "spectrophotometer", "spectroscopy", "qc", "quality control",
            "chemical", "metabolite", "compound", "formulation",
        ],
    ),
    "microbiology": (
        "Microbiology Products",
        0.82,
        [
            "microbiology", "microbial", "bacteria", "bacterial", "pathogen",
            "infectious", "antimicrobial", "amr", "agar", "broth", "epidemiology",
            "public health", "biosafety", "microbiome", "surveillance",
        ],
    ),
    "water_purification": (
        "Lab Water Purification Consumables",
        0.74,
        [
            "water purification", "ultrapure", "water quality", "ro membrane",
            "deionization", "facility", "expansion", "new lab", "cleanroom",
            "analytical", "hplc", "lc-ms",
        ],
    ),
    "industrial_testing": (
        "Industrial Testing Products",
        0.77,
        [
            "industrial", "qc", "quality control", "environmental", "residue",
            "contaminant", "particulate", "water quality", "inspection",
            "safety testing", "food safety", "wastewater", "soil",
        ],
    ),
}

TRIGGER_WEIGHTS: dict[str, float] = {
    "government_grant": 0.92,
    "funding_round": 0.95,
    "clinical_milestone": 0.85,
    "new_lab_launch": 0.82,
    "facility_expansion": 0.78,
    "publication_breakthrough": 0.65,
}

EARLY_STAGE_SCORES: dict[str, float] = {
    "Small": 1.0,
    "Mid-Market": 0.55,
    "Enterprise": 0.15,
}


def match_signal_to_categories(
    text: str,
    max_categories: int = 3,
) -> list[dict[str, Any]]:
    """Match free text (grant title/abstract/headline) to product categories with keyword proof.

    Returns up to ``max_categories`` matches sorted by keyword hit count.
    Never fabricates matches when no keywords appear.
    """
    normalized = f" {re.sub(r'[^a-z0-9-]+', ' ', (text or '').lower())} "
    if not normalized.strip():
        return []

    matches: list[dict[str, Any]] = []
    for cat_code, (cat_name, stickiness, keywords) in CATEGORY_ONTOLOGY.items():
        hit_keywords: list[str] = []
        for kw in keywords:
            if f" {kw} " in normalized or (len(kw) >= 5 and kw in normalized):
                hit_keywords.append(kw)
        if hit_keywords:
            # Deduplicate preserving order
            uniq = list(dict.fromkeys(hit_keywords))
            matches.append(
                {
                    "category_code": cat_code,
                    "category_name": cat_name,
                    "stickiness": stickiness,
                    "matched_keywords": uniq[:5],
                    "match_count": len(uniq),
                }
            )

    matches.sort(key=lambda m: (-int(m["match_count"]), -float(m["stickiness"])))
    return matches[:max_categories]


def compute_seed_and_grow_score(
    org_size: str | None,
    signal_type: str,
    award_amount_usd: float | None,
    matched_categories: list[dict[str, Any]],
    whitespace_ratio: float = 0.75,
) -> tuple[float, str, dict[str, float]]:
    """Compute transparent 0-100 'Seed & Grow' small-lab prioritization heuristic.

    Weights:
    - 40% Early-stage bonus (Small=1.0, Mid-Market=0.55, Enterprise=0.15)
    - 30% Trigger magnitude (event type + log-scaled award/funding size)
    - 20% Protocol stickiness (recurring consumable nature of matched categories)
    - 10% Whitespace (fraction of matched categories not yet purchased)
    """
    early = EARLY_STAGE_SCORES.get(org_size or "Mid-Market", 0.50)

    base_trig = TRIGGER_WEIGHTS.get(signal_type, 0.65)
    if award_amount_usd and award_amount_usd > 0:
        # Scale smoothly from $100k (~0.5) to $5M+ (1.0)
        import math

        amt_norm = max(0.35, min(1.0, (math.log10(max(award_amount_usd, 10_000.0)) - 4.5) / 2.2))
        trig = 0.45 * base_trig + 0.55 * amt_norm
    else:
        trig = base_trig

    if matched_categories:
        stickiness = sum(float(c.get("stickiness", 0.75)) for c in matched_categories) / len(
            matched_categories
        )
    else:
        stickiness = 0.55

    whitespace = max(0.0, min(1.0, whitespace_ratio))
    raw = 100.0 * (0.40 * early + 0.30 * trig + 0.20 * stickiness + 0.10 * whitespace)
    score = round(raw, 1)

    if score >= 75.0:
        tier = "High Potential Seed"
    elif score >= 58.0:
        tier = "Emerging Growth"
    else:
        tier = "Standard Opportunity"

    components = {
        "early_stage_bonus": round(early, 3),
        "trigger_magnitude": round(trig, 3),
        "protocol_stickiness": round(stickiness, 3),
        "whitespace": round(whitespace, 3),
    }
    return score, tier, components
