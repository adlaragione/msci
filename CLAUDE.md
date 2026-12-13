# Control Room · setup guidato

This folder is a kit that builds a personal "Control Room" for bank internship / graduate applications:
a private page on claude.ai (open positions, research filters, numbered CVs), a daily research run on the owner's Mac,
and a daily email to the owner's own address. It contains NO data about anyone: everything is created for the person running it.

When the person asks to set up / configure / start the Control Room (in any language, e.g. "configura la mia Control Room"), follow the steps below in order.
Talk to them in their language (default Italian), short and friendly. Ask what you need; never guess personal details.

## Fixed rules (always)
- Email: only from and to the person's OWN personal address, via `02_Mail/send_mail.py`. Never read, list or open any mailbox or mail account (not even to check which accounts exist): ask the person instead. Advise against work/university addresses.
- Research reads only public job listings: respect robots.txt, never log in, never bypass CAPTCHAs or blocks, low frequency (at most twice a day: 09:00 and 17:00, the owner's choice since 2026-11-19). See `REGOLE_DI_USO.md`.
- The Control Room never applies anywhere. Applications are written and submitted by the person. Never help with online tests or assessments.
- Keep everything inside this folder, in its numbered subfolders.

## Step 1 — Environment check (tell the person what you found)
Run and interpret:
- `sw_vers` → must be macOS (the daily automation uses launchd + Apple Mail). On other systems: the page still works, but say the daily job/email are Mac-only and stop after step 6.
- `python3 --version` → need 3.9+. If missing: tell them to run `xcode-select --install` (or install from https://www.python.org/downloads/), then continue. No extra packages are needed.
- `which curl claude` → curl is built into macOS; `claude` must be on PATH (normally `~/.local/bin/claude`).
- `ls /Applications | grep -i "chrome"` → optional (for the desktop app window); Safari works too.
- Ask (don't check): "Is your personal email account added in the Mac's Mail app (Mail → Settings → Accounts)?" If not, explain how to add it and wait.

## Step 2 — Questions
Ask in chat (free text): full name as it should appear on the page; personal email for the daily digest.
Then use AskUserQuestion (multiSelect where it makes sense):
1. Banks — options: J.P. Morgan, Goldman Sachs, Morgan Stanley (+ "Other" for more banks; note that only these three have the free automatic reader, others are searched by Claude and cost a few more tokens).
2. Cities — options: London, Milan, Paris, Frankfurt (+ Other).
3. Areas — Investment Banking, Sales & Trading, Asset Management (+ Other).
4. Type — Summer Internship, Off-Cycle, Analyst (full-time), Spring/Insight.
Second round:
5. Email time — 07:00, 08:00, 12:00 (+ Other).
6. Expected graduation (month/year) and current study year — used to flag programmes they are not eligible for.
7. CVs — folder with their CV PDFs (path), or "no CVs for now".
Summarise the answers in 5 lines and ask for a quick OK before building.

## Step 3 — Local configuration
- Write `config/settings.json` from `config/settings.example.json` (name, email, time, cv_folder; control_room_url filled in step 4).
- Write `04_Ricerca_Python/filters.json` = {"banks","locations","areas","types"} using these exact names: banks "J.P. Morgan", "Goldman Sachs", "Morgan Stanley" (others as given); cities in English ("London", "Milan", "Paris", "Frankfurt"); areas "Investment Banking", "Sales & Trading", "Asset Management"; types "Summer Internship", "Off-Cycle", "Analyst", "Spring/Insight".

## Step 4 — Publish the page
Artifact `publish` of `01_Pagina/control-room.html` (new artifact, no `url`), `icon: "briefcase"`, `description` "Personal application research desk", `capabilities: {"db": {}, "user": {}, "assets": {}}`.
Save the returned link into `config/settings.json` → control_room_url, and replace `CONTROL_ROOM_URL` mentions only by reading settings at run time (the daily prompt already reads settings).

## Step 5 — Profile, filters, CVs (ArtifactData on the new link)
- `set` config/filters = {banks, locations, areas, types, active: {same lists}}.
- If CVs: list the PDFs in their folder, show the list and ASK which ones to upload (they contain personal data; the page is private to them). Upload the chosen ones with Artifact `publish` + `url` + `asset: true` + `file_paths` (if a path outside the working folder is refused, copy the files into `05_Dati_e_Log/_upload/`, upload, then delete that copy). Number them 01, 02, … ; ask in one question which CV fits which area. `set` cvs/<NN> = {num, label, focus, file, url, current: true}.
- `set` config/profile = {name, email, time, graduation, cvRules: ["Investment Banking → CV 02", …] (short lines), cvMap: {"Investment Banking": 2, …}}.

## Step 6 — First targeted analysis (right away)
- Run `python3 04_Ricerca_Python/fetch_feeds.py` (≈1 minute, free) → `04_Ricerca_Python/data/feed_<today>.json`.
- For chosen banks not covered by the feed (anything except J.P. Morgan, Goldman Sachs, Morgan Stanley): search their official careers sites with WebSearch/WebFetch, public pages only.
- Flag in `notes` programmes that don't match their graduation date when the posting says so.
- Write all positions with ArtifactData `batch` (ids as in the feed; firstSeen = YESTERDAY so the first day isn't all "new"; lastSeen = today; cv from cvMap).
- `set` runs/<today> with counts and a one-line summary.
- Tell them in 3–5 lines what you found (count per city/bank, anything closing within 7 days).

## Step 7 — Email, schedule, app, phone
- Build `05_Dati_e_Log/today.json` (see `03_Ricerca_Giornaliera/daily_prompt.md` §5) and, after asking, send a test email: `python3 02_Mail/send_mail.py 05_Dati_e_Log/today.json`. Ask them to confirm it arrived.
- `zsh setup/install_schedule.sh HH MM` with their chosen time.
- `zsh setup/make_app.sh <control_room_url>` → "Control Room.app" on the Desktop (black front door, own window).
- Check that a background Claude session can reach the page: `claude --bg --permission-mode auto "Test: with ArtifactData get config/filters from <url> and write the bank list to 05_Dati_e_Log/test.txt. Nothing else."`; verify the file, then delete it.
- Phone: give them the link and say: open it in Safari on the iPhone (logged in to claude.ai) → Share → Add to Home Screen. Offer to put it in the test email too (it already contains the link).

## Step 8 — Wrap-up
Save a short memory (link, email rule, folder layout, their filters). Final message: the link, the time of the daily email, how to change filters (Ricerca room), how to mark applications (Inviata / Togli), and that the daily run uses their own Claude plan (small: the bank feeds are read for free by Python).
