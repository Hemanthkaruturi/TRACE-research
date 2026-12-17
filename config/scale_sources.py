from dataclasses import dataclass

from config.sources import Release


@dataclass(frozen=True)
class PublisherEvidence:
    model: Release
    authority_url: str
    authority_model: str
    terms_url: str
    terms_published_by: str


GRANITE = Release(
    "ibm-granite/granite-embedding-30m-english",
    "9b5b096411652ec1189c68fcfb90d0a82c5b45af",
    "Apache-2.0",
    "model",
    ("tokenizer.json", "model.onnx"),
)
QWEN_EMBED = Release(
    "Qdrant/Qwen3-Embedding-0.6B-onnx",
    "af95f2c416ffe9379369ad64f9113e865db6112c",
    "Apache-2.0",
    "model",
    ("tokenizer.json", "onnx/model_quantized.onnx"),
)
GLINER = Release(
    "lion-ai/gliner2-base-v1-onnx",
    "5551729ccc76b30395bc9600f2348ec52a87cead",
    "Apache-2.0",
    "model",
    ("tokenizer.json", "model.onnx"),
)
GIST = Release(
    "Qwen/Qwen2.5-0.5B-Instruct-GGUF",
    "9217f5db79a29953eb74d5343926648285ec7e67",
    "Apache-2.0",
    "model",
    ("qwen2.5-0.5b-instruct-q4_k_m.gguf",),
)
TEACHER = Release(
    "Qwen/Qwen3.5-35B-A3B",
    "2508b2437e382c605eb0fc52b83f5545960f6b4a",
    "Apache-2.0",
    "model",
    (),
)

TEACHER_GGUF = Release(
    "unsloth/Qwen3.5-35B-A3B-GGUF",
    "bc014a17be43adabd7066b7a86075ff935c6a4e2",
    "Apache-2.0",
    "model",
    ("Qwen3.5-35B-A3B-Q4_K_M.gguf",),
)
TEACHER_GGUF_SHA256 = "3b46d1066bc91cc2d613e3bc22ce691dd77e6f0d33c9060690d24ce6de494375"

_IBM = (
    "https://raw.githubusercontent.com/ibm-granite/granite-embedding-models/"
    "a9b8f1aba32be1e767e4b5198bbdff1314c4b6cc"
)
_FASTINO = (
    "https://raw.githubusercontent.com/fastino-ai/GLiNER2/fdca38dc5e0256cc34edf728cb021c13661bd7bb"
)
PUBLISHERS = {
    GRANITE.name: PublisherEvidence(
        GRANITE, f"{_IBM}/README_r1.md", GRANITE.name, f"{_IBM}/LICENSE", "IBM"
    ),
    QWEN_EMBED.name: PublisherEvidence(
        QWEN_EMBED,
        "https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/raw/"
        "97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3/README.md",
        "Qwen3-Embedding-0.6B",
        "https://www.apache.org/licenses/LICENSE-2.0.txt",
        "Apache",
    ),
    GLINER.name: PublisherEvidence(
        GLINER,
        "https://huggingface.co/fastino/gliner2-base-v1/raw/"
        "f9634218e53580c56edf0de97ca1a7d3f1c2354e/README.md",
        "gliner2-base-v1",
        f"{_FASTINO}/LICENSE",
        "Fastino",
    ),
    TEACHER_GGUF.name: PublisherEvidence(
        TEACHER_GGUF,
        f"{TEACHER.base}/README.md",
        "Qwen3.5-35B-A3B",
        f"{TEACHER.base}/LICENSE",
        "Qwen",
    ),
}

LAPTOP_DIAGNOSTIC_TOKENS = 1_000_000
SCALE_TARGETS = (10_000_000, 20_000_000)
LAPTOP_PROFILE_QUERIES = 8
