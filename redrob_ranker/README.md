# Redrob Hackathon — Intelligent Candidate Discovery & Ranking

Rule-based, gate-then-score candidate ranker for the Senior AI Engineer
(Founding Team) JD. No hosted LLM calls, no GPU, no network at ranking
time — a small, explainable scorer over structured + free-text features.

## Setup

```bash
pip install -r requirements.txt
```

(Standard library only for the ranker itself — `pandas`/`numpy` aren't
required by `rank.py`. `requirements.txt` is included for completeness /
in case you extend the scorer.)

## Reproduce the submission

```bash
python rank.py --candidates ./candidates.jsonl --out ./submission.csv
```

Also accepts a gzipped file directly:

```bash
python rank.py --candidates ./candidates.jsonl.gz --out ./submission.csv
```

Runtime: ~30s on a single CPU core for the full 100K pool (measured; well
under the 5-minute budget). Memory: streams the file line-by-line and only
ever holds two bounded max-100 heaps in memory, so peak RAM is a small
constant, not a function of pool size.

Validate before submitting:

```bash
python validate_submission.py ./submission.csv
```

## Architecture: Gate → Score → Rank

```
candidates.jsonl
      │
      ▼
 features.py        raw candidate → normalized feature dict
      │              (skill trust-scoring, title/career text signals,
      │               honeypot checks, all in one place so scoring and
      │               reasoning never drift from what was actually parsed)
      ▼
 gating.py           hard JD disqualifiers + honeypot exclusion
      │              (consulting-only career, pure-research-only career,
      │               CV/speech/robotics-only, honeypot profiles)
      ▼
 scoring.py          weighted composite fit score × behavioral modifier
      │              (title/role fit, skill corroboration, production
      │               depth, experience/seniority fit, location fit,
      │               then multiplied by an availability modifier)
      ▼
 reasoning.py         fact-grounded reasoning string per candidate
      │              (only asserts what's in `feat`; tone follows rank band)
      ▼
 rank.py             bounded top-100 heap selection, deterministic
                      tie-break, CSV write, self-check
```

### Why this design, and what it's defending against

- **Compute constraints rule out per-candidate LLM calls at 100K scale**
  within 5 minutes CPU-only with no network — so this is a transparent,
  fast, rule-based scorer over engineered features, not a wrapped API call.
  That's also what's actually defensible in the Stage 5 interview.

- **Skill-claim corroboration, not keyword counting.** `features.py`'s
  `_skill_trust()` discounts a claimed skill proficiency against
  `duration_months` and, where available, the candidate's own
  `skill_assessment_scores`. A candidate claiming "expert" in ten AI
  skills with near-zero tenure and no assessment backing scores barely
  above a bare keyword mention. This directly targets the keyword-stuffer
  trap called out in the JD and confirmed in the sample data (see
  `CAND_0000001` in `sample_candidates.json`: title "Backend Engineer",
  career history literally says "mostly data engineering, with some
  adjacent ML exposure," yet lists 15+ "advanced/expert" AI skills whose
  `skill_assessment_scores` sit at 38–53/100 — the corroboration check
  catches exactly this gap).

- **Gates before scores.** The JD states explicit hard disqualifiers
  ("we will not move forward") — pure-research-only careers,
  consulting-only careers, CV/speech/robotics-only backgrounds. These are
  gates (candidate removed from the pool entirely), not score penalties,
  because a disqualifier isn't "less good," it's "not this role."

- **Honeypots are excluded, not down-ranked.** The dataset's honeypot tell
  (per the JD footer and `redrob_signals_doc.md`) is "expert" proficiency
  claimed with near-zero actual use. `features.py` flags any profile with
  3+ such skills, or a single career stint longer than the candidate's
  total claimed experience, as a honeypot and drops it from the ranking
  pool outright — the goal is a 0% honeypot rate in the top 100, not
  merely staying under the 10% Stage-3 cutoff.

- **Behavioral availability is a multiplier, not a fit dimension.** Per
  the JD: "a perfect-on-paper candidate who hasn't logged in for 6 months
  and has a 5% recruiter response rate is, for hiring purposes, not
  actually available." Being unavailable can meaningfully hurt a score;
  being highly available can only nudge it up slightly — availability
  doesn't make someone more qualified, it just determines whether a
  qualified person is currently reachable. See `BEHAVIORAL_MODIFIER_MIN/MAX`
  in `jd_config.py`.

- **Deterministic tie-breaking end-to-end.** The bounded heap in
  `rank.py` and the final sort both use `(score desc, candidate_id asc)`
  — and critically, the tie-break is re-applied *after* rounding scores
  to 4 decimals, not before, since rounding can merge two distinct raw
  scores into an apparent tie.

## Files

| File | Purpose |
|---|---|
| `jd_config.py` | Every JD requirement, disqualifier, weight, and threshold, transcribed with traceability back to `job_description.docx` |
| `features.py` | Raw candidate JSON → normalized feature dict, incl. skill-trust scoring and honeypot detection |
| `gating.py` | Hard disqualifier gates |
| `scoring.py` | Weighted composite score + behavioral modifier |
| `reasoning.py` | Fact-grounded reasoning text generation |
| `rank.py` | CLI entrypoint / pipeline orchestration |
| `smoke_test.py` | Quick correctness check on a small sample before a real run |

## Known limitations / honest caveats

- The scorer is keyword/phrase-based for text signals (`PRODUCTION_SYSTEM_SIGNALS`,
  `NLP_IR_ESCAPE_HATCH`, etc. in `jd_config.py`), not a learned embedding
  similarity — a candidate who describes the same work in unusual language
  may be under-scored. This is a deliberate compute-budget trade-off, not
  an oversight; documented here so it can be defended honestly at Stage 5
  rather than discovered there.
- `cv_speech_robotics_only` and `pure_research_only` gates are necessarily
  approximate (inferred from title/industry text, not ground truth career
  intent) — they're written to require fairly strong, unambiguous evidence
  before excluding someone, to avoid false-gating a legitimate applied
  researcher who happened to describe their work in academic language.
- Component weights (`jd_config.WEIGHTS`) reflect our reading of the JD's
  emphasis (skill corroboration and title/role fit weighted highest,
  location lowest) — reasonable people could weight these differently;
  the weights are isolated in one place specifically so they're easy to
  interrogate and adjust.
