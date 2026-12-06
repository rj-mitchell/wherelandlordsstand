"""What was written in a closed report is deleted six years after it is closed (src/landlords/old_reports.py; the
charity's retention schedule; docs/DECISIONS.md, 34)."""

from __future__ import annotations

import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from typer.testing import CliRunner
from wts_core.testing import FixedClock

sys.path.insert(0, str(Path(__file__).parent / "golden"))

import shared  # noqa: E402

from landlords import cli, corrections, old_reports  # noqa: E402
from landlords.api import create_app  # noqa: E402
from landlords.config import load_toml  # noqa: E402
from landlords.replies import open_replies  # noqa: E402
from landlords.site_pages import corrections_html  # noqa: E402

NONE_YET = "Reports: 0 closed more than 6 years ago had what was written in them deleted."


def rows(settings, sql, *args):
    con = sqlite3.connect(settings.state_db)
    con.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in con.execute(sql, args)]
    finally:
        con.close()


def test_a_closed_reports_words_go_after_six_years_and_what_the_corrections_log_shows_stays(settings, monkeypatch):
    shared.fixture_site(settings.data_dir)
    clock = FixedClock("2026-12-06T10:00:00+00:00")
    monkeypatch.setattr(cli, "CLOCK", clock)
    client = TestClient(create_app(settings, clock=clock))
    for message, email in (("Example Housing's grade is shown as C3.", "reader@example.org"),
                           ("This one is closed without a public note.", ""),
                           ("This one stays open however long it waits.", "open@example.org")):
        assert client.post("/api/corrections", json={"kind": "wrong", "message": message, "email": email,
                                                     "page": "landlords/example-housing/"}).json()["ok"]
    replies = open_replies(settings, clock=clock)
    listed, quiet, still_open = sorted(r["id"] for r in replies.reports())
    replies.close(listed, outcome="resolved", note="Checked against the regulator's table and put right.",
                  public_note="Example Housing's grade was shown as C3. It is C2.")
    replies.close(quiet, outcome="dismissed", note="The page was right.")
    w = load_toml("wording.toml")

    def log():
        """The public corrections log: what the corrections page lists, and the page's own words for it."""
        entries = corrections.from_reports(settings)
        return entries, corrections_html(w, entries).split('id="report"')[1].split("</form>")[1]

    log_before = log()
    assert [e["note"] for e in log_before[0]] == ["Example Housing's grade was shown as C3. It is C2."]
    assert "It is C2." in log_before[1] and "An error" in log_before[1]

    def nightly():
        result = CliRunner().invoke(cli.app, ["nightly"])
        assert result.exit_code == 0, result.output
        # what it did as JSON, then old reports' line, the record of erasures' line, and the file written out afresh
        said, reports, erased, afresh = result.output.splitlines()
        assert afresh == "Wrote the database out afresh: nothing deleted is left in the file."
        return reports

    clock.advance(days=6 * 365)                      # a day or two short of six years: nothing goes
    assert nightly() == NONE_YET
    assert rows(settings, "SELECT message, resolution, page FROM wts_reports WHERE id = ?", listed) == [
        {"message": "Example Housing's grade is shown as C3.",
         "resolution": "Checked against the regulator's table and put right.", "page": "landlords/example-housing/"}]
    clock.advance(days=3)                            # six years and a day
    assert nightly() == "Reports: 2 closed more than 6 years ago had what was written in them deleted."
    kept = {r["id"]: r for r in rows(settings, "SELECT * FROM wts_reports")}
    for rid in (listed, quiet):
        assert (kept[rid]["message"], kept[rid]["resolution"], kept[rid]["page"], kept[rid]["briefing_id"],
                kept[rid]["contact"]) == ("", None, None, None, None)
        assert kept[rid]["kind"] == "wrong" and kept[rid]["closed_at"].startswith("2026-12-06")
        assert kept[rid]["at"].startswith("2026-12-06")
    assert kept[listed]["public_note"] == "Example Housing's grade was shown as C3. It is C2."
    assert (kept[listed]["status"], kept[quiet]["status"]) == ("resolved", "dismissed")
    # the open report is as it was, apart from the address a report nobody decided loses after three months
    assert kept[still_open]["message"] == "This one stays open however long it waits."
    assert kept[still_open]["page"] == "landlords/example-housing/" and kept[still_open]["closed_at"] is None
    assert log() == log_before                       # the public log is made of what stays
    assert nightly() == NONE_YET                     # and it is done once
    # nothing that was written is left in the file's bytes either
    held = settings.state_db.read_bytes()
    assert b"grade is shown as C3" not in held and b"closed without a public note" not in held
    assert b"regulator's table" not in held and b"The page was right" not in held
    assert b"It is C2." in held and b"stays open however long" in held


def test_the_notices_say_six_years_and_a_database_with_no_reports_is_left_alone(tmp_path):
    w = load_toml("wording.toml")
    for notice in ("privacy", "privacy_measurement"):
        # the site's own sections; a { kit = "..." } marker is one of the family kit's (docs/DECISIONS.md, 35)
        sections = {s[0]: s[1] for s in w[notice]["sections"] if isinstance(s, list)}
        assert "What you wrote is deleted six years after the report is closed." in sections["Reports of mistakes"]
        assert "When we have dealt with the report, we delete your email address." in sections["Reports of mistakes"]
        assert "or what you wrote in a report, can remain in a backup until then" in sections["Backups"], notice
        assert w[notice]["updated"].startswith("Last updated 6 December 2026"), notice
    assert old_reports.REPORT_YEARS == 6
    leap = datetime(2032, 2, 29, 12, tzinfo=UTC)
    assert old_reports._years_before(leap, 6) == "2026-02-28"
    assert old_reports.forget_old_reports(tmp_path / "nothing.db", leap) == 0
    sqlite3.connect(tmp_path / "empty.db").close()
    assert old_reports.forget_old_reports(tmp_path / "empty.db", leap) == 0
    # the module is the family's, the same on each site on the server but for the number of its decision
    assert "UPDATE wts_reports SET message = '', resolution = NULL, page = NULL, briefing_id = NULL, contact = NULL" \
        in Path(old_reports.__file__).read_text()
