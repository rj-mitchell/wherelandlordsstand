"""The website's server (`landlords serve`): the published pages, and three small endpoints.

* ``POST /api/corrections``: a reader reports a mistake, or something unfair (its ``kind``). The form works without
  JavaScript (it posts, then goes to a thank-you page). The report is kept in ``data/state.db`` until it is dealt with;
  the email address, if given, is deleted when the report is closed (`landlords reports close`). Like the statement
  form, it has a hidden field people leave empty: a post with it filled in is thanked, and nothing is kept.
* ``POST /api/statements``: a landlord, or someone acting for it, sends a statement in its own words to show beside
  what the site says about it (the right of reply). It is kept as pending until the owner publishes or declines it
  (`landlords statements`).
* ``POST /api/missed``: a search that found no landlord with a page (search.js). Only the words searched
  (normalised, at most 80 characters) and the day are kept, as a count, so names people look for can be added. No
  address or identifier is stored, and words shaped like a postcode or a home's address are never kept
  (``state.looks_like_an_address``; search.js doesn't send them either).

Reports and statements are kept, and their rules applied, by the Where They Stand sites' shared package (wts-core,
``wts_core.replies``); what this site passes to it is in src/landlords/replies.py, and how a statement is shown on the
pages in src/landlords/statements.py. The limit on posts is the package's too (``wts_core.usage.RateLimiter``).

``GET /api/check`` answers the charity's nightly check of its sites, with counts and ages only (how many reports and
statements are waiting and for how long, how many of the reports are complaints about how information is handled,
how old the newest backup is), and only to the family's check token (``LANDLORDS_CHECK_TOKEN`` in deploy/.env;
wts-core docs/adr/0010). With no token set, the address isn't there.

``GET /.well-known/security.txt`` says how to report a security problem (RFC 9116; SECURITY.md): the file kept with
the code (src/landlords/static/security.txt), which every build also writes into its pages.

When the site starts it erases again whatever a restore from a backup brought back (src/landlords/erased.py), and
deletes any search kept with words shaped like a postcode or an address (``State.forget_addresses``).

No cookies, no logs of visits (uvicorn's access log is off), and a content security policy that allows nothing from
other sites. While the measurement switch is on ([ads] in config/settings.toml; docs/DECISIONS.md, 20), the policy
adds the hosts the Google tag needs, from the family kit's measure-csp.json, and nothing else (``csp``). On the shared
server the front door sends its own policy in place of this one (docs/DEPLOY.md, "Measurement").
"""

from __future__ import annotations

import json
import logging
import re
from hashlib import sha256
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from wts_core.cli import backup_ages, check_route
from wts_core.ports import SYSTEM_CLOCK, Clock
from wts_core.replies import Refused
from wts_core.usage import RateLimiter, client_address

from landlords import erased
from landlords.config import SITE, Settings
from landlords.publish import site_dir
from landlords.register import normalise
from landlords.replies import RULES, beside, open_complaints, open_replies, report_kind
from landlords.state import BACKUPS, State, erase_again, looks_like_an_address, open_state

MAX_BODY = 20000                    # bytes of a posted report or statement that are read
log = logging.getLogger(__name__)
PER_MINUTE = 10                     # posts a minute from one visitor
FORGET_OVER = 50_000                # visitors remembered before those with nothing in the last minute are forgotten
BACKUPS_DIR = Path("/backups")      # where the server's nightly backup is written (deploy/docker-compose.yml)
# The family's policy (the charity's privacy plan of December 2026; docs/DECISIONS.md, 33), and stricter where this
# site already was: everything from the site alone, no inline styles or scripts, no plug-ins (object-src), no <base>
# at all, forms sent to the site only, and no other site may frame a page.
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; object-src 'none'; "
       "form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
# How to report a security problem (RFC 9116), kept with the site's other static files
SECURITY_TXT = Path(__file__).parent / "static" / "security.txt"
# The hosts the Google tag needs, by directive, while measuring: the family kit's list (never edited here)
MEASURE_CSP = Path(__file__).parent / "family" / "measure-csp.json"


def csp(measure: bool) -> str:
    """The content security policy: ``CSP``, or while measuring the same with the kit's hosts added to each directive
    it names (a directive the policy lacks starts from 'self', as default-src gave it)."""
    if not measure:
        return CSP
    directives = [d.strip() for d in CSP.split(";") if d.strip()]
    for name, hosts in json.loads(MEASURE_CSP.read_text()).items():
        if not isinstance(hosts, list):
            continue
        at = next((i for i, d in enumerate(directives) if d.split()[0] == name), None)
        if at is None:
            directives.append(" ".join([name, "'self'", *hosts]))
        else:
            directives[at] = " ".join([directives[at], *hosts])
    return "; ".join(directives)


# What the site sends when it is run without the shared front door, which sends the family's set in place of these
# (Where MPs Stand's deploy/Caddyfile). The same set, but for the two places this site was already stricter: no
# referrer at all, where the family sends the site's name alone to another site, and base-uri 'none'.
HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    # a year, and no preload; a browser takes it only over https, so it does nothing on a developer's computer
    "Strict-Transport-Security": "max-age=31536000",
    # nothing on the site uses these, so no page, and nothing a page loads, may ask for them
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
}


def prefill(html: str, kind: str = "", page: str = "", part: str = "") -> str:
    """The report form or the statement form with a choice made: the radio button for ``kind`` checked, the page's
    address filled in, and the part of the page chosen. Only the form's own fields are touched, and what is filled in
    is escaped."""
    from html import escape

    kind = report_kind(kind)
    if kind and f'name="kind" value="{kind}"' in html:
        html = re.sub(r'(name="kind" value="[\w-]+") checked>', r"\1>", html)
        html = html.replace(f'name="kind" value="{kind}">', f'name="kind" value="{kind}" checked>')
    if page:
        html = html.replace('id="page" name="page" value=""', f'id="page" name="page" value="{escape(page[:300])}"', 1)
    if part and re.fullmatch(r"[a-z]{1,20}", part):
        html = html.replace(f'<option value="{part}">', f'<option value="{part}" selected>', 1)
    return html


def posted(body: bytes, is_json: bool, keep_blank: bool = False) -> dict:
    """The fields of a posted form, or of a JSON object. Raises ValueError if a JSON body can't be read as one."""
    if not is_json:
        return {k: v[0] for k, v in parse_qs(body.decode("utf-8", "replace"), keep_blank_values=keep_blank).items()}
    data = json.loads(body or b"{}")
    if not isinstance(data, dict):
        raise ValueError("not a JSON object")
    return data


def counted_by(address: str | None) -> str:
    """What the limit on posts counts a visitor by: a short hash of their address, never the address itself. It is
    held in memory for a minute or so and never written down."""
    return sha256((address or "").encode()).hexdigest()[:16]


def cache_control(path: str) -> str:
    """How long Cloudflare and browsers may keep a file. Everything under /assets/ has a fingerprint of its content in
    its name ("styles.3f9a2c1d.css", src/landlords/site.py), so it never changes under that name and can be kept for a
    year, as the shared front door also says. Everything else (pages, downloads, names.json) changes with each update,
    so it is checked with the server each time: Cloudflare would otherwise keep a CSS, JS or CSV file for two hours by
    default and serve the old one after an update."""
    if path.startswith("/assets/"):
        return "public, max-age=31536000, immutable"
    return "no-cache"


# A path that can safely be sent back in a Location header as it came: no backslash, quote or space, and no leading
# "//" (which a browser would read as another site's address)
SAFE_PATH = re.compile(r"/(?!/)[A-Za-z0-9._~%!$&'()*+,;=:@/-]*")


def folder_address(scope: dict) -> str | None:
    """Where a request for a page's ".../index.html" should go: its folder ("/landlords/x/"), with the same query.
    None for any other address, and for the pages of a build waiting for approval (/admin/preview/...), which are
    served as they are."""
    raw = scope.get("raw_path") or scope["path"].encode()
    path = raw.decode("latin-1")
    if not path.endswith("/index.html") or path.startswith("/admin/") or not SAFE_PATH.fullmatch(path):
        return None
    query = scope.get("query_string", b"").decode("latin-1")
    return path.removesuffix("index.html") + (f"?{query}" if query else "")


# Pages that moved, from the old address's first folder to the new one: the Press page is "Use it" since kit 2.8.0,
# its logo files with it, and Terms and Accessibility are sections of "The small print" (docs/DECISIONS.md, 32).
# /methodology, the footer's word for the method page, and /developers, where Where MPs Stand describes its data,
# are the addresses people guess for /method/ and /data/ (docs/DECISIONS.md, 36).
# A moved page keeps its query string; "Use it" keeps the rest of the address (/press/mark.svg is /use-it/mark.svg),
# and a link's #anchor stays with the browser. The two old pages' sections are their new #anchors.
MOVED = {"press": ("use-it", ""), "terms": ("small-print", "#terms"), "accessibility": ("small-print", "#accessibility"),
         "methodology": ("method", ""), "developers": ("data", "")}
MOVED_PATH = re.compile(r"/(press|terms|accessibility|methodology|developers)(/.*)?")


def moved_address(scope: dict, live: Path) -> str | None:
    """Where a request for a moved page should go, for good (301), given from the site's root; None if it hasn't
    moved, or the live pages are older than the move (they still have the page at its old address, so it's served)."""
    m = MOVED_PATH.fullmatch(scope["path"])
    if not m:
        return None
    folder, anchor = MOVED[m[1]]
    if not (live / folder / "index.html").is_file():
        return None
    rest = (m[2] or "/") if not anchor else "/"
    if not SAFE_PATH.fullmatch(rest):
        rest = "/"
    query = scope.get("query_string", b"").decode("latin-1")
    return f"/{folder}{rest}" + (f"?{query}" if query else "") + anchor


def stylesheets(settings: Settings) -> list[str]:
    """The live build's stylesheets, for the API's own pages (assets.json, written by the build): the family kit's
    (kit.css; a build made before kit 2.7.0 has its fonts.css and family.css instead), then the site's own."""
    try:
        names = json.loads((site_dir(settings) / "assets.json").read_text())
        return ["/" + names[n] for n in ("kit.css", "fonts.css", "family.css", "styles.css") if n in names]
    except (OSError, ValueError, KeyError):
        return ["/styles.css"]   # a build made before assets/ (it kept its stylesheet at the top)


class LiveFiles(StaticFiles):
    """Static files from whichever build is live now, so `landlords publish` and `rollback` take effect at once."""

    def __init__(self, settings: Settings):
        self.settings = settings
        super().__init__(directory=site_dir(settings), html=True, check_dir=False)

    def lookup_path(self, path: str):
        self.all_directories = [site_dir(self.settings)]
        return super().lookup_path(path)

    async def get_response(self, path: str, scope):
        """As StaticFiles, but a folder asked for without its slash ("/areas/adur") is moved for good (301) to the
        address with it, given from the site's root, so it keeps whatever scheme the visitor used (StaticFiles sends
        a 307 to an address it builds itself, which behind a proxy can start http://)."""
        response = await super().get_response(path, scope)
        if response.status_code in (307, 308) and not scope["path"].endswith("/"):
            raw = (scope.get("raw_path") or scope["path"].encode()).decode("latin-1")
            if SAFE_PATH.fullmatch(raw):
                query = scope.get("query_string", b"").decode("latin-1")
                return RedirectResponse(raw + "/" + (f"?{query}" if query else ""), status_code=301)
        return response


def create_app(settings: Settings, behind_proxy: bool = False, clock: Clock = SYSTEM_CLOCK) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    db = open_state(settings, clock)
    state = State(db)
    replies = open_replies(settings, db, clock)
    # A restore from a backup must not bring back what was erased after the backup was made (src/landlords/erased.py):
    # whatever the record of erasures says and this database does not is erased again before a request is served.
    try:
        put_back = erase_again(settings, clock)
        if any(put_back.values()):
            log.warning(erased.said(put_back))
    except Exception:  # noqa: BLE001 - the site still starts; `landlords nightly` tries again and says so
        log.exception("what was erased before a restore could not be erased again at start")
    # Searches kept with words shaped like a postcode or an address, from before the site refused them (6 December
    # 2026) or put back by a restore, are deleted before a request is served; `landlords nightly` does it too.
    try:
        if gone := state.forget_addresses():
            log.warning("%d missed search(es) shaped like a postcode or an address deleted", gone)
    except Exception:  # noqa: BLE001 - the site still starts; `landlords nightly` deletes them
        log.exception("missed searches shaped like an address could not be deleted at start")
    # at most ten posts a minute from one visitor, counted in memory only (the shared package's limiter)
    limiter = RateLimiter(PER_MINUTE, forget_over=FORGET_OVER, clock=clock)

    def visitor(request: Request) -> str:
        """The visitor, as the limiter counts them. Behind the front door their address is the first in
        X-Forwarded-For."""
        return counted_by(client_address(request.headers, request.client.host if request.client else None,
                                         behind_proxy=behind_proxy, trust_forwarded_first=True))

    # One address for each page: ".../index.html" is sent, for good, to its folder, the address every link and the
    # canonical link use (search engines otherwise list both); a page that moved, to its new address (MOVED). Added before the headers below, so the redirect gets them.
    @app.middleware("http")
    async def one_address(request: Request, call_next):
        if request.method in ("GET", "HEAD") and (to := folder_address(request.scope)
                                                  or moved_address(request.scope, site_dir(settings))):
            return RedirectResponse(to, status_code=301)
        return await call_next(request)

    from landlords.site import measure_tag

    sent = {**HEADERS, "Content-Security-Policy": csp(bool(measure_tag(settings)))}

    @app.middleware("http")
    async def headers(request: Request, call_next):
        response = await call_next(request)
        for k, v in sent.items():
            response.headers.setdefault(k, v)
        response.headers.setdefault("Cache-Control", cache_control(request.url.path))
        return response

    @app.get("/api/health")
    def health():
        info = site_dir(settings) / "build-info.json"
        return {"ok": True, "build": json.loads(info.read_text()).get("build") if info.exists() else None}

    @app.post("/api/corrections")
    async def corrections(request: Request):
        if not limiter.allow(visitor(request)):
            return JSONResponse({"ok": False, "error": "too many reports; try again in a minute"}, status_code=429)
        body = (await request.body())[:MAX_BODY]
        is_json = request.headers.get("content-type", "").startswith("application/json")
        try:
            data = posted(body, is_json)
        except ValueError:
            return JSONResponse({"ok": False, "error": "the report couldn't be read; please send it again"},
                                status_code=400)
        page, message, email = (str(data.get(k, "")).strip() for k in ("page", "message", "email"))
        if email and "@" not in email:
            email = ""
        try:
            # The hidden field people leave empty, as on the statement form: when a robot has filled it in, nothing
            # is kept and no number comes back. What is too long is refused, never cut to fit and kept.
            rid = replies.report(kind=str(data.get("kind", "")), page=page, message=message, contact=email,
                                 trap=str(data.get("website", "")))
        except Refused as exc:
            return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
        if is_json:
            return {"ok": True} if rid is None else {"ok": True, "id": rid}
        return RedirectResponse("/corrections/thanks.html", status_code=303)

    @app.post("/api/statements")
    async def statements_(request: Request):
        """A statement in a landlord's own words, kept as pending (src/landlords/replies.py). The form works without
        JavaScript: it posts, then goes to a thank-you page, or to a page that says what to change."""
        is_json = request.headers.get("content-type", "").startswith("application/json")
        if not limiter.allow(visitor(request)):
            return JSONResponse({"ok": False, "error": "too many tries; try again in a minute"}, status_code=429)
        body = await request.body()
        data: dict | None = None            # None until the body has been read
        try:
            # Nothing sent is cut to fit and kept (a statement is published as written or declined, never edited):
            # what is too long, here or in the shared rules, is refused with words for the sender.
            if len(body) > MAX_BODY:
                raise Refused(f"What you sent is too long. A statement can be up to {RULES.max_words} words.")
            try:
                data = posted(body, is_json, keep_blank=True)
            except ValueError:
                raise Refused("We couldn't read what was sent. Please send it again.") from None
            sent = {k: str(data.get(k, "") or "") for k in ("name", "role", "page", "part", "text", "link", "email")}
            # the hidden field people leave empty: when a robot has filled it in, it is thanked and nothing is kept
            sid = replies.submit(name=sent["name"], role=sent["role"], item=beside(sent["page"], sent["part"]),
                                 text=sent["text"], link=sent["link"], email=sent["email"],
                                 trap=str(data.get("website", "")))
        except Refused as exc:
            if is_json:
                return JSONResponse({"ok": False, "error": str(exc)}, status_code=400)
            from html import escape

            # Their words are given back whole, to copy: what is too long is theirs to shorten, not ours to cut
            words = "</p>" if data is None else (
                f' Here it is too, so you can copy it.</p><label class="wts-label" for="words">Your statement</label>'
                f'<textarea class="wts-field" id="words" rows="8" readonly>{escape(str(data.get("text", "")))}</textarea>')
            return admin_page("Your statement wasn't sent", (
                f"<p>{escape(str(exc))}</p><p>Go back to the form to change it: your browser should still have what "
                f'you wrote.{words}<p><a href="/named/#send">Back to the form</a></p>'), 400)
        if is_json:
            return {"ok": True} if sid is None else {"ok": True, "id": sid}
        return RedirectResponse("/named/thanks.html", status_code=303)

    # The report form and the statement form, with a choice made by the link that led there: ?kind= picks the kind of
    # report ("wrong", "unfair", "takedown", "data-protection", "other", or the sister sites' words for them) and
    # ?page= fills in the page, so "If you're named" can start each route. Without a query the page is served as it was built. Their
    # ".../index.html" addresses are sent here with the query (one_address).
    def prefilled(page: str, request: Request):
        path = site_dir(settings) / page / "index.html"
        if not path.is_file():
            return admin_page("Page not found", "<p>That page isn't on the site.</p>", 404)
        q = request.query_params
        if not (q.get("kind") or q.get("page") or q.get("part")):
            return FileResponse(path)
        return HTMLResponse(prefill(path.read_text(), q.get("kind", ""), q.get("page", ""), q.get("part", "")))

    @app.api_route("/corrections/", methods=["GET", "HEAD"])
    def corrections_page(request: Request):
        return prefilled("corrections", request)

    @app.api_route("/named/", methods=["GET", "HEAD"])
    def named_page(request: Request):
        return prefilled("named", request)

    @app.post("/api/missed")
    async def missed(request: Request):
        if not limiter.allow(visitor(request)):
            return JSONResponse({"ok": False}, status_code=429)
        try:
            data = posted((await request.body())[:2000], True)
        except ValueError:
            return JSONResponse({"ok": False}, status_code=400)
        # normalised before it is cut, so a postcode or an address after the 80th character is still seen
        words = normalise(str(data.get("q", ""))[:2000])
        q = words[:80]
        # words shaped like a postcode or an address are never kept (State.missed), though search.js never sends them
        noted = len(q) >= 2 and not looks_like_an_address(words) and state.missed(q)
        # "noted": whether the words were kept, so search.js says so only when it's true ([search] noted)
        return {"ok": True, "noted": noted}

    # Approving a new build (publish.py): the link in the weekly email
    # Opening the link never publishes (mail scanners open links): it shows the report and a button, which posts.

    def admin_page(title: str, body: str, status: int = 200) -> HTMLResponse:
        from html import escape

        from landlords.site import BODY

        html = (f'<!doctype html><html lang="en-GB"><head><meta charset="utf-8"><meta name="viewport" '
                f'content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">'
                f'<meta name="color-scheme" content="light dark"><title>{escape(title)}</title>'
                + "".join(f'<link rel="stylesheet" href="{href}">' for href in stylesheets(settings))
                + f'</head><body class="{BODY}">'
                f'<main id="main" class="wts-wrap"><h1>{escape(title)}</h1>{body}</main></body></html>')
        return HTMLResponse(html, status_code=status, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})

    def approval_or_404(request: Request, token: str):
        # Only a wrong or expired link counts against the limit (which is there to stop links being guessed): a
        # good one is never refused, as its preview's every page, style sheet and font comes through it, and ten of
        # those used to use up the minute before Publish was pressed (20 November 2026).
        a = state.approval(token)
        info_path = settings.data_dir / "builds" / (a["build"] if a else "-") / "build-info.json"
        if not a or not info_path.exists():
            if not limiter.allow(visitor(request)):
                return None, admin_page("Too many tries", "<p>Try again in a minute.</p>", 429)
            return None, admin_page("This link has expired", "<p>It is no longer valid, or its pages have been "
                                    "cleared away. The next weekly update sends a new one.</p>", 404)
        return (a, json.loads(info_path.read_text())), None

    def changes(build: str, token: str) -> str:
        """What these pages change, against the live ones (publish.differences), with links into the preview."""
        from html import escape
        from urllib.parse import quote

        from landlords.publish import differences

        d = differences(settings, build)
        if d is None:
            return ""
        shown = 25

        def links(rows: list[tuple[str, str]]) -> str:
            items = "".join(f'<li><a href="/admin/preview/{quote(token)}/{quote(address)}">{escape(title)}</a></li>'
                            for address, title in rows[:shown])
            more = f"<li>and {len(rows) - shown:,} more</li>" if len(rows) > shown else ""
            return f"<ul>{items}{more}</ul>"

        parts = ["<h2>What changes on the site</h2>"]
        if d["text"]:
            parts.append(f"<p>The text of {len(d['text']):,} page{'s' if len(d['text']) != 1 else ''} changes:</p>"
                         + links(d["text"]))
        else:
            parts.append("<p>No page's text changes.</p>")
        if d["added"]:
            parts.append(f"<p>New pages ({len(d['added']):,}):</p>" + links(d["added"]))
        if d["removed"]:
            parts.append(f"<p>Pages that go ({len(d['removed']):,}):</p><ul>"
                         + "".join(f"<li>/{escape(a)}</li>" for a in d["removed"][:shown]) + "</ul>")
        if d["outside"]:
            parts.append(f"<p>{d['outside']:,} other page{'s' if d['outside'] != 1 else ''} change only outside "
                         "their text: the page title, the description search engines show, the data they read, or "
                         "the header and footer. The status and press pages, which change every week, are counted "
                         "here too.</p>")
        if d["data"] or d["data_removed"]:
            parts.append("<p>Downloads that change: " + escape(", ".join(d["data"] + d["data_removed"])) + ".</p>")
        return "".join(parts)

    def summary(info: dict, token: str) -> str:
        from html import escape

        new = info.get("new_file_titles") or []
        failed = info.get("checks_failed") or []
        parts = [f"<p>Built {escape(str(info.get('finished', '')))[:16].replace('T', ' ')}.</p>"]
        parts.append("<h2>New files from the publishers</h2>" + (
            "<ul>" + "".join(f"<li>{escape(t)}</li>" for t in new) + "</ul>" if new else
            "<p>None: these pages have new code or wording.</p>"))
        try:
            parts.append(changes(info.get("build") or "", token))
        except Exception:  # noqa: BLE001 - the page must still offer the button
            log.exception("the changes against the live pages were not worked out")
        parts.append("<h2>Checks</h2>" + ("<p>All passed.</p>" if not failed else
                     "<ul>" + "".join(f"<li>{escape(f)}</li>" for f in failed) + "</ul>"))
        return "".join(parts)

    @app.get("/admin/approve/{token}")
    def approve_page(request: Request, token: str):
        from landlords.publish import current

        got, err = approval_or_404(request, token)
        if err:
            return err
        a, info = got
        if a["published_at"]:
            live = current(settings) == a["build"] and not a["rolled_back_at"]
            body = f"<p>These pages were published on {a['published_at'][:16].replace('T', ' ')}.</p>"
            if a["rolled_back_at"]:
                body += "<p>They were taken down again, and the pages before them put back.</p>"
            elif live:
                body += (f'<form method="post" action="/admin/rollback/{token}"><p><button class="wts-button" type="submit">'
                         "Undo: put back the previous pages</button></p></form>")
            return admin_page("Published", body)
        body = summary({**info, "build": a["build"]}, token) + f'<p><a href="/admin/preview/{token}/">Look at the new pages</a></p>'
        if info.get("checks_failed"):
            body += "<p>These pages can't be published until the failed checks are fixed.</p>"
        else:
            body += ('<form method="post"><p><button class="wts-button" type="submit">Publish these pages</button></p></form>'
                     "<p class=\"hint\">If you do nothing, the site keeps its current pages.</p>")
        return admin_page("New pages to approve", body)

    @app.post("/admin/approve/{token}")
    def approve(request: Request, token: str):
        from landlords import publish as publish_

        got, err = approval_or_404(request, token)
        if err:
            return err
        a, info = got
        if not a["published_at"]:
            if info.get("checks_failed"):
                return admin_page("Not published", "<p>Its checks failed: it needs fixing first.</p>", 409)
            publish_.publish(settings, a["build"])
            state.mark(token, "published_at")
        return RedirectResponse(f"/admin/approve/{token}", status_code=303)

    @app.post("/admin/rollback/{token}")
    def undo(request: Request, token: str):
        from landlords import publish as publish_

        got, err = approval_or_404(request, token)
        if err:
            return err
        a, _ = got
        if a["published_at"] and not a["rolled_back_at"] and publish_.current(settings) == a["build"]:
            publish_.rollback(settings)
            state.mark(token, "rolled_back_at")
        return RedirectResponse(f"/admin/approve/{token}", status_code=303)

    @app.get("/admin/preview/{token}/{path:path}")
    def preview(request: Request, token: str, path: str):
        got, err = approval_or_404(request, token)
        if err:
            return err
        root = (settings.data_dir / "builds" / got[0]["build"]).resolve()
        target = (root / path).resolve()
        if target.is_dir():
            # a folder's page, at its address with the slash, so the page's relative links lead within the build
            if path and not path.endswith("/") and target.is_relative_to(root):
                return RedirectResponse(f"/admin/preview/{token}/{path}/", status_code=301)
            target = target / "index.html"
        if not target.is_relative_to(root) or not target.is_file():
            return admin_page("Not found", "<p>That page isn't in this build.</p>", 404)
        return FileResponse(target, headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex"})

    # The charity's nightly check of its sites (wts-core docs/adr/0010)
    # Counts and ages only, and only to the family's check token. With no token set there is no such address: it
    # is answered as any missing page is.
    if SITE.env("CHECK_TOKEN"):
        check = check_route(SITE, token=SITE.env("CHECK_TOKEN"), replies=replies, clock=clock,
                            backups=lambda: backup_ages(BACKUPS_DIR, BACKUPS, clock=clock))

        @app.get("/api/check")
        def api_check(request: Request):
            if not limiter.allow(visitor(request)):
                return JSONResponse({}, status_code=429)
            status, body = check(request.headers.get("authorization"))
            if status == 200 and isinstance(body.get("waiting"), dict):
                # how many of the open reports are complaints about how information is handled, which the law says
                # are acknowledged within 30 days: a count, as the rest are (Where MPs Stand's deploy/waiting-alert.sh
                # reads it, for every site on the server)
                body["waiting"]["complaints"] = open_complaints(replies)
            return JSONResponse(body, status_code=status, headers={"Cache-Control": "no-store"})

    # How to report a security problem (RFC 9116; SECURITY.md). Answered from the file kept with the code, which every
    # build also writes into its pages (src/landlords/site.py, write_assets): so it is there from the moment new code
    # is running, and a renewed Expires does not wait for the next pages to be approved.
    @app.api_route("/.well-known/security.txt", methods=["GET", "HEAD"])
    def security_txt():
        return FileResponse(SECURITY_TXT, media_type="text/plain; charset=utf-8")

    # /landlords/ is the folder of every landlord's page, but the list of them is the home page
    @app.api_route("/landlords/", methods=["GET", "HEAD"])
    @app.api_route("/landlords", methods=["GET", "HEAD"])
    def landlords_list():
        return RedirectResponse("/", status_code=301)

    app.mount("/", LiveFiles(settings), name="site")
    return app
