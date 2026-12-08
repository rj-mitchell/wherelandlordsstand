"""Everything a landlord's page shows, gathered from the staging tables: ``build_profiles``.

Each figure is kept with the hash of the file it came from (``source``), so the page can link every figure to its
published file and year. Nothing here changes a published figure; positions among similar landlords come from
``scores`` and are labelled as ours.
"""

from __future__ import annotations

import csv
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from landlords.config import Settings
from landlords.load.common import read_table
from landlords.register import aliases, landlord_name, landlords, normalise, tidy_name
from landlords.score import rules
from landlords.sisters import council_url

ALSO_KNOWN = ("short", "trading", "logo label", "managing body", "group")


@dataclass
class Data:
    """The staging tables, read once."""

    settings: Settings
    reg: dict = field(default_factory=dict)
    tables: dict = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.reg = landlords()
        for name in ("tsm", "tsm_coverage", "tsm_survey", "grades", "groups", "ombudsman", "owners",
                     "landlord_area", "peer_groups", "scores"):
            self.tables[name] = read_table(self.settings, name)
        path = self.settings.staging_dir / "sources.json"
        self.sources = json.loads(path.read_text()) if path.exists() else {}
        self.aliases = defaultdict(list)
        for a in aliases():
            self.aliases[a["landlord_id"]].append(a)
        self.parents = {g["landlord_id"]: g["parent_id"] for g in self.tables["groups"] if g["parent_id"]}
        self.tsm_periods = sorted({c["period"] for c in self.tables["tsm_coverage"]})
        self.om_periods = sorted({r["period"] for r in self.tables["ombudsman"]})
        self.index = {name: defaultdict(list) for name in ("tsm", "tsm_coverage", "tsm_survey", "grades",
                                                            "landlord_area", "peer_groups", "scores")}
        for name, idx in self.index.items():
            key = "profile_id" if name == "landlord_area" else "landlord_id"
            for r in self.tables[name]:
                idx[r[key]].append(r)
        # the regulator's headline report for each TSM year, which the page cites for the regional median
        from landlords.fetch import read_index

        self.reports = {}
        for r in read_index(self.settings, "tsm"):
            if r["role"] == "report" and "headline" in r.get("title", "").lower():
                self.reports[r["period"]] = r["sha256"]
                self.sources.setdefault(r["sha256"], {k: r.get(k) for k in (
                    "source", "role", "period", "title", "url", "page", "publisher", "licence", "fetched_at", "file",
                    "bytes")})
        self.om_by_profile = defaultdict(list)
        owner = {o["landlord_id"]: o["profile_id"] for o in self.tables["owners"]}
        for r in self.tables["ombudsman"]:
            if owner.get(r["landlord_id"]):
                self.om_by_profile[owner[r["landlord_id"]]].append(r)
        # the First-tier Tribunal's decisions that name a company, on the page of the landlord it is, or whose group it
        # is in, as the Ombudsman's figures are (docs/DECISIONS.md, 41)
        from landlords.load.common import MissingFile

        try:
            self.tables["tribunal"] = read_table(self.settings, "tribunal")
        except MissingFile:
            self.tables["tribunal"] = []
        self.tribunal_by_profile = defaultdict(list)
        for r in self.tables["tribunal"]:
            page = owner.get(r["landlord_id"]) or (r["landlord_id"] if self.reg.get(r["landlord_id"], {}).get(
                "profiled") == "yes" else "")
            if page:
                self.tribunal_by_profile[page].append(r)


def _latest(rows: list[dict], key: str = "period") -> str | None:
    return max((r[key] for r in rows), default=None)


def grade_for(data: Data, lid: str) -> dict:
    """The landlord's latest consumer grade in the current judgements, or its nearest registered parent's."""
    chain, cur, seen = [], lid, set()
    while cur and cur not in seen:
        chain.append(cur)
        seen.add(cur)
        cur = data.parents.get(cur, "")
    out: dict = {"grade": None}
    for who in chain:
        rows = [g for g in data.index["grades"][who] if g["table"] == "current"]
        consumer = [g for g in rows if g["standard"] == "consumer" and g["grade"]]
        if consumer:
            g = max(consumer, key=lambda x: x["grade_date"] or date.min)
            out = {"grade": g["grade"], "date": g["grade_date"], "change": g["change"],
                   "publication": g["publication_type"], "source": g["source_file"],
                   "by": who, "by_name": landlord_name(data.reg.get(who, {}).get("display_name") or g["name_published"])}
            break
    # The regulator's grades for governance (how well it is run) and viability (its finances), its own or its nearest
    # registered parent's, as the consumer grade above. Councils get neither (docs/DECISIONS.md, 38).
    out["others"] = []
    for standard in ("governance", "viability"):
        for who in chain:
            rows = [g for g in data.index["grades"][who] if g["table"] == "current" and g["standard"] == standard
                    and g["grade"]]
            if rows:
                g = max(rows, key=lambda x: x["grade_date"] or date.min)
                out["others"].append({"standard": standard, "grade": g["grade"], "date": g["grade_date"],
                                      "source": g["source_file"], "by": who,
                                      "by_name": landlord_name(data.reg.get(who, {}).get("display_name")
                                                               or g["name_published"])})
                break
    own = data.index["grades"][lid]
    under = [g for g in own if g["table"] == "under-review"]
    if under:
        out["under_review"] = {"date": under[-1]["publication_date"], "source": under[-1]["source_file"]}
    notices = [g for g in own if g["table"] == "enforcement"]
    if notices:
        out["enforcement"] = {"date": notices[-1]["publication_date"], "source": notices[-1]["source_file"]}
    if not out.get("source"):
        cur = [g for g in data.tables["grades"] if g["table"] == "current"]
        out["source"] = cur[0]["source_file"] if cur else ""
    return out


def bands_for(data: Data, lid: str) -> dict:
    r = rules()
    if not data.tsm_periods:
        return {}
    latest = data.tsm_periods[-1]
    previous = data.tsm_periods[-2] if len(data.tsm_periods) > 1 else None
    scores = data.index["scores"][lid]
    peer = next((p for p in data.index["peer_groups"][lid] if p["period"] == latest), None)
    by = {(s["period"], s["kind"], s["item"]): s for s in scores}

    def item(kind: str, key: str) -> dict:
        now = by.get((latest, kind, key))
        old = by.get((previous, kind, key)) if previous else None
        trend = None
        # A move is shown only if both years were scored on the same number of measures: otherwise a change of
        # band could come from different figures being available, not from the landlord.
        if now and old and now["band"] and old["band"] and now["band"] != old["band"] \
                and now["measures_used"] == old["measures_used"]:
            trend = {"direction": "up" if now["band"] > old["band"] else "down", "old_band": old["band"],
                     "old_period": previous}
        return {"band": now["band"] if now else None, "value": now["value"] if now else None,
                "note": now["note"] if now else "", "trend": trend,
                "measures_used": now["measures_used"] if now else None}

    out = {"period": latest, "peer": peer,
           "headline": {"key": r["headline"]["measure"], "label": r["headline"]["label"],
                        **item("headline", r["headline"]["measure"])},
           "pillars": []}
    for key, p in r["pillars"].items():
        measures = []
        for m in p["measures"]:
            s = by.get((latest, "measure", m))
            # "better": which way the measure runs, so the page can say so where lower is better (RP01)
            measures.append({"key": m, "label": r["measures"][m]["label"], "unit": r["measures"][m]["unit"],
                             "better": r["measures"][m]["better"],
                             "value": s["value"] if s else None, "band": s["band"] if s else None,
                             "note": s["note"] if s else ""})
        out["pillars"].append({"key": key, "label": p["label"], **item("pillar", key), "measures": measures})
    tsm_rows = [t for t in data.index["tsm"][lid] if t["period"] == latest]
    cov = [c for c in data.index["tsm_coverage"][lid] if c["period"] == latest]
    out["source"] = tsm_rows[0]["source_file"] if tsm_rows else (cov[0]["source_file"] if cov else "")
    scored = {m for p in r["pillars"].values() for m in p["measures"]} | {r["headline"]["measure"]}
    stock = peer["stock_type"] if peer else "LCRA"
    other = []
    for m, spec in r["measures"].items():
        if m in scored:
            continue
        row = next((t for t in tsm_rows if t["measure"] == m and t["method"] == "all"
                    and t["stock_type"] in (stock, "ALL")), None)
        if row:
            other.append({"key": m, "label": spec["label"], "unit": spec["unit"], "better": spec["better"],
                          "value": row["value"], "status": row["status"]})
    out["other"] = other
    return out


def safety_for(data: Data, lid: str) -> dict:
    r = rules()["building_safety"]
    if not data.tsm_periods:
        return {}
    latest = data.tsm_periods[-1]
    rows = {t["measure"]: t for t in data.index["tsm"][lid] if t["period"] == latest and t["measure"] in r["measures"]}
    if not rows:
        return {}
    checks = []
    for m, label in r["measures"].items():
        t = rows.get(m)
        checks.append({"key": m, "label": label, "value": t["value"] if t else None,
                       "status": t["status"] if t else "not published"})
    applies = [c for c in checks if c["status"] != "undefined"]
    done = all(c["value"] is not None and c["value"] >= r["complete_at"] for c in applies)
    return {"period": latest, "year": "20" + latest[-2:], "all_done": done, "checks": checks,
            "source": next(iter(rows.values()))["source_file"]}


def ombudsman_for(data: Data, lid: str) -> dict:
    rows = data.om_by_profile.get(lid, [])
    latest = data.om_periods[-1] if data.om_periods else None
    reports = defaultdict(dict)
    for r in rows:
        reports[(r["period"], r["name_published"])][r["measure"]] = r["value"]
        reports[(r["period"], r["name_published"])]["_source"] = r["source_file"]
        # the company the report is about: this landlord, or a company in its group (then the page says so)
        reports[(r["period"], r["name_published"])]["_landlord"] = r["landlord_id"]
    out = {"period": latest, "reports": [], "earlier": []}
    for (period, name), m in sorted(reports.items()):
        entry = {"period": period, "name": name, **m}
        (out["reports"] if period == latest else out["earlier"]).append(entry)
    return out


def tribunal_for(data: Data, lid: str) -> dict | None:
    """The First-tier Tribunal's published decisions that name the landlord, or a company in its group with no page of
    its own, as a party: newest first, one row a decision (docs/DECISIONS.md, 41). Only what the page shows: the date,
    the tribunal's kind of case, the case reference, the decision's page on GOV.UK and the name the decision gives
    the landlord. Nothing about the outcome, and no other party's name."""
    rows: dict[str, dict] = {}
    for r in sorted(data.tribunal_by_profile.get(lid, []), key=lambda r: (r["landlord_id"] != lid, r["landlord_id"])):
        rows.setdefault(r["url"], r)
    if not rows:
        return None
    out = sorted(rows.values(), key=lambda r: (r["decision_date"], r["case_reference"]), reverse=True)
    return {"decisions": [{k: r[k] for k in ("decision_date", "kind", "case_reference", "url", "name_in_decision")}
                          for r in out],
            "source": out[0]["source_file"]}


def survey_size(data: Data, lid: str) -> dict | None:
    """The number of tenants who answered the landlord's latest survey and the margin of error it gives, as it
    published them, for the homes its bands are worked out on (docs/DECISIONS.md, 38). None of our own."""
    if not data.tsm_periods:
        return None
    latest = data.tsm_periods[-1]
    peer = next((p for p in data.index["peer_groups"][lid] if p["period"] == latest), None)
    stock = peer["stock_type"] if peer else "LCRA"
    row = next((s for s in data.index["tsm_survey"][lid] if s["period"] == latest and s["stock_type"] == stock
                and s["sample"]), None)
    if not row:
        return None
    return {"period": latest, "responses": row["sample"], "margin_of_error": row["margin_of_error"],
            "census": (row["census_or_sample"] or "").lower() == "census", "source": row["source_file"]}


# Shared owners' results (low-cost home ownership, LCHO), in the regulator's order: shared owners aren't asked about
# repairs (TP02 to TP04), and their complaints measures are mostly undefined ([U])
SHARED_MEASURES = ("TP01", "TP05", "TP06", "TP07", "TP08", "TP09", "TP10", "TP11", "TP12",
                   "CH01_1", "CH01_2", "CH02_1", "CH02_2")


def shared_owners(data: Data, lid: str) -> dict | None:
    """The latest survey's results for the landlord's shared owners, as published, unbanded (config/scoring.toml:
    shared owners' results are shown but not scored; docs/DECISIONS.md, 40), with how many answered. None where it
    published none."""
    if not data.tsm_periods:
        return None
    latest = data.tsm_periods[-1]
    specs = rules()["measures"]
    rows = {t["measure"]: t for t in data.index["tsm"][lid]
            if t["period"] == latest and t["stock_type"] == "LCHO" and t["method"] == "all"}
    figures = [{"key": m, "label": specs[m]["label"], "unit": specs[m]["unit"], "better": specs[m]["better"],
                "value": rows[m]["value"], "status": rows[m]["status"]}
               for m in SHARED_MEASURES if m in rows and m in specs and rows[m]["value"] is not None]
    if not any(f["key"].startswith("TP") for f in figures):
        return None
    survey = next((s for s in data.index["tsm_survey"][lid] if s["period"] == latest and s["stock_type"] == "LCHO"),
                  None)
    return {"period": latest, "figures": figures, "source": next(iter(rows.values()))["source_file"],
            "responses": survey["sample"] if survey else None,
            "margin_of_error": survey["margin_of_error"] if survey else None}


def regional_median(data: Data, lid: str) -> dict | None:
    """The regulator's median overall satisfaction for landlords in the same region as this one, as context beside its
    band, never a rank (config/scoring.toml, [regional_median]; docs/DECISIONS.md, 40). Only for rented homes, in the
    year the figure is for, and only where the landlord's region is one of the report's (not "Mixed")."""
    spec = rules().get("regional_median") or {}
    period = spec.get("period")
    if not data.tsm_periods or data.tsm_periods[-1] != period or not data.reports.get(period):
        return None
    peer = next((p for p in data.index["peer_groups"][lid] if p["period"] == period), None)
    cov = next((c for c in data.index["tsm_coverage"][lid] if c["period"] == period), None)
    group = spec["regions"].get(cov["region"]) if cov else None
    if not peer or peer["stock_type"] != "LCRA" or group not in spec["medians"]:
        return None
    return {"period": period, "group": group, "median": spec["medians"][group], "source": data.reports[period]}


def survey_note(data: Data, lid: str) -> dict | None:
    """How the landlord asked most of its tenants in its latest survey, and how most similar landlords did: shown on
    every page that compares it, whether or not they differ (docs/DECISIONS.md, 40)."""
    if not data.tsm_periods:
        return None
    peer = next((p for p in data.index["peer_groups"][lid] if p["period"] == data.tsm_periods[-1]), None)
    if peer and peer["survey_method"] and peer["peer_survey_method"]:
        return {"method": peer["survey_method"], "peer_method": peer["peer_survey_method"],
                "same": peer["survey_method"] == peer["peer_survey_method"]}
    return None


def areas_for(data: Data, lid: str) -> list[dict]:
    rows = [{**a, "area_name": tidy_name(a["area_name"])} for a in data.index["landlord_area"][lid]
            if a["gss"].startswith("E") and a["rented_homes"]]
    return sorted(rows, key=lambda a: -a["rented_homes"])


def homes_for(data: Data, lid: str) -> dict | None:
    if not data.tsm_periods:
        return None
    latest = data.tsm_periods[-1]
    pop = [s for s in data.index["tsm_survey"][lid]
           if s["period"] == latest and s["population"] and s["stock_type"] in ("LCRA", "COMB")]
    if not pop:
        return None
    return {"homes": sum(s["population"] for s in pop), "period": latest, "source": pop[0]["source_file"]}


def regulator_notes(data: Data, lid: str) -> list[dict]:
    if not data.tsm_periods:
        return []
    latest = data.tsm_periods[-1]
    return [{"note": c["rsh_comment"], "source": c["source_file"]} for c in data.index["tsm_coverage"][lid]
            if c["period"] == latest and c["rsh_comment"]]


def reporting_for(data: Data, lid: str) -> dict | None:
    """Why a landlord has stopped publishing its own tenant survey results, and who publishes them now
    (data_static/reporting.csv, written from the regulator's files)."""
    from landlords.config import STATIC_DIR

    path = STATIC_DIR / "reporting.csv"
    if not path.exists():
        return None
    with open(path, newline="", encoding="utf-8") as fh:
        row = next((r for r in csv.DictReader(fh) if r["landlord_id"] == lid), None)
    if not row:
        return None
    other = data.reg.get(row["reported_by"] or "", {})
    return {"reason": row["reason"], "from_period": row["from_period"],
            "other": {"name": landlord_name(other.get("display_name") or other.get("legal_name")), "slug": other.get("slug")}
            if other else None}


# "Bromford Flagship Limited became Bromford Flagship LiveWest Limited 2 February 2026.": a name change the regulator
# records in its judgements, in the row of the company that changed its name (not "became a subsidiary of").
_BECAME = re.compile(r"([A-Z][^.;]*?) became (?!a subsidiary)([A-Z][^.;]*?)(?=\s*[-–,]|\s+on\b|\s+in\b|\s+\d|\.|$)")


def earlier_names(data: Data, lid: str) -> list[str]:
    """The landlord's earlier names: those marked "former" in aliases.csv, and those the regulator's judgements record
    it changing from, where the name it changed to is the landlord's own (docs/DECISIONS.md, 37)."""
    reg = data.reg[lid]
    own = {normalise(reg["legal_name"]), normalise(reg["display_name"] or "")}
    names = [a["alias"] for a in data.aliases.get(lid, []) if a["kind"] == "former"]
    for g in data.index["grades"][lid]:
        for m in _BECAME.finditer(g.get("name_change") or ""):
            if normalise(m.group(2)) in own and normalise(m.group(1)) not in own:
                names.append(m.group(1).strip())
    out: dict[str, str] = {}
    for n in names:
        out.setdefault(normalise(n), tidy_name(n))
    return sorted(out.values())


def _page(data: Data, lid: str) -> dict | None:
    """A landlord's name and page, where it has a page here."""
    r = data.reg.get(lid or "", {})
    if r.get("profiled") != "yes":
        return None
    return {"id": lid, "name": landlord_name(r.get("display_name") or r.get("legal_name")), "slug": r.get("slug")}


def group_for(data: Data, lid: str) -> dict:
    """Where a landlord is in a group with another company that has a page of its own (docs/DECISIONS.md, 37): its
    group's page (``parent``), or the companies in its group with pages of their own (``subsidiaries``), and which of
    those each of its figures leaves out. A company with a page of its own is never counted in its group's homes by
    area (the ``owners`` table gives its homes to its own page), and is left out of the group's tenant survey when it
    published one itself."""
    out: dict = {"parent": _page(data, data.parents.get(lid, "")), "subsidiaries": [], "survey_without": [],
                 "areas_without": [], "ombudsman_without": [], "parent_ombudsman": None}
    subs = sorted((x for x in (_page(data, c) for c, par in data.parents.items() if par == lid) if x),
                  key=lambda x: x["name"])
    out["subsidiaries"] = subs
    latest = data.tsm_periods[-1] if data.tsm_periods else None
    for s in subs:
        if latest and any(r["period"] == latest for r in data.index["tsm_survey"][s["id"]]):
            out["survey_without"].append(s)
        if any(a["gss"].startswith("E") and a["rented_homes"] for a in data.index["landlord_area"][s["id"]]):
            out["areas_without"].append(s)
        if ombudsman_for(data, s["id"])["reports"]:
            out["ombudsman_without"].append(s)
    if out["parent"]:
        reports = ombudsman_for(data, out["parent"]["id"])["reports"]
        if reports:
            out["parent_ombudsman"] = {**out["parent"], "period": reports[0]["period"]}
    return out


def registered_as(name: str, legal_name: str) -> str:
    """The landlord's registered name, tidied, where the name its page shows is not that name less "Limited" and the
    like ("London Borough of Camden Council" for Camden Council); otherwise ""."""
    legal = tidy_name(legal_name)
    return legal if normalise(legal) != normalise(name) else ""


def build_profile(data: Data, lid: str) -> dict:
    reg = data.reg[lid]
    al = data.aliases.get(lid, [])
    successor = data.reg.get(reg.get("successor_id") or "", {})
    name = landlord_name(reg["display_name"] or reg["legal_name"])
    p = {
        "id": lid, "name": name, "legal_name": reg["legal_name"],
        # the name it is registered under, where the page shows another (docs/DECISIONS.md, 31)
        "registered_as": registered_as(name, reg["legal_name"]),
        "slug": reg["slug"], "type": reg["type"], "status": reg["status"],
        "successor": {"name": landlord_name(successor.get("display_name") or successor.get("legal_name")),
                      "slug": successor.get("slug"), "date": reg.get("successor_date")} if successor else None,
        # not a name with a `valid_to`, such as a body that no longer manages the council's homes: search still finds it
        "also_known_as": sorted({tidy_name(a["alias"]) for a in al if a["kind"] in ALSO_KNOWN and not a.get("valid_to")}
                                - {name}),
        "formerly": earlier_names(data, lid)[:6],
        "homes": homes_for(data, lid), "grade": grade_for(data, lid), "bands": bands_for(data, lid),
        "survey_note": survey_note(data, lid), "survey_size": survey_size(data, lid), "safety": safety_for(data, lid),
        "shared_owners": shared_owners(data, lid), "regional_median": regional_median(data, lid),
        "gss": reg.get("gss") or "",
        "ombudsman": ombudsman_for(data, lid), "areas": areas_for(data, lid),
        "tribunal": tribunal_for(data, lid),
        "regulator_notes": regulator_notes(data, lid),
        "council_link": council_url(data.settings, reg["gss"]) if reg["type"] == "council" else "",
        "reporting": reporting_for(data, lid),
        "group": group_for(data, lid),
    }
    # The Ombudsman's earlier figures for the companies in its group with pages of their own, by the name in each
    # report, so the group's page shows what was published before they joined it (docs/DECISIONS.md, 37)
    for s in p["group"]["subsidiaries"]:
        for r in ombudsman_for(data, s["id"])["earlier"]:
            p["ombudsman"]["earlier"].append({**r, "_page": s["slug"]})
    p["ombudsman"]["earlier"].sort(key=lambda r: (r["period"], r["name"]))
    used = set()

    def collect(x) -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("source", "_source", "source_file") and v:
                    used.add(v)
                elif k == "source_files" and v:
                    used.update(v.split(","))
                else:
                    collect(v)
        elif isinstance(x, list):
            for v in x:
                collect(v)

    collect(p)
    p["sources"] = [{"sha": s, **data.sources.get(s, {})} for s in sorted(used, key=lambda s: source_order(data, s))]
    return p


def source_order(data: Data, sha: str) -> tuple[str, ...]:
    """Where a file comes in a page's numbered list of sources: by source and period, then by title, file name and
    hash, so that two files from the same source and period (the regulator's council and housing association stock
    files, say) are always numbered the same way. Left in the order of a Python set, which changes from one run to the
    next, they made two builds of the same data differ."""
    s = data.sources.get(sha, {})
    return (s.get("source", ""), s.get("period", ""), s.get("title", ""), s.get("file", ""), sha)


def build_profiles(settings: Settings) -> list[dict]:
    data = Data(settings)
    return [build_profile(data, lid) for lid, r in sorted(data.reg.items(), key=lambda kv: kv[1]["slug"] or "")
            if r.get("profiled") == "yes"]
