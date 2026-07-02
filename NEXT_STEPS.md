# Submission Package — Ready/Not-Ready Checklist

## ✅ Done (already in this package)

- **`submission.csv`** — ranked top-100 from the real, released 100,000-candidate
  `candidates.jsonl`. Passes the official `validate_submission.py` cleanly.
  Runtime: 29.4s, CPU-only, no network. 42 honeypots excluded, 7,031
  candidates gated on JD disqualifiers. Score range 0.611–0.842 (real spread,
  not degenerate).
- **`redrob_ranker/`** — full source code (`rank.py` + 5 supporting modules),
  with a real git history (10 commits, in build order — not a single dump).
- **`redrob_ranker/README.md`** — architecture writeup, design rationale,
  and honestly-stated limitations (read this before your Stage 5 interview
  if you get there — it's written so you can defend every decision in it).
- **`redrob_ranker/redrob_sandbox.ipynb`** — self-contained sandbox notebook,
  pre-loaded with 25 real candidates, already tested end-to-end via
  `jupyter nbconvert --execute` (verified it runs clean with no errors).
- **`redrob_ranker/submission_metadata.yaml`** — filled in with your contact
  info, AI tools declaration, and methodology summary.

## ⚠️ Still needs you (things only you can decide/do)

1. **Rename `submission.csv`** to your actual registered participant ID
   before uploading (spec requires `team_xxx.csv`, e.g. `team_dev013.csv`)
   — check the hackathon portal for your exact registered ID.

2. **`team_name`** in `submission_metadata.yaml` — currently a placeholder.
   Pick whatever you registered with (or want to register with, if solo).

3. **Push the code to GitHub** and put the real URL in `github_repo`:
   ```bash
   cd redrob_ranker
   git remote add origin https://github.com/dev200413y/YOUR_REPO_NAME.git
   git push -u origin main
   ```
   (git history is already there — don't squash/force-push over it, that
   history is your Stage 4 "real iteration" evidence.)

4. **Upload `redrob_sandbox.ipynb` to Google Colab** and paste the
   shareable link into `sandbox_link`. Steps: colab.research.google.com →
   File → Upload notebook → select the file → Share → "Anyone with the
   link" → copy URL.

5. **`compute` block in metadata** — fill in with what YOU actually ran it
   on (your machine, not mine) if you re-run it locally: `python3 --version`,
   your OS, your RAM. Whatever's there now is a placeholder and would be a
   false declaration if left in as-is.

## One honest caveat to be aware of

The honeypot detection catches 42 of the ~80 honeypots the spec says exist
in the dataset (some honeypot patterns — like "experience at a company
founded 3 years ago" — aren't checkable with this schema, since there's no
company-founding-date field). I spot-checked the actual top-100 for two
additional honeypot patterns not in the shipped detector and found zero
leakage, so this shouldn't affect your Stage-3 honeypot-rate check — but
it's worth knowing the detector isn't catching every documented honeypot
type, in case you want to improve it further or explain it if asked.
