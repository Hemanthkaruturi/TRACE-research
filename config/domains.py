"""The licence register for the cross-domain confirmation (spec 005 FR-13, RFC-0006 §7).

Verdicts come from the datasets' own licence pages, read on 2026-12-18. A source is
downloaded only when its verdict is usable and its revision is pinned; revisions are set at
G0 (T012), so until then every loader refuses.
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


_BEIR_PAPER = "https://arxiv.org/abs/2104.08663 (appendix E)"

REGISTER = (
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
    ),
    DomainSource(
        "BeIR/scifact",
        "specialist",
        "CC BY 4.0 (claims), ODC-By 1.0 (abstracts)",
        "usable",
        "https://github.com/allenai/scifact/blob/master/LICENSE.md",
        reason="the original licence is taken over the BEIR paper's CC BY-NC 2.0",
    ),
    DomainSource(
        "BeIR/arguana",
        "specialist",
        "CC BY 4.0",
        "usable",
        "https://zenodo.org/records/3973258",
    ),
    DomainSource(
        "LegalBench-RAG: CUAD",
        "legal",
        "CC BY 4.0",
        "usable",
        "https://www.atticusprojectai.org/cuad",
    ),
    DomainSource(
        "LegalBench-RAG: ContractNLI",
        "legal",
        "CC BY 4.0",
        "usable",
        "https://stanfordnlp.github.io/contract-nli/",
    ),
    DomainSource(
        "LegalBench-RAG: MAUD",
        "legal",
        "CC BY 4.0",
        "usable",
        "https://huggingface.co/datasets/theatticusproject/maud",
    ),
    DomainSource(
        "English Wikinews",
        "news",
        "CC BY 2.5 (2005-09-25 to 2024-12-15), CC BY 4.0 after",
        "usable",
        "https://en.wikinews.org/wiki/Wikinews:Copyright",
        reason="text only; image copyright varies; the fallback if MultiHop-RAG is not cleared",
    ),
    DomainSource(
        "SEC EDGAR 10-K filings",
        "finance",
        "public information, may be copied without the SEC's permission",
        "usable",
        "https://www.sec.gov/privacy",
        reason="questions written in-house; downloads need Hemanth's User-Agent",
    ),
    DomainSource(
        "yixuantt/MultiHopRAG",
        "news",
        "ODC-BY (the authors' release); news text not covered",
        "pending",
        "https://github.com/yixuantt/MultiHop-RAG",
        reason="third-party news text; pending legal review",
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
