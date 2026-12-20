import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Literal

import numpy as np
import onnxruntime as ort
from numpy.typing import NDArray
from tokenizers import Encoding, Tokenizer

from core.retrieval.corpus import Unit
from core.retrieval.scoring import Hit

type Vectors = NDArray[np.float32]


def _session(path: Path, threads: int, device: str = "cpu") -> ort.InferenceSession:
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    provider = {"cpu": "CPUExecutionProvider", "cuda": "CUDAExecutionProvider"}[device]
    session = ort.InferenceSession(str(path), sess_options=options, providers=[provider])
    # ONNX Runtime falls back to the CPU when CUDA is missing; a GPU timing must not.
    if session.get_providers()[0] != provider:
        raise ValueError(f"{provider} is not available; got {session.get_providers()}")
    return session


class ScaleEncoder:
    def __init__(
        self,
        weights: Path,
        tokenizer: Path,
        threads: int,
        pooling: Literal["mean", "cls", "last"],
        width: int = 384,
        cap: int = 272,
        batch: int = 16,
        device: str = "cpu",
        token_budget: int | None = None,
    ) -> None:
        self.tokenizer = Tokenizer.from_file(str(tokenizer))
        pad = self.tokenizer.token_to_id("<|endoftext|>")
        if pad is None:
            pad = self.tokenizer.token_to_id("[PAD]") or 0
        self.tokenizer.enable_padding(pad_id=pad)
        self.tokenizer.enable_truncation(max_length=cap)
        self.cap = cap
        self.session = _session(weights, threads, device)
        self.batch = batch
        # Padded tokens per document batch; the old worst case (batch units at the cap) by default.
        self.token_budget = token_budget or batch * cap
        self.inputs = {item.name for item in self.session.get_inputs()}
        self.pooling = pooling
        self.width = width

    def tokens(self, text: str) -> int:
        """The text's length in this encoder's tokens, up to its cap."""
        return len(self.tokenizer.encode(text, add_special_tokens=False).ids)

    def cut(self, items: Sequence[str]) -> int:
        """How many of the texts are longer than the encoder's cap."""
        return sum(bool(item.overflowing) for item in self.tokenizer.encode_batch(list(items)))

    def embed(self, items: Sequence[str], query: bool = False) -> Vectors:
        output = np.empty((len(items), self.width), dtype=np.float32)
        if query:
            for start in range(0, len(items), self.batch):
                batch = list(items[start : start + self.batch])
                output[start : start + len(batch)] = self._vectors(batch, query=True)
            return output
        for rows in self.batches(items):
            output[rows] = self._vectors([items[row] for row in rows], query=False)
        return output

    def batches(self, items: Sequence[str]) -> list[list[int]]:
        """Document batches by token length (spec 006 FR-2): units sorted by length fill each
        batch up to the token budget counted with padding, so short units no longer ride with
        long ones. A unit longer than the budget is a batch of its own."""
        lengths: list[int] = []
        for start in range(0, len(items), 4096):
            chunk = self.tokenizer.encode_batch(list(items[start : start + 4096]))
            lengths += [sum(item.attention_mask) for item in chunk]
        order = sorted(range(len(items)), key=lambda row: lengths[row])
        batches: list[list[int]] = []
        current: list[int] = []
        for row in order:
            if current and (len(current) + 1) * lengths[row] > self.token_budget:
                batches.append(current)
                current = []
            current.append(row)
        if current:
            batches.append(current)
        return batches

    def _vectors(self, batch: list[str], query: bool) -> Vectors:
        if query and self.pooling == "last":
            batch = [
                "Instruct: Given a search query, retrieve relevant passages that answer "
                f"the query.\nQuery: {text}"
                for text in batch
            ]
        encodings = self.tokenizer.encode_batch(batch)
        ids = np.asarray([item.ids for item in encodings], dtype=np.int64)
        mask = np.asarray([item.attention_mask for item in encodings], dtype=np.int64)
        features = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in self.inputs:
            features["token_type_ids"] = np.asarray(
                [item.type_ids for item in encodings], dtype=np.int64
            )
        if "position_ids" in self.inputs:
            features["position_ids"] = np.maximum(np.cumsum(mask, axis=1) - 1, 0)
        hidden = np.asarray(self.session.run(None, features)[0], dtype=np.float32)
        if hidden.ndim == 2:
            pooled = hidden
        elif self.pooling == "cls":
            pooled = hidden[:, 0, :]
        elif self.pooling == "last":
            positions = np.where(mask != 0, np.arange(mask.shape[1]), -1).max(axis=1)
            pooled = hidden[np.arange(len(batch)), positions]
        else:
            pooled = (hidden * mask[:, :, None]).sum(axis=1) / np.maximum(
                1, mask.sum(axis=1, keepdims=True)
            )
        shortened = pooled[:, : self.width]
        vectors: Vectors = (
            shortened / np.maximum(np.linalg.norm(shortened, axis=1, keepdims=True), 1e-12)
        ).astype(np.float32, copy=False)
        return vectors


@dataclass(frozen=True)
class ProfileSettings:
    cap: int = 272
    batch: int = 16
    bucket: bool = False
    threads: int = 4


class ProfileReranker:
    def __init__(self, weights: Path, tokenizer: Path, threads: int) -> None:
        self.tokenizer = Tokenizer.from_file(str(tokenizer))
        self.pad = self.tokenizer.token_to_id("[PAD]") or 0
        self.tokenizer.no_padding()
        self.session = _session(weights, threads)
        self.inputs = {entry.name for entry in self.session.get_inputs()}

    def _arrays(self, encodings: Sequence[Encoding]) -> dict[str, NDArray[np.int64]]:
        width = max(len(entry.ids) for entry in encodings)
        ids = np.full((len(encodings), width), self.pad, dtype=np.int64)
        attention = np.zeros_like(ids)
        types = np.zeros_like(ids)
        for index, entry in enumerate(encodings):
            length = len(entry.ids)
            ids[index, :length] = entry.ids
            attention[index, :length] = entry.attention_mask
            types[index, :length] = entry.type_ids
        features = {"input_ids": ids, "attention_mask": attention}
        if "token_type_ids" in self.inputs:
            features["token_type_ids"] = types
        return features

    def score(
        self,
        query: str,
        candidates: Sequence[Hit],
        units: Sequence[Unit],
        settings: ProfileSettings,
    ) -> tuple[list[Hit], dict[str, float]]:
        started = perf_counter()
        selected = candidates[:50]
        pairs = [(query, units[hit.index].index_text) for hit in selected]
        self.tokenizer.enable_truncation(max_length=settings.cap)
        encoded = self.tokenizer.encode_batch(pairs)
        tokenized = perf_counter()
        order = list(range(len(encoded)))
        if settings.bucket:
            order.sort(key=lambda index: len(encoded[index].ids))
        scores = [0.0] * len(encoded)
        padding_seconds = inference_seconds = 0.0
        padded_tokens = 0
        for start in range(0, len(encoded), settings.batch):
            chunk = order[start : start + settings.batch]
            before = perf_counter()
            features = self._arrays([encoded[index] for index in chunk])
            padded_tokens += features["attention_mask"].size
            after = perf_counter()
            logits = np.asarray(self.session.run(None, features)[0]).reshape(-1)
            inference_seconds += perf_counter() - after
            padding_seconds += after - before
            for index, logit in zip(chunk, logits, strict=True):
                scores[index] = float(logit)
        ordered = sorted(
            range(len(scores)), key=lambda index: (-scores[index], selected[index].index)
        )
        ranked = [Hit(selected[index].index, scores[index]) for index in ordered]
        real_tokens = sum(len(entry.ids) for entry in encoded)
        return ranked + list(candidates[50:]), {
            "added_ms": (perf_counter() - started) * 1000,
            "tokenization_ms": (tokenized - started) * 1000,
            "padding_ms": padding_seconds * 1000,
            "inference_ms": inference_seconds * 1000,
            "real_tokens": float(real_tokens),
            "padding_tokens": float(padded_tokens - real_tokens),
            "candidates": float(len(selected)),
        }


@dataclass(frozen=True)
class Entity:
    label: str
    text: str
    start: int
    end: int


class GLiNER:
    def __init__(self, graph: Path, tokenizer: Path, threads: int) -> None:
        self.tokenizer = Tokenizer.from_file(str(tokenizer))
        self.session = _session(graph, threads)

    def _encode(
        self, prefix: list[str], words: list[re.Match[str]]
    ) -> tuple[Encoding, dict[int, int]]:
        tokens = prefix + [word.group().lower() for word in words]
        encoded = self.tokenizer.encode(tokens, is_pretokenized=True, add_special_tokens=False)
        positions: dict[int, int] = {}
        for index, position in enumerate(encoded.word_ids):
            if position is not None:
                positions.setdefault(position, index)
        return encoded, positions

    def extract(
        self,
        text: str,
        labels: Sequence[str] = ("person", "company", "date", "project"),
    ) -> list[Entity]:
        words = list(re.finditer(r"\w+(?:[-_]\w+)*|[^\s\w]", text))[:220]
        if not words:
            return []
        prefix = ["(", "[P]", "entities", "("]
        field_indices = [1]
        for label in labels:
            field_indices.append(len(prefix))
            prefix.extend(("[E]", *label.split()))
        prefix.extend((")", ")", "[SEP_TEXT]"))
        encoded, positions = self._encode(prefix, words)
        # Control characters such as NUL tokenize to nothing and would have no position.
        kept = [word for index, word in enumerate(words) if len(prefix) + index in positions]
        if len(kept) != len(words):
            words = kept
            if not words:
                return []
            encoded, positions = self._encode(prefix, words)
        width = 8
        spans = [
            (start, end) if end < len(words) else (0, 0)
            for start in range(len(words))
            for end in range(start, start + width)
        ]
        inputs = {
            "input_ids": np.asarray([encoded.ids], dtype=np.int64),
            "attention_mask": np.ones((1, len(encoded.ids)), dtype=np.int64),
            "text_positions": np.asarray(
                [positions[len(prefix) + index] for index in range(len(words))], dtype=np.int64
            ),
            "schema_positions": np.asarray(
                [positions[index] for index in field_indices], dtype=np.int64
            ),
            "span_idx": np.asarray([spans], dtype=np.int64),
        }
        scores = np.asarray(self.session.run(None, inputs)[0])[0]
        entities = []
        for label_idx, first, delta in np.argwhere(scores >= 0.5):
            last = first + delta
            if last < len(words):
                start, end = words[first].start(), words[last].end()
                entities.append(Entity(labels[label_idx], text[start:end], start, end))
        return sorted(entities, key=lambda entity: (entity.start, entity.end, entity.label))
