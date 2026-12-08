"""The pages beyond the profiles: home and search, council areas, compare, your rights, data downloads, corrections and
privacy (`landlords build`, through ``site.build``). Every sentence is in config/wording.toml, or config/rights.toml
for the rights page; the privacy notice's blocks that every site of the family shares are the family kit's
(config/privacy/).
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections import defaultdict
from pathlib import Path

from landlords.config import Settings, load_kit_privacy, load_toml
from landlords.register import landlord_name, normalise, slugify, tidy_name
from landlords.score import rules
from landlords.sisters import council_url, councils_covered
from landlords.site import (
    band_name,
    breadcrumbs,
    charity,
    esc,
    file_size,
    file_title,
    fill,
    fill_html,
    first_fit,
    month,
    nice_date,
    page,
    rich,
    sister_link,
    site_url,
    stack_table,
    titled,
    year,
)
from landlords.statements import slot

# Search


_ASSOCIATION = re.compile(r"\bhousing association\b", re.IGNORECASE)


def names_json(profiles: list[dict], reg: dict, aliases: list[dict], w: dict, parents: dict[str, str] | None = None,
               small: set[str] | frozenset[str] = frozenset(), successors: dict[str, str] | None = None) -> list[dict]:
    """Every name a reader might search for. Profiled landlords carry their slug (``s``). Every other active landlord
    is listed too, so a search can say what we know of it:

    * in the group of a profiled landlord (``parents``, the SDR's group structure): that landlord's slug and name
      (``g``), with ``r`` "part" if it is the company's nearest profiled parent, or "group" if it is the one profiled
      company in the same group;
    * otherwise, merged into or made part of a landlord with a page, as the regulator's judgements record it
      (``successors``, ``judgement_successors``): that landlord, with ``r`` "now";
    * known from the regulator's figures to have fewer than 1,000 homes (``small``): ``z``, but never where one of
      its names is also a name of a landlord with a page (Optivo, now Southern Housing's former name): the reader
      typed that landlord's name, so its size is not this company's to give (docs/DECISIONS.md, 40);
    * otherwise nothing more, and search claims nothing about its size.
    """
    from landlords.area import owner_map

    by_id: dict[str, set[str]] = defaultdict(set)
    for a in aliases:
        by_id[a["landlord_id"]].add(a["alias"])

    def keys(names) -> list[str]:
        # each name as normalise() leaves it, and as typed without "Association" ("Hyde Housing" is the start of "Hyde
        # Housing Association", which normalise() leaves as "hyde"; docs/DECISIONS.md, 40)
        return sorted({k for n in names for k in (normalise(n), normalise(_ASSOCIATION.sub("Housing", n)))} - {""})

    out = []
    profiled = {p["id"]: p for p in profiles}
    for p in profiles:
        # with its earlier names, as the regulator's judgements and aliases.csv record them (docs/DECISIONS.md, 37, 40)
        names = {p["name"], p["legal_name"], *by_id[p["id"]], *p.get("formerly", [])}
        out.append({"n": p["name"], "s": p["slug"], "t": w["types"].get(p["type"], p["type"]),
                    "a": p["also_known_as"][:4], "k": keys(names)})
    covered_keys = {k for e in out for k in e["k"]}
    successors = successors or {}
    rest = [lid for lid, r in reg.items() if lid not in profiled and r["status"] == "active"]
    owners = owner_map(parents or {}, set(profiled), set(rest))
    in_group: dict[str, set[str]] = defaultdict(set)     # a group's top parent -> its profiled companies
    for lid in profiled:
        if reg.get(lid, {}).get("group_id"):
            in_group[reg[lid]["group_id"]].add(lid)
    for lid in rest:
        r = reg[lid]
        shown = landlord_name(r["legal_name"])
        e = {"n": shown, "k": keys((shown, r["legal_name"], *by_id[lid]))}
        pid, how = owners[lid][0], "part"
        mates = in_group.get(r.get("group_id") or lid, set())      # a group's top parent has no group_id of its own
        if not pid and len(mates) == 1:
            pid, how = next(iter(mates)), "group"
        if not pid and successors.get(lid) in profiled:
            pid, how = successors[lid], "now"
        if pid:
            e |= {"s": profiled[pid]["slug"], "g": profiled[pid]["name"], "r": how}
        elif lid in small and not covered_keys & set(e["k"]):
            e["z"] = 1
        out.append(e)
    return out


def search_facts(settings: Settings) -> tuple[dict[str, str], set[str]]:
    """For search: each company's registered parent (the SDR's group structure), and the landlords the regulator's
    figures show to have fewer than 1,000 homes: those the SDR calls "Small", and councils whose own return (LADR)
    counts fewer homes than that in all."""
    from landlords.load.common import read_table

    groups = read_table(settings, "groups")
    parents = {g["landlord_id"]: g["parent_id"] for g in groups if g["parent_id"]}
    small = {g["landlord_id"] for g in groups if g["size"].lower() == "small"}
    least = settings.section("coverage").get("min_homes", 1000)
    small |= {r["landlord_id"] for r in read_table(settings, "stock_area")
              if r["basis"] == "council total" and r["measure"] == "all_owned" and r["value"] < least}
    return parents, small


# The regulator's lines on mergers in its judgements ("One Housing Group Limited became a subsidiary of The Riverside
# Group Limited on 1 December 2021."; "Southern Housing Group Limited and Optivo amalgamated to form Southern Housing 16
# December 2022."): the companies before the verb, the landlord after it
_NAMES = r"[A-Z][\w&'’.() ,-]*?"
_END = r"(?=\s+on\b|\s+-|\s+\(|\s+\d|\.|$)"
_JOINED = [re.compile(rf"(?P<a>{_NAMES}) became (?:a subsidiary|subsidiaries) of (?P<b>{_NAMES}){_END}"),
           re.compile(rf"(?P<a>{_NAMES}) (?:amalgamated|merged)(?: with (?P<c>{_NAMES}))? to (?:form|become) "
                      rf"(?P<b>{_NAMES}){_END}"),
           re.compile(rf"(?P<a>{_NAMES}) merged with (?P<b>{_NAMES}){_END}"),
           re.compile(rf"(?P<a>{_NAMES}) transferred (?:its |their )?engagements to (?P<b>{_NAMES}){_END}")]


def judgement_successors(grades: list[dict], reg: dict) -> dict[str, str]:
    """Each registered company the regulator's judgements record as merged into, or made part of, another, by its
    exact registered name: the code of the landlord it is now part of (docs/DECISIONS.md, 40). Only names that are
    exactly one landlord's registered name count, so nothing is matched by guesswork; a line is read once."""
    exact: dict[str, set[str]] = defaultdict(set)
    for lid, r in reg.items():
        exact[re.sub(r"\s+", " ", r["legal_name"]).strip().casefold()].add(lid)

    def one(name: str) -> str:
        ids = exact.get(re.sub(r"\s+", " ", name).strip().casefold(), set())
        return next(iter(ids)) if len(ids) == 1 else ""

    out: dict[str, str] = {}
    for text in sorted({g.get("name_change") or "" for g in grades} - {""}):
        for pattern in _JOINED:
            for m in pattern.finditer(text):
                to = one(m["b"])
                before = m["a"] + (", " + m["c"] if m.groupdict().get("c") else "")
                for name in re.split(r",\s*|\s+and\s+", before):
                    lid = one(name)
                    if lid and to and lid != to:
                        out.setdefault(lid, to)
    return out


def filed_as(name: str) -> str:
    """The words a name is filed under in an A to Z: without a leading "The", or "Royal Borough of", so the Royal
    Borough of Greenwich is under G with the other London boroughs (docs/DECISIONS.md, 31)."""
    return re.sub(r"^(the|royal borough of) ", "", name.lower())


def by_letter(items: list, name) -> dict[str, list]:
    """Items under the first letter of their name (``name(item)``), leaving out a leading "The" or "Royal Borough
    of", in A to Z order (apostrophes ignored, so "King’s Lynn" comes before "Kingston")."""
    out: dict[str, list] = {}
    for x in sorted(items, key=lambda x: re.sub(r"['’]", "", filed_as(name(x)))):
        letter = filed_as(name(x))[:1].upper()
        out.setdefault(letter if letter.isalpha() else "#", []).append(x)
    return out


def letter_id(letter: str) -> str:
    return "letter-" + ("0" if letter == "#" else letter.lower())


def letters_nav(letters, label: str) -> str:
    """Links to each letter's list, A to Z, at the top of a long list."""
    items = "".join(f'<li><a href="#{letter_id(x)}">{esc(x)}</a></li>' for x in letters)
    return f'<nav class="letters" aria-label="{esc(label)}"><ul class="contents">{items}</ul></nav>'


def type_filter(profiles: list[dict], w: dict) -> str:
    """The home page's filter of all landlords by type, hidden until filter.js shows it (docs/DECISIONS.md, 28): a
    choice for each type the list has, and a status line that says how many are shown."""
    s = w["search"]
    present = {p.get("type") for p in profiles}
    choices = [("", s["filter_all"])] + [(k, v) for k, v in s["filter_types"].items() if k in present]
    if len(choices) < 3:
        return ""
    radios = "".join(f'<label class="wts-choice"><input type="radio" name="type" value="{esc(k)}"'
                     f'{" checked" if not k else ""}> {esc(label)}</label>' for k, label in choices)
    return (f'<form class="filter wts-noprint" hidden data-status="type-status" data-shown="{esc(s["filter_shown"])}" data-none="">'
            f'<fieldset><legend class="wts-label">{esc(s["filter_legend"])}</legend>'
            f'<div class="filter-choices">{radios}</div></fieldset></form>'
            '<p id="type-status" class="wts-hint filter-status" role="status" aria-live="polite"></p>')


def examples_html(profiles: list[dict], s: dict) -> str:
    """A line of links to a few well-known landlords, above the list of all landlords, so a visitor with no advert to
    hand can see a landlord's page in one click ([search] example_landlords). Plain links: it needs no script."""
    slugs = {p["slug"] for p in profiles}
    links = [f'<a href="landlords/{esc(slug)}/">{esc(label)}</a>' for label, slug in s["example_landlords"]
             if slug in slugs]
    return f'<p class="examples">{esc(s["examples"])} {", ".join(links)}</p>' if links else ""


def live_html(snap: dict | None, s: dict) -> str:
    """Beside the search box, the family kit's strip for what is newest (wts-live): the newest year of the tenants'
    survey and of the Ombudsman's figures in these pages, and the day they were made, from what the build read
    (``status.snapshot``), with a link to the Status page. Static: it says what was true when the pages were made, and
    nothing in it moves. None if the build knows nothing of its sources."""
    from landlords.site import year

    if not snap:
        return ""
    found = snap.get("sources", {})
    items = "".join(f'<li><span class="wts-live__meta">{esc(name)}</span><span>{fill(text, period=year(found[key]["period"]))}</span></li>'
                    for key, name, text in s["live_items"] if found.get(key, {}).get("period"))
    made = nice_date(snap["built"][:10]) if snap.get("built") else ""
    if not items and not made:
        return ""
    return ('<aside class="wts-live" aria-labelledby="live-label">'
            f'<h2 class="wts-live__label" id="live-label">{esc(s["live_label"])}</h2>'
            + (f'<ul class="wts-live__list">{items}</ul>' if items else "")
            + (f'<p class="wts-live__meta">{fill(s["live_made"], date=made)}</p>' if made else "")
            + f'<p class="wts-live__more"><a href="status/">{esc(s["live_more"])}</a></p></aside>')


def index_html(profiles: list[dict], w: dict, snap: dict | None = None) -> str:
    """The home page: the search box with a few landlords to try under it, and beside it how new the figures are
    (``live_html``; ``snap`` is what the build read, ``status.snapshot``); a panel on finding landlords by council
    area; then every landlord, A to Z."""
    s = w["search"]
    letters = by_letter(profiles, lambda p: p["name"])
    # topics typed in place of a name, each with the headings of the sections of Your rights it names (docs/DECISIONS.md,
    # 40)
    rights = {r["id"]: r["heading"] for r in load_toml("rights.toml").get("section", [])}
    topics = [{"words": t["words"], "text": t["text"], "rights": [[i, rights[i]] for i in t["rights"]]}
              for t in w.get("search_topics", {}).get("topic", [])]
    text = json.dumps({"areas": s["areas_link"], "topics": topics,
                       **{k: s[k] for k in ("none", "noted", "small", "unlisted", "unlisted_areas", "part", "group", "now",
                                            "found_one", "found", "found_none", "found_small", "found_unlisted",
                                            "found_topic", "found_suggest", "found_similar", "suggest", "suggest_or",
                                            "similar", "topic_rights", "topic_and", "topic_name",
                                            "postcode", "postcode_areas", "postcode_finder", "finder_url", "clear")}})
    parts = [f'<h1 class="wts-display">{esc(s["heading"])}</h1><p class="wts-lede">{esc(s["intro"])}</p>',
             '<div class="wts-ask-live lead"><div class="lead-main">'
             f'<form id="search" role="search" data-root=""><label class="wts-label" for="q">{esc(s["label"])}</label>'
             f'<p class="wts-hint" id="q-hint">{esc(s["hint"])} {esc(s["personal"])}</p><input class="wts-field" id="q" name="q" type="search" '
             f'autocomplete="off" placeholder="{esc(s["placeholder"])}" aria-describedby="q-hint"></form>'
             '<ul id="results" class="results"></ul>'
             # the number found, for screen readers, rather than the list, which changes with every letter typed
             '<p id="results-status" class="wts-visually-hidden" role="status" aria-live="polite"></p>'
             f'<script type="application/json" id="search-text">{text}</script>'
             f'<noscript><p>{esc(s["noscript"])}</p></noscript>{examples_html(profiles, s)}</div>'
             f'{live_html(snap, s)}</div>',
             f'<div class="wts-panel areas-panel"><p class="areas-panel__link"><a href="areas/">{esc(s["areas_link"])}</a></p>'
             f'<p>{esc(s["areas_note"])}</p><p>{esc(w["card"]["refusal"])}</p></div>',
             f"<h2>{esc(s['all'])}</h2><p>{fill(s['count'], count=len(profiles))}</p>",
             type_filter(profiles, w), letters_nav(letters, s["letters"]) if letters else ""]
    for letter, ps in letters.items():
        # each landlord's type, for the filter (filter.js)
        items = "".join(f'<li data-type="{esc(p.get("type", ""))}"><a href="landlords/{esc(p["slug"])}/">{esc(p["name"])}</a></li>'
                        for p in ps)
        parts.append(f'<h3 id="{letter_id(letter)}">{esc(letter)}</h3><ul class="az">{items}</ul>')
    # the site itself and its publisher, for search engines, are the kit's block on every page (publisher.html)
    return page(w["site"]["home_title"], "".join(parts), w, depth=0, scripts=("search.js", "filter.js"), here="",
                path="", description=w["site"]["tagline"])


# Council areas


def area_rows(settings: Settings, profiles: list[dict]) -> dict[str, dict]:
    from landlords.load.common import read_table

    by_id = {p["id"]: p for p in profiles}
    areas: dict[str, dict] = {}
    # each landlord's rented homes in all of England's areas, from the same stock figures, for the share in each area
    # (docs/DECISIONS.md, 40)
    totals: dict[str, float] = defaultdict(float)
    for a in read_table(settings, "landlord_area"):
        if a["gss"].startswith("E") and a["rented_homes"]:
            totals[a["profile_id"]] += a["rented_homes"]
    for a in read_table(settings, "landlord_area"):
        if not a["gss"].startswith("E") or a["profile_id"] not in by_id or not a["rented_homes"]:
            continue
        # shown tidied (docs/DECISIONS.md, 28); its address is made from the name as published, so it never changes
        area = areas.setdefault(a["gss"], {"gss": a["gss"], "name": tidy_name(a["area_name"]),
                                           "published": a["area_name"], "landlords": [], "sources": set()})
        area["landlords"].append((by_id[a["profile_id"]], a["rented_homes"], a["basis"]))
        area["sources"].update(a["source_files"].split(","))
    slugs: dict[str, int] = defaultdict(int)
    for a in sorted(areas.values(), key=lambda a: a["published"]):
        base = slugify(a["published"])
        slugs[base] += 1
        a["slug"] = base if slugs[base] == 1 else f"{base}-{a['gss'].lower()}"
        a["landlords"].sort(key=lambda x: -x[1])
        a["council_url"] = council_url(settings, a["gss"])
        a["council_name"] = councils_covered(settings).get(a["gss"], "")
        a["totals"] = {p["id"]: totals[p["id"]] for p, _, _ in a["landlords"]}
    return areas


def share(homes: float, total: float) -> str:
    """The share of a landlord's homes in England that are in one area, as a whole percentage ("under 1%" for a few)."""
    if not total:
        return "–"
    value = 100 * homes / total
    return "under 1%" if value < 0.5 else f"{value:.0f}%"


def area_title(name: str, council: bool, w: dict) -> str:
    """An area's page title: "title_council" when a council we cover owns homes there ([area] in wording.toml)."""
    return titled(w["area"]["title_council" if council else "title"].format(area=name), w)


def area_description(name: str, landlords: list[tuple[str, str]], w: dict) -> str:
    """An area's page in search results: how many landlords we cover own rented homes there, and which owns the most
    (``landlords``: each one's name and homes there, as the table shows them, most first)."""
    t = w["area"]
    if not landlords:
        return t["description_none"].format(area=name)
    top, homes = landlords[0]
    if len(landlords) == 1:
        return first_fit(t["description_one"].format(area=name, top=top, homes=homes), t["description_more_one"])
    return first_fit(t["description"].format(count=len(landlords), area=name, top=top, homes=homes),
                     t["description_more"])


def area_html(a: dict, w: dict, sources: dict) -> str:
    from landlords.site import Sources

    t = w["area"]
    src = Sources([{"sha": s, **sources.get(s, {})} for s in sorted(a["sources"])])
    dash = False

    def row(p: dict, homes: float, basis: str) -> str:
        nonlocal dash
        g = p["grade"].get("grade") or "–"
        b = p["bands"].get("headline", {}) if p["bands"] else {}
        band = band_name(b.get("band")) or "–"
        dash = dash or "–" in (g, band)
        return (f'<tr role="row" data-name="{esc(p["name"])}" data-homes="{homes:.0f}"><td role="cell">'
                f'<a href="../../landlords/{esc(p["slug"])}/">{esc(p["name"])}</a>'
                f'{" *" if basis == "council total" else ""}</td>'
                f'<td role="cell" class="n" data-label="{esc(t["homes"])}">{homes:,.0f}</td>'
                f'<td role="cell" class="n" data-label="{esc(t["share"])}">{share(homes, a.get("totals", {}).get(p.get("id"), 0))}</td>'
                f'<td role="cell" data-label="{esc(t["grade"])}">{esc(g)}</td>'
                f'<td role="cell" data-label="{esc(t["overall"])}">{esc(band)}</td></tr>')

    heads = [t["landlord"], t["homes"], t["share"], t["grade"], t["overall"]]
    # Landlords with only a few homes here are in a second table, closed until opened, under the main one (where there
    # is a main one): they are listed, but don't fill the page
    few = [x for x in a["landlords"] if x[1] < t["few_under"]]
    many = [x for x in a["landlords"] if x[1] >= t["few_under"]]
    if not many:
        many, few = few, []
    rows = [row(*x) for x in many]
    # Sorting by homes or by name, shown only by sort.js (docs/DECISIONS.md, 38): never by grade or satisfaction (2)
    radios = "".join(f'<label class="wts-choice"><input type="radio" name="sort" value="{k}"{" checked" if k == "homes" else ""}>'
                     f' {esc(t[f"sort_{k}"])}</label>' for k in ("homes", "name"))
    sort = (f'<form class="sort wts-noprint" hidden><fieldset><legend class="wts-label">{esc(t["sort"])}</legend>'
            f'<div class="filter-choices">{radios}</div></fieldset></form>')
    # On a phone each row is drawn as a block, each figure under its heading (stack_table)
    # what the figures cover: all of each landlord's homes, not this area (docs/DECISIONS.md, 40)
    body = (f"<h1 id=\"area\">{esc(a['name'])}</h1><p>{fill(t['intro'], count=len(a['landlords']))} "
            f"{fill(t['covers'], area=a['name'])}</p>{sort}"
            f'<div class="scroll" tabindex="0" role="region" aria-labelledby="area">'
            + stack_table(heads, rows, numeric=(1, 2)) + "</div>")
    if few:
        summary = fill(t["few_one"] if len(few) == 1 else t["few"], count=len(few), few=t["few_under"], area=a["name"])
        body += (f'<details class="few"><summary id="few">{summary}</summary>'
                 f'<div class="scroll" tabindex="0" role="region" aria-labelledby="few">'
                 + stack_table(heads, [row(*x) for x in few], numeric=(1, 2)) + "</div></details>")
    # where a landlord's page gives fewer homes for all of England than this table gives for the area: two counts
    counts = [fill(t["two_counts"], name=p["name"], page=f'{p["homes"]["homes"]:,.0f}', here=f"{h:,.0f}", area=a["name"])
              for p, h, basis in a["landlords"] if basis != "council total" and p.get("homes") and h > p["homes"]["homes"]]
    body += (f'<p class="hint">{esc(t["notes"])} {esc(t["share_note"])} {esc(t["stock_note"])}</p>'
             + "".join(f'<p class="hint">{c}</p>' for c in counts)
             + (f'<p class="hint">{esc(t["dash"])}</p>' if dash else "")
             + (f'<p class="hint">* {esc(t["council_note"])}</p>' if any(x[2] == "council total" for x in a["landlords"]) else "")
             + f'<p class="wts-note">{esc(w["card"]["refusal"])}</p>' + src.ref(*a["sources"])
            + f'<p><a href="../../named/">{esc(w["corrections"]["named_link"])}</a></p>'
            # statements from landlords about this page, in their own words (src/landlords/statements.py)
            + slot("page")
            + sister_link(a.get("council_url", ""), fill(t["council_link"], council=a.get("council_name", "")))
            + src.html(w))
    council = any(p.get("type") == "council" for p, _, _ in a["landlords"])
    return page(area_title(a["name"], council, w), body, w, depth=2, here="areas/", path=f"areas/{a['slug']}/",
                scripts=("sort.js",),
                description=area_description(a["name"], [(p["name"], f"{h:,.0f}") for p, h, _ in a["landlords"]], w),
                data=[breadcrumbs((w["site"]["name"], ""), (t["heading"], "areas/"), (a["name"], f"areas/{a['slug']}/"))])


def areas_index_html(areas: dict[str, dict], w: dict) -> str:
    """Every council area, under its first letter, with links to each letter at the top."""
    t = w["area"]
    letters = by_letter(list(areas.values()), lambda a: a["name"])
    # the filter by name, hidden until filter.js shows it (docs/DECISIONS.md, 28)
    search = (f'<form class="filter wts-noprint" hidden data-status="area-status" data-shown="{esc(t["filter_shown"])}" '
              f'data-none="{esc(t["filter_none"])}"><label class="wts-label" for="area-q">{esc(t["filter_label"])}</label>'
              f'<p class="wts-hint" id="area-q-hint">{esc(t["filter_hint"])}</p><input class="wts-field" id="area-q" '
              'type="search" autocomplete="off" aria-describedby="area-q-hint"></form>'
              '<p id="area-status" class="wts-hint filter-status" role="status" aria-live="polite"></p>')
    body = [f"<h1>{esc(t['heading'])}</h1><p class=\"prose\">{esc(t['index_intro'])}</p>",
            search if letters else "", letters_nav(letters, t["letters"]) if letters else ""]
    for letter, xs in letters.items():
        items = "".join(f'<li><a href="{esc(a["slug"])}/">{esc(a["name"])}</a> '
                        f'<span class="hint">({len(a["landlords"])})</span></li>' for a in xs)
        body.append(f'<h2 id="{letter_id(letter)}">{esc(letter)}</h2><ul class="az short">{items}</ul>')
    body = "".join(body)
    return page(f"{t['heading']} | {w['site']['name']}", body, w, depth=1, here="areas/", path="areas/",
                description=t["index_intro"], scripts=("filter.js",))


# Compare


def landlord_json(p: dict, w: dict) -> dict:
    b = p["bands"] or {}
    head = b.get("headline", {})
    om = (p["ombudsman"] or {}).get("reports") or []
    om_latest = None
    if om:
        r = om[0]
        om_latest = {"period": year(r["period"]), "findings": f'{r.get("findings_in_jurisdiction", 0):,.0f}',
                     "at_fault": f'{100 * r.get("maladministration_rate", 0):.0f}%'}
    return {
        "name": p["name"], "slug": p["slug"], "type": w["types"].get(p["type"], p["type"]),
        "homes": round(p["homes"]["homes"]) if p["homes"] else None,
        "grade": p["grade"].get("grade"), "grade_date": month(p["grade"]["date"]) if p["grade"].get("date") else "",
        "overall": head.get("value"), "overall_band": head.get("band"),
        "pillars": [{"label": x["label"], "band": x["band"]} for x in b.get("pillars", [])],
        "peer_group": (b.get("peer") or {}).get("peer_group_label", ""), "period": b.get("period", ""),
        "ombudsman": om_latest, "safety": p["safety"]["all_done"] if p["safety"] else None,
    }


def compare_html(w: dict) -> str:
    t = w["compare"]
    text = {**{k: t[k] for k in ("measure", "type", "homes", "grade", "overall", "peer", "ombudsman", "safety", "remove", "empty",
                                  "not_graded", "no_report", "at_fault", "findings", "all_done", "not_all_done",
                                  "caveat", "none", "caption")},
            "bands": rules()["scoring"]["bands"]}
    body = (f"<h1 id=\"compare-heading\">{esc(t['heading'])}</h1><p>{esc(t['intro'])}</p>"
            f'<div id="compare" data-root="../"><label class="wts-label wts-noprint" for="add">{esc(t["add"])}</label>'
            f'<input class="wts-field wts-noprint" id="add" type="search" autocomplete="off">'
            f'<ul id="suggest" class="results wts-noprint"></ul>'
            f'<ul id="picks" class="results" aria-live="polite"></ul><div id="table"></div></div>'
            f'<script type="application/json" id="compare-text">{json.dumps(text)}</script>'
            f'<noscript><p>{esc(t["noscript"])}</p></noscript><p class="wts-note">{esc(w["card"]["refusal"])}</p>')
    return page(f"{t['heading']} | {w['site']['name']}", body, w, depth=1, scripts=("search.js", "compare.js"), path="compare/",
                here="compare/", description=t["intro"])


# Data downloads


def whole(v):
    """A whole number written as one ("210", not "210.0"), in the downloads, and any other number without the noise of
    the binary fractions it was read into ("53209.93", not "53209.93000000001"; docs/DECISIONS.md, 38)."""
    if not isinstance(v, float) or v != v:
        return v
    v = float(f"{v:.12g}")
    return int(v) if v.is_integer() else v


def _csv(rows: list[dict], fields: list[str]) -> str:
    rows = [{k: whole(v) for k, v in r.items()} for r in rows]
    buf = io.StringIO()
    wr = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
    wr.writeheader()
    wr.writerows(rows)
    return buf.getvalue()


def downloads(settings: Settings, profiles: list[dict], out: Path, w: dict) -> list[tuple[str, str, int]]:
    """CSV files, each row carrying its source file's address and licence so the attribution travels with it."""
    from landlords.load.common import read_table

    sources = json.loads((settings.staging_dir / "sources.json").read_text())
    ids = {p["id"]: p for p in profiles}

    def attr(sha: str) -> dict:
        s = sources.get(sha, {})
        return {"source_publisher": s.get("publisher", ""), "source_title": file_title(s.get("title", "")),
                "source_url": s.get("url", ""), "licence": s.get("licence", "")}

    files = []
    rows = [{"landlord_id": p["id"], "name": p["name"], "legal_name": p["legal_name"], "type": p["type"],
             # a council's area code (GSS), as Where Councils Stand and the ONS use it; empty for other landlords
             "gss": p.get("gss", "") if p["type"] == "council" else "", "status": p["status"], "page": f"landlords/{p['slug']}/", "consumer_grade": p["grade"].get("grade") or "",
             "grade_date": p["grade"].get("date") or "", "grade_of": p["grade"].get("by") or "",
             **attr(p["grade"].get("source", ""))} for p in profiles]
    files.append(("landlords.csv", _csv(rows, list(rows[0])), len(rows)))

    sc = [s for s in read_table(settings, "scores") if s["landlord_id"] in ids and s["kind"] != "measure"]
    pg = {(p["landlord_id"], p["period"]): p for p in read_table(settings, "peer_groups")}
    bands = rules()["scoring"]["bands"]
    rows = [{"landlord_id": s["landlord_id"], "period": s["period"], "item": s["item"], "kind": s["kind"],
             "band": bands[s["band"] - 1] if s["band"] else "", "percentile": round(s["percentile"], 1) if s["percentile"] is not None else "",
             "peer_group": pg.get((s["landlord_id"], s["period"]), {}).get("peer_group_label", ""),
             "made_by": "Where Landlords Stand, from the regulator's published figures (method/)"} for s in sc]
    files.append(("bands.csv", _csv(rows, list(rows[0])), len(rows)))

    rows = [{"landlord_id": t["landlord_id"], "name_published": t["name_published"], "period": t["period"],
             "stock_type": t["stock_type"], "measure": t["measure"], "method": t["method"], "value": t["value"],
             "status": t["status"], "numerator": t["numerator"], "denominator": t["denominator"],
             **attr(t["source_file"])} for t in read_table(settings, "tsm") if t["landlord_id"] in ids]
    files.append(("tenant-satisfaction-measures.csv", _csv(rows, list(rows[0])), len(rows)))

    # each survey's size as the landlord published it: the tenants it covers, how many answered and its margin of error
    rows = [{"landlord_id": t["landlord_id"], "period": t["period"], "stock_type": t["stock_type"],
             "tenants": t["population"], "responses": t["sample"], "margin_of_error": t["margin_of_error"],
             "census_or_sample": t["census_or_sample"], "main_method": t["predominant_method"],
             **attr(t["source_file"])} for t in read_table(settings, "tsm_survey") if t["landlord_id"] in ids]
    files.append(("tenant-surveys.csv", _csv(rows, list(rows[0])), len(rows)))

    owners = {o["landlord_id"]: o["profile_id"] for o in read_table(settings, "owners")}
    rows = [{"landlord_id": o["landlord_id"], "profile_id": owners.get(o["landlord_id"], ""),
             "name_published": o["name_published"], "period": o["period"], "measure": o["measure"],
             "value": o["value"], **attr(o["source_file"])} for o in read_table(settings, "ombudsman")]
    files.append(("ombudsman.csv", _csv(rows, list(rows[0])), len(rows)))

    rows = [{"landlord_id": g["landlord_id"], "name_published": g["name_published"], "table": g["table"],
             "standard": g["standard"], "grade": g["grade"], "grade_date": g["grade_date"] or "",
             "publication_type": g["publication_type"], "publication_date": g["publication_date"] or "",
             **attr(g["source_file"])} for g in read_table(settings, "grades") if g["landlord_id"] in ids]
    files.append(("regulatory-judgements.csv", _csv(rows, list(rows[0])), len(rows)))

    rows = [{"landlord_id": a["profile_id"], "gss": a["gss"], "area_name": a["area_name"], "period": a["period"],
             "rented_homes": a["rented_homes"], "shared_ownership_homes": a["shared_ownership_homes"],
             "companies": a["companies"], "basis": a["basis"],
             "made_by": "Where Landlords Stand: the sum of the published figures for each company"}
            for a in read_table(settings, "landlord_area") if a["profile_id"] in ids]
    files.append(("homes-by-area.csv", _csv(rows, list(rows[0])), len(rows)))

    folder = out / "data"
    folder.mkdir(exist_ok=True)
    for name, text, _ in files:
        (folder / name).write_text(text)
    return [(n, t, c) for n, t, c in files]


# The licence of each download, as the data page and the small print state them: the regulator's figures under the
# Open Government Licence v3.0, and our own work (the bands, homes by area) under CC BY 4.0. The Ombudsman's terms
# for reuse are still being confirmed, so its file states none. The Dataset as a whole names the small print's
# "Reusing our work" (#reuse), which sets out each part's licence: there is no one licence for every file, and Search Console asks for one for the
# whole (20 November 2026).
OGL = "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
CC_BY = "https://creativecommons.org/licenses/by/4.0/"
LICENCES = {"landlords.csv": OGL, "bands.csv": CC_BY, "tenant-satisfaction-measures.csv": OGL, "tenant-surveys.csv": OGL,
            "regulatory-judgements.csv": OGL, "homes-by-area.csv": CC_BY}


def dataset(files: list[tuple[str, str, int]], w: dict) -> dict:
    """The data page's downloads as a schema.org Dataset, each file a DataDownload with its licence (LICENCES)."""
    t = w["downloads"]
    url = site_url()
    return {"@type": "Dataset", "name": t["dataset_name"], "description": t["description"], "url": f"{url}/data/",
            "inLanguage": "en-GB", "isAccessibleForFree": True, "spatialCoverage": "England",
            "license": f"{url}/small-print/#reuse",
            "creator": {"@type": "Organization", "name": w["site"]["name"], "url": f"{url}/"}, "publisher": charity(),
            "distribution": [{"@type": "DataDownload", "name": n, "description": t["files"].get(n, ""),
                              "contentUrl": f"{url}/data/{n}", "encodingFormat": "text/csv",
                              **({"license": LICENCES[n]} if n in LICENCES else {})} for n, _, _ in files]}


def columns_html(files: list[tuple[str, str, int]], w: dict) -> str:
    """Each file's columns, what each holds and its unit, from [downloads.columns] (docs/DECISIONS.md, 38). Every
    column of every file has its words (tests/test_site.py)."""
    t = w["downloads"]
    out = [f'<h2 id="columns">{esc(t["columns_heading"])}</h2><p>{esc(t["columns_intro"])}</p>']
    for name, text, _ in files:
        cols = text.split("\n", 1)[0].split(",")
        words = t["columns"]
        rows = "".join(f'<tr><th scope="row"><code>{esc(c)}</code></th><td>{esc(words.get(f"{name}:{c}", words.get(c, ["", ""]))[0])}</td>'
                       f'<td>{esc(words.get(f"{name}:{c}", words.get(c, ["", ""]))[1])}</td></tr>' for c in cols)
        fid = "columns-" + name.removesuffix(".csv")
        out.append(f'<h3 id="{fid}">{esc(name)}</h3><div class="scroll" tabindex="0" role="region" aria-labelledby="{fid}">'
                   f'<table><caption class="wts-visually-hidden">{fill(t["columns_caption"], file=name)}</caption>'
                   f'<thead><tr><th scope="col">{esc(t["column"])}</th><th scope="col">{esc(t["meaning"])}</th>'
                   f'<th scope="col">{esc(t["unit"])}</th></tr></thead><tbody>{rows}</tbody></table></div>')
    return "".join(out)


def downloads_html(files: list[tuple[str, str, int]], w: dict) -> str:
    t = w["downloads"]
    items = "".join(f'<li><a href="{esc(n)}" data-wts-conversion="download">{esc(n)}</a> <span class="hint">({c:,} rows, '
                    f'{file_size(len(text.encode()))})</span>: {esc(t["files"].get(n, ""))}</li>'
                    for n, text, c in files)
    body = (f"<h1>{esc(t['heading'])}</h1><p>{esc(t['intro'])}</p><ul class=\"list\">{items}</ul>"
            f"<h2>{esc(t['attribution_heading'])}</h2>" + "".join(f"<p>{esc(x)}</p>" for x in t["attribution"])
            + columns_html(files, w))
    return page(f"{t['heading']} | {w['site']['name']}", body, w, depth=1, path="data/", description=t["intro"],
                data=[dataset(files, w)])


# Corrections, "If you're named" and privacy


def field_group(fid: str, label: str, control: str, hint: str = "") -> str:
    """One field of a form, as the family kit sets it out: its name, then a line of help (``{fid}-hint``, which the
    field names in aria-describedby), then the field itself."""
    help_ = f'<p class="wts-hint" id="{fid}-hint">{esc(hint)}</p>' if hint else ""
    return f'<div class="field"><label class="wts-label" for="{fid}">{esc(label)}</label>{help_}{control}</div>'


def corrections_html(w: dict, fixed: list[dict] | tuple = ()) -> str:
    """The corrections page: the response times, a link to "If you're named", and the report form, whose options are the
    impartiality policy's routes (7.1) by the family glossary's names. ?kind= and ?page= in a link to it choose an
    option and fill in the page, when the page is served by the site's API (api.prefill). ``fixed`` is the public
    notes on closed reports, for the list of what has been put right (src/landlords/corrections.py)."""
    t = w["corrections"]
    named = fill_html(t["named"], named=f'<a href="../named/">{esc(t["named_link"])}</a>')
    statement = fill_html(t["statement"], form=f'<a href="../named/#send">{esc(t["statement_form"])}</a>')
    kinds = "".join(
        f'<div class="choice"><label class="wts-choice"><input type="radio" id="kind-{v}" aria-describedby="kind-{v}-hint" '
        f'name="kind" value="{v}"{" checked" if i == 0 else ""}> {esc(label)}</label>'
        f'<p class="wts-hint" id="kind-{v}-hint">{esc(hint)}</p></div>' for i, (v, label, hint) in enumerate(t["kinds"]))
    body = (f"<h1>{esc(t['heading'])}</h1>" + "".join(f"<p>{esc(x)}</p>" for x in t["intro"]) +
            f'<p class="wts-note">{esc(t["times"])} {esc(t["times_note"])}</p>'
            f'<p>{named}</p>'
            f'<form id="report" class="wts-reading" method="post" action="../api/corrections">'
            f'<p>{esc(t["form_intro"])}</p><fieldset>'
            f'<legend class="wts-label">{esc(t["kind"])}</legend>{kinds}</fieldset><p class="hint">{statement}</p>'
            + field_group("page", t["page"], '<input class="wts-field" id="page" name="page" value="" type="text" '
                          'maxlength="300" autocomplete="off" aria-describedby="page-hint">', t["page_hint"])
            + field_group("message", t["message"], '<textarea class="wts-field" id="message" name="message" rows="6" '
                          'maxlength="4000" required></textarea>')
            + field_group("email", t["email"], '<input class="wts-field" id="email" name="email" type="email" '
                          'maxlength="200" autocomplete="email" aria-describedby="email-hint">', t["email_hint"])
            +
            # the hidden field ("Leave this empty") is for robots, as on the statement form: a report with it filled
            # in is thanked and dropped (src/landlords/api.py)
            f'<div class="hp" aria-hidden="true"><label for="website">{esc(t["honeypot"])}</label>'
            f'<input id="website" name="website" type="text" tabindex="-1" autocomplete="off"></div>'
            f'<p><button class="wts-button" type="submit">{esc(t["send"])}</button></p></form>')
    # The form posts to the site's small API (src/landlords/api.py), which serves every page, so it always works for
    # readers. Opened as plain files, without `landlords serve`, it can't send (docs/OPERATIONS.md).
    # Then the list of what has been put right: the rows kept by hand and the public notes on closed reports
    from landlords import corrections

    body += corrections.log_html(fixed, w)
    return page(f"{t['heading']} | {w['site']['name']}", body, w, depth=1, path="corrections/",
                description=t["description"])


def statement_form(w: dict) -> str:
    """The form for a statement in a landlord's own words (src/landlords/statements.py), on the "If you're named"
    page. It works without JavaScript: it posts to the site's API, then goes to a thank-you page. The browser checks
    what it can (required fields, an email address, a web address); the API checks the rest, such as the 150 words.
    The hidden field ("Leave this empty") is for robots: a statement with it filled in is thanked and dropped."""
    from landlords.replies import PARTS, RULES

    # the form's own limits are the rules' (src/landlords/replies.py), so the browser stops where the site would
    limits = {"name": RULES.name_max, "role": RULES.role_max, "page": RULES.page_max, "text": RULES.max_chars,
              "link": RULES.link_max, "email": RULES.email_max}
    t = w["statement"]
    parts = {"grade": w["grade"]["heading"], "bands": w["bands"]["heading"], "ombudsman": w["ombudsman"]["heading"],
             "safety": w["safety"]["heading"]}
    options = f'<option value="">{esc(t["part_whole"])}</option>' + "".join(
        f'<option value="{p}">{esc(parts[p])}</option>' for p in PARTS)

    def field(name: str, label: str, attrs: str, hint: str = "", fid: str = "") -> str:
        fid = fid or f"st-{name}"
        described = f' aria-describedby="{fid}-hint"' if hint else ""
        return field_group(fid, label, f'<input class="wts-field" id="{fid}" name="{name}"{attrs}{described}>', hint)

    return (f'<h3 id="send">{esc(t["form_heading"])}</h3>'
            f'<form id="statement" class="wts-reading" method="post" action="../api/statements">'
            + field("name", t["name"], f' type="text" maxlength="{limits["name"]}" autocomplete="name" required')
            + field("role", t["role"], f' type="text" maxlength="{limits["role"]}" autocomplete="organization-title" '
                    'required', t["role_hint"])
            # id="page" with an empty value, as on the report form, so ?page= can fill it in (api.prefill)
            + field("page", t["page"], f' value="" type="text" inputmode="url" maxlength="{limits["page"]}" '
                    'autocomplete="off" required', t["page_hint"], fid="page")
            + field_group("st-part", t["part"], f'<select class="wts-field" id="st-part" name="part">{options}</select>')
            + field_group("st-text", t["text"], f'<textarea class="wts-field" id="st-text" name="text" rows="8" '
                          f'maxlength="{limits["text"]}" required aria-describedby="st-text-hint"></textarea>',
                          t["text_hint"])
            + field("link", t["link"], f' type="url" maxlength="{limits["link"]}" autocomplete="url"', t["link_hint"])
            + field("email", t["email"], f' type="email" maxlength="{limits["email"]}" autocomplete="email" required',
                    t["email_hint"])
            + f'<div class="hp" aria-hidden="true"><label for="st-website">{esc(t["honeypot"])}</label>'
              f'<input id="st-website" name="website" type="text" tabindex="-1" autocomplete="off"></div>'
            + f'<p><button class="wts-button" type="submit">{esc(t["send"])}</button></p>'
              f'<p class="hint">{esc(t["after"])}</p></form>')


def named_html(settings: Settings, w: dict) -> str:
    """"If you're named" (config/pages.toml, [named]): for landlords this site names, and people acting for them. The
    impartiality policy's three routes (7.1), each with a way to start it, what is covered on this site, what a
    statement can say and how it is shown (7.2), how identity is checked, the response times (7.3), and who decides and
    how to appeal (7.4). Its address, named/, is the one the charity's own page links to."""
    from landlords.statements import render

    t = load_toml("pages.toml")["named"]
    example = render({"id": "example", "name": t["example"]["name"], "dated": t["example"]["date"],
                      "role": t["example"]["role"], "text": t["example"]["text"], "link": ""}, w, 4)

    def para(x: str | list) -> str:
        if isinstance(x, list):
            return '<ul class="list">' + "".join(f"<li>{rich(_fill_site(i, settings, w), '../')}</li>" for i in x) + "</ul>"
        if x == "@example":
            return example
        if x == "@form":
            return statement_form(w)
        return f"<p>{rich(_fill_site(x, settings, w), '../')}</p>"

    parts = [f"<h1>{esc(t['heading'])}</h1>"] + [para(x) for x in t["intro"]]
    parts.append(f'<p class="wts-note">{esc(w["corrections"]["times"])}</p>')
    contents = "".join(f'<li><a href="#{esc(s["id"])}">{esc(s["heading"])}</a></li>' for s in t["section"])
    parts.append(f'<nav aria-labelledby="contents"><h2 id="contents" class="wts-visually-hidden">{esc(t["contents"])}</h2>'
                 f'<ul class="contents">{contents}</ul></nav>')
    for s in t["section"]:
        parts.append(f'<h2 id="{esc(s["id"])}">{esc(s["heading"])}</h2>')
        parts += [para(x) for x in s.get("text", [])]
        for heading, text, start, href in s.get("routes", []):
            parts.append(f"<h3>{esc(heading)}</h3><p>{rich(_fill_site(text, settings, w), '../')}</p>"
                         f'<p class="go">{rich(f"[{start}]({href})", "../")}</p>')
        for heading, paras in s.get("parts", []):
            parts.append(f"<h3>{esc(heading)}</h3>" + "".join(para(x) for x in paras))
    return page(f"{t['heading']} | {w['site']['name']}", "".join(parts), w, depth=1, path="named/",
                description=t["description"])


def named_thanks_html(w: dict) -> str:
    t = w["statement"]
    return page(f"{t['thanks_heading']} | {w['site']['name']}",
                f"<h1>{esc(t['thanks_heading'])}</h1><p data-wts-conversion=\"report_sent\">{esc(t['thanks'])}</p>"
                f'<p class="wts-note">{esc(w["corrections"]["times"])}</p>'
                f'<p><a href="./">{esc(load_toml("pages.toml")["named"]["heading"])}</a></p>', w, depth=1,
                path="named/thanks.html", noindex=True)


def thanks_html(w: dict) -> str:
    t = w["corrections"]
    return page(f"{t['thanks_heading']} | {w['site']['name']}",
                f"<h1>{esc(t['thanks_heading'])}</h1><p data-wts-conversion=\"report_sent\">{esc(t['thanks'])}</p>"
                f'<p class="wts-note">{esc(t["times"])} {esc(t["times_note"])}</p>', w, depth=1,
                path="corrections/thanks.html", noindex=True)


def privacy_sections(t: dict, blocks: dict) -> list[list]:
    """A notice's sections, with the family kit's shared blocks where config/wording.toml names them (kit 2.9.0;
    docs/DECISIONS.md, 35). ``{ kit = "rights" }`` in place of a section is the kit's block of that name, its heading
    (with its id, where it has one) and its paragraphs; in a section's list of paragraphs, ``{ kit = "cloudflare" }``
    is the kit's paragraphs there, in a section of the site's own. The site's own sections come back as they are.
    Every block of ``blocks`` (the kit's set for this version of the notice) must be named exactly once: the build
    refuses a notice that leaves one out, names one twice or names one the kit doesn't have."""
    used: list[str] = []

    def block(marker: dict, headed: bool) -> dict:
        found = blocks.get(marker.get("kit")) if set(marker) == {"kit"} else None
        if found is None:
            raise RuntimeError(f"config/wording.toml names {marker}, which is no block of config/privacy/privacy.json:"
                               f" {', '.join(blocks)}")
        if ("heading" in found) is not headed:
            raise RuntimeError(f"config/wording.toml: the kit's {marker['kit']} block "
                               + ("has no heading, so it goes in a section's paragraphs" if headed else
                                  "has a heading, so it stands in place of a section"))
        used.append(marker["kit"])
        return found

    sections = []
    for sec in t["sections"]:
        if isinstance(sec, dict):
            found = block(sec, headed=True)
            sections.append([found["heading"], list(found["paragraphs"]), *([found["id"]] if "id" in found else [])])
        elif isinstance(sec[1], list) and any(isinstance(x, dict) for x in sec[1]):
            paras = [p for x in sec[1] for p in (block(x, headed=False)["paragraphs"] if isinstance(x, dict) else [x])]
            sections.append([sec[0], paras, *sec[2:]])
        else:
            sections.append(sec)
    if sorted(used) != sorted(blocks):
        raise RuntimeError("config/wording.toml must name each of the kit's blocks for this notice once "
                           f"({', '.join(blocks)}), and names: {', '.join(used) or 'none'}")
    return sections


def privacy_notice(w: dict, measured: bool) -> dict:
    """A privacy notice as it is shown: [privacy] in config/wording.toml, or [privacy_measurement] for the version
    used while measuring, with the kit's shared blocks in their places (``privacy_sections``)."""
    t = w["privacy_measurement"] if measured else w["privacy"]
    return {**t, "sections": privacy_sections(t, load_kit_privacy()["measurement" if measured else "plain"])}


def privacy_html(w: dict) -> str:
    """The privacy page: [privacy] in config/wording.toml, or while measuring (docs/DECISIONS.md, 20) the measurement
    version beside it, [privacy_measurement], whose sections may have an id ("measurement", which the banner and
    the footer link to) and several paragraphs. Both follow the family glossary's skeleton: the heading, the first
    sentence, "Last updated", then the sections, from "Data controller" to "Complaints". The blocks every site of the
    family shares ("Data controller", the paragraph about Cloudflare, "Outside the UK", "Your rights", "Complaints"
    and the section on measurement) are the family kit's, read from config/privacy/privacy.json as the page is
    built (``privacy_notice``; docs/DECISIONS.md, 35); the sections between them are this site's own."""
    from landlords.site import measuring

    t = privacy_notice(w, bool(measuring()))
    if measuring() and re.search(r"NNNNNNN|\(draft\b", repr(t)):
        raise RuntimeError("[ads] measurement is on, but the measurement version of the privacy notice isn't finished:"
                           " it still says NNNNNNN for the charity number (which comes with the family kit: sync a kit"
                           " that has the number into config/privacy/), or `updated` in [privacy_measurement] in"
                           " config/wording.toml still says it is a draft")

    def section(sec: list) -> str:
        heading, text = sec[0], sec[1]
        anchor = f' id="{esc(sec[2])}"' if len(sec) > 2 else ""
        paras = text if isinstance(text, list) else [text]
        return f"<h2{anchor}>{esc(heading)}</h2>" + "".join(f"<p>{rich(x, '../')}</p>" for x in paras)

    body = f"<h1>{esc(t['heading'])}</h1><p>{esc(t['intro'])}</p>"
    if t.get("updated"):
        body += f'<p class="hint">{esc(t["updated"])}</p>'
    body += "".join(section(sec) for sec in t["sections"])
    return page(f"{t['heading']} | {w['site']['name']}", body, w, depth=1, path="privacy/",
                description=t["description"])


# Your rights


def rights_html(w: dict) -> str:
    """The rights page (config/rights.toml). Each section shows its sources and the day it was checked. Its date to be
    checked again is for the owner alone (`landlords check` and the weekly email), never shown: once passed, it would
    make the advice look neglected (docs/DECISIONS.md, 26)."""
    r = load_toml("rights.toml")
    parts = [f"<h1>{esc(r['heading'])}</h1>"] + [f"<p>{esc(x)}</p>" for x in r["intro"]]
    parts.append(f'<p class="wts-note">{esc(w["card"]["refusal"])}</p>')
    for sec in r["section"]:
        # each heading has an id, so other pages can link to it (a landlord's page links to rights/#offers)
        parts.append(f"<h2 id=\"{esc(sec['id'])}\">{esc(sec['heading'])}</h2>")
        for para in sec["text"]:
            parts.append(f"<p>{esc(para)}</p>")
        if sec.get("list"):
            parts.append('<ul class="list">' + "".join(f"<li>{esc(x)}</li>" for x in sec["list"]) + "</ul>")
        if sec.get("note"):
            parts.append(f"<p>{esc(sec['note'])}</p>")
        links = "".join(f'<dd><a href="{esc(u)}">{esc(label)}</a></dd>' for label, u in sec["sources"])
        parts.append(f'<dl class="src"><dt>Sources</dt>{links}<dt>Checked</dt><dd>{esc(nice_date(sec["checked"]))}</dd></dl>')
    parts.append(f'<p class="hint">{esc(r["not_advice"])}</p>')
    return page(f"{r['heading']} | {w['site']['name']}", "".join(parts), w, depth=1, here="rights/",
                path="rights/", description=r["description"])


# About, the small print, "Use it", not found; robots.txt and the sitemap


def _fill_site(text: str, settings: Settings, w: dict, extra: dict | None = None) -> str:
    site = settings.section("site")
    values = {"site": w["site"]["name"], "parent": site.get("parent_name", "Where They Stand"),
              "operator": site.get("operator", ""), "contact": site.get("contact", ""),
              "url": (site.get("url") or "the site's address").removeprefix("https://"), **(extra or {})}
    return text.format(**values)


def _paragraph(x: str | list, settings: Settings, w: dict, extra: dict | None = None) -> str:
    """A paragraph from config/pages.toml, or, if it is a list of sentences, a bulleted list."""
    if isinstance(x, list):
        return '<ul class="list">' + "".join(f"<li>{rich(_fill_site(i, settings, w, extra), '../')}</li>"
                                             for i in x) + "</ul>"
    return f"<p>{rich(_fill_site(x, settings, w, extra), '../')}</p>"


def text_page(settings: Settings, w: dict, key: str, extra: dict | None = None, address: str | None = None) -> str:
    """A page from config/pages.toml, at ``address`` from the site's root (by default its key: "about/"). Each section
    is a heading and its paragraphs; a paragraph that is itself a list of sentences is shown as a bulleted list.
    [Words](address) in a sentence become a link (``site.rich``)."""
    t = load_toml("pages.toml")[key]

    def para(x: str | list) -> str:
        return _paragraph(x, settings, w, extra)

    parts = [f"<h1>{esc(t['heading'])}</h1>"]
    if t.get("short"):
        parts.append(f'<p class="wts-lede">{esc(t["short"])}</p>')
    parts += [para(x) for x in t.get("intro", [])]
    if t.get("updated"):
        parts.append(f'<p class="hint">Last updated {esc(nice_date(t["updated"]))}.</p>')
    for heading, paras in t["sections"]:
        parts.append(f"<h2>{esc(heading)}</h2>")
        parts += [para(x) for x in paras]
    return page(f"{t['heading']} | {w['site']['name']}", "".join(parts), w, depth=1, path=address or f"{key}/",
                description=t.get("description", ""))


def small_print_html(settings: Settings, w: dict) -> str:
    """The small print (config/pages.toml, [small_print]; the family glossary's "The small print"): one plain sentence,
    a list of its parts, then the terms (#terms) and the accessibility statement (#accessibility), each with its
    sections, and the day it was last updated."""
    t = load_toml("pages.toml")["small_print"]
    extra = {"tested": nice_date(t["tested"]) if t.get("tested") else "not yet", "tested_how": t.get("tested_how", "")}
    toc = "".join(f'<li><a href="#{esc(p["id"])}">{esc(p["heading"])}</a></li>' for p in t["part"])
    parts = [f"<h1>{esc(t['heading'])}</h1>", f'<p class="wts-lede">{esc(t["short"])}</p>',
             f'<nav aria-label="{esc(t["contents"])}"><ul class="contents">{toc}</ul></nav>']
    for p in t["part"]:
        parts.append(f'<h2 id="{esc(p["id"])}">{esc(p["heading"])}</h2>')
        parts += [_paragraph(x, settings, w, extra) for x in p.get("text", [])]
        for sec in p["sections"]:
            anchor = f' id="{esc(sec[2])}"' if len(sec) > 2 else ""
            parts.append(f"<h3{anchor}>{esc(sec[0])}</h3>")
            parts += [_paragraph(x, settings, w, extra) for x in sec[1]]
    parts.append(f'<p class="hint">Last updated {esc(nice_date(t["updated"]))}.</p>')
    return page(f"{t['heading']} | {w['site']['name']}", "".join(parts), w, depth=1, path="small-print/",
                description=t["description"])


# The logo files on "Use it", at addresses that don't change, so they can be linked to (those under /press/, before
# 5 December 2026, are sent to them). The mark is the one in the
# masthead (site.MARK), in four files that keep their plain names (src/landlords/static/): mark.svg and mark-dark.svg
# (on the lifted slate), and mark-small.svg and mark-small-dark.svg for 16 to 32 pixels. The icon and link card are
# the family kit's.
PRESS_MARKS = ("mark.svg", "mark-dark.svg", "mark-small.svg", "mark-small-dark.svg")
PRESS_FILES = {"where-landlords-stand-icon.svg": "icon.svg", "where-landlords-stand-icon-512.png": "icon-512.png",
               "where-landlords-stand-card.png": "card.png"}


def use_it(settings: Settings, profiles: list[dict], areas: dict, out: Path, w: dict) -> None:
    """"Use it" (config/pages.toml, [use_it]; the Press page until 5 December 2026), at use-it/: the owner's words on
    using the site, how to cite a landlord's page, facts in brief, and the logo files beside it."""
    import shutil
    from datetime import date

    from landlords.site import FAMILY, STATIC

    folder = out / "use-it"
    folder.mkdir(exist_ok=True)
    for name in PRESS_MARKS:
        shutil.copy(STATIC / name, folder / name)
    for name, kit in PRESS_FILES.items():
        shutil.copy(FAMILY / kit, folder / name)
    example = next((p for p in profiles if p["slug"] == "abri-group"), profiles[0] if profiles else None)
    (folder / "index.html").write_text(text_page(settings, w, "use_it", {
        "profiles": f"{len(profiles):,}", "areas": f"{len(areas):,}", "today": nice_date(date.today()),
        "example_name": example["name"] if example else "",
        "example_url": f"{(settings.section('site').get('url') or '').rstrip('/')}/landlords/{example['slug']}/"
                       if example else ""}, address="use-it/"))


def not_found_html(w: dict) -> str:
    t = load_toml("pages.toml")["not_found"]
    # Served for any missing address, at any depth, so its links start from the site's root.
    links = "".join(f'<li><a href="/{esc(href)}">{esc(label)}</a></li>' for label, href in t["links"])
    body = (f'<h1>{esc(t["heading"])}</h1><p>{esc(t["text"])}</p><ul class="list">{links}</ul>'
            f'<p>{rich(t["report"])}</p>')
    import re

    text = page(f"{t['heading']} | {w['site']['name']}", body, w, depth=0, description=t["text"])
    # every link and file from the site's root (and the privacy page that measure.js links, while measuring)
    text = re.sub(r'(href|src|data-privacy)="(?![a-z]+:|/|#)', r'\1="/', text)
    return text.replace('href="/./"', 'href="/"')


# Where each set of pages records, for its sitemap, a fingerprint of each page's content and the day it last changed
PAGE_DATES = "page-dates.json"
# Pages that change with every build for no reason a reader would care about (the day they were made), so the
# sitemap gives no date for them: the status page, rewritten every week, and "Use it", which gives today's date
UNDATED = {"status/", "use-it/"}


def main_text(html: str) -> str:
    """A page's own content: what is inside its <main> (not the head, the header or the footer, which change for every
    page at once), or the whole page if it has none."""
    import re

    main = re.search(r'<main id="main" class="(?:wts-)?wrap">(.*)</main>', html, re.S)   # wrap: before kit 2.5.0
    return main[1] if main else html


def page_dates(out: Path, previous: dict, today: str) -> dict[str, dict]:
    """Each page's address, a fingerprint of its main content (what is inside <main>: not the header, the footer or
    the head, which change for every page at once) and the day that content last changed: the day recorded by the
    pages it replaces (``previous``, their PAGE_DATES) if it is the same, else ``today``."""
    import hashlib

    out_dates = {}
    for path in sorted(out.rglob("index.html")):
        address = path.relative_to(out).as_posix().removesuffix("index.html")
        digest = hashlib.sha256(main_text(path.read_text()).encode()).hexdigest()[:16]
        was = previous.get(address) or {}
        out_dates[address] = {"hash": digest, "date": was["date"] if was.get("hash") == digest else today}
    return out_dates


def robots_and_sitemap(settings: Settings, out: Path, previous: dict | None = None, today: str | None = None) -> None:
    """Until the site is launched, crawlers are asked to stay away. Once launched, they get a sitemap, with the day
    each page's content last changed (``page_dates``, kept in PAGE_DATES beside the pages for the next build).
    ``previous`` is the PAGE_DATES of the pages these replace, if any."""
    from datetime import UTC, datetime

    from landlords.site import launched

    dates = page_dates(out, previous or {}, today or datetime.now(UTC).date().isoformat())
    (out / PAGE_DATES).write_text(json.dumps(dates, indent=1, sort_keys=True) + "\n")
    site = settings.section("site")
    if not launched():
        (out / "robots.txt").write_text("# Not launched yet: please don't index.\nUser-agent: *\nDisallow: /\n")
        return
    url = (site.get("url") or "").rstrip("/")
    if not url.startswith("https://"):
        raise RuntimeError("[site] launched is true but [site] url is not set (https://…): see docs/DEPLOY.md")
    locs = "".join(f"<url><loc>{url}/{p}</loc>" + ("" if p in UNDATED else f"<lastmod>{d['date']}</lastmod>")
                   + "</url>" for p, d in dates.items())
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                     f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{locs}</urlset>\n')
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /api/\nSitemap: {url}/sitemap.xml\n")


def read_page_dates(folder: Path) -> dict:
    """The PAGE_DATES of a set of pages: {} if it has none (pages built before it was kept) or it can't be read."""
    try:
        dates = json.loads((folder / PAGE_DATES).read_text())
        return dates if isinstance(dates, dict) else {}
    except (OSError, ValueError):
        return {}


def build_extra(settings: Settings, profiles: list[dict], out: Path, w: dict, areas: dict | None = None,
                previous: dict | None = None) -> dict:
    """Write every page except the profiles and the method page (the stylesheet, scripts and fonts are in assets/,
    written by ``site.write_assets``). ``areas`` is ``area_rows``, if already worked out; ``previous``, the
    PAGE_DATES of the pages these replace (``robots_and_sitemap``)."""
    from landlords.load.common import read_table
    from landlords.register import aliases, landlords

    parents, small = search_facts(settings)
    reg = landlords()
    successors = judgement_successors(read_table(settings, "grades"), reg)
    (out / "names.json").write_text(json.dumps(names_json(profiles, reg, aliases(), w, parents, small, successors),
                                               separators=(",", ":")))
    from landlords import status

    snap = status.snapshot(settings)
    (out / "index.html").write_text(index_html(profiles, w, snap))

    sources = json.loads((settings.staging_dir / "sources.json").read_text())
    areas = area_rows(settings, profiles) if areas is None else areas
    for a in areas.values():
        d = out / "areas" / a["slug"]
        d.mkdir(parents=True)
        (d / "index.html").write_text(area_html(a, w, sources))
    (out / "areas" / "index.html").write_text(areas_index_html(areas, w))

    (out / "data" / "landlords").mkdir(parents=True)
    for p in profiles:
        (out / "data" / "landlords" / f"{p['slug']}.json").write_text(
            json.dumps(landlord_json(p, w), separators=(",", ":")))
    (out / "compare").mkdir()
    (out / "compare" / "index.html").write_text(compare_html(w))

    files = downloads(settings, profiles, out, w)
    (out / "data" / "index.html").write_text(downloads_html(files, w))

    from landlords import corrections

    for name, html in (("corrections", corrections_html(w, corrections.from_reports(settings))),
                       ("privacy", privacy_html(w)), ("rights", rights_html(w))):
        (out / name).mkdir(exist_ok=True)
        (out / name / "index.html").write_text(html)
    (out / "corrections" / "thanks.html").write_text(thanks_html(w))
    (out / "named").mkdir(exist_ok=True)
    (out / "named" / "index.html").write_text(named_html(settings, w))
    (out / "named" / "thanks.html").write_text(named_thanks_html(w))
    (out / "about").mkdir(exist_ok=True)
    (out / "about" / "index.html").write_text(text_page(settings, w, "about"))
    (out / "small-print").mkdir(exist_ok=True)
    (out / "small-print" / "index.html").write_text(small_print_html(settings, w))
    use_it(settings, profiles, areas, out, w)
    status.write(settings, out, w, snap)
    (out / "404.html").write_text(not_found_html(w))
    from landlords.site import humans_txt

    (out / "humans.txt").write_text(humans_txt(w))
    robots_and_sitemap(settings, out, previous)
    return {"areas": len(areas), "downloads": len(files)}
