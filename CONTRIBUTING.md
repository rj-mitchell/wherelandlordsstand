# Contributing

Thank you for helping. To report a wrong figure or a problem with the site, the quickest route is the
[corrections page](https://wherelandlordsstand.com/corrections/). Issues and pull requests on GitHub are also welcome.

## Setting up

You need [uv](https://docs.astral.sh/uv/) and Python 3.12.

```bash
uv sync
uv run landlords fetch && uv run landlords load && uv run landlords build   # optional: the real data and pages
uv run landlords serve                                                     # http://127.0.0.1:8000/
```

## Before you open a pull request

Run the same checks as CI:

```bash
uv sync --frozen
uv run ruff check .
uv run pytest
```

CI has two more jobs. "secrets" scans the repository and its history for secrets (gitleaks) and runs
`python3 scripts/check_fixtures.py`, which fails if a test holds an email address that could be a real person's: use
an address at example.org, or under `.example`. "measurement" runs the consent banner in a real browser on a test
build with measurement on: `bash scripts/measure-ci.sh`, with Node 22 and Playwright installed. To report a security
problem, see [SECURITY.md](SECURITY.md).

`tests/test_data.py` runs only once the data has been loaded and the pages built. If you change the pages or the
stylesheet, also run the accessibility check against a running `landlords serve`
(`node scripts/a11y.mjs http://127.0.0.1:8000`, with Node 22, Playwright and axe-core).

## Style

- Write in plain British English, in sentence case, with dates in the form 6 November 2026.
- Every sentence a reader sees lives in `config/wording.toml`, `config/pages.toml` or `config/rights.toml`, written
  for a reading age of about 9. Wording shared across the sites follows the Where They Stand family style guide
  (`family/GLOSSARY.md` in the charity's private repository). The parts of the privacy notice that every site
  shares are worded in the family kit and copied into `config/privacy/`.
- Page text has curly quotation marks and apostrophes (’ “ ”), as on every site of the family; straight ones only in
  code and comments. Names from the publishers' files are shown tidied ("Bristol, City of" as "Bristol", "St." as "St",
  curly apostrophes: `tidy_name` in `src/landlords/register.py`; a London borough as "Camden Council": `landlord_name`),
  but matched, stored, downloaded and used for addresses as published (docs/DECISIONS.md, 28 and 31).
- Never change a publisher's figure. A figure shown on the site must trace to a source file and year.
- Don't edit `src/landlords/family/` or `config/privacy/`; they are copies of the family kit (see
  [docs/DESIGN.md](docs/DESIGN.md)).
- Code is checked with ruff (`pyproject.toml`). Keep comments short and about the code as it is.
- A product decision goes in [docs/DECISIONS.md](docs/DECISIONS.md).

## Commit messages

Write a short summary line in plain words, then, if needed, a few sentences on what changed and why.

## Licence

By contributing you agree that your code is licensed under the AGPL-3.0 and your text under CC BY 4.0, as set out in
the [README](README.md#licence).
