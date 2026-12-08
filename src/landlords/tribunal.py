"""The First-tier Tribunal (Property Chamber)'s residential property decisions, as GOV.UK publishes them
(docs/DECISIONS.md, 41; docs/DATA.md, "First-tier Tribunal decisions").

GOV.UK lists the decisions in its search API (``/api/search.json?filter_format=residential_property_tribunal_decision``),
a thousand to a request, and gives each one in its Content API: the tribunal's category and sub-category, the date of
the decision, the PDF, and the decision's text, which GOV.UK reads from the PDF for its own search
(``details.metadata.hidden_indexable_content``). No AI reads anything here (docs/DECISIONS.md, 6).

* `fetch` lists every decision, then fetches those not fetched before (or changed since), newest first, up to a cap
  for each run: one request at a time, at least a second apart, with the site's user agent (``fetch.Client``). Of
  each it keeps only what matching needs, in ``raw/tribunal/decisions.jsonl``: the GOV.UK page, its dates, category
  and sub-category, the case reference, the PDF's address, and the names of the parties that are organisations
  (``parties``). The text is not kept, and no person's name: a person is never a landlord this site covers. A
  decision GOV.UK stops listing is deleted from the store at the next fetch.
* `parties` reads the parties' names from the decision's opening (``header``): the lines labelled Applicant,
  Respondent, Landlord and the like, as the decisions set them out. A layout it can't read gives no names, never a
  guess.
* `load.tribunal` matches each name to a landlord only through ``register.Resolver``: a hand-checked alias in
  ``data_static/aliases.csv`` or a registered name, exactly or as ``register.normalise`` leaves it. Never by
  likeness (rapidfuzz is not used here). Names that look like a social landlord's but match none are listed for the
  owner (``staging/tribunal-unmatched.csv``).

The decisions name tenants and leaseholders. They are kept on the server only to be matched; the pages show only the
landlord, the date, the tribunal's kind of case and the case reference, with a link to the decision on GOV.UK.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

from landlords.config import Settings

log = logging.getLogger(__name__)

SEARCH_API = "https://www.gov.uk/api/search.json"
CONTENT_API = "https://www.gov.uk/api/content"
FORMAT = "residential_property_tribunal_decision"
PAGE = 1000                  # the most the search API gives in one request
HEADER_MOST = 5000           # characters of a decision's opening read for the parties


def folder(settings: Settings) -> Path:
    return settings.raw_dir / "tribunal"


def store_path(settings: Settings) -> Path:
    return folder(settings) / "decisions.jsonl"


def listing_path(settings: Settings) -> Path:
    return folder(settings) / "listing.json"


# Reading the parties from a decision's opening

# Where the opening ends: the heading "DECISION" (or "DECISIONS", "DECISION AND REASONS", "REASONS FOR …"), the
# Crown copyright line, or the first numbered paragraph
_END = re.compile(r"^\s*(?:DECISIONS?\b|REASONS\b|DETERMINATION\b|©|Decisions? of the [Tt]ribunal\b|"
                  r"Summary of (?:the )?[Dd]ecision|1\.\s)", re.M)
_ROLES = ("applicant", "respondent", "landlord", "lessor", "freeholder", "appellant", "tenant", "lessee",
          "leaseholder", "claimant", "defendant")
_ROLE_WORDS = "|".join(_ROLES)
# "Applicant : name", "Applicants\t:\tname", "Landlord\tname", "Respondent(s): name", "Respondent" with the colon and
# the name on lines of their own
_ROLE_LINE = re.compile(rf"^(?P<role>{_ROLE_WORDS})s?(?:\s*\(s\))?\s*(?:(?:[:\t]|\s{{2,}})\s*(?P<rest>.*))?$", re.I)
# any other labelled line ("Representative :", "Type of Application", "Landlord’s Address\t…"), which ends a value
_LABEL = re.compile(r"^[A-Z][^\t:]{0,60}?(?:\t|\s:|:(?:\s|$))")
_OTHER_LABEL = re.compile(r"^(?:representatives?|type of application|tribunal|date|property|properties|premises|"
                          r"case reference|venue|hmcts|in the matter|application|before)\b", re.I)
# not a name: "In person", "N/A", "None", "the leaseholders …"
_NOT_A_NAME = re.compile(r"^(?:in person|in-house|n/?a|none|not represented|unrepresented|see (?:the )?(?:schedule|annex|"
                         r"appendix)|various|the (?:leaseholders|lessees|tenants|respondents|applicants)\b|all\b|"
                         r"(?:the )?leaseholders\b|(?:the )?lessees\b|:)", re.I)
_ENUM = re.compile(r"^\s*(?:\(\s*[0-9ivx]{1,4}\s*\)|[0-9]{1,3}[.)]|\([a-z]\)|[a-z]\))\s*", re.I)
_TRAILING_PAREN = re.compile(r"\s*\([^()]*\)\s*$")
# a line that carries on the name above it: "Association Limited" under "St George’s Lodge Owners", "(formerly …)"
_CONTINUES = re.compile(r"^(?:[a-z]|\((?!\s*(?:[0-9]+|[ivx]+|[a-z])\s*\))|(?i:association|limited|ltd|trust|group|plc|llp|company|society|homes|housing|"
                        r"council)\b)")


def header(text: str) -> str:
    """The opening of a decision, up to its heading "DECISION" or its first numbered paragraph."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    m = _END.search(text, 40)
    return text[: m.start() if m else HEADER_MOST][:HEADER_MOST]


def _clean(line: str) -> str:
    s = line.replace("\u00a0", " ").replace("\x02", "-")
    s = _ENUM.sub("", s.strip())
    s = re.sub(r"\s+", " ", s).strip().strip("\"“”'‘’").strip()
    return re.sub(r"[\s.,;:]+$", "", s)


def parties(head: str) -> list[tuple[str, str]]:
    """(role, name) for each party the opening names, in order, as written. A party's value may run over several
    lines, one name to a line, until the next label or a blank line."""
    out: list[tuple[str, str]] = []
    role, values = "", []

    def flush() -> None:
        for v in values:
            name = _clean(v)
            if name and not _NOT_A_NAME.match(name) and len(name) <= 200:
                out.append((role, name))

    for raw in head.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        m = _ROLE_LINE.match(line)
        if m:
            if role:
                flush()
            role, values = m["role"].lower(), []
            rest = (m["rest"] or "").strip().lstrip(":\t ").strip()
            if rest:
                values.append(rest)
            continue
        if not role:
            continue
        if not line:
            if values:                    # a blank line after the value ends it
                flush()
                role, values = "", []
            continue
        if _LABEL.match(line) or _OTHER_LABEL.match(line):
            flush()
            role, values = "", []
            continue
        if line in (":", "\t:"):
            continue
        if values and _CONTINUES.match(line):         # a long name carried over to the next line
            values[-1] = f"{values[-1].rstrip()} {line}"
        else:
            values.append(line)
    if role:
        flush()
    return out


def name_forms(name: str) -> list[str]:
    """The forms of a party's name to look up, most whole first: as written; without a note in brackets at its end
    ("(Flat 29)", "(the Landlord)"); and, where one line names several companies, each part ("X Limited and Y
    Limited"). Each form is still matched exactly (``register.Resolver``)."""
    forms = [name]
    bare = _TRAILING_PAREN.sub("", name).strip()
    if bare and bare != name:
        forms.append(bare)
    for whole in list(forms):
        parts = [p.strip() for p in re.split(r"\s+(?:and|&)\s+|;\s*", whole) if p.strip()]
        if len(parts) > 1:
            forms += [p for p in parts if looks_like_an_organisation(p) and p not in forms]
    return forms


_ORGANISATION = re.compile(r"\b(?:limited|ltd|plc|llp|cic|housing|homes|council|borough|association|trust|group|"
                           r"partnership|society|living|communities|community|company|corporation|authority|"
                           r"properties|estates?)\b", re.I)


def looks_like_an_organisation(name: str) -> bool:
    return bool(_ORGANISATION.search(name))


def without_notes(name: str) -> str:
    """An organisation's name without a note in brackets that names no organisation, which is often a person's
    name ("Example Council (Anna Example, ref …)"): from the first bracket whose remaining text has none."""
    for m in re.finditer(r"\(", name):
        if not looks_like_an_organisation(name[m.start():]):
            return name[:m.start()].rstrip(" ,;-–")
    return name


# Fetching


# "LON/00AH/LSC/2023/0123", "LON/00BH/F77/2026/0201" (fair rents), "CHI/43UF/LSC/2024/0002-03"
CASE_REFERENCE = re.compile(r"\b[A-Z]{2,4}/[0-9A-Z]{2,5}/[0-9A-Z]{2,5}/[0-9]{4}/[0-9]{1,5}(?:[-–][0-9]{1,5})?")


def case_reference(title: str, head: str) -> str:
    """The case reference as GOV.UK's title gives it ("…: LON/00AH/LSC/2023/0123"), else as the opening does."""
    for text in (title, head):
        m = CASE_REFERENCE.search(text or "")
        if m:
            return m.group(0)
    return ""


def record(content: dict) -> dict:
    """What is kept of one decision from its Content API answer."""
    details = content.get("details") or {}
    meta = details.get("metadata") or {}
    text = meta.get("hidden_indexable_content") or ""
    head = header(text) if text else ""
    found = parties(head)
    title = content.get("title") or ""
    pdfs = [a.get("url", "") for a in details.get("attachments") or [] if a.get("url", "").lower().endswith(".pdf")]
    return {
        "base_path": content.get("base_path", ""),
        "title": title,
        "public_updated_at": content.get("public_updated_at", ""),
        "first_published_at": content.get("first_published_at", ""),
        "category": meta.get("tribunal_decision_category") or "",
        "sub_category": meta.get("tribunal_decision_sub_category") or "",
        "decision_date": meta.get("tribunal_decision_decision_date") or "",
        "case_reference": case_reference(title, head),
        "pdfs": pdfs,
        "withdrawn": bool(content.get("withdrawn_notice")),
        "text_chars": len(text),
        # the organisations among the parties, as written; how many parties were read in all (0: a layout the
        # reader doesn't know). People's names are not kept.
        "parties": [[role, without_notes(name)] for role, name in found if looks_like_an_organisation(name)],
        "parties_read": len(found),
        "fetched_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }


def read_store(settings: Settings) -> dict[str, dict]:
    """The latest record of each decision fetched, by its GOV.UK path."""
    path = store_path(settings)
    out: dict[str, dict] = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                out[r["base_path"]] = r
    return out


def read_listing(settings: Settings) -> dict[str, str] | None:
    """Every decision GOV.UK listed at the last fetch, with its timestamp; None before the first."""
    path = listing_path(settings)
    return json.loads(path.read_text()) if path.exists() else None


def list_all(client) -> dict[str, str]:
    """Every decision GOV.UK lists: its path and its public timestamp, which changes when the decision does."""
    out: dict[str, str] = {}
    start, total = 0, None
    while total is None or start < total:
        query = urlencode({"filter_format": FORMAT, "count": PAGE, "start": start, "order": "-public_timestamp",
                           "fields": "link,public_timestamp"})
        data = client.get(f"{SEARCH_API}?{query}").json()
        total = int(data.get("total", 0))
        results = data.get("results") or []
        for r in results:
            if r.get("link", "").startswith("/residential-property-tribunal-decisions/"):
                out[r["link"]] = r.get("public_timestamp", "")
        if not results:
            break
        start += PAGE
    if total and len(out) < total * 0.98:
        raise RuntimeError(f"GOV.UK listed {len(out)} of the {total} decisions it counts: try again later")
    return out


def _same_time(a: str, b: str) -> bool:
    """Whether two timestamps are the same moment (the search API gives UTC with "Z", the Content API an offset)."""
    def parse(s: str) -> datetime | None:
        try:
            return datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    pa, pb = parse(a), parse(b)
    return pa is not None and pa == pb


@dataclass
class Run:
    listed: int = 0
    known: int = 0
    to_fetch: int = 0
    fetched: int = 0
    new: list[str] = field(default_factory=list)          # paths of decisions not fetched before
    changed: list[str] = field(default_factory=list)      # fetched before, changed since
    gone: int = 0                                         # fetched before, no longer listed
    failed: list[str] = field(default_factory=list)
    no_text: int = 0
    remaining: int = 0
    error: str = ""

    def hours_left(self, interval: float = 1.0) -> float:
        return round(self.remaining * interval / 3600, 1)


def fetch(settings: Settings, cap: int | None = None, client=None) -> Run:
    """List every decision, then fetch up to ``cap`` of those not yet fetched or changed since, newest first."""
    from landlords.fetch import Client, NotFound

    cfg = settings.section("tribunal")
    cap = int(cfg.get("cap_per_run", 2000)) if cap is None else cap
    run = Run()
    own = client is None
    client = client or Client(settings)
    try:
        try:
            listed = list_all(client)
        except Exception as exc:  # noqa: BLE001 - the rest of the update goes on without it
            run.error = f"the list of decisions couldn't be read: {exc}"
            log.warning("tribunal: %s", run.error)
            return run
        folder(settings).mkdir(parents=True, exist_ok=True)
        tmp = listing_path(settings).with_suffix(".json.part")
        tmp.write_text(json.dumps(listed, sort_keys=True) + "\n")
        tmp.rename(listing_path(settings))
        have = read_store(settings)
        run.listed, run.known = len(listed), sum(p in have for p in listed)
        run.gone = sum(p not in listed for p in have)
        pending = [p for p, t in listed.items()
                   if p not in have or not _same_time(t, have[p].get("public_updated_at", ""))]
        pending.sort(key=lambda p: listed[p], reverse=True)
        run.to_fetch = len(pending)
        with store_path(settings).open("a") as fh:
            for path in pending[:max(cap, 0)]:
                try:
                    content = client.get(CONTENT_API + path).json()
                except NotFound:
                    run.failed.append(f"{path}: not found")
                    continue
                except Exception as exc:  # noqa: BLE001 - one decision must not stop the rest
                    run.failed.append(f"{path}: {exc}")
                    continue
                rec = record(content)
                rec["base_path"] = rec["base_path"] or path
                if not rec["text_chars"]:
                    run.no_text += 1
                (run.changed if path in have else run.new).append(path)
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()
                run.fetched += 1
        run.remaining = max(run.to_fetch - run.fetched, 0)
        compact(settings, listed)
    finally:
        if own:
            client.close()
    return run


def compact(settings: Settings, listed: dict[str, str]) -> None:
    """Keep one record of each decision, its latest, and none of a decision GOV.UK no longer lists (withdrawn or
    taken down), so what was taken down there is gone here too."""
    keep = [r for p, r in sorted(read_store(settings).items()) if p in listed]
    tmp = store_path(settings).with_suffix(".jsonl.part")
    tmp.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep))
    tmp.rename(store_path(settings))


def summary(run: Run, interval: float = 1.0) -> dict:
    """The run, for the update's report and the weekly email."""
    return {"listed": run.listed, "fetched": run.fetched, "new": len(run.new), "changed": len(run.changed),
            "gone": run.gone, "failed": run.failed[:20], "failed_count": len(run.failed), "no_text": run.no_text,
            "remaining": run.remaining, "hours_left": run.hours_left(interval), "error": run.error}
