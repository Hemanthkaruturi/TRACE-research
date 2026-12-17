from collections.abc import Sequence
from pathlib import Path

import numpy as np
import onnxruntime as ort
from numpy.typing import NDArray
from tokenizers import Tokenizer

from core.retrieval.corpus import Unit
from core.retrieval.scoring import Hit

type Matrix = NDArray[np.float32]


class CpuModel:
    def __init__(self, weights: Path, tokenizer: Path, threads: int) -> None:
        self.tokenizer = Tokenizer.from_file(str(tokenizer))
        self.tokenizer.enable_truncation(max_length=272)
        self.tokenizer.enable_padding()
        session = ort.SessionOptions()
        session.intra_op_num_threads = threads
        session.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(weights), sess_options=session, providers=["CPUExecutionProvider"]
        )
        self.inputs = {item.name for item in self.session.get_inputs()}

    def _forward(self, batch: Sequence[str | tuple[str, str]]) -> tuple[Matrix, Matrix]:
        encoded = self.tokenizer.encode_batch(list(batch))
        masks = np.asarray([entry.attention_mask for entry in encoded], dtype=np.int64)
        features = {
            "input_ids": np.asarray([entry.ids for entry in encoded], dtype=np.int64),
            "attention_mask": masks,
        }
        if "token_type_ids" in self.inputs:
            features["token_type_ids"] = np.asarray(
                [entry.type_ids for entry in encoded], dtype=np.int64
            )
        return np.asarray(self.session.run(None, features)[0], dtype=np.float32), masks.astype(
            np.float32
        )

    def embed(self, items: Sequence[str]) -> Matrix:
        batches = []
        for start in range(0, len(items), 32):
            hidden, mask = self._forward(items[start : start + 32])
            masked = hidden * mask[:, :, None]
            pooled = masked.sum(axis=1) / mask.sum(axis=1, keepdims=True)
            normalized = pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)
            batches.append(normalized)
        if not batches:
            return np.empty((0, 384), dtype=np.float32)
        return np.concatenate(batches).astype(np.float32)

    def rerank(
        self, question: str, ranking: Sequence[Hit], units: Sequence[Unit], size: int
    ) -> list[Hit]:
        chosen = list(ranking[:size])
        scores: list[float] = []
        for start in range(0, len(chosen), 16):
            pairs = [(question, units[hit.index].index_text) for hit in chosen[start : start + 16]]
            logits, _ = self._forward(pairs)
            scores.extend(float(score) for score in logits.reshape(-1))
        ordered = sorted(
            zip(chosen, scores, strict=True), key=lambda item: (-item[1], item[0].index)
        )
        return [Hit(hit.index, score) for hit, score in ordered] + list(ranking[size:])


def flat_search(matrix: Matrix, vector: Matrix, limit: int = 256) -> list[Hit]:
    scores = matrix @ vector
    return [Hit(int(i), float(scores[i])) for i in np.argsort(-scores, kind="stable")[:limit]]
