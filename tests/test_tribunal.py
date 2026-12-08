"""The First-tier Tribunal's decisions (docs/DECISIONS.md, 41): reading the parties, matching only exactly, the
weekly fetch with its cap, and what a landlord's page shows. The people's names here are made up."""

from __future__ import annotations

import csv
import json

import pytest

from landlords import register, tribunal

HEADERS = {
    # "Label\t:\tvalue", one name to a line, notes in brackets
    "tabs": "Case Reference\t:\tCHI/00HH/LSC/2020/0013\r\nProperty:\tVarious Flats, Example House\r\n"
            "Applicants:\t\tAnna Example (Flat 29)\r\nBen Sample (Flat 10)\r\nRepresentative:\t\tMr C Person\r\n"
            "Respondent:\tExample Homes Limited\r\nRepresentative:\tMr D Person\r\nType of Application:\tService charges"
            "\r\nDate of Decision:\t20 July 2020\r\n\r\nDECISION\r\n1.\tThe Applicant Example Homes Limited said …",
    # "Landlord\tname" with no colon, and the landlord's own address after it
    "no colon": "FIRST - TIER TRIBUNAL\r\nCase Reference\tMAN/00CB/MRA/2026/0076\r\nProperty\t1 Example Road\r\n"
                "Tenant\tAnna Example\r\nTenant’s Representative\tBen Example\r\nLandlord\tExample Homes Ltd.\r\n"
                "Landlord’s Address\t2 Example Road\r\nDate of Decision\t09 November 2026\r\n\r\nDECISION\r\n",
    # the colon and the name on lines of their own, numbered parties
    "lines": "Case Reference\t:\t\r\nLON/00AG/LSC/2022/0241\r\nApplicant\t:\r\n\r\n\tExample Homes Limited\r\n"
             "Respondents\t:\t(1)\tAnna Example (no. 96)\r\n(2)\tBen Sample (no. 119)\r\nRepresentative\t:\tNone\r\n"
             "Type of Application\t:\tService charges\r\nDECISION\r\n",
}


def test_the_parties_are_read_from_the_lines_that_name_them():
    assert tribunal.parties(tribunal.header(HEADERS["tabs"])) == [
        ("applicant", "Anna Example (Flat 29)"), ("applicant", "Ben Sample (Flat 10)"),
        ("respondent", "Example Homes Limited")]
    assert tribunal.parties(tribunal.header(HEADERS["no colon"])) == [
        ("tenant", "Anna Example"), ("landlord", "Example Homes Ltd")]
    assert tribunal.parties(tribunal.header(HEADERS["lines"])) == [
        ("applicant", "Example Homes Limited"), ("respondent", "Anna Example (no. 96)"),
        ("respondent", "Ben Sample (no. 119)")]


def test_a_long_name_carried_over_to_the_next_line_is_read_whole():
    head = ("Applicant\t:\tExample Court Owners \nAssociation Limited\nRespondent\t:\tSample Living Ltd\n"
            "(formerly Sample Retirement Living Limited)\nRespondents\t:\tAnna Example\nBen Sample\nDECISION")
    assert tribunal.parties(tribunal.header(head)) == [
        ("applicant", "Example Court Owners Association Limited"),
        ("respondent", "Sample Living Ltd (formerly Sample Retirement Living Limited)"),
        ("respondent", "Anna Example"), ("respondent", "Ben Sample")]


def test_the_opening_ends_at_the_decision_so_names_in_the_reasons_are_never_read():
    head = tribunal.header(HEADERS["tabs"])
    assert "DECISION" not in head and "said" not in head
    # a layout the reader doesn't know gives no names, never a guess
    assert tribunal.parties("Applicant\r\nRepresentative\r\n:\r\n:\r\nExample Homes Limited\r\nDECISION") == []


def test_a_name_is_looked_up_whole_first_then_without_a_note_then_by_company():
    assert tribunal.name_forms("Example Homes Limited") == ["Example Homes Limited"]
    assert tribunal.name_forms("Example Homes Limited (the Landlord)") == ["Example Homes Limited (the Landlord)",
                                                                          "Example Homes Limited"]
    assert tribunal.name_forms("Example Homes Limited and Sample Trust") == [
        "Example Homes Limited and Sample Trust", "Example Homes Limited", "Sample Trust"]
    # people joined by "and" are never split into parts to look up
    assert tribunal.name_forms("Anna and Ben Example") == ["Anna and Ben Example"]


def test_a_note_in_brackets_that_names_no_organisation_is_not_kept():
    assert tribunal.without_notes("Example City Council (Anna Example (Ref: EX-123)") == "Example City Council"
    assert tribunal.without_notes("Example Homes Ltd (Ben Sample)") == "Example Homes Ltd"
    assert tribunal.without_notes("Example Living Ltd (formerly Example Retirement Living Limited)") == \
        "Example Living Ltd (formerly Example Retirement Living Limited)"
    assert tribunal.without_notes("Example Properties (No.3) Limited") == "Example Properties (No.3) Limited"


def test_the_case_reference_comes_from_govuks_title():
    assert tribunal.case_reference("1 Example Road, London: LON/00AH/LSC/2023/0123", "") == "LON/00AH/LSC/2023/0123"
    assert tribunal.case_reference("Example Court - CHI/43UF/LSC/2024/0002-03 ", "") == "CHI/43UF/LSC/2024/0002-03"
    assert tribunal.case_reference("29 Example Crescent: LON/00BH/F77/2026/0201", "") == "LON/00BH/F77/2026/0201"
    assert tribunal.case_reference("Example Court", "Case Reference : MAN/00CA/HSE/2025/0002") == \
        "MAN/00CA/HSE/2025/0002"


def test_only_the_opening_of_a_decision_is_kept():
    content = {"base_path": "/residential-property-tribunal-decisions/x", "title": "1 Example Road: LON/00AG/LSC/2022/0241",
               "public_updated_at": "2026-11-23T11:36:33+00:00", "first_published_at": "2026-11-23T11:36:33+00:00",
               "details": {"metadata": {"hidden_indexable_content": HEADERS["tabs"] + " The reasons. " * 2000,
                                        "tribunal_decision_category": "leasehold-disputes-management",
                                        "tribunal_decision_sub_category": "leasehold-disputes-management---service-charges",
                                        "tribunal_decision_decision_date": "2020-07-20"},
                           "attachments": [{"url": "https://assets.publishing.service.gov.uk/media/x/d.pdf"}]}}
    r = tribunal.record(content)
    assert r["case_reference"] == "LON/00AG/LSC/2022/0241" and r["decision_date"] == "2020-07-20"
    assert r["pdfs"] == ["https://assets.publishing.service.gov.uk/media/x/d.pdf"]
    # only the organisations among the parties are kept: no person's name, and not the text
    assert r["parties"] == [["respondent", "Example Homes Limited"]] and r["parties_read"] == 3
    assert "Anna" not in json.dumps(r) and "reasons" not in json.dumps(r) and r["text_chars"] > 20000


# The fetch


class FakeGovuk:
    """GOV.UK's search API and Content API, counting the requests."""

    def __init__(self, decisions: dict[str, str]):
        self.decisions = decisions          # path -> public timestamp
        self.asked: list[str] = []

    def get(self, url: str):
        self.asked.append(url)
        if url.startswith(tribunal.SEARCH_API):
            items = sorted(self.decisions.items(), key=lambda kv: kv[1], reverse=True)
            body = {"total": len(items), "results": [{"link": p, "public_timestamp": t} for p, t in items]
                    if "start=0" in url else []}
        else:
            path = url.removeprefix(tribunal.CONTENT_API)
            body = {"base_path": path, "title": f"{path}: LON/00AG/LSC/2026/0001",
                    "public_updated_at": self.decisions[path].replace("Z", "+00:00"),
                    "details": {"metadata": {"hidden_indexable_content": HEADERS["tabs"]}}}

        class Answer:
            def json(self):
                return body
        return Answer()


def test_each_run_fetches_up_to_its_cap_newest_first_and_never_twice(settings):
    paths = {f"/residential-property-tribunal-decisions/d{i}": f"2026-11-{10 + i:02d}T10:00:00Z" for i in range(5)}
    govuk = FakeGovuk(paths)
    run = tribunal.fetch(settings, cap=2, client=govuk)
    assert (run.listed, run.fetched, run.remaining) == (5, 2, 3)
    assert [u.rsplit("/", 1)[1] for u in govuk.asked[1:]] == ["d4", "d3"]          # newest first
    run = tribunal.fetch(settings, cap=10, client=govuk)
    assert (run.fetched, run.remaining) == (3, 0)
    run = tribunal.fetch(settings, cap=10, client=govuk)
    assert run.fetched == 0                                                         # nothing fetched twice
    # a decision GOV.UK changes is fetched again
    govuk.decisions["/residential-property-tribunal-decisions/d0"] = "2026-12-01T09:00:00Z"
    run = tribunal.fetch(settings, cap=10, client=govuk)
    assert run.changed == ["/residential-property-tribunal-decisions/d0"]
    assert len(tribunal.read_store(settings)) == 5
    assert len(tribunal.store_path(settings).read_text().splitlines()) == 5               # one record each
    # one GOV.UK takes down is deleted here too
    del govuk.decisions["/residential-property-tribunal-decisions/d1"]
    run = tribunal.fetch(settings, cap=10, client=govuk)
    assert run.gone == 1 and "/residential-property-tribunal-decisions/d1" not in tribunal.read_store(settings)


def test_a_list_that_cant_be_read_is_reported_and_keeps_what_was_fetched(settings):
    class Down:
        def get(self, url):
            raise RuntimeError("503")
    run = tribunal.fetch(settings, cap=10, client=Down())
    assert run.error.startswith("the list of decisions couldn't be read") and run.fetched == 0


# Matching


def _write(path, rows, fields):
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


@pytest.fixture
def register_of_our_own(static):
    blank = dict.fromkeys(register.LANDLORD_FIELDS, "")
    _write(static / "landlords.csv", [
        {**blank, "id": "L1", "legal_name": "Example Homes Limited", "display_name": "Example Homes",
         "type": "housing association", "status": "active", "profiled": "yes", "slug": "example-homes"},
        {**blank, "id": "00XX", "legal_name": "Example City Council", "display_name": "Example City Council",
         "type": "council", "status": "active", "profiled": "yes", "slug": "example-city-council"},
        {**blank, "id": "L2", "legal_name": "Sample Housing Trust Limited", "type": "housing association",
         "status": "active", "profiled": "no"}], register.LANDLORD_FIELDS)
    _write(static / "aliases.csv", [{"landlord_id": "L1", "alias": "Old Example Housing Society", "kind": "former",
                                     "source": "a test", "valid_to": ""}], register.ALIAS_FIELDS)
    return static


def _decision(path: str, category: str, head: str, date: str = "2026-01-02") -> dict:
    return {"base_path": path, "title": f"x: LON/00AG/LSC/2026/{path[-4:]}", "public_updated_at": "2026-01-03",
            "first_published_at": "2026-01-03", "category": category, "sub_category": "", "decision_date": date,
            "case_reference": f"LON/00AG/LSC/2026/{path[-4:]}", "pdfs": [], "withdrawn": False, "text_chars": 9,
            "parties": [[r, n] for r, n in tribunal.parties(head) if tribunal.looks_like_an_organisation(n)],
            "parties_read": len(tribunal.parties(head)), "fetched_at": "2026-01-03"}


def test_a_decision_is_linked_only_by_an_exact_name_and_people_are_never_listed(settings, register_of_our_own):
    from landlords.load import tribunal as load_tribunal
    from landlords.load.common import read_table

    p = "/residential-property-tribunal-decisions/"
    decisions = [
        _decision(p + "0001", "leasehold-disputes-management",
                  "Applicant\t:\tAnna Example\nRespondent\t:\tExample Homes Ltd\nDECISION"),          # normalised
        _decision(p + "0002", "rents", "Landlord\tOld Example Housing Society\nTenant\tBen Sample\nDECISION"),
        _decision(p + "0003", "rents", "Landlord\tExample Homes Partnership\nTenant\tBen Sample\nDECISION"),  # not it
        _decision(p + "0004", "housing-act-2004-and-housing-and-planning-act-2016",                   # as regulator
                  "Applicant\t:\tBen Sample\nRespondent\t:\tExample City Council\nDECISION"),
        _decision(p + "0005", "leasehold-disputes-management",
                  "Applicant\t:\tAnna Example\nRespondent\t:\tExample City Council\nDECISION"),
        _decision(p + "0007", "leasehold-disputes-management",                                  # filed wrongly
                  "Applicant\t:\tBen Sample\nRespondent\t:\tExample City Council\nDECISION") | {
                      "case_reference": "MAN/00BR/HNA/2025/0007"},
        _decision(p + "0006", "leasehold-disputes-management",
                  "Applicant\t:\tExample Residents Management Company Limited\nRespondent\t:\tCarol Person\nDECISION"),
    ]
    tribunal.folder(settings).mkdir(parents=True)
    tribunal.store_path(settings).write_text("".join(json.dumps(d) + "\n" for d in decisions))
    counts = load_tribunal.load(settings)
    rows = read_table(settings, "tribunal")
    assert sorted((r["case_reference"][-4:], r["landlord_id"], r["name_in_decision"]) for r in rows) == [
        ("0001", "L1", "Example Homes Ltd"), ("0002", "L1", "Old Example Housing Society"),
        ("0005", "00XX", "Example City Council")]
    assert counts["council_as_regulator"] == 2
    # the names for the owner: an organisation's that looks like a landlord's, never a person's, never residents'
    unmatched = load_tribunal.read_unmatched(settings)
    assert [u["name"] for u in unmatched] == ["Example Homes Partnership"]
    everything = json.dumps(rows) + (settings.staging_dir / "tribunal-unmatched.csv").read_text()
    for person in ("Anna Example", "Ben Sample", "Carol Person"):
        assert person not in everything
    # a decision GOV.UK no longer lists is not shown
    tribunal.listing_path(settings).write_text(json.dumps({p + "0002": "2026-01-03"}))
    load_tribunal.load(settings)
    assert [r["case_reference"][-4:] for r in read_table(settings, "tribunal")] == ["0002"]


# The page


def test_the_page_lists_decisions_by_date_kind_and_reference_with_no_outcome_and_no_tenant():
    from test_site import _page_profile

    from landlords.config import load_toml
    from landlords.site import TRIBUNAL_FIRST, profile_html

    w = load_toml("wording.toml")
    decisions = [{"decision_date": f"2026-{1 + i % 12:02d}-0{1 + i % 9}", "case_reference": f"LON/00AG/LSC/2026/{i:04d}",
                  "kind": "Leasehold disputes (management) - Service charges",
                  "url": f"https://www.gov.uk/residential-property-tribunal-decisions/d{i}",
                  "name_in_decision": "Example Homes Ltd"} for i in range(TRIBUNAL_FIRST + 3)]
    html = profile_html(_page_profile(tribunal={"decisions": decisions, "source": ""}), w)
    section = html.split('<section aria-labelledby="tribunal">')[1].split("</section>")[0]
    assert '<h2 id="tribunal">Tribunal decisions</h2>' in section
    assert '<a href="https://www.gov.uk/residential-property-tribunal-decisions/d0">LON/00AG/LSC/2026/0000</a>' in section
    assert '<th scope="row" role="rowheader">1 January 2026</th>' in section and "Service charges" in section
    assert section.count('<tr role="row">') == len(decisions) + 2                   # each table has its head row
    assert "<summary>Show earlier decisions</summary>" in section
    for word in ("won", "lost", "found against", "in favour", "upheld", "decisions name", str(len(decisions))):
        assert word not in section.lower().replace("lon/", "")
    assert "local housing authority" not in section                                 # a housing association's page
    council = profile_html(_page_profile(type="council", tribunal={"decisions": decisions[:1], "source": ""}), w)
    assert "local housing authority" in council and "Show earlier decisions" not in council
    assert 'id="tribunal"' not in profile_html(_page_profile(tribunal=None), w)
    # past the 60 most recent, GOV.UK's own search finds the rest, so the page stays small
    many = [{**decisions[0], "url": f"https://www.gov.uk/residential-property-tribunal-decisions/m{i}"} for i in range(70)]
    html = profile_html(_page_profile(tribunal={"decisions": many, "source": ""}), w)
    assert html.count("residential-property-tribunal-decisions/m") == 60
    assert ('Earlier decisions aren’t listed here. <a href="https://www.gov.uk/residential-property-tribunal-decisions'
            '?keywords=Example+Housing">Search GOV.UK’s list of decisions for Example Housing</a> to find them.') in html


def test_the_weekly_email_says_how_many_are_left_and_names_to_check():
    from landlords import notify

    info = {"build": "no new pages", "tribunal": {"fetched": 2000, "new": 1990, "remaining": 15348,
                                                  "hours_left": 4.3, "failed_count": 0, "error": ""}}
    extra = {"tribunal_unmatched": [{"name": "Example Homes Partnership", "decisions": 3}]}
    _, body = notify.report(info, None, extra)
    assert ("Tribunal decisions on GOV.UK: 2,000 fetched this week (1,990 new); 15,348 still to fetch, about 4.3 hours "
            "at one a second, a capped number each week.") in body
    assert "  - Example Homes Partnership (3)" in body and "landlords tribunal unmatched" in body
    _, body = notify.report({"build": "x", "tribunal": {"error": "the list of decisions couldn't be read: 503"}}, None, {})
    assert "the list of decisions couldn't be read: 503. The decisions fetched before are kept." in body
