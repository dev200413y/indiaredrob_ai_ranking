"""
gating.py
=========
Hard gates. A candidate that fails a gate is removed from the ranking pool
entirely (never appears in the top 100), rather than merely scored low.
This mirrors the JD's own language: "we will not move forward" is a hard
no, not a soft preference -- and honeypots have to be excluded outright to
keep the Stage-3 honeypot rate at 0%, not just under the 10% cutoff.

Each gate function returns (passes: bool, reason: str | None).
"""


def gate_honeypot(feat):
    if feat["is_honeypot"]:
        return False, "honeypot profile: " + "; ".join(feat["honeypot_reasons"])
    return True, None


def gate_consulting_only(feat):
    if feat["consulting_only"]:
        return False, "entire career history is at services/consulting firms with no product-company experience"
    return True, None


def gate_pure_research(feat):
    if feat["pure_research_only"]:
        return False, "career history is entirely academic/research roles with no production deployment"
    return True, None


def gate_cv_speech_robotics_only(feat):
    if feat["cv_speech_robotics_only"]:
        return False, "primary expertise is computer vision / speech / robotics with no NLP or IR exposure"
    return True, None


ALL_GATES = [
    gate_honeypot,
    gate_consulting_only,
    gate_pure_research,
    gate_cv_speech_robotics_only,
]


def apply_gates(feat):
    """Returns (eligible: bool, failure_reasons: list[str])."""
    reasons = []
    for gate in ALL_GATES:
        ok, reason = gate(feat)
        if not ok:
            reasons.append(reason)
    return (len(reasons) == 0), reasons
