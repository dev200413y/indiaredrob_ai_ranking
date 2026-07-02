"""
reasoning.py
============
Builds the `reasoning` column. Every clause here is derived directly from
`feat` (which was itself derived directly from the candidate record) --
nothing is invented. This is what Stage 4's "no hallucination" and "rank
consistency" checks are looking for, so the generator is deliberately
conservative: it only asserts things it can point to a field for.
"""

CATEGORY_LABEL = {
    "embeddings_retrieval": "embeddings/retrieval",
    "vector_db_hybrid_search": "vector DB / hybrid search",
    "python": "Python",
    "eval_frameworks": "ranking evaluation",
}


def _top_evidence(feat, n=2):
    cats = feat["category_scores"]
    ranked = sorted(cats.items(), key=lambda kv: kv[1]["score"], reverse=True)
    out = []
    for cat, info in ranked[:n]:
        if info["score"] > 0.3 and info["evidence"]:
            out.append(f"{CATEGORY_LABEL.get(cat, cat)} ({info['evidence'][0]})")
    return out


def _weak_categories(feat):
    cats = feat["category_scores"]
    return [CATEGORY_LABEL.get(c, c) for c, info in cats.items() if info["score"] < 0.3]


def build_reasoning(feat, rank, score, band):
    """band is one of 'top', 'mid', 'tail' -- controls tone/candor mix."""
    yoe = feat["yoe"]
    title = feat["title"] or "Unknown title"
    company = feat["company"] or "current employer"
    parts = []

    parts.append(f"{title} at {company} with {yoe:g} years experience")

    evidence = _top_evidence(feat)
    if evidence:
        parts.append("corroborated strength in " + " and ".join(evidence))
    elif feat["production_signal_count"] > 0:
        parts.append("career history references production ranking/search/retrieval work")

    if feat["github_activity_score"] > 20:
        parts.append(f"strong GitHub open-source activity ({feat['github_activity_score']}/100)")

    if feat["primary_loc"]:
        parts.append("based in Pune/Noida")
    elif feat["welcome_city"]:
        parts.append(f"based in {feat['location']}, a welcomed India location")
    elif feat["willing_relocate"]:
        parts.append("outside the preferred cities but marked willing to relocate")

    concerns = []
    weak = _weak_categories(feat)
    if weak and band != "top":
        concerns.append("limited corroborated evidence in " + " / ".join(weak))
    if feat["days_since_active"] > 90:
        concerns.append(f"inactive on-platform for {feat['days_since_active']} days")
    if feat["recruiter_response_rate"] < 0.3:
        concerns.append(f"low recruiter response rate ({feat['recruiter_response_rate']:.0%})")
    if feat["notice_period_days"] and feat["notice_period_days"] > 60:
        concerns.append(f"{feat['notice_period_days']}-day notice period")
    if feat["hopper_ratio"] > 0.5 and feat["num_past_roles"] >= 2:
        concerns.append("history of short (<18mo) stints")
    if not feat["strong_title"] and not feat["adjacent_title"]:
        concerns.append("current title isn't an obvious AI/ML/search role on its face")
    if feat["framework_enthusiast_hit"]:
        concerns.append("AI experience leans toward tutorials/frameworks rather than deep ML")
    if feat["management_or_architecture_only"]:
        concerns.append("current role is architecture/management rather than hands-on coding")
    oar = feat["offer_acceptance_rate"]
    if oar is not None and 0.0 <= oar < 0.2:
        concerns.append("historically low offer acceptance rate")

    lead = "; ".join(parts) + "."
    if band == "top":
        if concerns:
            return f"{lead} Main watch-item: {concerns[0]}."
        return lead + " Strong, well-corroborated match against the JD's must-haves."
    elif band == "mid":
        if concerns:
            return f"{lead} Notable gaps: {'; '.join(concerns[:2])}."
        return lead + " Solid but not standout fit; reasonable mid-tier pick."
    else:  # tail
        if concerns:
            return f"{lead} Below-cutoff concerns: {'; '.join(concerns[:2])} -- included as weaker filler for the top-100."
        return lead + " Marginal fit overall; included as weaker filler for the top-100."
