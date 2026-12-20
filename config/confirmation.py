"""The cross-domain confirmation's frozen settings (spec 005, RFC-0006 §4). The run spec hashes
this file at G0; a change after that is refused (FR-12)."""

SYSTEMS = ("S1", "S1t", "S7", "S7t", "S8", "S8t", "C1")  # S7: spec 006 FR-7
BASELINE = "S1"
BUDGETS = (2_000, 8_000)
PRIMARY_BUDGET = 8_000
WINDOW_TOKENS = 256
SEED = 20261218
# G1 re-rating after the alias amendment draws fresh sheets with a new seed, so the rated
# aliases are not the ones the fix was designed on (Hemanth, 2026-12-19).
ALIAS_SHEET_SEED = 20261219
# G1 alias check (Hemanth, 2026-12-19): 50 sampled aliases per domain, rated by L1 and L2 on
# their own and settled together; a domain passes at 45 of 50 correct. The sheets of the
# current rating round:
ALIAS_SAMPLE = 50
ALIAS_PASS_CORRECT = 45
ALIAS_SHEETS = "runs/g1-alias-sheets-3"
# The SEC set (Hemanth, 2026-12-19): every company's latest original 10-K filed in the year,
# about 40 drawn with SEED, spread evenly across SIC divisions; pinned in SEC_FILINGS.
SEC_YEAR = 2025
SEC_SAMPLE = 40
SEC_FILINGS = "config/sec_filings.json"
# EDGAR's fair-access limit is 10 requests a second (NFR-4).
EDGAR_REQUESTS_PER_SECOND = 8
EDGAR_BACKOFF_SECONDS = 600
EDGAR_STOP_AFTER = 3
# Changes to the frozen run spec after G0 that are not crash fixes, each with its gate.
AMENDMENTS = (
    "G1, 2026-12-19: the alias extractor takes a defined term's whole name phrase and rejects "
    "descriptions, generic names, terms the document defines and partial person names "
    "(RFC-0006 Changes). LegalBench-RAG failed the alias check on the seed-1 sheets; no "
    "retrieval result was scored before the fix.",
    "G1, 2026-12-19: the alias check is settled by L1 and L2 (45 of 50 per domain, precision "
    "by kind); one more generic fix round is allowed, and a domain still failing fails rule 2 "
    "(RFC-0006 Changes). No retrieval result scored.",
    "G1, 2026-12-19: rater copies and settlement sheets carry Hemanth's rating guide and a note "
    "column; sheet layout only, no change to any result.",
    "Graders, 2026-12-19: Claude Opus 5.5 through Claude Code (fresh headless sessions, no "
    "tools, no MCP, an empty folder) replaces the human raters and question writers for this "
    "stage: alias ratings with H1's 15-alias agreement check, persona blind questions without "
    "document text frozen before labelling, pooled evidence judged with 20 H1 spot checks per "
    "domain; prompts and raw outputs saved (RFC-0006 Changes). No retrieval result scored.",
    "Grading details, 2026-12-19/20: isolation by command flags with each session's tool list "
    "saved; pools add Qwen's top 20 and are built unseen; one candidate format; one session per "
    "question and per sheet; Opus paraphrase review; per-domain blind counts; three-level labels; "
    "a second shuffled G1 pass; H1 checks after the run, results provisional until they pass.",
    "G1 fix round, 2026-12-20 (the one allowed; designed from the failing LegalBench-RAG, "
    "ArguAna and Aster sheets only): a definition whose name follows 'of' or a closing mark "
    "heads a larger phrase and is dropped; a name suffix is never a surname, and a surname the "
    "same document writes in lowercase is a common word; a codename stated for a family names "
    "the family. Fresh sheets drawn with seed 20261220 for every domain.",
    "SEC set pinned, 2026-12-19: 40 original 2025 10-Ks drawn with the seed across the SIC "
    "divisions from 6,558 companies (config/sec_filings.json, sha256 eecb1d1b62cda51f…).",
)
# Every domain and wording with a question sample at G0. Wikinews has blind questions only;
# blind questions, dataset paraphrases and the SEC set join at their own gates.
FROZEN_SAMPLES = (
    ("Aster 7 v2.1", "original"),
    ("Aster 7 v2.1", "paraphrase"),
    ("EnterpriseRAG-Bench 10M", "original"),
    ("EnterpriseRAG-Bench 10M", "paraphrase"),
    ("EnterpriseRAG-Bench 20M", "original"),
    ("EnterpriseRAG-Bench 20M", "paraphrase"),
    ("LegalBench-RAG", "original"),
    ("BeIR/nq", "original"),
    ("BeIR/scifact", "original"),
    ("BeIR/arguana", "original"),
)
PENDING_AT_FREEZE = (
    "SEC EDGAR 10-K filings: the EDGAR User-Agent (NFR-4) and F1's questions",
    "blind questions for every domain (T015)",
    "reviewed paraphrases for SciFact and LegalBench-RAG (T015)",
)
QUESTION_SAMPLE = 500
# Corpora cut to a token limit (MiniLM tokens, as the RFC-0002 tiers count them): all of the
# sampled questions' evidence plus seeded distractors (Hemanth, 2026-12-19).
CORPUS_TOKEN_LIMITS = {"BeIR/nq": 20_000_000}
PARAPHRASE_SAMPLE = 40
# Datasets whose questions are not written from the documents' wording get no paraphrases.
NO_PARAPHRASES = ("BeIR/nq", "BeIR/arguana")
# Graders for this stage (RFC-0006 row 25, amended 2026-12-19): Claude Opus 5.5 in fresh
# headless Claude Code sessions; Hemanth's spot checks are recorded as H1 (NFR-5).
GRADER_MODEL = "claude-opus-5-5"
SPOT_CHECKER = "H1"
# G1 and paraphrase review: H1 rates this many of Opus's items per domain, and Opus's ratings
# stand at this much agreement; otherwise H1 rates the domain.
SPOT_CHECKS = 15
SPOT_AGREEMENT = 14
# Evidence judging: H1 checks this many judged candidates per domain.
JUDGE_SPOT_CHECKS = 20
# Blind questions: personas, each in its own session, and questions per persona per domain.
PERSONAS = ("newcomer", "expert", "manager")
# Blind questions per domain, split across the personas (overnight brief, 2026-12-20).
BLIND_QUESTIONS = {
    "English Wikinews": 40,
    "SEC EDGAR 10-K filings": 30,
    "LegalBench-RAG": 30,
    "EnterpriseRAG-Bench 20M": 30,
    "BeIR/scifact": 20,
}
# What the question writers are told about each collection, besides its titles; written
# without reading any document (overnight run, 2026-12-20).
BLIND_DESCRIPTIONS = {
    "English Wikinews": "News articles from English Wikinews, a volunteer-written news site, "
    "covering world events, politics, science, sport and culture over many years.",
    "SEC EDGAR 10-K filings": "Annual reports (Form 10-K) that US public companies filed with "
    "the Securities and Exchange Commission in 2025: business, risks, results and finances.",
    "LegalBench-RAG": "Legal documents: commercial contracts, non-disclosure agreements and "
    "merger agreements between companies.",
    "EnterpriseRAG-Bench 20M": "The internal documents of one software company: chat messages, "
    "emails, tickets, wiki pages, meeting notes and code discussions.",
    "BeIR/scifact": "Abstracts of biomedical and scientific research papers.",
}
GRADING = "runs/cross-domain/grading"
# Datasets whose paraphrases Opus reviews (FR-6); the company domains reuse reviewed ones.
OPUS_PARAPHRASES = ("BeIR/scifact", "LegalBench-RAG")
# Labels: only "relevant" counts as evidence.
LABELS = ("relevant", "partly relevant", "not relevant")
JUDGE_AGREEMENT = 18
ALIAS_FIX_SEED = 20261220
# Titles (or company names) shown to the question writers, a seeded sample per domain.
TITLE_SAMPLE = 200
# The pool's extra depth beyond the six systems' 8K results: BM25's and Qwen's top 20.
POOL_DEPTH = 20
# The company domains' inputs: the RFC-0002 reference run's tiers and cohorts, and the
# EnterpriseRAG-Bench paraphrases reviewed for spec 003 (FR-6).
ERB_BASELINE_RUN = "runs/scale-reference-c3-b8b6da9"
ERB_REVIEWED_PARAPHRASES = "runs/paraphrase-4f2f633/review-sample-fresh-decisions.jsonl"
RESAMPLES = 10_000
ALPHA = 0.05
WARNING_POINTS = -2.0
# Latency on the reference host (RFC-0006 §4, amended 2026-12-19): the limit applies to queries
# up to SHORT_QUERY_TOKENS Qwen tokens; longer queries are a warning against LONG_QUERY_TARGET_MS.
P95_LIMIT_MS = 300.0
SHORT_QUERY_TOKENS = 64
LONG_QUERY_TARGET_MS = 1_000.0
# Query-length bands the report shows latency in, in Qwen tokens; None means no upper end.
LENGTH_BANDS: tuple[tuple[int, int | None], ...] = ((1, 32), (33, 128), (129, None))
INDEX_USD_PER_MILLION_LIMIT = 0.05

# Spec 006 FR-3: the equivalence checks that let RFC-0006's accuracy results carry over.
VECTOR_COSINE = 0.9999
VECTOR_SAMPLE = 10_000
CONTEXT_AGREEMENT = 0.99
