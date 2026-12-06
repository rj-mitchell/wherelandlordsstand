"""The weekly email's approval link: opening it never publishes; the button does, once; undo puts back the pages."""

import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from landlords import notify, publish
from landlords.api import create_app
from landlords.state import own


def _build(settings, name, failed=()):
    d = publish.builds_dir(settings) / name
    (d / "landlords" / "x").mkdir(parents=True)
    (d / "index.html").write_text(f"home {name}")
    (d / "landlords" / "x" / "index.html").write_text(f"landlord {name}")
    (d / "build-info.json").write_text(json.dumps({"build": name, "checks_failed": list(failed),
                                                   "new_file_titles": ["RSH: TSM 2025/26 full data (2025/26)"]}))


@pytest.fixture
def site(settings):
    _build(settings, "20261101-000000")
    _build(settings, "20261105-000000")
    publish.publish(settings, "20261101-000000")
    state = own(settings)
    return settings, state, TestClient(create_app(settings))


def test_opening_the_link_does_not_publish_but_the_button_does(site):
    settings, state, client = site
    token = state.add_approval("20261105-000000", 14)
    page = client.get(f"/admin/approve/{token}")
    assert page.status_code == 200 and "Publish these pages" in page.text and "TSM 2025/26" in page.text
    assert page.headers["x-robots-tag"] == "noindex" and page.headers["cache-control"] == "no-store"
    assert publish.current(settings) == "20261101-000000"             # still the old pages
    assert client.get(f"/admin/preview/{token}/landlords/x/").text == "landlord 20261105-000000"
    r = client.post(f"/admin/approve/{token}", follow_redirects=False)
    assert r.status_code == 303 and publish.current(settings) == "20261105-000000"
    assert "Undo" in client.get(f"/admin/approve/{token}").text
    client.post(f"/admin/approve/{token}")                                # pressing again changes nothing
    assert publish.current(settings) == "20261105-000000"
    client.post(f"/admin/rollback/{token}")
    assert publish.current(settings) == "20261101-000000"
    assert "taken down again" in client.get(f"/admin/approve/{token}").text


def test_bad_expired_and_failed_links_publish_nothing(site):
    settings, state, client = site
    assert client.get("/admin/approve/not-a-token").status_code == 404
    expired = state.add_approval("20261105-000000", 14)
    sqlite3.connect(settings.data_dir / "state.db").execute(
        "update approvals set expires = '2000-01-01T00:00:00+00:00'").connection.commit()
    assert client.post(f"/admin/approve/{expired}").status_code == 404
    _build(settings, "20261106-000000", failed=["a check"])
    token = state.add_approval("20261106-000000", 14)
    assert "can't be published" in client.get(f"/admin/approve/{token}").text
    assert client.post(f"/admin/approve/{token}").status_code == 409
    assert publish.current(settings) == "20261101-000000"


def test_preview_stays_inside_its_build(site):
    settings, state, client = site
    (settings.data_dir / "secret.txt").write_text("no")
    token = state.add_approval("20261105-000000", 14)
    for path in ("../../secret.txt", "..%2F..%2Fsecret.txt", "/etc/passwd"):
        assert client.get(f"/admin/preview/{token}/{path}").text != "no"
        assert "root:" not in client.get(f"/admin/preview/{token}/{path}").text


def test_only_a_hash_of_the_token_is_stored(site):
    settings, state, _ = site
    token = state.add_approval("20261105-000000", 14)
    stored = sqlite3.connect(settings.data_dir / "state.db").execute("select token_hash from approvals").fetchall()
    assert all(token not in row[0] for row in stored)


def test_the_email_by_smtp_for_development(settings, monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, context=None, timeout=None):
            sent.append((host, port))

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def login(self, user, password):
            sent.append(("login", user))

        def send_message(self, msg):
            sent.append(msg)

    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", FakeSMTP)
    monkeypatch.setenv("LANDLORDS_MAIL", "smtp")                       # for development only (src/landlords/notify.py)
    assert notify.send(settings, "s", "b").startswith("not sent: email by SMTP is not set up")
    monkeypatch.setenv("LANDLORDS_SMTP_USER", "sender@example.org")
    monkeypatch.setenv("LANDLORDS_SMTP_PASSWORD", "app-password")
    subject, body = notify.report({"build": "b1", "new_file_titles": ["RSH: TSM 2025/26"], "checks_failed": []},
                                  {"approve": "https://x/admin/approve/T", "preview": "https://x/p", "days": 14},
                                  {"open_reports": 2, "rights_due": ["Complaints (due 2026-11-10)"]})
    assert "to approve" in subject and "https://x/admin/approve/T" in body and "Publish button" in body
    assert "Readers' reports of mistakes waiting: 2" in body and "Complaints" in body
    # config/settings.toml names nobody ([publish] notify_to ships empty, which on the server means the owner:
    # docs/DECISIONS.md, 34), so by SMTP, the developer's way, it goes to the account that sends it
    assert settings.section("publish")["notify_to"] == ""
    assert notify.send(settings, subject, body) == "sent to sender@example.org"
    msg = sent[-1]
    assert msg["To"] == "sender@example.org" and "app-password" not in msg.as_string()
    monkeypatch.setenv("LANDLORDS_NOTIFY_TO", "someone@example.org")       # an address set: it goes there instead
    assert notify.send(settings, subject, body) == "sent to someone@example.org" and sent[-1]["To"] == "someone@example.org"


def test_the_approval_page_uses_the_live_builds_stylesheet(site):
    settings, state, client = site
    live = publish.builds_dir(settings) / "20261101-000000"
    (live / "assets.json").write_text(json.dumps({"styles.css": "assets/styles.0123456789.css",
                                                  "fonts.css": "assets/fonts.0123456789.css"}))
    token = state.add_approval("20261105-000000", 14)
    text = client.get(f"/admin/approve/{token}").text
    assert 'href="/assets/styles.0123456789.css"' in text and 'href="/assets/fonts.0123456789.css"' in text


def test_the_preview_serves_a_folders_page_at_its_slashed_address(site):
    """The pages link to folders ("../../areas/leeds/"), relative to the page, so the preview of a build must serve a
    folder's page at its address with the slash, or those links would lead out of the build (19 November 2026)."""
    settings, state, client = site
    token = state.add_approval("20261105-000000", 14)
    assert client.get(f"/admin/preview/{token}/").text == "home 20261105-000000"
    r = client.get(f"/admin/preview/{token}/landlords/x", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == f"/admin/preview/{token}/landlords/x/"
    # links in emails sent before still work: the preview is never sent on to a folder's address
    r = client.get(f"/admin/preview/{token}/index.html", follow_redirects=False)
    assert r.status_code == 200 and r.text == "home 20261105-000000"
    assert f"/admin/preview/{token}/\"" in client.get(f"/admin/approve/{token}").text


def _page(folder, address, title, text, head=""):
    path = folder / address / "index.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'<html><head><title>{title} | Where Landlords Stand</title>{head}</head><body>'
                    f'<main id="main" class="wrap">{text}</main></body></html>')


def test_the_approval_page_says_what_changes_against_the_live_pages(site):
    """Which pages' text changes (with links into the preview), which are new or go, how many change only outside
    their text, and which downloads change (20 November 2026: the page said only "new code or wording")."""
    settings, state, client = site
    live, new = (publish.builds_dir(settings) / b for b in ("20261101-000000", "20261105-000000"))
    for root, grade, head, csv in ((live, "C1", "", "a,b\n1,2\n"), (new, "C2", "<meta name=x>", "a,b\n1,3\n")):
        _page(root, "landlords/hyde", "Hyde Housing", f"Grade {grade}")
        _page(root, "areas/adur", "Adur", "Adur's landlords", head)
        _page(root, "status", "Status", f"Built {grade}")
        (root / "data").mkdir(exist_ok=True)
        (root / "data" / "landlords.csv").write_text(csv)
    _page(new, "landlords/abri", "Abri Group", "New")
    token = state.add_approval("20261105-000000", 14)
    page = client.get(f"/admin/approve/{token}").text
    assert "The text of 3 pages changes" in page                      # with the fixture's home and landlords/x
    assert f'<a href="/admin/preview/{token}/landlords/hyde/">Hyde Housing</a>' in page
    assert "New pages (1)" in page and f'<a href="/admin/preview/{token}/landlords/abri/">Abri Group</a>' in page
    # the area's head and the weekly status page: counted, not listed
    assert "2 other pages change only outside their text" in page and ">Adur<" not in page
    assert "Downloads that change: landlords.csv." in page


def test_a_good_link_is_never_too_many_tries_but_wrong_ones_are(site):
    """The preview's every page and file comes through the link: looking round it must not use up the minute
    before Publish is pressed (it did, 20 November 2026). Guessing links is still limited."""
    settings, state, client = site
    token = state.add_approval("20261105-000000", 14)
    for _ in range(30):
        assert client.get(f"/admin/preview/{token}/landlords/x/").status_code == 200
    assert client.post(f"/admin/approve/{token}", follow_redirects=False).status_code == 303
    answers = [client.get(f"/admin/approve/wrong-{i}").status_code for i in range(11)]
    assert answers == [404] * 10 + [429]
    assert client.get(f"/admin/approve/{token}").status_code == 200      # the good link still works
