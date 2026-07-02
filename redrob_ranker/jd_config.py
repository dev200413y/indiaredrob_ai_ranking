"""
jd_config.py
============
Everything in this file is a direct, traceable transcription of requirements
from job_description.docx (Senior AI Engineer - Founding Team, Redrob AI).

Kept separate from scoring logic so the JD -> requirement mapping can be
audited independently, and so a different JD could be dropped in by editing
only this file.
"""

# ---------------------------------------------------------------------------
# 1. MUST-HAVE skill categories ("Things you absolutely need")
#    Each category maps to a set of surface-form synonyms we look for in
#    skills[].name, career_history[].description, and profile.summary.
#    These are matched case-insensitively as whole-word / phrase matches.
# ---------------------------------------------------------------------------
MUST_HAVE_SKILL_CATEGORIES = {
    "embeddings_retrieval": [
        "sentence-transformers", "sentence transformers", "openai embeddings",
        "text embeddings", "bge", "e5", "embedding", "embeddings",
        "dense retrieval", "semantic search", "vector search",
    ],
    "vector_db_hybrid_search": [
        "pinecone", "weaviate", "qdrant", "milvus", "opensearch",
        "elasticsearch", "faiss", "hybrid search", "hybrid retrieval",
        "vector database", "vector db", "bm25",
    ],
    "python": [
        "python",
    ],
    "eval_frameworks": [
        "ndcg", "mrr", "map", "mean average precision", "a/b test",
        "ab testing", "offline evaluation", "online evaluation",
        "evaluation framework", "ranking evaluation", "precision@",
        "recall@", "p@10", "learning to rank", "ltr",
    ],
}

# "Things we'd like you to have but won't reject you for" — nice-to-have,
# smaller weight, no gating power.
NICE_TO_HAVE_SKILL_CATEGORIES = {
    "llm_finetuning": ["lora", "qlora", "peft", "fine-tuning", "finetuning", "fine tuning"],
    "learning_to_rank_models": ["xgboost", "lightgbm", "learning-to-rank", "neural ranking"],
    "hr_recruiting_domain": ["hr-tech", "hr tech", "recruiting", "recruitment", "ats", "talent"],
    "distributed_systems": ["distributed systems", "kubernetes", "kafka", "spark", "large-scale inference"],
    "open_source": ["open-source", "open source", "github contributor", "oss maintainer"],
}

# ---------------------------------------------------------------------------
# 2. Role / title signal — what a genuine applied-ML/search/ranking career
#    looks like, vs. adjacent-but-different (data engineer, backend, etc.)
#    vs. clearly off-target (HR Manager, Marketing, Accountant, etc.)
# ---------------------------------------------------------------------------
STRONG_TITLE_KEYWORDS = [
    "ai engineer", "ml engineer", "machine learning engineer",
    "applied scientist", "search engineer", "ranking engineer",
    "recommendation", "nlp engineer", "research engineer",
    "data scientist", "ai/ml", "information retrieval",
]

ADJACENT_TITLE_KEYWORDS = [
    "backend engineer", "data engineer", "software engineer",
    "full stack", "platform engineer", "infrastructure engineer",
]

# Career-history free text signals that indicate genuine ownership of a
# ranking/retrieval/recommendation system (vs. merely touching data near one).
PRODUCTION_SYSTEM_SIGNALS = [
    "ranking system", "recommendation system", "recommender system",
    "search system", "retrieval system", "matching system",
    "search engine", "personalization", "relevance", "re-ranking",
    "reranking", "click-through", "ctr", "query understanding",
    "candidate generation", "feature store", "embedding index",
    "index refresh", "retrieval-quality", "retrieval quality",
]

# Signals the JD explicitly says are NOT what they want, even if present.
FRAMEWORK_TUTORIAL_SIGNALS = [
    "langchain tutorial", "built a demo", "toy project", "weekend project",
    "followed a tutorial",
]

# ---------------------------------------------------------------------------
# 3. Hard disqualifiers ("we will not move forward")
# ---------------------------------------------------------------------------
CONSULTING_ONLY_COMPANIES = {
    "tcs", "tata consultancy services", "infosys", "wipro", "accenture",
    "cognizant", "capgemini",
}

PURE_RESEARCH_INDUSTRY_MARKERS = {
    "academia", "academic", "research", "higher education", "university",
}
PURE_RESEARCH_TITLE_MARKERS = [
    "research scientist", "postdoc", "post-doc", "phd researcher",
    "research fellow", "graduate researcher",
]

MANAGEMENT_ARCHITECTURE_TITLES = [
    "architect", "engineering manager", "director", "head of",
    "vp of", "vice president", "cto", "chief technology officer"
]

CV_SPEECH_ROBOTICS_ONLY_MARKERS = [
    "computer vision", "cv engineer", "robotics", "speech recognition engineer",
    "autonomous", "slam", "robotic",
]
NLP_IR_ESCAPE_HATCH = [
    "nlp", "natural language", "retrieval", "information retrieval",
    "search", "ranking", "text", "language model",
]

# ---------------------------------------------------------------------------
# 4. Location / logistics
# ---------------------------------------------------------------------------
PRIMARY_LOCATIONS = {"pune", "noida"}
WELCOME_INDIA_CITIES = {"hyderabad", "pune", "mumbai", "delhi ncr", "delhi", "noida", "gurgaon", "gurugram", "bangalore", "bengaluru"}

# ---------------------------------------------------------------------------
# 5. Experience band
# ---------------------------------------------------------------------------
IDEAL_MIN_YOE = 5
IDEAL_MAX_YOE = 9
IDEAL_APPLIED_ML_YOE_MIN = 4  # "4-5 of which in applied ML/AI roles" (soft)

# ---------------------------------------------------------------------------
# 6. Notice period preference (from JD "On location, comp, and logistics")
# ---------------------------------------------------------------------------
NOTICE_PREFERRED_DAYS = 30   # sub-30 loved, buyout up to 30 possible
NOTICE_ACCEPTABLE_DAYS = 60  # still in scope, bar gets higher beyond this

# ---------------------------------------------------------------------------
# 7. Composite score weights (must sum to 1.0 across the additive components;
#    behavioral availability is applied as a multiplier afterward, per the
#    JD's own framing: "down-weight them appropriately" -- a modifier on
#    top of fit, not a fit dimension itself).
# ---------------------------------------------------------------------------
WEIGHTS = {
    "title_role_fit": 0.26,
    "skill_corroboration": 0.30,
    "production_depth": 0.22,
    "experience_seniority_fit": 0.12,
    "location_logistics_fit": 0.10,
}
assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9

# Behavioral modifier bounds — deliberately asymmetric: being unavailable
# can hurt a lot (a great-on-paper but unreachable candidate is not
# hireable), but being highly available can only help a little (it doesn't
# make someone more qualified).
BEHAVIORAL_MODIFIER_MIN = 0.55
BEHAVIORAL_MODIFIER_MAX = 1.10

# Honeypots (per redrob_signals_doc.docx / JD footer): "expert" proficiency
# claimed with near-zero months of actual use. Count of such skills at or
# above this threshold marks the profile as a honeypot and it is dropped
# from the ranking pool entirely.
HONEYPOT_EXPERT_NO_DURATION_MONTHS = 6
HONEYPOT_EXPERT_NO_DURATION_COUNT = 3
# A single career_history stint longer than total claimed years_of_experience
# (plus a small tolerance for rounding) is an impossible profile.
HONEYPOT_DURATION_TOLERANCE_MONTHS = 3
