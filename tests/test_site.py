"""The pages' shared parts, without the real data."""

from types import SimpleNamespace

from landlords.profile import source_order


def test_sources_from_the_same_source_and_period_are_numbered_the_same_way_every_time():
    sources = {"b1": {"source": "stock", "period": "2025/26", "title": "Private registered providers data release"},
               "a2": {"source": "stock", "period": "2025/26", "title": "Local authority registered provider data release"},
               "c3": {"source": "grades", "period": "2025/26", "title": "Regulatory judgements"}}
    data = SimpleNamespace(sources=sources)
    for used in ({"b1", "a2", "c3"}, {"c3", "a2", "b1"}, ["a2", "c3", "b1"], ["b1", "c3", "a2"]):
        assert sorted(used, key=lambda s: source_order(data, s)) == ["c3", "a2", "b1"]


def test_the_family_kit_is_copied_in_unedited():
    """src/landlords/family/ is the kit as its sync script wrote it (docs/DESIGN.md): its VERSION file carries a hash
    of every other file, made as the script makes it, so an edit to the copy fails here. To change it, change the kit
    and sync again."""
    import hashlib
    import re

    from landlords.site import FAMILY

    version = (FAMILY / "VERSION").read_text()
    assert "site landlords" in version and "base /family/" in version
    digest = hashlib.sha256()
    for path in sorted(p.relative_to(FAMILY).as_posix() for p in FAMILY.rglob("*") if p.is_file()):
        if path != "VERSION":
            digest.update(path.encode() + b"\0" + (FAMILY / path).read_bytes() + b"\0")
    assert re.search(r"^sha256 ([0-9a-f]{64})$", version, re.M)[1] == digest.hexdigest()


def test_the_kits_privacy_blocks_are_copied_in_unedited():
    """config/privacy/ is the kit's too (kit 2.9.0; docs/DECISIONS.md, 35): the blocks every site's privacy notice
    shares, as the kit's sync script wrote them for this site with --privacy. It is the same kit as the family
    folder's, and its VERSION file carries a hash of every other file, made as the script makes it: over the files in
    the order of their paths, each as its path, a zero byte, its bytes and a zero byte. An edit to the copy fails
    here. To change the words, change the kit and sync again."""
    import hashlib
    import json
    import re

    from landlords.config import CONFIG_DIR
    from landlords.site import FAMILY

    folder = CONFIG_DIR / "privacy"
    version = (folder / "VERSION").read_text()
    kit = re.search(r"^kit (\d+\.\d+\.\d+)$", version, re.M)[1]
    assert f"\nkit {kit}\n" in (FAMILY / "VERSION").read_text()
    assert "\nsite landlords\n" in version and "\nsite landlords\n" in (FAMILY / "VERSION").read_text()
    paths = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
    blocks = ["cloudflare.html", "complaints.html", "controller.html", "outside-uk.html", "rights.html"]
    assert paths == sorted(["VERSION", "privacy.json", *blocks,
                            *(f"measurement/{name}" for name in [*blocks, "measurement.html"])])
    digest = hashlib.sha256()
    for path in paths:
        if path != "VERSION":
            digest.update(path.encode() + b"\0" + (folder / path).read_bytes() + b"\0")
    assert re.search(r"^sha256 ([0-9a-f]{64})$", version, re.M)[1] == digest.hexdigest()
    data = json.loads((folder / "privacy.json").read_text())
    assert (data["kit"], data["site"]) == (kit, "landlords")


def test_the_kit_partials_name_their_files_at_their_fingerprinted_addresses(tmp_path):
    import json

    from landlords import site

    names = site.write_assets(tmp_path)
    parts = site.family_parts(names)
    head = parts["head"].replace(site.UP, "../")
    assert f'<link rel="stylesheet" href="../{names["kit.css"]}">' in head and head.count('rel="stylesheet"') == 1
    assert f'content="https://wherelandlordsstand.com/{names["card.png"]}"' in head
    assert "/family/" not in head and "<script" not in "".join(v for k, v in parts.items() if k != "publisher")
    assert 'class="wts-endorse"' in parts["endorsement"] and 'class="wts-shelf"' in parts["shelf"]
    # kit 2.5.0: the web manifest and the two main font files, each at its own address under assets/
    assert f'<link rel="manifest" href="../{names["site.webmanifest"]}">' in head
    for font in ("source-sans-3-normal-latin.woff2", "source-serif-4-normal-latin.woff2"):
        assert f'<link rel="preload" href="../{names["fonts/" + font]}" as="font"' in head
    manifest = json.loads((tmp_path / names["site.webmanifest"]).read_text())
    assert all((tmp_path / site.ASSETS / icon["src"]).is_file() for icon in manifest["icons"])
    # the publisher, for search engines: the only script, a block of data that browsers never run
    assert parts["publisher"].count("<script") == 1 and '<script type="application/ld+json">' in parts["publisher"]
    # the footer under the shelf, its links from the page's folder and a place for the site's notices
    assert f'<li><a href="{site.UP}about/">About</a></li>' in parts["footer"] and "<!-- wts:notices -->" in parts["footer"]
    # the kit's VERSION is at /family/VERSION, for the charity's nightly family check
    version = (tmp_path / "family" / "VERSION").read_text()
    assert version.startswith("Where They Stand family kit") and "\nsite landlords\n" in version


def test_the_masthead_mark_is_the_mark_use_it_offers():
    """The mark drawn in the masthead (site.MARK) has the same shapes and colours as static/mark.svg, the file the
    "Use it" page offers; mark-dark.svg is the same drawing on the lifted slate, and the small files are square too."""
    import re

    from landlords.site import MARK, STATIC

    def shapes(svg: str) -> list[str]:
        svg = re.sub(r' (class|id|width|height|viewBox|xmlns|aria-hidden|focusable)="[^"]*"', "", svg)
        return re.findall(r"<(?:rect|path|circle|stop)[^>]*>", svg)

    light = (STATIC / "mark.svg").read_text()
    assert shapes(MARK) == shapes(light)
    assert (STATIC / "mark-dark.svg").read_text() == light.replace("#40484D", "#5B666D")
    small = (STATIC / "mark-small.svg").read_text()
    assert (STATIC / "mark-small-dark.svg").read_text() == small.replace("#40484D", "#5B666D")
    for svg in (light, small):
        assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"')
        assert "<title>Where Landlords Stand</title>" in svg
        assert "href" not in svg and not re.search(r"url\((?!#)", svg)                    # nothing from outside
    assert 'aria-hidden="true"' in MARK and 'width="52" height="52"' in MARK


def test_sentences_with_links():
    from landlords.site import fill_html, rich

    assert rich("Read <this> [the code](https://example.org/a?b=1&c=2).") == (
        'Read &lt;this&gt; <a href="https://example.org/a?b=1&amp;c=2">the code</a>.')
    assert rich("Use the [form](corrections/).", "../") == (
        'Use the <a href="../corrections/">form</a>.')
    assert rich("Email [a@b.example](mailto:a@b.example).") == 'Email <a href="mailto:a@b.example">a@b.example</a>.'
    assert fill_html("It's {link}, or {x}.", link="<a>here</a>", x="<b>") == "It&#x27;s <a>here</a>, or <b>."


def test_area_tables_stack_on_a_phone_and_stay_tables():
    """On a narrow phone each landlord in an area is a block, its figures under their headings (styles.css), so no
    name is broken mid-word ('Birmingh|am'). The headings stay in the table, and ARIA roles keep it a table for screen
    readers whatever the stylesheet does to it (8 November 2026)."""
    from landlords.config import load_toml
    from landlords.site_pages import area_html

    w = load_toml("wording.toml")
    t = w["area"]
    p = {"slug": "abri-group", "name": "Abri Group", "grade": {"grade": "G1"}, "bands": {"headline": {"band": 4}}}
    area = {"name": "Birmingham", "slug": "birmingham", "landlords": [(p, 12345, "")], "sources": set()}
    html = area_html(area, w, {})
    assert '<table class="stack" role="table"><thead role="rowgroup"><tr role="row">' in html
    assert f'<th scope="col" role="columnheader" class="n">{t["homes"]}</th>' in html
    for label, value in ((t["homes"], "12,345"), (t["grade"], "G1")):
        assert f'data-label="{label}">{value}</td>' in html
    assert ('<tr role="row" data-name="Abri Group" data-homes="12345"><td role="cell">'
            '<a href="../../landlords/abri-group/">Abri Group</a></td>') in html


def test_search_tells_screen_readers_the_number_found_not_the_whole_list():
    """The list of results is rebuilt with every letter typed, so it is not a live region; a separate status line
    says how many were found once typing stops (search.js), in the words of config/wording.toml."""
    import json
    import re

    from landlords.config import load_toml
    from landlords.site_pages import index_html

    w = load_toml("wording.toml")
    html = index_html([], w)
    assert '<ul id="results" class="results"></ul>' in html
    assert '<p id="results-status" class="wts-visually-hidden" role="status" aria-live="polite"></p>' in html
    text = json.loads(re.search(r'<script type="application/json" id="search-text">(.*?)</script>', html).group(1))
    assert text["found"] == w["search"]["found"] and "{count}" in text["found"]
    assert {"found_one", "found_none", "found_small"} <= set(text)


def test_the_header_is_the_family_kits_with_four_links_and_methodology_in_the_footer(monkeypatch, tmp_path):
    """The family's one header and menu (kit 2.4.0; docs/DECISIONS.md, 21): the kit's classes, the site's four main
    tasks, the current page marked, and no script. Methodology is not in the header; the kit's footer links it."""
    import re

    from landlords import site
    from landlords.config import load_toml
    from landlords.site import NAV, page

    w = load_toml("wording.toml")
    monkeypatch.setattr(site, "_PARTS", site.family_parts(site.write_assets(tmp_path)))
    monkeypatch.setattr(site, "_SITE", {})            # no address: no structured data, so no script of any kind
    assert [label for _, label in NAV] == ["Find a landlord", "Areas", "Compare", "Your rights"]
    for here, label in NAV:
        html = page("T", "", w, depth=1, here=here)
        header = html.split("<header>")[1].split("</header>")[0]
        assert '<div class="wts-masthead"><div class="wts-wrap wts-masthead__inner"><div class="wts-masthead__brand">' in header
        # the mark links home, as the name beside it does; the name is the link a keyboard and screen reader meet
        assert '<a href="../" class="wts-masthead__mark" tabindex="-1" aria-hidden="true"><svg class="mark"' in header
        assert '<a class="wts-masthead__name" href="../">Where Landlords Stand</a>' in header
        menu = re.search(r'<nav class="wts-nav" aria-label="Main">(.*?)</nav>', header)[1]
        assert re.findall(r"<a [^>]*>([^<]+)</a>", menu) == [label for _, label in NAV]
        assert re.findall(r'<a href="([^"]*)" aria-current="page">([^<]+)</a>', menu) == [(f"../{here}", label)]
        assert "Methodology" not in header and "<script" not in html
    plain = page("T", "", w, depth=2)                                # a landlord's page: no link is the current one
    assert "aria-current" not in plain.split("</header>")[0] and "<script" not in plain
    assert '<li><a href="../../method/">Methodology</a></li>' in plain.split('<div class="wts-foot">')[1]
    # the band, the links and the focus ring are the site's cloth, from the kit's class on <body>
    assert '<body class="wts-base wts-headings wts-cloth--landlords">' in plain
    assert "--wts-band" not in (site.STATIC / "styles.css").read_text()
    # the phase tag is the kit's, beside the site's name (kit 2.8.0): "Beta", linking to the report form, its words for
    # a screen reader the family's phase banner (docs/DECISIONS.md, 31 and 32); no strip under the header
    assert site.load_toml("settings.toml")["site"]["stage"] == "beta"
    monkeypatch.setattr(site, "_SITE", {"stage": "beta"})
    assert re.search(r'<a class="wts-masthead__name" href="\.\./">Where Landlords Stand</a>\n(<!--[^>]*-->\n)?'
                     r'<a class="wts-phase-tag" href="\.\./corrections/#report"><span class="wts-phase-tag__word">Beta</span>'
                     r'<span class="wts-visually-hidden">\. This site is still being improved\. Report a problem</span></a>\n'
                     r'(<!--[^>]*-->\n)?<a class="wts-endorse"', page("T", "", w, depth=1))
    assert "wts-phase\"" not in page("T", "", w, depth=1)
    monkeypatch.setattr(site, "_SITE", {"stage": ""})
    assert "wts-phase" not in page("T", "", w, depth=1)


# Search's list of names (site_pages.names_json) and what search.js says about each

SEARCH_PROFILES = [
    {"id": "G1", "slug": "example-group", "name": "Example Group", "legal_name": "Example Group Limited",
     "type": "housing association", "also_known_as": []},
    {"id": "P1", "slug": "sibling-homes", "name": "Sibling Homes", "legal_name": "Sibling Homes Limited",
     "type": "housing association", "also_known_as": []},
    {"id": "C1", "slug": "example-council", "name": "Example Council", "legal_name": "Example City Council",
     "type": "council", "also_known_as": []},
]
SEARCH_REGISTER = {
    "G1": {"legal_name": "Example Group Limited", "group_id": "", "status": "active"},
    "S1": {"legal_name": "Example Homes Limited", "group_id": "G1", "status": "active"},   # the SDR calls it Large
    "S2": {"legal_name": "Example North Limited", "group_id": "G1", "status": "active"},   # Small, under S1
    "T1": {"legal_name": "Top Holdings Limited", "group_id": "", "status": "active"},      # parent of P1 and T2
    "P1": {"legal_name": "Sibling Homes Limited", "group_id": "T1", "status": "active"},
    "T2": {"legal_name": "Sibling Care Limited", "group_id": "T1", "status": "active"},
    "X1": {"legal_name": "Tiny Homes Limited", "group_id": "", "status": "active"},        # Small
    "U1": {"legal_name": "Unknown Homes Limited", "group_id": "", "status": "active"},     # no size figure
    "C1": {"legal_name": "Example City Council", "group_id": "", "status": "active"},
    "D1": {"legal_name": "Gone Homes Limited", "group_id": "", "status": "deregistered"},
}
SEARCH_PARENTS = {"S1": "G1", "S2": "S1", "P1": "T1", "T2": "T1"}
SEARCH_SMALL = {"S2", "X1", "T2"}
SEARCH_ALIASES = [{"landlord_id": "C1", "alias": "Example Homes Trust", "kind": "managing body", "valid_to": ""}]


def _search_names() -> list[dict]:
    from landlords.config import load_toml
    from landlords.site_pages import names_json

    return names_json(SEARCH_PROFILES, SEARCH_REGISTER, SEARCH_ALIASES, load_toml("wording.toml"), SEARCH_PARENTS,
                      SEARCH_SMALL)


def test_search_sends_a_groups_companies_to_the_page_of_the_landlord_we_cover():
    """A company with no page of its own, in the group of a landlord we cover (the regulator's group structure), is
    listed as part of it and links to its page: it is never called small, whatever its size (18 November 2026: the
    regulator lists Clarion Housing Association Ltd as Large, and search said it had fewer than 1,000 homes)."""
    by_name = {e["n"]: e for e in _search_names()}
    assert {k: by_name["Example Homes Limited"][k] for k in ("s", "g", "r")} == \
        {"s": "example-group", "g": "Example Group", "r": "part"}
    assert {k: by_name["Example North Limited"][k] for k in ("s", "g", "r")} == \
        {"s": "example-group", "g": "Example Group", "r": "part"}                  # through its parent, S1
    # no profiled parent, but the one company in its group that we cover: said to be in the same group, not part of it
    assert {k: by_name["Sibling Care Limited"][k] for k in ("s", "g", "r")} == \
        {"s": "sibling-homes", "g": "Sibling Homes", "r": "group"}
    assert {k: by_name["Top Holdings Limited"][k] for k in ("s", "r")} == {"s": "sibling-homes", "r": "group"}
    assert "Gone Homes Limited" not in by_name


def test_merged_landlords_are_never_called_small():
    """A company the regulator records as merged into a landlord we cover is said to be part of it now, and a company
    whose name is a name of a landlord we cover is never said to have fewer than 1,000 homes (docs/DECISIONS.md, 40:
    Optivo and One Housing Group, still on the register as small shells of Southern Housing and Riverside)."""
    from landlords.config import load_toml
    from landlords.site_pages import judgement_successors, names_json

    register = {**SEARCH_REGISTER,
                "M1": {"legal_name": "Merged Homes Limited", "group_id": "", "status": "active"},
                "M2": {"legal_name": "Optivo", "group_id": "", "status": "active"},
                "M3": {"legal_name": "Joined Housing Limited", "group_id": "", "status": "active"}}
    grades = [{"name_change": "Merged Homes Limited and Optivo amalgamated to form Example Group Limited 16 December "
                              "2022."},
              {"name_change": "Joined Housing Limited became a subsidiary of Sibling Homes Limited on 1 December 2021."},
              {"name_change": "Someone Else Limited became a subsidiary of Nobody Limited on 1 May 2020."}]
    successors = judgement_successors(grades, register)
    assert successors == {"M1": "G1", "M2": "G1", "M3": "P1"}
    aliases = [*SEARCH_ALIASES, {"landlord_id": "G1", "alias": "Optivo", "kind": "former", "valid_to": ""}]
    small = SEARCH_SMALL | {"M1", "M2", "M3"}
    names = {e["n"]: e for e in names_json(SEARCH_PROFILES, register, aliases, load_toml("wording.toml"),
                                           SEARCH_PARENTS, small, successors)}
    assert {k: names["Merged Homes Limited"][k] for k in ("s", "r")} == {"s": "example-group", "r": "now"}
    assert {k: names["Joined Housing Limited"][k] for k in ("s", "r")} == {"s": "sibling-homes", "r": "now"}
    assert "optivo" in names["Example Group"]["k"]
    # without the regulator's line, a shell whose name is a covered landlord's name is still never called small
    names = {e["n"]: e for e in names_json(SEARCH_PROFILES, register, aliases, load_toml("wording.toml"),
                                           SEARCH_PARENTS, small)}
    assert "z" not in names["Optivo"] and "s" not in names["Optivo"]
    assert names["Merged Homes Limited"].get("z") == 1      # no line and no shared name: the regulator's size stands


def test_no_company_in_a_covered_group_gets_the_small_wording():
    profiled = {p["id"] for p in SEARCH_PROFILES}
    covered_groups = {SEARCH_REGISTER[i]["group_id"] or i for i in profiled}
    names = {e["n"]: e for e in _search_names()}
    for lid, r in SEARCH_REGISTER.items():
        if lid not in profiled and r["status"] == "active" and (r["group_id"] or lid) in covered_groups:
            assert "z" not in names[r["legal_name"]] and names[r["legal_name"]]["s"], lid


def test_search_calls_a_landlord_small_only_from_the_regulators_figures():
    """Having no page is not a size: a landlord is said to have fewer than 1,000 homes only when the regulator's
    figures say so; any other gets the neutral wording."""
    by_name = {e["n"]: e for e in _search_names()}
    assert by_name["Tiny Homes Limited"] == {"n": "Tiny Homes Limited", "k": ["tiny homes"], "z": 1}
    assert by_name["Unknown Homes Limited"] == {"n": "Unknown Homes Limited", "k": ["unknown homes"]}
    assert "example homes trust" in by_name["Example Council"]["k"]                 # a managing body's name


def test_search_facts_come_from_the_group_structure_and_the_councils_return(tmp_path):
    from landlords.config import load_settings
    from landlords.load.common import write_table
    from landlords.load.providers import GROUPS
    from landlords.load.stock import SCHEMA
    from landlords.site_pages import search_facts

    s = load_settings(env={"LANDLORDS_DATA_DIR": str(tmp_path)})
    group = {"in_group": True, "is_group_parent": False, "parent_name": "", "unregistered_parent": "", "name": "",
             "source_file": ""}
    write_table(s, "groups", [{**group, "landlord_id": "S1", "size": "Large", "parent_id": "G1"},
                              {**group, "landlord_id": "X1", "size": "Small", "parent_id": ""}], GROUPS)
    stock = {"name_published": "", "period": "2025/26", "gss": "E1", "area_name": "", "source_file": ""}
    write_table(s, "stock_area", [
        {**stock, "landlord_id": "C1", "basis": "council total", "measure": "all_owned", "value": 32.0},
        {**stock, "landlord_id": "C2", "basis": "council total", "measure": "all_owned", "value": 5200.0},
        {**stock, "landlord_id": "C3", "basis": "council total", "measure": "lcho_owned", "value": 10.0},
        {**stock, "landlord_id": "S1", "basis": "by area", "measure": "lcr_owned_general_needs", "value": 12.0},
    ], SCHEMA)
    assert search_facts(s) == ({"S1": "G1"}, {"X1", "C1"})


def _run_search_page(names: list[dict], q: str, answer: dict | None = None) -> dict:
    """The home page's search, run by node with a stand-in for the page: what it lists, what a screen reader hears,
    and what it sends as a missed search. ``answer`` is the server's answer to a missed search (none by default, as
    where the pages are opened from disk)."""
    import json
    import re
    import shutil
    import subprocess
    from pathlib import Path

    import pytest

    from landlords.config import load_toml
    from landlords.site_pages import index_html

    if not shutil.which("node"):
        pytest.skip("node not installed")
    html = index_html([], load_toml("wording.toml"))
    text = re.search(r'<script type="application/json" id="search-text">(.*?)</script>', html).group(1)
    js = Path(__file__).parents[1] / "src/landlords/static/search.js"
    script = f"""
      const shown = [], posts = [];
      const input = {{ value: "", focused: false, addEventListener() {{}}, focus() {{ this.focused = true; }} }};
      const els = {{
        search: {{ dataset: {{ root: "" }}, querySelector: () => input, addEventListener() {{}} }},
        results: {{ set innerHTML(v) {{ shown.length = 0; }}, append(el) {{ shown.push(el); }} }},
        "results-status": {{ textContent: "" }},
        "search-text": {{ textContent: {json.dumps(text)} }},
      }};
      global.window = global;                                         // as in a browser, WLS is a global
      const buttons = [];
      global.document = {{ getElementById: (id) => els[id], createElement: (tag) => {{
        if (tag === "button") {{
          const b = {{ textContent: "", addEventListener(ev, f) {{ this.click = f; }} }};
          buttons.push(b);
          return b;
        }}
        const noted = {{ textContent: "" }};
        return {{ innerHTML: "", noted, isConnected: true, querySelector: () => noted,
                  append(x) {{ this.innerHTML += typeof x === "string" ? x : `<button class="${{x.className}}">${{x.textContent}}</button>`; }} }};
      }} }};
      const answer = {json.dumps(answer)};
      global.location = {{ search: "?q=" + encodeURIComponent({json.dumps(q)}) }};
      global.fetch = (url, opts) => url.endsWith("names.json")
        ? Promise.resolve({{ json: () => {json.dumps(names)} }})
        : (posts.push(JSON.parse(opts.body)), Promise.resolve(answer ? {{ ok: true, json: () => answer }} : {{}}));
      require({json.dumps(str(js))});
      const items = () => shown.map((el) => el.innerHTML.replace('<span class="noted"></span>',
        el.noted.textContent ? `<span class="noted">${{el.noted.textContent}}</span>` : ""));
      setTimeout(() => {{
        const found = {{ items: items(), posts, status: els["results-status"].textContent }};
        if (!buttons.length) return console.log(JSON.stringify(found));
        buttons.at(-1).click();                                       // "Clear": the box is emptied, and focused
        setTimeout(() => console.log(JSON.stringify({{ ...found, cleared: {{ value: input.value, focused: input.focused,
          items: shown.length, status: els["results-status"].textContent }} }})), 600);   // after the status's half second
      }}, 50);
    """
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


def test_the_search_page_links_a_groups_company_to_the_group_and_counts_no_miss():
    from landlords.config import load_toml

    s = load_toml("wording.toml")["search"]
    r = _run_search_page(_search_names(), "Example North")
    assert r["items"] == [s["part"].replace("{name}", "Example North Limited").replace(
        "{group}", '<a href="landlords/example-group/">Example Group</a>')]
    assert r["status"] == s["found_one"] and r["posts"] == []
    r = _run_search_page(_search_names(), "Sibling Care")
    assert r["items"] == [s["group"].replace("{name}", "Sibling Care Limited").replace(
        "{group}", '<a href="landlords/sibling-homes/">Sibling Homes</a>')]
    # a company the regulator records as merged into a landlord we cover (docs/DECISIONS.md, 40)
    names = [*_search_names(), {"n": "Merged Homes Limited", "k": ["merged homes"], "s": "example-group",
                                "g": "Example Group", "r": "now"}]
    r = _run_search_page(names, "Merged Homes")
    assert r["items"] == [s["now"].replace("{name}", "Merged Homes Limited").replace(
        "{group}", '<a href="landlords/example-group/">Example Group</a>')]


def test_the_search_page_counts_a_miss_when_it_finds_only_landlords_without_a_page():
    """A search that finds only a landlord we have no page for is counted as missed, so the owner sees it
    (`landlords missed`); before 18 November 2026 only a search that found no name at all was counted."""
    from landlords.config import load_toml

    s = load_toml("wording.toml")["search"]
    areas = f' <a href="areas/">{s["areas_link"]}</a> <button class="clear">{s["clear"]}</button>'
    r = _run_search_page(_search_names(), "Tiny Homes")
    assert r["items"] == [s["small"].replace("{name}", "Tiny Homes Limited"), s["unlisted_areas"] + areas]
    assert r["status"] == s["found_small"] and r["posts"] == [{"q": "Tiny Homes"}]
    r = _run_search_page(_search_names(), "Unknown Homes")
    assert r["items"] == [s["unlisted"].replace("{name}", "Unknown Homes Limited"), s["unlisted_areas"] + areas]
    assert r["status"] == s["found_unlisted"] and r["posts"] == [{"q": "Unknown Homes"}]
    assert "1,000" not in r["items"][0]
    r = _run_search_page(_search_names(), "Nobody At All")
    assert r["items"] == [s["none"] + areas] and r["status"] == s["found_none"] and r["posts"] == [{"q": "Nobody At All"}]
    # "We've noted the name" only once the server says it kept the words (docs/DECISIONS.md, 32), and only after a
    # search that found no name at all
    r = _run_search_page(_search_names(), "Nobody At All", {"ok": True, "noted": True})
    assert r["items"] == [f'{s["none"]}<span class="noted"> {s["noted"]}</span>{areas}']
    assert _run_search_page(_search_names(), "Nobody At All", {"ok": True, "noted": False})["items"] == [s["none"] + areas]
    r = _run_search_page(_search_names(), "Tiny Homes", {"ok": True, "noted": True})
    assert r["items"][-1] == s["unlisted_areas"] + areas
    r = _run_search_page(_search_names(), "Example Council")
    assert r["posts"] == [] and r["items"][0].startswith('<a href="landlords/example-council/">')


def test_the_search_page_never_sends_a_postcode_or_an_address_and_points_a_postcode_to_the_finder():
    """Words shaped like a postcode or a home's address are never sent as a missed search (the owner, 6 December
    2026; docs/DECISIONS.md, 36). A postcode is answered with the list of council areas and the hub's postcode
    finder, in place of "We couldn't find that name"."""
    from landlords.config import load_toml

    s = load_toml("wording.toml")["search"]
    clear = f' <button class="clear">{s["clear"]}</button>'
    line = (s["postcode"].replace("{areas}", f'<a href="areas/">{s["postcode_areas"]}</a>')
            .replace("{finder}", f'<a href="https://wheretheystand.uk/find">{s["postcode_finder"]}</a>'))
    for q in ("SW1A 1AA", "sw1a1aa", "  m1   1ae ", "SW1A", "b33", "EC1A 1", "Flat 2, SW1A 1AA"):
        r = _run_search_page(_search_names(), q, {"ok": True, "noted": True})
        assert r["posts"] == [] and r["items"] == [line + clear], q
    for q in ("12 High Street", "3a The Avenue", "Flat 4", "14-16 Acacia Road, Leeds"):
        r = _run_search_page(_search_names(), q, {"ok": True, "noted": True})
        areas = f' <a href="areas/">{s["areas_link"]}</a>'
        assert r["posts"] == [] and r["items"] == [s["none"] + areas + clear], q    # nothing noted: nothing was sent
    assert _run_search_page(_search_names(), "Nobody At All")["posts"] == [{"q": "Nobody At All"}]


def test_the_search_pages_clear_button_empties_the_box_and_puts_the_cursor_in_it():
    r = _run_search_page(_search_names(), "Nobody At All")
    assert r["cleared"] == {"value": "", "focused": True, "items": 0, "status": ""}
    assert "cleared" not in _run_search_page(_search_names(), "Example Council")   # only when nothing is found


def test_search_js_and_the_server_agree_on_what_looks_like_an_address():
    """search.js's ``personal`` and ``postcode`` are the server's ``looks_like_an_address`` and
    ``looks_like_a_postcode``, on the same words."""
    import json
    import shutil
    import subprocess
    from pathlib import Path

    import pytest

    from landlords.register import normalise
    from landlords.state import looks_like_a_postcode, looks_like_an_address

    if not shutil.which("node"):
        pytest.skip("node not installed")
    words = [normalise(q) for q in ADDRESSES + NOT_ADDRESSES]
    js = Path(__file__).parents[1] / "src/landlords/static/search.js"
    script = (f"global.window = global; global.document = {{ getElementById: () => null }}; require({json.dumps(str(js))});"
              f"console.log(JSON.stringify({json.dumps(words)}.map((q) => [WLS.personal(q), WLS.postcode(q)])));")
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert got == [[looks_like_an_address(q), looks_like_a_postcode(q)] for q in words]
    # and the same street words
    import re

    from landlords.state import STREETS

    pieces = re.search(r"const STREETS = (.*?);", js.read_text(), re.S).group(1)
    assert "".join(re.findall(r'"([^"]*)"', pieces)) == STREETS


# Words shaped like a postcode or an address, and names (and other words) that aren't
ADDRESSES = ["SW1A 1AA", "sw1a1aa", "M1 1AE", "m11ae", "B33 8TH", "CR2 6XH", "DN55 1PT", "W1A 0AX", "EC1A 1BB",
             "SW1A", "b33", "M1", "EC1A 1", "ec1a 1b", "my postcode is LS1 4AP please", "12 High Street",
             "12, High St.", "3a The Avenue", "221B Baker Street", "Flat 3", "flat no 3", "Apartment 12",
             "14-16 Acacia Road, Leeds", "1 Church Lane", "Unit 5"]
NOT_ADDRESSES = ["Clarion", "Peabody", "A2Dominion Housing", "Housing 21", "1st Choice Homes", "B3 Living",
                 "L&Q", "Leeds City Council", "Places for People", "Stonewater", "Notting Hill Genesis", "Unity Housing",
                 "Thirteen Group", "Settle", "abri", "Riverside", "Flagship Housing", "Moat", "Home Group", "One Vision",
                 "Bromford", "Orbit", "Southern Housing", "Wrekin Housing", "Optivo", "Sanctuary", "Paradigm",
                 "The Guinness Partnership", "Two Rivers", "Gentoo", "Livv", "Clarion Housing Group",
                 "ForHousing", "Westminster", "Peabody Trust", "123", "x"]


# Titles and descriptions in search results (19 November 2026: people search for a landlord's "reviews" and
# "complaints", and for "housing associations in" a place)

def _profile(**over):
    from datetime import date

    p = {"id": "L1", "slug": "example-housing", "name": "Example Housing", "type": "housing association",
         "status": "active", "successor": None,
         "grade": {"grade": "C1", "date": date(2026, 3, 4), "by": "L1", "by_name": "Example Housing"},
         "bands": {"period": "2025/26", "peer": {"peers": 72, "period": "2025/26", "peer_group": "ha|1", "homes": 5000,
                                                 "peer_group_label": "housing associations, 2,500 to 9,999 homes"},
                   "headline": {"band": 1, "value": 65.5, "label": "Overall satisfaction"},
                   "pillars": []},
         "ombudsman": {"period": "2025-26", "reports": [{"period": "2025-26", "name": "Example", "findings_in_jurisdiction": 316,
                                                          "maladministration_rate": 0.59}]}}
    return {**p, **over}


def test_a_landlords_description_is_made_from_the_figures_its_page_shows():
    from landlords.config import load_toml
    from landlords.site import profile_description

    w = load_toml("wording.toml")
    assert profile_description(_profile(), w) == (
        "Grade C1 (March 2026). Tenant survey 2025/26: 65.5% satisfied, bottom quarter of similar landlords. "
        "Ombudsman found fault in 59% of 316 findings (2025/26).")
    group = _profile(grade={"grade": "C2", "date": "2025-07-01", "by": "G1", "by_name": "Example Group"},
                     bands={"period": "2025/26", "peer": None, "headline": {"band": None}, "pillars": []},
                     ombudsman={"period": "2025-26", "reports": []})
    assert profile_description(group, w) == ("Its group’s grade: C2 (July 2025). No tenant survey results for 2025/26. "
                                             "No Ombudsman report for 2025/26.")
    nothing = _profile(grade={}, bands={}, ombudsman={"period": "", "reports": []})
    assert profile_description(nothing, w).startswith("Example Housing: grade, tenant satisfaction")
    merged = _profile(status="merged", successor={"name": "A Much Longer Named Housing Group", "date": "2025-04-01"})
    text = profile_description(merged, w)
    assert text.startswith("Joined A Much Longer Named Housing Group in April 2025. Grade C1") and len(text) <= 160
    assert "Ombudsman" not in text                                         # what doesn't fit is left out whole
    # shared owners' satisfaction with complaints handling, where it still fits, and for a landlord with only shared
    # owners in place of the survey sentence (docs/DECISIONS.md, 40)
    shared = {"period": "2025/26", "figures": [{"key": "TP01", "value": 40.2}, {"key": "TP09", "value": 12.5}]}
    with_shared = _profile(grade={"grade": "C1", "date": "2026-03-04", "by": "L1", "by_name": ""},
                           ombudsman={"period": "", "reports": []}, shared_owners=shared)
    assert profile_description(with_shared, w).endswith("Shared owners: 12.5% satisfied with complaints handling.")
    only = _profile(bands={"period": "2025/26", "peer": None, "headline": {"band": None}, "pillars": []},
                    ombudsman={"period": "2025-26", "reports": []}, shared_owners=shared)
    assert "Shared owners’ survey 2025/26: 40.2% satisfied." in profile_description(only, w)
    for p in (_profile(), group, nothing, merged, with_shared, only):
        assert len(profile_description(p, w)) <= 160 and "review" not in profile_description(p, w).lower()


def test_titles_say_what_the_page_is_and_keep_the_sites_name_where_it_fits():
    from landlords.config import load_toml
    from landlords.site import profile_html, titled
    from landlords.site_pages import area_title, index_html

    w = load_toml("wording.toml")
    home = index_html([], w)
    # the family glossary's "Home page title" for the site (the owner, 2 December 2026), and its link card's title
    assert "<title>Where Landlords Stand: social landlords in England compared</title>" in home
    assert '<meta property="og:title" content="Where Landlords Stand: social landlords in England compared">' in home
    assert area_title("Adur", False, w) == "Housing associations in Adur | Where Landlords Stand"
    # every other page's title ends with the site's name, however long (docs/DECISIONS.md, 28)
    assert area_title("Leeds", True, w) == "Housing associations and council landlords in Leeds | Where Landlords Stand"
    p = _profile(also_known_as=[], sources=[], homes=None, regulator_notes=[], survey_note=None, safety=None,
                 areas=[], formerly=[], reporting=None)
    p["bands"] |= {"other": [], "source": ""}
    p["ombudsman"] = {**p["ombudsman"], "earlier": [], "reports": [{**p["ombudsman"]["reports"][0], "_source": ""}]}
    html = profile_html(p, w)
    assert "<title>Example Housing: repairs, complaints and the regulator’s grade | Where Landlords Stand</title>" in html
    assert ('<meta name="description" content="Grade C1 (March 2026). Tenant survey 2025/26: 65.5% satisfied, bottom '
            'quarter of similar landlords. Ombudsman found fault in 59% of 316 findings (2025/26).">') in html
    assert titled("Abri Group: repairs, complaints and the regulator’s grade", w).endswith(" | Where Landlords Stand")
    assert "review" not in w["profile"]["title"].lower()


def test_an_areas_description_counts_its_landlords_and_names_the_one_with_most_homes():
    from landlords.config import load_toml
    from landlords.site_pages import area_description

    w = load_toml("wording.toml")
    assert area_description("Adur", [("Adur District Council", "2,523"), ("Clarion", "120")], w) == (
        "2 social landlords we cover own rented homes in Adur. Adur District Council owns the most here: 2,523 homes. "
        "See each one’s grade and tenant satisfaction.")
    assert area_description("Rutland", [("Longhurst Group", "1,001")], w) == (
        "1 social landlord we cover owns rented homes in Rutland: Longhurst Group, with 1,001 homes. "
        "See its grade and tenant satisfaction.")
    long = area_description("Kingston upon Hull, City of", [("Kingston upon Hull City Council", "23,000")] * 12, w)
    assert len(long) <= 160 and long.endswith("23,000 homes.")


def test_a_landlords_page_links_to_its_areas_and_to_similar_landlords_nearest_in_size():
    from landlords.config import load_toml
    from landlords.site import similar_landlords

    def member(i, homes, group="ha|1"):
        p = _profile(id=f"L{i}", slug=f"l{i}", name=f"Landlord {i}")
        p["bands"] = {**p["bands"], "peer": {**p["bands"]["peer"], "homes": homes, "peer_group": group}}
        return p

    ps = [member(1, 5000), member(2, 9000), member(3, 4800), member(4, 5100, "ha|2"), member(5, 1000)]
    ps.append(_profile(id="L6", bands={"period": "2025/26", "peer": None, "headline": {"band": None}, "pillars": []}))
    near = similar_landlords(ps, most=2)
    assert [x["id"] for x in near["L1"]] == ["L3", "L2"] and near["L4"] == [] and "L6" not in near
    assert load_toml("wording.toml")["similar"]["heading"] == "Similar landlords"


def test_the_sitemap_dates_a_page_by_the_last_change_to_its_content(tmp_path, monkeypatch):
    """A page's <lastmod> is the day its main content last changed, carried from the pages it replaces; the
    header, footer and head (the same change on every page) don't count, and the status page and "Use it", which
    change with every build, have none."""
    import dataclasses
    import json

    from landlords import site
    from landlords.config import load_settings
    from landlords.site_pages import PAGE_DATES, robots_and_sitemap

    s = load_settings(env={"LANDLORDS_DATA_DIR": str(tmp_path / "data")})
    s = dataclasses.replace(s, raw={**s.raw, "site": {**s.section("site"), "launched": True,
                                                      "url": "https://example.org"}})
    monkeypatch.setattr(site, "_SITE", s.section("site"))
    monkeypatch.setattr(site, "_LAUNCHED", True)

    def pages(folder, about, nav):
        for address, main in (("", "home"), ("about/", about), ("status/", "made today"), ("use-it/", "today")):
            (folder / address).mkdir(parents=True, exist_ok=True)
            (folder / address / "index.html").write_text(f'<nav>{nav}</nav><main id="main" class="wrap">{main}</main>')

    first, second = tmp_path / "1", tmp_path / "2"
    pages(first, "about us", "old tabs")
    robots_and_sitemap(s, first, None, "2026-11-01")
    pages(second, "about us, changed", "new tabs")
    robots_and_sitemap(s, second, json.loads((first / PAGE_DATES).read_text()), "2026-11-19")
    sitemap = (second / "sitemap.xml").read_text()
    assert "<url><loc>https://example.org/</loc><lastmod>2026-11-01</lastmod></url>" in sitemap      # only its tabs
    assert "<url><loc>https://example.org/about/</loc><lastmod>2026-11-19</lastmod></url>" in sitemap
    assert "<url><loc>https://example.org/status/</loc></url>" in sitemap
    assert "<url><loc>https://example.org/use-it/</loc></url>" in sitemap
    # the first pages ever built are dated the day they were built
    assert "<loc>https://example.org/</loc><lastmod>2026-11-01</lastmod>" in (first / "sitemap.xml").read_text()


def test_the_data_pages_dataset_names_a_licence_for_the_whole_and_one_for_each_file_whose_terms_are_known(monkeypatch):
    """Search Console asks a Dataset for one licence (20 November 2026): the files have different ones, and the
    Ombudsman's are still being confirmed, so the whole names the small print's "Reusing our work", which sets out
    each part's licence."""
    from landlords import site
    from landlords.site_pages import CC_BY, OGL, dataset

    monkeypatch.setitem(site._SITE, "url", "https://example.org")
    w = {"site": {"name": "Where Landlords Stand"},
         "downloads": {"dataset_name": "Social landlords", "description": "CSV files.", "files": {}}}
    files = [(n, "", 0) for n in ("landlords.csv", "bands.csv", "ombudsman.csv")]
    d = dataset(files, w)
    assert d["license"] == "https://example.org/small-print/#reuse"
    assert {f["name"]: f.get("license") for f in d["distribution"]} == {
        "landlords.csv": OGL, "bands.csv": CC_BY, "ombudsman.csv": None}


def test_the_not_found_and_thank_you_pages_use_the_familys_words():
    """The 404 page (the owner's words, 5 December 2026, then the site's main links from the root, then the family
    glossary's link to the report form) and the thank-you for a report, in the owner's words."""
    from landlords.config import load_toml
    from landlords.site_pages import not_found_html, thanks_html

    w = load_toml("wording.toml")
    main = not_found_html(w).split('<main id="main" class="wts-wrap">')[1].split("</main>")[0]
    assert main == ("<h1>Page not found</h1><p>Sorry, there’s no page here.</p>"
                    '<ul class="list"><li><a href="/">Find a landlord</a></li>'
                    '<li><a href="/areas/">Council areas</a></li><li><a href="/rights/">Your rights</a></li></ul>'
                    '<p>If a link on this site brought you here, please <a href="/corrections/#report">tell us</a>.</p>')
    assert ('<p data-wts-conversion="report_sent">Thank you. We have your report. Every report is read by a person, and '
            "spotting mistakes is how the record stays right.</p>") in thanks_html(w)


def test_the_about_small_print_use_it_and_privacy_pages_say_what_the_owner_decided(settings, monkeypatch, tmp_path):
    """The family glossary's rows settled by the owner (docs/DECISIONS.md, 24 and 32): About opens with one paragraph
    before its first heading, and says what every About page must, without the old shared headings; the small print's
    liability sentence is the family's, naming Where They Stand; the page names are the footer's links; and both
    privacy pages give the legal basis, legitimate interests for what is kept."""
    from landlords import site
    from landlords.config import load_toml
    from landlords.site_pages import privacy_html, small_print_html, text_page

    monkeypatch.setattr(site, "_PARTS", site.family_parts(site.write_assets(tmp_path / "out")))
    w = load_toml("wording.toml")
    about = text_page(settings, w, "about")
    main = about.split('<main id="main" class="wts-wrap">')[1]
    assert main.startswith('<h1>About</h1><p class="wts-lede">Where Landlords Stand helps you find out what a social '
                           "landlord is like: your own landlord, if you rent from one or are a shared owner, or one named on a home "
                           "you could bid for.")
    # nothing says some readers are in a dispute with their landlord (the owner, 8 December 2026; docs/DECISIONS.md, 40)
    assert "dispute" not in main and "complaint against your landlord" not in main
    for words in ("Where Landlords Stand is independent. It is not affiliated with or endorsed by the Regulator of "
                  "Social Housing, the Housing Ombudsman Service or any landlord.",
                  "Where They Stand is applying to register as a charity in England and Wales",
                  "Rob Mitchell runs Where Landlords Stand for now, as a Where They Stand project.",
                  '<a href="https://wheretheystand.uk/about#rob-mitchell">', '<a href="https://wheretheystand.uk/" class="wts-print-bare">',
                  '<a href="https://github.com/rj-mitchell/wherelandlordsstand">read the source code</a>',
                  '<a href="../named/">If you’re named on this site</a>', '<a href="../corrections/#report">'):
        assert words in main, words
    for heading in ("Running the site", "In the family", "More about the site", "Who runs it"):
        assert f"<h2>{heading}</h2>" not in about
    small = small_print_html(settings, w)
    assert ("To the extent the law allows, Where They Stand is not liable for any loss arising from use of, or "
            "reliance on, the site.") in small
    assert "<title>The small print | Where Landlords Stand</title>" in small and "<h1>The small print</h1>" in small
    use = text_page(settings, w, "use_it", {"profiles": "1", "areas": "1", "today": "2 December 2026",
                                            "example_name": "Abri Group", "example_url": "/landlords/abri-group/"},
                    address="use-it/")
    assert "<title>Use it | Where Landlords Stand</title>" in use and "<h1>Use it</h1>" in use
    # The site's own sections are read from the wording file; the blocks the family shares are named there by a
    # marker, { kit = "..." }, and are the kit's (kit 2.9.0; docs/DECISIONS.md, 35), so they are left out here
    for t in (w["privacy"], w["privacy_measurement"]):
        basis = dict((s[0], s[1]) for s in t["sections"] if isinstance(s, list))["Legal basis"]
        # 6 December 2026: both gained the six years a closed report's words are kept (docs/DECISIONS.md, 34), and
        # the kit's blocks the same day (35)
        assert "legitimate interests" in basis and t["updated"].startswith("Last updated 6 December 2026")
    assert "your consent" in dict(
        (s[0], s[1]) for s in w["privacy_measurement"]["sections"] if isinstance(s, list))["Legal basis"]
    assert "<h2>Legal basis</h2>" in privacy_html(w)


def test_the_rights_page_shows_when_each_section_was_checked_but_not_when_it_is_due_again():
    """The date to check a section again is for the owner (`landlords check`, the weekly email): once it has passed,
    it would make the advice look neglected (docs/DECISIONS.md, 26)."""
    from landlords.config import load_toml
    from landlords.site import nice_date
    from landlords.site_pages import rights_html

    html = rights_html(load_toml("wording.toml"))
    sections = load_toml("rights.toml")["section"]
    assert html.count("<dt>Checked</dt>") == len(sections)
    assert "checked again" not in html.lower()
    for sec in sections:
        assert f"<dd>{nice_date(sec['checked'])}</dd>" in html
        if sec["recheck"] != sec["checked"]:
            assert nice_date(sec["recheck"]) not in html


def _page_profile(**over):
    """A whole landlord's page's worth of fields, for profile_html."""
    p = _profile(**{"also_known_as": [], "sources": [], "homes": None, "regulator_notes": [], "survey_note": None,
                    "safety": None, "areas": [], "formerly": [], "reporting": None, **over})
    p["bands"] |= {"other": [], "source": ""}
    p["ombudsman"] = {"earlier": [], **p["ombudsman"],
                      "reports": [{"_source": "", **r} for r in p["ombudsman"]["reports"]]}
    return p


def test_the_ombudsman_section_counts_in_good_english_and_says_why_a_groups_company_is_there():
    """One severe failing is "was a severe failing"; a report on a company in the landlord's group says the company is
    part of the landlord; a small number of findings is called small; years are written 2025/26, as the regulator's
    are, though the Ombudsman's files say 2025-26 (the UX audit, 3 December 2026)."""
    from landlords.config import load_toml
    from landlords.site import profile_html

    w = load_toml("wording.toml")
    reports = [{"period": "2025-26", "name": "Example Housing", "_landlord": "L1", "_source": "",
                "findings_in_jurisdiction": 690, "maladministration_rate": 0.56, "severe_maladministration": 18},
               {"period": "2025-26", "name": "Little Homes", "_landlord": "L2", "_source": "",
                "findings_in_jurisdiction": 20, "maladministration_rate": 0.95, "severe_maladministration": 1}]
    html = profile_html(_page_profile(ombudsman={"period": "2025-26", "reports": reports,
                                                 "earlier": [{**reports[0], "period": "2024-25"}]}), w)
    assert "18 of the findings were severe failings." in html and "1 of the findings was a severe failing." in html
    # Complaint Handling Failure Orders, by the Ombudsman's name, with its own definition (docs/DECISIONS.md, 40)
    reports[0]["chfos"], reports[1]["chfos"] = 4.0, 0.0
    chfo = profile_html(_page_profile(ombudsman={"period": "2025-26", "reports": reports, "earlier": []}), w)
    assert "It issued 4 Complaint Handling Failure Orders." in chfo
    assert "It issued no Complaint Handling Failure Orders." in chfo
    assert "<summary>What is a Complaint Handling Failure Order?</summary>" in chfo
    assert "1 of the findings were" not in html
    assert "Little Homes is part of Example Housing. In 2025/26, the Housing Ombudsman looked at complaints about Little Homes." in html
    assert html.count("is part of") == 1                                     # not for the landlord's own report
    assert html.count(w["ombudsman"]["small"]) == 1                          # 20 findings, not 690
    assert "2025-26" not in html and "2024-25" not in html and "<td>2024/25</td>" in html
    none = profile_html(_page_profile(ombudsman={"period": "2025-26", "reports": []}), w)
    assert "did not publish figures for Example Housing for 2025/26." in none


def test_the_regulators_notes_are_quoted_as_written_and_its_short_names_explained():
    from landlords.config import load_toml
    from landlords.site import regulator_note

    w = load_toml("wording.toml")
    text = regulator_note("Landlord has included repairs for units that are not LCRA or LCHO. Will will use this.", w)
    assert text.startswith("The regulator says: “Landlord has included repairs for units that are not LCRA or LCHO. "
                           "Will will use this.” LCRA means ")
    assert "LCHO means low-cost home ownership" in text and "RP01" not in text
    assert regulator_note("Metric RP01 has been removed.", w).endswith("Decent Homes Standard.")
    assert regulator_note("Nothing to explain.", w) == "The regulator says: “Nothing to explain.”"


def test_a_sources_title_loses_the_publishers_file_type_and_the_list_gives_it_once_with_the_size():
    from landlords.config import load_toml
    from landlords.site import Sources, file_size, file_title

    assert file_title("Landlords performance data tables ( xlsx ) ( xlsx, 0.4 MB)") == "Landlords performance data tables"
    assert file_title("List of registered providers – 18 November 2026") == "List of registered providers – 18 November 2026"
    assert (file_size(1), file_size(416678), file_size(12517 * 1024)) == ("1 KB", "407 KB", "12.2 MB")
    html = Sources([{"sha": "a", "publisher": "Housing Ombudsman Service", "title": "Tables ( xlsx ) ( xlsx, 0.4 MB)",
                     "period": "2025-26", "file": "a.xlsx", "bytes": 416678, "fetched_at": "2026-12-03T10:00:00"}]
                   ).html(load_toml("wording.toml"))
    assert ">Tables</a> (2025/26). <a " in html and "</a> (XLSX, 407 KB), downloaded 3 December 2026." in html


def test_an_area_lists_landlords_with_a_few_homes_there_under_the_others_and_explains_its_dashes():
    from landlords.config import load_toml
    from landlords.site_pages import area_html

    w = load_toml("wording.toml")
    t = w["area"]

    def landlord(slug, grade):
        return {"slug": slug, "name": slug.title(), "grade": {"grade": grade}, "bands": {"headline": {"band": 2}}}

    area = {"name": "Birmingham", "slug": "birmingham", "sources": set(),
            "landlords": [(landlord("big", "C1"), 5000, ""), (landlord("small", None), 6, ""), (landlord("tiny", "C2"), 1, "")]}
    html = area_html(area, w, {})
    main, few = html.split('<details class="few">')
    assert "Big" in main and "Small" not in main and "Small" in few and "Tiny" in few
    assert '<summary id="few">2 more landlords own fewer than 10 homes in Birmingham</summary>' in few
    assert t["dash"] in html                                         # Small has no grade
    assert "across England are not listed" in t["notes"]
    alone = {**area, "landlords": area["landlords"][1:]}               # only small ones: one table, nothing hidden
    assert "<details" not in area_html(alone, w, {})
    graded = {**area, "landlords": area["landlords"][:1]}
    assert t["dash"] not in area_html(graded, w, {}) and "<details" not in area_html(graded, w, {})


def test_long_lists_have_links_to_each_letter():
    from landlords.config import load_toml
    from landlords.site_pages import areas_index_html, index_html

    w = load_toml("wording.toml")
    areas = {n: {"name": n, "slug": n.lower(), "landlords": []} for n in ("Adur", "Arun", "Barnet", "York")}
    html = areas_index_html(areas, w)
    assert ('<nav class="letters" aria-label="Council areas from A to Z"><ul class="contents"><li><a href="#letter-a">A'
            '</a></li><li><a href="#letter-b">B</a></li><li><a href="#letter-y">Y</a></li></ul></nav>') in html
    assert '<h2 id="letter-a">A</h2><ul class="az short"><li><a href="adur/">Adur</a>' in html
    home = index_html([{"name": "The Abbeyfield Society", "slug": "abbeyfield"}, {"name": "Clarion", "slug": "clarion"}], w)
    assert '<li><a href="#letter-a">A</a></li><li><a href="#letter-c">C</a></li>' in home
    assert '<h3 id="letter-a">A</h3>' in home and "in England with 1,000 or more homes" in home


def test_the_long_lists_have_filters_that_only_their_script_shows():
    """The owner's choice (docs/DECISIONS.md, 28): a filter by name on the list of areas and by type on the home
    page's list of all landlords. Each is in the page hidden, so the lists work as before without the script, which
    is a file of the site's own (no script in the page: the content security policy allows only the site's files)."""
    import re

    from landlords.config import load_toml
    from landlords.site_pages import areas_index_html, index_html

    w = load_toml("wording.toml")
    areas = {n: {"name": n, "slug": n.lower(), "landlords": []} for n in ("Adur", "Bristol", "York")}
    html = areas_index_html(areas, w)
    form = re.search(r'<form class="filter wts-noprint" hidden [^>]*>.*?</form>', html)[0]
    assert '<label class="wts-label" for="area-q">Find a council area in this list</label>' in form
    assert '<input class="wts-field" id="area-q" type="search" autocomplete="off" aria-describedby="area-q-hint">' in form
    assert 'data-status="area-status" data-shown="Showing {count} of {total} council areas."' in form
    assert '<p id="area-status" class="wts-hint filter-status" role="status" aria-live="polite"></p>' in html
    assert html.index(form) < html.index('<nav class="letters"')
    assert re.search(r'<script src="\.\./(?:assets/)?filter(?:\.[0-9a-f]{10})?\.js" defer></script>', html)

    people = [{"name": "Adur Homes", "slug": "adur-homes", "type": "council"},
              {"name": "Clarion", "slug": "clarion", "type": "housing association"},
              {"name": "Sage Homes RP", "slug": "sage", "type": "for-profit"}]
    home = index_html(people, w)
    form = re.search(r'<form class="filter wts-noprint" hidden [^>]*>.*?</form>', home)[0]
    assert re.findall(r'<input type="radio" name="type" value="([^"]*)"', form) == [
        "", "council", "housing association", "for-profit"]
    assert '<legend class="wts-label">Show</legend>' in form and 'value="" checked> All landlords</label>' in form
    assert '<li data-type="council"><a href="landlords/adur-homes/">Adur Homes</a></li>' in home
    assert '<p id="type-status" class="wts-hint filter-status" role="status" aria-live="polite"></p>' in home
    assert [re.sub(r"\.[0-9a-f]{10}\.", ".", x).removeprefix("assets/") for x in re.findall(r'<script src="([^"]+)"', home)
            ] == ["search.js", "filter.js", "print.js"]
    # no choice for a type the list doesn't have, and no filter at all for a list of one type
    assert 'value="for-profit"' not in index_html(people[:2], w)
    assert '<form class="filter"' not in index_html(people[:1], w)
    # the script is served from the site, and only from it
    from landlords import api

    assert "script-src 'self';" in api.CSP and "unsafe-inline" not in api.CSP


def test_a_landlords_page_offers_to_compare_it_at_the_top_and_lists_every_area():
    from landlords.config import load_toml
    from landlords.site import profile_html

    w = load_toml("wording.toml")
    areas = [{"gss": f"E0{i}", "area_name": f"Area {i}", "rented_homes": 1000 - i, "source_files": "s"} for i in range(15)]
    html = profile_html(_page_profile(areas=areas), w)
    top = html.split('<section class="card"')[0]
    assert f'<a href="../../compare/?l=example-housing">{w["card"]["compare_top"]}</a>' in top
    assert "<details class=\"more\"><summary>Show 3 more areas</summary>" in html
    assert all(f"Area {i}" in html for i in range(15))


def test_the_pages_say_what_they_hold_first_and_keep_the_familys_words():
    """The UX audit of 3 December 2026: the small print and "Use it" (Accessibility and Press until 5 December 2026)
    open with a lede; Methodology's lede no longer names a file of code; "If you're named" uses the family's words for
    the unfair route."""
    from landlords.config import load_toml

    pages = load_toml("pages.toml")
    assert pages["small_print"]["short"] and pages["use_it"]["short"]
    routes = next(s for s in pages["named"]["section"] if s["id"] == "routes")["routes"]
    assert [r[2] for r in routes] == ["Tell us what is wrong", "Tell us what’s unfair", "Write a statement"]
    import inspect

    from landlords.site import method_html

    lede = inspect.getsource(method_html).split("<h1>Methodology</h1>")[1].split("</p>")[0]
    assert "This page sets out every step." in lede and "scoring.toml" not in lede


def test_a_councils_page_shows_the_name_tenants_know_and_the_name_it_is_registered_under():
    """docs/DECISIONS.md, 31: Camden Council's page says it is registered as London Borough of Camden Council; a page
    whose name is its registered name less "Limited" says nothing more, and an other name the same as the page's name
    isn't given again as "also known as"."""
    from landlords.config import load_toml
    from landlords.profile import registered_as
    from landlords.site import profile_html

    w = load_toml("wording.toml")
    assert registered_as("Camden Council", "London Borough of Camden Council") == "London Borough of Camden Council"
    assert registered_as("Example Housing", "Example Housing Limited") == ""
    assert registered_as("Royal Borough of Greenwich", "Royal Borough of Greenwich") == ""
    camden = _page_profile(name="Camden Council", type="council", registered_as="London Borough of Camden Council")
    assert ('<h1>Camden Council</h1><p class="sub">Council; registered as London Borough of Camden Council. '
            in profile_html(camden, w))
    assert '<p class="sub">Housing association. ' in profile_html(_page_profile(registered_as=""), w)


def test_the_a_to_z_files_a_london_borough_under_its_boroughs_letter():
    """docs/DECISIONS.md, 31: "Camden Council" under C, and the Royal Borough of Greenwich under G, as "The" is
    left out (decision 28)."""
    from landlords.site_pages import by_letter

    names = ["Royal Borough of Greenwich", "Camden Council", "The Guinness Partnership", "Gateshead Council",
             "Royal Borough of Kensington and Chelsea", "Kingston Council", "Reading Borough Council"]
    letters = by_letter(names, lambda n: n)
    assert letters == {"C": ["Camden Council"],
                       "G": ["Gateshead Council", "Royal Borough of Greenwich", "The Guinness Partnership"],
                       "K": ["Royal Borough of Kensington and Chelsea", "Kingston Council"],
                       "R": ["Reading Borough Council"]}


def test_the_home_page_offers_a_few_landlords_to_try_above_the_list(monkeypatch):
    """docs/DECISIONS.md, 31: one line of plain links (no script) to well-known landlords, above "All landlords" (under
    the search box since 5 December 2026, decision 32); each is a landlord we profile; one whose page is hidden (left
    out of the list) is left out here too."""
    from landlords.config import load_toml
    from landlords.register import landlords
    from landlords.site_pages import index_html

    w = load_toml("wording.toml")
    examples = w["search"]["example_landlords"]
    assert 3 <= len(examples) <= 4
    by_slug = {r["slug"]: r for r in landlords().values() if r.get("slug")}
    types = set()
    for _, slug in examples:
        assert by_slug[slug]["profiled"] == "yes", slug
        types.add(by_slug[slug]["type"])
    assert types == {"council", "housing association"}
    people = [{"name": label, "slug": slug, "type": by_slug[slug]["type"]} for label, slug in examples]
    html = index_html(people, w)
    links = ", ".join(f'<a href="landlords/{slug}/">{label}</a>' for label, slug in examples)
    assert f'<p class="examples">Or try one: {links}</p></div>' in html
    assert html.index('<p class="examples">') < html.index("<h2>All landlords</h2>")
    assert '<a href="landlords/peabody-trust/">' not in index_html([p for p in people if p["slug"] != "peabody-trust"], w)
    assert '<p class="examples">' not in index_html([], w)


def test_the_site_says_first_that_people_can_use_and_quote_it():
    """The owner, 5 December 2026 (docs/DECISIONS.md, 31): the footer's notices open with the permission, and the
    lede of "Use it" (the Press page until decision 32), right after its heading, says to use it and how to credit it."""
    from landlords.config import load_settings, load_toml
    from landlords.site_pages import text_page

    w = load_toml("wording.toml")
    assert w["footer"]["notices"][0].startswith("Quote it, share it, use it: just say where it came from. The code is "
                                                "under AGPL-3.0")
    use = text_page(load_settings(), w, "use_it", {"profiles": "1", "areas": "1", "today": "5 December 2026",
                                                   "example_name": "Abri Group", "example_url": "https://example.org/"},
                    address="use-it/")
    assert ('<h1>Use it</h1><p class="wts-lede">Use it. Quote it, cite it, screenshot it and share it, in print, on air '
            'or online, commercial or not. That’s what it’s for. Just say where it came from: credit Where Landlords '
            'Stand and link to the page.</p><p>Here’s how to cite') in use
    assert "It’s in beta: it’s still being improved." in use


def test_the_home_page_shows_how_new_its_figures_are_beside_the_search_box():
    """Kit 2.8.0's strip for what is newest (wts-live), beside the search box (wts-ask-live): the newest year of the
    tenants' survey and of the Ombudsman's figures that the build read, the day the pages were made, and a link to
    the Status page. Plain HTML: nothing in it moves, and it needs no script (docs/DECISIONS.md, 32)."""
    import re

    from landlords.config import load_toml
    from landlords.site_pages import index_html

    w = load_toml("wording.toml")
    snap = {"built": "2026-12-05T08:00:00+00:00",
            "sources": {"tsm": {"period": "2025/26"}, "ombudsman": {"period": "2025-26"}, "providers": {"period": "current"}}}
    html = index_html([], w, snap)
    strip = re.search(r'<aside class="wts-live" aria-labelledby="live-label">.*?</aside>', html)[0]
    assert '<div class="wts-ask-live lead"><div class="lead-main"><form id="search"' in html
    assert html.index('<form id="search"') < html.index(strip) < html.index('<div class="wts-panel areas-panel">')
    assert ('<li><span class="wts-live__meta">Tenants’ survey</span><span>2025/26, from the Regulator of Social '
            'Housing</span></li><li><span class="wts-live__meta">Complaints</span><span>2025/26, from the Housing '
            "Ombudsman</span></li>") in strip
    assert "These pages were made on 5 December 2026." in strip and '<a href="status/">' in strip
    assert "<script" not in strip
    assert "wts-live" not in index_html([], w) and "wts-live" not in index_html([], w, {})
    # the panel on council areas keeps its words, now with the kit's spine down its edge
    panel = html.split('<div class="wts-panel areas-panel">')[1].split("</div>")[0]
    assert w["search"]["areas_link"] in panel and w["search"]["areas_note"] in panel
    assert w["card"]["refusal"] in panel
    assert '<h1 class="wts-display">Find a landlord</h1>' in html


def test_every_page_says_hello_in_its_source_and_the_site_has_a_humans_txt():
    """The owner, 5 December 2026: a note at the top of every page's source, and /humans.txt."""
    from landlords.config import load_toml
    from landlords.site import hello, humans_txt, page

    w = load_toml("wording.toml")
    note = ("Hello. You’re reading the source of Where Landlords Stand. All of it is at "
            "https://github.com/rj-mitchell/wherelandlordsstand (AGPL-3.0). Made by Rob Mitchell: "
            "https://wheretheystand.uk/about#rob-mitchell. Found a bug, or want to help? admin@wheretheystand.uk")
    assert hello(w) == note
    assert page("T", "", w, depth=1).startswith(f'<!doctype html>\n<html lang="en-GB"><head><meta charset="utf-8">\n<!-- {note} -->\n')
    text = humans_txt(w)
    assert text.startswith("/* TEAM */\nMaker: Rob Mitchell\nLinkedIn: https://www.linkedin.com/in/rj-mitchell\n")
    assert "Source code: https://github.com/rj-mitchell/wherelandlordsstand\n" in text and "{" not in text


def test_the_small_print_holds_the_terms_and_the_accessibility_statement(settings):
    """The family glossary's "The small print" (docs/DECISIONS.md, 32): one plain sentence, a list of its parts, the
    terms at #terms (with "Reusing our work" at #reuse, which the data page's Dataset names) and the accessibility
    statement at #accessibility, with what the two pages said that matters: the licence, the liability line, the
    response times, the known limitations and the testing record."""
    from landlords.config import load_toml
    from landlords.site_pages import small_print_html

    w = load_toml("wording.toml")
    html = small_print_html(settings, w)
    main = html.split('<main id="main" class="wts-wrap">')[1].split("</main>")[0]
    assert main.startswith('<h1>The small print</h1><p class="wts-lede">The short version:')
    assert '<ul class="contents"><li><a href="#terms">Terms</a></li><li><a href="#accessibility">Accessibility</a></li></ul>' in main
    for words in ('<h2 id="terms">Terms</h2>', '<h3 id="reuse">Reusing our work</h3>', '<h2 id="accessibility">',
                  "Creative Commons Attribution 4.0 International licence (CC BY 4.0)", "Open Government Licence v3.0",
                  "We reply within 5 working days, and decide within 20 working days.", "Known limitations",
                  "It was last tested on 5 December 2026.", "the courts of England and Wales have jurisdiction",
                  '<a href="../status/">Status</a>', "Last updated 8 December 2026."):
        assert words in main, words


def test_the_figures_table_says_which_way_the_decent_homes_figure_and_the_counts_run():
    """The Decent Homes row (RP01) is the only banded figure where lower is better, and says so beside its band; the
    counts per 1,000 homes aren't compared, and say how to read them in their names (docs/DECISIONS.md, 36). The
    four band names stay (2)."""
    from landlords.config import load_toml
    from landlords.score import rules
    from landlords.site import measure_band, measure_label

    w = load_toml("wording.toml")
    lower = [m for m, spec in rules()["measures"].items() if spec["better"] == "lower"]
    assert lower == ["RP01"]
    rp01 = {"key": "RP01", "better": "lower", "band": 1, "label": "Homes that don’t meet the Decent Homes Standard"}
    assert measure_band(rp01, w) == "bottom quarter (fewer homes below the standard is better)"
    assert measure_band({**rp01, "band": 4}, w) == "top quarter (fewer homes below the standard is better)"
    assert measure_band({**rp01, "band": None}, w) == ""
    assert measure_band({"key": "TP02", "better": "higher", "band": 2}, w) == "lower middle"
    assert measure_label({"key": "CH01_1", "better": "volume", "label": "First-stage complaints per 1,000 homes"}, w) == (
        "First-stage complaints per 1,000 homes (a high number can mean it’s easy to complain)")
    assert measure_label({"key": "NM01_2", "better": "volume", "label": "Cases"}, w) == (
        "Cases (a high number can mean it’s easy to report)")
    assert measure_label({"key": "TP05", "better": "higher", "label": "Satisfied the home is safe"}, w) == (
        "Satisfied the home is safe")
    volumes = {m[:4] for m, spec in rules()["measures"].items() if spec["better"] == "volume"}
    assert volumes == set(w["bands"]["volume"])                      # every count has its words


def test_a_group_and_its_companies_with_pages_say_which_companies_each_figure_leaves_out():
    """A group whose companies have pages of their own lists them, says which its survey and homes by area leave out,
    and shows their earlier Ombudsman figures by the name in each report, linked; each company's page says it is part
    of the group, and where the group has the Ombudsman's figures for the year and it has none, says so rather than
    suggesting it had too few findings (docs/DECISIONS.md, 37; the overnight audit, A-09)."""
    from landlords.config import load_toml
    from landlords.site import profile_html

    w = load_toml("wording.toml")
    flagship = {"id": "4651", "name": "Flagship Housing", "slug": "flagship-housing"}
    livewest = {"id": "4873", "name": "LiveWest Homes", "slug": "livewest-homes"}
    group = {"parent": None, "subsidiaries": [flagship, livewest], "survey_without": [livewest],
             "areas_without": [flagship, livewest], "ombudsman_without": [], "parent_ombudsman": None}
    earlier = [{"period": "2024-25", "name": "Bromford Housing Association Limited", "_source": "",
                "findings_in_jurisdiction": 86, "maladministration_rate": 0.58},
               {"period": "2024-25", "name": "Flagship Housing Group Limited", "_source": "", "_page": "flagship-housing",
                "findings_in_jurisdiction": 35, "maladministration_rate": 0.51}]
    area = {"gss": "E06000025", "area_name": "South Gloucestershire", "rented_homes": 8561, "basis": "", "source_files": ""}
    html = profile_html(_page_profile(name="Bromford Flagship LiveWest", group=group, areas=[area],
                                      homes={"homes": 71149, "period": "2025/26", "source": ""},
                                      ombudsman={"period": "2025-26", "reports": [], "earlier": earlier}), w)
    assert "This leaves out LiveWest Homes, which publishes its own tenant survey." in html
    assert ("We added up the figures for each company in the group, except Flagship Housing and LiveWest Homes, "
            "which have a page of their own.") in html
    assert '<h2 id="companies">Companies in this group with their own pages</h2>' in html
    assert '<a href="../livewest-homes/">LiveWest Homes</a>' in html
    assert '<td><a href="../flagship-housing/">Flagship Housing Group Limited</a></td>' in html
    assert "<td>Bromford Housing Association Limited</td>" in html

    part = {"parent": {"id": "L4449", "name": "Bromford Flagship LiveWest", "slug": "bromford-flagship-livewest"},
            "subsidiaries": [], "survey_without": [], "areas_without": [], "ombudsman_without": [],
            "parent_ombudsman": {"id": "L4449", "name": "Bromford Flagship LiveWest", "slug": "bromford-flagship-livewest",
                                 "period": "2025-26"}}
    sub = profile_html(_page_profile(name="Flagship Housing", group=part,
                                     ombudsman={"period": "2025-26", "reports": []}), w)
    assert 'Part of <a href="../bromford-flagship-livewest/">Bromford Flagship LiveWest</a>.' in sub
    assert ("The Housing Ombudsman did not publish figures under Flagship Housing’s own name for 2025/26. It published "
            'figures for its group, <a href="../bromford-flagship-livewest/">Bromford Flagship LiveWest</a>.') in sub
    assert "5 or more findings" not in sub


def test_the_safety_checks_list_every_check_that_applies_when_not_all_are_done():
    """Decision 5: "otherwise each check with the published share", a check at 100% too (Birmingham's water checks,
    10,506 of 10,506; the overnight audit)."""
    from landlords.config import load_toml
    from landlords.site import profile_html

    w = load_toml("wording.toml")
    checks = [{"key": "BS01", "label": "gas safety checks", "value": 99.9, "status": ""},
              {"key": "BS04", "label": "water safety (legionella) checks", "value": 100.0, "status": ""},
              {"key": "BS05", "label": "lift safety checks", "value": None, "status": "undefined"}]
    html = profile_html(_page_profile(safety={"year": "2026", "all_done": False, "checks": checks, "source": ""}), w)
    assert "Gas safety checks: done for 99.9% of homes that needed them" in html
    assert "Water safety (legionella) checks: done for 100.0% of homes that needed them" in html
    assert "Lift safety" not in html                                     # doesn't apply


def test_earlier_names_include_a_name_change_the_regulator_records():
    from landlords.profile import _BECAME

    text = ("Bromford Flagship Limited became Bromford Flagship LiveWest Limited 2 February 2026. LiveWest Homes became "
            "a subsidiary 29 January 2026.")
    assert [m.groups() for m in _BECAME.finditer(text)] == [("Bromford Flagship Limited",
                                                             "Bromford Flagship LiveWest Limited")]


def test_a_landlords_page_shows_the_regulators_other_grades_the_survey_size_and_short_meanings():
    """Governance and viability beside the consumer grade, with their dates, for housing associations and for-profits;
    councils' pages say they get the consumer grade only; under the bands, how many tenants answered and the
    landlord's own margin of error, as published; short meanings in <details>; a link to the rights on offers
    (docs/DECISIONS.md, 38; the overnight audit's answers 21 and 22)."""
    from datetime import date

    from landlords.config import load_toml
    from landlords.site import profile_html

    w = load_toml("wording.toml")
    others = [{"standard": "governance", "grade": "G1", "date": date(2025, 10, 29), "source": "", "by": "L1", "by_name": ""},
              {"standard": "viability", "grade": "V2", "date": date(2026, 11, 25), "source": "", "by": "G9",
               "by_name": "Example Group"}]
    p = _page_profile(survey_size={"period": "2025/26", "responses": 2401.0, "margin_of_error": 2.0, "census": False,
                                   "source": ""},
                      ombudsman={"period": "2025-26", "reports": [{"period": "2025-26", "name": "Example", "_source": "",
                                                                   "findings_in_jurisdiction": 316,
                                                                   "maladministration_rate": 0.59,
                                                                   "severe_maladministration": 2}]})
    p["grade"] |= {"others": others}
    p["bands"]["pillars"] = []
    html = profile_html(p, w)
    assert '<h3 id="grade">The regulator’s grade for how it treats tenants</h3>' in html
    assert "How well it is run (governance): G1 in October 2025." in html
    assert "Whether it has enough money to keep going (viability): V2, given to its group, Example Group, in November 2026." in html
    # grade dates as month and year only, as the judgements give them (docs/DECISIONS.md, 40)
    assert "29 October 2025" not in html
    assert ("2,401 tenants answered Example Housing’s 2025/26 survey. Example Housing gives its margin of error as 2 "
            "percentage points") in html
    for key in ("register", "ombudsman", "severe"):
        assert f"<summary>{w['define'][key][0]}</summary>" in html, key
    assert '<a href="../../rights/#offers">Your rights if you’re offered a home</a>' in html
    council = profile_html(_page_profile(type="council"), w)
    assert w["grade"]["council_only"] in council and "governance" not in council


def test_the_data_page_says_what_every_column_of_every_file_holds_and_writes_whole_numbers_as_whole():
    from landlords.config import load_toml
    from landlords.site_pages import columns_html, whole

    w = load_toml("wording.toml")
    files = [("homes-by-area.csv", "landlord_id,gss,rented_homes\n4846,E08000038,210\n", 1),
             ("tenant-surveys.csv", "landlord_id,tenants,responses,margin_of_error\n", 0)]
    html = columns_html(files, w)
    assert '<h3 id="columns-homes-by-area">homes-by-area.csv</h3>' in html
    assert "The council area’s code (GSS)" in html                                   # the file's own meaning of gss
    assert "<caption" in html and "<td></td>" not in html
    assert (whole(210.0), whole(53209.93000000001), whole(0.5), whole("x")) == (210, 53209.93, 0.5, "x")


def test_an_areas_page_can_be_sorted_by_homes_or_by_name_and_never_by_grade():
    from landlords.config import load_toml
    from landlords.site_pages import area_html

    w = load_toml("wording.toml")
    p = {"slug": "abri-group", "name": "Abri Group", "grade": {}, "bands": {}}
    html = area_html({"name": "Leeds", "slug": "leeds", "landlords": [(p, 100, "")], "sources": set()}, w, {})
    assert '<form class="sort wts-noprint" hidden>' in html and 'value="homes" checked' in html and 'value="name"' in html
    assert '<tr role="row" data-name="Abri Group" data-homes="100">' in html
    assert 'value="grade"' not in html


def test_a_link_whose_words_are_its_address_prints_without_it_again():
    """The family kit prints an outside link's address after its words, except where they are the same (kit 2.11.0)."""
    from landlords.site import rich

    assert rich("[wheretheystand.uk](https://wheretheystand.uk/) has more") == (
        '<a href="https://wheretheystand.uk/" class="wts-print-bare">wheretheystand.uk</a> has more')
    assert rich("[how the sites are paid for](https://wheretheystand.uk/donate)") == (
        '<a href="https://wheretheystand.uk/donate">how the sites are paid for</a>')


def test_grade_dates_are_checked_against_each_landlords_judgements(tmp_path):
    """`landlords check` warns where a grade's date doesn't fit the landlord's judgements, and changes nothing
    (docs/DECISIONS.md, 40): a grade dated after the judgement that gives it (Mosscare's governance grade, 26 November
    2026, in its judgement of 25 November), and a consumer grade dated before consumer grading began."""
    from datetime import date

    from landlords.checks import Report, check_grade_dates
    from landlords.config import load_settings
    from landlords.load.common import write_table
    from landlords.load.grades import SCHEMA

    s = load_settings(env={"LANDLORDS_DATA_DIR": str(tmp_path)})
    base = {"name_published": "", "table": "current", "publication_type": "Narrative RJ", "for_profit": False,
            "engagement": "", "explanation": "", "other_landlords": "", "name_change": "", "source_file": "",
            "change": "Based on previous assessment", "publication_date": date(2026, 11, 25)}
    write_table(s, "grades", [
        {**base, "landlord_id": "A", "standard": "governance", "grade": "G1", "grade_date": date(2026, 11, 26)},
        {**base, "landlord_id": "B", "standard": "consumer", "grade": "C1", "grade_date": date(2024, 3, 1)},
        {**base, "landlord_id": "C", "standard": "consumer", "grade": "C2", "grade_date": date(2025, 8, 1)},
    ], SCHEMA)
    rep = Report()
    check_grade_dates(s, rep)
    (c,) = rep.checks
    assert c["level"] == "warn" and c["ok"]
    assert {(r["landlord_id"], r["why"]) for r in c["rows"]} >= {
        ("A", "dated after the judgement that gives it"),
        ("B", "a consumer grade dated before consumer grading began")}
    assert not any(r["landlord_id"] == "C" for r in c["rows"])
    assert "2 consumer" in c["detail"]          # dates on the 1st of a month are counted


def test_every_compared_page_says_how_the_survey_was_done_and_why_it_matters():
    """How a landlord asked its tenants is on every page that compares it, not only where it differs from similar
    landlords, with one sentence on why it matters, checked against the regulator's 2025/26 report (docs/DECISIONS.md,
    40)."""
    from landlords.config import load_toml
    from landlords.site import profile_html

    w = load_toml("wording.toml")
    same = profile_html(_page_profile(survey_note={"method": "telephone", "peer_method": "telephone", "same": True}), w)
    assert "Example Housing asked tenants mostly by telephone, like most similar landlords. " + w["method_note"]["why"] \
        in same
    other = profile_html(_page_profile(survey_note={"method": "postal", "peer_method": "telephone", "same": False}), w)
    assert "Example Housing asked tenants mostly by post. Most similar landlords asked by telephone." in other
    assert w["method_note"]["why"] in other


def test_shared_owners_results_have_a_section_of_their_own_and_are_never_banded():
    """Shared owners' results, loaded and in the CSV, are on the page in a section of their own, as published, with no
    band; a landlord with only shared owners says its results are below (docs/DECISIONS.md, 40)."""
    from landlords.config import load_toml
    from landlords.site import profile_html

    w = load_toml("wording.toml")
    shared = {"period": "2025/26", "source": "", "responses": 637.0, "margin_of_error": 3.5, "figures": [
        {"key": "TP01", "label": "Satisfied with the landlord’s service overall", "unit": "%", "better": "higher",
         "value": 27.6, "status": "value"},
        {"key": "CH01_1", "label": "First-stage complaints per 1,000 homes", "unit": "", "better": "volume",
         "value": 206.4, "status": "value"}]}
    html = profile_html(_page_profile(shared_owners=shared), w)
    section = html.split('<section aria-labelledby="shared">')[1].split("</section>")[0]
    assert '<h2 id="shared">Shared owners, 2025/26</h2>' in section
    assert "Example Housing also asked its shared owners." in section
    assert "637 shared owners answered Example Housing’s 2025/26 survey." in section
    assert "<td class=\"n\">27.6%</td>" in section and "<td class=\"n\">206.4</td>" in section
    assert "quarter" not in section and "meter" not in section                 # never banded
    only = _page_profile(shared_owners=shared, bands={"period": "2025/26", "peer": None, "headline": {"band": None},
                                                       "pillars": [], "other": [], "source": ""})
    html = profile_html(only, w)
    assert "Example Housing’s 2025/26 survey results are for shared owners only." in html
    assert "These are the answers of Example Housing’s shared owners" in html
    assert "There are no tenant survey results" not in html


def test_the_regional_median_is_the_regulators_and_is_context_not_a_rank():
    """Beside overall satisfaction, the regulator's median for landlords in the same region, from its headline report,
    labelled as context and not a rank (docs/DECISIONS.md, 40); none for a landlord in no one region."""
    from landlords.config import load_toml
    from landlords.score import rules
    from landlords.site import profile_html

    w = load_toml("wording.toml")
    spec = rules()["regional_median"]
    # the report's Figure 6, 2025/26, and the regulator's own grouping of regions (its 2024/25 file)
    assert spec["medians"] == {"London": 63.1, "South": 74.4, "North": 76.9, "Midlands": 77.2}
    assert spec["regions"]["East of England"] == "South" and "Mixed" not in spec["regions"]
    html = profile_html(_page_profile(regional_median={"period": "2025/26", "group": "South", "median": 74.4,
                                                       "source": ""}), w)
    assert ("For context, the regulator’s middle figure for overall satisfaction, among landlords with most of their "
            "homes in the South, was 74.4% in 2025/26. This is not a rank.") in html
    assert "middle figure" not in profile_html(_page_profile(regional_median=None), w)


def test_an_areas_page_says_what_share_of_each_landlords_homes_are_there_and_when_two_counts_differ():
    """Research plan of 8 December 2026, L9 (docs/DECISIONS.md, 40)."""
    from landlords.config import load_toml
    from landlords.site_pages import area_html, share

    w = load_toml("wording.toml")
    t = w["area"]
    p = {"id": "L1", "slug": "one-manchester", "name": "One Manchester", "grade": {}, "bands": {},
         "homes": {"homes": 11328}}
    q = {"id": "L2", "slug": "mosscare", "name": "Mosscare", "grade": {}, "bands": {}, "homes": {"homes": 9000}}
    area = {"name": "Manchester", "slug": "manchester", "landlords": [(p, 11566, ""), (q, 4000, "")],
            "sources": set(), "totals": {"L1": 11566, "L2": 8500}}
    html = area_html(area, w, {})
    assert t["share"] in html and t["share_note"] in html
    assert 'data-label="Share of its homes">100%</td>' in html and ">47%</td>" in html
    assert "One Manchester’s own page gives 11,328 homes in all of England, fewer than the 11,566 here." in html
    assert "Mosscare’s own page" not in html
    assert share(1, 1000) == "under 1%" and share(5, 0) == "–"


# Search that finds what people type, topics, and guesses that are never matches (docs/DECISIONS.md, 40: the research
# plan of 8 December 2026, L6, L8 and L10)


def _search(names: list[dict], *queries: str) -> list[dict]:
    """search.js's ``search`` on each query, run by node."""
    import json
    import shutil
    import subprocess
    from pathlib import Path

    if not shutil.which("node"):
        import pytest

        pytest.skip("node not installed")
    js = Path(__file__).parents[1] / "src/landlords/static/search.js"
    script = (f"global.window={{}};global.document={{getElementById(){{return null}}}};require({json.dumps(str(js))});"
              f"const n={json.dumps(names)};console.log(JSON.stringify({json.dumps(list(queries))}.map((q) => "
              "{ const r = window.WLS.search(n, q); return Object.fromEntries(Object.entries(r).map(([k, v]) => "
              "[k, Array.isArray(v) ? v.map((e) => e.n) : v])); })))")
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


MESSY = [
    {"n": "Cornerstone Housing", "s": "cornerstone", "k": ["cornerstone housing"], "t": "", "a": []},
    {"n": "Paragon Asra Housing", "s": "paragon-asra", "k": ["pa housing", "paragon asra housing"], "t": "", "a": []},
    {"n": "Peabody Trust", "s": "peabody-trust", "k": ["peabody trust"], "t": "", "a": []},
    {"n": "Sanctuary Housing Association", "s": "sanctuary", "k": ["sanctuary", "sanctuary housing"], "t": "", "a": []},
    {"n": "Lewisham Council", "s": "lewisham-council", "k": ["lewisham council", "london borough of lewisham"], "t": "", "a": []},
    {"n": "One Vision Housing", "s": "one-vision", "k": ["one vision housing"], "t": "", "a": []},
    {"n": "One Housing Group Limited", "k": ["one housing"], "s": "riverside", "g": "The Riverside Group", "r": "now"},
    {"n": "Pal Homes Limited", "k": ["pal homes"], "z": 1},
]


def test_search_never_matches_in_the_middle_of_a_word_or_by_two_letters():
    one, pa, pal = _search(MESSY, "one", "pa", "pal")
    assert "Cornerstone Housing" not in one["covered"]                  # "one" is the end of "Cornerstone"
    assert pa["covered"] == ["Paragon Asra Housing"]                     # only through its short name, "PA Housing"
    assert pa["small"] == [] and pal["small"] == ["Pal Homes Limited"]   # "pa" is not the start of "Pal"


def test_search_accepts_a_trailing_s_and_lists_a_better_matching_company_first():
    plural, owner, one = _search(MESSY, "Peabodys", "Peabody's", "One Housing")
    assert plural["covered"] == owner["covered"] == ["Peabody Trust"]
    assert one["part"] == ["One Housing Group Limited"] and one["partFirst"] is True


def test_similar_names_and_suggestions_are_never_matches_and_never_small():
    lewisham, sanctury, nobody = _search(MESSY, "Lewisham Homes", "Sanctury", "Nobody At All")
    assert lewisham["covered"] == [] and lewisham["similar"] == ["Lewisham Council"]
    assert sanctury["covered"] == [] and sanctury["suggest"] == ["Sanctuary Housing Association"]
    assert sanctury["small"] == [] and nobody["suggest"] == nobody["similar"] == []
    # a guess is only for a name with a page, never one we know only as small
    assert _search(MESSY, "Pal Hoes")[0]["suggest"] == []


def test_the_search_page_offers_did_you_mean_and_similar_names_and_still_logs_the_miss():
    from landlords.config import load_toml

    s = load_toml("wording.toml")["search"]
    r = _run_search_page(MESSY, "Sanctury")
    assert r["items"][0] == s["suggest"].replace("{names}", '<a href="landlords/sanctuary/">Sanctuary Housing Association</a>')
    assert r["status"] == s["found_suggest"] and r["posts"] == [{"q": "Sanctury"}]
    assert "fewer than 1,000" not in "".join(r["items"])
    r = _run_search_page(MESSY, "Lewisham Homes")
    assert r["items"][:2] == [s["similar"], '<a href="landlords/lewisham-council/">Lewisham Council</a>']
    assert r["status"] == s["found_similar"] and r["posts"] == [{"q": "Lewisham Homes"}]


def test_a_topic_gets_a_short_answer_with_the_rights_page_and_names_still_match():
    from landlords.config import load_toml

    w = load_toml("wording.toml")
    s = w["search"]
    topics = w["search_topics"]["topic"]
    assert {"repairs", "damp", "mould", "complaints", "service charge", "shared ownership", "rent increase"} <= {
        x for t in topics for x in t["words"]}
    ids = {r["id"] for r in load_toml("rights.toml")["section"]}
    assert all(set(t["rights"]) <= ids for t in topics)
    r = _run_search_page(MESSY, "damp")
    damp = next(t for t in topics if "damp" in t["words"])
    assert r["items"][0].startswith(damp["text"]) and '<a href="rights/#hazards">' in r["items"][0]
    assert s["topic_name"] in r["items"][0] and r["items"][0].endswith(f'<button class="clear">{s["clear"]}</button>')
    assert r["status"] == s["found_topic"] and r["posts"] == [] and len(r["items"]) == 1
    # a name still matches as before, under the note
    r = _run_search_page([*MESSY, {"n": "Repairs Homes", "s": "repairs-homes", "k": ["repairs homes"], "t": "", "a": []}], "Repairs")
    assert r["items"][1].startswith('<a href="landlords/repairs-homes/">') and r["status"] == s["found_one"]


def test_search_finds_a_landlord_by_its_earlier_names_and_without_association():
    from landlords.config import load_toml
    from landlords.site_pages import names_json

    profiles = [{**SEARCH_PROFILES[0], "name": "Hyde Housing Association", "legal_name": "Hyde Housing Association Limited",
                 "formerly": ["Old Name Homes Limited"]}]
    names = names_json(profiles, SEARCH_REGISTER, [], load_toml("wording.toml"))
    assert {"old name homes", "hyde", "hyde housing"} <= set(names[0]["k"])
