"""Downloads for the cross-domain confirmation, refused for anything the licence register does
not clear (spec 005 FR-13)."""

from hashlib import sha256
from pathlib import Path

from config.domains import REGISTER, DomainSource
from connectors.corpus.releases import download


def cleared(name: str) -> DomainSource:
    """The register entry for name, if it may be downloaded; otherwise ValueError."""
    entry = next((source for source in REGISTER if source.name == name), None)
    if entry is None:
        raise ValueError(f"{name} is not in the licence register")
    if entry.verdict != "usable":
        raise ValueError(f"{name} is {entry.verdict} in the licence register: {entry.reason}")
    if not entry.revision:
        raise ValueError(f"{name} has no pinned revision in the licence register")
    return entry


def fetch_source(name: str, asset: str, cache: Path, headers: dict[str, str] | None = None) -> Path:
    """A Hugging Face dataset file at the pinned revision, or, for a source pinned by checksums,
    the asset URL, verified against its sha256."""
    entry = cleared(name)
    pinned = dict(entry.assets)
    if pinned:
        if asset not in pinned:
            raise ValueError(f"{asset} is not a pinned asset of {name}")
        target = cache / "domains" / sha256(asset.encode()).hexdigest()[:16] / Path(asset).name
        if not target.is_file():
            download(asset, target, headers)
        digest = sha256(target.read_bytes()).hexdigest()
        if digest != pinned[asset]:
            target.unlink()
            raise ValueError(f"{asset} does not match its pinned sha256")
        return target
    target = cache / entry.name / entry.revision / asset
    if target.is_file():
        return target
    base = f"https://huggingface.co/datasets/{entry.name}/resolve/{entry.revision}"
    return download(f"{base}/{asset}?download=true", target, headers)
