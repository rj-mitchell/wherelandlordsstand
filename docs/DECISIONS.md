# Decisions

The product decisions for Where Landlords Stand, numbered in the order they were made, each with who made it and
when. Where another document disagrees with one of these, the decision stands. A new decision goes at the end with
the next number; when one replaces another, the old one keeps a line saying which replaced it.

## Ground rules

Set by the owner when the project began (3 November 2026):

- Every figure shown traces to a source file and year. A guess is never presented as data.
- Readers are never told to avoid or refuse a landlord: refusing an offer can cost an applicant their priority.
- Only published figures are used, and a publisher's figure is never changed by us.
- No landlord logos. Names only.
- Fetching is done as a good citizen: one request at a time, at least a second apart, with a user agent that names
  the project, and every response kept so it is fetched once.
- The repository is public, like the sister sites'. The code is under the AGPL-3.0, as theirs is.

## 1. Name and domain

Where Landlords Stand, at wherelandlordsstand.com (owner, 5 November 2026). The charity's hub links to
www.wherelandlordsstand.com, which Cloudflare redirects to the bare domain. The contact address is
admin@wherelandlordsstand.com.

## 2. No league table

There is no single overall ranking of landlords. A landlord is shown only in bands within its peer group (top
quarter, upper middle, lower middle, bottom quarter) for overall satisfaction and each pillar, with the regulator's
own grade beside them (owner, 3 November 2026). docs/METHOD.md explains the bands.

## 3. Coverage

England, landlords with 1,000 or more homes: those in the latest Tenant Satisfaction Measures data. Smaller
landlords get a "not covered" message that explains the threshold (owner, 3 November 2026).

## 4. Councils

Council landlords get full profiles, and link to their page on Where Councils Stand
(wherecouncilsstand.com/councils/<GSS code>) where that site covers the council (owner, 3 November 2026).

## 5. Building safety

The building safety checks (BS01 to BS05) are shown outside the bands: "all done" when every check that applies is
published as 100%, otherwise each check with the published share of homes that had it (owner, 3 November 2026). The
share is shown as published, because "gaps in N% of homes" would mean subtracting from a published figure.

## 6. No AI

No AI in version 1: the site publishes no AI-written text, uses no AI service and installs no AI library (owner,
3 November 2026). `tests/test_dependencies.py` fails if an AI library is ever installed.

## 7. Corrections

Our own processing errors are fixed and listed on the corrections page. Publishers' figures are never changed by us
(owner, 3 November 2026).

## 8. Owner

A project of Where They Stand (wheretheystand.uk), like the sister sites (owner, 3 November 2026).

## 9. Ombudsman data, for now

The Ombudsman's landlord tables are used while its reuse terms are confirmed (owner, 3 November 2026). The owner sent
the email asking for its reuse terms and attribution, the number of homes per landlord, and its empty Table 6 on 7
December 2026 (`outreach/2026-11/ombudsman.txt`). Still open: record the answer here (docs/BETA.md).

## 10. Ombudsman figures

Only the Ombudsman's own published figures are shown: findings, the share found at fault (its maladministration
rate), severe findings and compensation. We work out no rate per 1,000 homes, because the Ombudsman doesn't publish
one (owner, 3 November 2026).

## 11. Licence for our own work

Our own work (the text we write, the bands, peer groups, homes by council area and the method) is under CC BY 4.0,
as on Where MPs Stand. Publishers' figures stay under their own terms. The name and mark are not covered (owner,
3 November 2026).

## 12. Public alpha, then beta

The site is public at wherelandlordsstand.com, in alpha, and says so with a banner on every page (owner,
6 November 2026). New pages from the weekly update go live only when the owner approves them by email. Beta needs
three gates: a review of the method, testing with applicants and an adviser's sign-off of the wording
(docs/BETA.md). The launch switch (`[site] launched`) only lets search engines in, and was turned on in November 2026
(docs/DEPLOY.md, "The launch switch").

The owner moved the site to beta on 5 December 2026, with every Where They Stand site, without waiting for the three
gates (the owner, 5 December 2026; 31). The gates are still to be done, as a to-do list in docs/BETA.md. The approval
of new pages by email is unchanged.

## 13. The phase banner's wording

The banner follows the family's shape: one sentence, then a link to the report form (17 November 2026, with family
kit 2.0). Since 5 December 2026 it is the beta banner, in Where MPs Stand's words: the tag "Beta", a space, "This
site is still being improved." and the link "Report a problem" (the owner, 5 December 2026; 31). Replaced by the kit's phase tag beside the site's name the same day (32.2).

## 14. The mark

The site's picture mark is a front door swung wide towards the reader, its panels, letterbox and knob in view and the
hall lit behind it, on the family's rounded roof-slate tile (`#40484D`) with a fine gilt edge (`#D9BC72`), drawn in
ivory (`#F3EAD6`). The owner chose it on 6 November 2026. It has no book, because the book is already the spine in
"A Where They Stand project", and it must stay distinct from Where Councils Stand's town hall. docs/DESIGN.md, "The
mark", describes it.

## 15. Corrections and the right of reply

The charity's impartiality policy, section 7, is built into the site, in the family glossary's words (owner,
12 November 2026). The policy's own figures (150 words, 5 and 20 working days, three months) are used as they stand.

- Corrections cover everything the site says about a landlord, not only its figures: how its grade and bands are
  shown, its peer group, how its names are matched and its companies grouped, mergers, the homes listed in each area
  and the compare page.
- The report form offers the policy's routes ("Something is wrong", "You've been characterised unfairly"), a
  person's details to remove (dealt with first) and anything else. It works without JavaScript.
- "If you're named" (`/named/`) explains the routes, what a statement can say and how it is shown, how the sender is
  checked, the response times (a reply within 5 working days and a decision within 20), and how to appeal.
- A landlord can send a statement of up to 150 words. The owner confirms who sent it, then publishes it as written
  or declines it with reasons. A statement is never edited, so one over a limit is refused and the sender told why,
  never cut to fit. Every decision and its reason is logged.
- A published statement goes on the live pages at once, beside its item and on the landlord's own page, headed
  "Statement from [name], [date]" and marked as the landlord's own words. It is never part of the figures: search,
  the downloads, the bands and the checks never see it (`tests/test_statements.py`).

docs/OPERATIONS.md, "Readers' reports, statements and missed searches", says how it works.

## 16. The family's shared package

The parts every Where They Stand site shares come from the charity's shared package, wts-core: settings, the state
database, the limit on posts, readers' reports and the right of reply, backups, and the commands for them (owner,
13 November 2026). It is installed as the wheel of a tagged release, without its AI part (decision 6). Everything
about landlords stays here: the data, the method, the pages and every word a reader sees.

The site's behaviour before the move was recorded in `tests/golden/`, and the tests check that the site still gives
it, with each intended difference named. Readers saw three changes: two sentences of the privacy page and one on "If
you're named" now say what the code does (a statement's email address is deleted three months after the statement
is withdrawn, declined or removed; backups are kept for up to two months), and a statement's markup asks search
engines not to quote it as the site's own words. The site's old tables are kept for the way back until 1 February
2027 (docs/OPERATIONS.md, "Going back, and coming forward again").

## 17. Hiding a landlord's page while a concern is decided

The impartiality policy says an item is hidden, with a note, while a concern about it is decided (7.3). Here the item
is a landlord's page (owner, 15 November 2026). Hiding takes effect at once, with no rebuild or approval, and
`landlords unhide` puts everything back exactly. While hidden, the page shows only the landlord's name, a sentence
saying it is hidden and the note; the landlord is left out of every list, search, the compare page, the sitemap and
the downloads. Pages that name it for their own reasons, and bands worked out with it among its peers, are left as
they are. docs/OPERATIONS.md, "Hiding a landlord's page while a concern is decided", has the details.

Decided at the same time: the corrections page's list of fixes also shows the public note given when a report is
closed, and never anything a reporter typed.

## 18. wts-core 0.3.0

The site went live on wts-core 0.3.0, so that it was deployed onto the shared package once (November 2026). Not
taken from 0.3.0, as this site does not need them: the package's `would-lapse` command (the site's own
`landlords lapsing` says the same), the check route's weekly figures and the privacy check of briefings (this site
has no briefings), and the notice about older command names (this site keeps its own).

## 19. Titles, descriptions and links between pages

Search results showed most pages under the same few words (November 2026): every area's description was "N landlords
we cover own homes in this area.", and a landlord's page didn't say what it holds for people who search for a
landlord's "reviews" or "complaints". So (19 November 2026):

- A landlord's title is "[name]: tenant satisfaction and complaints" (replaced by 40: "[name]: repairs, complaints and
  the regulator's grade"), and its description is made only from figures
  its page shows, in the page's terms: the regulator's grade and its month, overall satisfaction and its band among
  similar landlords, and the Ombudsman's latest share of findings at fault, as many as fit in 160 characters. The
  word "reviews" is not used: the tenant survey is the regulator's measure, not reviews.
- An area's title is "Housing associations in [area]", or "Housing associations and council landlords in [area]"
  where a council we cover owns homes there; its description gives how many landlords we cover own rented homes
  there and which owns the most.
- A title ends "| Where Landlords Stand" only where that keeps it to 70 characters. (Replaced by 28: this was an
  implementer's choice for search results, not the owner's, and the owner chose to end every title with the site's
  name.)
- A landlord's page links to the council areas where it owns homes, and to up to six landlords in its group of
  similar landlords, those nearest it in size (the number of tenants in its survey, which the groups are made by).
  The order is by size only, never by any result, so it is not a ranking (decision 2).

The wording is in `config/wording.toml` ([profile], [similar], [area]).

## 20. Measurement for Google Ad Grants, built and switched off

The charity will apply for Google Ad Grants once it is registered, which needs the Google tag on the sites to count
conversions (the charity's review plan, Part D; its `family/MEASUREMENT.md`). It is built now and off, so the site is
what it was until the owner turns it on (21 November 2026):

- The switch is `[ads] measurement` and `tag` in `config/settings.toml`, false and empty; on the server
  `LANDLORDS_ADS_MEASUREMENT` and `LANDLORDS_ADS_TAG` in `deploy/.env`, like the launch switch. Off, the pages carry
  nothing of it but the family kit's inert `data-wts-conversion` marks, and the build copies no `measure.js`.
- On, every page loads the kit's `measure.js` (under `assets/`, fingerprinted like the site's other files), which
  shows the family's consent banner and loads the Google tag only if the reader accepts. The footer gains
  "Measurement choices" on a line of its own after the notices: it is a control, not a page, so the footer keeps the
  family's six links. The privacy page is `[privacy_measurement]` in `config/wording.toml`, a draft in the
  glossary's "once registered" words; the build refuses it while it still says `NNNNNNN` or "(draft". The API's
  policy adds the kit's Google hosts (`src/landlords/family/measure-csp.json`). A change of the switch counts as
  something new, so the next update rebuilds the pages, which wait for approval as always.
- What is measured: a figure's source opened (the publisher's page or the file, in each page's list of sources), a
  download from the data page, the Donate link in the kit's shelf, and a report or statement sent, counted when its
  thank-you page loads (the forms work without script). Nothing else: no page views, and never a search.
- The front door on the shared server replaces this site's policy with its own, so it must change too before the
  switch is turned on: the charity's `family/front-door-measurement.patch` (docs/DEPLOY.md, "Measurement").

## 21. The family's header and menu

The owner asked for the family's six sites to have one header and menu: the same style, the names in line, one line
on a 390px phone where they fit, and no Methodology in the header (1 December 2026, with family kit 2.4.0). Here:

- The menu is Find a landlord, Areas, Compare, Your rights: the site's four main tasks. Methodology left it. It is
  in the footer, as it already was, after About; the footer's six links are unchanged.
- The header is drawn by the kit (`wts-masthead`, `wts-nav`, `wts-phase` in `src/landlords/family/family.css`), on
  this site's cloth. The site's own header styles went, and with them the menu that scrolled sideways on a phone and
  its script, `tabs.js`: with five links the last one, Methodology, started out of sight at 390px. The four links now
  show on one line at 390px and at 360px, and wrap to a second line on a narrower screen.
- The mark, the name, the endorsement, the colours and the alpha banner's words are as they were. (The mark became
  a link to the home page in 24.)

docs/DESIGN.md, "Layout", describes the header.

## 22. The family's words

The owner reviewed where the six sites' wording had drifted apart and agreed to bring them into line with the family
glossary (`family/GLOSSARY.md` in the charity's repository, as revised on 1 December 2026). When this site's text and
the glossary disagree, the site changes. Here:

- The privacy page names a data controller, gives the reader's rights and a route to complain. It follows the
  glossary's skeleton: "Privacy", the first sentence ("This site uses no cookies, advertising or tracking, and needs
  no account."), "Last updated", "Data controller" with the glossary's sentence, the sections on what is kept and for
  how long as they were, "Your rights" (a copy, correction, deletion, objection) and a link to the Information
  Commissioner's Office. The page for when measurement is on (20) has the same sections in the same order.
- The alpha banner is the tag, a space, "This site is new and still being tested." and the link "Report a problem",
  which goes to the report form (`corrections/#report`). (Beta since 5 December 2026, in Where MPs Stand's words: 31.) The clause about checking a figure against its source left
  the banner; the terms still say it.
- The report form: the legend "What is wrong?", the choices "An error", "An unfair description", "Remove a private
  person's details" and "Something else", the button "Send report", and the thank-you "Thank you. We have your
  report." The glossary's fifth choice, "A statement in your own words", is a line under the choices that links to
  the statement form on "If you're named", because a statement has a form of its own here. The list under the form is
  the "Corrections log", and says "None so far." when empty. The values kept with each report have not changed.
- "Anything that may be unlawful or harmful is dealt with sooner, and requests to remove a private person's details
  come first."; the Accessibility page promises the family's times ("We reply within 5 working days, and decide
  within 20 working days.", where it said 10 working days); "Running the site" on About and the terms' first
  paragraph say that the charity will run the site once it is registered; the page not found has the glossary's
  sentences, the site's three main links and a link to the report form; the footer's licence sentence comes first
  ("The code is under AGPL-3.0 and our own work under CC BY 4.0."; since 31 the owner's sentence on reuse comes before
  it); the status page is "Status".
- The charity's corrections page moved on 1 December 2026 to https://wheretheystand.uk/corrections (the old address,
  /right-of-reply, redirects there). "Unfair descriptions" on "If you're named" now links to it, with link text that
  says where it goes ("Where They Stand's corrections page", which summarises the impartiality policy) in place of a
  link on the words "impartiality policy". No other page linked the old address.
- The privacy page for when measurement is on opens "This site uses no cookies or tracking unless you agree to
  measurement, shows no advertising, and needs no account.", as that is what is true of it.
- Page text has curly quotation marks and apostrophes, the measures' names in `config/scoring.toml` among them. Names
  taken from the publishers' files are left as published. (That sentence was an implementer's, not the owner's.
  Replaced by 28: names are shown tidied, and the data and addresses keep them as published.)
- The site still writes as "we".

Left as they were, for the owner: who is "not liable" in the terms; the home page's title and description; the
sentences for the sister sites on About; the Methodology page's numbered headings; the section names on "If you're
named"; and whether the privacy page should state a legal basis, as the briefing sites' pages do.

## 23. The family kit's page, type, buttons and fields (kit 2.5.0)

The owner agreed on 1 December 2026 to bring the six Where They Stand sites into line where they had drifted apart.
Family kit 2.5.0 holds the parts each site had built for itself, and where the kit's value and this site's differed,
the kit's was taken. Here:

- Links are the kit's slate for this site (`--wts-link` from `wts-cloth--landlords`: `#40484D`, `#B3BEC5` in dark
  mode), not the site's own blue-slate (`#2F4A5E`, `#A9C6DC`), so every family site's links are its cloth. The focus
  ring is the same slate on the page (it was the text colour), white on the band.
- Type: body text 18px on a computer (was 17px), 17px on a phone; h2 up to 30px (was 26px), h3 1.3rem (was 1.2rem);
  the pages that open with a lede (the home page, Terms) use the kit's, 19px to 22px. Running text is held to 46rem
  (was 48rem).
- The page's column and gutter are the kit's `wts-wrap` (the same 72rem and 16px to 48px as before).
- Buttons are the kit's: 44px tall (they were at least 24px), filled with the link colour, so in dark mode a light
  button with dark words. Compare's "Remove" buttons are the kit's secondary button.
- Fields are the kit's: 44px tall, a 1px edge in muted ink, as wide as the form, which is held to the reading
  measure. Each field's line of help now comes between its name and the box (it was under the box), as the kit sets
  them out; the report form's radio buttons sit in 44px rows with their hints under their words.
- The response times and the line about turning down an offer, outside the landlord's card, are the kit's note: the
  same grey with a faint edge, held to the reading measure (they used the whole column).
- The footer is the kit's `footer.html` under the shelf. Its six links and the short independence line are the same
  words as before, now from the kit (projects.json) rather than `config/wording.toml`; the licence and source notices
  are this site's, in the kit's slot, and "Measurement choices" is a second line of notices.
- The head takes the kit's web manifest, font preloads and sharing tags, and the kit's structured data naming the
  charity as the site's publisher on every page (where the site's address is known, as before); the home page's own
  WebSite block went, as the kit's says the same.
- Kept as the site's own: the mark (its tile still takes the other slate on the band, now written with
  `light-dark()`), the card and its band squares (filled squares are the cloth's text colour, as they were), the A
  to Z, statements and tables. The site's own colours left in its stylesheet use `light-dark()`, not a dark-mode
  media query.
- CI checks the kit's copy is the version it names (the family's `kit` job), as on the other sites.
- Kit 2.5.1 (2 December 2026) spaces only plain lists' items, so the site's own rule taking that space off its lists
  with a class went; its `.list` lists keep the same space with a rule of their own. Nothing else on its pages moved.

docs/DESIGN.md describes the result.

## 24. The owner's decisions on the family's open points (kit 2.5.2)

The owner settled the points the family glossary had left open (the owner, 2 December 2026), and kit 2.5.2 came with
them. They are rows in the charity's `family/GLOSSARY.md`; here, by row:

- "Home page title": the home page's `<title>` and link card's title were already the glossary's line for this site,
  "Where Landlords Stand: social landlords in England compared". Unchanged; a test now checks both.
- "The mark in the header": the mark is a link to the home page, as the name beside it is, kept out of the keyboard's
  path and hidden from screen readers (`tabindex="-1" aria-hidden="true"`), since the name is the link they meet. It
  was a `<span>`.
- "The About page's opening": About opens with one paragraph (`wts-lede`) before "Purpose": the family's line for
  the site in `projects.json` as a sentence, the site's name in place of its "Social housing:" label.
- "Liability, in the Terms": "To the extent the law allows, Where They Stand is not liable for any loss arising from
  use of, or reliance on, the site." (the glossary's sentence for a site that writes no briefings). It already named
  Where They Stand; unchanged.
- "The legal basis, on the privacy page": both privacy pages have "Legal basis" before "Your rights": legitimate
  interests for what the site keeps to run itself (searches that find nothing, reports, statements, the email
  addresses sent with them, and backups; it keeps no logs of visits), and on the page for when measurement is on,
  consent for measurement, as its measurement section already said. Both say "Last updated 2 December 2026".
- "The press page": it was already "Press" as its link (on About), title and heading. Unchanged; a test checks it.
- "Impartiality": no page has a section on how the site stays fair to every party (About's "Running the site" says it
  is independent), so no heading changed.
- "Menu groups" and "The kinds of briefing": the menu has no groups and the site writes no briefings.
- Kit 2.5.2: the link card's alt text has curly apostrophes. CI's kit job names 2.5.2.


## 25. The privacy notices after the owner's privacy audit (the owner, 2 December 2026)

The owner had the family's privacy notices audited, and asked for the changes to be made the same day. Both notices
changed (`[privacy]` and the draft for when measurement is on, `[privacy_measurement]`, in `config/wording.toml`),
each still "Last updated 2 December 2026":

- Searches that found nothing are kept for 90 days, then deleted automatically (the owner, 2 December 2026, after
  the privacy audit). They had been kept for ever. `landlords nightly` deletes them (`State.forget_old_missed`,
  `state.MISSED_KEPT_DAYS`), after the night's backup and before the file is written out afresh, so the words are
  gone from the file too; backups hold them until they age out, as for email addresses. The nightly was chosen over
  deleting on each new search because it runs every night whether or not anyone searches. "Searches" says so, and
  that at most 80 characters of the words are kept, as the API has always cut them. A line by the search box, after
  its hint, asks people not to type personal details, such as their own name or address (`[search] personal`).
- "Visits" became "Visits, hosting and email": Cloudflare sees each request, including the IP address; its analytics
  and visitor tracking are off; it may set a short-lived security cookie to check that a visitor isn't an automated
  program ("Cookies and tracking" points to it as the one exception). The server is rented from Hostkey, in London.
  Mail to admin@wherelandlordsstand.com goes through Cloudflare's email routing to the charity's Gmail account.
- "Backups": a copy of each nightly backup is kept off site by Backblaze, in Amsterdam, for up to two months (the
  last 60 copies, `BACKUPS_KEPT_DAYS`).
- New "Outside the UK", before "Legal basis": Cloudflare in the United States (the UK Extension to the Data Privacy
  Framework, and its data processing addendum with the EU standard contractual clauses and the UK Addendum),
  Backblaze in the EU, Google for email, and that a copy of the safeguards can be asked for. The site uses no AI, so
  it names no AI company.
- "Legal basis" names Cloudflare's handling of each visit, and keeping the site secure.
- "Your rights" adds restriction, keeps "Because we do not know who you are, …", and gives the right to object its
  own paragraph, as the law asks; the draft adds that withdrawing consent does not affect measurement made before.
- New "Complaints", last: to us first, acknowledged within 30 days, kept told and given the outcome; then the
  Information Commission (the ICO), which is now named once. The rights page's FOI route uses the new name too.
- Links: "report a mistake" goes to the Corrections page's form, "If you're named" to its page, and the charity's
  impartiality policy, section 7.2, to Where They Stand's corrections page, which summarises it. The policy itself is
  a draft for the trustees and is not published, so there is nothing else to link to. The privacy page's links to
  this site's own pages are now made relative to it (`site_pages.privacy_html`).

tests/test_privacy.py checks the notices and the retention; tests/test_measure.py now allows "Google" on the live
notice only in its two sentences about email.

## 26. The UX audit of 3 December 2026

The owner had the family's sites audited for ease of use, and asked for the audit's points to be taken unless there
was a compelling reason not to (3 December 2026). Taken here:

- The rights page shows the day each section was checked, but no longer the date it is due to be checked again: once
  passed, that date made the advice look neglected. The date stays in `config/rights.toml` for `landlords check` and
  the weekly email. Awaab's Law now says phase 2 is in force (since 30 November 2026, S.I. 2026/1195).
- The Ombudsman's figures: "1 of the findings was a severe failing"; a report on a company in the landlord's group
  says first that the company is part of the landlord; fewer than 30 findings are called a small number whose share
  found at fault can change a lot from year to year (`small_under` in `config/wording.toml`, a threshold set here that
  the owner may change; the owner confirmed 30 in 28); years are written 2025/26 throughout, as the regulator writes
  them.
- The regulator's notes are quoted as it wrote them, and the short names in them (LCRA, LCHO, TSM, RP01, RP02)
  explained. A source's title loses the doubled file type the Ombudsman's page adds, and its file link gives the
  type and size once; the data page gives sizes over a megabyte in MB.
- Where Councils Stand's list of councils was refreshed, so Birmingham's area page links there again.
- Links to each letter above the list of landlords and the list of areas (now under their letters); the search hint
  says the site covers social landlords in England with 1,000 or more homes; an area's landlords with fewer than 10
  homes there in a second table that opens from a line; a line explaining the dash; "across England" in the note on
  the 1,000 homes.
- A landlord's page: "Compare with another landlord" under its name, and every area, the rest opening from "Show N
  more areas". The compare page suggests where to start when nobody is picked.
- Accessibility and Press open with a lede; Methodology's opening no longer names a file of code; "Tell us what’s
  unfair" on "If you're named"; four display names with "of", "and" and "upon" in small letters.

Not taken, and why:

The points below that were left for the owner were put to the owner with their pros and cons, and the owner's
answers (4 December 2026) are in 28: the title suffix, the tidier names and both filters were taken after all.

- An England-wide share of findings at fault beside each landlord's: the Ombudsman's tables publish no national
  figure, and adding up their rows would give a figure of our own, for the landlords with 5 or more findings only
  (10: only the Ombudsman's own published figures are shown).
- "| Where Landlords Stand" at the end of every landlord's and area's title: 19 keeps the site's name only where the
  title stays within 70 characters.
- Tidier names from the publishers' files ("Bristol, City of", "St. Helens", straight apostrophes in landlords'
  names): 22 leaves them as published. Only the site's own display names were changed.
- The spam trap on the report and statement forms was already hidden: off screen, `aria-hidden="true"`,
  `tabindex="-1"` and `autocomplete="off"`. A text capture of the page includes it; a screen reader doesn't.
- A live filter on the list of areas, and a councils and housing associations filter on the home page: each needs a
  script on a page that otherwise loads none (README, "Content pages load no scripts"). The links to each letter do
  the same job without one. For the owner.

## 27. Family kit 2.6.0 (3 December 2026)

Kit 2.6.0 gives the footer's shelf a third group, "Games", holding Understudy: Lumaya, which the shelf had drawn under
"International"; the family glossary names three shelves (United Kingdom; International; Games). CI's kit job names
2.6.0.

## 28. The owner's answers on the UX audit's open points (the owner, 4 December 2026)

Five points from the UX audit (26) were put to the owner, each with its pros and cons. The owner's answers:

1. Every page's title ends "| Where Landlords Stand", whatever its length. This replaces 19's "only where that keeps
   it to 70 characters", which was an implementer's choice for search results, not the owner's.
2. The publishers' area names are tidied for display: "Bristol, City of" as "Bristol", "Herefordshire, County of" as
   "Herefordshire", "Kingston upon Hull, City of" as "Kingston upon Hull", and any similar oddities; with them the
   audit's smaller points, "St." as "St" and curly apostrophes in names (King’s Lynn, Durham Aged Mineworkers’,
   Mosscare St Vincent’s, YMCA St Paul’s). Display only: the data is matched against the publishers' files each week
   with the names as published, and no address changes. This replaces 22's line "Names taken from the publishers'
   files are left as published", which was an implementer's line: display names are tidied, the data and addresses
   are as published.
3. A live filter on the list of council areas (`/areas/`), and a councils and housing associations filter on the home
   page's list of all landlords. The README's "Content pages load no scripts" was an implementer's design choice; the
   owner allows a small script for these, as long as the pages work as before without it.
4. The note that a number of findings is small stays at fewer than 30 findings (`small_under`). 26 set it; the owner
   confirmed 30.
5. The weekly update refreshes the list of councils that Where Councils Stand covers, keeping the last good copy, and
   saying so in its log, if that site can't be reached, as Where MPs Stand does. It had been done by hand with
   `landlords sister-councils`, and had fallen 69 councils behind.

How they were carried out. These are implementation choices, not the owner's:

- Titles: the home page keeps its title, "Where Landlords Stand: social landlords in England compared", the family
  glossary's line for the site that the owner chose on 2 December 2026 (24); it already starts with the site's name.
  `tests/test_data.py` checks every built page's title.
- Names: one rule, `tidy_name` in `src/landlords/register.py`, for every name a page shows (areas' names, and
  landlords' names and other names from the register): an inverted ", City of" or ", County of" dropped; "St." as
  "St"; "Of", "And" and "Upon" inside a name in small letters (the publishers' files also have "East Riding Of
  Yorkshire", "Kingston Upon Thames" and "Nuneaton And Bedworth" beside the usual spelling); apostrophes curly; and
  "Bournemouth Christchurch and Poole" with the comma of the council's own name. Matching, the checks, the downloads
  (`homes-by-area.csv` keeps each area's name as published) and every address use the names as published: an area's
  address is made from its published name, so `/areas/bristol-city-of/` is where it was. The Ombudsman's tables on a
  landlord's page still give the names the Ombudsman published. The A to Z lists ignore apostrophes when sorting, so
  King’s Lynn comes before Kingston; "Bristol" was already under B.
- Filters: one small script of the site's own, `filter.js`, loaded by the home page (after `search.js`) and the list
  of areas. Each filter is in the page with the `hidden` attribute, and only the script shows it. On the list of
  areas a labelled box narrows the list as you type, ignoring capitals, accents and apostrophes; on the home page
  radio buttons offer all landlords, councils, housing associations or for-profit landlords (the fourth because 9
  landlords are neither, and would otherwise be found under no choice but "All landlords"). A letter with nothing left
  loses its heading, its list and its link above the list; a line under the filter, a polite live region, says how
  many are shown ("Showing 1 of 296 council areas."), half a second after typing stops or at once on Enter. The
  content security policy already allowed scripts from the site only (`script-src 'self'`, in `src/landlords/api.py`
  and in the shared front door's policy), so it is unchanged, and no script is written in a page. A landlord's page
  and an area's page still load no script. `scripts/a11y.mjs` checks both filters in use.
- The list of councils: the update keeps its copy in the data folder (`data/sisters/councils_covered.csv`), using the
  copy kept with the code (`data_static/councils_covered.csv`) until it has one. A change in the councils covered
  rebuilds the pages, which wait for approval as usual. An answer that is not the list, or that covers fewer than
  half as many councils as the last copy, is treated like no answer. The weekly email says when the list couldn't
  be read, or how many councils were added or removed. docs/OPERATIONS.md, "Links to Where Councils Stand", has the
  details.

## 29. Family kit 2.6.1 (the owner, 4 December 2026)

After a check of how soon each family site shows its first words on a slow phone connection, the owner asked for
the fixes. Kit 2.6.1 makes Source Serif 4 its 20pt cut, the font at one optical size, so the file every page preloads
is 49 KB, not 122 KB, and headings no longer wait for it. CI's kit job names 2.6.1.

## 30. Family kit 2.7.0 (the owner, 4 December 2026)

After Google's PageSpeed Insights checks of the family's sites, the owner asked for the fixes. Kit 2.7.0 puts the
kit's stylesheets into one, `kit.css`, which the kit's head links, so every page waits for one small file where it
had two (`fonts.css` and `family.css`); the build copies it into `assets/` with the fonts' fingerprinted names in it,
as it did `fonts.css`. And it gives each font stand-ins sized to it, so a page keeps its lines when the fonts arrive
instead of rewrapping and moving. The approval page uses `kit.css` too, or a live build's older two files until the
next build. CI's kit job names 2.7.0.

## 31. Beta, examples to try, councils' names and reuse (the owner, 5 December 2026)

The owner's decisions:

1. Beta, not alpha. Every Where They Stand site goes to beta now, with the same banner, without waiting for the
   three gates in docs/BETA.md. The phase banner is what Where MPs Stand shows: the tag "Beta", a space, "This site is
   still being improved." and the link "Report a problem", to the report form as before. Every mention of alpha (the
   banner, the Press page, the Methodology page, the settings and docs) now says beta. This replaces the alpha in 12
   and 13. The rule that new pages from the weekly update go live only once the owner approves them by email is
   separate, and unchanged. The banner itself was replaced by the phase tag the same day (32.2).
2. Examples above the list. The home page has one line above "All landlords" linking a few well-known landlords, so
   a visitor without an advert to hand can see a landlord's page in one click. It works without JavaScript.
3. London boroughs' names. Tenants know a London borough by the name on its letters and adverts, almost always
   "<Borough> Council". Every London borough is shown as "<Borough> Council", filed under its borough's letter;
   Westminster as "Westminster City Council"; the City of London Corporation keeps its name. Display only, as in 28:
   matching and addresses are unchanged, the old names still find the landlord in search, and the landlord's page
   gives the name it is registered under. Other councils with "Council" twice are fixed too.
4. Make it obvious that people can use and quote the site: "that's the point of the site". The footer's licence
   paragraph opens "Quote it, share it, use it: just say where it came from.", before "The code is under …". The Press
   page opens, right after its heading, with "Use it. Quote it, cite it, screenshot it and share it, in print, on air
   or online, commercial or not. That's what it's for. Just say where it came from: credit Where Landlords Stand and
   link to the page." Anywhere else the site talks about reuse, it leads with the permission.

How they were carried out. These are the implementer's choices, not the owner's:

- The banner: `[site] stage` in `config/settings.toml` is "beta", and the banner's words are `[site] beta` in
  `config/wording.toml` (`site.phase_banner` shows the words for whichever phase `stage` names, and nothing when it
  is empty). The comments that said new pages wait for approval because the site is "in alpha" now give decision 12
  as the reason; the rule itself did not change. `tests/test_parity.py` names the phase as the second intended
  difference from the settings recorded on 13 November 2026.
- The examples: "Or try one: Clarion, Peabody, Places for People, Leeds City Council" (`[search] examples` and
  `example_landlords`), two of the largest housing associations, a national one, and a large council whose page has
  every part of the card (a grade, bands that are not the bottom quarter, and the Ombudsman's figures). Birmingham
  City Council was considered, but it has no grade from the regulator yet, so its card is the least complete of the
  large councils. Each is a plain link with the short name people use; one whose page is hidden is left out.
- Names: `landlord_name` in `src/landlords/register.py`, used for a landlord's own name wherever a page shows it
  (its page, the A to Z, search, the compare page, the downloads' `name` column, group and successor names). It is
  `tidy_name`, then "London Borough of X", "London Borough of X Council" and "X London Borough Council" as "X
  Council"; "City of Westminster Council" as "Westminster City Council"; and "Royal Borough of Kingston upon Thames"
  as "Kingston Council", the name its own news uses. The Royal Boroughs of Greenwich and of Kensington and Chelsea
  call themselves that on their own sites ("Royal Borough of Kensington and Chelsea" in its title and footer; "Royal
  Borough of Greenwich", branded "Royal Greenwich", on its letters and pages), so they keep those names, and the A to
  Z files them under G and K by leaving out a leading "Royal Borough of", as it leaves out "The". Other names
  (aliases) and areas' names are as `tidy_name` leaves them, and an alias the same as the page's name is not given
  again as "also known as".
- No other council in the register had "Council" twice. Two had the hyphens of their own names missing, and are
  shown with them, as their areas already were: "Southend-on-Sea City Council" and "Stoke-on-Trent City Council"
  (`tidy_name`). "City of Doncaster Council", "City of Lincoln Council", "City of Wolverhampton Council" and "City of
  York Council" are those councils' own names, and stay under C.
- A landlord's page gives its registered name under its heading, after its type ("Council; registered as London
  Borough of Camden Council."; `[profile] registered_as`), where the name shown is not the registered name less
  "Limited" and the like. That is 26 pages: Westminster, Kingston, the 23 other London boroughs renamed by the rule,
  and Teign Housing (registered as Teign Homes).
- Search: each landlord's entry still holds its registered name and every alias, so "London Borough of Camden"
  finds Camden Council; a registered council without a page (Bexley, Bromley, Merton, Richmond upon Thames) is shown
  and found by the same rule.
- Reuse: the Press page's lede is the owner's paragraph; its old lede ("For journalists: …") follows it as an
  ordinary paragraph. Checked against the licences: our own work is CC BY 4.0, which allows any use, commercial
  included, with credit (and, strictly, a link to the licence and a note of changes, which the terms page asks for);
  the regulator's figures are under the Open Government Licence v3.0, which also allows commercial use with an
  acknowledgement of the source. The Housing Ombudsman's figures are © Housing Ombudsman Service and its terms for
  reuse are still being confirmed (9), so the Press page's "Citing a landlord's page", the terms and the data page
  still say so, after the permission. The terms' "Reusing our work" now opens with what you may do, then the licence;
  the Press page's citing section and the data page's "Using this data" open with the permission too. The terms say
  "Last updated 5 December 2026".

## 32. Family kit 2.8.0, the new voice and the pages renamed (the owner, 5 December 2026)

After the owner's review of the hub, the family moves to a lighter, larger, more personal look and voice: the sites
should feel like a talented developer doing good work in their own way, not like a government service, a think tank
or a charity template. Playfulness on the sister sites is intended; on this site the voice is warm and plain and never
jokey, because its readers may be deciding where to live. Accuracy about the data and the checking of sources never
gives way to it, and nothing makes fun of anyone named on the site. The owner's decisions:

1. Family kit 2.8.0, synced, and CI's kit job names it.
2. The phase tag ("Beta", beside the site's name, linking to the report form) replaces the strip under the header.
   The report form's introduction starts "This site is still being improved." This replaces the banner in 31.1.
3. No grey boxes and bigger type: the kit's panels with a spine down their edge, notes under a rule, and a display
   heading on the home page. The home page's grey box on council areas becomes a panel, keeping its words.
4. Something real and useful from the data beside the search box, in the kit's strip for what is newest.
5. The Press page becomes "Use it", at `/use-it/`, opening with the owner's paragraph in 31.4; `/press/` is sent
   there for good (301).
6. Terms and Accessibility become one short page, "The small print", at `/small-print/`, with `#terms` and
   `#accessibility`; their old addresses are sent there for good. Status, Privacy, Corrections and "If you're named"
   keep their own pages.
7. The footer is the kit's: About, Methodology, Use it, Corrections, Privacy, The small print, Status, Source code,
   then the notices, then "Made by Rob Mitchell", linking to his note on the hub's About page.
8. The About page is the site's own, without the family's shared headings, and credits Rob Mitchell.
9. The family glossary's new voice on the pages a first-time visitor meets: the home page, About, Use it, the small
   print, the 404 page, empty states and the corrections log, never changing a figure, a finding or a method.
10. The README is a good front page for a technical visitor, with a credit line.
11. The 404 page says "Sorry, there's no page here." under its heading, then its usual links, with no joke on
    purpose. The thank-you for a report adds "Every report is read by a person, and spotting mistakes is how the
    record stays right." Every page's source opens with a short hello, and the site has a `/humans.txt`.
12. A search that finds nothing adds "We've noted the name, so we can add it if it's one we should cover.", if that
    is true.

How they were carried out. These are the implementer's choices, not the owner's:

- The live element: "Latest figures", the newest year of the tenants' survey and of the Ombudsman's figures in the
  pages ("2025/26, from the Regulator of Social Housing"), then "We look for new figures every week. These pages were
  made on [date]." and a link to Status ("How up to date the site is"). It is made when the pages are made, from what
  the build read (`status.snapshot`, the same record as the status page), so it is static HTML with no script and
  never claims more than the pages hold. For someone deciding about a home, how current the figures are mattered
  more than repeating the examples, which moved under the search box instead ("Or try one: …"; 31.2 still holds:
  they are above "All landlords" and need no script). The grades' date was left out: the register gives no date for
  its newest gradings file, only the day it was downloaded.
- A landlord's card, "Before you bid", was the site's other grey box; it is now a spine panel too.
- The redirects are in the app (`MOVED` in `src/landlords/api.py`), as every address on this site is served by it.
  `/press`, `/press/` and anything under it go to the same path under `/use-it/` (the logo files moved with the
  page); `/terms` and `/accessibility`, with or without the slash, go to `/small-print/#terms` and
  `/small-print/#accessibility`. Each keeps its query string. An address is moved only once the live pages have its
  new page, because new code goes live before the next build is approved. The data page's Dataset names
  `/small-print/#reuse` ("Reusing our work") as its licence page.
- The small print keeps everything the two pages said that is legal or factual: who runs the site, the licences and
  the credit asked for, the Ombudsman's terms still being confirmed, fair use, the family's liability sentence, the
  law that governs the terms, what works, the standard and the record of testing, the known limitation, and the
  response times. Its "Last updated" is at its foot, as on the hub.
- "We've noted the name" is shown only when it is true: search.js already sent a search that found nothing to
  `/api/missed` when the reader pressed Enter (not as they type), and the server kept its words for 90 days and listed
  the commonest in the weekly email. The server now answers whether it kept them (`"noted"`), and the sentence
  appears only then, and only after a search that found no name at all.
- "Every report is read by a person" is true because every report is kept for the owner, the weekly email gives the
  number waiting, and `landlords reports list` shows them (docs/OPERATIONS.md).
- The hello and `/humans.txt` are written from `[site] hello`, `humans` and `source` in `config/wording.toml`.
- The About page's headings are "Each landlord's page", "Before you decide", "Where They Stand" and "Getting in
  touch". It keeps the line about turning down an offer, the independence line exactly, the charity's status, the
  sister sites, the open source code and the routes for mistakes and for landlords; the links that were in "More
  about the site" are in its last paragraph. No other site linked to its sections, which had no ids.

## 33. Complaints, security headers, security.txt, the secret scan, restores and the measurement test (5 December 2026)

The charity's privacy plan of December 2026, Part C, items 4 to 9, as Where MPs Stand did them (its decision 71).

**Complaints.** The report form on the corrections page gains the family glossary's choice "A complaint about how
we handle your information", with its hint, after "Remove a private person's details" and before "Something else":
the law asks for an electronic way to complain (Data Protection Act 2018, section 164A). It is kept as the kind
`data-protection`. The older word `complaint`, in a link or a post, still means "An unfair description", as on the
sister sites, and `privacy` is no kind here; a word that is no kind is still kept with no kind. The site's check
answer counts the open ones (`waiting.complaints`), which Where MPs Stand's `deploy/waiting-alert.sh` reads for every
site on the server. This site's own lists say it too: `landlords reports list` adds "A complaint about how
information is handled (acknowledge within 30 days)" beside each one, and the weekly email counts them apart, with
the 30 days. The form shows each choice's hint under it at all times, as it does for the others. The privacy page
still gives the email address for a complaint: its words were not part of this change.

**Headers.** On the server the front door sends the family's headers in place of the site's (Where MPs Stand's
`deploy/Caddyfile`). Run without it, the site sends its own, now the same set: the policy gains `object-src 'none'`
beside `default-src 'self'`, `form-action 'self'` and `frame-ancestors 'none'`; `Strict-Transport-Security:
max-age=31536000`, with no `preload`, is new; and `Permissions-Policy` is the family's `camera=(), microphone=(),
geolocation=(), payment=(), usb=()` in place of `interest-cohort=()`, which named a browser feature (FLoC) that no
browser has any longer. Two things stay stricter than the family's set, because the site already was: `base-uri
'none'` (the family's is `'self'`; no page has a `<base>`), and `Referrer-Policy: no-referrer` (the family's is
`strict-origin-when-cross-origin`). `style-src` and `script-src` stay `'self'`, with no `'unsafe-inline'`. With
measurement on, the policy still adds exactly the kit's hosts.

**security.txt.** `/.well-known/security.txt` (RFC 9116), with Contact, Expires a year ahead, Preferred-Languages,
Canonical and a link to `SECURITY.md`, which says how to report a problem privately. The file is
`src/landlords/static/security.txt`. Every build writes it into its pages, and the site's API also answers the
address from the same file: the pages live on the server change only when a new build is approved, and this way the
file is served from the moment `update.sh` has run, and a renewed `Expires` does not wait for an approval. A test
fails once it has expired, and the charity's nightly check warns 60 days before.

**Secrets and fixtures.** CI's "secrets" job runs gitleaks 8.21.2, pinned by its checksum, over the repository and
its history, and `scripts/check_fixtures.py`, which fails on an email address in the tests that is not at
example.org, under `.example` or one of the sites' own. It found 83. None was a person's own address, but none was
reserved either: the mailbox the weekly email goes to, as `config/settings.toml` names it (`[publish] notify_to`),
which the tests now read from the settings instead of spelling out; and made-up addresses at `example-housing.org.uk`,
`example.gov.uk`, `b.org`, `d.org` and `f.org`, now under `.example`. The recorded files in `tests/golden/` were
changed in the same way by hand, since they were recorded from the code as it was before the move onto wts-core and
cannot be recorded again from today's. The address in `config/settings.toml`, in `docs/OPERATIONS.md` and in an
outreach letter is left as it is: it is the charity's own mailbox, and the check reads the tests only.

**Restores.** A restore from a backup would bring back what was erased after the backup was made.
`src/landlords/erased.py`, Where MPs Stand's module with only its docstring changed, keeps a record of erasures
beside the database (`erased.jsonl`: numbers and times, never a name or an address): a closed report's contact
address, and a statement that ended. `landlords backup` and `landlords restore` bring the record up to date first;
the site erases again whatever it names when it starts, each night in `landlords nightly` (first, before the
deleting by age), and on `landlords reapply-erased`. A row is matched by its number and its time of arrival together,
since a restored database reuses numbers. This site adds two steps of its own when something was put back
(`state.erase_again`): the same addresses are deleted again from the old tables' rows, which are kept until
1 February 2027, and a statement that was ended again is taken out of the pages, in case anything wrote it into them
meanwhile. `landlords nightly` prints one more line, about the record, between its two. Not recorded, and said so in
docs/OPERATIONS.md, "Restoring a backup": what is deleted by its age (the words of a search that found nothing after
90 days, an old address), which the next `landlords nightly` deletes again, so the restore commands now run it before
the site is started; a page hidden, not erased, after the backup; and the loss of the server with its data folder,
where the charity's complaints and requests log is the record. The site has no briefings.

**Measurement.** `scripts/measure-check.mjs` is the family's browser test, copied from the charity's
`family/tools/`; `scripts/measure-ci.sh` runs it (CI's "measurement" job) against the privacy page and the corrections
page of a test build with the switch on: no request to a Google host before "Accept", the two buttons the same,
"Reject" stores only the choice, withdrawing deletes the `_gcl_` cookies. The test build is the family kit's files
and the pages that need none of the publishers' files, written by the build's own functions; the draft notice in
`[privacy_measurement]` is finished in a temporary copy of `config/`, never in the repository. All 19 checks passed
on both pages with no change to the site. Tests: `tests/test_security.py`, `tests/test_erased.py`,
`tests/test_statements.py`, `tests/test_privacy.py`, `tests/test_measure.py`.

## 34. The operations mailbox's address, and how long a closed report is kept (the owner, 6 December 2026)

After the privacy plan's report, the owner asked for two things, as on Where MPs Stand (its decision 72).

**The address.** The charity's operations Gmail address is no longer in this repository, which is public. It was in
three places. `[publish] notify_to` in `config/settings.toml` named it as who gets the weekly email: the setting is
now empty, which means the owner. A letter with nobody named is addressed "To: owner" (`src/landlords/notify.py`),
and the server's shared `mail.sh`, in Where MPs Stand's checkout, sends that to the alerts address in the server's
own mail settings, which is the same mailbox. So the weekly approval email goes where it went, and no setting on the
server changes; but Where MPs Stand's update must be on the server first, since only its new `mail.sh` understands
"To: owner". Until then the letter waits in the outbox and the weekly unit's failure is alerted. An address in the
setting or in `LANDLORDS_NOTIFY_TO` still sends the email there instead; by SMTP, the developer's way, with nobody
named it goes to the account that sends it. docs/OPERATIONS.md now says "the charity's operations mailbox", and the
record of the letter to the Housing Ombudsman gives the address as "[the charity's email address]"
(`outreach/README.md` says why). The address is in the server's `/etc/wheretheystand/mail.env` and in the charity's
own operations notes. A test holds that no tracked file has a Gmail address. The address is still in this
repository's history.

**Closed reports.** A report's contact address has always gone when the report is closed, but what the reader wrote
stayed with no limit. `landlords nightly` now blanks, six years after a report is closed, what was written, the
owner's private note and the page it was about (`src/landlords/old_reports.py`, the same module on each site on the
server). The day, the kind and any public note stay, since the corrections log is made of them. Six years is how
long the charity keeps its complaints log, and the time in which most claims can be brought. The step runs after the
night's other deletions and before the day's erasures are noted, and `landlords nightly` prints one more line for
it: "Reports: 0 closed more than 6 years ago had what was written in them deleted." Both privacy notices say so
under "Reports of mistakes" ("What you wrote is deleted six years after the report is closed."), with the sentence
before it reworded so the two agree, and "Backups" says that what was written in a report can also remain in a
backup for up to two months. Both are dated 6 December 2026. Like everything deleted by its age, this is not in the
record of erasures: after a restore, the next `landlords nightly` deletes it again (33). Tests:
`tests/test_old_reports.py`, `tests/test_mail.py`, `tests/test_approve.py`, `tests/test_parity.py`.

## 35. The privacy notice's shared blocks come from the family kit (kit 2.9.0; 6 December 2026)

The charity's privacy plan of December 2026, Part C, item 10. The six sites' privacy notices share six blocks of
wording: "Data controller", the paragraph about Cloudflare, "Outside the UK", "Your rights", "Complaints" and, in the
version of a notice used while measurement is on, "Measuring visits for Google's advertising grant". Each site held
its own copy. They are now worded once, in the family kit (kit 2.9.0, the charity's `family/kit/privacy.mjs`), and
each site takes them from the kit, so a change is made once. What differs
from site to site is a value in the charity's `family/projects.json`, not a wording: here the site's name, domain
and address, that Cloudflare carries visits to a server, that the site has no briefings, the sentence about finding
what we hold, and what measurement tells Google about. Two choices are the owner's, of 6 December 2026: every notice
gives one contact address, and every site has the same paragraph about Cloudflare.

**Where the blocks are.** The kit's sync script, with `--privacy config/privacy`, writes them for this site into
`config/privacy/`: `privacy.json` (which the build reads), the same blocks as HTML, a `measurement/` folder with the
six for when measurement is on, and a `VERSION` file with a hash of the rest. The folder is beside the wording, in
`config/`, because that is where the pages' sentences live and because nothing in `config/` is ever served: the
build writes into the pages' folder only what it draws, and copies named files of `src/landlords/family/` and
nothing of this folder; and the server serves no file from `config/`. That matters because the version for when
measurement is on is a draft until the charity is registered and says "charity number NNNNNNN". The folder is never
edited here (docs/OPERATIONS.md, "Scoring and the pages"), and CI's `kit` job names 2.9.0.

**How the notices take them.** In `[privacy]` and `[privacy_measurement]` in `config/wording.toml`, each shared
section is now a marker that names the kit's block, `{ kit = "controller" }`, in the place the section had; the
paragraph about Cloudflare is `{ kit = "cloudflare" }` as the first paragraph of the site's own "Visits, hosting and
email". The build puts the kit's heading and paragraphs there as it writes the page (`privacy_sections` in
`src/landlords/site_pages.py`), with the markup the page always had; nothing is fetched in the reader's browser. It
stops if a notice leaves a block out, names one twice or names one the kit doesn't have. The site's own sections
(cookies, searches, reports, statements, backups, hosting and email, the legal basis) are unchanged and in the same
order. The charity number for the measurement version is now the kit's to fill: the build still refuses that notice
while it says `NNNNNNN` or its date line says "(draft" (docs/DEPLOY.md, "Measurement").

**What changed for readers.** The published pages are generated, so readers see this with the owner's next approved
build, not before. In the notice shown today, one thing:

- "Visits, hosting and email" opens with the kit's paragraph: "Cloudflare carries visits to wherelandlordsstand.com
  to the server, as our processor, to shield the site from floods of automated requests. It sees each request as it
  passes, including your IP address, possibly outside the UK, under Cloudflare's privacy policy." (a link), then the
  two sentences it always had about analytics and the security cookie. It used to open "Visits pass through
  Cloudflare, which protects the site. Cloudflare sees each request as it passes, including your IP address." "We do
  not keep logs of visits." is the site's own sentence and still true: it stays, as a short paragraph straight after.

"Data controller" (which already opened "Where Landlords Stand is a Where They Stand project." and ended with the
one address), "Outside the UK", "Your rights" and "Complaints" come out word for word as they were. The draft for
when measurement is on changes in the same way, and in four more:

- "Data controller" opens "Where Landlords Stand is a Where They Stand project.", as the other version does.
- "Outside the UK" gains "If you accept measurement, what the Google tag sends goes to Google LLC in the United
  States, under the same certification."
- In the section on measurement, "Google receives this information" is now "Google LLC, in the United States,
  receives this information".
- The same section's paragraph on changing your mind ends "Withdrawing your consent does not affect measurement made
  before you withdrew it."

Both notices were already dated 6 December 2026 (34), which is the day of this change too; the draft keeps its
"(draft, for when measurement is turned on)". Tests: `tests/test_site.py` (the folder is the kit's, the same kit as
`src/landlords/family/`, and unedited), `tests/test_privacy.py` (each notice as built holds each block once, in the
kit's own markup, and the wording file has no copy; the build's refusals; nothing of the folder is in what the build
copies, and the site answers none of its addresses), `tests/test_data.py` (the real pages hold no `privacy.json`,
no file of the folder and no "NNNNNNN", with measurement off or on), `tests/test_measure.py` and
`scripts/measure-ci.sh` (the draft is finished in a copy, in both places it now has placeholders).

## 36. Postcodes in missed searches, touch targets and the fixes from the UX audit of 6 December 2026

The owner had the six live sites inspected on 6 December 2026, and the charity's plan of that day
(`plans/2026-12-06-audit-plan.md` in wheretheystand-charity) kept the findings that held up. This site's:

**Postcodes and addresses are never sent or kept (WLS-01; the owner, 6 December 2026, the plan's question 2).** A
search that finds nothing is still sent automatically, as in 25 and 32.12, but never words shaped like where someone
lives: a UK postcode, whole or anywhere in the words, or its first half alone (or with the start of the second, as it
is typed), in any case and with or without its space; a house number and a street ("12 High Street", "3a The
Avenue"); a flat or unit number. search.js doesn't send them (`personal`), and the server refuses them if they come
(`state.looks_like_an_address`, run on the whole of the words before they are cut to 80 characters), answering
`"noted": false`, so "We've noted the name" never shows for them. The two hold the same rules on the same normalised
words, and a test runs both on the same list. A postcode is answered, in place of "We couldn't find that name", with
"That looks like a postcode, so we haven't kept it. …", linking the hub's postcode finder
(https://wheretheystand.uk/find, which lists the landlords in a postcode's council area) and the list of council
areas (`[search] postcode`). Searches already kept with such words are deleted when the site starts and by
`landlords nightly` (in its count `searches_deleted`); a second run finds nothing, and the nightly also catches any a
restore puts back. The privacy notices' "Searches" says "Anything that looks like a postcode, or a house number and
street, is never sent, and we wouldn't keep it if it were." Both stay dated 6 December 2026, already that day's (34).
One registered landlord's name, J49 Ltd, has a postcode's shape: a search for it still finds it, but a miss on it is
not counted.

**Touch targets (WLS-02; the owner, 6 December 2026, the plan's question 4).** On a touch screen the search's result
links reach 44px tall (with padding inside their rows, so the list looks the same), and the A to Z letters 44px
square, closer together. A figure's source numbers ([1], [2]) are at least 24px square everywhere, with a little room
between them, and 44px on a touch screen, the extra kept out of the line. With a mouse nothing else changes.

These are the implementer's choices, from the plan, not the owner's:

- **The Decent Homes figure (WLS-03).** RP01, the only banded figure where lower is better, says so beside its band
  in the figures table: "lower middle (fewer homes below the standard is better)" (`[bands] lower_better`;
  `profile.bands_for` now passes each measure's `better`). The four band names stay (2). The plan suggested "fewer is
  better" for the complaints and anti-social behaviour counts too; that would contradict the method, which doesn't
  compare them because a high count can mean tenants find it easy to complain or report (docs/METHOD.md). Their names
  say that instead: "First-stage complaints per 1,000 homes (a high number can mean it's easy to complain)", and
  "… easy to report" for anti-social behaviour (`[bands] volume`).
- **Compare on a phone (WLS-04).** Its column headings' least width is 6.5rem, down from 8rem, and long words break,
  so two landlords fit a 390px phone without clipping a word; the table's box takes the family kit's `wts-scroll`
  (kit 2.10.0) for its shadow while there is more to see. The box is on the page's own background, so
  `--wts-scroll-bg` is left as it is.
- **Clear (WLS-05).** The message when nothing is found ends with a small edged "Clear" button that empties the box
  and puts the cursor back in it (`[search] clear`).
- **Addresses people guess.** `/methodology` goes for good to `/method/` and `/developers`, which was not found
  before, to `/data/`, each with or without its slash and keeping its query (`MOVED` in `src/landlords/api.py`).

Nothing here adds a `style` attribute or a `<style>` element, so the strict policy of 33 still holds. Tests:
`tests/test_site.py` (the search page: postcodes and addresses not sent, the postcode line, Clear, search.js and the
server agreeing; the figures table's words), `tests/test_privacy.py` (refused by the server, deleted at start and
each night, the notices' words), `tests/test_api.py` (the two new addresses).

## 37. Groups, safety checks, the data page's reuse line and legal letters (the overnight audit of 7 December 2026)

On the night of 6 December 2026 the owner had the live sites audited again, and the charity's plan of 7 December
(`plans/2026-12-07-overnight-audit-plan.md` in wheretheystand-charity, Batch 1, items 10 and 11) kept the findings
that held up. The owner's answers there: keep `ombudsman.csv` (9), but the data page's reuse line no longer covers it
(the owner, 7 Dec 2026, question 3); legal letters go to the founder until trustees are appointed, with no personal
name and no postal address (the owner, 7 Dec 2026, question 4). Everything else here is the implementer's, following
the plan:

- **The data page.** Its first line under "Using this data" names the five files it covers, and says the Ombudsman's
  figures in `ombudsman.csv` are different; the Ombudsman's line says its terms are still being confirmed, so the
  first line doesn't cover that file yet (`[downloads] attribution`).
- **Legal letters.** "If you're named" says: "Until trustees are appointed, letters claiming legal liability, such as
  defamation, go to the founder at admin@wheretheystand.uk; once they are appointed, to the trustees." The log of
  decisions is reviewed by the trustees "once trustees are appointed" (`config/pages.toml`, as the charity's
  impartiality policy now says).
- **Safety checks.** When not every check is done, every check that applies is listed with its published share,
  100.0% too, as 5 always said: the page listed only those under 100%, so Birmingham's water checks (10,506 of
  10,506 homes) were missing.
- **Area pages and the count of homes.** Under each area's table: a landlord's own page gives the number of homes it
  counted for its tenant survey, which can differ a little from the regulator's stock figures used here (Birmingham
  City Council: 56,961 against 57,243).
- **Groups with companies that have pages of their own.** A company with a page of its own keeps its own homes by area
  (the `owners` table), and is left out of its group's tenant survey when it publishes its own; the group's page
  didn't say so, and said its homes by area "added up the figures for each company in the group". Now
  (`profile.group_for`): the group's page lists "Companies in this group with their own pages"; says, after the
  number of homes and under the bands, "This leaves out [company], which publishes its own tenant survey"; says its
  homes by area leave those companies out; says where the Ombudsman published figures for one of them separately; and
  shows, under "Earlier Ombudsman figures", their earlier rows by the name in each report, linked to their pages
  (Bromford Flagship LiveWest: Bromford Housing Association 86, Flagship Housing Group 35, LiveWest Homes 59 for
  2024/25). Each company's page says "Part of [group]." with a link, and, where its group's page has the Ombudsman's
  figures for the latest year and it has none, "The Housing Ombudsman did not publish figures under [its] own name for
  2025/26. It published figures for its group, [group].", in place of the line that it publishes figures only for
  landlords with 5 or more findings, which suggested the company had fewer. Groups affected today: Bromford Flagship
  LiveWest, Places for People Group, Hyde Housing Association, Lifestone Homes and Abri Group. `landlords check`
  already flags the Bromford Flagship LiveWest group's homes.
- **Earlier names** also come from the regulator's judgements where it records a name change ("Bromford Flagship
  Limited became Bromford Flagship LiveWest Limited 2 February 2026"), when the new name is the landlord's own
  (`profile.earlier_names`); before, only names marked "former" in `data_static/aliases.csv` were listed. Two
  landlords gain one today, Bromford Flagship LiveWest and Connexus Homes (Connexus Housing Limited); the seven other
  changes the judgements record were already listed.
- **Corrections.** The eight pages whose words about a named landlord were wrong (the four groups' homes by area and
  survey, the four companies' Ombudsman line) each have a row dated 7 December 2026 in `data_static/corrections.csv`.

The audit's other points on these pages were dropped by the plan: there were no consumer grades for Bromford,
Flagship and LiveWest before their merger to show (consumer grading began in April 2024), and the dash in area tables
has one meaning in each column, which the legend explains. Tests: `tests/test_site.py`.

## 38. The regulator's other grades, survey sizes, sorting areas, short meanings, rights, compare and the data page (the overnight audit of 7 December 2026)

Batch 4 of the charity's plan of 7 December 2026 (`plans/2026-12-07-overnight-audit-plan.md` in
wheretheystand-charity). The owner's answers there: show the governance and viability grades beside the consumer
grade (the owner, 7 Dec 2026, question 21); show the published number of responses and margin of error only, none
of our own (question 22); sort area pages by name and by homes only, as 2 allows (question 23). How they were carried
out, and the rest, are the implementer's, following the plan:

- **The regulator's grades.** The card's heading is "The regulator's grade for how it treats tenants". Under the
  consumer grade, for housing associations and for-profit landlords, "The regulator also grades how well it is run
  and its money:" with governance (G1 to G4) and viability (V1 to V4), each with its date, the landlord's own or, as
  for the consumer grade, its nearest registered parent's ("given to its group, …"), from the current judgements
  (`profile.grade_for`, `others`). A council's card says "Councils get only this grade from the regulator. It doesn't
  grade how councils are run or their money." Both are in `regulatory-judgements.csv` already.
- **Survey size.** Under the bands: "2,401 tenants answered Clarion Housing Group's 2025/26 survey. Clarion Housing
  Group gives its margin of error as 2 percentage points: the real figures could be that much higher or lower."
  ("… which asked every tenant" for a census), for the homes its bands are worked out on, from the regulator's TSM
  file as published (`profile.survey_size`; a margin of error is written to two decimal places at most). A new
  download, `tenant-surveys.csv`, has every survey's tenants, responses, margin of error, census or sample and main
  method, with each row's source and licence (Open Government Licence), and is hidden with a landlord like the others.
- **Sorting an area's tables.** "Sort by: Most homes here first (as built) / Name, A to Z" above an area's tables,
  re-sorting both, with `aria-sort` on the column (`sort.js`). Under 28.3: it is in the page with the `hidden`
  attribute and only the script shows it, so without JavaScript the table is as before; it is the area page's only
  script, from the site, so the content security policy is unchanged. Never by grade or satisfaction (2).
- **Short meanings.** `<details>` on a landlord's page, each opened from its question, where the page uses the word:
  the housing register (under the line about offers), the Housing Ombudsman and a severe failing (severe
  maladministration) in the Ombudsman's part, and the Decent Homes Standard and first- and second-stage complaints
  under the figures table (`[define]`). The words are the implementer's, from the publishers' definitions, and wait
  for the adviser's sign-off with the rest of the wording (docs/BETA.md).
- **Rights.** Under the line about turning down an offer, "Your rights if you're offered a home" links to
  `/rights/#offers`; every heading on the rights page has an id (`id` in `config/rights.toml`: offers, hazards,
  complaints, standards, information). The plan dropped the audit's "21-day review" warning on every landlord: the
  review applies only to offers made to homeless applicants, which the rights page explains.
- **Compare.** Enter in the box adds the best match; `?l=a&l=b` and `?l=a,b` both load (up to three, without
  repeats); the table has a caption for screen readers.
- **The data page.** "What each column holds": a table for each file of its columns, what each holds and its unit
  (`[downloads.columns]`; a test checks every column of every file has its words). Whole numbers are written as whole
  numbers ("210", not "210.0"), and other numbers without the noise of binary fractions ("53209.93", not
  "53209.93000000001"); no figure changes. `landlords.csv` has a `gss` column with a council's area code.

Touch: the rights link is 44px tall on a touch screen, the meanings' lines 46px everywhere. Checked in Playwright at
1440 × 900, 390 × 844 and with touch emulated, and with axe (no serious problems on 18 pages). Tests:
`tests/test_site.py`, `tests/test_hiding.py`, `tests/test_data.py`.

## 39. Family kit 2.11.0 and wts-core 0.4.1 (7 December 2026)

Batch 3 of the charity's plan of 7 December 2026: the family kit 2.11.0, synced here (`src/landlords/family`,
`config/privacy`) and named in CI's `kit` job. It makes the footer's links 44px tall on a touch screen at last, and
adds the family's print rules. This site needs no print rules of its own beyond the kit's (the plan); it marks what the
kit's rules need marking: the filters and an area's choice of order, and compare's box, `wts-noprint`; a link whose
words are its address, `wts-print-bare`. Every page that already loads a script loads the kit's `print.js` too, which
opens closed `<details>` for printing where CSS can't; a landlord's page still loads none, and its "Show N more
areas" prints open by the kit's CSS in the browsers that support it (checked: a printed PDF of Clarion Housing
Group's page and of Birmingham's area page).

The shared package is wts-core 0.4.1 (the pinned wheel in `pyproject.toml`, `uv.lock`, and every shared workflow and
action in CI at `@v0.4.1`). Its change, to the briefing checks' sentence splitting, touches nothing this site uses:
the site has no briefings (6). The implementer's, following the plan.

## 40. The research plan of 8 December 2026: what the site says about named landlords, and Batch 1

The charity's plan of 8 December 2026 (`plans/2026-12-08-research-plan.md` in wheretheystand-charity), Batch 0's
landlords section (R1 to R3) and Batch 1's (L1 to L10). The owner's answers there: the site widens its audience to
current tenants and shared owners, as well as people deciding whether to bid, and no page says that some readers are in
a dispute with their landlord (the owner, 8 Dec 2026, answer 1); misspelt names get "Did you mean …?" suggestions (the
owner, 8 Dec 2026, answer 9). Everything else is the implementer's, following the plan.

**Grade dates as a month and year (R1).** The regulator's table of 25 November 2026 has 34 grade dates on the 1st of
a month that stand for the month, and three that don't fit the judgements (docs/DATA.md, "Regulatory judgements and
gradings"). A landlord's page and compare now give every grade date as a month and year ("It
gave Midland Heart grade C1 in March 2026"), as the judgements do; search results' descriptions already did. The
downloads keep the date as published. `landlords check` has a new warning, "grade dates fit each landlord's
judgements" (`checks.check_grade_dates`): a grade dated after the judgement that gives it; a consumer grade dated before
consumer grading began (1 April 2024); a grade dated before April 2024 that no archived judgement of the landlord was
published on; and a grade carried forward ("Based on previous assessment") whose date differs from the date the same
grade had in an earlier copy of the table kept in `data/raw/`. Today it warns on Mosscare St Vincent's. The year slips
(Midland Heart, Southern Housing) show only in the judgements' text, which the site doesn't read; the check will catch
such a slip from the next table on, against the copies the server keeps. The publisher's figure is never changed (7). A
letter to the regulator about the dates, for the owner to send: `outreach/2026-12/rsh-grade-dates.txt`. One row in
the corrections log, dated 8 December 2026.

**"Satisfied with the overall service" (R3).** The band for overall satisfaction says "{value} of tenants were
satisfied with the overall service", as the survey asks (TP01), not "happy with the service" (`[bands] headline`).

**Merged landlords are never called small (R2).** Optivo (4851), Southern Housing Group Limited (L4628), One Housing
Group Limited (LH0171) and Longhurst Group Limited (L4277) are still active on the register, as shells the stock
return calls Small, so a search for them said they had fewer than 1,000 homes. The flag is set in
`site_pages.names_json`. Now:

- Three former names, each with its primary source in its `source` column: Optivo and Southern Housing Group Limited
  for Southern Housing (the archived judgements: "Southern Housing Group Limited and Optivo amalgamated to form Southern
  Housing 16 December 2022"), and Longhurst Group Limited for Amplius Living (the regulator's withdrawn judgement page
  on GOV.UK: "Longhurst Group Limited merged with Grand Union Housing Group Limited to form Amplius Living 16 December
  2024"). Southern Housing's and Amplius Living's pages list them as earlier names.
- A company the group structure doesn't link to a landlord with a page, but whose merger into one, or joining one, the
  regulator records in its judgements, is "now part of" that landlord (`judgement_successors`; `[search] now`: "… is
  now part of …, the regulator says."). Names are matched only as exactly one landlord's registered name. Today that
  links One Housing Group to The Riverside Group ("became a subsidiary of The Riverside Group Limited on 1 December
  2021"), Optivo and Southern Housing Group to Southern Housing, Howard Cottage and Welwyn Garden City Housing
  Association to First Garden Cities Homes, and Rosewood Housing to Places for People Group.
- A company whose name is also a name of a landlord with a page is never said to be small: the reader typed that
  landlord's name.

Checked as the plan asked: Longhurst Group is covered above. Chorus Homes Group and Chorus Homes (formerly Luminus) were
Places for People's subsidiaries until at least November 2022 (the archived judgements), but neither the group
structure nor any judgement links them to a landlord with a page now, and the stock return calls both Small, so search
still says they have fewer than 1,000 homes, which is the regulator's own figure. One row in the corrections log,
dated 8 December 2026.

**A wider audience (L1; the owner, 8 Dec 2026, answer 1).** The home page's lede: "Look up your landlord, or one named on
a home you could bid for, and see what the Regulator of Social Housing and the Housing Ombudsman have published about
it." The About page's opening speaks to tenants and shared owners checking their own landlord as well as people who
could bid; its "what matters most when you're deciding" lost "when you're deciding"; the rights page's introduction
says it is for people who rent from a social landlord, shared owners and people looking for a home. Nothing says "dispute" or "complaint against your landlord" (a test
checks the About page). The card's heading, "Before you bid", and the line about offers stay: they are what someone
bidding needs, and do a current tenant no harm.

**How the survey was done, always (L3).** Every page that compares a landlord now says how it asked most of its
tenants, also when most similar landlords asked the same way ("… asked tenants mostly by telephone, like most similar
landlords."), followed by one sentence on why it matters: "How tenants are asked can change the results. In the
regulator's 2025/26 figures, tenants asked by post gave higher scores than tenants asked online." The claim was
checked against the regulator's TSM 2025/26 Headline Report: Table 2 gives average satisfaction (TP01, rented homes)
of 84.5% by post and 64.5% online, and paragraph 73 says the differences may reflect which tenants answer each way as
well as the service; the sentence says only what the table shows. The Methodology page says the same. Before, a note
appeared only where a landlord's method differed from its group's (97 of 351 pages).

**Complaint Handling Failure Orders (L5).** The Ombudsman's Table 1 count of Complaint Handling Failure Orders, loaded
and in `ombudsman.csv` since November, is now on the page: after each year's report, "It issued 4 Complaint Handling
Failure Orders." (or "1 … Order", or "no …"), and as a column of the earlier figures, under the Ombudsman's own name for
them. A short meaning opens from "What is a Complaint Handling Failure Order?", quoting the Ombudsman's definition
from its tables' "Definitions" sheet word for word. The count is the Ombudsman's; nothing is added up (10).

**Shared owners (L2).** Shared owners' results (the regulator's low-cost home ownership, LCHO, table), loaded and in
`tenant-satisfaction-measures.csv` but left off the pages, now have a section of their own after the figures for
rented homes: "Shared owners, 2025/26", with how many answered and the landlord's margin of error, then each published
figure (TP01 and TP05 to TP12; the complaints counts and times where published), and "Shared owners aren't asked
about repairs." They are never banded, as `config/scoring.toml` always said (`profile.shared_owners`). 60 landlords
have the section. The five landlords whose 2025/26 results are for shared owners only (the plan counted three, from
2024/25: Heylo Housing, ReSI Homes, M&G Affordable Living, Sparrow Shared Ownership and Legal & General Affordable
Homes) say so in the card, in place of "There are no tenant survey results", and their section is worded for them.

**Titles and descriptions (L7).** A landlord's title is "[name]: repairs, complaints and the regulator's grade |
Where Landlords Stand", in the words people search with; still never "reviews" (19, 28; a test checks). The figures
keep the publishers' names. The description keeps its build (merger, grade, survey, Ombudsman) and adds "Shared owners:
12.5% satisfied with complaints handling." last, where it still fits in 160 characters, which today it does on no page,
as the other four fill them; a landlord with only shared owners gives "Shared owners' survey 2025/26: 40.2%
satisfied." in place of the survey sentence (5 pages).

**The regional median, as context (L4).** Under the overall satisfaction band: "For context, the regulator's middle
figure for overall satisfaction, among landlords with most of their homes in the South, was 74.4% in 2025/26. This is
not a rank.", with the headline report as its source. It is the regulator's own figure (TSM 2025/26 Headline Report,
Figure 6), not one worked out here, so nothing is added to the method; the landlord's region is the TSM file's
"Predominant region", put in the report's groups as the regulator's own 2024/25 file grouped the same landlords
(`[regional_median]` in `config/scoring.toml`; docs/DATA.md, "TSM 2025/26"). It is shown for rented homes only (the
figure is for rented homes), in the year it is for, and not for the 31 landlords the file calls "Mixed", whose group in
the report the file doesn't give: 321 pages have it. No band, no order, nothing compared with it (2).

**What an area's figures cover (L9).** An area's page lists each landlord's grade and satisfaction, which are for all
its homes, while the homes column is for the area alone; a reader in Manchester could take One Manchester's figures as
Manchester's, and see 11,566 homes here against 11,328 on its own page. The page now says so above the table: "Each
landlord's grade, satisfaction and complaints figures are for all its homes, not just those in {area}." A new column,
"Share of its homes", gives the homes here as a whole percentage of the rented homes the same stock figures give it in
all of England ("under 1%" below a half; worked out here, and the note under the table says so). Where a landlord's own
page gives fewer homes for England than the table gives for the area, a line under the table says they are two
different counts, the survey count and the regulator's stock figures (16 area pages). Implementer's choice: the share
uses the stock figures on both sides, so it never goes over 100%; council totals (marked *) are left out of the note.

**Topics in the search box (L6).** A search for a topic rather than a name ("repairs", "damp", "mould",
"complaints", "service charge", "shared ownership", "rent increase" and a few forms of each) gets a short note: where
the topic is on a landlord's page, the sections of Your rights on it (linked by their ids, with the rights page's own
headings), and "To see a landlord's figures, type its name in the box", with the Clear button. The words are a fixed
list (`[[search_topics.topic]]` in `config/wording.toml`), matched only whole, as `norm()` leaves them; names still
match as before, listed under the note. Implementer's choices: where the site has no figures on a topic (damp and
mould, service charges, rents) the note says so first; a topic is not sent as a missed search, since it is not a
name.

**Search that finds what people type (L8).** `search.js` no longer matches in the middle of a word (Cornerstone for
"one"), and a word of one or two letters matches only a whole word (so "pa" is not the start of "Paragon"); 1,452
searches for the start of every landlord's name rank no landlord lower than before. A trailing "s" is accepted
("Peabodys", "Peabody's"). Where a company in a group matches better than any landlord with a page and links to
another landlord's page, it is listed first ("One Housing": One Housing Group, now part of Riverside, before One Vision
Housing). When nothing with a page matches, search tries again without "housing", "homes", "trust" and "council", and
lists what that finds under "No landlord has exactly that name. These names are similar, but may not be the one you
want:", never as a match ("Lewisham Homes" lists Lewisham Council). A landlord's earlier names (decision 37) are now
search keys, and each name is also a key with "Housing Association" as "Housing" ("Hyde Housing", which `normalise()`
turned into "hyde housing" against the name's "hyde"). Aliases added, each with its primary source in `source`: MTVH
(Metropolitan Housing Trust, a new row beside the Ombudsman's "MTV"), SNG, PA Housing, PCH (each as the regulator's
judgement names it), Barnet Homes (managing body for Barnet Council: the regulator's judgement of 29 October 2025) and
Yarlington Housing Group (former, Abri: Abri's own notice of 30 June 2021). Still leads, with no primary source found
in this round: Family Mosaic, Circle, WCHG, MSV, AmicusHorizon, Viridian, Guinness Trust, Lewisham Homes, Homes for
Haringey. Chelmer Housing Partnership was already a name of Delta Housing. No bare "pa" or "YHG". The real
missed-search log is on the server, so it is for the owner's weekly email, not this round.

**"Did you mean …?" (L10; the owner, 8 Dec 2026, answer 9).** When nothing with a page matches, a landlord with a page
whose name, or its first words, is one letter from what was typed (two for eight letters or more; five letters at the
least, so no initials are guessed) is offered as "Did you mean Sanctuary Housing Association?", a link, never as a
match. Only landlords with a page are suggested, so a suggestion never says "fewer than 1,000 homes" about a name the
reader didn't type. A search answered only by a suggestion or similar names is still sent as a missed search, so the
owner can add the name.

## 41. First-tier Tribunal decisions on landlords' pages (the research plan of 8 December 2026, Batch 2, L11)

The charity's plan of 8 December 2026 (`plans/2026-12-08-research-plan.md` in wheretheystand-charity, Batch 2, item
L11): the First-tier Tribunal (Property Chamber)'s residential property decisions on GOV.UK, fetched politely, their
parties read with no AI (6), linked to a landlord only by a hand-checked alias or the regulator's registered name, and
shown with their dates, kinds and a link to each, with no outcome in our words. Everything below is the implementer's,
following the plan.

**The source and its licence.** GOV.UK's finder "Residential property tribunal decisions"
(https://www.gov.uk/residential-property-tribunal-decisions), published by HM Courts & Tribunals Service and the
First-tier Tribunal (Property Chamber): 19,348 decisions on 8 December 2026. GOV.UK states "All content is available
under the Open Government Licence v3.0, except where otherwise stated"; the decisions state Crown copyright and no
other terms (the finder, a decision's page and its PDF, checked 8 December 2026). The licence is recorded in
`config/sources.toml` and on each page's list of sources. Nothing comes from The National Archives' Find Case Law,
whose Open Justice Licence asks for a licence for computational analysis.

**Reading the decisions, with no PDF library.** GOV.UK's Content API gives each decision's text as GOV.UK read it from
the PDF for its own search (`hidden_indexable_content`), with the tribunal's category, sub-category and date of
decision, in the one request each decision needs anyway. So no PDF is downloaded and no dependency is added; the text
was checked against the PDFs by hand for the spot checks below. A decision without the text is counted and never
matched (5 of the 2,000 in the test run). The parties are read from the decision's opening, from the lines
labelled Applicant, Respondent, Landlord, Tenant, Lessee and the like (`tribunal.parties`); a layout the reader
doesn't know gives no names, never a guess.

**Matching, never by likeness.** A party's name is looked up with `register.Resolver`, as the Ombudsman's names are:
a hand-checked alias in `aliases.csv` or a registered name, exactly or as `register.normalise` leaves it. Where a
line names a party with a note ("(Flat 29)", "(freeholder)") the name is also tried without it, and where one line
names several companies ("X Limited and Y Limited"), each. A company with no page of its own goes on its group's
page (the `owners` table), with "Name in the decision" saying which company it was. A council named in a category
where it acts as the local housing authority (Housing Act 2004 and Housing and Planning Act 2016, park homes,
regulatory, Tenant Fees Act and ground rent penalty cases, and any case whose reference has the type H… or PH…,
which also catches one GOV.UK filed under another category: Salford's MAN/00BR/HNA/2025/0672, an appeal against its
financial penalty, is filed under service charges) is not matched: those decisions are about it as a regulator, not
a landlord.

**Names for the owner.** A party's name that looks like a social landlord's (an organisation's name with "housing",
"homes", "council", "trust" and the like, and not a residents' or management company's) but matches no landlord goes
to `data/staging/tribunal-unmatched.csv`, most frequent first: `landlords tribunal unmatched` lists it, and the weekly
email gives the first five, as it does missed searches. The owner adds a name to `aliases.csv` after checking it,
with the decision's case reference as its source (docs/OPERATIONS.md, "Tribunal decisions").

**On the page.** A section "Tribunal decisions" after the Ombudsman's earlier figures: one plain paragraph on what the
tribunal is, then a table of the date of decision, the tribunal's own name for the kind of case ("Leasehold disputes
(management) - Service charges", "Rents - Fair rent"), the case reference linked to the decision on GOV.UK, and the
name the decision gives the landlord (on a phone, each decision is a block with its date first, as on an area's
page). The ten most recent, then "Show earlier decisions" up to 60; past 60, a link to
GOV.UK's own search for the landlord's name, so the page stays under its 100 KB. A note says a decision is listed only
when a party's name is exactly one the landlord goes by, that tenants' and leaseholders' names aren't shown, and that
a decision can be missing, and that the dates and kinds are as GOV.UK lists them (in the spot checks one date
differed from the PDF's own: GOV.UK lists Orbit's LON/00BF/F77/2026/0158 as 28 October 2026, the PDF says 28 September
2026; the publisher's figure is not changed here, 7); a council's page adds that decisions where it acted as the local housing authority are not
listed. No outcome is summarised, no count is given in a sentence, and the decisions are in no title or description
and in no comparison: they are not a measure of a landlord (2). The About page and the small print say the list is
there.

**Privacy.** The pages show the landlord and the case reference only, never a tenant's or leaseholder's name. The
store on the server (`data/raw/tribunal/decisions.jsonl`) keeps no person's name and not the text: of each decision,
its page, dates, kind, case reference, the PDF's address, and the organisations among its parties. A decision GOV.UK
withdraws or stops listing is deleted from the store at the next fetch and leaves the pages at the next build. The
privacy notice is unchanged, as the site keeps nothing about a person from the decisions.

**Fetching.** One request at a time, at least a second apart, with the site's user agent (`fetch.Client`): the list in
20 requests of 1,000 (GOV.UK's search API), then one request a decision (its Content API), newest first, at most
[tribunal] cap_per_run each run (2,000, about 35 minutes). It is part of `landlords update`; new pages are built only
when the decisions matched to landlords change. The first fill takes about ten weekly updates, or one run of
`landlords tribunal fetch --cap 20000` (about five and a half hours). `landlords fetch`, which CI runs, fetches only
the finder's page, never the decisions.

**The test run of 8 December 2026.** `landlords tribunal fetch --cap 2000`: GOV.UK listed 19,348 decisions; the 2,000
newest were fetched in about 35 minutes, none failed, 5 had no text, and the parties of 267 could not be read (a
layout the reader doesn't know). 100 decisions named a registered landlord; 93 of them are on 46 landlords' pages
(Peabody Trust 13, The Riverside Group, Clarion Housing Group and Places for People Group 7 each; mostly market and fair
rent referrals, then service charges), by exact name (73 rows), normalised name (13), normalised alias (13) and alias
(1). 48 council matches were left out as the local housing authority's. 82 unmatched names that look like a landlord's
went to the owner's list, among them "Sanctuary Housing" (6 decisions), "London Borough of Camden" and "London
Borough of Southwark", "L & Q Housing Trust", "P A Housing", "Notting Hill Genesis Housing", "Orbit Hosing
Association", "South Essex Homes" and "The Mayor and Burgesses of the London Borough of Lewisham"; none was added as an
alias in this round, as each needs a person's check. Spot checks against the PDFs, by hand (pdftotext): Hexagon
Housing Association (LON/00AZ/MNR/2026/0530, 28 August 2026), Luton Community Housing Ltd (CAM/00KA/F77/2026/0003,
30 March 2026), Orbit Housing Association (LON/00BF/F77/2026/0158; the date above), Places for People Homes Ltd
(MAN/30UH/MNR/2026/0086, 9 September 2026), Sovereign Network Group (LON/00AJ/LSC/2025/0862, 4 February 2026) and
Peabody Trust (LON/00AU/MNR/2026/0357, 29 October 2026): each name is the party the PDF names as landlord or
respondent, each reference and kind matches, and five of the six dates match. A long name carried over to a second
line is read whole ("… Owners" + "Association Limited"); a note in brackets that names no organisation, often a
council officer's name, is dropped before anything is kept.

The first aliases from the tribunal's names (the owner, 8 Dec 2026): the eight rows marked ready in
`docs/research/tribunal-aliases-2026-12.md` were added to `data_static/aliases.csv` (Sanctuary Housing, London
Borough of Camden, Places for People Living Plus, A2 Dominion Homes Limited, L & Q Housing Trust, Notting Hill
Genesis Housing, P A Housing and South Essex Homes), each with the decision and the words that tie it to its
landlord. In the test run of 2,000 decisions, matched decisions rose from 100 to 116 and unmatched names fell from
82 to 74. The five marked unsure were not added.

## 42. wts-core 0.4.2

The site takes wts-core 0.4.2 (the wheel's address in `pyproject.toml`, `uv.lock`, and the shared workflows and
actions at `@v0.4.2` in CI), as the other server sites did on 8 December 2026, so the family check no longer warns
that it is a patch behind. What 0.4.2 changed is in the briefing checks and the British-spelling pass, which this
site doesn't use; the parts it does use (the state store, replies and the rate limiter) are unchanged, and its tests
pass as before.
