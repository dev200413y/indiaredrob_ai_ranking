"""
scoring.py
==========
Turns a feature dict (from features.py) into a composite score in [0, 1],
plus a breakdown of components so reasoning.py can explain the number
honestly instead of writing generic praise.

score = (weighted sum of fit components) * behavioral_availability_modifier

The multiplier design is deliberate: availability doesn't make someone more
qualified, but unavailability makes an otherwise-qualified person not
practically hireable right now. That asymmetry is why it's a modifier on
top of fit, not a fifth additive fit component (see jd_config.WEIGHTS docstring).
"""
import jd_config as cfg


def score_title_role_fit(feat):
    if feat["strong_title"]:
        base = 0.85
    elif feat["adjacent_title"]:
        base = 0.45
    else:
        base = 0.15
    # production-system language in career history nudges this up --
    # someone whose title is generic but who clearly built ranking/search/
    # recommendation systems is closer to what the JD describes than the
    # title alone suggests.
    prod_bonus = min(0.15, feat["production_signal_count"] * 0.04)
    if feat["framework_enthusiast_hit"]:
        base *= 0.5
    return min(1.0, base + prod_bonus)


def score_skill_corroboration(feat):
    cats = feat["category_scores"]
    weights = {"embeddings_retrieval": 0.32, "vector_db_hybrid_search": 0.28,
               "python": 0.14, "eval_frameworks": 0.26}
    total = sum(cats[c]["score"] * w for c, w in weights.items())
    nice_bonus = 0.03 * sum(1 for hit in feat["nice_to_have_hits"].values() if hit)
    if feat["github_activity_score"] > 50:
        nice_bonus += 0.05
    elif feat["github_activity_score"] > 20:
        nice_bonus += 0.02
    return min(1.0, total + min(0.15, nice_bonus))


def score_production_depth(feat):
    # Signals of having actually shipped a ranking/retrieval/rec system,
    # independent of whether the current title says so.
    sig = min(1.0, feat["production_signal_count"] / 4.0)
    
    if feat["management_or_architecture_only"]:
        sig *= 0.3
        
    tenure_quality = 1.0 - min(0.5, feat["hopper_ratio"])  # title-chasing penalty, capped
    return round(0.75 * sig + 0.25 * tenure_quality, 4)


def score_experience_seniority_fit(feat):
    yoe = feat["yoe"]
    lo, hi = cfg.IDEAL_MIN_YOE, cfg.IDEAL_MAX_YOE
    if lo <= yoe <= hi:
        band_score = 1.0
    elif yoe < lo:
        band_score = max(0.0, 1.0 - (lo - yoe) * 0.18)
    else:
        band_score = max(0.0, 1.0 - (yoe - hi) * 0.10)
    return round(band_score, 4)


def score_location_logistics_fit(feat):
    if feat["primary_loc"]:
        base = 1.0
    elif feat["welcome_city"]:
        base = 0.75
    elif feat["in_india"]:
        base = 0.55
    else:
        base = 0.25  # outside India: JD says case-by-case, no visa sponsorship
    if feat["willing_relocate"]:
        base = min(1.0, base + 0.15)
    return round(base, 4)


COMPONENT_FUNCS = {
    "title_role_fit": score_title_role_fit,
    "skill_corroboration": score_skill_corroboration,
    "production_depth": score_production_depth,
    "experience_seniority_fit": score_experience_seniority_fit,
    "location_logistics_fit": score_location_logistics_fit,
}


def behavioral_modifier(feat):
    """Multiplicative availability modifier, bounded by cfg.BEHAVIORAL_MODIFIER_*."""
    m = 1.0

    # Recency of activity -- the single strongest "are they actually
    # reachable right now" signal.
    days = feat["days_since_active"]
    if days <= 14:
        m *= 1.05
    elif days <= 30:
        m *= 1.0
    elif days <= 90:
        m *= 0.90
    elif days <= 180:
        m *= 0.75
    else:
        m *= 0.55

    if feat["applications_submitted_30d"] > 0 or feat["saved_by_recruiters_30d"] > 0:
        m *= 1.05

    if not feat["open_to_work"]:
        m *= 0.85

    rr = feat["recruiter_response_rate"]
    m *= (0.7 + 0.3 * min(1.0, rr / 0.5))  # response rate >=0.5 gives full credit

    notice = feat["notice_period_days"]
    if notice is not None:
        if notice <= cfg.NOTICE_PREFERRED_DAYS:
            pass
        elif notice <= cfg.NOTICE_ACCEPTABLE_DAYS:
            m *= 0.95
        else:
            m *= 0.85

    icr = feat["interview_completion_rate"]
    if icr is not None and icr < 0.5:
        m *= 0.9

    oar = feat["offer_acceptance_rate"]
    if oar is not None and 0.0 <= oar < 0.2:
        m *= 0.85

    if not (feat["verified_email"] and feat["verified_phone"]):
        m *= 0.97

    return max(cfg.BEHAVIORAL_MODIFIER_MIN, min(cfg.BEHAVIORAL_MODIFIER_MAX, m))


def score_candidate(feat):
    components = {name: fn(feat) for name, fn in COMPONENT_FUNCS.items()}
    base = sum(components[name] * cfg.WEIGHTS[name] for name in components)
    modifier = behavioral_modifier(feat)
    final = round(base * modifier, 6)
    return final, components, modifier
