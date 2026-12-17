from collections.abc import Sequence

import numpy as np
from lightgbm import LGBMRanker
from numpy.typing import NDArray
from sklearn.cluster import MiniBatchKMeans

from connectors.search.models import Matrix
from core.retrieval.corpus import Question, Unit
from core.retrieval.scoring import Hit, reciprocal_rank


class Hierarchy:
    def __init__(self, matrix: Matrix, seed: int) -> None:
        self.matrix = matrix
        leaf_count = min(len(matrix), max(4, round(len(matrix) ** 0.5 / 2)))
        leaf = MiniBatchKMeans(n_clusters=leaf_count, random_state=seed, n_init=1)
        self.groups: NDArray[np.int32] = np.asarray(leaf.fit_predict(matrix), dtype=np.int32)
        self.centers: Matrix = np.asarray(leaf.cluster_centers_, dtype=np.float32)
        parent = MiniBatchKMeans(n_clusters=min(5, leaf_count), random_state=seed, n_init=1)
        self.parents: NDArray[np.int32] = np.asarray(
            parent.fit_predict(self.centers), dtype=np.int32
        )
        self.parent_centers: Matrix = np.asarray(parent.cluster_centers_, dtype=np.float32)

    @property
    def bytes(self) -> int:
        return (
            self.groups.nbytes
            + self.centers.nbytes
            + self.parents.nbytes
            + self.parent_centers.nbytes
        )

    def expand(self, direct: Sequence[Hit], vector: Matrix) -> list[Hit]:
        parents = np.argsort(-(self.parent_centers @ vector), kind="stable")[:2]
        allowed = np.flatnonzero(np.isin(self.parents, parents))
        leaf_scores = self.centers[allowed] @ vector
        leaves = allowed[np.argsort(-leaf_scores, kind="stable")[:4]]
        pool = np.flatnonzero(np.isin(self.groups, leaves))
        scores = self.matrix[pool] @ vector
        routed = [
            Hit(int(pool[index]), float(scores[index]))
            for index in np.argsort(-scores, kind="stable")[:100]
        ]
        return reciprocal_rank(direct, routed)


def features(rank: Sequence[Hit], units: Sequence[Unit], text: str) -> Matrix:
    words = set(text.lower().split())
    return np.asarray(
        [
            (
                hit.score,
                1 / (index + 1),
                len(words.intersection(units[hit.index].index_text.lower().split())),
            )
            for index, hit in enumerate(rank)
        ],
        dtype=np.float32,
    )


class Promotion:
    def __init__(
        self, training: Sequence[tuple[Question, list[Hit]]], units: Sequence[Unit], seed: int
    ) -> None:
        queries, labels, sizes = [], [], []
        for question, hits in training:
            selected = hits[:50]
            target = [int(units[hit.index].source_id in question.gold) for hit in selected]
            if not target or all(target) or not any(target):
                continue
            queries.append(features(selected, units, question.text))
            labels.extend(target)
            sizes.append(len(target))
        if len(sizes) < 3:
            raise ValueError("Fewer than three development queries have mixed relevance labels")
        self.examples = len(labels)
        self.model = LGBMRanker(
            objective="lambdarank",
            n_estimators=20,
            min_child_samples=5,
            num_leaves=7,
            n_jobs=2,
            random_state=seed,
            verbosity=-1,
        )
        self.model.fit(np.concatenate(queries), labels, group=sizes)

    def rank(self, question: str, ranking: Sequence[Hit], units: Sequence[Unit]) -> list[Hit]:
        chosen = list(ranking[:50])
        if not chosen:
            return []
        scores = np.asarray(self.model.predict(features(chosen, units, question)))
        indices = np.argsort(-scores, kind="stable")
        return [Hit(chosen[i].index, float(scores[i])) for i in indices] + list(ranking[50:])
