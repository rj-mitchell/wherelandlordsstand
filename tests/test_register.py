from landlords import register
from landlords.area import owner_map
from landlords.register import Resolver, display_name, landlord_name, normalise, slugify, tidy_name


def test_normalise_follows_the_brief():
    assert normalise("Town & Country Housing") == "town and country housing"
    assert normalise("Abri Group Limited") == "abri"
    assert normalise("Abbeyfield Society  (The)") == normalise("The Abbeyfield Society") == "abbeyfield society"
    assert normalise("Hyde Housing Association Limited") == "hyde"
    assert normalise("Metropolitan Thames Valley Housing (MTV)") == "metropolitan thames valley housing mtv"


def test_display_names_and_slugs():
    assert display_name("Abri Group Limited") == "Abri Group"
    assert display_name("Abbeyfield Society (The)") == "The Abbeyfield Society"
    assert display_name("Sage Homes RP Limited") == "Sage Homes RP"
    assert slugify("The Guinness Partnership") == "guinness-partnership"
    assert slugify("Bournemouth, Christchurch and Poole Council") == "bournemouth-christchurch-and-poole-council"


def test_names_are_shown_tidied_but_matched_and_addressed_as_published():
    """docs/DECISIONS.md, 28: the pages show the publishers' names tidied; matching and addresses use them as published."""
    shown = {"Bristol, City of": "Bristol", "Bristol, city of": "Bristol", "Herefordshire, County of": "Herefordshire",
             "Kingston upon Hull, City of": "Kingston upon Hull", "St. Helens": "St Helens",
             "King's Lynn and West Norfolk": "King’s Lynn and West Norfolk",
             "East Riding Of Yorkshire": "East Riding of Yorkshire", "Kingston Upon Thames": "Kingston upon Thames",
             "Nuneaton And Bedworth": "Nuneaton and Bedworth",
             "Bournemouth Christchurch and Poole": "Bournemouth, Christchurch and Poole",
             "Durham Aged Mineworkers' Homes Association": "Durham Aged Mineworkers’ Homes Association",
             "Mosscare St. Vincent's Housing Group": "Mosscare St Vincent’s Housing Group",
             "YMCA St Paul's Group": "YMCA St Paul’s Group",
             # left alone: names already right, and "City of" at the front
             "City of London": "City of London", "St Albans": "St Albans", "Stratford-on-Avon": "Stratford-on-Avon",
             "Newcastle upon Tyne": "Newcastle upon Tyne", "The Guinness Partnership": "The Guinness Partnership"}
    for published, tidied in shown.items():
        assert tidy_name(published) == tidied, published
    assert slugify("Bristol, City of") == "bristol-city-of" != slugify(tidy_name("Bristol, City of"))


def test_councils_are_shown_by_the_names_their_tenants_know():
    """docs/DECISIONS.md, 31: a London borough as "<Borough> Council", never with "Council" twice; Westminster and
    Kingston as they call themselves; the Royal Boroughs of Greenwich and of Kensington and Chelsea as they are; other
    councils and other landlords as tidy_name leaves them. Only a landlord's own name: tidy_name is unchanged."""
    shown = {"London Borough of Camden Council": "Camden Council", "London Borough of Havering Council": "Havering Council",
             "London Borough of Hackney": "Hackney Council", "Haringey London Borough Council": "Haringey Council",
             "London Borough of Barking and Dagenham": "Barking and Dagenham Council",
             "London Borough of Hammersmith and Fulham": "Hammersmith and Fulham Council",
             "London Borough of Richmond Upon Thames": "Richmond upon Thames Council",
             "City of Westminster Council": "Westminster City Council",
             "Royal Borough of Kingston Upon Thames": "Kingston Council",
             "Royal Borough of Greenwich": "Royal Borough of Greenwich",
             "Royal Borough of Kensington and Chelsea": "Royal Borough of Kensington and Chelsea",
             "City of London Corporation": "City of London Corporation", "Southwark Council": "Southwark Council",
             "Southend on Sea City Council": "Southend-on-Sea City Council",
             "Stoke on Trent City Council": "Stoke-on-Trent City Council",
             "City of York Council": "City of York Council", "Nuneaton And Bedworth Borough Council":
             "Nuneaton and Bedworth Borough Council", "London & Quadrant Housing Trust": "London & Quadrant Housing Trust"}
    for registered, name in shown.items():
        assert landlord_name(registered) == name, registered
    assert tidy_name("London Borough of Camden Council") == "London Borough of Camden Council"
    assert tidy_name("Camden") == "Camden"
    # none of the profiled councils in the register is shown with "Council" twice, or as "London Borough of"
    for r in register.landlords().values():
        if r["profiled"] == "yes":
            name = landlord_name(r["display_name"])
            assert name.count("Council") < 2 and "London Borough" not in name, name


def _register(static, landlords, aliases=()):
    register.write_csv(register.LANDLORDS_CSV, landlords, register.LANDLORD_FIELDS)
    register.write_csv(register.ALIASES_CSV, list(aliases), register.ALIAS_FIELDS)


def test_resolver_prefers_exact_and_active_names_and_stops_on_a_tie(static):
    _register(static, [
        {"id": "4878", "legal_name": "Peabody Trust", "status": "active"},
        {"id": "L0014", "legal_name": "Peabody Trust", "status": "deregistered"},
        {"id": "L4123", "legal_name": "Orbit Group Limited", "status": "active"},
        {"id": "L4060", "legal_name": "Orbit Housing Association Limited", "status": "active"},
        {"id": "4789", "legal_name": "Platform Housing Group Limited", "status": "active"},
        {"id": "5084", "legal_name": "Platform Housing Limited", "status": "active"},
        {"id": "LH4087", "legal_name": "Clarion Housing Group Limited", "status": "active"},
        {"id": "4865", "legal_name": "Clarion Housing Association Limited", "status": "active"},
    ], [{"landlord_id": "L4123", "alias": "Orbit Housing", "kind": "short", "source": "test"},
        {"landlord_id": "LH4087", "alias": "Clarion", "kind": "short", "source": "test"}])
    r = Resolver()
    assert r.resolve("Peabody Trust") == ("4878", "exact name")
    assert r.resolve("Orbit Group Limited") == ("L4123", "exact name")
    assert r.resolve("Orbit Housing") == ("L4123", "alias")
    assert r.resolve("Clarion") == ("LH4087", "alias")
    # a short alias must not capture another company whose name normalises the same way
    assert r.resolve("Clarion Housing Association Limited") == ("4865", "exact name")
    lid, why = r.resolve("Platform Housing")  # both normalise to "platform housing": a person decides
    assert lid == "" and why.startswith("ambiguous")
    assert r.resolve("Nobody Homes") == ("", "no match")


def test_accept_adds_only_rows_marked_yes(static, tmp_path):
    _register(static, [{"id": "L0726", "legal_name": "Metropolitan Housing Trust Limited", "status": "active"}])
    review = tmp_path / "review.csv"
    register.write_csv(review, [
        {"name_published": "Metropolitan Thames Valley Housing (MTV)", "source": "Ombudsman", "candidate_id": "L0726",
         "accept": "yes", "kind": "trading"},
        {"name_published": "Something else", "source": "Ombudsman", "candidate_id": "L0726", "accept": ""},
    ], register.REVIEW_FIELDS)
    assert register.accept(review) == 1
    assert [a["alias"] for a in register.aliases()] == ["Metropolitan Thames Valley Housing (MTV)"]


def test_companies_roll_up_to_the_nearest_profiled_landlord():
    parents = {"LH0391": "L4240", "SUB2": "LH0391", "LONE": "", "CHILD": "NOTPROFILED"}
    owners = owner_map(parents, {"L4240", "OWN"}, {"LH0391", "SUB2", "L4240", "OWN", "LONE", "CHILD"})
    assert owners["LH0391"] == ("L4240", "parent")
    assert owners["SUB2"] == ("L4240", "parent")
    assert owners["L4240"] == ("L4240", "itself")
    assert owners["OWN"] == ("OWN", "itself")
    assert owners["LONE"] == ("", "")
    assert owners["CHILD"] == ("", "")


def test_a_group_reported_under_its_unregistered_parent_is_proposed_first(static):
    _register(static, [{"id": "4634", "legal_name": "Heart of Medway Housing Association Limited",
                        "status": "active", "type": "housing association"},
                       {"id": "5064", "legal_name": "HFL Homes Limited", "status": "active"}])
    out = register.propose([("MHS Homes Ltd", "Ombudsman")],
                           unregistered_parents={normalise("mhs homes Ltd"): ["4634"]})
    assert out[0]["candidate_id"] == "4634" and out[0]["kind"] == "group" and out[0]["accept"] == ""


def test_on_the_server_the_register_is_refreshed_in_the_data_folder(static, tmp_path, monkeypatch):
    """The code is read-only in the container (the first update on the server failed writing landlords.csv,
    6 November 2026): with LANDLORDS_REGISTER_DIR set, the refreshed register goes there and is read from there,
    while the repository's copy, with its hand edits, is left alone and is what each refresh starts from."""
    base = [{"id": "L1", "legal_name": "Abri Group Limited", "display_name": "Abri", "type": "housing association",
             "status": "active", "profiled": "yes", "slug": "abri"}]
    _register(static, base)
    work = tmp_path / "data" / "register"
    monkeypatch.setenv("LANDLORDS_REGISTER_DIR", str(work))
    assert register.working(register.LANDLORDS_CSV) == work / "landlords.csv"
    assert register.landlords()["L1"]["display_name"] == "Abri"      # no working copy yet: the repository's

    review = tmp_path / "review.csv"
    register.write_csv(review, [{"name_published": "Abri Homes", "candidate_id": "L1", "source": "test",
                                 "accept": "yes", "kind": "trading"}],
                       ["name_published", "candidate_id", "source", "accept", "kind"])
    before = register.ALIASES_CSV.read_text()
    assert register.accept(review) == 1
    assert register.ALIASES_CSV.read_text() == before                  # the repository's copy is untouched
    assert [a["alias"] for a in register.aliases()] == ["Abri Homes"]  # read from the working copy
