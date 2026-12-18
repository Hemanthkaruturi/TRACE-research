"""The cross-domain confirmation's frozen settings (spec 005, RFC-0006 §4). The run spec hashes
this file at G0; a change after that is refused (FR-12)."""

SYSTEMS = ("S1", "S1t", "S7t", "S8t", "C1")
BASELINE = "S1"
BUDGETS = (2_000, 8_000)
PRIMARY_BUDGET = 8_000
WINDOW_TOKENS = 256
SEED = 20261218
QUESTION_SAMPLE = 500
PARAPHRASE_SAMPLE = 40
# Datasets whose questions are not written from the documents' wording get no paraphrases.
NO_PARAPHRASES = ("BeIR/nq", "BeIR/arguana")
RESAMPLES = 10_000
ALPHA = 0.05
WARNING_POINTS = -2.0
P95_LIMIT_MS = 300.0
INDEX_USD_PER_MILLION_LIMIT = 0.05
