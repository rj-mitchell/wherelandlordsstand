# Reporting a security problem

Where Landlords Stand keeps as little about its readers as it can
([privacy page](https://wherelandlordsstand.com/privacy/)). If you find a way to reach what it does keep, to change
what the site shows, or to get round one of its protections, please tell us privately before telling anyone else.

## How to report

Email admin@wherelandlordsstand.com. Say what you found, where, and how to see it. Please do not open a public issue
or pull request for it, and do not include other people's personal information in the report: describe where it is.

The site says the same at
[`/.well-known/security.txt`](https://wherelandlordsstand.com/.well-known/security.txt).

## What happens next

- We acknowledge a report within 5 working days.
- We tell you what we found and what we will do, and tell you when it is fixed.
- We will not take legal action against anyone who reports a problem in good faith, looks only as far as is needed
  to show it, and gives us reasonable time to fix it before making it public.

There is no bug bounty: the charity that runs the site has no money for one. We are glad to thank you by name in
the change that fixes the problem, if you would like that.

## What counts

- Anything that exposes what the site keeps: a report's words or its contact address, the address used to confirm
  who sent a statement, the words of a search that found nothing, or a backup. The site has no accounts and keeps no
  record of visits.
- A way round the removal of something the site has removed, withdrawn or hidden on request: a private person's
  details, a statement, or a landlord's page hidden while a concern about it is decided. If you are the person
  named, the report form on the [Corrections page](https://wherelandlordsstand.com/corrections/#report) ("Remove a
  private person's details") is quicker, and is dealt with first.
- A way to publish, undo or look at pages waiting for approval without the link in the owner's weekly email, or to
  reach the owner's commands.
- A way to make the site show or send something it should not: script injection, a way past the content security
  policy, or a request that reaches something only the owner should.
- A secret (a key, a token, a password) in this repository or its history.

A mistake in what the site says about a landlord is not a security problem: the Corrections page is the place for
it.

## For maintainers

- `src/landlords/static/security.txt` is the file the site serves: the site's API answers
  `/.well-known/security.txt` from it, and every build writes it into its pages. Its `Expires` is a year ahead; renew
  it each year, in a pull request, and run `deploy/update.sh`. The charity's nightly family check warns 60 days before
  it runs out, and `tests/test_security.py` fails once it has.
- CI's "secrets" job scans the repository and its history with gitleaks, and the tests for email addresses that
  could be a real person's (`scripts/check_fixtures.py`).
- On the shared server the front door sets the security headers for every site (`deploy/Caddyfile` in Where MPs
  Stand's repository). Run without it, the site sends its own (`src/landlords/api.py`, `HEADERS`).
