"""A restore from a backup does not bring back what was erased after the backup was made (src/landlords/erased.py;
the charity's privacy plan of December 2026, Part C, item 8; docs/DECISIONS.md, 33).

The scenario is the one the plan names: a backup is made; then a report is closed (its contact address deleted) and
a statement is withdrawn by its author; then the backup is restored, with the site's own `landlords restore`.
Without the record of erasures both would be back, and the statement could be written into the pages again.

`landlords nightly` prints four lines: what it did as JSON, a line about reports closed more than six years ago
(tests/test_old_reports.py), the line about the record of erasures, which is read here, and the file written out
afresh."""

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner
from wts_core.testing import FixedClock

sys.path.insert(0, str(Path(__file__).parent / "golden"))

import shared  # noqa: E402

from landlords import cli, erased  # noqa: E402
from landlords import statements as st  # noqa: E402
from landlords.api import create_app  # noqa: E402
from landlords.replies import open_replies  # noqa: E402
from landlords.state import BACKUPS, BACKUPS_KEPT_DAYS, erase_again  # noqa: E402

WORDS = "Our survey was carried out after a big change to our repairs service, and we have published newer results."
FORM = {"name": "Jane Example", "role": "Chief executive, Example Housing", "page": "landlords/example-housing/",
        "part": "", "text": WORDS, "link": "", "email": "jane@example-housing.example"}
NOTHING = "Nothing erased had come back: no restore to make good."


@pytest.fixture
def site(settings, monkeypatch):
    """The pages of two landlords, the site running on them, and one clock for the site and the owner's commands."""
    root = shared.fixture_site(settings.data_dir)
    clock = FixedClock("2026-12-01T10:00:00+00:00")
    monkeypatch.setattr(cli, "CLOCK", clock)
    return settings, root, clock, TestClient(create_app(settings, clock=clock))


def run(*args, exit_code=0):
    result = CliRunner().invoke(cli.app, list(args))
    assert result.exit_code == exit_code, result.output
    return result.output


def rows(settings, sql, *args):
    con = sqlite3.connect(settings.state_db)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.close()


def backed_up(tmp_path) -> Path:
    """The nightly backup, as the timer makes it."""
    assert "Backed up to " in run("backup", "--to", str(tmp_path / "backups"))
    (archive,) = (tmp_path / "backups").glob(f"{BACKUPS.prefix}*")
    return archive


def test_a_restore_does_not_bring_back_what_was_erased_since_the_backup(site, tmp_path):
    settings, root, clock, client = site
    page = root / "landlords" / "example-housing" / "index.html"
    assert client.post("/api/corrections", json={"kind": "wrong", "message": "The grade is a year old.",
                                                 "email": "reader@example.org"}).json()["ok"]
    assert client.post("/api/corrections", json={"kind": "other", "message": "A report that stays open throughout.",
                                                 "email": "other@example.org"}).json()["ok"]
    withdrawn = client.post("/api/statements", json=FORM).json()["id"]
    shown = client.post("/api/statements", json={**FORM, "name": "Sam Example", "text": "A second statement, kept.",
                                                 "email": "sam@example-housing.example"}).json()["id"]
    for sid in (withdrawn, shown):
        run("statements", "publish", str(sid), "--checked", "Replied from the landlord's own address")
    assert WORDS in page.read_text() and "A second statement, kept." in page.read_text()
    archive = backed_up(tmp_path)

    # the next day: the report is closed and the first statement withdrawn, and it comes off the page at once
    clock.advance(days=1)
    replies = open_replies(settings, clock=clock)
    closed = next(r["id"] for r in replies.reports() if r["contact"] == "reader@example.org")
    run("reports", "close", str(closed), "--outcome", "resolved", "--note", "Put right.")
    run("statements", "withdraw", str(withdrawn), "--reason", "Its author asked.")
    assert WORDS not in page.read_text() and "A second statement, kept." in page.read_text()
    before = {"contacts": rows(settings, "SELECT id, contact FROM wts_reports ORDER BY id"),
              "statements": rows(settings, "SELECT id, status, closed_at, email FROM wts_statements ORDER BY id")}
    assert [r["contact"] for r in before["contacts"]] == [None, "other@example.org"]
    assert [s["status"] for s in before["statements"]] == ["withdrawn", "published"]

    # the restore: the command notes what the live database had erased, then puts the backup in its place
    run("restore", str(archive), "--yes")
    back = rows(settings, "SELECT id, contact FROM wts_reports ORDER BY id")
    assert back[0]["contact"] == "reader@example.org"                       # the backup holds it, as it must
    assert rows(settings, "SELECT status FROM wts_statements WHERE id = ?", withdrawn) == [{"status": "published"}]
    record = erased.read(settings.state_db)
    assert {(e["what"], e["id"]) for e in record} == {("report-contact", closed), ("statement", withdrawn)}
    record_file = erased.record_path(settings.state_db)
    assert record_file == settings.data_dir / "erased.jsonl" and "example" not in record_file.read_text()
    assert oct(record_file.stat().st_mode & 0o777) == "0o600"               # numbers and times, and the owner's alone
    # and something writes the published statements into the pages before the site is started again (any decision
    # on a statement does): the withdrawn one is shown again, which is the harm the record is there to undo
    st.refresh(settings)
    assert WORDS in page.read_text()

    # erased again, by the command the restore notes name (the site does the same when it starts, and each night)
    assert run("reapply-erased") == ("Erased again after a restore: 1 report contact address(es) deleted, "
                                     "1 statement(s) ended.\n")
    assert rows(settings, "SELECT id, contact FROM wts_reports ORDER BY id") == before["contacts"]
    assert rows(settings, "SELECT id, status, closed_at, email FROM wts_statements ORDER BY id") == before["statements"]
    assert rows(settings, "SELECT action, note FROM wts_statement_log WHERE statement = ? ORDER BY id DESC LIMIT 1",
                withdrawn) == [{"action": "withdrawn",
                                "note": "Ended again after a restore from a backup made before it ended."}]
    # off the pages again; the statement still shown, and the report still open, are as they were
    assert WORDS not in page.read_text() and "A second statement, kept." in page.read_text()
    assert rows(settings, "SELECT email FROM wts_statements WHERE id = ?", shown) == [
        {"email": "sam@example-housing.example"}]
    assert run("reapply-erased") == NOTHING + "\n"
    # the report whose address was deleted again is open again, as it was in the backup: the owner closes it again
    assert sorted(r["id"] for r in open_replies(settings, clock=clock).reports()) == [closed, closed + 1]


def test_the_site_erases_again_when_it_starts_and_the_nightly_housekeeping_says_what_it_did(site, tmp_path):
    """The site's own extras are here too: a search that found nothing is deleted by its age, so nothing is recorded
    for it, and the first night after a restore deletes it again."""
    settings, root, clock, client = site
    assert client.post("/api/corrections", json={"kind": "wrong", "message": "The grade is a year old.",
                                                 "email": "reader@example.org"}).json()["ok"]
    con = sqlite3.connect(settings.state_db)                          # a search made 88 days before the backup
    con.execute("INSERT INTO missed (day, query, count) VALUES ('2026-09-04', 'nobody homes', 1)")
    con.commit()
    con.close()
    archive = backed_up(tmp_path)
    clock.advance(days=1)
    (report,) = open_replies(settings, clock=clock).reports()
    run("reports", "close", str(report["id"]), "--outcome", "resolved", "--note", "Put right.")
    said, _old_reports, noted, afresh = run("nightly").splitlines()                 # the night's housekeeping notes it
    assert json.loads(said)["searches_deleted"] == 0 and noted == NOTHING + " 1 new erasure(s) noted in erased.jsonl."
    clock.advance(days=1)                                             # the search's 91st day: deleted that night
    said, _old_reports, noted, afresh = run("nightly").splitlines()
    assert json.loads(said)["searches_deleted"] == 1 and noted == NOTHING + " 0 new erasure(s) noted in erased.jsonl."

    run("restore", str(archive), "--yes")
    assert rows(settings, "SELECT contact FROM wts_reports") == [{"contact": "reader@example.org"}]
    assert rows(settings, "SELECT query FROM missed") == [{"query": "nobody homes"}]
    # the site is started again on the restored database, as the restore notes say: before it answers anything
    TestClient(create_app(settings, clock=clock))
    assert rows(settings, "SELECT contact FROM wts_reports") == [{"contact": None}]
    # the search is back until the night's housekeeping, which deletes it by its age as it did before; so
    # docs/OPERATIONS.md says to run `landlords nightly` straight after a restore
    assert rows(settings, "SELECT query FROM missed") == [{"query": "nobody homes"}]
    said, _old_reports, noted, afresh = run("nightly").splitlines()
    assert json.loads(said)["searches_deleted"] == 1 and noted == NOTHING + " 0 new erasure(s) noted in erased.jsonl."
    assert rows(settings, "SELECT query FROM missed") == []
    assert afresh == "Wrote the database out afresh: nothing deleted is left in the file."
    assert b"reader@example.org" not in settings.state_db.read_bytes() and b"nobody homes" not in settings.state_db.read_bytes()


def test_the_nightly_housekeeping_alone_erases_again_and_says_so(site, tmp_path):
    """Where the site was not started in between: `landlords nightly`, straight after the restore, as
    docs/OPERATIONS.md says."""
    settings, root, clock, client = site
    assert client.post("/api/corrections", json={"kind": "data-protection", "message": "You kept my address.",
                                                 "email": "reader@example.org"}).json()["ok"]
    archive = backed_up(tmp_path)
    clock.advance(days=1)
    run("reports", "close", "1", "--outcome", "resolved", "--note", "Answered.")
    run("restore", str(archive), "--yes")
    said, _old_reports, noted, afresh = run("nightly").splitlines()
    assert noted == ("Erased again after a restore: 1 report contact address(es) deleted. 0 new erasure(s) noted in "
                     "erased.jsonl.")
    assert rows(settings, "SELECT contact FROM wts_reports") == [{"contact": None}]
    assert b"reader@example.org" not in settings.state_db.read_bytes()        # and the file was written out afresh


def test_the_old_tables_rows_lose_the_address_again_too(settings, monkeypatch, tmp_path):
    """Until 1 February 2027 the database also holds the site's old tables, whose rows keep a copy of each address
    until the night the package's row loses it (state.RETIRING). A restore brings that copy back as well: it goes
    again with the package's, at once, and not only at the next `landlords nightly`."""
    shared.fixture_site(settings.data_dir)
    con = sqlite3.connect(settings.state_db)
    con.executescript((shared.GOLDEN / "old-state.sql").read_text())
    con.close()
    clock = FixedClock(shared.START)                                       # the move: 13 November 2026
    monkeypatch.setattr(cli, "CLOCK", clock)
    replies = open_replies(settings, clock=clock)
    assert rows(settings, "SELECT email FROM reports WHERE id = 2") == [{"email": "reader@example.org"}]
    archive = backed_up(tmp_path)
    clock.advance(days=1)
    replies.close(2, outcome="resolved", note="fixed")
    assert json.loads(run("nightly").splitlines()[0])["old_rows_cleared"] == 1
    assert rows(settings, "SELECT email FROM reports WHERE id = 2") == [{"email": None}]

    run("restore", str(archive), "--yes")
    assert rows(settings, "SELECT email FROM reports WHERE id = 2") == [{"email": "reader@example.org"}]
    assert rows(settings, "SELECT contact FROM wts_reports WHERE id = 2") == [{"contact": "reader@example.org"}]
    done = erase_again(settings, clock)
    assert done["report-contact"] == 1 and done["statement"] == 0
    assert rows(settings, "SELECT email FROM reports WHERE id = 2") == [{"email": None}]
    assert rows(settings, "SELECT contact FROM wts_reports WHERE id = 2") == [{"contact": None}]
    # nothing else of the old tables or the package's is touched: the other open report keeps its address
    assert rows(settings, "SELECT email FROM reports WHERE id = 4") == [{"email": "c@d.example"}]
    assert rows(settings, "SELECT contact FROM wts_reports WHERE id = 4") == [{"contact": "c@d.example"}]


def test_nothing_is_noted_while_an_earlier_restores_copy_is_still_there(site, tmp_path):
    """`landlords restore` keeps the database it replaced beside the new one, and refuses another restore until the
    owner has dealt with it. Until then a backup notes nothing either: the record is left exactly as it stood."""
    settings, root, clock, client = site
    assert client.post("/api/corrections", json={"kind": "wrong", "message": "The grade is a year old.",
                                                 "email": "reader@example.org"}).json()["ok"]
    archive = backed_up(tmp_path)
    run("restore", str(archive), "--yes")
    kept = settings.state_db.with_name(settings.state_db.name + ".before-restore")
    assert kept.is_file()
    clock.advance(days=1)
    run("reports", "close", "1", "--outcome", "resolved", "--note", "Put right.")
    run("backup", "--to", str(tmp_path / "backups"))
    assert erased.read(settings.state_db) == []                    # not noted: the kept copy is still there
    kept.unlink()
    run("backup", "--to", str(tmp_path / "backups"))
    assert [(e["what"], e["id"]) for e in erased.read(settings.state_db)] == [("report-contact", 1)]


def test_a_number_alone_is_never_enough_and_old_entries_go(tmp_path):
    """After a restore the next report takes the number of one that came after the backup: an entry is matched by
    its number and its time of arrival together. An entry no backup could still contradict is dropped."""
    db = tmp_path / "state.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE wts_reports (id INTEGER PRIMARY KEY, at TEXT NOT NULL, kind TEXT, page TEXT, message "
                "TEXT NOT NULL, contact TEXT, briefing_id TEXT, status TEXT, closed_at TEXT, resolution TEXT, "
                "public_note TEXT)")
    now = datetime(2026, 12, 5, 12, tzinfo=UTC)
    con.execute("INSERT INTO wts_reports (id, at, message, contact, closed_at) VALUES (1, ?, 'x', NULL, ?)",
                ((now - timedelta(days=3)).isoformat(), (now - timedelta(days=1)).isoformat()))
    con.commit()
    assert erased.note(db, now) == 1 and erased.note(db, now) == 0
    # a different report now has the number 1 (the database was restored, and a new report arrived)
    con.execute("UPDATE wts_reports SET at = ?, contact = 'new@example.org', closed_at = NULL WHERE id = 1",
                (now.isoformat(),))
    con.commit()
    assert erased.reapply(db, now) == {"report-contact": 0, "statement": 0, "briefing": 0}
    assert con.execute("SELECT contact FROM wts_reports").fetchone() == ("new@example.org",)
    con.close()
    later = now + timedelta(days=erased.KEEP_DAYS + erased.THREE_MONTHS + 5)
    assert json.loads(erased.record_path(db).read_text().splitlines()[0])["id"] == 1
    erased.note(db, later)
    assert erased.read(db) == []                     # too old for any backup still kept to hold the address
    # an erasure is remembered longer than any backup lasts, on the server or off it
    assert BACKUPS.keep_offsite == BACKUPS_KEPT_DAYS < erased.KEEP_DAYS and BACKUPS.keep < erased.KEEP_DAYS
    with pytest.raises(FileNotFoundError):
        erased.record_path(tmp_path / "nowhere" / "state.db").read_text()
    assert erased.note(tmp_path / "nowhere" / "state.db", now) == 0


def test_the_module_is_the_familys_and_the_site_passes_it_nothing_of_its_own():
    """src/landlords/erased.py is Where MPs Stand's module, kept the same so that it can move into the shared
    package: this site has no briefings (its database has no such table, which the module passes over) and erases
    nothing of its own but by age."""
    text = Path(erased.__file__).read_text()
    assert 'if "wts_briefings" in tables:' in text and "RECORD = \"erased.jsonl\"" in text
    assert erased.KEEP_DAYS == 70 and erased.ENDED == ("declined", "withdrawn", "removed")
    assert erased.said({"report-contact": 0, "statement": 0, "briefing": 0}) == NOTHING
