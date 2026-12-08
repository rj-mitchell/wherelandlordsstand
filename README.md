# Where Landlords Stand

[![CI](https://github.com/rj-mitchell/wherelandlordsstand/actions/workflows/ci.yml/badge.svg)](https://github.com/rj-mitchell/wherelandlordsstand/actions/workflows/ci.yml)

[wherelandlordsstand.com](https://wherelandlordsstand.com) shows how England's social landlords look after their
tenants, for tenants and shared owners checking their own landlord and for people deciding whether to bid for or
accept a social home. Someone who sees a landlord named on a
lettings advert can look it up on a phone and see, on one card, the Regulator of Social Housing's grade, how its
tenants rated it against similar landlords, what the Housing Ombudsman found when tenants complained, and whether its
safety checks were done. It covers every council, housing association and for-profit landlord in England with 1,000
or more homes (363 of them) and each of 296 council areas, and every figure links to the published file and year it
comes from. It's a [Where They Stand](https://wheretheystand.uk) project, free, with no adverts, cookies or account.

The site is independent. It is not affiliated with or endorsed by the Regulator of Social Housing, the Housing
Ombudsman Service or any landlord.

## What's on it

- A page for each landlord, led by a "Before you bid" card: the regulator's consumer grade, bands among similar
  landlords with changes since last year, the Ombudsman's figures and the building safety checks.
- Search by any name a landlord goes by (advert, short, former or ALMO name). A name that isn't covered gets an
  explanation and a way in through council areas.
- On a landlord's page, the First-tier Tribunal's published decisions that name it as a party: the date, the
  tribunal's kind of case and the case reference, linked to the decision on GOV.UK. A decision is listed only when a
  party's name is exactly one the landlord goes by; tenants' and leaseholders' names are never shown.
- A page for each council area, listing the landlords that own homes there, and a side-by-side comparison of up to
  three landlords.
- A rights page on offers and reviews, Awaab's Law, complaints, the regulator and access to information, written
  from official sources (`config/rights.toml`).
- CSV downloads whose rows carry their source and licence.
- A corrections page with a report form that works without JavaScript and a public log of fixes, and an "If you're
  named" page where a landlord can ask for a correction or publish a statement beside what the site says about it.

## How it works

A Python package (`src/landlords/`) downloads the publishers' files, checks them, and writes the whole site as static
HTML. A small FastAPI app serves those pages and takes readers' reports and landlords' statements.

```text
GOV.UK and the Ombudsman ──fetch──▶ data/raw/ ──load──▶ data/staging/ ──check──▶ build ──▶ data/site/ ──▶ landlords serve
 (files kept by SHA-256)                (Parquet)        (matched, totals         (static HTML,      (pages, reports,
                                                          reproduced)              CSV downloads)     statements)
```

1. `landlords fetch` downloads the files listed in `config/sources.toml` into `data/raw/`, keyed by their SHA-256,
   never overwriting one: one request at a time, at least a second apart, with a user agent that names the project.
2. `landlords load` reads them into Parquet tables, each row carrying its file's hash and period.
3. `landlords check` matches every row to a landlord by the regulator's code and reproduces the regulator's published
   totals (`config/reconciliation.toml`). Other names (from adverts and the Ombudsman's tables) are hand-checked
   aliases in `data_static/aliases.csv`: a name is never matched by guesswork.
4. `landlords build` places each landlord among similar ones (`config/scoring.toml`) and writes every page. Every
   sentence comes from `config/*.toml`, written for a reading age of about 9. Pages load nothing from other sites and
   stay under 100 KB; landlords' pages load no script. Search, compare, the two list filters and the choice of order
   on an area's page use small scripts of the site's own (the content security policy allows scripts from the site only, and none written in a
   page), and the lists work without them ([docs/DESIGN.md](docs/DESIGN.md)).

Every week the server looks for new files. New pages go live only after a person has looked at them and approved them
from an email. The site publishes no AI-written text and installs no AI library (`tests/test_dependencies.py` fails if
one appears).

The data comes from three publishers:

- the Regulator of Social Housing: the Tenant Satisfaction Measures, its grades and other judgements, the register of
  providers and the stock data, under the Open Government Licence v3.0;
- the First-tier Tribunal (Property Chamber): its residential property decisions on GOV.UK, under the Open Government
  Licence v3.0, fetched a capped number each week (docs/DATA.md, "First-tier Tribunal decisions");
- the Housing Ombudsman Service: its landlord complaint tables, used while its terms for reuse are confirmed. From
  October 2025 its figures are not comparable with earlier years.

What keeps it right: every figure is the publisher's, unchanged, with a link to its file; anything worked out here
(the peer groups, the bands, homes by council area) is labelled and explained in [docs/METHOD.md](docs/METHOD.md);
readers can report a mistake on the [Corrections](https://wherelandlordsstand.com/corrections/) page, which lists
every fix; and a landlord can ask for a correction or publish a statement beside what the site says about it.

The parts every Where They Stand site shares (settings, the state database, rate limiting, readers' reports and the
right of reply, backups) come from the charity's package [wts-core](https://github.com/rj-mitchell/wts-core). The
header, footer shelf, fonts and icons come from the family kit, copied into `src/landlords/family/`, and the parts
of the privacy notice that every site shares from the same kit, copied into `config/privacy/`.

## Running it locally

It needs [uv](https://docs.astral.sh/uv/) and Python 3.12.

```bash
uv sync
uv run landlords fetch     # about a minute; downloads into data/raw/
uv run landlords load      # data/staging/
uv run landlords check     # every row matched, published figures reproduced
uv run landlords build     # peer groups, bands and every page, in data/site/ (about 10 seconds)
uv run landlords serve     # the site and its API at http://127.0.0.1:8000/
```

## Testing

```bash
uv run ruff check .
uv run pytest
```

The tests on the real data and pages (`tests/test_data.py`) skip themselves until `landlords load` and
`landlords build` have run. The accessibility check needs Node 22, Playwright and axe-core, and a running
`landlords serve`: `node scripts/a11y.mjs http://127.0.0.1:8000` loads one page of each kind at desktop and phone
widths, light and dark, and fails on any serious WCAG 2.2 AA problem.

GitHub Actions (`.github/workflows/ci.yml`) runs ruff and the tests on every pull request, checks the family kit's
copy, builds the real pages from the publishers' files (cached, and fetched again only when `config/sources.toml`
changes), runs the data tests and the accessibility check on them, and builds the server's Docker image.

## Status

Beta: open to everyone and still being improved (since 5 December 2026). Still to do: a review of the method by a
housing-data reviewer, testing with people who bid for social homes, and an adviser's sign-off of the wording
([docs/BETA.md](docs/BETA.md)). Known limits: only landlords with 1,000 or more homes are covered, because smaller
ones don't have to publish tenant survey results; tenants were surveyed in different ways, which a landlord's page
points out where it matters; and search and compare need JavaScript.

## Documentation

[docs/README.md](docs/README.md) says who each document is for:
[DATA.md](docs/DATA.md) (the sources and how they're loaded and checked),
[METHOD.md](docs/METHOD.md) (how landlords are compared, with a worked example),
[DESIGN.md](docs/DESIGN.md) (the design and the family kit),
[OPERATIONS.md](docs/OPERATIONS.md) (building and publishing pages, reports and statements),
[DEPLOY.md](docs/DEPLOY.md) (the server),
[DECISIONS.md](docs/DECISIONS.md) (the product decisions),
[BETA.md](docs/BETA.md) and [USER-TESTING.md](docs/USER-TESTING.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). To report a mistake on the site, use its
[corrections page](https://wherelandlordsstand.com/corrections/). To report a security problem, see
[SECURITY.md](SECURITY.md).

## Licence

Quote it, share it, use it: just say where it came from. The code is licensed under the AGPL-3.0
([LICENSE](LICENSE)). The site's own text and work (the bands, peer groups, homes by council area and the method)
are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Data stays under each publisher's terms. The
name and mark are not covered by either licence.

Made by [Rob Mitchell](https://wheretheystand.uk/about#rob-mitchell), for [Where They Stand](https://wheretheystand.uk).
Where They Stand is applying to register as a charity in England and Wales.
