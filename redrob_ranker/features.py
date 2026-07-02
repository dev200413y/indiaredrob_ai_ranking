"""
features.py
===========
Pure functions: raw candidate dict -> normalized feature dict.
No scoring decisions live here, only extraction/normalization, so that
gating.py and scoring.py can both consume the same feature set and
reasoning.py can quote the same numbers it was scored on (no drift between
what we score and what we say in the reasoning column).
"""
import datetime as _dt
import re

import jd_config as cfg

_WORD_RE = re.compile(r"[a-z0-9\+\#\.\-/&@]+")


def _norm(s):
    return (s or "").strip().lower()


def _contains_any(text_lower, phrases):
    """Whole-phrase substring match on a lowercased blob (good enough for
    short multi-word marketing/skill phrases; avoids pulling in a heavier
    tokenizer for what's essentially a controlled vocabulary lookup)."""
    return any(p in text_lower for p in phrases)


def _count_any(text_lower, phrases):
    return sum(1 for p in phrases if p in text_lower)


def extract_features(cand, as_of_date=None):
    as_of_date = as_of_date or _dt.date(2026, 7, 2)

    profile = cand.get("profile", {})
    career = cand.get("career_history", []) or []
    skills = cand.get("skills", []) or []
    signals = cand.get("redrob_signals", {}) or {}

    title_lower = _norm(profile.get("current_title"))
    company_lower = _norm(profile.get("current_company"))
    country_lower = _norm(profile.get("country"))
    location_lower = _norm(profile.get("location"))
    summary_lower = _norm(profile.get("summary"))
    headline_lower = _norm(profile.get("headline"))

    career_descs = " ".join(_norm(ch.get("description")) for ch in career)
    career_titles = [_norm(ch.get("title")) for ch in career]
    career_companies = [_norm(ch.get("company")) for ch in career]
    career_industries = [_norm(ch.get("industry")) for ch in career]

    text_blob = " ".join([summary_lower, headline_lower, career_descs, title_lower])

    # ---- skill claim structures -------------------------------------------------
    skill_assessment = {
        _norm(k): v for k, v in (signals.get("skill_assessment_scores") or {}).items()
    }
    parsed_skills = []
    for s in skills:
        name_l = _norm(s.get("name"))
        parsed_skills.append({
            "name": name_l,
            "raw_name": s.get("name"),
            "proficiency": _norm(s.get("proficiency")),
            "endorsements": s.get("endorsements") or 0,
            "duration_months": s.get("duration_months"),
            "assessed_score": skill_assessment.get(name_l),
        })

    # ---- must-have category coverage, with corroboration -----------------------
    # For each JD must-have category we check: (a) is there textual/keyword
    # evidence anywhere (skills list OR free text), and (b) is that evidence
    # corroborated by tenure (duration_months) and/or a Redrob assessment
    # score that's consistent with the claimed proficiency. Uncorroborated
    # keyword presence counts for much less than corroborated presence --
    # this is the direct countermeasure to the keyword-stuffer trap.
    category_scores = {}
    for cat, phrases in cfg.MUST_HAVE_SKILL_CATEGORIES.items():
        best = 0.0
        evidence = []
        for sk in parsed_skills:
            if any(p in sk["name"] for p in phrases):
                trust = _skill_trust(sk)
                if trust > best:
                    best = trust
                    evidence = [sk["raw_name"]]
        # free-text-only mentions (candidate discusses it in career history but
        # didn't list it as a formal skill, or vice versa) contribute a small
        # flat amount -- real but unverified signal.
        text_hit = _contains_any(text_blob, phrases)
        if text_hit and best < 0.35:
            best = max(best, 0.35)
            if not evidence:
                evidence = ["(mentioned in career history / summary)"]
        category_scores[cat] = {"score": best, "evidence": evidence}

    nice_to_have_hits = {
        cat: _count_any(text_blob, phrases) > 0
        for cat, phrases in cfg.NICE_TO_HAVE_SKILL_CATEGORIES.items()
    }

    # ---- title / role fit --------------------------------------------------
    strong_title = _contains_any(title_lower, cfg.STRONG_TITLE_KEYWORDS)
    adjacent_title = _contains_any(title_lower, cfg.ADJACENT_TITLE_KEYWORDS)
    management_or_architecture_only = _contains_any(title_lower, cfg.MANAGEMENT_ARCHITECTURE_TITLES)
    production_signal_count = _count_any(text_blob, cfg.PRODUCTION_SYSTEM_SIGNALS)
    framework_enthusiast_hit = _contains_any(text_blob, cfg.FRAMEWORK_TUTORIAL_SIGNALS)

    # ---- experience & seniority ---------------------------------------------
    yoe = profile.get("years_of_experience") or 0.0
    career_months_sum = sum(ch.get("duration_months") or 0 for ch in career)

    # tenure-hopping: roles (excluding current) shorter than 18 months, as a
    # fraction of total past roles -- proxy for the JD's "title-chaser" flag.
    past_roles = [ch for ch in career if not ch.get("is_current")]
    short_stints = sum(1 for ch in past_roles if (ch.get("duration_months") or 999) < 18)
    hopper_ratio = (short_stints / len(past_roles)) if past_roles else 0.0

    # ---- disqualifier checks --------------------------------------------------
    all_companies = set(career_companies) | {company_lower}
    all_companies.discard("")
    consulting_only = bool(all_companies) and all_companies.issubset(cfg.CONSULTING_ONLY_COMPANIES)

    research_markers_hit = any(
        m in title_lower or any(m in t for t in career_titles) for m in cfg.PURE_RESEARCH_TITLE_MARKERS
    )
    all_industries_research = bool(career_industries) and all(
        any(marker in ind for marker in cfg.PURE_RESEARCH_INDUSTRY_MARKERS) for ind in career_industries if ind
    )
    pure_research_only = research_markers_hit and all_industries_research

    cv_speech_robotics_hit = _contains_any(text_blob, cfg.CV_SPEECH_ROBOTICS_ONLY_MARKERS)
    nlp_ir_escape = _contains_any(text_blob, cfg.NLP_IR_ESCAPE_HATCH)
    cv_speech_robotics_only = cv_speech_robotics_hit and not nlp_ir_escape

    # ---- location / logistics --------------------------------------------------
    in_india = country_lower == "india"
    primary_loc = in_india and any(c in location_lower for c in cfg.PRIMARY_LOCATIONS)
    welcome_city = in_india and any(c in location_lower for c in cfg.WELCOME_INDIA_CITIES)
    willing_relocate = bool(signals.get("willing_to_relocate"))

    # ---- honeypot detection --------------------------------------------------
    honeypot_reasons = []
    expert_low_dur = [
        sk for sk in parsed_skills
        if sk["proficiency"] == "expert"
        and (sk["duration_months"] is not None)
        and sk["duration_months"] < cfg.HONEYPOT_EXPERT_NO_DURATION_MONTHS
    ]
    if len(expert_low_dur) >= cfg.HONEYPOT_EXPERT_NO_DURATION_COUNT:
        honeypot_reasons.append(
            f"{len(expert_low_dur)} skills marked 'expert' with under "
            f"{cfg.HONEYPOT_EXPERT_NO_DURATION_MONTHS} months of use"
        )

    max_single_stint = max((ch.get("duration_months") or 0 for ch in career), default=0)
    if max_single_stint > (yoe * 12 + cfg.HONEYPOT_DURATION_TOLERANCE_MONTHS):
        honeypot_reasons.append(
            f"a single role lasted {max_single_stint} months but total experience is only {yoe} years"
        )

    for ch in career:
        try:
            sd = _dt.date.fromisoformat(ch.get("start_date"))
            ed = _dt.date.fromisoformat(ch["end_date"]) if ch.get("end_date") else as_of_date
            if ed < sd:
                honeypot_reasons.append(f"role at {ch.get('company')} ends before it starts")
        except (TypeError, ValueError):
            pass

    # Overlapping full-time roles: two jobs with substantially overlapping
    # date ranges (>60 days) is not achievable for standard full-time
    # employment and the schema gives no part-time/contract flag.
    intervals = []
    for ch in career:
        try:
            sd = _dt.date.fromisoformat(ch.get("start_date"))
            ed = _dt.date.fromisoformat(ch["end_date"]) if ch.get("end_date") else as_of_date
            intervals.append((sd, ed, ch.get("company")))
        except (TypeError, ValueError):
            continue
    intervals.sort()
    for i in range(len(intervals) - 1):
        overlap_days = (intervals[i][1] - intervals[i + 1][0]).days
        if overlap_days > 60:
            honeypot_reasons.append(
                f"overlapping full-time roles at {intervals[i][2]} and {intervals[i + 1][2]} "
                f"({overlap_days} days overlap)"
            )

    salary = signals.get("expected_salary_range_inr_lpa", {})
    if salary and salary.get("min", 0) > salary.get("max", float('inf')):
        honeypot_reasons.append("expected salary min is greater than max")

    notice_period = signals.get("notice_period_days")
    if notice_period is not None and (notice_period < 0 or notice_period > 180):
        honeypot_reasons.append(f"notice period {notice_period} outside valid schema bounds")

    icr = signals.get("interview_completion_rate")
    if icr is not None and (icr < 0.0 or icr > 1.0):
        honeypot_reasons.append(f"interview completion rate {icr} outside valid bounds")

    oar = signals.get("offer_acceptance_rate")
    if oar is not None and (oar < -1.0 or oar > 1.0):
        honeypot_reasons.append(f"offer acceptance rate {oar} outside valid bounds")

    is_honeypot = len(honeypot_reasons) > 0

    # ---- behavioral / availability -----------------------------------------
    last_active_raw = signals.get("last_active_date")
    try:
        last_active = _dt.date.fromisoformat(last_active_raw) if last_active_raw else None
        days_since_active = (as_of_date - last_active).days if last_active else 9999
    except ValueError:
        days_since_active = 9999

    return {
        "candidate_id": cand.get("candidate_id"),
        "title": profile.get("current_title"),
        "company": profile.get("current_company"),
        "location": profile.get("location"),
        "country": profile.get("country"),
        "yoe": yoe,
        "category_scores": category_scores,
        "nice_to_have_hits": nice_to_have_hits,
        "strong_title": strong_title,
        "adjacent_title": adjacent_title,
        "management_or_architecture_only": management_or_architecture_only,
        "framework_enthusiast_hit": framework_enthusiast_hit,
        "production_signal_count": production_signal_count,
        "career_months_sum": career_months_sum,
        "hopper_ratio": hopper_ratio,
        "num_past_roles": len(past_roles),
        "consulting_only": consulting_only,
        "pure_research_only": pure_research_only,
        "cv_speech_robotics_only": cv_speech_robotics_only,
        "primary_loc": primary_loc,
        "welcome_city": welcome_city,
        "in_india": in_india,
        "willing_relocate": willing_relocate,
        "is_honeypot": is_honeypot,
        "honeypot_reasons": honeypot_reasons,
        "days_since_active": days_since_active,
        "open_to_work": bool(signals.get("open_to_work_flag")),
        "recruiter_response_rate": signals.get("recruiter_response_rate") or 0.0,
        "interview_completion_rate": signals.get("interview_completion_rate"),
        "offer_acceptance_rate": signals.get("offer_acceptance_rate"),
        "notice_period_days": signals.get("notice_period_days"),
        "verified_email": bool(signals.get("verified_email")),
        "verified_phone": bool(signals.get("verified_phone")),
        "applications_submitted_30d": signals.get("applications_submitted_30d") or 0,
        "profile_completeness": signals.get("profile_completeness_score") or 0.0,
        "github_activity_score": signals.get("github_activity_score") or -1,
        "saved_by_recruiters_30d": signals.get("saved_by_recruiters_30d") or 0,
        "raw_skills": parsed_skills,
    }


def _skill_trust(sk):
    """Trust-adjusted strength for a single claimed skill, in [0, 1].
    Combines claimed proficiency with corroborating evidence (tenure,
    assessment score, endorsements). A skill claimed as 'expert' with no
    duration and no assessment is barely more trustworthy than a bare
    keyword mention -- this is what keeps skill-list stuffing from working.
    """
    prof_base = {"beginner": 0.25, "intermediate": 0.5, "advanced": 0.75, "expert": 1.0}.get(
        sk["proficiency"], 0.3
    )

    dur = sk["duration_months"]
    if dur is None:
        dur_factor = 0.6  # unknown tenure -> mild discount, not a penalty
    else:
        dur_factor = min(1.0, 0.3 + dur / 36.0)  # 3 years -> full trust

    assessed = sk["assessed_score"]
    if assessed is not None:
        assessed_norm = assessed / 100.0
        # if claimed proficiency wildly outruns the actual assessed score,
        # trust collapses toward the assessed score instead of the claim.
        gap = prof_base - assessed_norm
        if gap > 0.25:
            claim_component = assessed_norm
        else:
            claim_component = (prof_base + assessed_norm) / 2.0
    else:
        claim_component = prof_base

    endorse_bonus = min(0.1, (sk["endorsements"] or 0) / 500.0)

    return max(0.0, min(1.0, claim_component * dur_factor + endorse_bonus))
