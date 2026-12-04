"""Links where the records meet: from a council's page here, and from each council area's page, to the council's
page on Where Councils Stand, where that site covers the council (docs/DECISIONS.md, 4).

Which councils it covers comes from Where Councils Stand's own list of councils (/api/councils): a council is covered
once its meetings have been loaded there. The first copy is kept with the code (``data_static/councils_covered.csv``);
the weekly update fetches the list again (``refresh``) and keeps its copy in the data folder, keeping the last good
copy, and saying so in its log, if that site can't be reached or answers with something that is not its list
(docs/DECISIONS.md, 28). Both sites use the ONS (GSS) code for a council, so the link is
``https://wherecouncilsstand.com/councils/<code>``. Nothing is asked of another site while a page is served.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from landlords.config import STATIC_DIR, Settings

log = logging.getLogger(__name__)

COVERED_SEED = STATIC_DIR / "councils_covered.csv"    # the copy kept with the code
FIELDS = ["gss", "name"]


def covered_path(settings: Settings) -> Path:
    """The copy the weekly update keeps fresh, in the data folder."""
    return settings.data_dir / "sisters" / "councils_covered.csv"


_read: dict[Path, tuple[float, dict[str, str]]] = {}


def councils_covered(settings: Settings) -> dict[str, str]:
    """The councils Where Councils Stand covers, code -> name: the update's copy, or the one kept with the code. Read
    again when the update writes a new copy."""
    path = covered_path(settings)
    if not path.is_file():
        path = COVERED_SEED
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return {}
    kept = _read.get(path)
    if kept is None or kept[0] != mtime:
        with open(path, newline="", encoding="utf-8") as fh:
            kept = (mtime, {r["gss"]: r["name"] for r in csv.DictReader(fh)})
        _read[path] = kept
    return kept[1]


def covered_version(settings: Settings) -> str:
    """A fingerprint of the councils covered: a change rebuilds the pages at the weekly update."""
    return hashlib.sha256(json.dumps(sorted(councils_covered(settings).items())).encode()).hexdigest()[:16]


def council_url(settings: Settings, gss: str) -> str:
    """The council's page on Where Councils Stand, if that site covers it; otherwise ""."""
    template = settings.section("sister_sites").get("where_councils_stand")
    if not gss or not template or gss not in councils_covered(settings):
        return ""
    return template.format(gss=gss)


def covered_listing(raw: Any) -> list[tuple[str, str]]:
    """The councils Where Councils Stand's /api/councils says it covers (their meetings loaded), as (code, name).
    Raises ValueError if ``raw`` is not that list, or none are covered."""
    rows = raw.get("councils") if isinstance(raw, dict) else None
    if not isinstance(rows, list):
        raise ValueError("the answer has no list of councils")
    covered = sorted({(c["gss"], c["name"].strip()) for c in rows
                      if isinstance(c, dict) and c.get("loaded") and isinstance(c.get("gss"), str) and c["gss"].strip()
                      and isinstance(c.get("name"), str) and c["name"].strip()})
    if not covered:
        raise ValueError(f"it lists {len(rows)} councils, none with their meetings loaded")
    return covered


def _get(settings: Settings) -> Any:
    import httpx

    url = settings.section("sister_sites")["where_councils_stand_list"]
    response = httpx.get(url, headers={"User-Agent": settings.fetch["user_agent"], "Accept": "application/json"},
                         timeout=settings.fetch.get("timeout_seconds", 60), follow_redirects=True)
    response.raise_for_status()
    return json.loads(response.text)


def _write(path: Path, covered: list[tuple[str, str]]) -> None:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(FIELDS)
    writer.writerows(covered)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".csv.part")
    tmp.write_text(out.getvalue(), encoding="utf-8")
    os.replace(tmp, path)
    _read.pop(path, None)


def refresh(settings: Settings, fetch: Callable[[Settings], Any] = _get, seed: bool = False) -> dict[str, Any]:
    """Fetch Where Councils Stand's list of councils again (one request) and write the councils it covers to the
    data folder's copy (``seed``: to the copy kept with the code, to commit). If the site can't be reached, or its
    answer is not the list, or covers fewer than half as many councils as the last good copy, the last good copy is
    kept, and the log says so. Never raises."""
    path = COVERED_SEED if seed else covered_path(settings)
    before = councils_covered(settings) if not seed else _seed()
    try:
        covered = covered_listing(fetch(settings))
        if before and len(covered) < len(before) / 2:
            raise ValueError(f"it covers {len(covered)} councils, against {len(before)} in the last copy")
    except Exception as exc:  # timeouts, HTTP errors, an answer that is not JSON or not the list: never stop the update
        log.warning("Where Councils Stand's list of councils not updated, the last good copy kept: %s", exc)
        return {"error": f"{exc.__class__.__name__}: {str(exc)[:200]}", "kept": len(before)}
    _write(path, covered)
    now = {gss for gss, _ in covered}
    return {"covered": len(now), "added": len(now - set(before)), "removed": len(set(before) - now)}


def _seed() -> dict[str, str]:
    if not COVERED_SEED.is_file():
        return {}
    with open(COVERED_SEED, newline="", encoding="utf-8") as fh:
        return {r["gss"]: r["name"] for r in csv.DictReader(fh)}
