# Evidence budgets for both corpus modes (spec 004 FR-5): 8K is about 5% of Aster 7 v2.
BUDGETS = (2_000, 8_000)
# The hand-written codename control (spec 004 FR-4), labelled an upper bound in the report.
HAND_CODENAMES = {
    "Kestrel": "Aster 7",
    "K0": "Aster 7 Lite",
    "K1": "Aster 7",
    "K2": "Aster 7 Pro",
    "K3": "Aster 7 Pro Max",
    "Heron": "Aster 6",
}
# Generic product-attribute and lifecycle vocabulary for S9 (spec 004 FR-3). Each group lists
# words used for the same thing. Written from general product-management vocabulary, not
# from this package; it was written after the Slack evidence had been read, so the report
# says so. Corpus-specific terms belong only in an upper-bound control.
ATTRIBUTE_SYNONYMS = (
    ("display", "screen", "panel"),
    ("memory", "ram"),
    ("storage", "capacity"),
    ("charger", "adapter", "power adapter", "charging"),
    ("battery life", "playback", "runtime"),
    ("price", "msrp", "cost"),
    ("weight", "mass"),
    ("water resistance", "ip rating", "ingress protection"),
    ("general availability", "ga", "launch date", "on sale date"),
    ("end of sale", "eos"),
    ("end of life", "eol"),
    ("release", "launch", "ship"),
)
