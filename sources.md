# Sources for the daily check

## Access rules (see the legal check)
- Identify honestly: User-Agent `ControlRoom/1.0 (personal job-alert script; two runs per day)`. Never imitate a browser.
- At most twice a day (09:00 and 17:00, since 2026-11-19), 2 s between requests, max 200 requests per run.
- Public listings only. Never log in. If a site answers 403/429 or shows a CAPTCHA: stop for that site, don't retry, don't work around it.
- Never fetch `morganstanley.tal.net` automatically (its robots.txt blocks ClaudeBot): only store its links for the human to open.
- No aggregators that block bots (Bright Network) and no aggregator APIs. Official careers sites only.
- The tools never apply to anything; no AI in online tests, video interviews or interviews.


## J.P. Morgan — Oracle HCM, site CX_1001
- List: `https://jpmc.fa.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber=CX_1001,keyword="<KW>",limit=200,offset=0`
  Keyword: "2027" (one query covers all programmes; keep calls minimal). Page with offset until TotalJobsCount. Keep PrimaryLocation/secondaryLocations containing London or Milan.
- Detail (deadline): `https://jpmc.fa.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?onlyData=true&finder=ById;Id="<id>",siteNumber=CX_1001` → ExternalPostedEndDate + description.
- Apply URL: `https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001/job/<id>`

## Goldman Sachs — Oracle HCM, site LateralHiring
- Same API on `https://hdpc.fa.us2.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitions?...finder=findReqs;siteNumber=LateralHiring,keyword="<KW>",limit=200,offset=0`
  Keyword: "EMEA" (one query). Keep titles matching `^202[78] ?\| ?EMEA.*(London|Milan)`.
- Open while in the feed; when it disappears, confirm closed at `https://higher.gs.com/roles/<id>` (page shows only "Careers | Goldman Sachs").
- Public URL: `https://higher.gs.com/roles/<id>`

## Morgan Stanley — official careers feed
- `https://www.morganstanley.com/web/career_services/webapp/service/careerservice/resultset.json?opportunity=sg&lang=en` (must include opportunity=sg).
- Filter city in {London, Milan}; division/businessArea: Sales and Trading, Investment Banking, Investment Management, Institutional Securities. `applicationDate` = deadline, `url` = tal.net apply link.

## Mapping notes
- Research (JPM Research, GS Global Investment Research) and quant/Strats roles → area Sales & Trading or the division they sit in; note "borderline" in notes.
- JPM Global Corporate Banking / Private Bank → Investment Banking / Asset Management respectively.
- Backup for closures: the official role page (e.g. higher.gs.com/roles/<id>). No aggregators.

## Added Nov 2026 — free Python readers (04_Ricerca_Python/more_feeds.py), robots.txt checked 2026-11-15
- Workday JSON `/wday/cxs/<tenant>/<site>/jobs`: PJT (pjtpartners.wd1, Students), BBVA (bbva.wd3, BBVA), Fidelity International (fil.wd3, 001), Ardian (ardian.wd103, ArdianCareers).
- Oracle HCM: Lazard (icbpjb.fa.ocs.oraclecloud.com, LazardStudentCareers).
- Eightfold `/api/pcsx/search` (allowed): Citi.
- Radancy sitemap.xml (search pages disallowed on some): Barclays, BlackRock, Santander.
- tal.net job boards (AI crawlers disallowed, others allowed, Crawl-delay 10): Bank of America, Jefferies, Moelis, Evercore, Fidelity students. Python only.
- Eightfold `/api/apply/v2/jobs` (allowed): HSBC. Official RSS `jobs.ca-cib.com/handlers/offerRss.ashx`: Crédit Agricole CIB.
- Searched by Claude EVERY DAY (owner's requirement, Nov 2026): Deutsche Bank, UBS, Centerview, Rothschild & Co, RBC, DC Advisory, Nomura, HSBC (also), Houlihan Lokey (Incapsula bot wall), BNP Paribas, Citadel, Blackstone, Susquehanna, Mediobanca, Intesa Sanpaolo IMI CIB, UniCredit, Equita. UBS, NatWest, DC Advisory, BNP, Citadel, Blackstone answered 403 to an honest User-Agent: search results only.

## Added 2026-11-17 — coverage check for London / Milan / Zurich (robots.txt checked that day)
- Workday JSON: Deutsche Bank (db.wd3, DBWebsite; queries "2027" + "intern <city>"), Houlihan Lokey (hl.wd1, Campus), Blackstone (blackstone.wd1, Blackstone_Campus_Careers). PJT checked: the Students site is right, it just has no London student roles open.
- tal.net (Python only, 10 s apart): Nomura (nomuracampus.tal.net, appcentre-ext/brand-4, boards 1–2). Fixed: Moelis board = appcentre-ext/brand-4 vacancy 2, Evercore = appcentre-ext/brand-6 vacancy 2 (board 1 of both is "Events").
- SuccessFactors sitemap: HSBC emerging talent (apply.careers.hsbc.com/sitemap.xml), on top of the Eightfold portal.
- Blocked, so web search only: UBS (jobs.ubs.com and ubs.com answer 403). NatWest (jobs.natwestgroup.com, Cloudflare challenge) was removed from the daily run on 2026-11-18 at the owner's request; it stays selectable on the page.
- Diagnostics: delta_<date>.json → raw_counts = postings read per bank before filtering. A bank at 0 for several days means its reader is broken.

## Added 2026-11-19 — 4 more readers (robots.txt checked that day, honest User-Agent)
- Rothschild & Co: www.rothschildandco.com/en/careers/students-and-graduates/opportunities/ (server-rendered cards; ?taxonomy filters are disallowed and not used). Id = roth-<slug>. "Work Experience Programme" skipped (school/insight).
- Susquehanna: careers.sig.com/api/jobs?keywords=intern (robots Allow /, crawl-delay 5 respected). Gives posted_date.
- Intesa Sanpaolo: jobs.intesasanpaolo.com/sitemap.xml = official RSS of all jobs (one request).
- UniCredit: careers.unicredit.eu (Avature) "Internships" list linked from unicreditgroup.eu, 15 per page, ≤10 pages.
- Checked, still web search only: BNP Paribas and DC Advisory (403 / Cloudflare even on robots.txt), Mediobanca and Equita (open positions not in the page HTML), Centerview (no listings, only a general application form), UBS (403).
- Timing data: fetch_feeds.py keeps data/first_seen.json (id -> first time seen); Workday "Posted N Days Ago" now becomes a date. `python3 04_Ricerca_Python/publish_stats.py` summarises when each bank publishes.
