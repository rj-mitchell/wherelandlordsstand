"""Where Councils Stand's list of councils (src/landlords/sisters.py): the weekly update fetches it again and keeps the
last good copy if that site can't be reached (docs/DECISIONS.md, 28). Every fetch here is faked."""

import logging

import pytest

from landlords import sisters


def answer(*codes: str, loaded: bool = True, extra: int = 0) -> dict:
    councils = [{"gss": c, "name": f"Council {c}", "loaded": loaded} for c in codes]
    return {"councils": councils + [{"gss": f"E0700{i:04d}", "name": f"Not loaded {i}", "loaded": False}
                                    for i in range(extra)]}


def test_the_list_is_kept_in_the_data_folder_and_the_copy_with_the_code_is_left_alone(settings):
    seed = sisters.COVERED_SEED.read_bytes()
    first = sisters.councils_covered(settings)
    assert len(first) > 300                                   # until the first update, the copy kept with the code
    out = sisters.refresh(settings, fetch=lambda s: answer(*sorted(first), "E09000099", extra=3))
    assert out == {"covered": len(first) + 1, "added": 1, "removed": 0}
    assert sisters.covered_path(settings).read_text().startswith("gss,name\n")
    assert sisters.councils_covered(settings)["E09000099"] == "Council E09000099"
    assert sisters.council_url(settings, "E09000099") == "https://wherecouncilsstand.com/councils/E09000099"
    assert sisters.council_url(settings, "E07000000") == ""                     # listed, but not loaded there
    assert sisters.COVERED_SEED.read_bytes() == seed


def test_the_fingerprint_changes_with_the_councils_covered(settings):
    before = sisters.covered_version(settings)
    codes = sorted(sisters.councils_covered(settings))
    sisters.refresh(settings, fetch=lambda s: answer(*codes))
    assert sisters.covered_version(settings) != before                         # the names are Where Councils Stand's
    same = sisters.covered_version(settings)
    sisters.refresh(settings, fetch=lambda s: answer(*codes))
    assert sisters.covered_version(settings) == same
    sisters.refresh(settings, fetch=lambda s: answer(*codes[1:]))
    assert sisters.covered_version(settings) != same


def unreachable(settings):
    raise OSError("Network is unreachable")


@pytest.mark.parametrize("fetch, why", [
    (unreachable, "OSError: Network is unreachable"),
    (lambda s: {"error": "busy"}, "no list of councils"),
    (lambda s: "<html>", "no list of councils"),
    (lambda s: answer("E06000001", "E06000002", loaded=False), "none with their meetings loaded"),
    (lambda s: answer("E06000001", "E06000002"), "it covers 2 councils, against"),
])
def test_the_last_good_copy_is_kept_and_logged_when_the_list_cant_be_read(settings, caplog, fetch, why):
    codes = sorted(sisters.councils_covered(settings))
    sisters.refresh(settings, fetch=lambda s: answer(*codes))
    kept = sisters.covered_path(settings).read_bytes()
    with caplog.at_level(logging.WARNING, logger="landlords.sisters"):
        out = sisters.refresh(settings, fetch=fetch)
    assert why in out["error"] and out["kept"] == len(codes)
    assert sisters.covered_path(settings).read_bytes() == kept
    assert "Where Councils Stand's list of councils not updated, the last good copy kept" in caplog.text


def test_with_no_copy_in_the_data_folder_a_failure_keeps_the_copy_with_the_code(settings):
    out = sisters.refresh(settings, fetch=unreachable)
    assert out["kept"] == len(sisters.councils_covered(settings)) > 300
    assert not sisters.covered_path(settings).exists()


def test_the_real_fetch_asks_where_councils_stand_once_as_the_site(settings, monkeypatch):
    import httpx

    asked = []

    def get(url, **kw):
        asked.append((url, kw["headers"]["User-Agent"]))
        return httpx.Response(200, json=answer("E06000001"), request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", get)
    monkeypatch.setattr(sisters, "councils_covered", lambda s: {})               # no last copy to compare with
    assert sisters.refresh(settings) == {"covered": 1, "added": 1, "removed": 0}
    assert asked == [("https://wherecouncilsstand.com/api/councils", settings.fetch["user_agent"])]

    monkeypatch.setattr(httpx, "get", lambda url, **kw: httpx.Response(503, request=httpx.Request("GET", url)))
    assert "HTTPStatusError" in sisters.refresh(settings)["error"]


def test_the_weekly_email_says_when_the_list_couldnt_be_read_or_changed():
    from landlords import notify

    info = {"build": None, "checks_failed": []}
    _, body = notify.report({**info, "sister_councils": {"error": "OSError: Network is unreachable", "kept": 365}},
                            None, {})
    assert ("Where Councils Stand's list of councils couldn't be read, so the last good copy is kept (365 councils): "
            "OSError: Network is unreachable") in body
    _, body = notify.report({**info, "sister_councils": {"covered": 370, "added": 5, "removed": 0}}, None, {})
    assert "Where Councils Stand now covers 370 councils (5 added, 0 removed)" in body
    _, body = notify.report({**info, "sister_councils": {"covered": 370, "added": 0, "removed": 0}}, None, {})
    assert "Where Councils Stand" not in body
