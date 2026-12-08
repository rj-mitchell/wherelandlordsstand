"""Checks on the real data. Skipped unless the files have been fetched and loaded (`landlords fetch`, `load`)."""

import re
from pathlib import Path

import pytest

from landlords import checks
from landlords.config import load_settings

settings = load_settings()
pytestmark = pytest.mark.skipif(not (settings.staging_dir / "tsm.parquet").exists(),
                                reason="data not fetched and loaded")


@pytest.fixture(autouse=True)
def register_dir(tmp_path, monkeypatch):
    """As on the server (the Dockerfile sets it), a refreshed register goes to a folder of its own. Without it the
    weekly update rewrote data_static/ in the repository: that changed code_version() between two updates, so the
    second built again whenever the regulator's register had changed since the copy in the repository, and later
    tests and runs read a register that the pages had not been built from."""
    monkeypatch.setenv("LANDLORDS_REGISTER_DIR", str(tmp_path / "register"))
    (tmp_path / "register").mkdir()


@pytest.fixture(scope="module")
def report():
    return {c["name"]: c for c in checks.run(settings)["checks"]}


def test_reconciles_to_published_figures(report):
    for name, c in report.items():
        if "2024/25" in name or "2025-26" in name or "2025/26" in name:
            assert c["ok"], f"{name}: {c['detail']}"


def test_register_is_sound(report):
    for name in ("aliases point to known landlords and kinds", "no alias points to two landlords",
                 "slugs are unique", "no published slug has disappeared",
                 "every profiled landlord has a name, slug and type"):
        assert report[name]["ok"], report[name]["detail"]


def test_every_row_with_a_code_has_a_landlord(report):
    for table in ("tsm", "tsm_coverage", "grades", "stock_area", "providers"):
        c = report[f"every {table} row has a landlord"]
        assert c["ok"], c["detail"]


SITE = settings.data_dir / "site"


@pytest.mark.skipif(not (SITE / "index.html").exists(), reason="pages not built (`landlords build`)")
def test_landlords_that_stopped_reporting_say_who_reports_now():
    """data_static/reporting.csv: each row names a profiled landlord with no results of its own in the latest year,
    and the landlord now reporting for it (except "small") has a page, which the sentence links to."""
    import csv

    import duckdb

    from landlords.config import STATIC_DIR

    with open(STATIC_DIR / "reporting.csv", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    with open(STATIC_DIR / "landlords.csv", encoding="utf-8") as fh:
        reg = {r["id"]: r for r in csv.DictReader(fh)}
    latest = duckdb.sql(f"select max(period) from '{settings.staging_dir / 'tsm_coverage.parquet'}'").fetchall()[0][0]
    reported = {r[0] for r in duckdb.sql(f"select landlord_id from '{settings.staging_dir / 'tsm_coverage.parquet'}' "
                                        f"where period = '{latest}'").fetchall()}
    assert rows
    for r in rows:
        assert reg[r["landlord_id"]]["profiled"] == "yes", r
        assert r["landlord_id"] not in reported, f"{r['landlord_id']} has results of its own for {latest}"
        assert r["reason"] in ("group", "other", "small"), r
        assert r["evidence"], r
        if r["reason"] != "small":
            assert reg[r["reported_by"]]["slug"] and r["reported_by"] in reported, r


@pytest.mark.skipif(not (SITE / "index.html").exists(), reason="pages not built (`landlords build`)")
def test_search_never_calls_a_large_landlord_or_a_covered_groups_company_small():
    """18 November 2026: search said 48 companies the regulator lists as Large (Clarion Housing Association, Aster
    Communities, Jigsaw Homes North …) had fewer than 1,000 homes, and ALMOs' names found nothing or only that."""
    import json

    from landlords.load.common import read_table
    from landlords.register import landlord_name, landlords, normalise

    names = json.loads((SITE / "names.json").read_text())
    by_name = {e["n"]: e for e in names if e.get("g") or not e.get("s")}     # the landlords without a page
    size = {g["landlord_id"]: g["size"] for g in read_table(settings, "groups")}
    owner = {o["landlord_id"]: o["profile_id"] for o in read_table(settings, "owners")}
    reg = {lid: r for lid, r in landlords().items() if r["status"] == "active" and r["profiled"] != "yes"}
    for lid, r in reg.items():
        e = by_name[landlord_name(r["legal_name"])]
        if owner.get(lid):
            assert "z" not in e and e["r"] == "part" and e["s"], (lid, e)
        if size.get(lid) == "Large":
            assert "z" not in e, (lid, e)
    assert by_name["Clarion Housing Association Limited"]["s"] == "clarion-housing-group"
    almos = {"St Leger Homes": "city-of-doncaster-council", "Berneslai Homes": "barnsley-metropolitan-borough-council",
             "Derby Homes": "derby-city-council", "Stockport Homes": "stockport-metropolitan-borough-council",
             "Nottingham City Homes": "nottingham-city-council", "Solihull Community Housing":
             "solihull-metropolitan-borough-council", "Wolverhampton Homes": "city-of-wolverhampton-council"}
    for alias, slug in almos.items():
        assert any(e.get("s") == slug and not e.get("g") and normalise(alias) in e["k"] for e in names), alias


def test_pages_are_small_self_contained_and_carry_the_warning():
    from landlords.config import load_toml

    refusal = load_toml("wording.toml")["card"]["refusal"].replace("'", "&#x27;")
    pages = list((SITE / "landlords").glob("*/index.html"))
    assert len(pages) >= 360
    for path in pages:
        text = path.read_text()
        assert len(text.encode()) < 100 * 1024, path
        assert refusal in text, path
        # readable without JavaScript, nothing third-party: the one script element is structured data for search
        # engines, which browsers never run
        assert "<script" not in re.sub(r'<script type="application/ld\+json">.*?</script>', "", text), path
        # nothing loaded from another site (a canonical link names this page's own address; it loads nothing)
        assert not re.search(r'<link(?![^>]*rel="canonical")[^>]+href="https?:', text), path
        assert not re.search(r'src="https?:', text), path
        assert 'id="sources"' in text, path                      # every page lists its sources
        for ref in re.findall(r'href="#source-(\d+)"', text):    # every figure's link goes to a listed file
            assert f'id="source-{ref}"' in text, (path, ref)


@pytest.mark.skipif(not (SITE / "index.html").exists(), reason="pages not built (`landlords build`)")
def test_every_page_carries_the_family_binding():
    """The Where They Stand family's binding (docs/DESIGN.md): the endorsement under the name, the footer shelf with
    the charity's line and every sister site, the kit's icons and link card, headings in Source Serif 4, and the
    footer's links in the family's order (kit 2.5.0: the kit's base, column, skip link and footer, and the site's
    cloth on <body>; kit 2.8.0: the phase tag beside the name, the footer's new pages and the maker's credit)."""
    from landlords.site import FAMILY

    footer = (FAMILY / "footer.html").read_text()
    independence = re.search(r'<p class="wts-foot__notices">([^<]*?) <!-- wts:notices -->', footer)[1]
    labels = re.findall(r'<li><a href="[^"]*">([^<]+)</a></li>', footer)
    assert labels == ["About", "Methodology", "Use it", "Corrections", "Privacy", "The small print", "Status",
                      "Source code"]
    pages = sorted(SITE.rglob("*.html"))
    assert len(pages) > 600
    for path in pages:
        text = path.read_text()
        assert '<body class="wts-base wts-headings wts-cloth--landlords"><a class="wts-skip" href="#main">' in text, path
        assert '<main id="main" class="wts-wrap">' in text and '<div class="wts-foot">' in text, path
        assert '<a class="wts-endorse" href="https://wheretheystand.uk/">' in text, path
        assert '<nav class="wts-shelf"' in text and "applying to register as a charity in England and Wales" in text
        for site in ("wherempsstand.com", "wherecouncilsstand.com", "wherecountriesstand.com", "wherelivesstand.com"):
            assert f'href="https://{site}/"' in text, (path, site)
        assert 'rel="apple-touch-icon"' in text and 'property="og:image"' in text, path
        assert 'name="theme-color" content="#40484D"' in text, path
        assert "/family/" not in text, path                         # every kit file at its address under assets/
        assert independence in text and "<!-- wts:notices -->" not in text, path
        # the owner's sentence on reuse first, then the licence sentence (docs/DECISIONS.md, 31)
        assert f"{independence} Quote it, share it, use it: just say where it came from. The code is under" in text, path
        assert ('<span class="wts-phase-tag__word">Beta</span><span class="wts-visually-hidden">. This site is still '
                'being improved. Report a problem</span>') in text, path
        assert "wts-phase\"" not in text and 'class="wts-phase ' not in text, path      # the old strip is gone
        assert '<p class="wts-foot__maker">Made by <a href="https://wheretheystand.uk/about#rob-mitchell">' in text, path
        assert "<!-- Hello. You’re reading the source of Where Landlords Stand." in text, path
        found = [text.find(f">{label}</a></li>") for label in labels]
        assert all(i > 0 for i in found) and found == sorted(found), (path, found)
    assert (SITE / "favicon.ico").is_file()
    profile = (SITE / "landlords" / "abri-group" / "index.html").read_text()
    assert '<link rel="canonical" href="https://wherelandlordsstand.com/landlords/abri-group/">' in profile


@pytest.mark.skipif(not (SITE / "index.html").exists(), reason="pages not built (`landlords build`)")
def test_every_page_title_but_the_home_pages_ends_with_the_sites_name():
    """The owner's choice (docs/DECISIONS.md, 28): "| Where Landlords Stand" at the end of every title, however long;
    the home page's is the family glossary's line for the site."""
    from html import unescape

    for path in SITE.rglob("*.html"):
        title = unescape(re.search(r"<title>(.*?)</title>", path.read_text())[1])
        if path == SITE / "index.html":
            assert title == "Where Landlords Stand: social landlords in England compared"
        else:
            assert title.endswith(" | Where Landlords Stand") and title.count("Where Landlords Stand") == 1, path


@pytest.mark.skipif(not (SITE / "index.html").exists(), reason="pages not built (`landlords build`)")
def test_names_are_shown_tidied_at_the_addresses_made_from_the_published_names():
    """docs/DECISIONS.md, 28: "Bristol, City of" is shown as "Bristol", at /areas/bristol-city-of/ as before; the
    downloads keep the publishers' names."""
    areas = (SITE / "areas" / "index.html").read_text()
    for slug, name in (("bristol-city-of", "Bristol"), ("herefordshire-county-of", "Herefordshire"),
                       ("kingston-upon-hull-city-of", "Kingston upon Hull"), ("st-helens", "St Helens"),
                       ("king-s-lynn-and-west-norfolk", "King’s Lynn and West Norfolk")):
        assert f'<h1 id="area">{name}</h1>' in (SITE / "areas" / slug / "index.html").read_text()
        assert f'<a href="{slug}/">{name}</a>' in areas
    assert not re.search(r", (?:City|County) of<|St\. |'", re.sub(r"<[^>]*>", "<", areas))
    assert areas.index(">King’s Lynn and West Norfolk<") < areas.index(">Kingston upon Hull<")
    mosscare = (SITE / "landlords" / "mosscare-st-vincent-s-housing-group" / "index.html").read_text()
    assert "<h1>Mosscare St Vincent’s Housing Group</h1>" in mosscare
    assert "Bristol, City of" in (SITE / "data" / "homes-by-area.csv").read_text()


@pytest.mark.skipif(not (SITE / "index.html").exists(), reason="pages not built (`landlords build`)")
def test_london_boroughs_are_shown_as_their_tenants_know_them_and_found_by_their_registered_names():
    """docs/DECISIONS.md, 31: "Camden Council" under C on the home page, at the address it always had, its page saying
    it is registered as London Borough of Camden Council; search finds it by either name; no landlord in the A to Z is
    named "London Borough of" or has "Council" twice."""
    import json

    from landlords.register import normalise

    home = (SITE / "index.html").read_text()
    c = re.search(r'<h3 id="letter-c">C</h3><ul class="az">(.*?)</ul>', home)[1]
    g = re.search(r'<h3 id="letter-g">G</h3><ul class="az">(.*?)</ul>', home)[1]
    h = re.search(r'<h3 id="letter-h">H</h3><ul class="az">(.*?)</ul>', home)[1]
    assert '<a href="landlords/london-borough-of-camden-council/">Camden Council</a>' in c
    assert '<a href="landlords/royal-borough-of-greenwich/">Royal Borough of Greenwich</a>' in g
    for name in ("Hackney Council", "Haringey Council", "Havering Council", "Hammersmith and Fulham Council"):
        assert f">{name}</a>" in h, name
    shown = re.findall(r'<li data-type="[^"]*"><a href="landlords/[^"]+/">([^<]+)</a>', home)
    assert len(shown) >= 360 and "Westminster City Council" in shown and "Kingston Council" in shown
    assert not [n for n in shown if "London Borough" in n or n.count("Council") > 1]
    camden = (SITE / "landlords" / "london-borough-of-camden-council" / "index.html").read_text()
    assert '<h1>Camden Council</h1><p class="sub">Council; registered as London Borough of Camden Council. ' in camden
    names = json.loads((SITE / "names.json").read_text())
    entry = next(e for e in names if e.get("s") == "london-borough-of-camden-council" and not e.get("g"))
    assert entry["n"] == "Camden Council" and "Camden Council" not in entry["a"]
    assert {normalise("Camden Council"), normalise("London Borough of Camden Council")} <= set(entry["k"])
    hackney = next(e for e in names if e.get("s") == "london-borough-of-hackney" and not e.get("g"))
    assert normalise("London Borough of Hackney") in hackney["k"]


@pytest.mark.skipif(not (SITE / "index.html").exists(), reason="pages not built (`landlords build`)")
def test_only_the_home_page_the_lists_of_areas_and_compare_load_scripts_and_each_from_the_site():
    """README, "How it works": a landlord's page loads no script; the list of areas loads the filter (filter.js), each
    area's page its sorting (sort.js), the home page search and the filter, and compare its own (docs/DECISIONS.md, 28
    and 38)."""
    def scripts(path):
        found = re.findall(r'<script src="((?:\.\./)*)assets/([a-z]+)\.[0-9a-f]{10}\.js" defer></script>', path.read_text())
        assert all((SITE / "assets").glob(f"{name}.*.js") for _, name in found), path
        return [name for _, name in found]

    # and the kit's print.js after them, on every page that loads a script (the kit's "Printing", kit 2.11.0)
    assert scripts(SITE / "index.html") == ["search", "filter", "print"]
    assert scripts(SITE / "areas" / "index.html") == ["filter", "print"]
    assert scripts(SITE / "compare" / "index.html") == ["search", "compare", "print"]
    for path in (SITE / "areas").glob("*/index.html"):
        assert scripts(path) == ["sort", "print"], path
        assert '<form class="sort wts-noprint" hidden>' in path.read_text()
    for path in (SITE / "landlords").glob("*/index.html"):
        assert "<script" not in re.sub(r'<script type="application/ld\+json">.*?</script>', "", path.read_text()), path
    home = (SITE / "index.html").read_text()
    assert len(re.findall(r'<li data-type="(?:council|housing association|for-profit)"><a href="landlords/', home)) >= 360
    hidden = '<form class="filter wts-noprint" hidden '
    assert hidden in home and hidden in (SITE / "areas" / "index.html").read_text()


@pytest.mark.skipif(not (SITE / "index.html").exists(), reason="pages not built (`landlords build`)")
def test_area_pages_link_to_the_council_on_where_councils_stand_where_it_is_covered():
    from landlords.sisters import councils_covered

    covered = councils_covered(settings)
    linked = 0
    for path in (SITE / "areas").glob("*/index.html"):
        text = path.read_text()
        links = set(re.findall(r'href="https://wherecouncilsstand\.com/councils/(E\d{8})"', text))
        assert links <= set(covered), path
        linked += bool(links)
    assert linked > 200


@pytest.mark.skipif(not (settings.staging_dir / "scores.parquet").exists(), reason="data not scored")
def test_the_launch_switch(tmp_path):
    import dataclasses
    import json

    from landlords import site
    from landlords.site_pages import CC_BY, OGL

    def build(**site_cfg):
        raw = {**settings.raw, "site": {**settings.section("site"), **site_cfg}}
        s = dataclasses.replace(settings, raw=raw)
        out = tmp_path / str(len(list(tmp_path.iterdir())))
        site.build(s, out)
        return out

    test = build(launched=False)
    page = (test / "landlords" / "abri-group" / "index.html").read_text()
    assert 'name="robots" content="noindex"' in page
    assert "Disallow: /\n" in (test / "robots.txt").read_text() and not (test / "sitemap.xml").exists()

    with pytest.raises(RuntimeError, match="url"):
        build(launched=True, url="")

    live = build(launched=True, url="https://example.org")
    page = (live / "landlords" / "abri-group" / "index.html").read_text()
    assert "noindex" not in page
    assert "Sitemap: https://example.org/sitemap.xml" in (live / "robots.txt").read_text()
    assert "<loc>https://example.org/landlords/abri-group/</loc>" in (live / "sitemap.xml").read_text()
    sitemap = (live / "sitemap.xml").read_text()
    assert "<loc>https://example.org/named/</loc>" in sitemap   # "If you're named"
    # the day each page last changed; none for the pages that change with every build
    assert re.search(r"<loc>https://example.org/landlords/abri-group/</loc><lastmod>\d{4}-\d\d-\d\d</lastmod>", sitemap)
    assert "<url><loc>https://example.org/status/</loc></url>" in sitemap and "thanks.html" not in sitemap
    for thanks in ("corrections/thanks.html", "named/thanks.html"):
        assert '<meta name="robots" content="noindex">' in (live / thanks).read_text(), thanks
    # structured data for search engines, at the site's own address
    assert '"@type":"WebSite"' in (live / "index.html").read_text()
    assert '"item":"https://example.org/landlords/abri-group/"' in page
    assert '"item":"https://example.org/areas/leeds/"' in (live / "areas" / "leeds" / "index.html").read_text()
    data = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',
                                (live / "data" / "index.html").read_text())[1])
    # the small print's "Reusing our work", which gives each part's licence
    assert data["license"] == "https://example.org/small-print/#reuse"
    licences = {d["name"]: d.get("license") for d in data["distribution"]}
    assert licences == {"landlords.csv": OGL, "bands.csv": CC_BY, "tenant-satisfaction-measures.csv": OGL,
                        "tenant-surveys.csv": OGL, "ombudsman.csv": None, "regulatory-judgements.csv": OGL, "homes-by-area.csv": CC_BY}
    site.build(settings, settings.data_dir / "site")  # put the test-version pages back


@pytest.mark.skipif(not (SITE / "index.html").exists(), reason="pages not built (`landlords build`)")
def test_with_measurement_off_no_page_names_measure_js_or_google():
    """The measurement switch ships off (docs/DECISIONS.md, 20): the built pages carry nothing of it but the kit's inert
    data-wts-conversion attributes, and no measure.js is among the built files."""
    assert settings.section("ads").get("measurement") is False
    for path in sorted(SITE.rglob("*.html")):
        text = path.read_text()
        assert not re.search(r"measure\.[0-9a-f]{10}\.js|googletagmanager|data-wts-measure-open", text), path
    assert not list((SITE / "assets").glob("measure.*.js"))
    assert 'data-wts-conversion="download"' in (SITE / "data" / "index.html").read_text()
    assert 'data-wts-conversion="source_opened"' in (SITE / "landlords" / "abri-group" / "index.html").read_text()


def assert_no_kit_privacy_file(root: Path) -> None:
    """No file of a build is the family kit's privacy folder's (config/privacy/), by name or by content, and none says
    the draft notice's "NNNNNNN": the folder is read as the privacy page is built and is never at a public address
    (docs/DECISIONS.md, 35)."""
    import hashlib

    from landlords.config import CONFIG_DIR

    kit = {hashlib.sha256(p.read_bytes()).hexdigest() for p in (CONFIG_DIR / "privacy").rglob("*") if p.is_file()}
    assert len(kit) >= 12
    for path in (p for p in root.rglob("*") if p.is_file()):
        content = path.read_bytes()
        assert path.name != "privacy.json" and hashlib.sha256(content).hexdigest() not in kit, path
        assert b"NNNNNNN" not in content, path
    assert not (root / "privacy" / "measurement").exists() and not (root / "config").exists()
    assert sorted(p.name for p in (root / "privacy").iterdir()) == ["index.html"]
    assert sorted(p.name for p in (root / "family").iterdir()) == ["VERSION"]


@pytest.mark.skipif(not (SITE / "index.html").exists(), reason="pages not built (`landlords build`)")
def test_the_built_site_holds_none_of_the_kits_privacy_folder():
    """The pages as built, with measurement off as it ships: the privacy page has the kit's blocks in it, and the
    folder they were read from is nowhere in the build."""
    assert settings.section("ads").get("measurement") is False
    assert_no_kit_privacy_file(SITE)
    privacy = (SITE / "privacy" / "index.html").read_text()
    assert "<h2>Data controller</h2><p>Where Landlords Stand is a Where They Stand project." in privacy
    assert 'id="measurement"' not in privacy


@pytest.mark.skipif(not (settings.staging_dir / "scores.parquet").exists(), reason="data not scored")
def test_the_measurement_switch_on_every_real_page(tmp_path, monkeypatch):
    import dataclasses
    import json

    from landlords import site, site_pages
    from landlords.config import load_kit_privacy, load_toml

    def wording(name):
        w = load_toml(name)
        if name == "wording.toml":   # the notice as the owner finishes it before turning measurement on: its date
            w["privacy_measurement"] = {**w["privacy_measurement"], "updated": "Last updated 1 March 2027."}
        return w

    # and the charity number, which is in the family kit's blocks since kit 2.9.0 (docs/DECISIONS.md, 35)
    kit = json.loads(json.dumps(load_kit_privacy()).replace("NNNNNNN", "1234567"))
    monkeypatch.setattr(site, "load_toml", wording)
    monkeypatch.setattr(site_pages, "load_kit_privacy", lambda: kit)
    raw = {**settings.raw, "ads": {"measurement": True, "tag": "AW-123456789"}}
    out = tmp_path / "on"
    try:
        site.build(dataclasses.replace(settings, raw=raw), out)
        pages = sorted(out.rglob("*.html"))
        assert len(pages) > 600
        # relative to the page, or from the root on the 404 page, which is served at any address
        script = re.compile(r'<script src="(/|(?:\.\./)*)assets/measure\.[0-9a-f]{10}\.js" data-tag="AW-123456789" '
                            r'data-privacy="\1privacy/" data-measures="[a-z_ ]+" defer></script>')
        for path in pages:
            text = path.read_text()
            assert script.search(text.split("</head>")[0]), path
            assert "data-wts-measure-open>Measurement choices</a>" in text, path
        assert 'id="measurement"' in (out / "privacy" / "index.html").read_text()
        assert "(charity number 1234567)" in (out / "privacy" / "index.html").read_text()
        assert len(list((out / "assets").glob("measure.*.js"))) == 1
        # with measurement on too, the kit's privacy folder is read and never copied
        assert_no_kit_privacy_file(out)
    finally:
        monkeypatch.undo()
        site.build(settings, settings.data_dir / "site")  # put the test-version pages back


@pytest.mark.skipif(not (settings.raw_dir / "tsm").exists(), reason="data not fetched")
def test_the_weekly_update_publishes_the_first_pages_and_asks_for_the_rest(tmp_path, monkeypatch):
    """Once pages are live, new ones wait for the owner's approval, whether or not the launch switch is on
    (docs/DECISIONS.md, 12)."""
    import dataclasses
    import shutil

    from landlords import publish
    from landlords.state import open_state

    data = tmp_path / "data"
    shutil.copytree(settings.raw_dir, data / "raw")
    shutil.copytree(settings.staging_dir, data / "staging", ignore=shutil.ignore_patterns("*.part"))
    s = dataclasses.replace(settings, data_dir=data)

    first = publish.update(s, fetch=False, notify=False)
    assert first["build"] and "first pages" in first["published"] and publish.current(s) == first["build"]

    again = publish.update(s, fetch=False, notify=False)
    assert again["build"] is None                                   # nothing new: no new pages

    # Where Councils Stand can't be reached: the last good copy of its list is kept, and nothing is new
    import httpx

    from landlords import fetch as fetch_
    from landlords import sisters

    monkeypatch.setattr(fetch_, "run", lambda settings: [])          # no publisher is asked either
    from landlords import tribunal

    monkeypatch.setattr(tribunal, "fetch", lambda settings: tribunal.Run())  # nor GOV.UK for tribunal decisions
    if not (data / "staging" / "fetch-report.json").exists():
        (data / "staging" / "fetch-report.json").write_text("{}")

    def unreachable(url, **kw):
        raise httpx.ConnectError("Where Councils Stand can't be reached")

    monkeypatch.setattr(httpx, "get", unreachable)
    offline = publish.update(s, notify=False)
    assert offline["build"] is None and "ConnectError" in offline["sister_councils"]["error"]
    assert offline["sister_councils"]["kept"] == len(sisters.councils_covered(s)) > 300

    assert not s.section("site").get("launched")
    monkeypatch.setattr(publish, "code_version", lambda: "a-new-version")
    asked = publish.update(s, fetch=False, notify=False)            # a new version of the site, before launch
    assert asked["build"] and asked["approval"] and publish.current(s) == first["build"]   # waits for approval
    with open_state(s).connect() as db:
        [(build,)] = [tuple(row) for row in db.execute("select build from approvals")]
    assert build == asked["build"]

    # a change in the councils Where Councils Stand covers is something new: the pages are built again, and wait
    codes = sorted(sisters.councils_covered(s))
    assert sisters.refresh(s, fetch=lambda _: {"councils": [{"gss": c, "name": c, "loaded": True} for c in codes[1:]]})
    moved = publish.update(s, fetch=False, notify=False)
    assert moved["build"] and moved["approval"] and publish.current(s) == first["build"]

    launched = dataclasses.replace(s, raw={**s.raw, "site": {**s.section("site"), "launched": True,
                                                             "url": "https://example.org"}})
    after = publish.update(launched, fetch=False, notify=True)      # launching is enough for new pages, which wait too
    assert after["build"] and publish.current(s) == first["build"]
    assert after["email"].startswith("queued") and after["needs_attention"] == bool(after["checks_failed"])
    [letter] = (data / "outbox").glob("*.txt")                      # for the server's mail.sh (deploy/send-mail.sh)
    # to the owner: the settings name no address, and the server's mail.sh knows whose it is (docs/DECISIONS.md, 34)
    assert letter.read_text().startswith("To: owner\nSubject: Where Landlords Stand: new pages")
    assert "https://example.org/admin/approve/" in letter.read_text()

    from landlords import notify

    monkeypatch.setattr(notify, "send", lambda *a, **k: "not sent: the outbox is full")
    monkeypatch.setattr(publish, "code_version", lambda: "another-version")
    unsent = publish.update(launched, fetch=False, notify=True)
    assert unsent["needs_attention"] and "not sent" in unsent["approval"]   # nobody would hear: the update fails


@pytest.mark.skipif(not (settings.staging_dir / "scores.parquet").exists(), reason="data not scored")
def test_a_hidden_landlord_is_hidden_in_the_real_pages_and_put_back_exactly(tmp_path):
    """Hiding a landlord while a concern about it is decided (src/landlords/hiding.py; docs/DECISIONS.md, 17), on
    the real pages: build, hide, build again while it is hidden, show it again, build. Its page shows the note; it is
    in no list, table, search entry or download; a build made meanwhile hides it the same way; and showing it again
    puts every file back to the byte."""
    import dataclasses
    import json
    import shutil

    from landlords import hiding, site
    from landlords.replies import open_replies

    def tree(root) -> dict:
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*"))
                if p.is_file() and p.name != "status.json"}             # status.json holds the time of the build

    data = tmp_path / "data"
    shutil.copytree(settings.staging_dir, data / "staging", ignore=shutil.ignore_patterns("*.part"))
    s = dataclasses.replace(settings, data_dir=data)
    out = data / "site"
    site.build(s, out)
    before = tree(out)
    replies = open_replies(s)
    note = "We are checking a figure on this page."
    replies.hide("https://wherelandlordsstand.com/landlords/abri-group/", note)
    assert hiding.refresh(s)["pages_changed"] > 40
    hidden = tree(out)
    own = hidden["landlords/abri-group/index.html"].decode()
    assert f"<h1>Abri Group</h1><p>This page is hidden while a concern about it is decided.</p><p>{note}</p></main>" in own
    assert "<!--statements:" not in own and "Before you bid" not in own and "%" not in own.split("<main")[1].split(
        "</main>")[0]                           # no figure of its own is left on it
    [abri] = [e for e in json.loads(before["names.json"]) if e.get("s") == "abri-group" and not e.get("g")]
    assert "abri-group" not in hidden["names.json"].decode() and "data/landlords/abri-group.json" not in hidden
    lid = next(line.split(",")[0] for line in before["data/landlords.csv"].decode().splitlines()
               if "landlords/abri-group/" in line)
    for name, text in hidden.items():
        if name.startswith(("areas/", "data/")) or name in ("index.html", "names.json", "sitemap.xml"):
            assert b"abri-group" not in text and b"Abri Group" not in text, name
        if name.endswith(".csv"):
            assert not [line for line in text.decode().splitlines() if line.split(",")[0] == lid], name
    # its own entry and those of the companies in its group, which link to its page
    gone = sum(e.get("s") == "abri-group" for e in json.loads(before["names.json"]))
    assert len(json.loads(before["names.json"])) - len(json.loads(hidden["names.json"])) == gone and abri["n"]
    assert b"362 social landlords" in hidden["index.html"] and b"363 social landlords" in before["index.html"]
    # what an edit cannot reach, and docs/OPERATIONS.md says so: another landlord's page that names it (a merger), and
    # "Use it", which counts it and gives it as the example
    still = sorted(name for name, text in hidden.items() if name.endswith(".html") and b"Abri" in text)
    assert still == ["landlords/abri-group/index.html", "landlords/octavia-housing/index.html", "use-it/index.html"]
    assert hidden["landlords/octavia-housing/index.html"] == before["landlords/octavia-housing/index.html"]

    site.build(s, out)                          # new pages, built while it is hidden: hidden in them the same way
    assert tree(out) == hidden
    replies.unhide("landlords/abri-group/")
    hiding.refresh(s)
    assert tree(out) == before                  # put back, to the byte
    assert not (data / "hidden-originals").exists()
    site.build(s, out)
    assert tree(out) == before


@pytest.mark.skipif(not (settings.staging_dir / "scores.parquet").exists(), reason="data not scored")
def test_a_published_statement_is_built_into_its_pages_and_nowhere_else(tmp_path):
    """The right of reply (src/landlords/statements.py; docs/DECISIONS.md, 15): a statement published before a build
    is in the pages it builds, beside its item and on the landlord's own page, and never in the search, the compare
    page's data, the downloads or the status page's data."""
    import dataclasses
    import shutil

    from landlords import site
    from landlords.replies import beside, open_replies

    data = tmp_path / "data"
    shutil.copytree(settings.staging_dir, data / "staging", ignore=shutil.ignore_patterns("*.part"))
    s = dataclasses.replace(settings, data_dir=data)
    site.build(s, data / "site")                # a statement can only be sent about a page that is on the site
    replies = open_replies(s)
    phrase = "A phrase only this statement uses, about our tenant survey."
    for page, part in (("landlords/abri-group/", "bands"), ("areas/birmingham/", "")):
        sid = replies.submit(name="Jane Example", role="Chief executive", item=beside(page, part), text=phrase,
                             link="", email="j@example.org")
        replies.publish(sid, checked="test", about=None if part else "birmingham-city-council")
    out = tmp_path / "site"
    assert site.build(s, out)["statements"] == 3
    abri = (out / "landlords" / "abri-group" / "index.html").read_text()
    assert re.search(r'<h3 id="bands">.*?<div class="statement".*?' + re.escape(phrase), abri, re.S)
    assert phrase in (out / "areas" / "birmingham" / "index.html").read_text()
    assert phrase in (out / "landlords" / "birmingham-city-council" / "index.html").read_text()
    assert "<script" not in re.sub(r'<script type="application/ld\+json">.*?</script>', "", abri) and len(abri.encode()) < 100 * 1024
    # never in the page's title, description or link card, and in an element that asks search engines not to quote it
    assert phrase not in abri.split("</head>")[0] and abri.count("data-nosnippet") == abri.count('class="statement"')
    for path in out.rglob("*"):
        if path.is_file() and path.suffix in (".json", ".csv", ".xml", ".txt"):
            assert "only this statement uses" not in path.read_text(errors="ignore"), path
    site.build(settings, settings.data_dir / "site")  # put the test-version pages back


@pytest.mark.skipif(not (SITE / "index.html").exists(), reason="pages not built (`landlords build`)")
def test_links_name_a_pages_folder_never_its_index_html():
    """One address for each page: Google chose "…/index.html" over "…/" for several pages while the links named
    index.html (19 November 2026)."""
    for path in SITE.rglob("*.html"):
        text = path.read_text()
        assert not re.search(r'href="(?!https?:|mailto:)[^"]*index\.html', text), path
    for js in (SITE / "assets").glob("*.js"):
        assert "index.html" not in js.read_text(), js
