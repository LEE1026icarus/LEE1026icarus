"""Import only public publication titles, citation details and honors from the portfolio."""
from dataclasses import dataclass
from html import escape
from html.parser import HTMLParser
from itertools import groupby
import re


START = "<!-- portfolio:records:start -->"
END = "<!-- portfolio:records:end -->"


@dataclass(frozen=True)
class Record:
    year: str
    title: str
    note: str = ""
    doi: str = ""


def clean(text):
    return " ".join(text.split())


class Records(HTMLParser):
    """Read paper articles or the Honors & Awards timeline, ignoring other histories."""

    def __init__(self, papers):
        super().__init__()
        self.papers = papers
        self.records = []
        self.summary = None
        self.in_awards = False
        self.depth = 0
        self.field = None
        self.row = None
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.papers:
            if tag == "article" and "data-paper" in a:
                uid = a["data-paper"]
                if not uid or uid in self.ids or self.row is not None:
                    raise ValueError("Missing or duplicate publication identifier")
                self.ids.add(uid)
                self.row = {"year": a.get("data-year") or ""}
            elif self.row is not None:
                if tag == "h2":
                    self.field = "title"
                elif tag == "p" and "venue" in a.get("class", "").split():
                    self.field = "note"
                elif tag == "a":
                    href = a.get("href") or ""
                    if re.fullmatch(r"https://doi\.org/10\.\d{4,9}/[A-Za-z0-9._;/():-]+", href):
                        self.row["doi"] = href
        elif tag == "summary":
            self.summary = ""
        elif self.in_awards:
            if tag == "div":
                if self.depth:
                    self.depth += 1
                elif "timeline-item" in a.get("class", "").split():
                    self.depth = 1
                    self.row = {}
            elif self.row is not None and self.field is None:
                self.field = {"span": "year", "h4": "title", "p": "note"}.get(tag)

    def handle_data(self, data):
        if self.summary is not None:
            self.summary += data
        elif self.row is not None and self.field:
            self.row[self.field] = self.row.get(self.field, "") + data

    def handle_endtag(self, tag):
        if tag == "summary" and self.summary is not None:
            self.in_awards = clean(self.summary).startswith("Honors & Awards")
            self.summary = None
        elif tag == "details":
            self.in_awards = False
        elif tag in ("h2", "h4", "p", "span") and self.field:
            if tag != "span" or self.field == "year":
                self.field = None
        elif tag == "article" and self.papers and self.row is not None:
            self.finish()
        elif tag == "div" and self.depth:
            self.depth -= 1
            if not self.depth:
                self.finish()

    def finish(self):
        row = {key: clean(value) for key, value in self.row.items()}
        if not row.get("title") or not re.fullmatch(r"[12]\d{3}", row.get("year", "")):
            raise ValueError("Missing record title or year")
        if self.papers and not row.get("note"):
            row["note"] = row["year"]
        self.records.append(Record(**row))
        self.row = self.field = None


def read_records(source, kind, expected):
    parser = Records(papers=kind == "publications")
    parser.feed(source)
    parser.close()
    if parser.row is not None or not parser.records or len(parser.records) != expected:
        raise ValueError(f"Portfolio {kind}: expected {expected}, parsed {len(parser.records)}")
    if len(set(parser.records)) != expected:
        raise ValueError(f"Duplicate records in {kind}")
    return sorted(parser.records, key=lambda record: record.year, reverse=True)


def listing(records):
    # No remote markup is copied. Only DOI links matching the allowlist above are used.
    lines = ["<ul>"]
    for record in records:
        title = escape(record.title)
        if record.doi:
            title = f'<a href="{escape(record.doi)}">{title}</a>'
        note = f"<br><sub>{escape(record.note)}</sub>" if record.note else ""
        lines.append(f"  <li><strong>{title}</strong>{note}</li>")
    return "\n".join([*lines, "</ul>"])


def render(publications, awards):
    parts = [f"### Publications ({len(publications)})", listing(publications[:3])]
    if len(publications) > 3:
        parts.extend([f"<details>\n<summary><b>More publications ({len(publications) - 3})</b></summary>",
                      listing(publications[3:]), "</details>"])
    parts.append(f"<details>\n<summary><b>Awards &amp; honors ({len(awards)})</b></summary>")
    for year, rows in groupby(awards, key=lambda record: record.year):
        parts.extend([f"**{year}**", listing(rows)])
    parts.append("</details>")
    return "\n\n".join(parts)


def update_records(source, counts, papers_page, profile_page):
    if source.count(START) != 1 or source.count(END) != 1 or source.index(START) >= source.index(END):
        raise ValueError("Invalid README record boundaries")
    papers = read_records(papers_page, "publications", counts["publications"])
    awards = read_records(profile_page, "awards", counts["awards"])
    return (source.split(START)[0] + START + "\n\n" + render(papers, awards)
            + "\n\n" + END + source.split(END)[1])
