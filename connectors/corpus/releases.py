import heapq
import json
from collections.abc import Iterator
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import cast

import httpx
import pyarrow.parquet as pq

from config.sources import Release
from core.retrieval.corpus import Document, Question, stable_order


def fetch(release: Release, asset: str, cache: Path) -> Path:
    target = cache / release.name / release.revision / asset
    if target.is_file():
        return target
    if not release.base.startswith("https://huggingface.co/"):
        raise ValueError("Only pinned Hugging Face releases are supported")
    return download(f"{release.base}/{asset}?download=true", target)


def download(url: str, target: Path, headers: dict[str, str] | None = None) -> Path:
    """Stream url to target through a temporary file, retrying twice; a 401 or 404 is final."""
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        temporary = None
        try:
            with (
                httpx.stream(
                    "GET",
                    url,
                    timeout=60,
                    follow_redirects=True,
                    headers={"Accept-Encoding": "identity", **(headers or {})},
                ) as response,
                NamedTemporaryFile(dir=target.parent, delete=False) as output,
            ):
                temporary = Path(output.name)
                response.raise_for_status()
                for block in response.iter_bytes(chunk_size=2**20):
                    output.write(block)
                declared_size = response.headers.get("content-length")
                encoded = response.headers.get("content-encoding", "identity") != "identity"
                if declared_size and not encoded and output.tell() != int(declared_size):
                    raise OSError(f"Incomplete download from {url}")
                if response.status_code != 200:
                    raise OSError(f"Unexpected HTTP status {response.status_code} from {url}")
            temporary.replace(target)
            return target
        except (OSError, httpx.HTTPError) as error:
            missing = isinstance(error, httpx.HTTPStatusError) and error.response.status_code in (
                401,
                404,
            )
            if attempt == 2 or missing:
                raise OSError(f"Could not download {url}: {error}") from error
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    raise RuntimeError(f"Download attempts exhausted for {url}")


def license_record(release: Release, cache: Path) -> dict[str, str]:
    card = fetch(release, "README.md", cache).read_text()
    license_data = fetch(release, release.license_file, cache).read_bytes()
    markers = {
        "MIT": ("mit license", "permission is hereby granted", "license: mit"),
        "Apache-2.0": ("apache license", "version 2.0"),
    }
    if not any(marker in license_data.decode().lower() for marker in markers[release.license]):
        raise ValueError(f"License evidence does not match {release.name}")
    if f"license: {release.license.lower()}" not in card.lower():
        raise ValueError(f"Model or dataset card disagrees with the license for {release.name}")
    return {
        "name": release.name,
        "revision": release.revision,
        "license": release.license,
        "decision": "accepted",
        "source": f"{release.base}/README.md",
        "license_source": f"{release.base}/{release.license_file}",
        "license_sha256": sha256(license_data).hexdigest(),
        "checked_on": "2026-12-17",
    }


def rows(path: Path, columns: list[str] | None = None) -> Iterator[dict[str, object]]:
    if path.suffix == ".jsonl":
        with path.open() as source:
            for line in source:
                if line.strip():
                    yield cast("dict[str, object]", json.loads(line))
        return
    reader = pq.ParquetFile(path)
    if columns is None:
        columns = reader.schema_arrow.names
    for batch in reader.iter_batches(batch_size=512, columns=columns):
        yield from cast("list[dict[str, object]]", batch.to_pylist())


def documents(path: Path, org: bool = False) -> Iterator[Document]:
    source_field = "doc_type" if org else "source_type"
    text_field = "body" if org else "content"
    for row in rows(path, ["doc_id", "title", source_field, text_field]):
        doc_id = row["doc_id"]
        if not isinstance(doc_id, str) or not doc_id:
            raise ValueError(f"Missing source ID in {path.name}")
        yield Document(
            doc_id,
            str(row["title"] or ""),
            str(row[source_field] or ""),
            str(row[text_field] or ""),
        )


def questions(path: Path, org: bool = False) -> list[Question]:
    text_field = "question_text" if org else "question"
    gold_field = "evidence_chain" if org else "expected_doc_ids"
    result = []
    for row in rows(path):
        text, key, gold = row[text_field], row["question_id"], row.get(gold_field)
        if not isinstance(text, str) or not text.strip() or not isinstance(key, str) or not key:
            raise ValueError(f"Invalid benchmark question in {path.name}")
        if gold is not None and (
            not isinstance(gold, list) or not all(isinstance(value, str) for value in gold)
        ):
            raise ValueError(f"Invalid relevance labels in {path.name}")
        result.append(
            Question(key, text, str(row["question_type"]), frozenset(cast("list[str]", gold or [])))
        )
    if not result or not any(question.gold for question in result):
        raise ValueError(f"No benchmark relevance labels available in {path.name}")
    return result


def org_annotations(
    path: Path, seed: int, limit: int = 200
) -> list[tuple[str, str, tuple[str, ...]]]:
    sample = heapq.nsmallest(
        limit,
        rows(path, ["doc_id", "body", "date", "actors"]),
        key=lambda row: stable_order(seed, str(row["doc_id"])),
    )
    labels = []
    for row in sample:
        actors = json.loads(str(row["actors"] or "[]"))
        if not isinstance(actors, list):
            raise ValueError("OrgForge actor annotations must be a list")
        labels.append(
            (
                str(row["body"] or ""),
                str(row["date"] or ""),
                tuple(
                    sorted({value for value in actors if isinstance(value, str) and value.strip()})
                ),
            )
        )
    return labels
