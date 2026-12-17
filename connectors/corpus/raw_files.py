from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
from pathlib import Path

from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas


class _VisibleText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.text: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self.hidden += 1

    def handle_endtag(self, tag: str) -> None:
        if self.hidden and tag in {"script", "style"}:
            self.hidden -= 1

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.text.append(data)


def read_raw(path: Path) -> str:
    match path.suffix.lower():
        case ".pdf":
            return "\n".join(page.extract_text() for page in PdfReader(path).pages)
        case ".eml":
            message = BytesParser(policy=policy.default).parsebytes(path.read_bytes())
            part = message.get_body(preferencelist=("plain",))
            if part is None:
                raise ValueError(f"No plain-text email body in {path.name}")
            return str(part.get_content())
        case ".html":
            parser = _VisibleText()
            parser.feed(path.read_text())
            return "\n".join(parser.text)
        case ".txt":
            return path.read_text()
        case _:
            raise ValueError(f"Unknown document format: {path.suffix}")


def raw_fixtures(directory: Path) -> list[dict[str, object]]:
    directory.mkdir(parents=True, exist_ok=True)
    fixtures = {
        "policy.txt": "The customer export retention period is 90 days.",
        "meeting.eml": "The sandbox rollout starts on January 2, 2026.",
        "wiki.html": "Browse permissions apply to the pilot tenant.",
        "memo.pdf": "Backfill cost is charged per thousand records.",
    }
    for name, gold in fixtures.items():
        path = directory / name
        match path.suffix:
            case ".eml":
                email = EmailMessage()
                email["Subject"] = "Pilot fixture"
                email.set_content(f"Hello team,\n\n{gold}\n\nThanks.")
                path.write_bytes(email.as_bytes())
            case ".html":
                path.write_text(f"<html><p>{escape(gold)}</p><script>archive text</script></html>")
            case ".pdf":
                canvas = Canvas(str(path), invariant=1)
                canvas.drawString(50, 750, gold)
                canvas.save()
            case _:
                path.write_text(gold + "\n")
    result = []
    for name, gold in fixtures.items():
        path = directory / name
        text = read_raw(path)
        start = text.find(gold)
        result.append(
            {
                "format": path.suffix[1:],
                "source_id": name,
                "file_sha256": sha256(path.read_bytes()).hexdigest(),
                "parsed_text_sha256": sha256(text.encode()).hexdigest(),
                "evidence": gold,
                "start": start,
                "end": start + len(gold),
                "span_resolves": start >= 0,
            }
        )
    return result
