# Beta

Where the site stands, and what is still to do. It is for the owner and the maintainer.

The site is live at [wherelandlordsstand.com](https://wherelandlordsstand.com), and search engines have been allowed
to index it since November 2026 (docs/DECISIONS.md, 12). It was a public alpha until 5 December 2026, when the owner
moved it, with every Where They Stand site, to beta, without waiting for the three checks below (docs/DECISIONS.md,
31). The beta banner is on every page. New pages from the weekly update still go live only once the owner has
approved them by email.

## Still to do

The three checks that were to come before beta are kept here as a to-do list. Each is still worth doing:

- A housing-data reviewer has reviewed the method: [METHOD.md](METHOD.md), with its questions for the reviewer.
- The site has been tested with people who bid for social homes: [USER-TESTING.md](USER-TESTING.md).
- An adviser has signed off the wording (`config/wording.toml`) and the rights page (`config/rights.toml`),
  including the plain-English meanings of the regulator's grades (governance and viability too), and the short
  meanings added on 7 December 2026 (`[define]`: the housing register, the Housing Ombudsman, a severe failing, the
  Decent Homes Standard, first- and second-stage complaints; docs/DECISIONS.md, 38).

Record each result as a decision in [DECISIONS.md](DECISIONS.md).

## Other open items

- The Ombudsman's reuse terms: the owner sent the email on 7 December 2026; record the answer (docs/DECISIONS.md, 9;
  docs/DATA.md, "Open questions").
- Display names: check the 363 names made by rule in `data_static/landlords.csv`, and decide which name to lead with
  where adverts use another (docs/DATA.md, "Open questions").
- The Information Commission's (the ICO's) pages on freedom of information complaints, quoted on the rights page: check them by
  hand, as they refuse automated requests.
- Confirm that admin@wherelandlordsstand.com receives mail. It is the contact address on the About page, "Use it" and
  the small print (`[site] contact` and `feedback_email` in `config/settings.toml`); the phase tag links to the
  report form.
- Confirm the weekly email reaches the owner, with `landlords email-test` (docs/DEPLOY.md, step 5). New pages are
  approved from it, so without it nothing new is published.
- Where Councils Stand's council pages are to link back here; that work is in Where Councils Stand's repository
  (6 November 2026).
