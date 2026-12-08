# Tribunal names to add as aliases: a proposal (8 December 2026)

This is a proposal for the owner. Nothing here is in `data_static/aliases.csv` yet. Each row needs the owner's check
before it is added (docs/DECISIONS.md, 41; docs/OPERATIONS.md, "Tribunal decisions").

**What was checked.** The 82 names in `data/staging/tribunal-unmatched.csv` come from the test run of 8 December 2026
(the 2,000 newest decisions). For every name that could be a social landlord or a council, the decision's text was
read from GOV.UK's Content API (`details.metadata.hidden_indexable_content`), as `src/landlords/tribunal.py` reads it:
41 decisions, one request at a time, at least a second apart, with the site's user agent. Each name was compared
with the regulator's register as the repository holds it (`data_static/landlords.csv`, and the group structure in
`data/staging/groups.parquet` and `owners.parquet`). Where the decision gives no address that settles it, the landlord's
own website was used as a second source, and the row's `source` says so.

**Result.** 82 names: 8 ready, 5 unsure, 69 not landlords the site covers.

## How the repository treats councils

A council is a landlord in `landlords.csv` (`type` = `council`) when it still owns council homes, and it has a page
when it has 1,000 or more of them. A tribunal decision is matched to a council like any other landlord, by alias or
registered name, except where the council took part as the local housing authority: the categories in
`[tribunal] council_as_regulator` (Housing Act 2004 and Housing and Planning Act 2016, park homes, regulatory, Tenant
Fees Act, ground rent penalties) and any case whose reference has the type H… or PH… (`load/tribunal.as_regulator`).
Those are dropped after the name is matched, so an alias for a council never puts a licensing or enforcement case on
its page. What is left is the council as a landlord: mostly service charges for leaseholders in its blocks, and
dispensation, fair rent and lease cases. An ALMO's name is added as kind `managing body` (as for Barnet Homes and
Stockport Homes).

## Ready: rows to add

Each row is exactly as it would go at the end of `data_static/aliases.csv`:

```csv
L0247,Sanctuary Housing,trading,"First-tier Tribunal decision BIR/00GL/F77/2025/0036 (landlord Sanctuary Housing, landlord's address Endeavour House, Castle Street, Worcester WR1 3ZQ); Sanctuary's own site: ""Sanctuary is a trading name of Sanctuary Housing Association"" (RSH No. L0247), Castle Street, Worcester WR1 3ZQ; checked by hand",
00AG,London Borough of Camden,published,"First-tier Tribunal decision LON/00AG/LSC/2026/0173: ""the Weddington Estate, which comprises 526 dwellings set over 8 individual blocks of which the Respondent is landlord""; checked by hand",
LH3926,Places for People Living Plus,published,"First-tier Tribunal decisions CAM/12UE/MNR/2026/0078 and CAM/12UB/MNR/2026/0095 (landlord Places for People Living Plus, the registered Places for People Living+ Limited); checked by hand",
LH0391,A2 Dominion Homes Limited,published,"First-tier Tribunal decision LON/00BG/LSC/2025/0929 (respondent A2 Dominion Homes Limited, 3 Stamp Place, London E2: ""one of two shared-ownership flats in a purpose-built block of five flats""); checked by hand",
L4517,L & Q Housing Trust,published,"First-tier Tribunal decision LON/00AZ/MNR/2026/0312 (landlord L & Q Housing Trust, landlord's address 29-35 West Ham Lane, Stratford E15 4PH, L&Q's registered office); checked by hand",
4880,Notting Hill Genesis Housing,published,"First-tier Tribunal decision LON/00AY/F77/2025/0331 (landlord Notting Hill Genesis Housing, a Rent Act fair rent in Lambeth SW2); checked by hand",
4849,P A Housing,short,"First-tier Tribunal decision LON/00AX/LDC/2026/0083 (applicant P A Housing, landlord of shared-ownership flats at 62 Leatherhead Road, Chessington KT9; its application: ""PA Housing have applied""); checked by hand",
00KF,South Essex Homes,managing body,"First-tier Tribunal decision CAM/00KF/LSC/2025/0669 (respondent, ""the Applicants' immediate landlord"", flats in Thorpe Bay, Southend-on-Sea); South Essex Homes' own site: ""the Arm's Length Management Organisation for Southend-on-Sea City Council""; checked by hand",
```

| Name in the decisions | Decisions | Registered provider (RP code) | Page it goes on | The evidence |
|---|---|---|---|---|
| Sanctuary Housing | 6: BIR/00GL/F77/2025/0036, BIR/OOCN/F77/2026/0014, BIR/OOCN/F77/2026/0005, BIR/00CN/F77/2026/0012, BIR/44UD/F77/2026/0007, LON/00BC/F77/2026/0177 (all fair rents) | Sanctuary Housing Association (L0247) | its own | 0036 gives the landlord's address as Endeavour House, Castle Street, Worcester WR1 3ZQ, the postcode and street of Sanctuary's head office ("Sanctuary House, Chamber Court, Castle Street, Worcester, WR1 3ZQ", sanctuary.co.uk). Sanctuary's site: "Sanctuary is a trading name of Sanctuary Housing Association … Registered as a provider of social housing with the Regulator of Social Housing No. L0247". The other five give the name only. Sanctuary Affordable Housing Limited (4684) is in the same group, so a decision about it would go on the same page. |
| London Borough of Camden | 3 as landlord: LON/00AG/LSC/2026/0173, LON/00AG/LSC/2026/0105, LON/LSC/00AG/2023/0102 (all service charges); 1 as housing authority: LON/00AG/HMV/2026/0005 | London Borough of Camden Council (00AG) | its own | 0173: "the Weddington Estate, which comprises 526 dwellings set over 8 individual blocks of which the Respondent is landlord". 0102: "the Respondent local authority freeholder". The HMO licence appeal (HMV) is dropped by `as_regulator`, as it should be. GOV.UK lists 0102 as LON/LSC/00AG/2023/0102; the decision itself says LON/00AG/2023/0102. |
| Places for People Living Plus | 2: CAM/12UE/MNR/2026/0078, CAM/12UB/MNR/2026/0095 (market rents) | Places for People Living+ Limited (LH3926) | Places for People Group (L4236) | The name is the registered name with "+" written as "Plus"; no other provider has a name like it. Both give the landlord's address as Touchstone CPS, Bath (its agent). In 0078 "The Tenant accepted that this was a private tenancy": these are market-rent homes, but the landlord is the registered company. |
| A2 Dominion Homes Limited | 1: LON/00BG/LSC/2025/0929 (service charges) | A2Dominion Homes Limited (LH0391) | A2Dominion Housing Group (L4240) | The registered name with a space in "A2 Dominion". The property, 3 Stamp Place, E2, is "one of two shared-ownership flats in a purpose-built block of five flats … The other three flats are social housing". |
| L & Q Housing Trust | 1: LON/00AZ/MNR/2026/0312 (market rent) | London & Quadrant Housing Trust (L4517) | its own | Landlord's address: "29-35 West Ham Lane Stratford E15 4PH", the registered office that L&Q's companies give at Companies House (L&Q New Homes Limited, L&Q Energy Limited). L4517 is the only L&Q company on the register. |
| Notting Hill Genesis Housing | 1: LON/00AY/F77/2025/0331 (fair rent) | Notting Hill Genesis (4880) | its own | The registered name with "Housing" after it. The only other Notting Hill Genesis company on the register is Notting Hill Home Ownership Limited (SL3119), and this is a Rent Act fair rent for a rented flat in Lambeth, not shared ownership. The decision gives no address for the landlord, so the name is the evidence; it is not a misspelling. |
| P A Housing | 1: LON/00AX/LDC/2026/0083 (dispensation) | Paragon Asra Housing Limited (4849) | its own | The application, quoted in the decision: "PA Housing have applied to 'dispense' with the Section 20 process". The flats were "let on 'staircasing' terms", i.e. shared ownership. "PA Housing" is already an alias of 4849 (the regulator's judgement of 25 November 2026); "P A Housing" with a space is not caught by `normalise`. |
| South Essex Homes | 1: CAM/00KF/LSC/2025/0669 (service charges) | Southend on Sea City Council (00KF), as its managing body | Southend-on-Sea City Council | The decision: the respondent "is the Applicants' immediate landlord", flats in Thorpe Bay, Southend-on-Sea (case code 00KF). South Essex Homes' own site: "As the Arm's Length Management Organisation for Southend-on-Sea City Council" and "Since 2005, South Essex Homes has managed and maintained the social housing stock of Southend-on-Sea City Council". The decision itself doesn't name the council. |

**What adding them changes**, tried on a copy of the repository with the 8 rows added: `landlords load tribunal`
matched 116 decisions instead of 100, to 60 landlords' codes instead of 54. One more was dropped as the housing
authority's (Camden's HMO appeal: 48 to 49), and 74 names were left unmatched instead of 82. No name becomes
ambiguous (`register.ambiguous_names()` is empty), `uv run pytest` passed (337 tests) and `uv run ruff check .` was
clean.

## Unsure

| Name in the decision | Decision | Likely provider | Why it is unsure |
|---|---|---|---|
| Orbit Hosing Association | LON/00BH/F77/2026/0165 (fair rent, Salway House, 25 Thornhill Road, London E10) | Orbit Housing Association Limited (L4060), on Orbit Group's page | An obvious misspelling, but the decision has nothing else that identifies the landlord: no address, no other name. By the rule for misspellings, it isn't enough. If the owner can confirm that Salway House is Orbit's, the row would be `L4060,Orbit Hosing Association,published,"First-tier Tribunal decision LON/00BH/F77/2026/0165 (landlord Orbit Hosing Association [sic], Salway House, Thornhill Road, London E10); checked by hand",`. Note that an alias is also a search key, so the misspelling would become one. |
| Edward Henry Housing Co-Operative Ltd | LON/00AY/F77/2025/0162 and LON/00AY/F77/2025/0168 (fair rents) | Edward Henry House Co-operative Limited (C2745) | The name differs by a word ("Housing" for "House"). GOV.UK's title for 0162 is "Flat 3 Edward Henry House, Cornwall Road, SE1 8YF", which fits; but the text GOV.UK holds for 0162 is 0168's notice ("File Ref No. LON/00AY/F77/2025/0168 … Flat 4, Henry House, Coin Street"), so only one decision's text was read, and it says "Henry House, Coin Street". C2745 is small, in no group and has no page, so adding the row would show nothing on the site today. |
| The Mayor and Burgesses of the London Borough of Lewisham | LON/00AZ/OLR/2026/0431 | London Borough of Lewisham (00AZ) | The name is certainly the council's (its corporate name). But in this decision the council is a leaseholder buying the freehold of a house whose freeholder can't be found (sections 26 and 27 of the 1993 Act; "a missing freeholder of 55 Vicars Hill"). It is not acting as the housing authority, so the code would list it on Lewisham's page, but no tenant of the council is involved. Whether such a case belongs on the page is the owner's choice. If yes: `00AZ,The Mayor and Burgesses of the London Borough of Lewisham,published,"First-tier Tribunal decision LON/00AZ/OLR/2026/0431 (applicant; the council's corporate name); checked by hand",`. |
| JIGSAW HOME LTD | MAN/30UE/HIN/2026/0008 (appeal against Chorley Council's improvement notice, 9 Victoria Street, Wheelton, Chorley) | Jigsaw Homes Group (LH4345), probably through Jigsaw Homes North (LH0131) | The decision says "the Appellant is a large and experienced social landlord", so it is almost certainly Jigsaw. But no registered company is called "Jigsaw Home Ltd", and the decision doesn't say which Jigsaw company owns the house (Adactus Housing Group Limited, already a former name of LH4345, had homes around Chorley, so Jigsaw Homes North is the likeliest; this is not in the decision). A row pointing at LH4345 would put it on the right page, but the evidence ties it to the group, not one provider. The case is an improvement notice, but the rule that drops housing authority cases applies only to councils, so it would be listed. |
| A2 Dominion Homes Limited (First Respondent) and Chiswick High Road 548-560 FH Ltd | LON/00AT/LSC/2025/0990 (service charges, 548 Chiswick High Road, W4) | A2Dominion Homes Limited (LH0391) | Who it is is clear (the same company as the row above, named first among the respondents), but no alias would catch it: `tribunal.name_forms` strips a note in brackets only at the end of a line, then splits on "and", which leaves "A2 Dominion Homes Limited (First Respondent)". Adding that whole line as an alias would be wrong. This needs a change to `name_forms` (strip a bracketed role note in each part after splitting), not a row. |

## Not landlords the site covers (69)

**Councils as the local housing authority, or councils with no homes on the site (8).** Southwark's four decisions
are improvement notice and licensing appeals; the code would drop them even with an alias:

- London Borough of Southwark (3: LON/00BE/HMV/2025/0009, LON/00BE/HIN/2025/0624, LON/00BE/HIN/2025/0611) and The
  London Borough of Southwark (1: LON/00BE/HIN/2025/0630). The name is certainly Southwark Council's (00BE). A row
  would add nothing today, but would catch Southwark's service charge cases later; both spellings normalise to the
  same name, so one row would do: `00BE,London Borough of Southwark,published,"First-tier Tribunal decision
  LON/00BE/HIN/2025/0624 (the council's name; this decision is as the housing authority); checked by hand",`.
  Only if the owner wants it.
- Dudley Borough Council (BIR/00CR/HIN/2025/0019): Dudley Metropolitan Borough Council (00CR), as housing authority.
  The same applies.
- Wirral Council (MAN/00CB/HIN/2025/0641): housing authority; Wirral (00CB) is on the register but
  has no page (not profiled in `landlords.csv`).
- Birmingham City Council – Private Rented (BIR/00CN/HNB/2026/0011): a financial penalty, as housing authority.
- Malvern Hills District Council (BIR/47UC/HIN/2025/0014): housing authority; not on the register.
- Cheshire East Council (MAN/00EQ/PHP/2024/0600): pitch fees on a Gypsy and Traveller site (park homes); not on the
  register.
- Borough Council (HAV/00HQ/HNA/2026/0006): the parser read only the second line of "Bournemouth, Christchurch, and
  Poole / Borough Council", in a financial penalty appeal (housing authority).

**Companies not on the regulator's register that let homes at market rent (2):** Blackpool Housing Company Limited
(MAN/00EY/MRA/2026/0007) and Eastbourne Housing Investment Company Limited (HAV/21UC/MRA/2026/0036). Their names
suggest companies of the councils, but neither is a registered provider and the decisions don't say who owns them.

**Private landlords, build-to-rent and single-family rental companies, and investment funds (36):** ALPF Single Family
Homes; Be Home Properties (Holding) Ltd; Citra Living Properties (No.3) Limited, (No 1) Limited and (No3) Limited, and
"UK PRS Limited Partnership (original landlord), now Citra Living Properties (No.3) Ltd. of the same address"; Citystyle
Living Limited; Downing Living (First Street) Operator Limited Partnership Incorporated; Fine Homes Estate Ltd; First
Homes 4 U Ltd; Get Living London EV N06 Limited, EV N13 Limited, Get Living Group (Middlewood Locks) 175 Co. Limited
and Get Living London Limited; Heritage FL Single Family Homes Limited; Home UK (New) Ltd; Kingsley Housing Limited
(financial penalty appeal against BCP Council); Lloyds Living; Maps Housing Limited (rent repayment order); six
spellings of Northumberland & Durham Property Trust (Grainger's: "c/o Grainger PLC"); Picture Living Investments LP;
Raer Kajaine Living (Homerton) Limited; Reavant Homes Limited; Residential Trust Ltd and Farnpoint Ltd; Rishwood Homes
Limited; Scottish Widows Unit Trust Managers Limited; SliQ Homes Ltd; The PRS REIT (Potteries) Limited (trading as
Simple Life Homes); UK Homes Pte Limited; Walthamstow Property Unit Trust; Wise Living Homes Limited.

A registered provider called Citra Pathways Limited (5221) exists, but the decisions name Citra Living Properties
companies, which are not on the register; a name is never aliased to a different company.

**Developers, freeholders, retirement and park home operators, and owners' companies (9):** Berkeley Homes (Capital)
Plc Ltd & Berkeley Seventy-Seven Ltd; Churchill Living Ltd (formerly Churchill Retirement Living Limited); Evolution
Park Homes Ltd; Fairhold Homes Limited; Oakleaves Association of Freeholders Limited; Pegasus Homes Customer
Operations Ltd; Persimmon Homes Limited; St George's Lodge Owners Association Limited; Warren Farm Home Park
Partnership.

**Charities, estates and church trusts not on the register (4):** Ashby Folville Land Trust; Lancaster Roman Catholic
Diocesan Trust; Ombersley Conservation Trust; The National Trust.

**Not a landlord, or not a name (3):** Occupiers of the Park Homes at Annex 1; Secretary of State for Housing,
Communities and Local Government (a building safety case); "Sections 40, 41, 42, 43, 44 & 45 of the Housing and
Planning Act 2016" (a line of the decision read as a party).

**Private trusts and a company named after a person (7):** six family or will trusts and one private company whose
names include a person's name. They are counted only; none is on the register.

## Things found on the way

- The parser reads a party's name that runs onto a second line badly in some layouts: "Borough Council" for
  Bournemouth, Christchurch and Poole Borough Council, and a line of statute as a party. Both are housing authority
  cases, so nothing wrong reached a page, but the unmatched list carries them.
- GOV.UK holds the wrong text for LON/00AY/F77/2025/0162: its page is for Flat 3 Edward Henry House, its text is
  0168's notice.
- A social landlord can be the appellant in an improvement notice case (Jigsaw, above). Those are matched to a housing
  association like any other case, and dropped only for councils.

## For the owner: how to approve

1. Read each row above against its decision (the case reference links from `uv run landlords tribunal unmatched`, or
   search for it on https://www.gov.uk/residential-property-tribunal-decisions). Drop any row you are not sure of.
2. Copy the rows you approve, exactly as they are in the block under "Ready: rows to add", to the end of
   `data_static/aliases.csv`. Do the same for any row from "Unsure" or for Southwark that you decide to add.
3. Run the checks:
   ```bash
   uv run pytest
   uv run ruff check .
   uv run landlords load tribunal        # with the decisions on hand: matched_decisions should rise, unmatched_names fall
   uv run landlords tribunal unmatched   # the approved names should be gone from the list
   ```
4. Add one line to docs/DECISIONS.md, 41 (which names were added, and on whose check), commit, and merge. The server
   matches the decisions again at its next weekly update.
