"""Command line.

    landlords fetch                     # download new files listed in config/sources.toml into data/raw/
    landlords fetch tsm stock           # some sources only
    landlords load                      # build the tidy tables in data/staging/ from the newest files
    landlords register                  # add new landlords to data_static/landlords.csv, and published names
    landlords match                     # propose landlords for names without a code, for review
    landlords match --accept FILE       # add the proposals marked "yes" in FILE to data_static/aliases.csv
    landlords check                     # the checks: every row matched, ranges, reconciliation, coverage
    landlords score                     # peer groups and bands (config/scoring.toml)
    landlords build                     # the pages, in data/site/
    landlords serve                     # the site and its API at http://127.0.0.1:8000/ (this computer only)
    landlords update                    # weekly: fetch, load, check, score, build into data/builds/; email to approve
    landlords email-test                # a test email, through the outbox like the weekly one
    landlords publish                   # by hand: make the newest build live; `landlords rollback` undoes it
    landlords reports list / missed     # readers' reports of mistakes; searches that found nothing
    landlords reports close 3 --outcome resolved --note "fixed alias"
    landlords statements list           # statements from landlords waiting; then publish, decline, update, withdraw,
                                        # remove, show or log, each with the statement's number
    landlords waiting                   # how many reports and statements are waiting, and for how long
    landlords lapsing                   # what has waited three months, and would lapse at the next tidy
    landlords hide landlords/SLUG/ --note "..."     # hide a landlord's page while a concern is decided; `unhide`; `hidden`
    landlords backup --to FOLDER        # copy the state database; `restore` puts a copy back; `backup-check`; `offsite`
    landlords nightly                   # the nightly housekeeping: email addresses deleted when their time is up
    landlords reapply-erased            # after a restore: erase again what was erased after the backup was made
    landlords sister-councils           # which councils Where Councils Stand covers, now (the weekly update does it too)

The commands for reports, statements and backups are the Where They Stand sites' shared ones (wts-core,
``wts_core.cli``), under this site's names and printing this site's lines. `landlords statements --publish 3` and
`landlords reports --close 3 --outcome "..."`, the shape these had before, still work for now.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import typer
from wts_core import cli as shared
from wts_core.ops import AlertWording
from wts_core.ports import SYSTEM_CLOCK
from wts_core.replies import REPORT_OUTCOMES, NotDone, Refused, Replies, word_count

from landlords.config import SITE, load_settings
from landlords.state import BACKUPS, BACKUPS_KEPT_DAYS

app = typer.Typer(add_completion=False, no_args_is_help=True)


@app.callback()
def main(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    logging.basicConfig(level=logging.INFO if verbose else logging.WARNING, format="%(levelname)s %(message)s")


@app.command()
def fetch(source: list[str] = typer.Argument(None, help="sources to fetch; all if none"),
          refresh: bool = typer.Option(False, help="fetch files again even if their address was fetched before")) -> None:
    """Download new published files into data/raw/, never overwriting one already there."""
    from landlords import fetch as fetch_

    failed = 0
    for r in fetch_.run(load_settings(), source or None, refresh):
        failed += bool(r.error)
        typer.echo(json.dumps({"source": r.entry.source, "role": r.entry.role, "period": r.entry.period,
                               "found": len(r.found), "new": [n["file"] for n in r.new],
                               "cached": len(r.cached), "error": r.error}
                              | ({"waiting": "not published yet"} if r.waiting else {})))
    raise typer.Exit(1 if failed else 0)


@app.command()
def load(source: list[str] = typer.Argument(None, help="tsm, grades, providers, stock, ombudsman; all if none")) -> None:
    """Read the newest fetched files into tidy tables in data/staging/. Stops if a file's layout has changed."""
    from landlords import load as load_

    for name, counts in load_.run(load_settings(), source or None).items():
        typer.echo(json.dumps({"loaded": name, **counts}))


@app.command()
def register() -> None:
    """Add new landlords to data_static/landlords.csv and the names publishers print to aliases.csv."""
    from landlords import register as reg

    typer.echo(json.dumps(reg.build(load_settings()).__dict__))


@app.command("sister-councils")
def sister_councils(seed: bool = typer.Option(False, help="write the copy kept with the code, "
                                                          "data_static/councils_covered.csv, to commit")) -> None:
    """Fetch Where Councils Stand's list of councils now, as the weekly update does: a council's page here, and its
    area's page, link to it there once it is covered. Exits 1 if the list couldn't be read (the last copy is kept)."""
    from landlords import sisters

    result = sisters.refresh(load_settings(), seed=seed)
    typer.echo(json.dumps(result))
    raise typer.Exit(1 if "error" in result else 0)


@app.command()
def match(accept: Path = typer.Option(None, help="a reviewed file: add the rows marked accept=yes"),
          out: Path = typer.Option(None, help="where to write proposals (default data/staging/match-review.csv)")) -> None:
    """Propose landlords for published names with no code (the Ombudsman's). Nothing is accepted automatically."""
    from landlords import register as reg
    from landlords.load.common import read_table

    s = load_settings()
    if accept:
        typer.echo(json.dumps({"aliases_added": reg.accept(accept)}))
        return
    names = sorted({(r["name_published"], f"Housing Ombudsman {r['period']}")
                    for r in read_table(s, "ombudsman") if not r["landlord_id"]})
    parents: dict[str, list[str]] = {}
    for g in read_table(s, "groups"):
        if g.get("unregistered_parent"):
            parents.setdefault(reg.normalise(g["unregistered_parent"]), []).append(g["landlord_id"])
    proposals = reg.propose(names, unregistered_parents=parents)
    path = out or s.staging_dir / "match-review.csv"
    reg.write_csv(path, proposals, reg.REVIEW_FIELDS)
    typer.echo(json.dumps({"names_without_landlord": len(names), "proposals": len(proposals), "file": str(path)}))


@app.command()
def score() -> None:
    """Place each profiled landlord among similar landlords, by the rules in config/scoring.toml."""
    from landlords import area
    from landlords import score as score_

    s = load_settings()
    area.build(s)
    typer.echo(json.dumps(score_.run(s)))


@app.command()
def build() -> None:
    """Write the pages to data/site/: a profile for each landlord, the list, and the method page."""
    from landlords import area, site
    from landlords import score as score_

    s = load_settings()
    area.build(s)
    score_.run(s)
    typer.echo(json.dumps(site.build(s)))


@app.command()
def serve(port: int = typer.Option(8000), host: str = typer.Option("127.0.0.1", help="local only by default"),
          behind_proxy: bool = typer.Option(False, help="take visitors' addresses from X-Forwarded-For")) -> None:
    """Serve the published pages (data/live, or data/site if nothing is published) and the small API."""
    import uvicorn

    from landlords.api import create_app, site_dir

    s = load_settings()
    typer.echo(f"Serving {site_dir(s)} at http://{host}:{port}/")
    # Behind the front door (Caddy, over the shared Docker network), the scheme a visitor used is in
    # X-Forwarded-Proto: trusted from any address, as uvicorn otherwise trusts it only from 127.0.0.1, and without it
    # every address the app builds (a redirect) starts http://. Safe only because the app can't be reached except
    # through the front door: deploy/docker-compose.yml publishes its port on the server's 127.0.0.1 alone.
    proxy = {"proxy_headers": True, "forwarded_allow_ips": "*"} if behind_proxy else {"proxy_headers": False}
    uvicorn.run(create_app(s, behind_proxy), host=host, port=port, access_log=False, log_level="warning", **proxy)


@app.command()
def update(no_fetch: bool = typer.Option(False, help="use the files already fetched"),
           no_email: bool = typer.Option(False, help="don't send the weekly email")) -> None:
    """The weekly update: fetch, load, check; build new pages if anything is new; then email a link to approve them
    ([publish] in config/settings.toml). Exits 1 if something needs attention, or the approval email wasn't sent."""
    from landlords import publish

    info = publish.update(load_settings(), fetch=not no_fetch, notify=not no_email)
    typer.echo(json.dumps({k: info.get(k) for k in ("build", "needs_attention", "checks_failed", "published",
                                                     "approval", "email")}
                          | {"new_files": len(info.get("new_files", []))}))
    raise typer.Exit(1 if info["needs_attention"] else 0)


@app.command()
def email_test() -> None:
    """A test email, by the same way as the weekly update's: on the server it waits in the outbox until
    deploy/send-mail.sh sends it (docs/DEPLOY.md). Exits 1 if it couldn't be written or sent."""
    from landlords import notify

    result = notify.send(load_settings(), "Where Landlords Stand: test email",
                         "This is a test. The weekly update will send its report and approval link like this.",
                         kind="test")
    typer.echo(result)
    raise typer.Exit(0 if notify.delivered(result) else 1)


@app.command()
def publish(build: str = typer.Argument(None, help="a build in data/builds/; the newest if none"),
            force: bool = typer.Option(False, help="publish even though its checks failed")) -> None:
    """Make a build the live site, by hand, after reading its change report."""
    from landlords import publish as publish_

    typer.echo(json.dumps(publish_.publish(load_settings(), build, force)))


@app.command()
def rollback() -> None:
    """Put back the build that was live before the last publish."""
    from landlords import publish

    typer.echo(json.dumps(publish.rollback(load_settings())))


# Readers' reports and statements from landlords (src/landlords/replies.py)
# The shared package's commands, under this site's names, printing this site's lines: one JSON object a line.


CLOCK = SYSTEM_CLOCK        # the time the owner's commands record; a test stands another in its place


def _replies() -> Replies:
    from landlords.replies import open_replies

    return open_replies(load_settings(), clock=CLOCK)


def _report_line(r: Mapping[str, Any]) -> list[str]:
    from landlords.replies import OWNER_LABELS

    row = {"id": r["id"], "at": r["at"], "kind": r["kind"], "page": r["page"] or "", "message": r["message"],
           "email": r["contact"]}
    if r["kind"] in OWNER_LABELS:    # a complaint about how information is handled: the 30 days, said beside it
        row["what"] = OWNER_LABELS[r["kind"]]
    if r["closed_at"]:        # only `reports list --all` and `reports show` meet a closed one
        row |= {"closed_at": r["closed_at"], "outcome": r["status"], "note": r["resolution"],
                "public_note": r["public_note"]}
    return [json.dumps(row)]


def _statement_row(s: Mapping[str, Any]) -> dict[str, Any]:
    """A statement under this site's own names for its fields: the page it is about, the landlord it speaks for, and
    how its sender was confirmed (the note of its publishing, which is kept in its log)."""
    checked = next((e["note"] for e in s["log"] if e["action"] == "published" and e["note"]), None)
    return {"id": s["id"], "at": s["at"], "name": s["name"], "role": s["role"], "page": s["item"], "part": s["part"],
            "text": s["text"], "link": s["link"], "email": s["email"], "status": s["status"], "landlord": s["about"],
            "checked": checked, "reason": s["reason"], "published_at": s["published_at"],
            "updated_at": s["updated_at"], "closed_at": s["closed_at"]}


def _statement_line(s: Mapping[str, Any]) -> list[str]:
    return [json.dumps(_statement_row(s) | {"words": s["words"]})]


def _done_line(s: Mapping[str, Any]) -> str:
    row = _statement_row(s)
    return json.dumps({k: row[k] for k in ("id", "status", "name", "page", "part", "landlord", "email")}
                      | {"pages_changed": s["pages_changed"], "shown": s["shown"]})


def _log_line(e: Mapping[str, Any]) -> list[str]:
    return [json.dumps({"at": e["at"], "action": e["action"], "note": e["note"]}
                       | ({"previous": e["previous"]} if e.get("previous") else {}))]


def _written_again(row: Mapping[str, Any], kind: shared.Change) -> dict:
    """After each change the pages may show, told what kind of change it was (one of ``wts_core.cli.CHANGES``).
    After a change to a statement: the published ones written again into the live pages and every kept build, so
    the change is on the site at once."""
    from landlords import corrections, hiding, statements

    if kind == "report_closed":      # its public note, if it was given one, joins the list on the corrections page
        return corrections.refresh(load_settings())
    if kind in ("hidden", "shown"):  # a landlord's page: its own page, the lists, search, the areas' tables and the
        return hiding.refresh(load_settings())               # downloads
    return statements.refresh(load_settings())               # a statement, as it now is


def _landlord(slug: str) -> str:
    from landlords.replies import landlord

    return landlord(load_settings(), slug)


REPLIES_WORDING = shared.RepliesWording(
    report=_report_line, statement=_statement_line, log_entry=_log_line,
    published=_done_line, declined=_done_line, updated=_done_line, withdrawn=_done_line, removed=_done_line,
    closed=lambda r: json.dumps({"closed": True}),
    # with nothing waiting, "oldest_working_days" is null: there is no oldest
    waiting=lambda w: json.dumps(dict(w)),
    hid=lambda h: json.dumps({"hidden": h["item"], "note": h["note"], "pages_changed": h["pages_changed"]}),
    unhid=lambda h: json.dumps({"shown": h["item"], "pages_changed": h["pages_changed"]}),
    hidden_item=lambda h: [json.dumps({"item": h["item"], "note": h["note"], "at": h["at"]})],
    not_done="Not done: {message}", refused="Not done: {message}", errors_to_stderr=False)

_HELP = {
    "reports_list": "Readers' reports that are still open, requests to remove a person's details first.",
    "reports_close": "Close a report. The reporter's email address is deleted.",
    "reports_close.note": "what was found and done (kept privately)",
    "reports_close.public_note": "what the corrections page's list (the \"Corrections log\") says of it, shown at "
                                 "once with the date and the kind of report. Say which page was put right: "
                                 "nothing the reporter typed is shown. It must name no one who reported",
    "statements_list": "Statements waiting for a decision, with the address to confirm who sent each.",
    "statements_publish": "Show a waiting statement on the site, as written, once you know who sent it. It goes on "
                          "the live pages at once.",
    "statements_publish.checked": "how you confirmed who sent it, for the log. The note is kept for good, so leave "
                                  "the sender's email address out of it: that address is deleted three months after "
                                  "a statement is withdrawn, declined or removed",
    "statements_publish.about": "the landlord it speaks for (its slug), for a statement about an area's page",
    "statements_withdraw": "Take a statement down, or stop one waiting, because its author asked. Say so with "
                           "--reason, for the log.",
    "statements_remove": "Take a published statement down because it breaks the rules (give --reason).",
    "hide": "Hide a landlord's page while a concern about it is decided. Its page shows the note in place of its "
            "figures, and it is left out of the lists, search, the compare page, the areas' tables and the "
            "downloads, at once. Give the page's address: landlords/<slug>/",
    "hide.note": "what its page says under \"This page is hidden while a concern about it is decided.\"",
    "unhide": "Show a hidden landlord's page again, and put it back everywhere, exactly as it was.",
    "hidden": "The landlords' pages hidden now, longest hidden first.",
}
# `statements list | show | publish | …`, `reports list | show | close`, `waiting`, and `hide`, `unhide` and `hidden`
# (src/landlords/hiding.py), under the package's own names. Left out: `tidy-replies` (this site's `nightly` does that
# work), and `would-lapse` (this site's own `lapsing`, below, says the same as one line of JSON).
REPLIES_COMMANDS = shared.RepliesCommands(listed=("pending",), about_option="--landlord", withdraw_note_required=True,
                                          help=_HELP, tidy=None, would_lapse=None)

# The two groups are the site's own, so that each keeps the shape it had before the shared package as its callback
# (below); the package's commands join them.
reports_app = typer.Typer(help="Readers' reports of mistakes: list, show and close them. With no command, those still "
                               "open.")
statements_app = typer.Typer(help="Statements from landlords in their own words (the right of reply): list, show, "
                                  "publish, decline, update, withdraw and remove them, and read a statement's log. "
                                  "With no command, those waiting for a decision.")
app.add_typer(shared.replies_commands(_replies, REPLIES_COMMANDS, REPLIES_WORDING, about=_landlord,
                                      changed=_written_again,
                                      groups={"statements": statements_app, "reports": reports_app}))

# The shape these two commands had before the shared package: one command, with an option for each action
# (`landlords statements --publish 3 --checked "..."`, `landlords reports --close 2 --outcome "fixed alias"`). It
# still works for now, so that nothing the owner types from habit, or has written down, fails. The commands above
# (`landlords statements publish 3 --checked "..."`) are the way from here on, and the only one the docs give.
_OLD = "The old way of typing `landlords {new}`, kept for now"


def _not_done(exc: Exception) -> typer.Exit:
    typer.echo(f"Not done: {exc}")
    return typer.Exit(1)


@reports_app.callback(invoke_without_command=True)
def reports(ctx: typer.Context,
            close: int = typer.Option(None, help=_OLD.format(new="reports close N --outcome resolved --note \"...\"")),
            outcome: str = typer.Option("", help="with --close: what was done (kept privately as the note)")) -> None:
    if ctx.invoked_subcommand is not None:
        return
    desk = _replies()
    if close is None:
        for row in desk.reports():
            typer.echo(_report_line(row)[0])
        return
    said = outcome.strip()
    try:        # the old --outcome was free text: it is kept as the private note, and the report recorded as resolved
        if said.lower() in REPORT_OUTCOMES:
            desk.close(close, outcome=said.lower())
        else:
            desk.close(close, outcome="resolved", note=said)
    except NotDone as exc:
        raise _not_done(exc) from exc
    typer.echo(json.dumps({"closed": True}))


@statements_app.callback(invoke_without_command=True)
def statements(ctx: typer.Context,
               publish: int = typer.Option(None, help=_OLD.format(new="statements publish N --checked \"...\"")),
               checked: str = typer.Option("", help="with --publish: how you confirmed who sent it, for the log. Leave "
                                                    "the sender's email address out of it"),
               landlord: str = typer.Option("", help="with --publish: the landlord it speaks for (its slug), for a "
                                                     "statement about an area's page"),
               decline: int = typer.Option(None, help=_OLD.format(new="statements decline N --reason \"...\"")),
               update: int = typer.Option(None, help=_OLD.format(new="statements update N --text-file FILE")),
               text_file: Path = typer.Option(None, help="with --update: a file holding the new words"),
               name: str = typer.Option(None, help="with --update: the new name"),
               role: str = typer.Option(None, help="with --update: the new role"),
               link: str = typer.Option(None, help="with --update: the new link to the record (\"\" for none)"),
               withdraw: int = typer.Option(None, help=_OLD.format(new="statements withdraw N --reason \"...\"")),
               reason: str = typer.Option("", help="with --decline, --withdraw or --update: why"),
               show_all: bool = typer.Option(False, "--all", help=_OLD.format(new="statements list --all")),
               log: int = typer.Option(None, help=_OLD.format(new="statements log N"))) -> None:
    if ctx.invoked_subcommand is not None:
        return
    desk = _replies()

    def whole(row: Mapping[str, Any]) -> dict[str, Any]:
        return {**row, "words": word_count(row["text"]), "log": desk.log(row["id"])}

    if log is not None:
        for entry in desk.log(log):
            typer.echo(_log_line(entry)[0])
        return
    try:
        if publish is not None:
            try:
                about = _landlord(landlord) if landlord.strip() else None
            except ValueError as exc:
                raise NotDone(str(exc)) from exc
            desk.publish(publish, checked=checked, about=about)
            sid, kind = publish, "published"
        elif decline is not None:
            desk.decline(decline, reason)
            sid, kind = decline, "declined"
        elif update is not None:
            text = text_file.read_text(encoding="utf-8") if text_file else None
            desk.update(update, text=text, name=name, role=role, link=link, note=reason)
            sid, kind = update, "updated"
        elif withdraw is not None:
            if not reason.strip():
                raise NotDone("say why it is withdrawn (--reason), for the log")
            desk.withdraw(withdraw, reason)
            sid, kind = withdraw, "withdrawn"
        else:
            for row in desk.statements(None if show_all else "pending"):
                typer.echo(_statement_line(whole(row))[0])
            return
    except (NotDone, Refused) as exc:
        raise _not_done(exc) from exc
    done = whole(desk.statement(sid))
    typer.echo(_done_line(done | _written_again(done, kind)))


@app.command()
def lapsing() -> None:
    """What the next tidy would lapse, and nothing done: the statements nobody has decided in three months (each
    would be declined, and its email address deleted) and the reports open that long (each would lose its email
    address). Numbers, dates and ages only. Every list, every decision and `landlords nightly` tidy first, so look
    here before any of them if something may have waited that long."""
    from dataclasses import asdict

    typer.echo(json.dumps(asdict(_replies().would_lapse())))


@app.command()
def nightly() -> None:
    """The nightly housekeeping, run after the backup (deploy/landlords-backup.service). Email addresses are deleted
    when their time is up, from the shared package's tables and then from the site's old tables beside them; the
    words of searches that found nothing are deleted after 90 days (state.MISSED_KEPT_DAYS), and at once if they are
    shaped like a postcode or an address (state.looks_like_an_address; counted in "searches_deleted"); the
    old tables are dropped once their day has come; the copy of the database made before the move onto the shared
    package is deleted once it is older than the backups are kept; and, last, the file is written out afresh, so
    that nothing deleted is left in it. Before any of that, whatever a restore from a backup brought back is erased
    again; after it, what was written in a report closed more than six years ago is deleted
    (src/landlords/old_reports.py), and the day's erasures are noted (src/landlords/erased.py). It changes no page:
    a statement that lapses was never shown (one ended again after a restore is taken out of the pages, should it be
    in them), and the corrections log is made of what a closed report keeps. It prints what it did as one line of
    JSON, then one line about old reports, one about the record of erasures, and the shared package's line saying
    whether the file was written out afresh. Exits 1 if the old tables should have been dropped and
    could not be, or if the file could not be written out afresh on the second night running."""
    from landlords import erased, old_reports
    from landlords.state import State, erase_again, open_state

    settings = load_settings()
    if not settings.state_db.exists():
        typer.echo("No state database yet: nothing to tidy.")
        return
    db = open_state(settings, CLOCK)
    # first, so that everything below (the deleting by age, the old tables) works on the database as it should be
    erased_again = erase_again(settings, CLOCK)
    desk = _replies()
    lapsed, contacts = desk.lapse_undecided()
    out = {"emails_deleted": desk.forget_old_emails(), "statements_lapsed": lapsed, "report_emails_deleted": contacts,
           "searches_deleted": State(db).forget_old_missed()}
    desk.forget_old_counts()
    # after the deletions above, so that an address deleted tonight is gone from the old row tonight too
    retired = db.retire_old()
    out |= {"old_rows_cleared": retired.changed, "old_tables_dropped": list(retired.dropped),
            "old_copies_deleted": [p.name for p in db.forget_old_copies(BACKUPS_KEPT_DAYS)]}
    typer.echo(json.dumps(out))
    # what was written in a report closed more than six years ago goes (src/landlords/old_reports.py)
    typer.echo(old_reports.said(old_reports.forget_old_reports(settings.state_db, CLOCK.now())))
    # after the deletions above, so that a statement that lapsed tonight is in the record tonight
    typer.echo(erased.said(erased_again, erased.note(settings.state_db, CLOCK.now())))
    if retired.waiting_for:
        typer.echo("The old tables were due to be dropped and were not: the one-off import has not run "
                   f"({', '.join(retired.waiting_for)}). Start the site once, then run this again.")
    # Last: what was deleted above is then gone from the file itself. The shared package's step (wts-core 0.3.0)
    # reads SQLite's answer, which says when the site was using the file at that moment, says so, and counts the
    # nights it could not be done: one is ordinary and is tried again the next night; at two running, this fails.
    nights = shared.write_afresh(db, typer.echo)
    if retired.waiting_for or nights >= 2:
        raise typer.Exit(1)


# Backups of the state database (src/landlords/state.py, BACKUPS)
# The shared package's commands, printing this site's lines.

_BACKUP_ALERTS = AlertWording(
    no_backups="No backups have been made yet.",
    backup_stale="The last backup was made over two days ago ({name}).",
    server_only="Backups are kept on this server only: no off-site copy is set up.",
    no_offsite_yet="No off-site copy has been made yet; one is made with the next backup.",
    offsite_failed="The last off-site copy failed ({when}): {error}",
    offsite_stale="The last off-site copy was over two days ago ({day}).")

OPS_WORDING = shared.OpsWording(
    backup=shared.BackupWords(
        folder=None, keep=BACKUPS.keep, nothing_to_back_up="No state database yet: nothing to back up.",
        backed_up="Backed up to {archive} ({kept} kept)", failed="Backup failed: {error}",
        offsite_stored="Off-site copy: stored in {bucket}", offsite_not_set_up="Off-site copy: not set up",
        offsite_failed="Off-site copy failed: {error}",
        help="Copy the state database (readers' reports, statements, missed searches): the one thing that can't be "
             "rebuilt.",
        to_help="folder for the copies"),
    restore=shared.RestoreWords(
        archive_must_exist=False, says_aborted=False,
        confirm="Replace {state_db} with {archive}? Stop the site first.",
        restored="Restored {state_db} from {archive}", replaced="; the database it replaced is kept as {kept}",
        not_restored="Not restored: {error}",
        help="Put a backup of the state database back. Stop the site first. The copy is checked before anything is "
             "replaced, and the database it replaces is kept beside it.",
        archive_help="a backup: /backups/landlords-state-YYYYMMDD-HHMMSS.sqlite.gz", yes_help="don't ask first"),
    backup_check=shared.BackupCheckWords(
        folder="/backups", no_folder="error: there is no backup folder at {folder}", alert="{level}: {text}",
        up_to_date="Backups are up to date.", alerts=_BACKUP_ALERTS,
        help="Say whether the nightly backup and its off-site copy have stopped. Exits 1 if the last backup or copy "
             "is over two days old, or the last copy failed.",
        folder_help="the folder the backups are written to"),
    errors_to_stderr=False,
    offsite_help="Check the off-site backup bucket: whether the key works, and how many of this site's backups are "
                 "there.")



def _note_erased() -> None:
    """Before a backup or a restore: add to the record of erasures what the database has erased
    (src/landlords/erased.py), so a restore first records what the database it replaces had erased. Never in the way
    of the command itself."""
    from landlords import erased

    try:
        state_db = load_settings().state_db
        if state_db.with_name(state_db.name + ".before-restore").exists():
            return  # an earlier restore's kept copy is still there: nothing is touched until the owner has dealt with it
        erased.note(state_db, CLOCK.now())
    except Exception:  # noqa: BLE001 - a database too damaged to read is the very thing being restored
        logging.getLogger(__name__).warning("the record of erasures could not be brought up to date", exc_info=True)


# backup, restore, backup-check, offsite
app.add_typer(shared.ops_commands(SITE, load_settings, BACKUPS, OPS_WORDING, before=_note_erased))


@app.command("reapply-erased")
def reapply_erased() -> None:
    """After a restore: erase again what was erased after the backup was made (report contact addresses, ended
    statements), from the record kept beside the database. The site does the same when it starts and every night;
    this is for doing it at once, and for seeing what was put back."""
    from landlords import erased
    from landlords.state import erase_again

    typer.echo(erased.said(erase_again(load_settings(), CLOCK)))


tribunal_app = typer.Typer(no_args_is_help=True, help="The First-tier Tribunal's residential property decisions.")
app.add_typer(tribunal_app, name="tribunal")


@tribunal_app.command("fetch")
def tribunal_fetch(cap: int = typer.Option(None, help="the most decisions to fetch; [tribunal] cap_per_run if none")) -> None:
    """Fetch decisions not fetched before, newest first, one a second, up to the cap. Run it again to go on."""
    from landlords import fetch as fetch_
    from landlords import tribunal

    settings = load_settings()
    fetch_.run(settings, ["tribunal"])          # the finder's page, with the tribunal's names for its categories
    run = tribunal.fetch(settings, cap)
    typer.echo(json.dumps(tribunal.summary(run, float(settings.fetch.get("min_interval_seconds", 1.0)))))
    raise typer.Exit(1 if run.error else 0)


@tribunal_app.command("unmatched")
def tribunal_unmatched(most: int = typer.Option(50, help="how many names to list")) -> None:
    """Names of parties that look like a social landlord's but match no landlord: names to check, and add to
    data_static/aliases.csv where they are a landlord's (docs/OPERATIONS.md, "Tribunal decisions")."""
    from landlords.load.tribunal import read_unmatched

    for r in read_unmatched(load_settings())[:most]:
        typer.echo(f"{r['decisions']}\t{r['name']}\t{r['latest_case']} ({r['latest_date']})\t{r['example']}")


@app.command()
def missed(days: int = typer.Option(28)) -> None:
    """Searches that found nothing, most frequent first: names to consider adding as aliases."""
    from landlords.state import own

    for q, n in own(load_settings()).top_missed(days):
        typer.echo(f"{n}\t{q}")


@app.command()
def check(strict: bool = typer.Option(True, help="exit 1 if any check fails")) -> None:
    """Every row matched to a landlord, ranges, reconciliation to published figures, coverage, and movers."""
    from landlords import checks

    report = checks.run(load_settings())
    for c in report["checks"]:
        typer.echo(f"{'ok  ' if c['ok'] else 'FAIL'} {c['name']}: {c['detail']}")
    typer.echo(f"Report: {report['file']}")
    raise typer.Exit(1 if strict and not all(c["ok"] for c in report["checks"]) else 0)
