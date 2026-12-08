"""The pages, written as static HTML to ``data/site/`` (`landlords build`), and served locally (`landlords serve`).

Every page reads without JavaScript, sets no cookies and loads nothing from anywhere else. Every sentence comes from
config/wording.toml. Every figure links to the published file it comes from, listed at the foot of the page.
"""

from __future__ import annotations

import html
import json
import re
import shutil
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlencode

from landlords.config import Settings, load_toml
from landlords.profile import build_profiles
from landlords.score import rules
from landlords.statements import slot

# The stylesheet, a file of its own (docs/DESIGN.md). The build gives it a fingerprinted name (``build`` below).
CSS_FILE = Path(__file__).parent / "static" / "styles.css"


def esc(x) -> str:
    return html.escape(str(x), quote=True)


def fill(template: str, **values) -> str:
    """A wording.toml sentence with its {placeholders} filled, escaped for HTML."""
    return esc(template.format(**values))


def pct(v: float | None) -> str:
    return "–" if v is None else f"{v:.1f}%"


def nice_date(d) -> str:
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return f"{d.day} {d:%B %Y}" if d else ""


def year(period) -> str:
    """A financial year as the site writes it, "2025/26", as the regulator does. The Ombudsman's files and our
    record of them say "2025-26", which is kept as published in the downloads."""
    return re.sub(r"^(\d{4})-(\d{2})$", r"\1/\2", str(period or ""))


def file_title(text: str) -> str:
    """A file's title as its publisher's page gives it, without the file type and size some add in brackets
    ("Landlords performance data tables ( xlsx ) ( xlsx, 0.4 MB)"): a page gives those once, itself (``file_size``)."""
    return re.sub(r"\s*\(\s*(xlsx|xls|ods|csv|pdf|zip|json)\b[^)]*\)", "", text, flags=re.I).strip()


def file_size(n: int) -> str:
    """A file's size for readers: "390 KB" under a megabyte, else "12.2 MB"."""
    return f"{-(-n // 1024):,} KB" if n < 1024 * 1024 else f"{n / (1024 * 1024):,.1f} MB"


def month(d) -> str:
    """A date as a month and year ("October 2026"), for the short descriptions search results show."""
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    return f"{d:%B %Y}" if d else ""


DESCRIPTION_MAX = 160   # characters of a description before search results cut it short


def titled(lead: str, w: dict) -> str:
    """A page's title: what it is about, then the site's name, whatever the length (the family's "Page name | Site
    name"; docs/DECISIONS.md, 28)."""
    return f"{lead} | {w['site']['name']}"


def first_fit(*sentences: str, most: int = DESCRIPTION_MAX) -> str:
    """As many of the sentences as fit in ``most`` characters, in order, skipping any that would not fit."""
    out = ""
    for x in sentences:
        if x and len(f"{out} {x}".strip()) <= most:
            out = f"{out} {x}".strip()
    return out


class Sources:
    """Numbers the files a page uses, and gives the link for each figure."""

    def __init__(self, sources: list[dict]):
        self.items = sources
        self.number = {s["sha"]: i + 1 for i, s in enumerate(sources)}

    def ref(self, *shas: str) -> str:
        nums = sorted({self.number[s] for s in shas if s in self.number})
        if not nums:
            return ""
        links = ", ".join(f'<a href="#source-{n}">[{n}]</a>' for n in nums)
        return f'<p class="src">Source: {links}</p>'

    def html(self, w: dict) -> str:
        if not self.items:
            return ""
        lis = []
        for i, s in enumerate(self.items, 1):
            title = esc(file_title(s.get("title") or s.get("file", "")))
            # the file's type and size, so a reader on a phone knows what the link downloads
            kind = s.get("file", "").rpartition(".")[2].upper() if "." in s.get("file", "") else ""
            about = ", ".join(x for x in (kind, file_size(s["bytes"]) if s.get("bytes") else "") if x)
            lis.append(
                f'<li id="source-{i}">{esc(s.get("publisher", ""))}, <a href="{esc(s.get("page", ""))}"'
                f' data-wts-conversion="source_opened">{title}</a> ({esc(year(s.get("period", "")))}).'
                f' <a href="{esc(s.get("url", ""))}" data-wts-conversion="source_opened">The file</a>'
                f'{f" ({esc(about)})" if about else ""}, downloaded '
                f'{esc(nice_date(s["fetched_at"][:10]) if s.get("fetched_at") else "")}. {esc(s.get("licence", ""))}.</li>')
        return (f'<section aria-labelledby="sources"><h2 id="sources">{esc(w["sources"]["heading"])}</h2>'
                f'<p>{esc(w["sources"]["intro"])}</p><ol class="sources">{"".join(lis)}</ol></section>')


# The header's menu: each link's page, from the site's root. The family's rule (docs/DECISIONS.md, 21): the site's
# main tasks, and no Methodology, which is in the footer with About ([footer] in config/wording.toml). Links name a
# page's folder ("areas/"), never its index.html, so there is one address for each page (the server sends any
# ".../index.html" address to its folder: src/landlords/api.py).
NAV = [("", "Find a landlord"), ("areas/", "Areas"), ("compare/", "Compare"), ("rights/", "Your rights")]


_LAUNCHED = False
_SITE: dict = {}
# The measurement switch ([ads] in config/settings.toml; docs/DECISIONS.md, 20), as set by the current build: the
# Google tag's ID while it is on, else "". Off, the pages carry nothing of it but the family kit's inert
# data-wts-conversion attributes (on the Donate link, the sources, the downloads and the thank-you pages).
_MEASURE = ""
# The conversions this site has, for the kit's measure.js (the banner names only these)
MEASURES = "source_opened download donate_click report_sent"
_TAG = re.compile(r"(?:AW|G|GT)-[A-Za-z0-9]+")


def measure_tag(settings: Settings) -> str:
    """The Google tag's ID when [ads] measurement is on with a valid tag, else "" (off)."""
    ads = settings.section("ads")
    tag = str(ads.get("tag") or "").strip()
    return tag if ads.get("measurement") and _TAG.fullmatch(tag) else ""


def measuring() -> str:
    """The Google tag's ID if the current build measures (docs/DECISIONS.md, 20), else ""."""
    return _MEASURE
# The files every page uses (stylesheets, scripts, icons, fonts, the link card), by their plain name, and where this
# build put them: under assets/, with a fingerprint of their content in the name ("assets/styles.3f9a2c1d.css"). A
# changed file gets a new address that no cache (Cloudflare's, a browser's) has seen, so a page never meets an old
# stylesheet. The shared front door and the API tell caches to keep anything under /assets/ for a year.
_ASSETS: dict[str, str] = {}
ASSETS = "assets"
STATIC = Path(__file__).parent / "static"
# The Where They Stand family kit, copied in by the kit's own script and never edited here (docs/DESIGN.md, "The
# family kit"): the endorsement, the footer shelf, the head partial (icons, theme colour, link card), the family
# stylesheet and the fonts. The kit's partials name their files under /family/; the build serves those files
# under assets/ with fingerprinted names instead, like the site's own, and changes the addresses in the partials.
FAMILY = Path(__file__).parent / "family"
FAMILY_FILES = ("kit.css", "icon.svg", "favicon.ico", "apple-touch-icon.png", "icon-512.png", "card.png",
                "site.webmanifest")
_PARTS: dict[str, str] = {}
UP = "@@UP@@"   # stands for the way up to the site's root ("../../") in the kit's partials, filled in per page
# <body>'s classes: the family kit's base (the page as a column, its type, links and focus ring), its headings in
# Source Serif 4, and this site's cloth, which gives the header band, the links and the focus ring their colour
BODY = "wts-base wts-headings wts-cloth--landlords"


def to(up: str, address: str) -> str:
    """A link from a page ``up`` below the root ("../../") to a page's address from the root ("areas/"; "" for the
    home page). Links are relative, so a build's pages also work where they are looked at before they are approved
    (/admin/preview/<token>/, src/landlords/api.py)."""
    return up + address or "./"


def asset(name: str) -> str:
    return _ASSETS.get(name, name)


def fingerprint(name: str, content: bytes) -> str:
    import hashlib

    stem, _, ext = name.rpartition(".")
    return f"{stem}.{hashlib.sha256(content).hexdigest()[:10]}.{ext}"


def write_assets(out: Path, measure: bool = False) -> dict[str, str]:
    """Copy the stylesheets, scripts, icons, fonts and link card into ``out/assets/`` under fingerprinted names, and
    return where each went. The fonts go first, because the kit's stylesheet, kit.css (its fonts.css, family.css and
    briefing.css in one file since kit 2.7.0), names them: it is written with their new names in it. The kit's favicon is also copied to the root, where browsers ask for it whatever a page says. The
    kit's measure.js is copied only when ``measure`` (the measurement switch is on)."""
    folder = out / ASSETS
    (folder / "fonts").mkdir(parents=True)
    names: dict[str, str] = {}
    kit_css = (FAMILY / "kit.css").read_text()
    for font in sorted((FAMILY / "fonts").glob("*.woff2")):
        new = fingerprint(font.name, font.read_bytes())
        shutil.copy(font, folder / "fonts" / new)
        names[f"fonts/{font.name}"] = f"{ASSETS}/fonts/{new}"
        kit_css = kit_css.replace(f"url(fonts/{font.name})", f"url(fonts/{new})")
    missing = [u for u in re.findall(r"url\((fonts/[^)]+)\)", kit_css) if f"{ASSETS}/{u}" not in names.values()]
    if missing:
        raise RuntimeError(f"the kit's kit.css names fonts that aren't in src/landlords/family/fonts/: {missing}")
    if re.search(r"url\(", CSS_FILE.read_text()):
        raise RuntimeError("styles.css names a file: fonts come from the family kit's kit.css")
    files = {"kit.css": kit_css.encode()}
    files |= {name: (FAMILY / name).read_bytes() for name in FAMILY_FILES if name not in ("kit.css", "site.webmanifest")}
    files |= {"styles.css": CSS_FILE.read_bytes()}
    files |= {name: (STATIC / name).read_bytes() for name in ("search.js", "compare.js", "filter.js", "sort.js")}
    files["print.js"] = (FAMILY / "print.js").read_bytes()
    if measure:
        files["measure.js"] = (FAMILY / "measure.js").read_bytes()
    for name, content in files.items():
        names[name] = f"{ASSETS}/{fingerprint(name, content)}"
        (out / names[name]).write_bytes(content)
    # the kit's web manifest names its icons under /family/: here they are beside it in assets/, renamed
    manifest = (FAMILY / "site.webmanifest").read_text()
    manifest = re.sub(r'"/family/([^"]+)"', lambda m: f'"{names[m[1]].removeprefix(ASSETS + "/")}"', manifest)
    names["site.webmanifest"] = f"{ASSETS}/{fingerprint('site.webmanifest', manifest.encode())}"
    (out / names["site.webmanifest"]).write_text(manifest)
    shutil.copy(FAMILY / "favicon.ico", out / "favicon.ico")
    # the kit's VERSION at /family/VERSION, as on every site of the family: the charity's nightly family check reads
    # it to confirm the live pages carry the current kit (the kit's other files are under assets/, renamed)
    (out / "family").mkdir(exist_ok=True)
    shutil.copy(FAMILY / "VERSION", out / "family" / "VERSION")
    # how to report a security problem, at the address RFC 9116 gives (SECURITY.md; the site's API answers the same
    # address from the same file, so new code serves it before the next pages are approved)
    (out / ".well-known").mkdir(exist_ok=True)
    shutil.copy(STATIC / "security.txt", out / ".well-known" / "security.txt")
    # for the API's own pages (the approval page), which use this build's stylesheets
    (out / "assets.json").write_text(json.dumps(names, indent=1) + "\n")
    return names


def family_parts(names: dict[str, str]) -> dict[str, str]:
    """The kit's partials for this build: the head (with each /family/ file at its address under assets/), the
    publisher's structured data, the endorsement, the footer shelf and the footer under it (whose links, from the
    site's root in the kit's copy, are written from the page's own folder: ``UP`` stands for the way up)."""
    head = (FAMILY / "head.html").read_text().strip()
    # the link card's address is a full one, on the site's own domain; the rest are from the root
    head = re.sub(r'"(https://[^"/]+)/family/([^"]+)"', lambda m: f'"{m[1]}/{names.get(m[2], "family/" + m[2])}"', head)
    head = re.sub(r'"/family/([^"]+)"', lambda m: f'"{UP}{names[m[1]]}"' if m[1] in names else m[0], head)
    if "/family/" in head:
        raise RuntimeError(f"the kit's head.html names a file the build doesn't copy: {head}")
    parts = {"head": head}
    for part in ("publisher", "endorsement", "phase", "shelf", "footer"):
        parts[part] = (FAMILY / f"{part}.html").read_text().strip()
        if "/family/" in parts[part]:
            raise RuntimeError(f"the kit's {part}.html names a file the build doesn't copy")
    for part in ("phase", "footer"):
        parts[part] = re.sub(r'href="/([^"]*)"', lambda m: f'href="{UP}{m[1]}"', parts[part])
    if "<!-- wts:notices -->" not in parts["footer"]:
        raise RuntimeError("the kit's footer.html has no place for the site's notices")
    return parts


def spine(project: str) -> str:
    """A sister site's spine, as the footer shelf draws it, to show beside a link to that site (the family's rule: a
    link to a sister site names it and shows its spine)."""
    found = re.search(rf'<svg class="wts-spine wts-cloth--{project}".*?</svg>', _PARTS.get("shelf", ""))
    return found[0] if found else ""


def sister_link(url: str, text: str, project: str = "councils") -> str:
    """A link to the same thing on a sister site, with that site's spine, so the reader can see they are going
    to another site of the family."""
    return f'<p class="sister"><a href="{esc(url)}">{spine(project)}<span>{text}</span></a></p>' if url else ""


def fill_html(template: str, **parts: str) -> str:
    """A wording.toml sentence, escaped for HTML, with some {placeholders} filled with HTML (a link, say)."""
    pieces = re.split(r"\{(\w+)\}", template)
    return "".join(parts[x] if i % 2 else esc(x) for i, x in enumerate(pieces))


def rich(text: str, up: str = "") -> str:
    """A sentence from config/pages.toml, escaped for HTML, with its [words](address) made into links. An address that
    doesn't start with https:// or mailto: is a page on this site, from its root ("corrections/")."""
    def link(m: re.Match) -> str:
        href = html.unescape(m[2])
        if not re.match(r"https://|mailto:", href):
            href = up + href
        # a link whose words are its address prints without the address after them (the family kit's print rules)
        bare = re.sub(r"^https?://|/$", "", href) == re.sub(r"^https?://|/$", "", html.unescape(m[1]))
        return f'<a href="{esc(href)}"{' class="wts-print-bare"' if bare else ""}>{m[1]}</a>'

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, esc(text))


def phase_tag(up: str) -> str:
    """The phase tag beside the site's name (the family kit's phase.html, kit 2.8.0): the word "Beta", linking to the
    report form on the corrections page, whose words for a screen reader are the family's phase banner ("Beta. This
    site is still being improved. Report a problem"). Shown while [site] stage in config/settings.toml names a phase;
    set it to "" to take the tag down."""
    if not _SITE.get("stage"):
        return ""
    return _PARTS.get("phase", "").replace(UP, up)


# The site's own mark, the front door swung wide towards you, the hall lit behind it, on a tile of roof slate with a
# fine gilt edge (docs/DESIGN.md, "The mark"; docs/DECISIONS.md, 14). The same shapes as static/mark.svg, which the
# press page offers (tests/test_site.py checks they agree). Its colours are in the page as well as the stylesheet, so
# it is drawn right if the stylesheet doesn't load; the stylesheet lifts the slate in dark mode and redraws it in the
# system's colours in forced colours. Width and height as well, so the mark stays small without the stylesheet.
MARK = ('<svg class="mark" viewBox="0 0 64 64" width="52" height="52" aria-hidden="true" focusable="false">'
        '<defs><linearGradient id="mk-fall" x1="0" y1="54" x2="0" y2="58" gradientUnits="userSpaceOnUse">'
        '<stop offset="0" stop-color="#D9BC72" stop-opacity=".95"/>'
        '<stop offset="1" stop-color="#D9BC72" stop-opacity=".12"/></linearGradient></defs>'
        '<rect class="mk-tile" width="64" height="64" rx="7" fill="#40484D"/>'
        '<rect class="mk-edge" x="4.5" y="4.5" width="55" height="55" rx="4" fill="none" stroke="#D9BC72"'
        ' stroke-width="1.4"/>'
        '<path class="mk-frame" d="M22 54V9H50V54H46V13H26V54z" fill="#F3EAD6"/>'
        '<rect class="mk-hall" x="26" y="13" width="20" height="41" fill="#D9BC72"/>'
        '<path class="mk-fall" d="M26 54L46 54L54 58H29z" fill="url(#mk-fall)"/>'
        '<path class="mk-door" d="M11 9.5L26 13L26 54L11 57.6z" fill="#F3EAD6" stroke="#40484D" stroke-width="1.2"'
        ' stroke-linejoin="round"/>'
        '<path class="mk-line" d="M14,13.47L23,15.27L23,30.96L14,30.74zM14,37.27L23,36.9L23,51.33L14,53.15z"'
        ' fill="none" stroke="#40484D" stroke-width="1.1"/>'
        '<path class="mk-line" d="M15.5,33.76L21.5,33.73" stroke="#40484D" stroke-width="1.6"/>'
        '<circle class="mk-knob" cx="12.8" cy="33.54" r="1.4" fill="#D9BC72" stroke="#40484D" stroke-width=".7"/>'
        '</svg>')


def launched() -> bool:
    """The launch switch, [site] launched in config/settings.toml (docs/DEPLOY.md), as set by the current build."""
    return _LAUNCHED


def footer(w: dict, up: str) -> str:
    """The footer: the family shelf, then the kit's footer under it (footer.html: the site's six links in the family's
    order, from the charity's projects.json, in a <nav> named "About this site", then the short independence line),
    with the site's licence and source notices in its place after the independence line."""
    notices = " ".join(esc(x) for x in w["footer"]["notices"])
    foot = _PARTS.get("footer", "").replace(UP, up).replace("<!-- wts:notices -->", notices)
    # While measuring, "Measurement choices" opens the kit's banner again. It is a control, not one of the six pages
    # the footer links, so it is a second line of notices (docs/DECISIONS.md, 20).
    if measuring():
        choices = (f'<p class="wts-foot__notices"><a href="{to(up, "privacy/")}#measurement" data-wts-measure-open>'
                   f'{esc(w["footer"]["measure_choices"])}</a></p>')
        foot = foot.replace("</p>", "</p>\n    " + choices, 1)
    return f'<footer>{_PARTS.get("shelf", "")}\n{foot}</footer>'


def page(title: str, body: str, w: dict, depth: int, description: str = "", scripts: tuple[str, ...] = (),
         here: str | None = None, path: str | None = None, noindex: bool = False,
         data: list[dict] | None = None) -> str:
    """A whole page: our own stylesheets, fonts and scripts only, nothing from anywhere else. ``here`` is the NAV entry
    this page belongs to, marked as the current page in the header's menu. ``path`` is the page's address from the site's root
    ("landlords/abri-group/"), for its canonical link and link card; None for a page with no address of its own.
    ``noindex`` keeps a page out of search engines even once the site is launched (a thank-you page). ``data`` is
    structured data about the page for search engines (schema.org, as JSON-LD), written only where the site's
    address is known: a block of data that browsers never run, and that loads nothing."""
    up = "../" * depth
    live = launched()
    nav = "".join(f'<a href="{to(up, href)}"{' aria-current="page"' if href == here else ""}>{esc(label)}</a>'
                  for href, label in NAV)
    # A page that loads a script of its own loads the kit's print.js too, which opens every closed <details> for
    # printing where the browser can't in CSS (the kit's "Printing", kit 2.11.0). A page with no script gets none.
    scripts = (*scripts, "print.js") if scripts else ()
    js = "".join(f'<script src="{up}{asset(src)}" defer></script>' for src in scripts)
    if measuring():
        # the kit's consent banner and Google tag loader: nothing loads from Google unless the reader accepts
        js += (f'<script src="{up}{asset("measure.js")}" data-tag="{esc(measuring())}" '
               f'data-privacy="{to(up, "privacy/")}" data-measures="{MEASURES}" defer></script>')
    site = w["site"]
    description = description or site["tagline"]
    url = (_SITE.get("url") or "").rstrip("/")
    # og:site_name, og:locale, twitter:card and the link card's picture are the kit's (head.html)
    card = (f'<meta property="og:type" content="website"><meta property="og:title" content="{esc(title)}">'
            f'<meta property="og:description" content="{esc(description)}">')
    # structured data (the kit's block naming the site's publisher, and the page's own) only where the site's address
    # is known
    if url and path is not None:
        card = f'<link rel="canonical" href="{esc(url)}/{esc(path)}"><meta property="og:url" content="{esc(url)}/{esc(path)}">' + card
    return f"""<!doctype html>
<html lang="en-GB"><head><meta charset="utf-8">
<!-- {esc(hello(w))} -->
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><title>{esc(title)}</title><meta name="description" content="{esc(description)}">
{'<meta name="robots" content="noindex">' if noindex or not live else ""}{card}{json_ld(data) if url else ""}
{_PARTS.get("head", "").replace(UP, up)}
{_PARTS.get("publisher", "") if url else ""}
<link rel="stylesheet" href="{up}{asset('styles.css')}">{js}</head>
<body class="{BODY}"><a class="wts-skip" href="#main">Skip to main content</a>
<header><div class="wts-masthead"><div class="wts-wrap wts-masthead__inner"><div class="wts-masthead__brand">
<a href="{to(up, "")}" class="wts-masthead__mark" tabindex="-1" aria-hidden="true">{MARK}</a>
<a class="wts-masthead__name" href="{to(up, "")}">{esc(site['name'])}</a>
{phase_tag(up)}
{_PARTS.get("endorsement", "")}</div>
<nav class="wts-nav" aria-label="Main">{nav}</nav></div></div></header>
<main id="main" class="wts-wrap">{body}</main>
{footer(w, up)}
</body></html>
"""


def hello(w: dict) -> str:
    """The note at the top of every page's source ([site] hello in config/wording.toml), safe inside an HTML comment."""
    return w["site"]["hello"].format(source=w["site"]["source"]).replace("--", "-")


def humans_txt(w: dict) -> str:
    """/humans.txt ([site] humans in config/wording.toml): who makes the site, and what it's made from."""
    return "\n".join(line.format(source=w["site"]["source"]) for line in w["site"]["humans"]) + "\n"


def json_ld(data: list[dict] | None) -> str:
    """Structured data for search engines, one block per item. "</" is written "<\\/" so no text in it can end it."""
    return "".join('<script type="application/ld+json">'
                   + json.dumps({"@context": "https://schema.org", **d}, ensure_ascii=False,
                                separators=(",", ":")).replace("</", "<\\/") + "</script>" for d in data or ())


def site_url() -> str:
    """The site's address, without a slash at the end ("https://wherelandlordsstand.com"); "" if it isn't set."""
    return (_SITE.get("url") or "").rstrip("/")


def charity() -> dict:
    """The charity that publishes the site, as structured data: the kit's (publisher.json), with the same @id wherever
    its sites name it. Every page also carries the kit's block naming it as the site's publisher (publisher.html)."""
    graph = json.loads((FAMILY / "publisher.json").read_text())["@graph"]
    return next(x for x in graph if x["@type"] == "Organization")


def breadcrumbs(*steps: tuple[str, str]) -> dict:
    """Where a page sits under the home page, for search results: each step a name and an address from the root."""
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": name, "item": f"{site_url()}/{address}"}
        for i, (name, address) in enumerate(steps, 1)]}


def stack_table(heads: list[str], rows: list[str], numeric: tuple[int, ...] = (), cls: str = "stack") -> str:
    """A table that a narrow phone draws as one block per row (styles.css, "stacked tables"): the first cell on a line
    of its own, then each other cell under its column's heading, which the cell carries in ``data-label``. The real
    headings stay in the table for screen readers. Changing how a table is displayed can make some browsers forget it
    is a table, so the table, its rows and its cells also say what they are with ARIA roles: each of ``rows`` is a
    ``<tr role="row">`` whose cells have role="cell" (or "rowheader" on a row's heading)."""
    ths = "".join(f'<th scope="col" role="columnheader"{' class="n"' if i in numeric else ""}>{esc(h)}</th>'
                  for i, h in enumerate(heads))
    return (f'<table class="{cls}" role="table"><thead role="rowgroup"><tr role="row">{ths}</tr></thead>'
            f'<tbody role="rowgroup">{"".join(rows)}</tbody></table>')


def meter(b: int | None) -> str:
    cells = "".join(f'<i class="{"on" if b and i < b else ""}"></i>' for i in range(4))
    return f'<span class="meter" aria-hidden="true">{cells}</span>'


def measure_band(m: dict, w: dict) -> str:
    """A measure's band in the figures table. Where a lower figure is better (the Decent Homes row, RP01: the only
    banded one), the band says so beside it, in [bands] lower_better, so "top quarter" isn't read as "most homes
    below the standard" (docs/DECISIONS.md, 36)."""
    name = band_name(m["band"])
    if m.get("better") != "lower" or not m["band"]:
        return name
    notes = w["bands"]["lower_better"]
    return notes.get(m["key"], notes["other"]).format(band=name)


def measure_label(m: dict, w: dict) -> str:
    """A measure's name in the figures table: a count that isn't compared (complaints and anti-social behaviour
    cases per 1,000 homes) says how to read it, from [bands] volume (docs/DECISIONS.md, 36)."""
    note = w["bands"]["volume"].get(m["key"][:4]) if m.get("better") == "volume" else None
    return f'{m["label"]} ({note})' if note else m["label"]


def band_name(b: int | None) -> str:
    return rules()["scoring"]["bands"][b - 1] if b else ""


def bands_shown(p: dict) -> bool:
    """Whether a landlord's page compares it with similar landlords (its "Compared with similar landlords" bands)."""
    b = p["bands"] or {}
    return bool(b.get("peer") and (b["headline"]["band"] or any(x["band"] for x in b["pillars"])))


def profile_description(p: dict, w: dict) -> str:
    """A landlord's page in search results: the figures the page leads with, in the page's own terms, as many as fit
    in 160 characters ([profile] in config/wording.toml). Only figures the page shows: the regulator's grade, overall
    satisfaction and its band among similar landlords, and the Ombudsman's latest findings."""
    t = w["profile"]
    merged = ""
    if p["status"] == "merged" and p.get("successor"):
        merged = t["merged"].format(successor=p["successor"]["name"], date=month(p["successor"]["date"]))
    g = p["grade"]
    if g.get("grade"):
        grade = t["grade" if g["by"] == p["id"] else "group_grade"].format(grade=g["grade"], date=month(g["date"]))
    else:
        grade = t["not_graded"]
    satisfaction = ""
    b = p["bands"] or {}
    head = b.get("headline") or {}
    if bands_shown(p) and head.get("band") and head.get("value") is not None:
        satisfaction = t["satisfaction"].format(period=b["period"], value=pct(head["value"]),
                                                band=band_name(head["band"]), peers=b["peer"]["peers"] - 1)
    sh = p.get("shared_owners") or {}
    shared_figure = {f["key"]: f["value"] for f in sh.get("figures", [])}
    shared = ""
    if not bands_shown(p) and shared_figure.get("TP01") is not None:
        satisfaction = t["shared_survey"].format(period=sh["period"], value=pct(shared_figure["TP01"]))
    elif not bands_shown(p) and b.get("period"):
        satisfaction = t["no_survey"].format(period=b["period"])
    if bands_shown(p) and shared_figure.get("TP09") is not None:
        shared = t["shared"].format(value=pct(shared_figure["TP09"]))
    om, om_short = "", ""
    if not p["ombudsman"]["reports"] and p["ombudsman"]["period"]:
        om = om_short = t["no_ombudsman"].format(period=year(p["ombudsman"]["period"]))
    if p["ombudsman"]["reports"]:
        r = p["ombudsman"]["reports"][0]
        figures = {"rate": f'{100 * r.get("maladministration_rate", 0):.0f}%',
                   "findings": f'{r.get("findings_in_jurisdiction", 0):,.0f}', "period": year(r["period"])}
        om, om_short = t["ombudsman"].format(**figures), t["ombudsman_short"].format(**figures)
    if not (g.get("grade") or bands_shown(p) or p["ombudsman"]["reports"] or sh):
        return t["fallback"].format(name=p["name"])
    out = first_fit(merged, grade, satisfaction, om, shared)
    return out if om in out else first_fit(merged, grade, satisfaction, om_short, shared)


def names_and(names: list[str]) -> str:
    """Names as a sentence lists them: "A", "A and B", "A, B and C"."""
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def group_sentence(template: str, companies: list[dict], **values) -> str:
    """One of [group]'s sentences about companies in a group, with "it" or "they" as their number needs, escaped."""
    one = len(companies) == 1
    return fill(template, names=names_and([c["name"] for c in companies]), its="its" if one else "their",
                their="its" if one else "their", have="has" if one else "have",
                publishes="publishes" if one else "publish", page="page" if one else "pages", **values)


def define(key: str, w: dict) -> str:
    """A word's short meaning, opened from its question ([define] in config/wording.toml; docs/DECISIONS.md, 38)."""
    question, answer = w["define"][key]
    return f'<details class="define"><summary>{esc(question)}</summary><p>{esc(answer)}</p></details>'


def moe(v: float) -> str:
    """A margin of error as the page writes it: to two decimal places at most, without trailing noughts."""
    return f"{v:,.2f}".rstrip("0").rstrip(".")


def regulator_note(note: str, w: dict) -> str:
    """The regulator's note on a landlord's results, quoted as it wrote it, so its own slips read as its own, then
    what each short name in it means ([bands] regulator_terms in config/wording.toml)."""
    note = note.strip()
    terms = [text for short, text in w["bands"]["regulator_terms"] if re.search(rf"\b{re.escape(short)}", note)]
    return " ".join([fill(w["bands"]["regulator_note"], note=note), *(esc(t) for t in terms)])


def similar_landlords(profiles: list[dict], most: int = 6) -> dict[str, list[dict]]:
    """For each landlord compared with similar landlords, up to ``most`` of the others in the same group of similar
    landlords (the group its bands are worked out in, docs/METHOD.md), nearest in size first: the size the groups
    are made by, the number of tenants in its survey that year."""
    groups: dict[tuple, list[dict]] = {}
    for p in profiles:
        if bands_shown(p):
            peer = p["bands"]["peer"]
            groups.setdefault((peer["period"], peer["peer_group"]), []).append(p)
    out = {}
    for members in groups.values():
        for p in members:
            size = p["bands"]["peer"]["homes"] or 0
            others = sorted((x for x in members if x["id"] != p["id"]),
                            key=lambda x: (abs((x["bands"]["peer"]["homes"] or 0) - size), x["name"]))
            out[p["id"]] = others[:most]
    return out


# how many of a landlord's tribunal decisions are listed before "Show earlier decisions", and in all
TRIBUNAL_FIRST = 10
TRIBUNAL_MOST = 60


def profile_html(p: dict, w: dict, area_slugs: dict[str, str] | None = None,
                 similar: list[dict] | None = None) -> str:
    """A landlord's page. ``area_slugs`` is each council area's page by its code, for links from the homes it owns in
    each; ``similar``, the landlords to link to as similar (``similar_landlords``)."""
    area_slugs = area_slugs or {}
    src = Sources(p["sources"])
    name = p["name"]
    out = [f"<h1>{esc(name)}</h1>"]
    sub = [w["types"].get(p["type"], p["type"].capitalize())]
    if p.get("registered_as"):
        sub.append(w["profile"]["registered_as"].format(legal_name=p["registered_as"]))
    if p["also_known_as"]:
        sub.append("also known as " + ", ".join(p["also_known_as"]))
    grp = p.get("group") or {}
    part_of = ""
    if grp.get("parent"):
        link = f'<a href="../{esc(grp["parent"]["slug"])}/">{esc(grp["parent"]["name"])}</a>'
        part_of = fill(w["group"]["part_of"], group="@@GROUP@@").replace("@@GROUP@@", link) + " "
    out.append(f'<p class="sub">{esc("; ".join(sub))}. {part_of}<a href="../../compare/?l={esc(p["slug"])}">'
               f'{esc(w["card"]["compare_top"])}</a></p>')
    if p["status"] == "merged" and p["successor"]:
        link = f'../{esc(p["successor"]["slug"])}/' if p["successor"].get("slug") else ""
        text = fill(w["card"]["merged"], name=name, successor=p["successor"]["name"],
                    date=nice_date(p["successor"]["date"]))
        out.append(f'<p class="wts-note">{text} ' + (f'<a href="{link}">{esc(p["successor"]["name"])}</a>' if link else "")
                   + "</p>")

    # The card
    card = [f'<section class="card wts-panel" aria-labelledby="card"><h2 id="card">{esc(w["card"]["heading"])}</h2>']
    card.append(f'<p class="warn">{esc(w["card"]["refusal"])}</p>{define("register", w)}'
                f'<p class="rights"><a href="../../rights/#offers">{esc(w["card"]["rights_link"])}</a></p>')
    if p["homes"]:
        card.append(f'<section class="homes"><p>{fill(w["card"]["homes"], homes=f"{p["homes"]["homes"]:,.0f}")} '
                    f'{fill(w["card"]["homes_note"], period=p["homes"]["period"])}'
                    + (" " + group_sentence(w["group"]["survey_without"], grp["survey_without"])
                       if grp.get("survey_without") else "") + "</p>"
                    f'{src.ref(p["homes"]["source"])}</section>')

    g = p["grade"]
    gs = [f'<h3 id="grade">{esc(w["grade"]["heading"])}</h3>']
    if g.get("grade"):
        if g["by"] == p["id"]:
            gs.append(f'<p class="grade">{esc(g["grade"])}</p><p>{fill(w["grade"]["graded"], name=name, grade=g["grade"], date=month(g["date"]))}</p>')
        else:
            gs.append(f'<p class="grade">{esc(g["grade"])}</p><p>{fill(w["grade"]["group_graded"], group=g["by_name"], name=name, grade=g["grade"], date=month(g["date"]))}</p>')
        gs.append(f'<p>{esc(w["grade"].get(g["grade"], ""))} {esc(w["grade"]["scale"])}</p>')
    else:
        gs.append(f'<p>{fill(w["grade"]["not_graded"], name=name)}</p>')
    if p["type"] == "council":
        gs.append(f'<p>{esc(w["grade"]["council_only"])}</p>')
    elif g.get("others"):
        lis = []
        for o in g["others"]:
            by = "" if o["by"] == p["id"] else fill(w["grade"]["by_group"], group=o["by_name"])
            lis.append(f'<li>{fill(w["grade"][o["standard"]], grade=o["grade"], by="@@BY@@", date=month(o["date"])).replace("@@BY@@", by)}</li>')
        gs.append(f'<p>{esc(w["grade"]["others"])}</p><ul class="list">{"".join(lis)}</ul>'
                  f'<p>{esc(w["grade"]["others_scale"])}</p>')
    if g.get("under_review"):
        gs.append(f'<p>{fill(w["grade"]["under_review"], name=name, date=nice_date(g["under_review"]["date"]))}</p>')
    if g.get("enforcement"):
        gs.append(f'<p>{fill(w["grade"]["enforcement"], name=name, date=nice_date(g["enforcement"]["date"]))}</p>')
    shas = ([g.get("source", "")] + [g[k]["source"] for k in ("under_review", "enforcement") if g.get(k)]
            + ([o["source"] for o in g.get("others") or []] if p["type"] != "council" else []))
    card.append("<section>" + "".join(gs) + src.ref(*shas) + slot("grade") + "</section>")

    b = p["bands"]
    bs = [f'<h3 id="bands">{esc(w["bands"]["heading"])}</h3>']
    peer = b.get("peer")
    if peer and (b["headline"]["band"] or any(x["band"] for x in b["pillars"])):
        bs.append(f'<p>{fill(w["bands"]["intro"], name=name, peers=peer["peers"] - 1, peer_label=peer["peer_group_label"], period=b["period"])}</p>')
        for item, is_head in [(b["headline"], True)] + [(x, False) for x in b["pillars"]]:
            if item["band"]:
                text = fill(w["bands"]["headline"] if is_head else w["bands"]["pillar"], label=item["label"],
                            band=band_name(item["band"]), value=pct(item["value"]))
                t = item.get("trend")
                trend = ""
                if t:
                    key = "up" if t["direction"] == "up" else "down"
                    trend = f' <span class="trend">{"↑" if key == "up" else "↓"} {fill(w["bands"][key], old_band=band_name(t["old_band"]), old_period=t["old_period"])}</span>'
                bs.append(f'<p class="band">{meter(item["band"])}<span>{text}{trend}</span></p>')
                rm = p.get("regional_median")
                if is_head and rm and rm["period"] == b["period"]:
                    # the regulator's median for the region, as context: not a rank (docs/DECISIONS.md, 40)
                    bs.append(f'<p class="note">{fill(w["regional"]["text"], area=w["regional"]["areas"][rm["group"]], median=pct(rm["median"]), period=rm["period"])}</p>'
                              + src.ref(rm["source"]))
            else:
                bs.append(f'<p class="band">{meter(None)}<span>{fill(w["bands"]["not_scored"], label=item["label"])}</span></p>')
        bs.append(f'<p class="src">{esc(w["bands"]["explain"])}</p>')
        size = p.get("survey_size")
        if size and size["period"] == b["period"]:
            said = fill(w["bands"]["survey_census" if size["census"] else "survey_size"], name=name,
                        responses=f'{size["responses"]:,.0f}', period=size["period"])
            if size.get("margin_of_error") is not None:
                said += " " + fill(w["bands"]["margin"], name=name, moe=moe(size["margin_of_error"]))
            bs.append(f'<p class="note">{said}</p>')
        if grp.get("survey_without"):
            bs.append(f'<p class="note">{group_sentence(w["group"]["survey_without"], grp["survey_without"])}</p>')
    elif p.get("shared_owners"):
        # a landlord with only shared owners: its results are below, and never banded (docs/DECISIONS.md, 40)
        bs.append(f'<p>{fill(w["bands"]["shared_only"], name=name, period=p["shared_owners"]["period"])}</p>')
    else:
        bs.append(f'<p>{fill(w["bands"]["no_results"], name=name, period=b.get("period", ""))}</p>')
        why = p.get("reporting")
        if why and why["reason"] == "small":
            bs.append(f'<p class="note">{fill(w["bands"]["too_small"], name=name, year="20" + why["from_period"][-2:])}</p>')
        elif why and why.get("other"):
            other = why["other"]
            link = (f'<a href="../{esc(other["slug"])}/">{esc(other["name"])}</a>' if other.get("slug")
                    else esc(other["name"]))
            key = "in_group" if why["reason"] == "group" else "in_other"
            bs.append(f'<p class="note">{fill(w["bands"][key], name=name, period=why["from_period"], other="@@OTHER@@").replace("@@OTHER@@", link)}</p>')
    for n in p["regulator_notes"]:
        bs.append(f'<p class="note">{regulator_note(n["note"], w)}</p>')
    if p["survey_note"] and bands_shown(p):
        # how it asked its tenants, on every page that compares it, and why that matters (docs/DECISIONS.md, 40)
        labels = rules()["survey_method"]["labels"]
        n = p["survey_note"]
        said = fill(w["method_note"]["same" if n.get("same") else "text"], name=name,
                    method=labels.get(n["method"], n["method"]), peer_method=labels.get(n["peer_method"], n["peer_method"]))
        bs.append(f'<p class="note">{said} {esc(w["method_note"]["why"])}</p>')
    card.append("<section>" + "".join(bs) + src.ref(b.get("source", "")) + slot("bands") + "</section>")

    om = p["ombudsman"]
    os_ = [f'<h3 id="ombudsman">{esc(w["ombudsman"]["heading"])}</h3>']
    if om["reports"]:
        t = w["ombudsman"]
        for r in om["reports"]:
            os_.append("<p>")
            # a report on a company in the landlord's group, not the landlord itself: say why it is on this page
            if r.get("_landlord") and r["_landlord"] != p["id"]:
                os_.append(fill(t["part"], published_name=r["name"], name=name) + " ")
            findings = r.get("findings_in_jurisdiction", 0)
            os_.append(fill(t["report"], period=year(r["period"]), published_name=r["name"],
                            findings=f'{findings:,.0f}', rate=f'{100 * r.get("maladministration_rate", 0):.0f}%'))
            if r.get("compensation"):
                os_.append(" " + fill(t["compensation"], amount=f'£{r["compensation"]:,.0f}'))
            if r.get("severe_maladministration"):
                severe = r["severe_maladministration"]
                os_.append(" " + fill(t["severe_one" if severe == 1 else "severe"], severe=f'{severe:,.0f}'))
            # its Complaint Handling Failure Orders, in its own words (docs/DECISIONS.md, 40)
            if r.get("chfos") is not None:
                n = r["chfos"]
                os_.append(" " + fill(t["chfos_none" if not n else "chfos_one" if n == 1 else "chfos"], chfos=f"{n:,.0f}"))
            if findings < t["small_under"]:
                os_.append(" " + esc(t["small"]))
            os_.append("</p>")
        os_.append(f'<p class="src">{esc(t["change"])}</p>')
        if any(r.get("severe_maladministration") for r in om["reports"]):
            os_.append(define("severe", w))
        if any(r.get("chfos") is not None for r in om["reports"]):
            os_.append(define("chfos", w))
    elif om["period"] and (grp.get("parent_ombudsman") or {}).get("period") == om["period"]:
        # its group's page has the Ombudsman's figures for the year: say so, not that it had too few findings
        g_ = grp["parent_ombudsman"]
        link = f'<a href="../{esc(g_["slug"])}/">{esc(g_["name"])}</a>'
        os_.append("<p>" + fill(w["group"]["no_report"], name=name, period=year(om["period"]),
                                group="@@GROUP@@").replace("@@GROUP@@", link) + "</p>")
    elif om["period"]:
        os_.append(f'<p>{fill(w["ombudsman"]["no_report"], name=name, period=year(om["period"]))}</p>')
    if grp.get("ombudsman_without"):
        os_.append(f'<p class="note">{group_sentence(w["group"]["ombudsman_without"], grp["ombudsman_without"])}</p>')
    os_.append(define("ombudsman", w))
    card.append("<section>" + "".join(os_) + src.ref(*[r["_source"] for r in om["reports"]]) + slot("ombudsman")
                + "</section>")

    sf = p["safety"]
    if sf:
        ss = [f'<h3 id="safety">{esc(w["safety"]["heading"])}</h3>']
        if sf["all_done"]:
            ss.append(f'<p>{fill(w["safety"]["all_done"], year=sf["year"])}</p>')
        else:
            items = []
            for c in sf["checks"]:
                if c["status"] == "undefined":
                    continue
                if c["value"] is None:
                    items.append(f'<li>{fill(w["safety"]["not_published"], label=c["label"].capitalize())}</li>')
                else:
                    items.append(f'<li>{fill(w["safety"]["gap_item"], label=c["label"].capitalize(), value=pct(c["value"]))}</li>')
            ss.append(f'<p>{fill(w["safety"]["gaps"], year=sf["year"])}</p><ul class="list">{"".join(items)}</ul>')
        card.append("<section>" + "".join(ss) + src.ref(sf["source"]) + slot("safety") + "</section>")
    card.append("</section>")
    out.append("".join(card))
    # Statements in the landlord's own words, about this page or another that names it, are written into these slots:
    # one beside each part of the card, and this one after it (src/landlords/statements.py). Never part of the figures.
    out.append(slot("page"))

    # The detail
    if peer:
        rows = []
        for x in b["pillars"]:
            rows.append(f'<tr><th colspan="3" scope="colgroup">{esc(x["label"])}</th></tr>')
            for m in x["measures"]:
                rows.append(f'<tr><td>{esc(m["label"])}</td><td class="n">{pct(m["value"]) if m["value"] is not None else esc(m["note"] or "–")}</td>'
                            f'<td>{esc(measure_band(m, w))}</td></tr>')
        if b["other"]:
            rows.append('<tr><th colspan="3" scope="colgroup">Shown but not compared</th></tr>')
            for m in b["other"]:
                v = (pct(m["value"]) if m["unit"] == "%" else f'{m["value"]:,.1f}') if m["value"] is not None else m["status"]
                rows.append(f'<tr><td>{esc(measure_label(m, w))}</td><td class="n">{esc(v)}</td><td></td></tr>')
        out.append(f'<h2 id="figures">The figures, {esc(b["period"])}</h2><div class="scroll" tabindex="0" role="region" '
                   f'aria-labelledby="figures"><table><thead><tr><th scope="col">Measure</th>'
                   f'<th scope="col" class="n">Figure</th><th scope="col">Among similar landlords</th></tr></thead>'
                   f'<tbody>{"".join(rows)}</tbody></table></div>{src.ref(b.get("source", ""))}'
                   + define("decent_homes", w) + define("complaints", w))

    sh = p.get("shared_owners")
    if sh:
        # shared owners' results, as published and unbanded, beside the year's rented results (docs/DECISIONS.md, 40)
        t = w["shared"]
        rows = "".join(f'<tr><td>{esc(measure_label(m, w))}</td><td class="n">'
                       f'{esc(pct(m["value"]) if m["unit"] == "%" else f"{m["value"]:,.1f}")}</td></tr>'
                       for m in sh["figures"])
        said = [fill(t["intro" if bands_shown(p) else "intro_only"], name=name)]
        if sh.get("responses"):
            said.append(fill(t["responses"], responses=f'{sh["responses"]:,.0f}', name=name, period=sh["period"]))
            if sh.get("margin_of_error") is not None:
                said.append(fill(w["bands"]["margin"], name=name, moe=moe(sh["margin_of_error"])))
        out.append(f'<section aria-labelledby="shared"><h2 id="shared">{fill(t["heading"], period=sh["period"])}</h2>'
                   f'<p>{" ".join(said)}</p><div class="scroll" tabindex="0" role="region" aria-labelledby="shared">'
                   f'<table><thead><tr><th scope="col">{esc(t["measure"])}</th><th scope="col" class="n">'
                   f'{esc(t["figure"])}</th></tr></thead><tbody>{rows}</tbody></table></div>'
                   f'<p class="note">{esc(t["not_asked"])}</p>{src.ref(sh["source"])}</section>')

    if om["earlier"]:
        def named(r: dict) -> str:
            # a report on a company in the group with a page of its own links to that page
            return f'<a href="../{esc(r["_page"])}/">{esc(r["name"])}</a>' if r.get("_page") else esc(r["name"])

        rows = "".join(f'<tr><td>{esc(year(r["period"]))}</td><td>{named(r)}</td><td class="n">{r.get("findings_in_jurisdiction", 0):,.0f}</td>'
                       f'<td class="n">{100 * r.get("maladministration_rate", 0):.0f}%</td>'
                       f'<td class="n">{"–" if r.get("chfos") is None else f"{r['chfos']:,.0f}"}</td></tr>'
                       for r in om["earlier"])
        out.append(f'<h2 id="earlier">Earlier Ombudsman figures</h2><p>{esc(w["ombudsman"]["change"])}</p>'
                   f'<div class="scroll" tabindex="0" role="region" aria-labelledby="earlier"><table><thead><tr>'
                   f'<th scope="col">Year</th><th scope="col">Name in the report</th><th scope="col" class="n">Findings</th>'
                   f'<th scope="col" class="n">At fault</th><th scope="col" class="n">{esc(w["ombudsman"]["chfos_column"])}</th>'
                   f'</tr></thead><tbody>{rows}</tbody></table></div>'
                   f'{src.ref(*[r["_source"] for r in om["earlier"]])}')

    tb = p.get("tribunal")
    if tb:
        # the First-tier Tribunal's decisions that name it: the date, the tribunal's kind of case and the reference,
        # linked to the decision on GOV.UK; never the outcome in our words or a tenant's name (docs/DECISIONS.md, 41)
        t = w["tribunal"]

        def decisions_table(rows: list[dict], label: str) -> str:
            # on a phone each decision is a block, its date first, each other cell under its heading (stack_table)
            body = [f'<tr role="row"><th scope="row" role="rowheader">'
                    f'{esc(nice_date(d["decision_date"]) if d["decision_date"] else "–")}</th>'
                    f'<td role="cell" class="wide" data-label="{esc(t["kind"])}">{esc(d["kind"])}</td>'
                    f'<td role="cell" data-label="{esc(t["reference"])}"><a href="{esc(d["url"])}">'
                    f'{esc(d["case_reference"] or t["no_reference"])}</a></td>'
                    f'<td role="cell" data-label="{esc(t["named"])}">{esc(d["name_in_decision"])}</td></tr>'
                    for d in rows]
            return (f'<div class="scroll" tabindex="0" role="region" aria-label="{esc(label)}">'
                    + stack_table([t["date"], t["kind"], t["reference"], t["named"]], body, cls="stack stack-2")
                    + "</div>")

        first, rest = tb["decisions"][:TRIBUNAL_FIRST], tb["decisions"][TRIBUNAL_FIRST:TRIBUNAL_MOST]
        more = (f'<details class="more"><summary>{esc(t["more"])}</summary>'
                f'{decisions_table(rest, t["more"])}</details>') if rest else ""
        if len(tb["decisions"]) > TRIBUNAL_MOST:
            # the page stays under its 100 KB: older decisions are found with GOV.UK's own search
            search = "https://www.gov.uk/residential-property-tribunal-decisions?" + urlencode({"keywords": name})
            link = f'<a href="{esc(search)}">{fill(t["older_link"], name=name)}</a>'
            more += f'<p>{fill_html(t["older"], name=esc(name), link=link)}</p>'
        council = f'<p class="note">{esc(t["council"])}</p>' if p["type"] == "council" else ""
        out.append(f'<section aria-labelledby="tribunal"><h2 id="tribunal">{esc(t["heading"])}</h2>'
                   f'<p>{fill(t["intro"], name=name)}</p>{decisions_table(first, t["heading"])}{more}'
                   f'<p class="note">{fill(t["how"], name=name)}</p>{council}{src.ref(tb["source"])}</section>')

    if p["type"] == "council":
        out.append(f'<h2>{esc(w["areas"]["heading"])}</h2><p>{fill(w["areas"]["council"], name=name)}</p>')
        own = [a for a in p["areas"] if a["basis"] == "council total" and a["gss"] in area_slugs]
        if own:
            out.append("<p>" + fill_html(w["areas"]["council_area"], area=_area_link(own[0], area_slugs)) + "</p>")
        if p.get("council_link"):
            out.append(sister_link(p["council_link"], fill(w["council_link"]["text"], name=name)))
    elif p["areas"]:
        # the 12 areas with most homes, then the rest in a list that opens from a line under them
        top, rest = p["areas"][:12], p["areas"][12:]
        items = "".join(f'<li>{_area_link(a, area_slugs)}: {a["rented_homes"]:,.0f}</li>' for a in top)
        more = ""
        if rest:
            others = "".join(f'<li>{_area_link(a, area_slugs)}: {a["rented_homes"]:,.0f}</li>' for a in rest)
            more = (f'<details class="more"><summary>{fill(w["areas"]["more"], count=len(rest))}</summary>'
                    f'<ul class="list cols">{others}</ul></details>')
        intro = (group_sentence(w["areas"]["intro_without"], grp["areas_without"]) if grp.get("areas_without")
                 else esc(w["areas"]["intro"]))
        out.append(f'<h2>{esc(w["areas"]["heading"])}</h2><p>{intro}</p><ul class="list cols">{items}</ul>'
                   f'{more}{src.ref(*{s for a in p["areas"] for s in a["source_files"].split(",")})}')
    if grp.get("subsidiaries"):
        t = w["group"]
        items = "".join(f'<li><a href="../{esc(x["slug"])}/">{esc(x["name"])}</a></li>' for x in grp["subsidiaries"])
        out.append(f'<section aria-labelledby="companies"><h2 id="companies">{esc(t["heading"])}</h2>'
                   f'<p>{fill(t["intro"], name=name)}</p><ul class="list cols">{items}</ul></section>')
    if similar and bands_shown(p):
        t = w["similar"]
        items = "".join(f'<li><a href="../{esc(x["slug"])}/">{esc(x["name"])}</a></li>' for x in similar)
        out.append(f'<section aria-labelledby="similar"><h2 id="similar">{esc(t["heading"])}</h2>'
                   f'<p>{fill(t["intro"], name=name, peers=peer["peers"] - 1, peer_label=peer["peer_group_label"])}</p>'
                   f'<ul class="list cols similar">{items}</ul></section>')
    out.append(f'<ul class="links"><li><a href="../../compare/?l={esc(p["slug"])}">{esc(w["card"]["compare"])}</a></li>'
               f'<li><a href="../../named/">{esc(w["corrections"]["named_link"])}</a></li></ul>')
    if p["formerly"]:
        out.append(f'<p class="src">Earlier names: {esc(", ".join(p["formerly"]))}.</p>')
    out.append(src.html(w))
    return page(titled(w["profile"]["title"].format(name=name), w), "".join(out), w, depth=2,
                path=f"landlords/{p['slug']}/", description=profile_description(p, w),
                data=[breadcrumbs((w["site"]["name"], ""), (name, f"landlords/{p['slug']}/"))])


def _area_link(a: dict, area_slugs: dict[str, str]) -> str:
    """A council area's name, linked to its page where it has one."""
    slug = area_slugs.get(a["gss"])
    return f'<a href="../../areas/{esc(slug)}/">{esc(a["area_name"])}</a>' if slug else esc(a["area_name"])


def method_html(settings: Settings, w: dict) -> str:
    from landlords.load.common import read_table

    r = rules()
    pg = read_table(settings, "peer_groups")
    latest = max(p["period"] for p in pg)
    groups = Counter(p["peer_group_label"] for p in pg if p["period"] == latest)
    sc = r["scoring"]
    pillars = "".join(f'<li>{esc(p["label"])}: '
                      + esc("; ".join(r["measures"][m]["label"] for m in p["measures"])) + ".</li>"
                      for p in r["pillars"].values())
    shown = [m for m, s in r["measures"].items() if m not in {x for p in r["pillars"].values() for x in p["measures"]}
             and m != r["headline"]["measure"]]
    groups_html = "".join(f"<li>{esc(k)}: {v}</li>" for k, v in sorted(groups.items()))
    body = f"""<h1>Methodology</h1>
<div class="prose">
<p>This page sets out every step. This site is in beta, which means it is still being improved. A housing data expert
has not checked the method yet.</p>
<h2>1. Similar landlords</h2>
<p>We compare each landlord only with landlords of the same type (councils, or housing associations) and a similar
size: {esc(", ".join(f"{e:,}" for e in r["peer_groups"]["size_bands"]))} homes are where the sizes change. Size is the number
of tenants in the landlord’s own tenant survey that year. A group with fewer than {r["peer_groups"]["min_group"]}
landlords is joined to the next size down. For-profit landlords are too few to compare on their own, so they are
compared with housing associations of the same size.</p>
<p>The groups for {esc(latest)}, with the number of landlords in each:</p><ul class="list">{groups_html}</ul>
<h2>2. Each measure</h2>
<p>For each measure, we see how many similar landlords a landlord did better than (counting a tie as half). That
gives a number from 0 to 100, where 100 is best, whether a high or a low figure is good. We only do this if at least
{sc["min_peers"]} similar landlords have a figure. We use results for rented homes. We never change a published
figure.</p>
<h2>3. Scores for each area, and overall satisfaction</h2>
<p>The measures are grouped into areas of a landlord’s work.</p>
<ul class="list">{pillars}</ul>
<p>An area’s score is the middle (median) of its measures’ numbers. A landlord needs figures for at least half of
the measures in an area. Overall satisfaction ({esc(r["measures"][r["headline"]["measure"]]["label"].lower())}) is
shown on its own.</p>
<h2>4. Bands</h2>
<p>We only show where a landlord comes among similar landlords, in four bands: {esc(", ".join(reversed(sc["bands"])))}.
Each band holds about a quarter of the group. We never add the bands up into one ranking. The regulator’s grade
and the Ombudsman’s figures are shown beside the bands and are never mixed in.</p>
<h2>5. Changes since last year</h2>
<p>An arrow shows when a landlord has moved to a different band since the year before.</p>
<h2>6. Survey method</h2>
<p>Tenants answer differently on the phone, online and by post. {esc(w["method_note"]["why"])} Each landlord’s page says
how it asked most of its tenants, and whether most similar landlords asked in the same way.</p>
<h2>Figures shown but not compared</h2>
<p>{esc("; ".join(r["measures"][m]["label"] for m in shown))}. Complaints and anti-social behaviour cases are counts:
a high number can mean tenants find it easy to complain or report. Safety checks are shown as “all done” or the
share of homes that had each check.</p>
<h2>Data sources</h2>
<p>The Regulator of Social Housing’s Tenant Satisfaction Measures, regulatory judgements and statistical returns,
and the Housing Ombudsman’s tables of landlords with performance reports. Every figure on a landlord’s page links to
its file.</p>
<p>The rules on this page are in one file of the site’s published code, <code>config/scoring.toml</code>, and this page
is made from it.</p>
<h2>{esc(w["method"]["sister_heading"])}</h2>
<p>{rich(w["method"]["sister"])}</p>
</div>"""
    return page(f"Methodology | {w['site']['name']}", body, w, depth=1,
                path="method/", description=w["method"]["description"])


def use_build(settings: Settings, names: dict[str, str], launched: bool) -> None:
    """Write pages for a build whose files are at ``names`` (its assets.json): ``build`` uses it for a new build, and
    the status page (src/landlords/status.py) to write itself again in the live one. A build measures only if the
    switch is on and the build has the kit's measure.js among its files."""
    global _LAUNCHED, _SITE, _ASSETS, _MEASURE
    _LAUNCHED = launched
    _SITE = settings.section("site")
    _MEASURE = measure_tag(settings) if "measure.js" in names else ""
    _ASSETS = names
    _PARTS.update(family_parts(names))


def build(settings: Settings, out: Path | None = None) -> dict[str, int]:
    w = load_toml("wording.toml")
    out = out or settings.data_dir / "site"
    from landlords import hiding
    from landlords.publish import site_dir
    from landlords.site_pages import area_rows, build_extra, read_page_dates

    # the day each page last changed, as the pages live now recorded it (or data/site's, while none are published),
    # read before data/site is built again in their place
    previous = read_page_dates(site_dir(settings))
    hiding.forget(settings, out)        # built from nothing: nothing of the pages it replaces is kept
    if out.exists():
        shutil.rmtree(out)
    (out / "landlords").mkdir(parents=True)
    (out / "method").mkdir()
    use_build(settings, write_assets(out, measure=bool(measure_tag(settings))),
              bool(settings.section("site").get("launched")))
    profiles = build_profiles(settings)

    areas = area_rows(settings, profiles)
    area_slugs = {a["gss"]: a["slug"] for a in areas.values()}
    similar = similar_landlords(profiles)
    sizes = []
    for p in profiles:
        d = out / "landlords" / p["slug"]
        d.mkdir()
        text = profile_html(p, w, area_slugs, similar.get(p["id"]))
        (d / "index.html").write_text(text)
        sizes.append(len(text.encode()))
    (out / "method" / "index.html").write_text(method_html(settings, w))
    extra = build_extra(settings, profiles, out, w, areas, previous)
    # the statements published now, written into the pages' slots (published later, they are written in at once)
    from landlords import statements

    extra["statements"] = statements.write_into(out, statements.published(settings), w)
    # a landlord hidden while a concern about it is decided is hidden in these pages too (src/landlords/hiding.py)
    hiding.apply(settings, out, w=w)
    if max(sizes) > 100 * 1024:
        raise RuntimeError(f"a profile page is over 100 KB ({max(sizes) // 1024} KB)")
    return {"profiles": len(profiles), "largest_kb": round(max(sizes) / 1024, 1), **extra, "folder": str(out)}
