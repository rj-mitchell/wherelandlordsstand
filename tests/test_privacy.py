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
        "email": "jane@example-housing.org.uk"}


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
        assert client.post("/api/corrections", json={"kind": "wrong", "message": "Wrong grade", "email": "a@b.org"},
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
    assert body["waiting"] == {"reports": 1, "statements": 1, "hidden": 0, "oldest_working_days": 1}
    assert set(body["backups"]) == {"newest_hours", "offsite_hours", "offsite_ok"}
    assert body["backups"]["offsite_ok"] is None and body["backups"]["newest_hours"] is not None
    # never a word of a report or a statement, a name or an address
    for needle in (SEARCH, "Jane", "example", "reader@", "takedown"):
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
    from landlords.state import BACKUPS_KEPT_DAYS

    sections = dict(load_toml("wording.toml")["privacy"]["sections"])
    assert ("is kept while the statement is waiting or shown, and deleted three months after it is withdrawn, "
            "declined or removed.") in sections["Statements from landlords"]
    assert RULES.email_kept_months == 3
    assert sections["Backups"] == ("Backups of the site’s database are kept for up to two months, so a deleted "
                                   "address can remain in a backup until then.")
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
    with the glossary's sentence, what is kept, "Your rights" and the Information Commissioner's Office. The page
    while measuring has the same sections in the same order, with measurement's own added."""
    from landlords import site
    from landlords.config import load_toml
    from landlords.site_pages import privacy_html

    w = load_toml("wording.toml")
    plain, measured = w["privacy"], w["privacy_measurement"]
    html = privacy_html(w)
    main = html.split('<main id="main" class="wts-wrap">')[1].split("</main>")[0]
    assert main.startswith("<h1>Privacy</h1><p>This site uses no cookies, advertising or tracking, and needs no "
                           'account. This page says what we keep, and for how long.</p><p class="hint">Last updated ')
    assert "<title>Privacy | Where Landlords Stand</title>" in html
    headings = [s[0] for s in plain["sections"]]
    assert headings[0] == "Data controller" and headings[-1] == "Your rights"
    assert plain["sections"][0][1].startswith(
        "Where Landlords Stand is a Where They Stand project. Where They Stand is applying to register as a charity "
        "in England and Wales. Until it is registered, the sites are run by its founder, Rob Mitchell, who is the "
        "data controller for the personal information described here. Once it is registered, the charity will be.")
    rights = plain["sections"][-1][1]
    for words in ("ask for a copy of information held about you", "corrected or deleted", "object to its use",
                  "(mailto:admin@wherelandlordsstand.com)", "(https://ico.org.uk/make-a-complaint/)"):
        assert words in rights and words in measured["sections"][-1][1], words
    assert '<a href="https://ico.org.uk/make-a-complaint/">Information Commissioner’s Office</a>' in main
    # the two versions: the same headings in the same order, measurement's one section apart
    assert [s[0] for s in measured["sections"] if len(s) < 3] == headings
    same = dict((s[0], s[1]) for s in measured["sections"])
    for heading in ("Statements from landlords", "Backups", "Visits"):
        assert same[heading] == dict(plain["sections"])[heading], heading
    assert site.measuring() == ""
