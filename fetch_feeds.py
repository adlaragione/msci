#!/usr/bin/env python3
"""Control Room — Python research (free part of the daily job).

Reads the official career feeds of J.P. Morgan, Goldman Sachs and Morgan Stanley,
keeps student/graduate roles in the target cities/areas/types, and compares them
with the previous run. Costs zero Claude tokens.

  python3 fetch_feeds.py --shadow          daily test: fetch, diff, log (no writes to the Control Room, no email)
  python3 fetch_feeds.py --compare FILE    compare today's feed with a JSON list/dir of known positions

Output in ./data/: feed_<date>.json (all matches), delta_<date>.json (new / gone / changed), state.json (last feed).
"""
import json
import re
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
DATA.mkdir(exist_ok=True)
FILTERS = HERE / "filters.json"  # local copy of the Control Room filters
# Honest, descriptive User-Agent: we never pretend to be a browser (see 07_Verifiche_Legali).
UA = "ControlRoom/1.0 (personal job-alert script; two runs per day)"
PAUSE_S = 2        # pause between requests
MAX_REQUESTS = 200  # hard cap per run (4 more readers since 2026-11-17; two runs per day since 2026-11-19, 2 s apart)
_requests = 0
PARTIAL_ERRORS = []  # a bank with two sources where one failed (see more_feeds.combine)
RAW = {}  # postings read per bank before filtering (diagnostics: 0 every day = broken reader)

DEFAULT_FILTERS = {
    "banks": ["J.P. Morgan", "Morgan Stanley", "Goldman Sachs"],
    "locations": ["London", "Milan"],
    "areas": ["Asset Management", "Sales & Trading", "Investment Banking"],
    "types": ["Summer Internship", "Off-Cycle", "Analyst"],
}


# macOS's /etc/ssl/cert.pem (changed on 22/11/2026) no longer verifies some bank sites (curl exit 60:
# CACIB, HSBC emerging talent). Use the up-to-date Mozilla bundle when present: still full verification.
CA_BUNDLES = ["/opt/anaconda3/ssl/cacert.pem", "/opt/homebrew/etc/ca-certificates/cert.pem"]
CA = next((c for c in CA_BUNDLES if Path(c).exists()), None)


def curl(cmd):
    if CA and cmd[0] == "curl":
        cmd = cmd[:1] + ["--cacert", CA] + cmd[1:]
    # A network failure (timeout, DNS: curl exits non-zero, no HTTP answer) gets ONE retry after 30 s.
    # An HTTP answer such as 403/429 is never retried: callers stop on it.
    try:
        return subprocess.run(cmd, capture_output=True, check=True)
    except subprocess.CalledProcessError:
        time.sleep(30)
        return subprocess.run(cmd, capture_output=True, check=True)


def short_err(e):
    """One readable line: for curl failures the exit code and host (28 = timeout, 6/7 = DNS/connection), not the whole command."""
    if isinstance(e, subprocess.CalledProcessError):
        host = next((c.split('/')[2] for c in e.cmd if str(c).startswith('http')), '?')
        return f"curl exit {e.returncode} su {host} ({(e.stderr or b'').decode(errors='ignore').strip()[:80]})"
    return f"{type(e).__name__} {e}"[:200]


def get_json(url):
    # curl instead of urllib: Python's SSL store fails on this Mac.
    # Polite by design: capped, paced, and any block (403/429) stops that bank instead of being worked around.
    global _requests
    if _requests >= MAX_REQUESTS:
        raise RuntimeError(f"tetto di {MAX_REQUESTS} richieste raggiunto")
    if _requests:
        time.sleep(PAUSE_S)
    _requests += 1
    r = curl(["curl", "-s", "--max-time", "40", "-A", UA, "-w", "\n%{http_code}", url]).stdout.decode()
    body, _, code = r.rpartition("\n")
    if code != "200":
        raise RuntimeError(f"HTTP {code} da {url.split('/')[2]}: mi fermo, nessun tentativo di aggirare")
    return json.loads(body)


# ---------- classification ----------

# Excluded by default: MBA-level, risk, tech/AI and engineering-strats programmes
EXCLUDE = re.compile(r"\bassociate\b|\bmba\b|\brisk\b|\bai research\b|the core|software|technology|compliance|operations|"
                     r"marketing|human resources|\bhr\b|legal|juridique|audit|accounting|engineer|\bit\b|privacy|"
                     r"affaires publiques|public affairs|investor relations|treasury|tr[ée]sorerie|graduate programme|graduate program", re.I)


MONTHS = re.compile(r"\b(january|february|march|april|may|june|july|august|september|october|november|december|"
                    r"janvier|f[ée]vrier|mars|avril|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre)\b", re.I)


def classify_type(title):
    t = title.lower()
    if "spring" in t or "insight" in t:
        return None
    ex = EXCLUDE.search(title)
    # "Investment Banking Off Cycle Internship - Milan Technology" is a sector team, not a tech job
    if ex and not (ex.group(0).lower() == "technology" and re.search(r"investment banking|m&a|coverage|advisory", t)
                   and not EXCLUDE.search(re.sub(r"technology", " ", title, flags=re.I))):
        return None
    # "Long Term Internship" (6 months, Rothschild/BNP/Lazard style) is off-cycle even without the word (added 2026-11-19)
    if re.search(r"long[- ]term intern", t):
        return "Off-Cycle"
    if "summer" in t:
        return "Summer Internship"
    if re.search(r"off[- ]?cycle|seasonal|industrial placement", t):
        return "Off-Cycle"
    # European internships that start in a given month ("March 2027 - M&A internship", "Stage - Janvier 2027") are off-cycle
    if re.search(r"\b(intern|internship|stage|stagiaire|praktikum|tirocinio|becario|pr[aá]cticas)\b", t) and MONTHS.search(t):
        return "Off-Cycle"
    if re.search(r"\b(stage|stagiaire|praktikum|tirocinio|becario|pr[aá]cticas)\b", t):
        return "Off-Cycle"
    if re.search(r"full[- ]time|new analyst|analyst training|analyst program", t):
        return "Analyst"
    if re.search(r"\bintern(s|ship|ships)?\b", t):  # word match: not "international"
        return "Summer Internship"
    return None


AM_KW = ["asset management", "investment management", "private bank", "wealth", "private credit",
         "real estate", "infrastructure", "private investing", "liquidity", "asset and wealth"]
IB_KW = ["investment banking", "corporate banking", "capital solutions", "m&a", "mergers", "global banking",
         "strategic advisory", "restructuring", "corporate finance", "advisory", "coverage", "banking off cycle",
         "banking summer", "generalist"]
ST_KW = ["markets", "sales", "trading", "ficc", "equities", "research", "fixed income",
         "quantitative finance", "strats"]


CM_RE = re.compile(r"capital markets|\becm\b|\bdcm\b|syndicate|leveraged finance|equity capital|debt capital", re.I)
PE_RE = re.compile(r"private equity|private credit|private investing|infrastructure private|secondaries|buyout|"
                   r"co-invest|growth equity|venture capital", re.I)
RS_RE = re.compile(r"research", re.I)


def classify_area(title, division=""):
    # Specific areas first (added Nov 2026): Capital Markets, PE / Private Credit, Research
    both = f"{title} {division or ''}"
    if CM_RE.search(both):
        return "Capital Markets"
    # "Sales, Trading, Structuring & Research" or "Private Credit Trading" are markets roles
    if re.search(r"\btrading\b|\bsales\b", title, re.I):
        return "Sales & Trading"
    if PE_RE.search(both):
        return "Private Equity / Private Credit"
    if RS_RE.search(both):
        return "Research"
    d = (division or "").lower()
    if d:
        if "investment management" in d:
            return "Asset Management"
        if "investment banking" in d:
            return "Investment Banking"
        if any(k in d for k in ["sales and trading", "sales & trading", "fixed income", "equit"]):
            return "Sales & Trading"
    # JPM division name contains "investment bank": drop it before matching
    t = re.sub(r"commercial\s*&\s*investment\s*bank(ing)?", " ", title.lower())
    for kw, area in ((AM_KW, "Asset Management"), (IB_KW, "Investment Banking"), (ST_KW, "Sales & Trading")):
        if any(k in t for k in kw):
            return area
    return None


CITY_ALIASES = {"Milan": ["milano"], "Zurich": ["zürich", "zuerich"], "Geneva": ["genève", "geneve", "genf"],
                "Frankfurt": ["frankfurt am main"]}


def city_of(text, cities):
    # local names too (Milano, Zürich): a posting written that way must not be lost
    t = (text or "").lower()
    for c in cities:
        if c.lower() in t or any(a in t for a in CITY_ALIASES.get(c, [])):
            return c
    return None


def cv_for(area, title):
    if area == "Investment Banking":
        return 2
    if area == "Sales & Trading" and "fixed income" in title.lower():
        return 3
    return 1


def iso(s):
    return (s or "")[:10]


# ---------- banks ----------

def oracle(host, site, keywords, cities, bank, prefix, url_fmt, title_ok):
    seen = {}
    for kw in keywords:
        offset = 0
        while True:
            url = (f"https://{host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true"
                   f"&expand=requisitionList.secondaryLocations&finder=findReqs;siteNumber={site},"
                   + (f"keyword=%22{kw.replace(' ', '%20')}%22," if kw else "") + f"limit=200,offset={offset}")
            item = get_json(url)["items"][0]
            reqs = item.get("requisitionList", [])
            RAW[bank] = RAW.get(bank, 0) + len(reqs)
            for r in reqs:
                seen[r["Id"]] = r
            offset += len(reqs)
            if not reqs or offset >= (item.get("TotalJobsCount") or 0):
                break
    out = []
    for rid, r in seen.items():
        title = r["Title"]
        if not title_ok(title):
            continue
        locs = " ".join([r.get("PrimaryLocation") or ""] + [x.get("Name", "") for x in r.get("secondaryLocations") or []] + [title])
        city = city_of(locs, cities)
        ty, area = classify_type(title), classify_area(title)
        if not (city and ty and area):
            continue
        out.append({"id": f"{prefix}-{rid}", "bank": bank, "title": title, "area": area, "type": ty,
                    "location": city, "status": "Open", "opened": iso(r.get("PostedDate")),
                    "deadline": "", "url": url_fmt.format(rid), "_detail": (host, site, rid)})
    # deadline from the detail endpoint (cached: it never changes for a posting)
    cache_f = DATA / "details_cache.json"
    cache = json.loads(cache_f.read_text()) if cache_f.exists() else {}
    for p in out:
        host_, site_, rid = p.pop("_detail")
        if p["id"] not in cache:
            u = (f"https://{host_}/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?onlyData=true"
                 f"&finder=ById;Id=%22{rid}%22,siteNumber={site_}")
            try:
                d = get_json(u)["items"][0]
                cache[p["id"]] = {"end": iso(d.get("ExternalPostedEndDate")), "start": iso(d.get("ExternalPostedStartDate"))}
            except Exception:
                cache[p["id"]] = {"end": "", "start": ""}
        end = cache[p["id"]]["end"]
        p["deadline"] = end if end and not end.startswith(("2027-08", "2027-09", "2027-1", "2028")) else "rolling"
    cache_f.write_text(json.dumps(cache, indent=1))
    return out


def jpm(cities):
    return oracle("jpmc.fa.oraclecloud.com", "CX_1001",
                  ["2027"],
                  cities, "J.P. Morgan", "jpm",
                  "https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001/job/{}",
                  lambda t: re.search(r"\b202[78]\b", t) is not None)


def gs(cities):
    city_re = "|".join(map(re.escape, cities))
    return oracle("hdpc.fa.us2.oraclecloud.com", "LateralHiring",
                  ["EMEA"],
                  cities, "Goldman Sachs", "gs", "https://higher.gs.com/roles/{}",
                  lambda t: re.search(rf"^202[78]\s*\|\s*EMEA\s*\|\s*({city_re})", t) is not None)


def ms(cities):
    d = get_json("https://www.morganstanley.com/web/career_services/webapp/service/careerservice/resultset.json?opportunity=sg&lang=en")
    items = d if isinstance(d, list) else next(v for v in d.values() if isinstance(v, list))
    RAW["Morgan Stanley"] = len(items)
    out = []
    for r in items:
        title = r.get("jobTitle", "")
        city = city_of(f"{r.get('city', '')} {r.get('location', '')}", cities)
        ty = classify_type(title)
        area = classify_area(title, f"{r.get('division', '')} {r.get('businessArea', '')}")
        if not (city and ty and area):
            continue
        try:
            dl = datetime.strptime(r.get("applicationDate", ""), "%b %d, %Y").date().isoformat()
        except ValueError:
            dl = ""
        out.append({"id": f"ms-{r['jobNumber']}", "bank": "Morgan Stanley", "title": title, "area": area,
                    "type": ty, "location": city, "status": "Open", "opened": "",
                    "deadline": dl, "url": r.get("url", "")})
    return out


FETCHERS = {"J.P. Morgan": jpm, "Goldman Sachs": gs, "Morgan Stanley": ms}


def fetch(filters):
    allp, errors = [], []
    sys.modules.setdefault("fetch_feeds", sys.modules[__name__])  # share counters with more_feeds
    import more_feeds
    for bank in filters["banks"]:
        f = FETCHERS.get(bank) or more_feeds.FETCHERS.get(bank)
        if not f:
            errors.append(f"{bank}: nessun lettore automatico (serve Claude)")
            continue
        try:
            allp += f(filters["locations"])
        except Exception as e:  # one bank failing must not stop the others
            errors.append(f"{bank}: {short_err(e)}")
    errors += PARTIAL_ERRORS
    keep = [p for p in allp if p["area"] in filters["areas"] and p["type"] in filters["types"]]
    for p in keep:
        p["cv"] = 0  # chosen by Claude from config/profile (cvMap) when writing to the Control Room
    return sorted(keep, key=lambda p: p["id"]), errors


def diff(prev, cur):
    pv, cu = {p["id"]: p for p in prev}, {p["id"]: p for p in cur}
    changed = [{"id": i, "deadline": [pv[i]["deadline"], cu[i]["deadline"]]}
               for i in cu if i in pv and pv[i]["deadline"] != cu[i]["deadline"]]
    return {"new": [cu[i] for i in cu if i not in pv], "gone": [pv[i] for i in pv if i not in cu], "changed": changed}


def stamp_first_seen(cur):
    """Remember when each posting was first seen by this script (data/first_seen.json, id -> ISO time).
    Seeded once from the older feed_<date>.json files (date only). Used to learn when each bank publishes."""
    f = DATA / "first_seen.json"
    if f.exists():
        fs = json.loads(f.read_text())
    else:
        fs = {}
        for old in sorted(DATA.glob("feed_*.json")):
            for p in json.loads(old.read_text()):
                fs.setdefault(p["id"], old.stem[5:])
    now = datetime.now().isoformat(timespec="minutes")
    for p in cur:
        p["firstSeenAt"] = fs.setdefault(p["id"], now)
    f.write_text(json.dumps(fs, indent=0, sort_keys=True))


def main():
    filters = json.loads(FILTERS.read_text()) if FILTERS.exists() else DEFAULT_FILTERS
    today = date.today().isoformat()
    cur, errors = fetch(filters)
    stamp_first_seen(cur)
    (DATA / f"feed_{today}.json").write_text(json.dumps(cur, ensure_ascii=False, indent=1))

    if "--compare" in sys.argv:
        src = Path(sys.argv[sys.argv.index("--compare") + 1])
        known = [json.loads(f.read_text()) | {"id": f.stem} for f in src.glob("*.json")] if src.is_dir() else json.loads(src.read_text())
        known = [k for k in known if k.get("status") == "Open" and k.get("type") != "Spring/Insight"]
        d = diff(known, cur)
        print(f"Python trova {len(cur)} posizioni · Claude ne aveva {len(known)} aperte")
        print(f"In più rispetto a Claude: {len(d['new'])}")
        for p in d["new"]:
            print(f"  + {p['id']:16} {p['location']:7} {p['type']:17} {p['area']:18} {p['title'][:80]}")
        print(f"Mancanti rispetto a Claude: {len(d['gone'])}")
        for p in d["gone"]:
            print(f"  - {p['id']:16} {p.get('location',''):7} {p['title'][:90]}")
        print(f"Scadenze diverse: {len(d['changed'])}")
        for c in d["changed"]:
            print(f"  ~ {c['id']:16} Claude {c['deadline'][0]} → Python {c['deadline'][1]}")
        if errors:
            print("Errori:", *errors, sep="\n  ")
        return

    state_f = DATA / "state.json"
    prev = json.loads(state_f.read_text()) if state_f.exists() else []
    # A bank whose reader failed today is not "gone": keep its previous postings in the state, so they
    # are neither reported as gone now nor as "new" when the reader works again (fixed 2026-11-25)
    failed = {e.split(":")[0] for e in errors if "nessun lettore" not in e and "(una delle due fonti)" not in e}
    cur_ids = {p["id"] for p in cur}
    carried = [p for p in prev if p.get("bank") in failed and p["id"] not in cur_ids]
    d = diff(prev, cur + carried) if prev else {"new": [], "gone": [], "changed": [], "first_run": True}
    cur_state = cur + carried
    d["errors"] = errors
    d["raw_counts"] = RAW
    (DATA / f"delta_{today}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1))
    state_f.write_text(json.dumps(cur_state, ensure_ascii=False, indent=1))
    mode = "shadow" if "--shadow" in sys.argv else "run"
    print(f"{datetime.now():%F %T} [{mode}] totale={len(cur)} nuove={len(d['new'])} sparite={len(d['gone'])} "
          f"scadenze_cambiate={len(d['changed'])} errori={len(errors)}")
    if RAW:
        print("  letti prima dei filtri: " + ", ".join(f"{b}={n}" for b, n in sorted(RAW.items())))


if __name__ == "__main__":
    main()
