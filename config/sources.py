from dataclasses import dataclass


@dataclass(frozen=True)
class Release:
    name: str
    revision: str
    license: str
    kind: str
    assets: tuple[str, ...]
    license_file: str = "LICENSE"

    @property
    def base(self) -> str:
        namespace = "datasets/" if self.kind == "dataset" else ""
        return f"https://huggingface.co/{namespace}{self.name}/resolve/{self.revision}"


ONYX = Release(
    "onyx-dot-app/EnterpriseRAG-Bench",
    "69916e31c68aa5963c00248fd7f0bc12d04fd235",
    "MIT",
    "dataset",
    ("data/questions/test.parquet", "data/documents/test.parquet"),
    "README.md",
)
ORG = Release(
    "aeriesec/orgforge",
    "f2a1ab2ac94043f20ad4d15fc2bbc60c09332656",
    "MIT",
    "dataset",
    ("corpus/corpus-00000.parquet", "questions/eval_questions.jsonl"),
)
ENCODER = Release(
    "TaylorAI/bge-micro-v2",
    "3edf6d7de0faa426b09780416fe61009f26ae589",
    "MIT",
    "model",
    ("tokenizer.json", "onnx/model_quantized.onnx", "onnx/model.onnx"),
)
RERANKER = Release(
    "mixedbread-ai/mxbai-rerank-xsmall-v1",
    "b5c6e9da73abc3711f593f705371cdbe9e0fe422",
    "Apache-2.0",
    "model",
    ("tokenizer.json", "onnx/model_quantized.onnx"),
)

SEED = 20261217
QUERY_SAMPLE = 100
TIERS = (1_000_000, 3_000_000)
TOKEN_BUDGETS = (4_000, 8_000, 16_000)
CPU_THREADS = 4
USD_PER_CPU_SECOND = 0.714 / (16 * 3600)

EXCLUDED = (
    {
        "name": "Salesforce/HERB",
        "revision": "a00bca08f9118e482e6de9951fdcb654fbed5343",
        "license": "CC BY-NC 4.0",
        "decision": "excluded from the approved pilot because the release is noncommercial",
        "source": "https://huggingface.co/datasets/Salesforce/HERB/tree/"
        "a00bca08f9118e482e6de9951fdcb654fbed5343",
    },
    {
        "name": "ibm-granite/granite-embedding-30m-english",
        "revision": "9b5b096411652ec1189c68fcfb90d0a82c5b45af",
        "license": "Apache-2.0 declared on the model card",
        "decision": "excluded because the pinned weight repository had no standalone license file",
        "source": "https://huggingface.co/ibm-granite/granite-embedding-30m-english/tree/"
        "9b5b096411652ec1189c68fcfb90d0a82c5b45af",
    },
)
