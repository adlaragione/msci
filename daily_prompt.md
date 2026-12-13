You are running the owner's daily Control Room job (research of open bank internships / graduate roles). Work only inside the kit folder (cwd). No git, no worktree. Write only in 05_Dati_e_Log/ and 04_Ricerca_Python/filters.json. Be efficient: this runs every day and should use few tokens.

Settings (name, email, Control Room link): `config/settings.json`. The Control Room link there is CONTROL_ROOM_URL below.

RULES
- Email goes only from and to the owner's own address in `config/settings.json`, and only via `python3 02_Mail/send_mail.py`. The iMessage alert goes only to the owner's own number (`imessage` in settings), only via `python3 02_Mail/send_imessage.py`. No other Mail/Messages/osascript commands. Never read any mailbox or message history.
- Only read public job listings. Respect robots.txt, never log in, never bypass CAPTCHAs or blocks (a site that answers 403/429 is skipped, not retried). Never apply to anything.
- Record only facts you saw: never invent URLs, deadlines or statuses.

Use the Artifact tool: action "read_db" (db_op get/list) and action "write_db" (db_op set/update/batch) with url = CONTROL_ROOM_URL. (Older wording "ArtifactData get/set/batch" below means these same actions.)

## 1. Read state
- `get` config/filters on CONTROL_ROOM_URL. Use `active.*` lists (fall back to the full lists). Write them to `04_Ricerca_Python/filters.json` as {"banks","locations","areas","types"} so tomorrow's Python run uses them.
- `list` collection `positions` (limit 1000) → existing docs with `version`.

## 2. Today's postings
- Primary source (free, already fetched before you started): `04_Ricerca_Python/data/feed_<today>.json`. PYTHON-COVERED banks: Morgan Stanley, J.P. Morgan, Goldman Sachs, Citi, Barclays, Bank of America, Moelis & Co, Lazard, Evercore, PJT Partners, Jefferies, Santander, BBVA, Fidelity International, BlackRock, Ardian, HSBC, Crédit Agricole CIB, Deutsche Bank, Nomura, Blackstone, Houlihan Lokey (last four added 2026-11-17), Rothschild & Co, Susquehanna, Intesa Sanpaolo IMI CIB, UniCredit (added 2026-11-19: their own readers, so no WebSearch for them any more; HSBC keeps its extra WebSearch). Trust the feed; never re-fetch these banks yourself (their tal.net boards also forbid AI crawlers). `04_Ricerca_Python/data/delta_<today>.json` → `errors` lists banks whose reader failed today.
- Only for active banks NOT covered by the Python feed: find student/graduate roles with WebSearch/WebFetch on the bank's official careers site (see `03_Ricerca_Giornaliera/sources.md` for the approach). Keep it short. If a site answers 403 to WebFetch, use only WebSearch results for it.
  - EVERY active non-Python bank is checked EVERY day (owner's explicit requirement: same-day alerts). To keep it cheap: for each bank ONE WebSearch (mode "standard"), e.g. `<bank> 2027 internship off-cycle summer analyst London OR Milan OR Zurich` (only the ACTIVE locations: since 2026-11-17 the owner wants London, Milan and Zurich only, and no posting there must be missed), preferring results on the bank's official careers domain. If the results show a 2027 role in an active city only on an aggregator (Bright Network, TargetJobs, Gradcracker, eFinancialCareers…), run ONE more WebSearch for that title restricted with `allowed_domains` to the bank's official careers domain; add it only if found there, otherwise list it in the run summary as "da verificare: <bank> <title>" (never store an aggregator URL); WebFetch a result only if it looks new (id not in `positions`) and the site allows it. Do not re-describe positions already in the database.
  - Only programmes in the active locations, areas and types. Areas: "Investment Banking", "Capital Markets" (ECM/DCM/syndicate/leveraged finance), "Sales & Trading", "Asset Management" (incl. wealth), "Private Equity / Private Credit", "Research".
- Skip Spring/Insight programmes unless "Spring/Insight" is in the active types.
- Owner profile (`config/profile`): MSc graduating July 2028 (target: 2027 summer + off-cycle, available any period); NEEDS a UK visa; speaks Italian, English, Spanish (no French/German). In `notes` (Italian, short) write, only when the posting says so: "Richiede francese/tedesco", "Nessuno sponsor visto" / "Serve diritto di lavoro UK", "Non eleggibile: laurea richiesta <date>", "Una sola candidatura per ciclo: scegli la divisione" (when the posting or the bank's rules say only one application per cycle).

## 3. Update the database (ArtifactData `batch`, max 50 writes per call)
Document id = `id` from the feed (e.g. jpm-210775710, ms-21611, gs-171437); for other banks a short lowercase prefix + official job id.
- NEW (no existing doc): `set` with bank, title, area, type, location, status, opened, deadline, url, source, notes (short, in the owner's language), firstSeen (today), firstSeenAt, lastSeen (today), cv, cvWhy.
  - `firstSeenAt` (added 2026-11-19, to learn WHEN each bank publishes): the feed item's `firstSeenAt` if present, else the current local time `YYYY-MM-DDTHH:MM`.
  - `opened` = the real publication date when the source shows it (the feed gives it for many banks; for web-search banks, only if the official posting page states it). Never guess it; leave "" if unknown.
  - `cv`: pick the CV number from `config/profile` → `cvRules` / `cvMap` (read it once with `get`); a title mentioning Capital Markets, ECM, DCM or Syndicate takes the Capital Markets CV from `cvRules` (CV 03) whatever its area; if none, leave 0.
- EXISTING still listed: `update` only lastSeen/status/deadline/url if changed. Never touch `mine`, `mineAt`, `firstSeen`, `firstSeenAt`, `cv`; set `opened` only if it is empty and the feed now has it.
- EXISTING Open doc of a Python-covered bank that is no longer in today's feed, AND whose location is in the active locations (the feed only reads active cities: a doc in another city is missing because of the filter, not because it closed — leave it untouched): set status "Closed" — but NOT if that bank appears in today's `errors` (reader failed: leave its docs untouched), and NOT for Crédit Agricole CIB (its RSS only lists the latest offers: close those only by deadline).
- HSBC: the Python reader covers its job portal, but its big early-careers programmes may be posted elsewhere: ALSO include HSBC in the daily WebSearch list.
- EXISTING Open doc of any bank whose ISO `deadline` is before today: set status "Closed".

## 4. Log the run
`set` collection `runs`, doc_id = today, data {date, at (ISO now), newCount, openCount, emailed, summary (one short line)}.

## 5. Email
Write `05_Dati_e_Log/today.json` = {"date", "control_room": CONTROL_ROOM_URL, "new": [Open with firstSeen == today], "open": [other Open matching the active filters], "manual": [...]}; items {bank,title,location,type,area,opened,deadline,url,cv}.
`manual` (owner's request 2026-11-26: the email must say what did NOT work today, so they know what to check by hand) = one item {bank, reason (short, Italian), url (official careers page you used or tried, never an aggregator; "" if none), title (optional)} for: each active web-search bank whose official listings you could not open or confirm today (WebFetch 403/blocked, search error, only aggregator results); each "da verificare" title from §2. Do NOT list Python reader failures: send_mail.py adds them itself from delta_<today>.json. If everything worked, "manual": []. Exclude docs whose `mine` is "sent" or "hidden". Sort by most recent `opened` first (unknown last), then bank.
Run `python3 02_Mail/send_imessage.py 05_Dati_e_Log/today.json` (main daily alert, to the owner's phone), then `python3 02_Mail/send_mail.py 05_Dati_e_Log/today.json`. On failure of either: update the run doc with imessaged/emailed false and the error.
Append to 05_Dati_e_Log/run.log: "<timestamp as YYYY-MM-DD HH:MM:SS, with a space, no T> new=<n> open=<n> imessage=<yes/no> emailed=<yes/no>".
