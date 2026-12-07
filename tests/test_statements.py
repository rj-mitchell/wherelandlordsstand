"""Statements in a landlord's own words, beside what the site says about it: the right of reply (the charity's
impartiality policy, section 7.2; docs/DECISIONS.md, 15). The Where They Stand sites' shared package keeps them and
their rules (wts-core, ``wts_core.replies``); what this site passes to it is in src/landlords/replies.py, and how a
statement is shown on the pages in src/landlords/statements.py."""

import json
import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner
from wts_core.replies import Item
from wts_core.testing import FixedClock

from landlords import statements as st
from landlords.api import create_app
from landlords.config import load_toml
from landlords.replies import PARTS, Items, open_replies, report_kind
from landlords.statements import slot

W = load_toml("wording.toml")
WORDS = "Our survey was carried out after a big change to our repairs service, and we have published newer results."
FORM = {"name": "Jane Example", "role": "Chief executive, Example Housing", "page": "landlords/example-housing/",
        "part": "", "text": WORDS, "link": "https://example.org/results", "email": "jane@example-housing.example"}


def landlord_page(slug: str, name: str, parts=PARTS) -> str:
    """A landlord's page as the build writes it, cut down to its slots: one beside each part of the card, one after."""
    card = "".join(f'<section><h3 id="{p}">{p}</h3><p>Our words.</p>{slot(p)}</section>' for p in parts)
    return f'<h1>{name}</h1><section class="card">{card}</section>{slot("page")}<h2>Figures</h2>'


@pytest.fixture
def site(settings):
    """data/site with two landlords' pages and an area's page, and the files that hold the published figures."""
    root = settings.data_dir / "site"
    for slug, name, parts in (("example-housing", "Example Housing", PARTS),
                              ("example-council", "Example Council", ("grade", "bands", "ombudsman"))):
        (root / "landlords" / slug).mkdir(parents=True)
        (root / "landlords" / slug / "index.html").write_text(landlord_page(slug, name, parts))
    (root / "areas" / "leeds").mkdir(parents=True)
    from landlords.site_pages import area_html

    p = {"slug": "example-council", "name": "Example Council", "grade": {"grade": "C2"}, "bands": {}}
    (root / "areas" / "leeds" / "index.html").write_text(
        area_html({"name": "Leeds", "slug": "leeds", "landlords": [(p, 1000, "")], "sources": set()}, W, {}))
    (root / "index.html").write_text("<h1>home</h1>")
    (root / "names.json").write_text(json.dumps([{"n": "Example Housing", "s": "example-housing"}]))
    (root / "data" / "landlords").mkdir(parents=True)
    (root / "data" / "landlords.csv").write_text("landlord_id,name\nL1,Example Housing\n")
    (root / "data" / "landlords" / "example-housing.json").write_text('{"name":"Example Housing"}')
    return root


@pytest.fixture
def client(settings, site):
    return TestClient(create_app(settings))


@pytest.fixture
def state(settings):
    """Reports and statements as the owner's commands and the endpoints see them."""
    return open_replies(settings)


def post(client, **fields):
    return client.post("/api/statements", data={**FORM, **fields}, follow_redirects=False)


# Sending one: the checks


def test_a_statement_from_the_form_is_kept_as_pending(client, state):
    r = post(client)
    assert r.status_code == 303 and r.headers["location"] == "/named/thanks.html"
    [s] = state.statements()
    assert (s["status"], s["item"], s["part"], s["about"]) == ("pending", "landlords/example-housing/", "",
                                                                "example-housing")
    assert (s["name"], s["role"], s["text"], s["email"]) == (FORM["name"], FORM["role"], WORDS, FORM["email"])
    assert state.log(s["id"])[0]["action"] == "received"


def test_up_to_150_words(client, state):
    assert post(client, text=" ".join(["word"] * 150)).status_code == 303
    r = post(client, text=" ".join(["word"] * 151))
    assert r.status_code == 400 and "up to 150 words. This one is 151" in r.text
    assert "word word" in r.text                      # their words are given back to copy, escaped
    assert len(state.statements()) == 1


@pytest.mark.parametrize("field, value, says", [
    ("name", "", "the name"), ("role", " ", "your role"), ("text", "", "write the statement"),
    ("email", "", "email address"), ("email", "not-an-address", "email address"),
    ("page", "", "address of a page"), ("page", "https://example.org/landlords/example-housing/", "address of a page"),
    ("page", "/compare/", "address of a page"), ("page", "landlords/nobody-at-all/", "couldn't find that page"),
    ("link", "javascript:alert(1)", "full web address"), ("link", "https://example.org/a b", "full web address"),
])
def test_what_is_needed(client, state, field, value, says):
    r = client.post("/api/statements", json={**FORM, field: value})
    assert r.status_code == 400 and says in r.json()["error"]
    assert state.statements() == []


def test_what_is_too_long_is_refused_never_cut_to_fit(client, state):
    """A statement is published as written or declined, never edited (the policy, 7.2): so one longer than a limit
    is refused, with words for the sender, where it used to be cut at the limit and kept."""
    long = " ".join(["extraordinarily"] * 140)                    # within 150 words, but 2,239 characters
    r = post(client, text=long)
    assert r.status_code == 400 and "A statement can be up to 2,000 characters. This one is 2,239." in r.text
    assert f">{long}</textarea>" in r.text                       # given back whole, to copy and shorten
    for field, value, says in (
            ("text", long, "A statement can be up to 2,000 characters. This one is 2,239."),
            ("name", "N" * 121, "Your name can be up to 120 characters. This one is 121."),
            ("role", "R" * 201, "Your role can be up to 200 characters. This one is 201."),
            ("link", "https://example.org/" + "a" * 281, "The link to the record can be up to 300 characters. This "
                                                         "one is 301."),
            ("email", "a" * 189 + "@example.org", "Please give an email address, so we can confirm who the statement "
                                                  "is from.")):
        r = client.post("/api/statements", json={**FORM, field: value})
        assert r.status_code == 400 and r.json() == {"ok": False, "error": says}, field
    assert state.statements() == []


def test_what_is_just_within_the_limits_is_kept_as_written(client, state):
    words = ["a" * 20] + ["b" * 19] * 99                           # 100 words; 2,000 characters with a space between
    exact = {"name": "N" * 120, "role": "R" * 200, "text": " ".join(words),
             "link": "https://example.org/" + "a" * 280, "email": "a" * 188 + "@example.org"}
    assert [len(v) for v in exact.values()] == [120, 200, 2000, 300, 200]
    assert client.post("/api/statements", json={**FORM, **exact}).status_code == 200
    # a browser sends each line break as two characters: they are counted as one, as its own limit counts them
    assert post(client, text="\r\n".join(words)).status_code == 303
    two, one = state.statements()                                  # the newest first
    assert {k: one[k] for k in exact} == exact
    assert two["text"] == "\n".join(words)


def test_more_than_the_form_can_take_is_refused_unread(client, state):
    r = post(client, text="word " * 5000)                          # 150 words would fit many times over
    assert r.status_code == 400 and "What you sent is too long. A statement can be up to 150 words." in r.text
    assert "Back to the form" in r.text and "<textarea" not in r.text
    r = client.post("/api/statements", json={**FORM, "text": "word " * 5000})
    assert r.status_code == 400 and r.json() == {"ok": False, "error": "What you sent is too long. A statement can be "
                                                                       "up to 150 words."}
    assert state.statements() == []


@pytest.mark.parametrize("body", [b"{not json", b'["a", "list"]', b'"words"', b"\xff\xfe"])
def test_a_json_body_that_cannot_be_read_is_refused_like_any_other(client, state, body):
    r = client.post("/api/statements", content=body, headers={"content-type": "application/json"})
    assert r.status_code == 400
    assert r.json() == {"ok": False, "error": "We couldn't read what was sent. Please send it again."}
    assert state.statements() == []


def test_the_page_can_be_given_in_any_of_the_ways_people_copy_it(settings):
    from landlords.replies import beside

    def item(address: str, part: str = "") -> Item:
        return Items(settings).resolve(beside(address, part))

    for address in ("https://wherelandlordsstand.com/landlords/example-housing/",
                    "https://www.wherelandlordsstand.com/landlords/example-housing/index.html",
                    "wherelandlordsstand.com/landlords/example-housing", "/landlords/example-housing/"):
        assert item(address) == Item("landlords/example-housing/", "example-housing", ""), address
    assert item("https://wherelandlordsstand.com/landlords/example-housing/#bands") == Item(
        "landlords/example-housing/", "example-housing", "bands")
    assert item("landlords/example-housing/#figures").part == ""           # not a part of the card: after it
    assert item("landlords/example-housing/", "safety").part == "safety"
    assert item("landlords/example-housing/#bands", "safety").part == "safety"   # the form's own field comes first
    assert item("landlords/example-housing/#bands", "figures").part == ""
    assert item("https://wherelandlordsstand.com/areas/leeds/", "grade") == Item("areas/leeds/", None, "")


def test_the_hidden_field_robots_fill_in_keeps_nothing(client, state):
    r = post(client, website="https://spam.example")
    assert r.status_code == 303 and r.headers["location"] == "/named/thanks.html"
    assert state.statements() == []


# The owner's commands


def run(*args) -> tuple[int, str]:
    from landlords.cli import app

    r = CliRunner().invoke(app, ["statements", *args])
    return r.exit_code, r.output


def test_the_owner_lists_publishes_updates_and_withdraws(client, state, site, tmp_path):
    post(client)
    post(client, page="https://wherelandlordsstand.com/areas/leeds/", name="Sam Officer",
         role="Head of housing, Example Council")
    code, out = run("list")
    assert code == 0 and [json.loads(x)["id"] for x in out.splitlines()] == [2, 1]      # the newest first
    assert run()[1] == out                                              # with no command: those waiting, too

    assert run("publish", "1")[0] == 2                                  # how was the sender confirmed?
    note = "replied from the landlord's own address, 14 Nov"
    code, out = run("publish", "1", "--checked", note)
    assert code == 0 and json.loads(out)["status"] == "published"
    # the note is kept for good, in the log, so it holds no email address: the sender's is deleted three months
    # after a statement is withdrawn, declined or removed
    assert state.log(1)[1]["note"] == note and json.loads(run("show", "1")[1].splitlines()[0])["checked"] == note
    page = (site / "landlords" / "example-housing" / "index.html").read_text()
    assert "Statement from Jane Example, " in page                     # on the site at once

    code, out = run("publish", "2", "--checked", "phoned the council")
    assert code == 1 and "say whom it speaks for" in out               # an area's page: which landlord?
    code, out = run("publish", "2", "--checked", "phoned", "--landlord", "nobody")
    assert code == 1 and out == "Not done: no landlord's page landlords/nobody/ on the site\n"
    assert run("publish", "2", "--checked", "phoned the council", "--landlord", "example-council")[0] == 0
    assert "Statement from Sam Officer" in (site / "areas" / "leeds" / "index.html").read_text()
    assert "Statement from Sam Officer" in (site / "landlords" / "example-council" / "index.html").read_text()

    words = tmp_path / "new.txt"
    words.write_text("Our newer results are published every quarter on our website.")
    assert run("update", "1", "--text-file", str(words), "--reason", "the author's new version")[0] == 0
    assert "every quarter" in (site / "landlords" / "example-housing" / "index.html").read_text()
    assert state.statement(1)["updated_at"]
    assert state.log(1)[2]["previous"] == {"text": WORDS}               # the words it replaced are kept in the log
    words.write_text(" ".join(["word"] * 151))
    assert run("update", "1", "--text-file", str(words))[0] == 1       # an update keeps to the rules too

    words.write_text(" ".join(["extraordinarily"] * 140))
    code, out = run("update", "1", "--text-file", str(words))          # and is never cut to fit either
    assert code == 1 and "Not done: A statement can be up to 2,000 characters. This one is 2,239." in out
    assert run("update", "1", "--name", "N" * 121)[0] == 1
    assert run("update", "1", "--role", "R" * 201)[0] == 1
    assert run("update", "1", "--link", "https://example.org/" + "a" * 281)[0] == 1
    assert state.statement(1)["text"] == "Our newer results are published every quarter on our website."
    assert (state.statement(1)["name"], state.statement(1)["link"]) == (FORM["name"], FORM["link"])

    code, out = run("withdraw", "1")                                    # why?
    assert code == 1 and out == "Not done: say why it is withdrawn (--reason), for the log\n"
    assert run("withdraw", "1", "--reason", "withdrawn by the author")[0] == 0
    assert "Statement from" not in (site / "landlords" / "example-housing" / "index.html").read_text()
    assert run("publish", "1", "--checked", "again")[0] == 1           # only a pending one can be published

    code, out = run("log", "1")
    assert [json.loads(x)["action"] for x in out.splitlines()] == ["received", "published", "updated", "withdrawn"]
    code, out = run("list", "--all")
    assert [json.loads(x)["status"] for x in out.splitlines()] == ["published", "withdrawn"]
    code, out = run("remove", "2", "--reason", "it names a tenant")     # it broke the rules: removed, and said so
    assert code == 0 and json.loads(out) | {"email": ""} == {
        "id": 2, "status": "removed", "name": "Sam Officer", "page": "areas/leeds/", "part": "", "email": "",
        "landlord": "example-council", "pages_changed": 2, "shown": 0}
    assert "Statement from" not in (site / "areas" / "leeds" / "index.html").read_text()


def test_the_owner_declines_with_reasons(client, state, site):
    post(client)
    assert run("decline", "1")[0] == 2
    assert run("decline", "1", "--reason", "it is about a tenant")[0] == 0
    s = state.statement(1)
    assert (s["status"], s["reason"]) == ("declined", "it is about a tenant") and s["closed_at"]
    assert "Statement from" not in (site / "landlords" / "example-housing" / "index.html").read_text()
    assert run("list")[1] == ""                                        # nothing waiting


def test_a_statement_cannot_be_published_for_a_landlord_whose_page_has_gone(client, state, site):
    """A landlord's page can go between a statement being sent and being decided (a merger, say). A statement is
    shown on its landlord's own page, so it is not published for a landlord that has none: the one its page named,
    or the one the owner names. The shared package looks at the item again before publishing (since 0.2.0), through
    ``replies.Items.shown``; both shapes of the command refuse."""
    import shutil

    post(client, page="landlords/example-council/")                 # 1: its landlord is known from the page
    post(client, page="areas/leeds/")                               # 2: about an area's page: the owner says which
    post(client, page="areas/leeds/")                               # 3: the same, its landlord named earlier
    state.update(3, about="example-council")
    shutil.rmtree(site / "landlords" / "example-council")
    # the statement's own page has gone: said in the package's words
    own = ("Not done: statement 1 is beside landlords/example-council/, which is no longer shown on the site: "
           "decline the statement, saying why, or put the item back first\n")
    # the landlord the owner names has no page: said in the words the site has always used
    named = "Not done: no landlord's page landlords/example-council/ on the site\n"
    # the landlord named earlier has no page now: the site's words, after the package's
    stored = ("Not done: statement 3 is beside areas/leeds/, which cannot be shown: no landlord's page "
              "landlords/example-council/ on the site\n")
    for typed, says in ((("publish", "1", "--checked", "letter"), own), (("--publish", "1", "--checked", "letter"), own),
                        (("publish", "2", "--checked", "letter", "--landlord", "example-council"), named),
                        (("--publish", "2", "--checked", "letter", "--landlord", "example-council"), named),
                        (("publish", "3", "--checked", "letter"), stored),
                        (("--publish", "3", "--checked", "letter"), stored)):
        assert run(*typed) == (1, says), typed
    assert [(s["id"], s["status"], s["published_at"]) for s in state.statements()] == [
        (3, "pending", None), (2, "pending", None), (1, "pending", None)]     # nothing was published
    assert [entry["action"] for entry in state.log(1)] == ["received"]
    assert "Statement from" not in (site / "areas" / "leeds" / "index.html").read_text()
    # the page is back (or the owner names a landlord that has one): published as usual
    (site / "landlords" / "example-council").mkdir()
    (site / "landlords" / "example-council" / "index.html").write_text(landlord_page("example-council", "E"))
    assert run("publish", "1", "--checked", "letter")[0] == 0
    assert run("--publish", "2", "--checked", "letter", "--landlord", "example-housing")[0] == 0
    assert run("publish", "3", "--checked", "letter")[0] == 0
    assert [s["status"] for s in state.statements()] == ["published", "published", "published"]


def test_with_nothing_waiting_the_count_says_so_plainly(client, state, site):
    """`landlords waiting` prints one JSON object: with nothing waiting there is no oldest, and it says null."""
    from landlords.cli import app

    result = CliRunner().invoke(app, ["waiting"])
    assert (result.exit_code, json.loads(result.output)) == (
        0, {"reports": 0, "statements": 0, "oldest_working_days": None, "hidden": 0})
    assert "None" not in result.output
    post(client)
    assert json.loads(CliRunner().invoke(app, ["waiting"]).output)["statements"] == 1
    assert "tidy-replies" not in CliRunner().invoke(app, ["--help"]).output      # this site's `nightly` does that
    assert "would-lapse" not in CliRunner().invoke(app, ["--help"]).output       # and its `lapsing` this


def test_the_commands_are_built_without_a_warning():
    """wts-core 0.3.0 tells the site's `changed` what kind of change it was, and warns, when the commands are built,
    of a callback that takes the row alone (it must take the kind from 0.4.0). The site's takes the kind."""
    import importlib
    import warnings

    import landlords.cli

    with warnings.catch_warnings():
        warnings.simplefilter("error")
        importlib.reload(landlords.cli)


def test_the_way_the_commands_were_typed_before_still_works(client, state, site, tmp_path):
    """`landlords statements --publish 1 --checked "..."`, one command with an option for each action, was the shape
    before the shared commands. It still works for now, and prints what the new commands print."""
    for _ in range(3):
        post(client)
    assert [json.loads(x)["id"] for x in run()[1].splitlines()] == [3, 2, 1]
    assert run("--publish", "1")[0] == 1                               # how was the sender confirmed?
    code, out = run("--publish", "1", "--checked", "phoned the office")
    assert code == 0 and json.loads(out) == {
        "id": 1, "status": "published", "name": "Jane Example", "page": "landlords/example-housing/", "part": "",
        "landlord": "example-housing", "email": FORM["email"], "pages_changed": 1, "shown": 1}
    assert "Statement from Jane Example, " in (site / "landlords" / "example-housing" / "index.html").read_text()
    words = tmp_path / "new.txt"
    words.write_text("Our newer results are published every quarter on our website.")
    assert run("--update", "1", "--text-file", str(words), "--reason", "the author's new version")[0] == 0
    assert "every quarter" in (site / "landlords" / "example-housing" / "index.html").read_text()
    assert run("--withdraw", "1")[0] == 1                              # why?
    assert run("--withdraw", "1", "--reason", "withdrawn by the author")[0] == 0
    assert run("--decline", "2")[0] == 1
    assert run("--decline", "2", "--reason", "it is about a tenant")[0] == 0
    code, out = run("--log", "1")
    assert [json.loads(x)["action"] for x in out.splitlines()] == ["received", "published", "updated", "withdrawn"]
    assert [json.loads(x)["status"] for x in run("--all")[1].splitlines()] == ["pending", "declined", "withdrawn"]
    from landlords.cli import app

    client.post("/api/corrections", json={"kind": "wrong", "message": "Wrong grade", "email": "a@b.example"})
    result = CliRunner().invoke(app, ["reports", "--close", "1", "--outcome", "fixed alias"])
    assert (result.exit_code, result.output) == (0, '{"closed": true}\n')
    [closed] = state.reports(open_only=False)
    assert (closed["status"], closed["resolution"], closed["contact"]) == ("resolved", "fixed alias", None)
    for old in ("--publish", "--decline", "--update", "--withdraw", "--log", "--all"):
        assert f"{old} " in run("--help")[1] and "The old way of typing" in run("--help")[1]


def test_the_email_is_deleted_three_months_after_a_statement_is_withdrawn_or_declined(client, settings, site):
    from wts_core.replies import months_before

    clock = FixedClock("2026-11-12T09:00:00+00:00")
    state = open_replies(settings, clock=clock)
    for _ in range(4):
        post(client)
    state.decline(1, "breaks the rules")
    state.withdraw(2, "withdrawn by the author")
    state.publish(3, checked="phoned")
    state.remove(3, "it names a tenant")
    db = sqlite3.connect(settings.state_db)
    db.execute("update wts_statements set closed_at = '2026-08-12T10:00:00+00:00' where id in (1, 2, 3)")
    db.commit()
    db.close()
    assert state.forget_old_emails() == 0                                                   # not yet three months
    clock.advance(hours=2)
    assert state.forget_old_emails() == 3
    assert [s["email"] for s in state.statements()] == [FORM["email"], None, None, None]    # kept while pending
    assert months_before(clock.now().replace(month=5, day=31), 3).date().isoformat() == "2026-02-28"


def test_the_nightly_housekeeping_deletes_what_is_due(client, settings, site):
    """`landlords nightly` runs after each night's backup (deploy/landlords-backup.service), so an email address is
    deleted on time in a week when the owner types no command."""
    from landlords.cli import app

    post(client)
    client.post("/api/corrections", json={"message": "Wrong grade", "email": "a@b.example"})
    state = open_replies(settings)
    state.decline(1, "breaks the rules")
    db = sqlite3.connect(settings.state_db)
    db.execute("update wts_statements set closed_at = '2026-08-12T10:00:00+00:00'")     # declined over three months ago
    db.execute("update wts_reports set at = '2026-08-01T10:00:00+00:00'")                # and a report open as long
    db.commit()
    db.close()
    old_copy = settings.data_dir / "state.pre-wts-core.2026-08-01.db"                    # older than any backup
    old_copy.write_bytes(b"a copy of the database as it was")
    result = CliRunner().invoke(app, ["nightly"])
    # one line of JSON, then the shared package's line for the file written out afresh, last (wts-core 0.3.0:
    # `cli.write_afresh` in place of the site's own VACUUM). Between them, since 5 December 2026, the line about the
    # record of erasures (src/landlords/erased.py; docs/DECISIONS.md, 33; tests/test_erased.py): nothing here was
    # restored from a backup, and the report whose address went tonight is noted, so a restore could not bring the
    # address back. Before it, since 6 December 2026, the line about reports closed more than six years ago
    # (src/landlords/old_reports.py; docs/DECISIONS.md, 34; tests/test_old_reports.py): none here.
    said, old_reports, erased, afresh = result.output.splitlines()
    assert old_reports == "Reports: 0 closed more than 6 years ago had what was written in them deleted."
    assert re.fullmatch(r"Nothing erased had come back: no restore to make good\. \d new erasure\(s\) noted in "
                        r"erased\.jsonl\.", erased), erased
    from landlords.erased import read

    assert ("report-contact", 1) in {(e["what"], e["id"]) for e in read(settings.state_db)}
    assert result.exit_code == 0 and json.loads(said) == {
        "emails_deleted": 1, "statements_lapsed": 0, "report_emails_deleted": 1, "searches_deleted": 0,
        "old_rows_cleared": 0,
        "old_tables_dropped": [], "old_copies_deleted": ["state.pre-wts-core.2026-08-01.db"]}
    assert afresh == "Wrote the database out afresh: nothing deleted is left in the file."
    assert state.statement(1)["email"] is None and not old_copy.exists()
    [report] = state.reports()                                          # still open, and its sender forgotten
    assert report["contact"] is None


def test_a_night_the_file_could_not_be_written_afresh_is_said_and_the_second_running_fails(settings, monkeypatch):
    """wts-core 0.3.0: the nightly's last step is the shared package's. When
    the site is using the file at that moment SQLite says so in its answer, not as an error, and the site's own
    VACUUM never looked; now it is said, the first night is ordinary, and the second running fails the unit, so the
    alert email is sent. A night it is done forgets the count. Nights are counted, not runs."""
    from wts_core.state import StateDB

    from landlords.cli import app
    from landlords.state import open_state

    clock = FixedClock("2026-11-20T04:55:00+00:00")
    monkeypatch.setattr("landlords.cli.CLOCK", clock)
    open_state(settings, clock)

    def night(written: bool):
        monkeypatch.setattr(StateDB, "compact", lambda self: written)
        result = CliRunner().invoke(app, ["nightly"])
        # the lines between the two are old reports' (docs/DECISIONS.md, 34) and the record of erasures' (33):
        # nothing to say on an empty site
        said, old_reports, erased, afresh = result.output.splitlines()
        assert old_reports == "Reports: 0 closed more than 6 years ago had what was written in them deleted."
        assert erased == "Nothing erased had come back: no restore to make good. 0 new erasure(s) noted in erased.jsonl."
        assert json.loads(said)["emails_deleted"] == 0
        return result.exit_code, afresh

    not_tonight = ("The database was NOT written out afresh tonight: the site was using it at that moment. What was "
                   "deleted tonight may still be in the file's unused space or in its write-ahead log. It will be "
                   "tried again at the next tidy.")
    assert night(False) == (0, not_tonight)
    assert night(False) == (0, not_tonight)                    # run again by hand the same night: still one night
    clock.advance(days=1)
    assert night(False) == (1, not_tonight + " That is 2 nights running.")
    clock.advance(days=1)
    assert night(True) == (0, "Wrote the database out afresh: nothing deleted is left in the file.")
    clock.advance(days=1)
    assert night(False) == (0, not_tonight)                    # counted afresh


def test_the_weekly_email_says_how_many_are_waiting():
    from landlords.notify import report

    _, body = report({"build": None}, None, {"pending_statements": 2})
    assert "Statements from landlords waiting for a decision: 2 (landlords statements list)" in body


# How it is shown


def shown(**s) -> dict:
    """A published statement as the shared package gives it to the pages (``statements.published``)."""
    return {"id": 7, "name": "Jane Example", "role": "Chief executive, Example Housing", "item":
            "landlords/example-housing/", "part": "", "text": WORDS, "link": None, "about": "example-housing",
            "date": "2026-11-12"} | s


def test_a_statement_is_headed_and_marked_as_the_glossary_says():
    html = st.render(shown(text="Line one <b>bold</b>\nline two\n\npara two", link="https://example.org/r?a=1&b=2"),
                     W, 2)
    assert '<div class="statement" role="note" id="statement-7" aria-labelledby="statement-7-h" data-nosnippet>' in html
    assert '<h2 id="statement-7-h">Statement from Jane Example, 12 November 2026</h2>' in html
    assert html.endswith('<p class="st-note">In their own words. Not checked or endorsed by Where Landlords Stand.'
                         "</p></div>")
    assert "<p>Line one &lt;b&gt;bold&lt;/b&gt;<br>line two</p><p>para two</p>" in html     # as written, escaped
    assert '<a href="https://example.org/r?a=1&amp;b=2" rel="nofollow">The record they point to</a>' in html
    assert "updated" not in html and "Right of reply" not in html
    assert "13 November 2026" in st.render(shown(date="2026-11-13"), W, 2)                  # the newer version
    assert "<a " not in st.render(shown(link="javascript:alert(1)"), W, 2)   # a link is checked again when shown


def test_beside_its_item_and_on_the_landlords_own_page(site):
    items = [shown(id=1, part="bands"), shown(id=2, part="safety", item="landlords/example-council/",
                                                 about="example-council"),
             shown(id=3, item="areas/leeds/", about="example-council", name="Sam Officer")]
    assert st.write_into(site, items) == 3
    housing = (site / "landlords" / "example-housing" / "index.html").read_text()
    council = (site / "landlords" / "example-council" / "index.html").read_text()
    area = (site / "areas" / "leeds" / "index.html").read_text()
    # beside the bands, inside that part of the card, under its heading level
    assert re.search(r'<h3 id="bands">.*?<!--statements:bands--><div class="statement"[^>]*><h4', housing, re.S)
    # the council's page has no safety checks: its statement goes after the card
    assert re.search(r'<!--statements:page--><div class="statement" role="note" id="statement-2"', council)
    # a statement about an area's page: on that page, and on the landlord's own page with a link to the area
    assert 'id="statement-3"' in area and area.index('class="wts-note"') < area.index('id="statement-3"')
    assert ('<p class="st-about">This statement is about <a href="../../areas/leeds/">what we say on the '
            'page for Leeds</a>.</p>') in council
    assert st.write_into(site, items) == 0                              # nothing new: nothing written
    assert st.write_into(site, []) == 3                                 # taken down: the slots are empty again
    assert (site / "landlords" / "example-housing" / "index.html").read_text() == landlord_page(
        "example-housing", "Example Housing")


def test_published_now_and_kept_through_a_build_publish_and_undo(client, settings, state, site):
    from landlords import publish

    for name in ("20261110-000000", "20261111-000000"):            # the live build, and one waiting for approval
        b = publish.builds_dir(settings) / name
        (b / "landlords" / "example-housing").mkdir(parents=True)
        (b / "landlords" / "example-housing" / "index.html").write_text(landlord_page("example-housing", "E"))
        (b / "build-info.json").write_text(json.dumps({"build": name, "checks_failed": []}))
    publish.publish(settings, "20261110-000000")
    post(client)
    state.publish(1, checked="checked")
    assert st.refresh(settings) == {"pages_changed": 3, "shown": 1}    # both builds and data/site
    publish.publish(settings, "20261111-000000")                       # approving the waiting pages keeps it
    assert "Statement from Jane Example" in (settings.data_dir / "live" / "landlords" / "example-housing" /
                                             "index.html").read_text()
    state.withdraw(1, "withdrawn by the author")
    publish.rollback(settings)                                         # an undo doesn't bring it back
    assert "Statement from" not in (settings.data_dir / "live" / "landlords" / "example-housing" /
                                    "index.html").read_text()


def test_a_statement_is_never_in_a_pages_title_description_or_link_card(tmp_path):
    """A statement is shown in the page's own text, so every reader sees the reply beside the item; but a search
    engine or a link card must never give it as the site's own words (wts-core docs/adr/0008, the first question).
    So it is only ever inside the page's body, in an element that asks not to be quoted."""
    from landlords.site import page

    mark = "zebrafinch"
    folder = tmp_path / "landlords" / "example-housing"
    folder.mkdir(parents=True)
    body = f'<h1>Example Housing</h1><section class="card">{slot("grade")}</section>{slot("page")}'
    (folder / "index.html").write_text(page("Example Housing – Where Landlords Stand", body, W, depth=2,
                                            path="landlords/example-housing/"))
    statement = shown(name=f"Jane {mark}", role=f"Chief {mark}", text=f"Words {mark}.", part="grade",
                      link=f"https://example.org/{mark}")
    assert st.write_into(tmp_path, [statement]) == 1
    html = (folder / "index.html").read_text()
    head, rest = html.split("</head>", 1)
    assert mark not in head and "<title>" in head                   # the title, the description, the link card
    before, after = rest.split('<div class="statement"', 1)
    inside, outside = after.split("</div>", 1)
    assert inside.count(mark) == 4                                  # the name, the role, the words and the link
    assert "data-nosnippet" in inside.split(">", 1)[0]              # the element that holds it asks not to be quoted
    assert mark not in before and mark not in outside               # and nothing of it is anywhere else
    assert "application/ld+json" not in html or mark not in re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.S)[0]


# Never part of the published figures


def test_statements_never_reach_the_search_the_compare_data_or_the_downloads(site):
    before = {p: p.read_bytes() for p in site.rglob("*") if p.is_file() and p.suffix != ".html"}
    st.write_into(site, [shown(id=1, text="A very particular phrase from the landlord.")])
    after = {p: p.read_bytes() for p in site.rglob("*") if p.is_file() and p.suffix != ".html"}
    assert before == after                                       # names.json, the CSV files, compare's JSON untouched
    assert "very particular phrase" in (site / "landlords" / "example-housing" / "index.html").read_text()
    assert all("very particular phrase" not in p.read_text() for p in site.rglob("index.html")
               if "landlords/example-housing" not in p.as_posix())


def test_only_the_statements_module_and_the_api_read_the_statements_table():
    """The figures, bands, checks, search index, compare data and downloads are made by modules that never read
    statements: only statements.py asks for the published ones, only the owner's commands, the endpoints and the
    weekly update's count reach the shared package's desk, and only the one-off import names its tables."""
    src = Path(__file__).parents[1] / "src" / "landlords"
    for path in src.rglob("*.py"):
        text = path.read_text()
        name = path.relative_to(src).as_posix()
        # state.py: the one-off import of the old rows (state.imports). erased.py: the record of erasures, which
        # reads a statement's number, its times and how it ended, never a word of it, and ends again one a restore
        # brought back (docs/DECISIONS.md, 33; tests/test_erased.py). old_reports.py: blanks what was written in a
        # report closed six years ago, and reads no statement (docs/DECISIONS.md, 34; tests/test_old_reports.py)
        if name not in ("state.py", "erased.py", "old_reports.py"):
            assert not re.search(r"(from|into|update|table)\s+(wts_)?statements\b", text, re.I), name
            assert "wts_statement" not in text and "wts_reports" not in text, name
        if name not in ("statements.py", "cli.py", "api.py", "publish.py", "replies.py", "corrections.py",
                        "hiding.py"):       # the last two ask only for public notes, and for what is hidden
            assert "open_replies" not in text and "wts_core.replies" not in text, name
        if name not in ("statements.py", "cli.py", "api.py", "publish.py", "replies.py"):
            assert ".statements(" not in text and ".statement(" not in text, name
        if name not in ("statements.py", "site.py", "hiding.py"):   # the build writes the published ones into its
            assert "statements.published" not in text and ".published(" not in text, name   # pages; so does a hide
    for name in ("profile.py", "score.py", "checks.py", "area.py", "register.py", "load/common.py"):
        assert "statement" not in (src / name).read_text().lower(), name
    pages = (src / "site_pages.py").read_text()
    for fn in ("def names_json", "def landlord_json", "def downloads("):
        body = pages[pages.index(fn):].split("\ndef ", 1)[0]
        assert "statement" not in body.lower(), fn


# The report form, the corrections page and "If you're named"


def test_report_kinds_and_links_that_choose_one(client, settings):
    from landlords.site_pages import corrections_html

    (settings.data_dir / "site" / "corrections").mkdir()
    html = corrections_html(W)
    (settings.data_dir / "site" / "corrections" / "index.html").write_text(html)
    labels = re.findall(r'<label class="wts-choice"><input type="radio" id="kind-[\w-]+"[^>]*> ([^<]+)</label>', html)
    # the family glossary's words for the report form; a statement in your own words has its own form. The fourth
    # choice was added on 5 December 2026 (docs/DECISIONS.md, 33; the tests on it are further down)
    assert labels == ["An error", "An unfair description", "Remove a private person’s details",
                      "A complaint about how we handle your information", "Something else"]
    assert '<legend class="wts-label">What is wrong?</legend>' in html
    assert '<button class="wts-button" type="submit">Send report</button>' in html
    assert ('</fieldset><p class="hint">For a statement in your own words, use the <a href="../named/#send">statement '
            "form</a>.</p>") in html
    assert 'name="kind" value="wrong" checked>' in html
    assert '<p class="wts-note">We reply within 5 working days, and decide within 20 working days.' in html
    assert '<a href="../named/">If you’re named on this site</a>' in html
    # "complaint" is the sister sites' older word for an unfair description, and stays so; "privacy" is no kind here
    for kind, chosen in (("unfair", "unfair"), ("takedown", "takedown"), ("complaint", "unfair"),
                         ("correction", "wrong"), ("nonsense", "wrong"), ("data-protection", "data-protection"),
                         ("Data-Protection", "data-protection"), ("privacy", "wrong")):
        page = client.get(f"/corrections/?kind={kind}").text
        assert re.findall(r'name="kind" value="([\w-]+)" checked>', page) == [chosen], kind
    page = client.get('/corrections/index.html?page="><script>x</script>').text
    assert 'value="&quot;&gt;&lt;script&gt;x&lt;/script&gt;"' in page and "<script>x" not in page
    assert client.get("/corrections/").text == html                     # no query: the page as built
    assert report_kind("Takedown") == "takedown" and report_kind("") == ""

    r = client.post("/api/corrections", data={"kind": "unfair", "page": "landlords/x/", "message": "a loaded word"},
                    follow_redirects=False)
    assert r.status_code == 303
    client.post("/api/corrections", data={"kind": "takedown", "message": "my name"})
    assert [r["kind"] for r in open_replies(settings).reports()] == ["takedown", "unfair"]  # first


def test_a_complaint_about_how_information_is_handled_is_a_kind_of_report_of_its_own(client, settings):
    """The electronic way to complain that the law asks for (Data Protection Act 2018, section 164A; the family
    glossary, "The Corrections page"; docs/DECISIONS.md, 33): a choice on the report form, after "Remove a private
    person's details" and before "Something else", with the glossary's hint, kept as the kind ``data-protection``."""
    from landlords.replies import COMPLAINT, KINDS, OWNER_LABELS, RULES, open_complaints
    from landlords.site_pages import corrections_html

    html = corrections_html(W)
    values = re.findall(r'name="kind" value="([\w-]+)"', html)
    assert values == ["wrong", "unfair", "takedown", "data-protection", "other"] == list(KINDS)
    assert ('<div class="choice"><label class="wts-choice"><input type="radio" id="kind-data-protection" '
            'aria-describedby="kind-data-protection-hint" name="kind" value="data-protection"> A complaint about how '
            'we handle your information</label><p class="wts-hint" id="kind-data-protection-hint">Tell us what '
            "happened. We acknowledge every complaint within 30 days, keep you told of progress and tell you the "
            "outcome.</p></div>") in html
    assert COMPLAINT == "data-protection" and RULES.report_kinds["data-protection"] == "data-protection"
    assert RULES.report_kinds["complaint"] == "unfair" and "privacy" not in RULES.report_kinds
    assert OWNER_LABELS == {"data-protection": "A complaint about how information is handled (acknowledge within "
                                               "30 days)"}

    # accepted and kept, from the form and as JSON; a word that is no kind is still kept, with no kind
    sent = client.post("/api/corrections", data={"kind": "data-protection", "message": "You kept my address.",
                                                 "email": "reader@example.org"}, follow_redirects=False)
    assert sent.status_code == 303 and sent.headers["location"] == "/corrections/thanks.html"
    assert client.post("/api/corrections", json={"kind": "data-protection", "message": "And another."}).json()["ok"]
    assert client.post("/api/corrections", json={"kind": "privacy", "message": "No such kind."}).json()["ok"]
    assert client.post("/api/corrections", json={"kind": "complaint", "message": "A loaded word."}).json()["ok"]
    desk = open_replies(settings)
    assert sorted((r["kind"] or "", r["message"]) for r in desk.reports()) == [
        ("", "No such kind."), ("data-protection", "And another."), ("data-protection", "You kept my address."),
        ("unfair", "A loaded word.")]
    assert open_complaints(desk) == 2

    # the owner's list says what it is and the 30 days, beside the complaint and no other report
    from landlords.cli import app

    rows = [json.loads(line) for line in CliRunner().invoke(app, ["reports", "list"]).output.splitlines()]
    assert [r.get("what") for r in rows if r["kind"] == "data-protection"] == [OWNER_LABELS["data-protection"]] * 2
    assert all("what" not in r for r in rows if r["kind"] != "data-protection")
    # closed, it is counted no longer; and its address is deleted, as any report's is
    first = next(r["id"] for r in desk.reports() if r["contact"])
    desk.close(first, outcome="resolved", note="Answered.")
    assert open_complaints(open_replies(settings)) == 1

    # the weekly email counts them apart, with the 30 days, and says nothing of them when there are none
    from landlords.notify import report

    _, body = report({"build": None}, None, {"open_reports": 3, "open_complaints": 1})
    assert ("Of the reports waiting, complaints about how we handle someone's information: 1. Acknowledge each "
            "within 30 days of the day it arrived") in body
    assert "complaints about how we handle" not in report({"build": None}, None, {"open_reports": 3,
                                                                                  "open_complaints": 0})[1]


def test_the_hidden_field_robots_fill_in_keeps_no_report(client, settings):
    """The report form has the statement form's trap: a field people never see or reach, which a robot fills in."""
    from landlords.site_pages import corrections_html

    html = corrections_html(W)
    assert ('<div class="hp" aria-hidden="true"><label for="website">Leave this empty</label>'
            '<input id="website" name="website" type="text" tabindex="-1" autocomplete="off"></div>') in html
    assert html.index('name="email"') < html.index('name="website"') < html.index('<button class="wts-button" type="submit">')
    assert "<script" not in html.split("<main", 1)[1].split("</main>", 1)[0]
    (settings.data_dir / "site" / "corrections").mkdir()
    (settings.data_dir / "site" / "corrections" / "thanks.html").write_text("thanks")
    report = {"kind": "wrong", "message": "Buy cheap pills", "email": "robot@spam.example"}
    r = client.post("/api/corrections", data={**report, "website": "https://spam.example"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/corrections/thanks.html"   # thanked like anyone
    r = client.post("/api/corrections", json={**report, "website": "https://spam.example"})
    assert r.status_code == 200 and r.json() == {"ok": True}
    state = open_replies(settings)
    assert state.reports() == []                                     # and nothing kept
    r = client.post("/api/corrections", data={**report, "website": " "}, follow_redirects=False)
    assert r.status_code == 303 and len(state.reports()) == 1        # left empty, as people leave it: kept


def test_the_named_page(settings, client):
    from landlords.site_pages import named_html

    html = named_html(settings, W)
    text = html.replace("&#x27;", "'")
    assert "<h1>If you’re named</h1>" in text
    for words in ("<h3>Errors</h3>", "<h3>Unfair descriptions</h3>", "<h3>Statements in your own words</h3>",
                  "We reply within 5 working days, and decide within 20 working days.",
                  "Statement from [your name], [the date it is published]",
                  "In their own words. Not checked or endorsed by Where Landlords Stand.",
                  "Decisions and appeals", "mailto:admin@wheretheystand.uk", "three months",
                  'href="../corrections/?kind=wrong"', 'href="../corrections/?kind=unfair"',
                  'href="../named/#send"', 'action="../api/statements"', "The bands we work out",
                  "which companies we count as part of a group", "The homes we list"):
        assert words in text, words
    for name in ("name", "role", "page", "part", "text", "link", "email", "website"):
        assert f'name="{name}"' in html, name
    assert '<div class="hp" aria-hidden="true">' in html and 'tabindex="-1"' in html
    assert "<script" not in re.sub(r'<script type="application/ld\+json">.*?</script>', "", html)   # data, never run
    (settings.data_dir / "site" / "named").mkdir()
    (settings.data_dir / "site" / "named" / "index.html").write_text(html)
    page = client.get("/named/?page=https://wherelandlordsstand.com/landlords/example-housing/&part=bands").text
    assert 'id="page" name="page" value="https://wherelandlordsstand.com/landlords/example-housing/"' in page
    assert '<option value="bands" selected>' in page


def test_the_named_page_is_linked_from_corrections_about_and_pages_that_name_landlords(settings, monkeypatch,
                                                                                         tmp_path):
    """The family glossary: "If you're named" is linked from the Corrections and About pages and beside anything that
    names a landlord, and not from the footer (the kit's), whose links (kit 2.8.0) end with Corrections' neighbours."""
    from landlords import site
    from landlords.site import page

    monkeypatch.setattr(site, "_PARTS", site.family_parts(site.write_assets(tmp_path / "out")))
    from landlords.site_pages import area_html, corrections_html, text_page

    link = '<a href="../named/">If you’re named on this site</a>'
    assert link in corrections_html(W) and link in text_page(settings, W, "about")
    p = {"slug": "abri-group", "name": "Abri Group", "grade": {}, "bands": {}}
    area = area_html({"name": "Leeds", "slug": "leeds", "landlords": [(p, 100, "")], "sources": set()}, W, {})
    assert '<a href="../../named/">If you’re named on this site</a>' in area
    footer = page("T", "", W, depth=1).split("<footer>")[1]
    assert "named/" not in footer
    assert re.findall(r'<li><a href="[^"]+">([^<]+)</a></li>', footer.split('<div class="wts-foot">')[1]) == [
        "About", "Methodology", "Use it", "Corrections", "Privacy", "The small print", "Status", "Source code"]


# The list of what has been put right, on the corrections page (src/landlords/corrections.py)


def test_a_public_note_on_a_closed_report_joins_the_list_of_fixes_at_once(client, settings, site, monkeypatch):
    """`landlords reports close 1 --outcome resolved --public-note "…"` writes the note into the corrections page's
    list in the live pages, beside the rows kept by hand, newest first. Nothing the reporter typed is shown."""
    from landlords import corrections
    from landlords.cli import app
    from landlords.site_pages import corrections_html

    monkeypatch.setattr(corrections, "by_hand", lambda: [])   # the rows kept by hand are not this test's
    (site / "corrections").mkdir()
    built = corrections_html(W)
    (site / "corrections" / "index.html").write_text(built)
    assert ('<h2 id="log">Corrections log</h2><p>Nothing yet. When we put something right, it’s listed here with the '
            "date.</p></main>") in built
    client.post("/api/corrections", json={"kind": "wrong", "page": "Canary Road, tel 01632 960000",
                                          "message": "The grade for Canary Housing is wrong",
                                          "email": "canary@example.org"})
    client.post("/api/corrections", json={"kind": "complaint", "message": "A loaded word"})
    client.post("/api/corrections", json={"message": "From an older form"})
    assert CliRunner().invoke(app, ["reports", "close", "2", "--outcome", "dismissed"]).exit_code == 0
    assert (site / "corrections" / "index.html").read_text() == built       # no public note: the page is unchanged
    result = CliRunner().invoke(app, ["reports", "close", "1", "--outcome", "resolved", "--note", "fixed the alias",
                                      "--public-note", "Example Housing's grade was shown as C3. It is C2."])
    assert (result.exit_code, result.output) == (0, '{"closed": true}\n')
    page = (site / "corrections" / "index.html").read_text()
    from datetime import UTC, datetime

    from landlords.site import nice_date

    today = nice_date(datetime.now(UTC).date())
    assert (f"<tbody><tr><td>{today}</td><td></td><td>An error</td><td>Example Housing&#x27;s grade was "
            "shown as C3. It is C2.</td></tr></tbody></table></div></main>") in page
    for typed in ("Canary", "01632", "canary@example.org", "fixed the alias", "loaded word"):
        assert typed not in page, typed                                        # never what a reporter typed, nor
    assert page.replace(page[page.index('<h2 id="log">'):page.index("</main>")],   # the owner's private note
                        '<h2 id="log">Corrections log</h2><p>Nothing yet. When we put something right, it’s listed '
                        "here with the date.</p>") == built   # nothing else moved
    # a report with no kind (an older form), and the rows kept by hand beside them, newest first
    assert CliRunner().invoke(app, ["reports", "close", "3", "--outcome", "resolved", "--public-note",
                                    "A band was a year out of date."]).exit_code == 0
    monkeypatch.setattr(corrections, "by_hand", lambda: [
        {"date": "2026-11-05", "page": "landlords/abri-group/", "what_was_wrong": "A merger we missed",
         "what_we_did": "Added it"},
        {"date": "2031-01-02", "page": "areas/leeds/", "what_was_wrong": "Homes counted twice",
         "what_we_did": "Counted once"}])
    assert corrections.refresh(settings) == {"pages_changed": 1}
    page = (site / "corrections" / "index.html").read_text()
    listed = re.findall(r"<tr><td>(.*?)</td><td>(.*?)</td><td>(.*?)</td><td>(.*?)</td></tr>", page)
    assert [(row[0], row[1], row[2]) for row in listed] == [
        ("2 January 2031", "areas/leeds/", "Homes counted twice"), (today, "", "An error"), (today, "", ""),
        ("5 November 2026", "landlords/abri-group/", "A merger we missed")]
    assert corrections.refresh(settings) == {"pages_changed": 0}              # nothing new: nothing written
    # a new build draws the same list
    assert corrections_html(W, corrections.from_reports(settings)) == page


def test_a_statement_the_site_removed_is_not_in_the_list_of_fixes(client, settings, site, state):
    from landlords import corrections

    post(client)
    state.publish(1, checked="phoned")
    state.remove(1, "it names a tenant")
    assert corrections.from_reports(settings) == [] and "names a tenant" not in corrections.log_html([], W)
