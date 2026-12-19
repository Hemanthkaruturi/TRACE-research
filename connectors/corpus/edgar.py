"""SEC EDGAR 10-K filings (spec 005 FR-5, RFC-0006 rows 16 and 27): every original 10-K filed
in a calendar year, a seeded draw stratified by SIC division, and the drawn filings as text.
Requests carry Hemanth's User-Agent and stay under 10 a second (NFR-4)."""

import json
import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from datetime import date
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx

from config.confirmation import (
    EDGAR_BACKOFF_SECONDS,
    EDGAR_REQUESTS_PER_SECOND,
    EDGAR_STOP_AFTER,
    SEED,
)
from connectors.corpus.domain_sources import Domain
from connectors.corpus.web_text import html_blocks
from core.retrieval.corpus import Document, stable_order

LOG = logging.getLogger(__name__)
NAME = "SEC EDGAR 10-K filings"
ARCHIVES = "https://www.sec.gov/Archives"
# The SIC manual's divisions, by the first two digits of the code.
DIVISIONS = (
    ("A", 1, 9),  # agriculture, forestry and fishing
    ("B", 10, 14),  # mining
    ("C", 15, 17),  # construction
    ("D", 20, 39),  # manufacturing
    ("E", 40, 49),  # transportation, communications, utilities
    ("F", 50, 51),  # wholesale trade
    ("G", 52, 59),  # retail trade
    ("H", 60, 67),  # finance, insurance and real estate
    ("I", 70, 89),  # services
    ("J", 91, 99),  # public administration
)


@dataclass(frozen=True)
class Filing:
    cik: int
    company: str
    filed: str
    accession: str


def division(sic: str) -> str | None:
    """The SIC division of a four-digit code; None for a missing or unassigned code."""
    if not sic.isdigit():
        return None
    major = int(sic) // 100
    return next((name for name, low, high in DIVISIONS if low <= major <= high), None)


def original_ten_ks(form_index: str) -> list[Filing]:
    """Original 10-Ks in a full-index form.idx: form type exactly 10-K, never 10-K/A or 10-KT."""
    found = []
    for line in form_index.splitlines():
        parts = line.split()
        if len(parts) >= 5 and parts[0] == "10-K" and parts[-3].isdigit():
            path = parts[-1]
            accession = path.rsplit("/", 1)[-1].removesuffix(".txt")
            found.append(Filing(int(parts[-3]), " ".join(parts[1:-3]), parts[-2], accession))
    return found


def latest_per_company(filings: list[Filing]) -> dict[int, Filing]:
    """Each company's latest original 10-K (a company changing its fiscal year files two)."""
    latest: dict[int, Filing] = {}
    for filing in filings:
        if filing.cik not in latest or (filing.filed, filing.accession) > (
            latest[filing.cik].filed,
            latest[filing.cik].accession,
        ):
            latest[filing.cik] = filing
    return latest


def allocate(sizes: Mapping[str, int], total: int) -> dict[str, int]:
    """total spread evenly over the divisions: one each in division order, round after round,
    skipping a division once all its companies are taken."""
    taken = dict.fromkeys(sizes, 0)
    while sum(taken.values()) < min(total, sum(sizes.values())):
        for name in sorted(sizes):
            if taken[name] < sizes[name] and sum(taken.values()) < total:
                taken[name] += 1
    return taken


def draw(divisions: Mapping[int, str], total: int, seed: int = SEED) -> list[int]:
    """CIKs drawn evenly across SIC divisions, each division's in seeded order."""
    members: dict[str, list[int]] = {}
    for cik, name in divisions.items():
        members.setdefault(name, []).append(cik)
    quota = allocate({name: len(ciks) for name, ciks in members.items()}, total)
    drawn = []
    for name, ciks in sorted(members.items()):
        ordered = sorted(ciks, key=lambda cik: stable_order(seed, f"sec:{cik}"))
        drawn += ordered[: quota[name]]
    return sorted(drawn)


def primary_document(submissions: Mapping[str, object], accession: str) -> str | None:
    recent = submissions.get("filings", {})
    rows = recent.get("recent", {}) if isinstance(recent, dict) else {}
    numbers = rows.get("accessionNumber", [])
    if accession in numbers:
        return str(rows["primaryDocument"][numbers.index(accession)])
    return None


class Edgar:
    """EDGAR over HTTP: a cached file is never fetched again; a 403 or 429 waits ten minutes,
    and three in a row stop the run (plan, failure handling)."""

    def __init__(
        self,
        user_agent: str,
        cache: Path,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.cache = cache / "edgar"
        self.client = client or httpx.Client(timeout=60, follow_redirects=True)
        self.headers = {"User-Agent": user_agent, "Accept-Encoding": "identity"}
        self.sleep = sleep
        self.last = 0.0

    def get(self, url: str, name: str) -> Path:
        target = self.cache / name
        if target.is_file():
            return target
        refused = 0
        while True:
            self.sleep(max(0.0, self.last + 1 / EDGAR_REQUESTS_PER_SECOND - time.monotonic()))
            self.last = time.monotonic()
            response = self.client.get(url, headers=self.headers)
            if response.status_code not in (403, 429):
                break
            refused += 1
            if refused == EDGAR_STOP_AFTER:
                raise RuntimeError(f"EDGAR refused {refused} requests in a row; stopped")
            LOG.warning(
                "EDGAR answered %d; waiting %d s", response.status_code, EDGAR_BACKOFF_SECONDS
            )
            self.sleep(EDGAR_BACKOFF_SECONDS)
        response.raise_for_status()
        target.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=target.parent, delete=False) as out:
            out.write(response.content)
        Path(out.name).replace(target)
        return target


def _companies(edgar: Edgar, population: Mapping[int, Filing]) -> dict[int, dict[str, str]]:
    """SIC and primary document per company, kept in one small cache file so an interrupted
    scan resumes; the submissions files themselves are not kept."""
    path = edgar.cache / "companies.json"
    known: dict[str, dict[str, str]] = json.loads(path.read_text()) if path.is_file() else {}
    for count, (cik, filing) in enumerate(sorted(population.items()), 1):
        if str(cik) in known:
            continue
        url = f"https://data.sec.gov/submissions/CIK{cik:010d}.json"
        fetched = edgar.get(url, f"submissions/CIK{cik:010d}.json")
        submissions = json.loads(fetched.read_text())
        fetched.unlink()
        known[str(cik)] = {
            "sic": str(submissions.get("sic") or ""),
            "primary": primary_document(submissions, filing.accession) or "",
        }
        if count % 250 == 0:
            path.write_text(json.dumps(known))
            LOG.info("EDGAR: %d of %d companies read", count, len(population))
    path.write_text(json.dumps(known))
    return {int(cik): fields for cik, fields in known.items()}


def draw_filings(edgar: Edgar, year: int, total: int) -> dict[str, object]:
    """The pin record (RFC-0006 Changes, 2026-12-19): the population, the draw and, for each
    drawn filing, its accession number, URL and sha256."""
    indexes, filings = [], []
    for quarter in range(1, 5):
        url = f"{ARCHIVES}/edgar/full-index/{year}/QTR{quarter}/form.idx"
        path = edgar.get(url, f"full-index/{year}-QTR{quarter}-form.idx")
        indexes.append({"url": url, "sha256": sha256(path.read_bytes()).hexdigest()})
        filings += original_ten_ks(path.read_text(encoding="latin-1"))
    population = latest_per_company(filings)
    companies = _companies(edgar, population)
    divisions = {cik: d for cik in population if (d := division(companies[cik]["sic"]))}
    drawn = []
    for cik in draw({c: d for c, d in divisions.items() if companies[c]["primary"]}, total):
        filing, primary = population[cik], companies[cik]["primary"]
        url = f"{ARCHIVES}/edgar/data/{cik}/{filing.accession.replace('-', '')}/{primary}"
        path = edgar.get(url, f"filings/{filing.accession}/{primary}")
        drawn.append(
            asdict(filing)
            | {"sic": companies[cik]["sic"], "division": divisions[cik], "url": url}
            | {"sha256": sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}
        )
    by_division: dict[str, int] = {}
    for name in divisions.values():
        by_division[name] = by_division.get(name, 0) + 1
    return {
        "year": year,
        "seed": SEED,
        "drawn_on": date.today().isoformat(),
        "population": {
            "companies": len(population),
            "by_division": dict(sorted(by_division.items())),
            "excluded": {
                "no SIC division": sum(1 for cik in population if cik not in divisions),
                "no primary document found": sum(
                    1 for cik in divisions if not companies[cik]["primary"]
                ),
            },
        },
        "indexes": indexes,
        "filings": drawn,
    }


def sec_filings(edgar: Edgar, pin: Path) -> Domain:
    """The pinned filings as documents; a filing whose bytes differ from its pin is refused,
    and one the HTML reader gives no text for counts as a parse failure."""
    domain = Domain(NAME, [], {}, [])
    for item in json.loads(pin.read_text())["filings"]:
        path = edgar.get(
            item["url"], f"filings/{item['accession']}/{item['url'].rsplit('/', 1)[1]}"
        )
        if sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"{item['url']} differs from its pinned sha256")
        blocks = html_blocks(path.read_text(encoding="utf-8", errors="replace"))
        if not blocks:
            domain.parse_failures["html"] = domain.parse_failures.get("html", 0) + 1
            continue
        title = f"{item['company']} 10-K filed {item['filed']}"
        text = "\n\n".join(block.text for block in blocks)
        domain.documents.append(Document(item["accession"], title, NAME, text))
        domain.blocks[item["accession"]] = blocks
    return domain
