"""Sync the two Research & Writing graphics and README from public portfolio data."""
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import urlopen
from xml.etree import ElementTree

from records import update_records

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://www.leesunhyoung.com/"
FIELDS = {"논문": "publications", "수상": "awards", "프로젝트": "projects", "특허": "patents"}
ORDER = (*FIELDS.values(), "posts")


class Portfolio(HTMLParser):
    """Read named homepage milestones and cross-check post cards against their articles."""

    def __init__(self):
        super().__init__()
        self.metrics = {}
        self.links = set()
        self.articles = set()
        self.value = None
        self.label = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        classes = a.get("class", "").split()
        if tag == "li" and "count" in classes:
            self.value = a.get("data-value", "")
        if tag == "span" and "label" in classes and self.value is not None:
            self.label = True
        if tag == "a" and "card" in classes and a.get("data-slug"):
            if a.get("href") != f'/posts/{a["data-slug"]}/':
                raise ValueError("Inconsistent post URL")
            self.links.add(a["data-slug"])
        if tag == "article" and a.get("data-letter"):
            self.articles.add(a["data-letter"])

    def handle_data(self, data):
        key = FIELDS.get(data.strip())
        if self.label and key:
            if key in self.metrics or not re.fullmatch(r"[1-9][0-9]{0,3}", self.value):
                raise ValueError(f"Invalid or duplicate milestone: {key}")
            self.metrics[key] = int(self.value)

    def handle_endtag(self, tag):
        if tag in ("span", "li"):
            self.label = False
        if tag == "li":
            self.value = None


def read_counts(home, posts):
    page = Portfolio()
    page.feed(home)
    page.close()
    if set(page.metrics) != set(FIELDS.values()):
        raise ValueError("Missing portfolio milestones")
    archive = Portfolio()
    archive.feed(posts)
    archive.close()
    if not archive.links or archive.links != archive.articles or len(archive.links) > 9999:
        raise ValueError("Incomplete posts archive")
    return dict(page.metrics, posts=len(archive.links))


def counted(n, noun):
    return f"{n} {noun}" + ("" if n == 1 else "s")


def update_card(source, counts):
    for field in ORDER:
        pattern = rf'(<text [^>]*data-metric="{field}"[^>]*>)[0-9]+(</text>)'
        source, matches = re.subn(pattern, lambda m: m[1] + str(counts[field]) + m[2], source)
        if matches != 1:
            raise ValueError(f"Expected a single {field} counter")
    source = re.sub(r'>Patent filings?</text>', '>Patent filing' +
                    ('' if counts["patents"] == 1 else 's') + '</text>', source)
    ElementTree.fromstring(source)
    return source


def update_readme(source, counts):
    alt = (counted(counts["publications"], "publication") +
           f', {counts["awards"]} honors and awards, ' + counted(counts["projects"], "project") +
           ', ' + counted(counts["patents"], "patent filing") + ' and ' + counted(counts["posts"], "post"))
    result, matches = re.subn(r'(<img src="assets/research\.svg" [^>]*alt=")[^"]*(")',
                              lambda m: m[1] + alt + m[2], source)
    if matches != 1:
        raise ValueError("Missing or duplicate research image")
    return result


def sync(root, counts, papers_page, profile_page):
    # Render and validate every output before changing any file.
    outputs = {}
    for name in ("research.svg", "research-mobile.svg"):
        path = root / "assets" / name
        outputs[path] = update_card(path.read_text(encoding="utf-8"), counts)
    readme = root / "README.md"
    source = update_readme(readme.read_text(encoding="utf-8"), counts)
    outputs[readme] = update_records(source, counts, papers_page, profile_page)
    for path, content in outputs.items():
        if path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")


def fetch(path):
    with urlopen(SITE + path, timeout=25) as response:
        if response.status != 200 or not response.geturl().startswith(SITE):
            raise ValueError("Unexpected portfolio response")
        return response.read().decode("utf-8")


if __name__ == "__main__":
    counts = read_counts(fetch(""), fetch("posts/"))
    print("Portfolio totals", counts)
    sync(ROOT, counts, fetch("publications/"), fetch("portfolio/"))
    print("Verified publication and award lists against both totals.")
