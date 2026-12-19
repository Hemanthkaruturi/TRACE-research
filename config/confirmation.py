"""The cross-domain confirmation's frozen settings (spec 005, RFC-0006 §4). The run spec hashes
this file at G0; a change after that is refused (FR-12)."""

SYSTEMS = ("S1", "S1t", "S7t", "S8", "S8t", "C1")
BASELINE = "S1"
BUDGETS = (2_000, 8_000)
PRIMARY_BUDGET = 8_000
WINDOW_TOKENS = 256
SEED = 20261218
QUESTION_SAMPLE = 500
PARAPHRASE_SAMPLE = 40
# Datasets whose questions are not written from the documents' wording get no paraphrases.
NO_PARAPHRASES = ("BeIR/nq", "BeIR/arguana")
# People by role code only (NFR-5); Hemanth keeps the mapping to names.
WRITERS = ("W1", "W2", "W3")
LABELLERS = ("L1", "L2")
SEC_AUTHOR = "F1"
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
