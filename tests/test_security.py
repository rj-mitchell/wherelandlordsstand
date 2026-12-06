"""The security headers, security.txt, SECURITY.md and the check on the tests' email addresses (the charity's
privacy plan of December 2026, Part C, items 5 to 7; docs/DECISIONS.md, 31)."""

from __future__ import annotations

import dataclasses
import json
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from landlords import api, site

REPO = Path(__file__).resolve().parents[1]
SECURITY_TXT = REPO / "src" / "landlords" / "static" / "security.txt"


@pytest.fixture
def client(settings):
    root = settings.data_dir / "site"
    root.mkdir(parents=True)
    (root / "index.html").write_text("<h1>home</h1>")
    return TestClient(api.create_app(settings))


def test_the_site_sends_the_familys_security_headers_when_run_without_the_front_door(client, settings):
    """On the shared server the front door sends the family's set in place of these (Where MPs Stand's
    deploy/Caddyfile). Run without it, the site sends the same set on every answer, and is stricter in the two
    places it already was: no <base> at all, and no referrer at all."""
    for address in ("/", "/api/health", "/no-such-page", "/.well-known/security.txt"):
        got = client.get(address).headers
        policy = dict(d.split(" ", 1) for d in got["content-security-policy"].split("; "))
        assert policy["default-src"] == "'self'" and policy["object-src"] == "'none'", address
        assert policy["form-action"] == "'self'" and policy["frame-ancestors"] == "'none'", address
        assert policy["base-uri"] == "'none'", address                 # the family's is 'self': this is stricter
        assert policy["style-src"] == "'self'" and policy["script-src"] == "'self'", address
        assert not re.search(r"\*|unsafe|https?:", got["content-security-policy"]), address
        assert got["strict-transport-security"] == "max-age=31536000", address      # a year, and no preload
        assert got["x-content-type-options"] == "nosniff", address
        assert got["referrer-policy"] == "no-referrer", address        # stricter than strict-origin-when-cross-origin
        assert got["permissions-policy"] == "camera=(), microphone=(), geolocation=(), payment=(), usb=()", address
    # a redirect and a refused post carry them too
    moved = client.get("/index.html", follow_redirects=False)
    assert moved.status_code == 301 and moved.headers["permissions-policy"].startswith("camera=()")
    refused = client.post("/api/corrections", json={"message": ""})
    assert refused.status_code == 400 and "object-src 'none'" in refused.headers["content-security-policy"]

    # with measurement on, the same, and only the family kit's hosts are added (tests/test_measure.py has the rest)
    on = dataclasses.replace(settings, raw={**settings.raw, "ads": {"measurement": True, "tag": "AW-123456789"}})
    got = TestClient(api.create_app(on)).get("/").headers
    policy = dict(d.split(" ", 1) for d in got["content-security-policy"].split("; "))
    for name, value in (("default-src", "'self'"), ("object-src", "'none'"), ("base-uri", "'none'"),
                        ("form-action", "'self'"), ("frame-ancestors", "'none'"), ("style-src", "'self'")):
        assert policy[name] == value, name
    kit = json.loads((site.FAMILY / "measure-csp.json").read_text())
    named = set(re.findall(r"https://[^\s;]+", got["content-security-policy"]))
    assert named and named == {host for hosts in kit.values() if isinstance(hosts, list) for host in hosts}
    assert got["permissions-policy"] == api.HEADERS["Permissions-Policy"]
    assert got["strict-transport-security"] == "max-age=31536000"


def fields(text: str) -> dict[str, str]:
    return dict(re.findall(r"^([A-Za-z-]+): (.+)$", text, flags=re.M))


def test_the_site_serves_security_txt_and_every_build_has_it(client, settings, tmp_path):
    """RFC 9116, at /.well-known/security.txt: the running site answers the address as plain text, from the file
    kept with the code, whether or not the pages it is serving were built with it; and a build writes the same file
    into its pages."""
    assert not (settings.data_dir / "site" / ".well-known").exists()      # pages built before the file was added
    r = client.get("/.well-known/security.txt")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert r.content == SECURITY_TXT.read_bytes() and r.headers["cache-control"] == "no-cache"
    assert fields(r.text) == {
        "Contact": "mailto:admin@wherelandlordsstand.com", "Expires": "2027-12-05T00:00:00Z",
        "Preferred-Languages": "en", "Canonical": "https://wherelandlordsstand.com/.well-known/security.txt",
        "Policy": "https://github.com/rj-mitchell/wherelandlordsstand/blob/main/SECURITY.md"}
    assert r.text.splitlines()[:2] == [
        "# How to report a security problem with wherelandlordsstand.com (RFC 9116).",
        "# Please write before making anything public. We acknowledge within 5 working days."]
    head = client.head("/.well-known/security.txt")
    assert head.status_code == 200 and head.headers["content-type"].startswith("text/plain")

    # the build writes it where the site's other files for the root go, and the built pages are served with it
    out = tmp_path / "built"
    site.write_assets(out)
    assert (out / ".well-known" / "security.txt").read_bytes() == SECURITY_TXT.read_bytes()
    from starlette.applications import Starlette
    from starlette.staticfiles import StaticFiles

    static = Starlette()
    static.mount("/", StaticFiles(directory=out, html=True))
    served = TestClient(static).get("/.well-known/security.txt")
    assert served.status_code == 200 and served.headers["content-type"].startswith("text/plain")
    assert served.content == SECURITY_TXT.read_bytes()


def test_security_txt_is_not_about_to_expire():
    """The charity's nightly check warns 60 days before Expires; this fails once it has passed."""
    text = SECURITY_TXT.read_text()
    expires_at = fields(text)["Expires"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T00:00:00Z", expires_at)
    expires = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
    assert expires > datetime.now(UTC), ("security.txt has expired: set Expires a year ahead in "
                                         "src/landlords/static/security.txt and run deploy/update.sh")
    assert expires < datetime.now(UTC) + timedelta(days=400)  # never more than about a year ahead (RFC 9116)
    assert len(re.findall(r"^Expires:", text, flags=re.M)) == 1


def test_security_md_says_how_to_report_privately():
    words = " ".join((REPO / "SECURITY.md").read_text().split())
    assert "Email admin@wherelandlordsstand.com." in words and "Please do not open a public issue" in words
    assert "We acknowledge a report within 5 working days." in words
    assert "https://wherelandlordsstand.com/corrections/#report" in words
    assert "`src/landlords/static/security.txt`" in words
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text()
    assert "gitleaks" in ci and "sha256sum --check" in ci and "python3 scripts/check_fixtures.py" in ci
    assert "bash scripts/measure-ci.sh" in ci


def test_the_tests_hold_no_email_address_that_could_be_a_real_persons():
    """scripts/check_fixtures.py, which CI's "secrets" job runs: here too, so it is run with the tests."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("check_fixtures", REPO / "scripts" / "check_fixtures.py")
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    assert check.found(check.tracked(), check.allow_list()) == []
    assert check.allowed_domain("example.org") and check.allowed_domain("council.example")
    assert check.allowed_domain("wherelandlordsstand.com") and not check.allowed_domain("parliament.uk")
    assert not check.allowed_domain("example.org.uk") and not check.allowed_domain("gmail.com")
    # (put together here, so that this file holds no address the check itself would stop at)
    (found,) = check.ADDRESS.findall("write to Someone.Real@" + "parliament.uk. Thanks")
    assert found == ("Someone.Real", "parliament.uk")
    assert check.ADDRESS.findall("uses: actions/checkout@v4 and pkg@2.0.1") == []
