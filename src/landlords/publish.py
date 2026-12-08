"""Updating, publishing and rolling back (docs/OPERATIONS.md).

* `landlords update` fetches new files, loads them, runs the checks, scores and builds the pages into a new folder,
  ``data/builds/<time>/``, with ``build-info.json`` (the checks, what is new) beside them. It never changes the live
  site. Run weekly.
* `landlords publish` points ``data/live`` at a build, by hand, after looking at the change report. A build whose
  checks failed is refused unless ``--force``.
* `landlords rollback` points ``data/live`` back at the build published before.

The last ``keep`` builds are kept, and never the live one or the one before it.
"""

from __future__ import annotations

import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

from landlords.config import Settings


def builds_dir(settings: Settings) -> Path:
    return settings.data_dir / "builds"


def live_link(settings: Settings) -> Path:
    return settings.data_dir / "live"


def history_path(settings: Settings) -> Path:
    return settings.data_dir / "published.jsonl"


def site_dir(settings: Settings) -> Path:
    """The published pages: data/live (`landlords publish`), or data/site while nothing is published."""
    live = live_link(settings)
    return live if live.exists() else settings.data_dir / "site"


def code_version() -> str:
    """A fingerprint of everything that shapes the pages besides the data: the code, config/ and data_static/.
    A new version of the site (merged and installed on the server) changes it, so the pages are rebuilt."""
    import hashlib

    from landlords.config import REPO_ROOT

    h = hashlib.sha256()
    for folder in ("src/landlords", "config", "data_static"):
        for path in sorted((REPO_ROOT / folder).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                h.update(str(path.relative_to(REPO_ROOT)).encode())
                h.update(path.read_bytes())
    return h.hexdigest()[:16]


def _info(settings: Settings, build: str | None) -> dict:
    path = builds_dir(settings) / (build or "-") / "build-info.json"
    return json.loads(path.read_text()) if path.exists() else {}


def update(settings: Settings, fetch: bool = True, notify: bool = True) -> dict:
    """The weekly update. Builds new pages only when something is new (files from the publishers, a new version of
    the site, a new address or launch switch in the server's settings, or a change in the councils Where Councils
    Stand covers); then asks the owner to approve them by
    email ([publish] in config/settings.toml). Nothing new goes live without the owner's approval, whether or not the
    site has launched (docs/DECISIONS.md, 12). Only the very first pages, when no pages are live, are published at
    once."""
    from landlords import area, checks, load, register, score, site
    from landlords import fetch as fetch_

    started = datetime.now(UTC)
    info: dict = {"build": started.strftime("%Y%m%d-%H%M%S"), "started": started.isoformat(timespec="seconds"),
                  "code_version": code_version(),
                  # set on the server (deploy/.env), not in the code: going public must rebuild the pages too
                  "site_settings": {"url": settings.section("site").get("url") or "",
                                    "launched": bool(settings.section("site").get("launched"))}}
    # turning measurement on or off rebuilds the pages too (docs/DECISIONS.md, 20); while it is off the key is left
    # out, so builds from before the switch existed compare as the same
    if site.measure_tag(settings):
        info["site_settings"]["measurement"] = site.measure_tag(settings)
    if fetch:
        results = fetch_.run(settings)
        new = [n for r in results for n in r.new]
        info["new_files"] = [n["file"] for n in new]
        info["new_file_titles"] = [f"{n['publisher']}: {n['title'] or n['file']} ({n['period']})" for n in new]
        info["fetch_failed"] = [f"{r.entry.source} {r.entry.period}: {r.error}" for r in results if r.error]
        info["waiting"] = [f"{r.entry.source} {r.entry.period}" for r in results if r.waiting]
        report = json.loads((settings.staging_dir / "fetch-report.json").read_text())
        info["unlisted"] = report.get("unlisted", [])
        # the councils Where Councils Stand covers, which council and area pages link to; the last good copy is kept
        # if that site can't be reached (docs/DECISIONS.md, 28)
        from landlords import sisters

        info["sister_councils"] = sisters.refresh(settings)
        # the First-tier Tribunal's decisions on GOV.UK, a capped number each week, newest first ([tribunal] in
        # config/settings.toml; docs/DECISIONS.md, 41). A failure is reported and the rest of the update goes on.
        from landlords import tribunal

        info["tribunal"] = tribunal.summary(tribunal.fetch(settings),
                                            float(settings.fetch.get("min_interval_seconds", 1.0)))
    info["loaded"] = load.run(settings)
    info["register"] = register.build(settings).__dict__
    # names matched to new rows, through the register just refreshed
    info["loaded"].update(load.run(settings, ["ombudsman", "tribunal"]))
    report = checks.run(settings)
    info["checks_failed"] = [f"{c['name']}: {c['detail']}" for c in report["checks"] if not c["ok"]]
    rights = next((c for c in report["checks"] if c["name"] == "rights page checked on time"), {})
    info["needs_attention"] = bool(info["checks_failed"] or info.get("fetch_failed"))
    from landlords.sisters import covered_version

    info["councils_covered"] = covered_version(settings)
    info["tribunal_version"] = tribunal_version(settings)

    live = current(settings)
    latest = sorted(p.name for p in builds_dir(settings).glob("*") if (p / "build-info.json").exists())
    last = _info(settings, latest[-1] if latest else None)
    something_new = (not latest or bool(info.get("new_files")) or last.get("code_version") != info["code_version"]
                     or last.get("site_settings") != info["site_settings"] or bool(info["register"].get("added"))
                     or last.get("councils_covered") != info["councils_covered"]
                     or last.get("tribunal_version", "") != info["tribunal_version"])
    if something_new:
        area.build(settings)
        info["scores"] = score.run(settings)
        out = builds_dir(settings) / info["build"]
        info["pages"] = site.build(settings, out)
        changes = settings.staging_dir / "change-report.json"
        if changes.exists():
            shutil.copy(changes, out / "change-report.json")
    else:
        info["build"] = None  # the pages would be the same as the last build's
    info["finished"] = datetime.now(UTC).isoformat(timespec="seconds")

    # What happens to a new build
    cfg = settings.section("publish")
    links = None
    if info["build"] and not info["checks_failed"]:
        if not live or cfg.get("mode") == "auto":
            why = ("the first pages, as no pages were live" if not live
                   else "pages are published without approval ([publish] mode = \"auto\")")
            (builds_dir(settings) / info["build"] / "build-info.json").write_text(json.dumps(info, default=str))
            publish(settings, info["build"])
            info["published"] = f"The new pages are live: {why}."
        else:
            from landlords.state import own

            days = int(cfg.get("approval_days", 14))
            token = own(settings).add_approval(info["build"], days)
            url = (settings.section("site").get("url") or "").rstrip("/")
            links = {"approve": f"{url}/admin/approve/{token}", "preview": f"{url}/admin/preview/{token}/",
                     "days": days}
            info["approval"] = "waiting for approval by email"
    if info["build"]:
        (builds_dir(settings) / info["build"] / "build-info.json").write_text(
            json.dumps(info, indent=2, default=str) + "\n")
    _prune(settings, int(cfg.get("keep_builds", 6)), {info["build"], live, current(settings)})

    # The weekly email
    from landlords.replies import open_complaints, open_replies
    from landlords.state import State, open_state

    db = open_state(settings)
    # asking what is waiting also deletes the email address of each statement withdrawn, declined or removed three
    # months ago, as every owner's command and `landlords nightly` do
    desk = open_replies(settings, db)
    waiting = desk.waiting()
    extra = {"rights_due": rights.get("rows") or [], "open_reports": waiting.reports,
             "open_complaints": open_complaints(desk),
             "pending_statements": waiting.statements, "missed": State(db).top_missed(7, 5)}
    from landlords.load.tribunal import read_unmatched

    extra["tribunal_unmatched"] = read_unmatched(settings)
    changes_path = settings.staging_dir / "change-report.json"
    extra["changes"] = json.loads(changes_path.read_text()) if changes_path.exists() else {}
    worth_sending = (info["build"] or info["checks_failed"] or info.get("fetch_failed") or info.get("unlisted")
                     or extra["rights_due"] or extra["open_reports"] or extra["pending_statements"])
    if notify and worth_sending:
        from landlords import notify as notify_

        subject, body = notify_.report({**info, "build": info["build"] or "no new pages"}, links, extra)
        info["email"] = notify_.send(settings, subject, body)
        if links and not notify_.delivered(info["email"]):
            # Nobody will hear of the new pages, so they would never be approved: fail, which emails the alerts address.
            # A letter left in the outbox is sent by the server after the update; if that fails, the unit fails too.
            info["needs_attention"] = True
            info["approval"] = f"waiting for approval, but the email was {info['email']}"
    else:
        info["email"] = "nothing to report" if notify else "not sent (--no-email)"

    # The status page in the live pages says when the site last looked, and whether new pages are waiting, every week
    from landlords import status

    info["status_page"] = "written" if status.refresh(settings) else "not written (no live pages with one)"

    with (settings.data_dir / "updates.jsonl").open("a") as fh:
        fh.write(json.dumps({k: info.get(k) for k in ("build", "finished", "needs_attention", "email", "published",
                                                        "approval")}
                            | {"new_files": len(info.get("new_files", [])), "checks_failed": len(info["checks_failed"])})
                 + "\n")
    return info


def tribunal_version(settings: Settings) -> str:
    """A fingerprint of the tribunal decisions matched to landlords: new pages are built when it changes, not each
    time GOV.UK publishes a decision that names no landlord here. "" while there are none."""
    import hashlib

    from landlords.load.common import MissingFile, read_table

    try:
        rows = read_table(settings, "tribunal")
    except MissingFile:
        return ""
    if not rows:
        return ""
    keys = sorted(json.dumps(r, sort_keys=True, default=str) for r in rows)
    return hashlib.sha256("\n".join(keys).encode()).hexdigest()[:16]


def current(settings: Settings) -> str | None:
    link = live_link(settings)
    return Path(os.readlink(link)).name if link.is_symlink() else None


def _point_live(settings: Settings, build: str) -> None:
    link = live_link(settings)
    tmp = link.with_name("live.tmp")
    if tmp.is_symlink() or tmp.exists():
        tmp.unlink()
    tmp.symlink_to(Path("builds") / build)
    os.replace(tmp, link)  # atomic: readers see the old site or the new one, never neither


def publish(settings: Settings, build: str | None = None, force: bool = False, keep: int = 6) -> dict:
    builds = sorted(p.name for p in builds_dir(settings).glob("*") if (p / "build-info.json").exists())
    if not builds:
        raise RuntimeError("no builds: run `landlords update` first")
    build = build or builds[-1]
    if build not in builds:
        raise RuntimeError(f"no build {build}")
    info = json.loads((builds_dir(settings) / build / "build-info.json").read_text())
    if info.get("checks_failed") and not force:
        raise RuntimeError(f"build {build} failed checks: {info['checks_failed']}. Fix them, or --force.")
    previous = current(settings)
    _point_live(settings, build)
    with history_path(settings).open("a") as fh:
        fh.write(json.dumps({"published": build, "previous": previous,
                             "at": datetime.now(UTC).isoformat(timespec="seconds"), "forced": force}) + "\n")
    _prune(settings, keep, {build, previous})
    _refresh_status(settings)
    return {"live": build, "previous": previous}


def _refresh_status(settings: Settings) -> None:
    """The live pages' status page, written again: it says whether new pages are waiting (src/landlords/status.py).
    And the statements from landlords, written again into the pages now live, in case one was published, changed or
    withdrawn after they were built (src/landlords/statements.py). Neither may stop a publish or an undo."""
    import logging

    from landlords import statements, status

    status.refresh(settings)
    try:
        statements.refresh(settings)
    except Exception as exc:  # noqa: BLE001 - see above
        logging.getLogger(__name__).warning("statements not written again: %s", exc)


def rollback(settings: Settings) -> dict:
    path = history_path(settings)
    history = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
    if not history or not history[-1].get("previous"):
        raise RuntimeError("nothing to roll back to")
    last = history[-1]
    if not (builds_dir(settings) / last["previous"]).exists():
        raise RuntimeError(f"the previous build {last['previous']} has been removed")
    _point_live(settings, last["previous"])
    with path.open("a") as fh:
        fh.write(json.dumps({"published": last["previous"], "previous": last["published"],
                             "at": datetime.now(UTC).isoformat(timespec="seconds"), "rollback": True}) + "\n")
    _refresh_status(settings)
    return {"live": last["previous"], "rolled_back_from": last["published"]}


def _prune(settings: Settings, keep: int, protect: set) -> None:
    from landlords import hiding

    builds = sorted(p for p in builds_dir(settings).glob("*") if p.is_dir())
    for p in builds[:-keep]:
        if p.name not in protect:
            shutil.rmtree(p)
            hiding.forget(settings, p)      # and what was kept of it while a landlord was hidden


def differences(settings: Settings, build: str) -> dict | None:
    """What a build changes, against the pages that are live, for the approval page: the pages whose own content
    differs and the new pages (each its address and title), the addresses of the pages gone, how many changed only outside their content (titles,
    descriptions, the data search engines read, the header and footer), and the downloads that differ. None if no
    other build is live to compare with."""
    import re

    from landlords.site_pages import UNDATED, main_text

    live = current(settings)
    if not live or live == build:
        return None
    old_root, new_root = builds_dir(settings) / live, builds_dir(settings) / build

    def pages(root: Path) -> dict[str, Path]:
        return {p.relative_to(root).as_posix().removesuffix("index.html"): p for p in root.rglob("index.html")}

    old, new = pages(old_root), pages(new_root)
    text, outside = [], 0
    def titled(address: str, html: str) -> tuple[str, str]:
        title = re.search(r"<title>(.*?)</title>", html, re.S)
        return address, (title[1].split(" | ")[0].strip() if title else address) or "Home"

    for address in sorted(old.keys() & new.keys()):
        before, after = old[address].read_text(), new[address].read_text()
        if before == after:
            continue
        if main_text(before) != main_text(after) and address not in UNDATED:
            text.append(titled(address, after))
        else:
            outside += 1

    def data(root: Path) -> dict[str, bytes]:
        return {p.name: p.read_bytes() for p in sorted((root / "data").glob("*.csv"))}

    old_data, new_data = data(old_root), data(new_root)
    return {"live": live, "text": text, "outside": outside,
            "added": [titled(a, new[a].read_text()) for a in sorted(new.keys() - old.keys())], "removed": sorted(old.keys() - new.keys()),
            "data": sorted(n for n in new_data if old_data.get(n) != new_data[n]),
            "data_removed": sorted(old_data.keys() - new_data.keys())}
