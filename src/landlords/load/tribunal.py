"""The First-tier Tribunal's residential property decisions, matched to landlords: ``tribunal``
(src/landlords/tribunal.py; docs/DECISIONS.md, 41).

A decision is linked to a landlord only when a party's name in it is a name ``register.Resolver`` finds: a
hand-checked alias in ``data_static/aliases.csv`` or a registered name, exactly or as ``register.normalise`` leaves
it ("Places For People Homes" for "Places for People Homes Limited"). Nothing is matched by likeness. A company with no
page of its own goes on the page of the landlord whose group it is in, as the Ombudsman's figures do (the ``owners``
table). A council named where it acted as the local housing authority (licensing a shared house, say) is not matched:
those decisions are not about it as a landlord ([tribunal] council_as_regulator in config/settings.toml).

The names that look like a social landlord's ([tribunal] landlord_words) but match no landlord are written to
``staging/tribunal-unmatched.csv`` for the owner, as missed searches are listed: names to check by hand and add to
aliases.csv where they are a landlord's. Only organisations' names are listed, never a person's.

The table keeps each matched party's name only, never another party's.
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict

import pyarrow as pa

from landlords.config import Settings
from landlords.fetch import latest
from landlords.load.common import record_sources, write_table

SCHEMA = pa.schema([
    ("landlord_id", pa.string()),       # the registered company the name matched; its page is found through the
                                        # ``owners`` table, as for the Ombudsman's figures (profile.tribunal_for)
    ("name_in_decision", pa.string()),  # that party's name as the decision gives it
    ("how", pa.string()),               # how the name was matched (register.Resolver.HOW)
    ("role", pa.string()),              # applicant, respondent, landlord ...
    ("case_reference", pa.string()),
    ("decision_date", pa.string()),
    ("category", pa.string()),          # the tribunal's category and sub-category, in its own words
    ("kind", pa.string()),
    ("url", pa.string()),               # the decision's page on GOV.UK
    ("published_at", pa.string()),
    ("source_file", pa.string()),       # the finder's page, kept by fetch.py, for the licence and the date fetched
])

UNMATCHED_FIELDS = ["name", "decisions", "latest_case", "latest_date", "example", "roles"]
GOVUK = "https://www.gov.uk"


def labels(settings: Settings) -> tuple[dict[str, str], dict]:
    """The finder's names for its categories and sub-categories, and the note of the page they came from."""
    note = latest(settings, "tribunal", "finder")
    out: dict[str, str] = {}
    if note:
        with open(note["path"]) as fh:
            content = json.load(fh)
        for facet in (content.get("details") or {}).get("facets") or []:
            for v in facet.get("allowed_values") or []:
                out[v.get("value", "")] = v.get("label", "")
    return out, note or {}


def _words(items: list[str]) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(re.escape(w) for w in items) + r")\b", re.I)


def looks_like_a_landlord(name: str, cfg: dict) -> bool:
    """A name worth the owner's look: an organisation's name with a word social landlords' names have, and none of
    the words of residents' and management companies."""
    return bool(_words(cfg.get("landlord_words", ["housing", "homes", "council"])).search(name)) \
        and not _words(cfg.get("not_landlord_words", ["residents"])).search(name)


def as_regulator(d: dict, cfg: dict) -> bool:
    """Whether a decision is of a kind where a council takes part as the local housing authority, not as a landlord:
    by GOV.UK's category or sub-category, or by the case's type in its reference ("MAN/00BR/HNA/2025/0672": HNA, an
    appeal against a council's financial penalty), which also catches a decision GOV.UK filed under another
    category."""
    from landlords import tribunal

    kinds = set(cfg.get("council_as_regulator", []))
    if d.get("category") in kinds or d.get("sub_category") in kinds:
        return True
    ref = d.get("case_reference") or tribunal.case_reference(d.get("title", ""), "")
    code = ref.split("/")[2] if ref.count("/") >= 4 else ""
    return bool(code) and code.startswith(tuple(cfg.get("council_as_regulator_codes", [])))


def load(settings: Settings) -> dict[str, int]:
    from landlords import tribunal
    from landlords.register import Resolver, landlords

    cfg = settings.section("tribunal")
    names, finder = labels(settings)
    store = tribunal.read_store(settings)
    listing = tribunal.read_listing(settings)
    reg = landlords()
    resolver = Resolver()
    out: list[dict] = []
    unmatched: dict[str, dict] = {}
    counts = defaultdict(int)
    for path, d in sorted(store.items()):
        # a decision GOV.UK no longer lists, or has withdrawn, is not shown
        if d.get("withdrawn") or (listing is not None and path not in listing):
            counts["withdrawn_or_gone"] += 1
            continue
        counts["decisions"] += 1
        if not d.get("parties_read"):
            counts["no_parties_read"] += 1
            continue
        found = [tuple(x) for x in d.get("parties") or []]
        seen: set[str] = set()
        matched_any = False
        for role, name in found:
            lid = how = ""
            for form in tribunal.name_forms(name):
                lid, how = resolver.resolve(form)
                if lid:
                    break
            if not lid:
                if looks_like_a_landlord(name, cfg):
                    u = unmatched.setdefault(name, {"name": name, "decisions": 0, "latest_case": "",
                                                    "latest_date": "", "example": "", "roles": set()})
                    u["decisions"] += 1
                    u["roles"].add(role)
                    if d.get("decision_date", "") >= u["latest_date"]:
                        u.update(latest_case=d.get("case_reference", ""), latest_date=d.get("decision_date", ""),
                                 example=GOVUK + path)
                continue
            r = reg.get(lid, {})
            if r.get("type") == "council" and as_regulator(d, cfg):
                counts["council_as_regulator"] += 1
                continue
            matched_any = True
            if lid in seen:
                continue
            seen.add(lid)
            sub = d.get("sub_category") or ""
            out.append({"landlord_id": lid, "name_in_decision": name, "how": how, "role": role,
                        "case_reference": d.get("case_reference") or tribunal.case_reference(d.get("title", ""), ""),
                        "decision_date": d.get("decision_date", ""),
                        "category": names.get(d.get("category", ""), d.get("category", "")),
                        "kind": names.get(sub, "") or names.get(d.get("category", ""), d.get("category", "")),
                        "url": GOVUK + path, "published_at": d.get("first_published_at", ""),
                        "source_file": finder.get("sha256", "")})
        counts["matched"] += matched_any
    write_table(settings, "tribunal", out, SCHEMA)
    if finder:
        record_sources(settings, [finder])
    rows = sorted(unmatched.values(), key=lambda u: (-u["decisions"], u["name"].lower()))
    path = settings.staging_dir / "tribunal-unmatched.csv"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=UNMATCHED_FIELDS, lineterminator="\n")
        w.writeheader()
        for u in rows:
            w.writerow({**u, "roles": " ".join(sorted(u["roles"]))})
    return {"decisions": counts["decisions"], "no_parties_read": counts["no_parties_read"],
            "matched_decisions": counts["matched"], "landlords": len({r["landlord_id"] for r in out}), "council_as_regulator": counts["council_as_regulator"],
            "withdrawn_or_gone": counts["withdrawn_or_gone"], "unmatched_names": len(rows)}


def read_unmatched(settings: Settings) -> list[dict]:
    path = settings.staging_dir / "tribunal-unmatched.csv"
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["decisions"] = int(r["decisions"])
    return rows
