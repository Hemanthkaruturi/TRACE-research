"""The licence register for the cross-domain confirmation (spec 005 FR-13, RFC-0006 §7).

Verdicts come from the datasets' own licence pages, read on 2026-12-18. A source is
downloaded only when its verdict is usable and its revision is pinned. BEIR revisions were
pinned on 2026-12-18 for the dry run (T011); the rest are set at G0 (T012), and until then
their loaders refuse.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DomainSource:
    name: str
    domain: str
    licence: str
    verdict: str  # usable, dropped, excluded or pending
    evidence: str  # the page that states the licence
    # A git or Hugging Face commit, or a dated dump folder; empty until G0 pins it.
    revision: str = ""
    # sha256 per asset for sources with no git revision (archives, dumps, filings).
    assets: tuple[tuple[str, str], ...] = ()
    reason: str = ""


# The LegalBench-RAG authors' archive (a Dropbox folder, no git revision): pinned by sha256,
# which two downloads on 2026-12-19 matched. Its privacy_qa files are never read.
LEGALBENCH_ARCHIVE = (
    "https://www.dropbox.com/scl/fo/r7xfa5i3hdsbxex1w6amw/AID389Olvtm-ZLTKAPrw6k4"
    "?rlkey=5n8zrbk4c08lbit3iiexofmwg&dl=1"
)
LEGALBENCH_SHA256 = "27431be37db9b1db23f8ab790a42d076adb1f72d7f9e7562e36a10573405f88d"
LEGALBENCH_SOURCES = {
    "LegalBench-RAG: CUAD": "cuad",
    "LegalBench-RAG: ContractNLI": "contractnli",
    "LegalBench-RAG: MAUD": "maud",
}
_BEIR_PAPER = "https://arxiv.org/abs/2104.08663 (appendix E)"

REGISTER = (
    DomainSource(
        "Aster 7 v2.1",
        "company",
        "in-house: a fictional company, written for this benchmark",
        "usable",
        "aster7_v2.1/README.md",
        "115b4b6eb6d9595af0b09efd8161a670a14e8975a7268866835ddd471e69786a",
        reason="the corpus sha256 recorded in config/sources.py",
    ),
    DomainSource(
        "onyx-dot-app/EnterpriseRAG-Bench",
        "company",
        "MIT",
        "usable",
        "https://huggingface.co/datasets/onyx-dot-app/EnterpriseRAG-Bench",
        "69916e31c68aa5963c00248fd7f0bc12d04fd235",
    ),
    DomainSource(
        "BeIR/nq",
        "general knowledge",
        "CC BY-SA 3.0",
        "usable",
        _BEIR_PAPER,
        reason="share-alike applies to anything derived from the corpus",
        revision="b7253e6c379163d024ddb1d6948152a91a2e3b46",
    ),
    DomainSource(
        "BeIR/scifact",
        "specialist",
        "CC BY 4.0 (claims), ODC-By 1.0 (abstracts)",
        "usable",
        "https://github.com/allenai/scifact/blob/master/LICENSE.md",
        reason="the original licence is taken over the BEIR paper's CC BY-NC 2.0",
        revision="b3b5335604bf5ee3c4447671af975ea25143d4f5",
    ),
    DomainSource(
        "BeIR/arguana",
        "specialist",
        "CC BY 4.0",
        "usable",
        "https://zenodo.org/records/3973258",
        revision="9bcf8fc0320c4e3860e25b8b85fa205fcdd7078f",
    ),
    DomainSource(
        "BeIR/nq-qrels",
        "general knowledge",
        "CC BY-SA 3.0",
        "usable",
        "https://huggingface.co/datasets/BeIR/nq-qrels",
        revision="519acd4e48bb3e5da22b2b888ce36c614f4f2bc9",
        reason="relevance labels for BeIR/nq, under its licence",
    ),
    DomainSource(
        "BeIR/scifact-qrels",
        "specialist",
        "CC BY 4.0 (claims), ODC-By 1.0 (abstracts)",
        "usable",
        "https://huggingface.co/datasets/BeIR/scifact-qrels",
        revision="2938d17dc3b09882fdb8c12bbbe2e2dc0e75a029",
        reason="relevance labels for BeIR/scifact, under its licence",
    ),
    DomainSource(
        "BeIR/arguana-qrels",
        "specialist",
        "CC BY 4.0",
        "usable",
        "https://huggingface.co/datasets/BeIR/arguana-qrels",
        revision="ae5468c6f1c198109a8af5f0d4dc58bd18b6fea7",
        reason="relevance labels for BeIR/arguana, under its licence",
    ),
    DomainSource(
        "LegalBench-RAG: CUAD",
        "legal",
        "CC BY 4.0",
        "usable",
        "https://www.atticusprojectai.org/cuad",
        revision="2026-12-19 download",
        assets=((LEGALBENCH_ARCHIVE, LEGALBENCH_SHA256),),
    ),
    DomainSource(
        "LegalBench-RAG: ContractNLI",
        "legal",
        "CC BY 4.0",
        "usable",
        "https://stanfordnlp.github.io/contract-nli/",
        revision="2026-12-19 download",
        assets=((LEGALBENCH_ARCHIVE, LEGALBENCH_SHA256),),
    ),
    DomainSource(
        "LegalBench-RAG: MAUD",
        "legal",
        "CC BY 4.0",
        "usable",
        "https://huggingface.co/datasets/theatticusproject/maud",
        revision="2026-12-19 download",
        assets=((LEGALBENCH_ARCHIVE, LEGALBENCH_SHA256),),
    ),
    DomainSource(
        "English Wikinews",
        "news",
        "public domain before 2005-09-25; CC BY 2.5 to 2024-12-15; CC BY 4.0 after 2024-12-16",
        "usable",
        "https://en.wikinews.org/wiki/Wikinews:Copyright (oldid 4991371)",
        revision="20261201",
        # Wikimedia publishes SHA-1 ddd5fc56862c0741400297b7ab76bbac52ecdda3 for this file.
        assets=(
            (
                "https://dumps.wikimedia.org/enwikinews/20261201/"
                "enwikinews-20261201-pages-articles.xml.bz2",
                "244b51017405cfab4433b8ddb68d7a20be837d219f2569a7b27224ab11a14a1b",
            ),
        ),
        reason=(
            "the news domain, blind questions only; article text only, since image copyright "
            "varies; attributed to Wikinews; articles dated 2005-09-25 or 2024-12-16 are "
            "excluded, because the copyright page states no licence for those days"
        ),
    ),
    DomainSource(
        "SEC EDGAR 10-K filings",
        "finance",
        "public information, may be copied without the SEC's permission",
        "usable",
        "https://www.sec.gov/privacy",
        # The pin: config/sec_filings.json (40 filings drawn 2026-12-19) and its sha256.
        revision=("sha256 eecb1d1b62cda51ffe9a0812fc8406d0c378ddb2bc0c52c70884b722d427caec"),
        reason="questions written by Opus after the draw; downloads need the EDGAR User-Agent",
    ),
    DomainSource(
        "yixuantt/MultiHopRAG",
        "news",
        "ODC-BY (the authors' release); news text not covered",
        "pending",
        "https://github.com/yixuantt/MultiHop-RAG",
        reason="third-party news text; an optional extra if legal clears it; not part of G0",
    ),
    DomainSource(
        "LegalBench-RAG: PrivacyQA",
        "legal",
        "none stated for the data",
        "dropped",
        "https://github.com/AbhilashaRavichander/PrivacyQA_EMNLP",
        reason="no data licence; dropped by Hemanth 2026-12-18",
    ),
    DomainSource(
        "BeIR/nfcorpus",
        "specialist",
        "free for academic purposes",
        "dropped",
        "https://www.cl.uni-heidelberg.de/statnlpgroup/nfcorpus/",
        reason="other uses need NutritionFacts.org's permission; dropped by Hemanth 2026-12-18",
    ),
    DomainSource(
        "BeIR/fiqa",
        "specialist",
        "non-commercial use only, as quoted from its site",
        "excluded",
        "https://huggingface.co/datasets/BeIR/fiqa/discussions/3",
    ),
    DomainSource(
        "BeIR/trec-covid",
        "specialist",
        "CORD-19: text and data mining only, mixed per-article copyright",
        "excluded",
        "https://github.com/allenai/cord19",
    ),
    DomainSource(
        "PatronusAI/financebench",
        "finance",
        "CC BY-NC 4.0",
        "excluded",
        "https://huggingface.co/datasets/PatronusAI/financebench",
    ),
)
