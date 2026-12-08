# Design

Where Landlords Stand uses the Where They Stand family's design (family kit 2.9.0): white pages, no grey boxes
(blocks are set apart by space, a rule, or a book's spine down their edge), large type, Source Serif 4 for headings
and Source Sans 3 for everything else. Each family site has its own cloth colour, shown
as a solid band across the top of every page. This site's cloth is roof slate, `#40484D`, on the United Kingdom
shelf. The family's rules are in its style guide
(`family/GLOSSARY.md`, "Design", in the charity's private repository).

The family shares its binding (the header and its menu, the endorsement, the footer shelf, the icons and the link
card) so that someone who has seen one site recognises the next. The pages themselves are this site's own.

## Independence and neutrality

- No landlord's or the regulator's logo, colours or house style, and nothing that resembles them.
- The family's independence line is in the footer of every page: "Independent. Not affiliated with the Regulator of
  Social Housing, the Housing Ombudsman Service or any landlord." The About page and the small print have the full line.
- No colour means good or bad. A band is four slate squares, filled from the left (one for the bottom quarter,
  four for the top), never red to green, because a band is a position among similar landlords and is not a verdict.
  The regulator's grade is shown in a plain box, whatever the grade.
- Slate is a neutral grey, so the United Kingdom shelf's rule against party colours holds.

## The family kit

The kit's files are copied into `src/landlords/family/` by the kit's own sync script and never edited here
(docs/OPERATIONS.md, "Scoring and the pages"). To change them, change the kit and sync again. The same script, with
`--privacy config/privacy`, writes the kit's wording for the blocks every site's privacy notice shares (kit 2.9.0)
into `config/privacy/`, beside the site's own wording: the build reads `privacy.json` there as it writes the privacy
page, and copies nothing from the folder into the pages (docs/DECISIONS.md, 35).

- `head.html` gives every page its favicons, the web manifest (`site.webmanifest`), `theme-color` (roof slate),
  preloads for the two typefaces' main files, the kit's stylesheets and fonts, `og:site_name`, `og:locale`,
  `twitter:card` and the link-preview card for this site. Every page adds its own title, description, `og:type`,
  `og:title`, `og:description` and canonical link.
- `publisher.html` is the structured data for search engines (schema.org JSON-LD) naming the charity
  (`https://wheretheystand.uk/#org`) as the site's publisher. Every page carries it where the site's address is
  known, as for the site's own structured data (`site.json_ld`): landlords' and areas' pages a BreadcrumbList, and
  the data page a Dataset with each CSV file and its licence, its publisher read from `publisher.json`. It is a
  block of data that browsers never run and that loads nothing, so a landlord's page still loads no script.
- `print.js` (kit 2.11.0) opens every closed `<details>` before printing, for browsers that can't in CSS. Every page
  that loads a script of its own (the home page, the list of areas, an area's page and compare) loads it after its
  own, fingerprinted under `assets/` like them; a landlord's page, which loads no script, relies on the kit's CSS
  (`::details-content`), as the kit says. The kit's print rules leave off the search, the filters and an area's
  choice of order (marked `wts-noprint`), and compare's box for adding a landlord; a link whose words are its
  address is marked `wts-print-bare` (`site.rich`).
- `family.css` draws the header, the same on every site in the family since kit 2.4.0 (docs/DECISIONS.md, 21): the
  band (`wts-masthead`), the mark, the name, the menu (`wts-nav`) and, since kit 2.8.0, the phase tag
  (`wts-phase-tag`) beside the name. Since kit 2.5.0
  (docs/DECISIONS.md, 23) it also draws the page: `<body class="wts-base wts-headings wts-cloth--landlords">` sets the
  page as a column with the footer at its foot, the type scale, lists, links and the focus ring, and the cloth class
  gives the band, the links and the ring this site's slate. `wts-wrap` is the column (on the header and `<main>`),
  and the skip link, hidden text, ledes, panels, notes, buttons, fields, labels, hints and radio buttons are the
  kit's classes, as are, since kit 2.8.0, the home page's display heading (`wts-display`) and its strip of the latest
  figures (`wts-live`, beside the search box in `wts-ask-live`). The site's stylesheet adds only what is its own.
- `endorsement.html` (this site's spine and "A Where They Stand project", linking to wheretheystand.uk) sits under
  the site's name in the header.
- `phase.html` (kit 2.8.0) is the phase tag straight after the site's name: "Beta", small, linking to the report form
  on the Corrections page, whose words for a screen reader are the family's phase banner ("Beta. This site is still
  being improved. Report a problem"). The build writes its link from each page's folder, and shows it while
  `[site] stage` in `config/settings.toml` names a phase (docs/DECISIONS.md, 32).
- `shelf.html` opens the footer of every page: the Where They Stand wordmark, the charity's line, links to
  wheretheystand.uk and its Donate page, and every project's spine with its name, this site's raised.
- `footer.html` follows it: the site's links in the family's order (About, Methodology, Use it, Corrections,
  Privacy, The small print, Status, Source code) in a `<nav>` named "About this site", then the short independence
  line, and last the maker's credit, "Made by Rob Mitchell". The build writes its links from each page's folder and
  puts the licence and source notices (`[footer] notices` in `config/wording.toml`) in its slot.
- `fonts.css` and `fonts/` hold Source Serif 4 and Source Sans 3 (SIL Open Font License), served from this site, so
  no request goes to Google.
- `measure.js` and `measure-csp.json` are the family's consent banner and Google tag loader, and the hosts the
  content security policy adds for it. Both are unused while measurement is off, as it ships (docs/DECISIONS.md, 20):
  the build copies `measure.js` and the pages load it only when `[ads] measurement` is on. Its banner's styles are
  in `family.css` (`.wts-measure`).

A link to a sister site shows its spine: a council's page and each area's page link to the council on Where
Councils Stand with that site's spine beside the link.

## The mark

The site's picture mark sits beside its name in the header: a front door swung wide towards the viewer, its panels,
letterbox and gilt knob in view, the hall lit in gilt behind it and the light falling over the step. It is drawn in
ivory (`#F3EAD6`) on a rounded roof-slate tile with a fine gilt edge (`#D9BC72`, the family's spine gilt), in the same
manner as the sister sites' marks, and must stay distinct from Where Councils Stand's town hall (docs/DECISIONS.md,
14).

- It is drawn inline (`MARK` in `src/landlords/site.py`) at 52 px, and 44 px on a phone. Its colours and size are in
  the page as well as the stylesheet, so it draws correctly if the stylesheet fails. It is hidden from screen readers
  and is not a link; the name beside it is.
- On the header band the tile takes the other of the two slates (`#5B666D` in light mode, `#40484D` in dark), so it
  stands clear of the band. In forced colours it is redrawn in the system's two colours.
- `src/landlords/static/` has the same drawing as files, offered on the "Use it" page: `mark.svg`, `mark-dark.svg`, and
  `mark-small.svg` and `mark-small-dark.svg` for 16 to 32 pixels (a heavier edge and door outline, a plain knob, no
  panels or letterbox). `tests/test_site.py` checks that the inline mark and `mark.svg` have the same shapes.
- The favicon, touch icon and link card come from the family kit, which draws them from the same door.

## Type and colour

Source Serif 4 is used for the site's name and headings, and Source Sans 3 for running text, controls, tables and
figures, with tabular numerals in numeric columns. Headings and labels are in sentence case at normal letter spacing.

Colours come from the kit's tokens (`--wts-*` in `family.css`), with a few of the site's own in
`src/landlords/static/styles.css`. Dark mode follows the system setting.

| Token | Use | Light | Dark |
|---|---|---|---|
| `--page` (kit `--wts-paper-light`) | the page | `#FFFFFF` | `#111517` |
| `--panel` (kit `--wts-paper`) | the pressed state of compare's suggestions | `#F2F4F4` | `#1A2023` |
| `--ink`, `--muted` | text, and hints and source lines | `#1C2427`, `#4F5A5E` | `#E6EAEA`, `#A9B4B7` |
| `--cloth` (kit `--wts-cloth-landlords`) | the header band, buttons, selected radio buttons | `#40484D` | `#5B666D` |
| `--link` (kit `--wts-link`, from `wts-cloth--landlords`) | links, the focus ring, filled buttons | `#40484D` | `#B3BEC5` |
| `--wts-cloth-text`, and the site's own grey | filled and empty band squares | `#40484D`, `#DDE2E3` | `#B3BEC5`, `#38434A` |

There are no shadows, no grey boxes, no double rules and no gold text. A stripe down the side of a block is the kit's
spine (`wts-panel`), in slate with gilt bands; gilt appears only in the mark, on the spines, at the foot of the header
band, at the head of the footer and in the strip of the latest figures.

## Layout

The header, the main column and the footer share the kit's column (`wts-wrap`: 72rem with its gutter, 16px on a
phone and 48px on a computer). Running text is held to the kit's reading measure, 46rem, and left-aligned; panels,
tables and lists use the whole column. Body text is the kit's 17px on a phone to 18px on a computer, and headings
the kit's scale since 2.8.0 (h1 36px to 56px, h2 26px to 36px, h3 22px; the home page's display heading 40px to
72px; a page's lede 20px to 24px).

- The header is the family kit's, on the cloth band: the mark, the name and the endorsement in white, with the menu
  (Find a landlord, Areas, Compare, Your rights) on the right, the current page's link bold with a heavy underline.
  On a phone the menu is one line under the name, all four links in view at 360px and wider; on a narrower screen
  it wraps to a second line and never runs off the edge. It needs no script. Methodology and About are in the
  footer, not the menu (docs/DECISIONS.md, 21).
- The phase tag, "Beta", sits beside the site's name while `[site] stage` is "beta" (the kit's `phase.html`; the
  strip under the band went with kit 2.8.0). The report form it leads to opens "This site is still being improved."
  (`[corrections] form_intro`; docs/DECISIONS.md, 32).
- The home page opens with its display heading and lede, then the search box with a line of links to a few
  well-known landlords to try under it ("Or try one: …"), and beside it, from 56rem (under it on a phone), the kit's
  strip of the latest figures: the newest years of the tenants' survey and the Ombudsman's figures in these pages,
  the day they were made, and a link to Status (`live_html`, from what the build read; static, with no script).
  The search's results are a plain list: landlords with a page, then companies in their groups; when nothing
  matches, "Did you mean …?" and similar names (never as matches), and for a topic such as "repairs" a short note
  with links to Your rights (docs/DECISIONS.md, 40).
  Then the panel on finding landlords by council area, with the spine down its edge. Then it lists every landlord
  from A to Z in columns, each letter in a
  narrow column of its own beside its landlords, as in an index, with a row of links to each letter above the list.
  The list of council areas is set out the same way, and has two columns even on a phone, as their names are short.
- Each of those two lists has a filter between its count and its row of letters (`filter.js`; docs/DECISIONS.md,
  28): on the home page a choice of all landlords, councils, housing associations or for-profit landlords (the kit's
  radio buttons, in a row); on the list of areas a box to type part of an area's name, which narrows the list as you
  type. A letter with nothing left loses its heading, its list and its link in the row of letters. Under the filter a
  line says how many are shown ("Showing 1 of 296 council areas."), and is a polite live region, so screen readers
  hear the count: at once for a choice, half a second after typing stops for the box (or at once on Enter, which
  never reloads the page). Apostrophes, accents and capitals are ignored, so "kings lynn" finds King's Lynn. The
  filter is in the page with the `hidden` attribute and only the script shows it, so without the script the lists
  are exactly as before.
- An area's table lists the landlords with 10 or more homes there, each with its homes here and their share of its
  homes in England (docs/DECISIONS.md, 40); those with fewer are in a second table with the
  same columns, which opens from a line under the first (a `<details>`, which needs no script). Above them, a choice
  of order, "Most homes here first" (as built) or "Name, A to Z", re-sorts both tables (`sort.js`, the page's only
  script; it is in the page with the `hidden` attribute and only the script shows it; never by grade or satisfaction,
  docs/DECISIONS.md, 2 and 38). A landlord's page
  lists its 12 council areas with most homes, and the rest open from "Show N more areas" under them. Under its name,
  beside its type, is a link to compare it with another landlord.
- A landlord's card, "Before you bid", is one panel, the kit's spine down its edge (`wts-panel`). Its parts (the grade, how it compares, complaints, safety
  checks) sit in two columns on a wide screen, filled from the top of the left column to the bottom of the right, so
  a short part never leaves a hole beside a long one; on a phone they sit one under another. Each band's squares sit
  beside the first line of its words. The line about turning down an offer is in bold at the top.
- A statement in a landlord's own words (docs/DECISIONS.md, 15) must never look like the site's own text. It sits
  inside a dashed border on the page colour, with a sans-serif heading, "Statement from [name], [date]", its words
  indented, and "In their own words. Not checked or endorsed by Where Landlords Stand." in small type. It is a note
  for screen readers (`role="note"`), named by its heading.
- Tables have a dark rule under the column headings and faint rules between rows. The first and last columns'
  words line up with the text above and below the table. On a narrow phone (under 30rem) the area tables and the
  status page's table are drawn one block per row, with each figure under its column's name, so no name or date is
  broken mid-word. The column headings stay in the table for screen readers, and ARIA
  roles keep it a table whatever the stylesheet does (`stack_table` in `site.py`). The compare table scrolls inside
  its own box, which takes the keyboard focus.
- Forms are the kit's: each field's name, then a line of help, then the field (44px tall, a 1px muted edge), held to
  the reading measure; the report form's kinds are radio buttons, each with its hint under its words; buttons are
  the kit's, filled with the link colour (light words on slate, or dark words on the light slate in dark mode).
- Notes in the running text (the response times, the line about turning down an offer) are the kit's note, under a
  rule in slate.
- The footer is the kit's: the family shelf, then the site's eight links (About, Methodology, Use it, Corrections,
  Privacy, The small print, Status, Source code), one paragraph with the independence line and the licence and
  attribution notices, and "Made by Rob Mitchell". Data, "If you're named" and the contact address are linked from
  the About page.

## Interaction and accessibility

- Focus rings are the kit's: 3px and always visible, in the link colour on the page and white on the band.
- Hover styles need a mouse; touch gets a pressed state instead. Links fade their colour over the kit's 150ms, and
  only when the reader has not asked for reduced motion.
- Footer links and the contents links are at least 24px tall, and the menu's links, buttons, fields and radio
  buttons' labels 44px. A figure's source numbers ([1]) are at least 24px square everywhere. On a touch screen
  (`pointer: coarse`) the search's results, the A to Z letters and the source numbers reach 44px too, the letters
  and source numbers in width as well (docs/DECISIONS.md, 36).
- Search announces how many landlords it found half a second after typing stops (or at once on Enter), through a
  hidden status line, so the list is not read out with every letter.
- No page scrolls sideways on a phone; only the compare table scrolls, inside its own box, which has the kit's
  `wts-scroll` shadow at an edge while there is more to see. Two landlords fit a 390px phone without scrolling.

`scripts/a11y.mjs` loads one page of each kind in Chromium, in light and dark mode at 1280px and 390px, and fails on
any serious or critical WCAG 2.2 AA problem that axe-core finds, or on a page that scrolls sideways. CI runs it on
the real pages for every pull request.

## Stylesheets and assets

The site's stylesheet is `src/landlords/static/styles.css`, beside the scripts. The kit's stylesheet, `kit.css` (its
`fonts.css`, `family.css` and `briefing.css` in one file since kit 2.7.0), loads before it. The build copies the stylesheets, scripts, fonts, icons and link card into
`assets/`, each with a fingerprint of its content in its name (`assets/styles.3f9a2c1d.css`), and the pages name
those files. A changed file gets a new address, so Cloudflare and browsers can keep anything in `assets/` for a year
and never serve a page with an old stylesheet; pages themselves are checked with the server each time. The kit's
head partial and web manifest name their files under `/family/`; the build rewrites those addresses to the
fingerprinted ones, so the copy in `src/landlords/family/` stays exactly as the kit wrote it. The favicon is also copied to the site's root.
