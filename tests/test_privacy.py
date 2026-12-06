"""What the site keeps about a visitor: nothing. And what the charity's nightly check is told: counts and ages only.

The privacy page says the site sets no cookies, keeps no logs of visits, and keeps of a search that found nothing
only the words and the day. The limit on posts counts a visitor by a short hash of their address, held in memory for
about a minute. Moving onto the shared package (wts-core) must change none of that: the site passes it no visitor
code, so the package has nothing of a visitor's to keep."""

from __future__ import annotations

import logging
import sqlite3

import pytest
from fastapi.testclient import TestClient
from wts_core.testing import assert_no_reader_data

from landlords import api
from landlords.state import open_state

ADDRESS = "203.0.113.77"
ADDRESS_6 = "2001:db8:77::77"
SEARCH = "zebrafinch canary nowhere"          # as the site keeps it: already in its normal form
FORM = {"name": "Jane Example", "role": "Chief executive, Example Housing", "page": "landlords/example-housing/",
        "part": "", "text": "Our survey was carried out after a big change.", "link": "https://example.org/results",
        "email": "jane@example-housing.example"}


@pytest.fixture
def site(settings):
    root = settings.data_dir / "site"
    (root / "landlords" / "example-housing").mkdir(parents=True)
    (root / "landlords" / "example-housing" / "index.html").write_text("<h1>Example Housing</h1>")
    (root / "index.html").write_text("<h1>home</h1>")
    return root


def test_nothing_about_a_visitor_is_kept_anywhere(settings, site, caplog):
    caplog.set_level(logging.DEBUG)
    from landlords.register import normalise

    assert normalise(SEARCH) == SEARCH
    client = TestClient(api.create_app(settings, behind_proxy=True))
    for address in (ADDRESS, ADDRESS_6):
        sent_from = {"x-forwarded-for": f"{address}, 10.0.0.1"}
        assert client.post("/api/missed", json={"q": SEARCH}, headers=sent_from).status_code == 200
        assert client.post("/api/corrections", json={"kind": "wrong", "message": "Wrong grade", "email": "a@b.example"},
                           headers=sent_from).status_code == 200
        assert client.post("/api/statements", json=FORM, headers=sent_from).status_code == 200
        assert client.get("/", headers=sent_from).status_code == 200
        for _ in range(12):                                         # and past the limit, which counts them
            client.post("/api/missed", json={"q": "nobody homes"}, headers=sent_from)
    db = open_state(settings)
    lines = [record.getMessage() for record in caplog.records]
    for address in (ADDRESS, ADDRESS_6):
        # the shared package's own check of its tables and of what was logged
        assert_no_reader_data(db, lines, question=SEARCH, address=address, visitor=api.counted_by(address))
    # and the site's own, of everything it wrote: every table, and every file in its data folder
    con = sqlite3.connect(settings.state_db)
    held = {(table, repr(row)) for (table,) in con.execute("select name from sqlite_master where type = 'table'")
            for row in con.execute(f"select * from {table}")}  # noqa: S608 (the database's own table names)
    con.close()
    assert {table for table, row in held if SEARCH in row} == {"missed"}        # the words searched, and the day
    assert [c[1] for c in sqlite3.connect(settings.state_db).execute("pragma table_info(missed)")] == [
        "day", "query", "count"]
    for needle in (ADDRESS, ADDRESS_6, api.counted_by(ADDRESS), api.counted_by(ADDRESS_6), "10.0.0.1"):
        assert not [table for table, row in held if needle in row], needle
        for path in settings.data_dir.rglob("*"):
            if path.is_file():
                assert needle.encode() not in path.read_bytes(), (needle, path)
    # no visitor is counted towards a daily limit either: the package is passed no code, so its table stays empty
    assert sqlite3.connect(settings.state_db).execute("select count(*) from wts_reply_counts").fetchone() == (0,)
    assert "set-cookie" not in client.get("/").headers


def test_with_no_check_token_the_address_is_not_there(settings, site, monkeypatch):
    monkeypatch.delenv("LANDLORDS_CHECK_TOKEN", raising=False)
    client = TestClient(api.create_app(settings))
    missing, check = client.get("/api/no-such-address"), client.get("/api/check")
    assert (check.status_code, check.text) == (missing.status_code, missing.text) and check.status_code == 404
    assert client.get("/api/check", headers={"authorization": "Bearer anything"}).status_code == 404


def test_the_nightly_check_is_told_counts_and_ages_and_nothing_else(settings, site, monkeypatch, tmp_path):
    from wts_core import ops
    from wts_core.testing import FixedClock

    from landlords.state import BACKUPS

    clock = FixedClock("2026-11-13T12:00:00+00:00")
    monkeypatch.setenv("LANDLORDS_CHECK_TOKEN", "the-family-token")
    monkeypatch.setattr(api, "BACKUPS_DIR", tmp_path / "backups")
    client = TestClient(api.create_app(settings, clock=clock))
    assert client.post("/api/statements", json={**FORM, "text": f"A statement about {SEARCH} here."}).status_code == 200
    assert client.post("/api/corrections", json={"kind": "takedown", "message": f"Remove {SEARCH}",
                                                 "email": "reader@example.org"}).status_code == 200
    archive = ops.make_backup(settings.state_db, tmp_path / "backups", BACKUPS, clock=clock)
    assert archive.name == "landlords-state-20261113-120000.sqlite.gz"
    clock.advance(days=3)                                           # Monday 16 November: one working day on

    assert client.get("/api/check").status_code == 401
    wrong = client.get("/api/check", headers={"authorization": "Bearer not-the-token"})
    assert (wrong.status_code, wrong.json()) == (401, {})
    r = client.get("/api/check", headers={"authorization": "Bearer the-family-token"})
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    from wts_core import __version__ as package_version

    assert body["site"] == "landlords" and body["versions"]["package"] == package_version
    # "complaints", since 5 December 2026 (docs/DECISIONS.md, 33): how many of the open reports are complaints about
    # how information is handled, which the law says are acknowledged within 30 days. None yet.
    assert body["waiting"] == {"reports": 1, "statements": 1, "hidden": 0, "oldest_working_days": 1, "complaints": 0}
    assert set(body["backups"]) == {"newest_hours", "offsite_hours", "offsite_ok"}
    assert body["backups"]["offsite_ok"] is None and body["backups"]["newest_hours"] is not None
    # never a word of a report or a statement, a name or an address
    for needle in (SEARCH, "Jane", "example", "reader@", "takedown"):
        assert needle not in r.text, needle
    # two complaints, one of them then closed: the open one is counted, and never a word of either
    from landlords.replies import open_replies

    replies = open_replies(settings, clock=clock)
    for words in ("You kept my address after I asked.", "A second complaint, soon answered."):
        assert client.post("/api/corrections", json={"kind": "data-protection", "message": words,
                                                     "email": "reader@example.org"}).status_code == 200
    replies.close(max(r["id"] for r in replies.reports()), outcome="resolved", note="Answered.")
    r = client.get("/api/check", headers={"authorization": "Bearer the-family-token"})
    assert r.json()["waiting"]["reports"] == 2 and r.json()["waiting"]["complaints"] == 1
    for needle in ("kept my address", "second complaint", "reader@", "example", "data-protection", "Answered"):
        assert needle not in r.text, needle
    # and it is limited like any other address: ten a minute from one visitor
    answers = [client.get("/api/check", headers={"authorization": "Bearer the-family-token"}).status_code
               for _ in range(10)]
    assert answers[-1] == 429 and set(answers) == {200, 429}


def test_the_privacy_page_says_what_the_code_does():
    """The sentences the owner accepted with the shared package's design (wts-core docs/adr/0008, questions 3 and 4),
    and the figures in the code that make them true."""
    import re
    from pathlib import Path

    from landlords.config import load_toml
    from landlords.replies import RULES
    from landlords.site_pages import privacy_notice
    from landlords.state import BACKUPS_KEPT_DAYS

    # the notice as it is shown: the family kit's blocks are in it (docs/DECISIONS.md, 35); these are the site's own
    sections = dict(privacy_notice(load_toml("wording.toml"), measured=False)["sections"])
    assert ("is kept while the statement is waiting or shown, and deleted three months after it is withdrawn, "
            "declined or removed.") in sections["Statements from landlords"]
    assert RULES.email_kept_months == 3
    # "or what you wrote in a report" joined it on 6 December 2026, when a closed report's words gained an end
    # (docs/DECISIONS.md, 34; tests/test_old_reports.py)
    assert sections["Backups"] == ("Backups of the site’s database are kept for up to two months, so a deleted "
                                   "address or search, or what you wrote in a report, can remain in a backup until "
                                   "then. A copy of each nightly backup is kept off site by Backblaze, in Amsterdam, "
                                   "for up to two months.")
    # searches that found nothing: at most 80 characters of the words, kept for 90 days (MISSED_KEPT_DAYS)
    from landlords.state import MISSED_KEPT_DAYS

    assert MISSED_KEPT_DAYS == 90
    # and never a postcode or an address (the owner, 6 December 2026; docs/DECISIONS.md, 36)
    assert ("the words you searched for (up to 80 characters) are sent to us, with the date and nothing else, so we "
            "can add names people look for. Anything that looks like a postcode, or a house number and street, is "
            "never sent, and we wouldn’t keep it if it were. We keep the words for 90 days, then they are deleted "
            "automatically.") in sections["Searches"]
    # one backup a night, and the newest 60 kept off-site (the backups' own figure; 14 on the server): two months.
    # The copy made before the move onto the shared package is deleted at the same age.
    from landlords.state import BACKUPS

    deploy = Path(__file__).parents[1] / "deploy"
    assert re.search(r"^OnCalendar=\*-\*-\* \d\d:\d\d:\d\d UTC$", (deploy / "landlords-backup.timer").read_text(), re.M)
    assert BACKUPS.keep_offsite == BACKUPS_KEPT_DAYS == 60
    named = " ".join(str(x) for section in load_toml("pages.toml")["named"]["section"] for x in section.get("text", []))
    assert ("We keep it while the statement is waiting or shown, and delete it three months after the statement is "
            "withdrawn, declined or removed.") in named
    assert load_toml("wording.toml")["statement"]["email_hint"].endswith("withdrawn, declined or removed.")


def test_the_privacy_page_follows_the_familys_skeleton(monkeypatch):
    """The family glossary's privacy page: the heading, the first sentence, "Last updated" under it, "Data controller"
    with the glossary's sentence, what is kept, "Outside the UK", "Legal basis", "Your rights" and "Complaints". The
    page while measuring has the same sections in the same order, with measurement's own added. The privacy audit of
    2 December 2026 (docs/DECISIONS.md, 25) added Cloudflare's part, hosting, email, transfers, restriction, the right
    to object in a paragraph of its own, and complaints to us first and then the Information Commission.

    Since kit 2.9.0 (docs/DECISIONS.md, 35) "Data controller", the paragraph about Cloudflare, "Outside the UK", "Your
    rights" and "Complaints" are the family kit's blocks, put in as the page is built, so this reads each notice as it
    is shown (``privacy_notice``), where it used to read the wording file. Three things it pinned changed with the
    kit's words and are pinned as they are now: the paragraph about Cloudflare, which is the kit's, with the site's
    own "We do not keep logs of visits." after it; "Outside the UK" while measuring, which gains the kit's sentence
    about Google; and each of the kit's sections is a list of paragraphs."""
    from landlords import site
    from landlords.config import load_toml
    from landlords.site_pages import privacy_html, privacy_notice

    w = load_toml("wording.toml")
    plain, measured = privacy_notice(w, measured=False), privacy_notice(w, measured=True)
    html = privacy_html(w)
    main = html.split('<main id="main" class="wts-wrap">')[1].split("</main>")[0]
    assert main.startswith("<h1>Privacy</h1><p>This site uses no cookies, advertising or tracking, and needs no "
                           'account. This page says what we keep, and for how long.</p><p class="hint">Last updated ')
    assert "<title>Privacy | Where Landlords Stand</title>" in html
    headings = [s[0] for s in plain["sections"]]
    assert headings == ["Data controller", "Cookies and tracking", "Searches", "Reports of mistakes",
                        "Statements from landlords", "Backups", "Visits, hosting and email", "Outside the UK",
                        "Legal basis", "Your rights", "Complaints"]
    assert plain["sections"][0][1] == [
        "Where Landlords Stand is a Where They Stand project. Where They Stand is applying to register as a charity "
        "in England and Wales. Until it is registered, the sites are run by its founder, Rob Mitchell, who is the "
        "data controller for the personal information described here. Once it is registered, the charity will be. "
        "Contact: [admin@wherelandlordsstand.com](mailto:admin@wherelandlordsstand.com)."]
    for version in (plain, measured):
        sections = {s[0]: s[1] for s in version["sections"]}
        rights, objecting = sections["Your rights"]
        for words in ("ask for a copy of information held about you", "corrected or deleted",
                      "ask us to restrict how it is used", "such as the date you sent a report",
                      "(mailto:admin@wherelandlordsstand.com)"):
            assert words in rights, words
        # the right to object, explicitly and separately (UK GDPR Art 21(4)): a paragraph of its own
        assert objecting.startswith("You also have the right to object to our using information about you on the "
                                    "basis of legitimate interests")
        assert "object" not in rights and "ico.org.uk" not in rights + objecting
        assert ("this does not affect measurement made before you withdrew it" in rights) is (version is measured)
        (complaints,) = sections["Complaints"]
        assert complaints.startswith("If you’re unhappy with how we have handled information about you, "
                                     "please tell us first at [admin@wherelandlordsstand.com]")
        assert "We acknowledge every complaint within 30 days" in complaints
        assert complaints.endswith("[Information Commission (the ICO)](https://ico.org.uk/make-a-complaint/).")
        assert "security cookie" in sections["Cookies and tracking"]
        # one address for everything, the owner's choice of 6 December 2026: the controller's, for rights, for complaints
        (controller,) = sections["Data controller"]
        assert controller.endswith("Contact: [admin@wherelandlordsstand.com](mailto:admin@wherelandlordsstand.com).")
        # "Visits, hosting and email": the kit's paragraph about Cloudflare, then the site's own three
        cloudflare, logs, hosting, email = sections["Visits, hosting and email"]
        assert cloudflare.startswith("Cloudflare carries visits to wherelandlordsstand.com to the server, as our "
                                     "processor, to shield the site from floods of automated requests.")
        assert logs == "We do not keep logs of visits."
        assert hosting.startswith("The site runs on a virtual server rented from Hostkey, in a London data centre.")
        assert email.startswith("Email sent to admin@wherelandlordsstand.com passes through Cloudflare’s email routing")
    assert main.count("ico.org.uk") == 1 and "Commissioner" not in main
    assert '<a href="https://ico.org.uk/make-a-complaint/">Information Commission (the ICO)</a>' in main
    # Cloudflare, hosting and email; and the transfers outside the UK, with their safeguards
    for words in ("It sees each request as it passes, including your IP address, possibly outside the UK, under "
                  '<a href="https://www.cloudflare.com/privacypolicy/">Cloudflare’s privacy policy</a>.',
                  "Its analytics and visitor tracking are turned off.",
                  "it may set a short-lived security cookie for that purpose only.</p>"
                  "<p>We do not keep logs of visits.</p>",
                  "virtual server rented from Hostkey, in a London data centre",
                  "passes through Cloudflare’s email routing to the charity’s email account at Google (Gmail).",
                  "UK Extension to the EU–US Data Privacy Framework",
                  '<a href="https://www.cloudflare.com/cloudflare-customer-dpa/">data processing addendum</a>',
                  "kept by Backblaze in the EU (Amsterdam)", "You can ask us for a copy of these safeguards."):
        assert words in main, words
    assert "Anthropic" not in main                                  # the site has no AI
    # links: the report form, "If you're named", and the summary of the charity's policy (it is not published itself)
    assert '<a href="../corrections/#report">report a mistake</a>' in main
    assert '<a href="../named/">If you’re named</a>' in main
    assert '<a href="https://wheretheystand.uk/corrections">Where They Stand’s corrections page</a>' in main
    # the two versions: the same headings in the same order, measurement's one section apart
    assert [s[0] for s in measured["sections"] if len(s) < 3] == headings
    assert [s for s in measured["sections"] if len(s) > 2] == [measured["sections"][2]]
    assert measured["sections"][2][0::2] == ["Measuring visits for Google’s advertising grant", "measurement"]
    same = dict((s[0], s[1]) for s in measured["sections"])
    for heading in ("Statements from landlords", "Backups", "Visits, hosting and email", "Complaints"):
        assert same[heading] == dict(plain["sections"])[heading], heading
    # "Outside the UK" was the same in both until kit 2.9.0: while measuring it now also says where the Google tag's
    # information goes
    google = ("If you accept measurement, what the Google tag sends goes to Google LLC in the United States, under "
              "the same certification. ")
    (outside,), (outside_measured,) = dict(plain["sections"])["Outside the UK"], same["Outside the UK"]
    assert google not in outside and outside_measured == outside.replace("You can ask us", google + "You can ask us")
    assert site.measuring() == ""


def plain_words(paragraph: str) -> str:
    """A paragraph as a reader sees it: its links as their words."""
    import re

    return re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", paragraph)


@pytest.fixture
def drawn(settings, tmp_path, monkeypatch):
    """Each version of the privacy page as the build writes it, and the kit's blocks it was built from: "plain" with
    the measurement switch off, as it ships, and "measurement" with it on. The draft's two placeholders are filled
    for the second, as they will be before the switch is turned on, since the build refuses the draft."""
    import dataclasses
    import json

    from landlords import site, site_pages
    from landlords.config import load_kit_privacy, load_toml

    saved = (site._LAUNCHED, site._SITE, dict(site._ASSETS), site._MEASURE, dict(site._PARTS))
    kit = json.loads(json.dumps(load_kit_privacy()).replace("NNNNNNN", "1234567"))
    monkeypatch.setattr(site_pages, "load_kit_privacy", lambda: kit)
    w = load_toml("wording.toml")
    w["privacy_measurement"] = {**w["privacy_measurement"], "updated": "Last updated 1 March 2027."}
    pages = {}
    for version, on in (("plain", False), ("measurement", True)):
        s = dataclasses.replace(settings, raw={**settings.raw, "ads": {"measurement": on, "tag": "AW-123456789"}})
        site.use_build(s, site.write_assets(tmp_path / version, measure=on), False)
        assert bool(site.measuring()) is on
        html = site_pages.privacy_html(w)
        pages[version] = html.split('<main id="main" class="wts-wrap">')[1].split("</main>")[0]
    yield pages, kit
    site._LAUNCHED, site._SITE, site._ASSETS, site._MEASURE, site._PARTS = saved


def test_each_notice_holds_each_of_the_kits_blocks_once(drawn):
    """The blocks every site of the family shares are the family kit's (kit 2.9.0; docs/DECISIONS.md, 35): each
    notice, as built, has every block of config/privacy/privacy.json for its version, each heading and each paragraph
    once, in the kit's own markup (the folder's HTML files, which say the same as privacy.json), and the wording file
    has no copy of its own left."""
    import re
    from html import unescape

    from landlords.config import CONFIG_DIR

    pages, kit = drawn
    order = {"plain": ["controller", "cloudflare", "outsideUk", "rights", "complaints"],
             "measurement": ["controller", "measurement", "cloudflare", "outsideUk", "rights", "complaints"]}
    files = {"controller": "controller.html", "cloudflare": "cloudflare.html", "outsideUk": "outside-uk.html",
             "rights": "rights.html", "complaints": "complaints.html", "measurement": "measurement.html"}
    wording = (CONFIG_DIR / "wording.toml").read_text()
    for version, main in pages.items():
        blocks = kit[version]
        assert sorted(blocks) == sorted(order[version])
        text = unescape(re.sub(r"<[^>]+>", "", re.sub(r"</(h1|h2|p)>", "\n", main)))
        at = []
        for name in order[version]:
            block = blocks[name]
            if "heading" in block:
                anchor = f' id="{block["id"]}"' if "id" in block else ""
                assert main.count(f"<h2{anchor}>{block['heading']}</h2>") == 1, (version, name)
                assert len(re.findall(rf"<h2[^>]*>{re.escape(block['heading'])}</h2>", main)) == 1, (version, name)
            for paragraph in block["paragraphs"]:
                assert text.count(plain_words(paragraph) + "\n") == 1, (version, name, paragraph)
                # worded in the kit and nowhere here: not the paragraph, nor its first sentence
                assert paragraph.split(". ")[0] not in wording, (version, name, paragraph)
            # the kit's own HTML for the block, as it stands in the folder under its first line (a comment naming
            # the kit), is in the page once, whole
            folder = CONFIG_DIR / "privacy" / ("measurement" if version == "measurement" else "")
            comment, markup = (folder / files[name]).read_text().split("\n", 1)
            assert comment.startswith("<!-- Where They Stand family kit ") and comment.endswith(" -->")
            markup = markup.replace("NNNNNNN", "1234567").replace("\n", "")
            assert main.count(markup) == 1, (version, name)
            at.append(main.index(markup))
        assert at == sorted(at), version                            # and in the places they had
        # the sections of the notice are the wording file's own and the kit's, each once
        headings = re.findall(r"<h2[^>]*>(.*?)</h2>", main)
        assert len(headings) == len(set(headings)) == (11 if version == "plain" else 12), headings
    # what differs between the two: who the controller is, the kit's sentence about Google outside the UK, and
    # withdrawing consent; the paragraph about Cloudflare and "Complaints" are the same in both
    assert "(charity number 1234567)" in pages["measurement"] and "charity number" not in pages["plain"]
    assert "Until it is registered" in pages["plain"] and "Until it is registered" not in pages["measurement"]
    for name in ("cloudflare", "complaints"):
        assert kit["plain"][name] == kit["measurement"][name]
    assert "what the Google tag sends goes to Google LLC" not in pages["plain"]
    # the wording that the kit's replaced is gone from both
    for old in ("Visits pass through Cloudflare, which protects the site.",
                "Cloudflare sees each request as it passes, including your IP address. Its analytics",
                "Google receives this information as an independent controller"):
        assert old not in pages["plain"] + pages["measurement"] and old not in wording, old


def test_the_wording_file_must_name_each_of_the_kits_blocks_once():
    """The build stops, saying why, if a notice leaves out one of the kit's blocks, names one twice, names one the kit
    doesn't have, or puts one in the wrong kind of place: a notice can't go out without a block or with two."""
    from landlords.config import load_kit_privacy, load_toml
    from landlords.site_pages import privacy_sections

    t, blocks = load_toml("wording.toml")["privacy"], load_kit_privacy()["plain"]
    assert [s[0] for s in privacy_sections(t, blocks)][0] == "Data controller"
    own = [s for s in t["sections"] if isinstance(s, list)]
    kit = [s for s in t["sections"] if isinstance(s, dict)]
    assert kit == [{"kit": "controller"}, {"kit": "outsideUk"}, {"kit": "rights"}, {"kit": "complaints"}]
    for sections, why in (
            (own, "must name each of the kit's blocks"),                              # none of them
            ([s for s in t["sections"] if s != {"kit": "rights"}], "must name each"),  # one left out
            ([*t["sections"], {"kit": "complaints"}], "must name each"),              # one twice
            ([*t["sections"], {"kit": "measurement"}], "is no block of"),             # not in this version
            ([*t["sections"], {"kit": "cloudflare"}], "has no heading"),              # a paragraph as a section
            ([*t["sections"], ["More", [{"kit": "rights"}]]], "has a heading")):      # a section as a paragraph
        with pytest.raises(RuntimeError, match=why):
            privacy_sections({**t, "sections": sections}, blocks)
    # the site's own sections come back exactly as the wording file has them
    assert [s for s in privacy_sections(t, blocks) if s in own] == [
        s for s in own if s[0] != "Visits, hosting and email"]


def test_the_kits_privacy_folder_is_never_at_a_public_address(settings, tmp_path, drawn):
    """config/privacy/ is read as the privacy page is built and never copied: the draft notice for when measurement
    is on says "charity number NNNNNNN" and must not be fetched from the running site (docs/DECISIONS.md, 35). The
    build's own step that copies the kit's files writes none of the folder's, with the switch off or on, and the site
    answers none of the addresses it might have had. tests/test_data.py checks the same of the real pages."""
    import hashlib

    from landlords.config import CONFIG_DIR

    folder = CONFIG_DIR / "privacy"
    kit = {hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob("*") if p.is_file()}
    assert b"NNNNNNN" in (folder / "privacy.json").read_bytes() and len(kit) >= 12
    for version in ("plain", "measurement"):                        # the files `drawn` had the build copy
        written = [p for p in (tmp_path / version).rglob("*") if p.is_file()]
        assert len(written) > 10
        for path in written:
            assert path.name != "privacy.json" and hashlib.sha256(path.read_bytes()).hexdigest() not in kit, path
            assert b"NNNNNNN" not in path.read_bytes(), path
    # the notice as it ships, measurement off, served by the site
    pages, _ = drawn
    root = settings.data_dir / "site"
    (root / "privacy").mkdir(parents=True)
    (root / "index.html").write_text("<h1>home</h1>")
    (root / "privacy" / "index.html").write_text(pages["plain"])
    client = TestClient(api.create_app(settings))
    served = client.get("/privacy/")
    assert served.status_code == 200 and "<h2>Data controller</h2>" in served.text
    assert "NNNNNNN" not in served.text and "charity number" not in served.text
    for address in ("/privacy/privacy.json", "/privacy.json", "/config/privacy/privacy.json", "/family/privacy.json",
                    "/assets/privacy.json", "/privacy/controller.html", "/privacy/measurement/controller.html",
                    "/config/privacy/measurement/controller.html", "/family/measurement/controller.html",
                    "/privacy/VERSION", "/../config/privacy/privacy.json", "/privacy/..%2f..%2fconfig/privacy/privacy.json"):
        r = client.get(address)
        assert r.status_code == 404 and "NNNNNNN" not in r.text and "charity number" not in r.text, address


def test_searches_that_found_nothing_are_kept_for_90_days(settings, site, monkeypatch):
    """The privacy page, "Searches": at most 80 characters of the words, with the day, kept for 90 days and then
    deleted by the nightly housekeeping (deploy/landlords-backup.service), which then writes the file out afresh."""
    import json

    from typer.testing import CliRunner
    from wts_core.testing import FixedClock

    from landlords.cli import app
    from landlords.state import State

    clock = FixedClock("2026-12-02T12:00:00+00:00")
    client = TestClient(api.create_app(settings, clock=clock))
    long = "x" * 75 + " homes and more words"
    assert client.post("/api/missed", json={"q": long}).status_code == 200
    con = sqlite3.connect(settings.state_db)
    assert con.execute("select day, query from missed").fetchall() == [("2026-12-02", long[:80])]
    for day in ("2026-09-03", "2026-09-04", "2026-09-05"):          # 90, 89 and 88 days before 2 December
        con.execute("insert into missed (day, query, count) values (?, 'nobody homes', 1)", (day,))
    con.commit()
    db = open_state(settings, clock)
    assert State(db).forget_old_missed() == 1                       # the 91st day: gone
    assert [r[0] for r in con.execute("select day from missed order by day")] == [
        "2026-09-04", "2026-09-05", "2026-12-02"]
    monkeypatch.setattr("landlords.cli.CLOCK", FixedClock("2026-12-04T03:00:00+00:00"))
    result = CliRunner().invoke(app, ["nightly"])                   # two nights on, the nightly housekeeping
    assert result.exit_code == 0, result.output
    assert json.loads(result.output.splitlines()[0])["searches_deleted"] == 2
    assert [r[0] for r in con.execute("select day from missed")] == ["2026-12-02"]
    con.close()
    assert b"nobody homes" not in settings.state_db.read_bytes()   # nor left in the file


def test_a_search_shaped_like_a_postcode_or_an_address_is_never_kept(settings, site, monkeypatch):
    """The owner, 6 December 2026 (docs/DECISIONS.md, 36): search.js never sends words shaped like a postcode or a
    home's address, and the server never keeps them if they come, however they are typed, nor where the postcode
    comes after the 80 characters that are kept. Any kept before then are deleted when the site starts and each
    night, and a second run finds nothing more."""
    import json

    from typer.testing import CliRunner
    from wts_core.testing import FixedClock

    from landlords.cli import app
    from landlords.state import State

    clock = FixedClock("2026-12-06T12:00:00+00:00")
    client = TestClient(api.create_app(settings, clock=clock))
    for q in ("SW1A 1AA", "sw1a1aa", "SW1A", "12 High Street", "Flat 3, 14 Acacia Road", "x" * 85 + " LS1 4AP"):
        r = client.post("/api/missed", json={"q": q})
        assert (r.status_code, r.json()) == (200, {"ok": True, "noted": False}), q
    assert client.post("/api/missed", json={"q": "Nobody Homes"}).json() == {"ok": True, "noted": True}
    con = sqlite3.connect(settings.state_db)
    assert con.execute("select query from missed").fetchall() == [("nobody homes",)]
    # as kept before 6 December 2026, or put back by a restore
    for q in ("sw1a 1aa", "m1", "12 high street", "flat 3", "example homes"):
        con.execute("insert into missed (day, query, count) values ('2026-12-01', ?, 2)", (q,))
    con.commit()
    TestClient(api.create_app(settings, clock=clock))                 # the site starts: they go
    assert sorted(con.execute("select query from missed")) == [("example homes",), ("nobody homes",)]
    db = open_state(settings, clock)
    assert State(db).forget_addresses() == 0                          # nothing more to do
    assert State(db).missed("b33 8th") is False
    con.execute("insert into missed (day, query, count) values ('2026-12-02', '3a avenue', 1)")
    con.commit()
    monkeypatch.setattr("landlords.cli.CLOCK", FixedClock("2026-12-07T03:00:00+00:00"))
    result = CliRunner().invoke(app, ["nightly"])                     # and the nightly housekeeping
    assert result.exit_code == 0, result.output
    assert json.loads(result.output.splitlines()[0])["searches_deleted"] == 1
    assert sorted(con.execute("select query from missed")) == [("example homes",), ("nobody homes",)]
    con.close()
    for gone in (b"sw1a", b"high street", b"3a avenue"):
        assert gone not in settings.state_db.read_bytes(), gone         # nor left in the file


def test_the_privacy_page_says_postcodes_and_addresses_are_never_sent():
    from landlords.config import load_toml
    from landlords.site_pages import privacy_notice

    w = load_toml("wording.toml")
    for measured in (False, True):
        searches = next(x[1] for x in privacy_notice(w, measured=measured)["sections"] if x[0] == "Searches")
        assert "Anything that looks like a postcode, or a house number and street, is never sent" in searches


def test_the_search_box_asks_for_no_personal_details():
    from landlords.config import load_toml
    from landlords.site_pages import index_html

    w = load_toml("wording.toml")
    html = index_html([{"name": "Example Housing", "slug": "example-housing"}], w)
    assert ('<p class="wts-hint" id="q-hint">We cover social landlords in England with 1,000 or more homes. You can use '
            "the name on the advert, a short name or an old name. "
            "Please don’t type personal details, such as your own name or address.</p>") in html
    assert 'aria-describedby="q-hint"' in html
