"""Control Room — extra free readers (added Nov 2026), used by fetch_feeds.py.

Each reader uses the bank's OFFICIAL careers platform, only where its robots.txt allows it
(checked 2026-11-15), with the same honest User-Agent, pauses and caps as fetch_feeds.py:
  Workday JSON (PJT, BBVA, Fidelity International, Ardian) · Oracle HCM (Lazard) ·
  Eightfold /api/pcsx (Citi) · Radancy sitemaps (Barclays, BlackRock, Santander).
Banks not listed here are searched by Claude (rotation in daily_prompt.md).
"""
import html
import json
import re
import subprocess
import time
from datetime import datetime, timedelta, timezone

import fetch_feeds as F

CITY_ALIASES = {"Milan": ["milano"], "Zurich": ["zürich", "zuerich"], "Geneva": ["genève", "geneve", "genf"],
                "Frankfurt": ["frankfurt am main"], "Paris": [], "London": []}
class _OldYear:
    """Programme already over? 2025 or earlier: yes. 2026: only if it names no month still ahead
    (fixed 2026-11-19: 'Buyout Intern - December 2026 | Milan' was being dropped in November 2026)."""
    _y = re.compile(r"(?<!\d)20(1\d|2[0-6])(?!\d)")
    _m = {m: i for i, ms in enumerate([("january", "janvier", "gennaio"), ("february", "février", "fevrier", "febbraio"),
          ("march", "mars", "marzo"), ("april", "avril", "aprile"), ("may", "mai", "maggio"), ("june", "juin", "giugno"),
          ("july", "juillet", "luglio"), ("august", "août", "aout", "agosto"), ("september", "septembre", "settembre"),
          ("october", "octobre", "ottobre"), ("november", "novembre"), ("december", "décembre", "decembre", "dicembre")], 1)
          for m in ms}

    def search(self, title):
        years = self._y.findall(title or "")
        if not years:
            return False
        if any(y != "26" for y in years):  # 2025 or earlier
            return True
        months = [self._m[w] for w in re.findall(r"[a-zéû]+", title.lower()) if w in self._m]
        return not any(m >= datetime.now().month for m in months) or datetime.now().year > 2026


OLD_YEAR = _OldYear()


def city_of(text, cities):
    t = (text or "").lower().replace("-", " ")
    for c in cities:
        if c.lower() in t or any(a in t for a in CITY_ALIASES.get(c, [])):
            return c
    return None


DEFAULT_AREA = {"BlackRock": "Asset Management", "Fidelity International": "Asset Management",
                "Citadel": "Sales & Trading", "Susquehanna": "Sales & Trading",
                # advisory boutiques / PE: titles often say only "Generalist Team" or the fund name
                "Evercore": "Investment Banking", "Moelis & Co": "Investment Banking", "PJT Partners": "Investment Banking",
                "Lazard": "Investment Banking", "Houlihan Lokey": "Investment Banking",
                "Blackstone": "Private Equity / Private Credit",
                "Ardian": "Private Equity / Private Credit"}  # 2026-11-19: "Expansion / Buyout Intern" were dropped


def keep(title, bank=""):
    """Student programme in a target area; returns (type, area) or None."""
    if OLD_YEAR.search(title):
        return None
    ty, area = F.classify_type(title), F.classify_area(title) or DEFAULT_AREA.get(bank)
    return (ty, area) if ty and area else None


def post_json(url, payload):
    # Same politeness as F.get_json (shared counter, pause, cap, stop on block)
    if F._requests >= F.MAX_REQUESTS:
        raise RuntimeError(f"tetto di {F.MAX_REQUESTS} richieste raggiunto")
    if F._requests:
        time.sleep(F.PAUSE_S)
    F._requests += 1
    r = F.curl(["curl", "-s", "--max-time", "40", "-A", F.UA, "-H", "Content-Type: application/json",
                "-d", json.dumps(payload), "-w", "\n%{http_code}", url]).stdout.decode()
    body, _, code = r.rpartition("\n")
    if code != "200":
        raise RuntimeError(f"HTTP {code} da {url.split('/')[2]}: mi fermo, nessun tentativo di aggirare")
    return json.loads(body)


def get_text(url):
    if F._requests >= F.MAX_REQUESTS:
        raise RuntimeError(f"tetto di {F.MAX_REQUESTS} richieste raggiunto")
    if F._requests:
        time.sleep(F.PAUSE_S)
    F._requests += 1
    r = F.curl(["curl", "-s", "-L", "--max-time", "60", "-A", F.UA, "-w", "\n%{http_code}", url]).stdout.decode("utf-8", "replace")
    body, _, code = r.rpartition("\n")
    if code != "200":
        raise RuntimeError(f"HTTP {code} da {url.split('/')[2]}: mi fermo, nessun tentativo di aggirare")
    return body


def item(prefix, jid, bank, title, city, ty, area, url, opened="", deadline=""):
    return {"id": f"{prefix}-{jid}", "bank": bank, "title": title, "area": area, "type": ty, "location": city,
            "status": "Open", "opened": opened, "deadline": deadline, "url": url}


# ---------- Workday (public JSON used by the careers page) ----------

def workday_posted(s):
    """'Posted Today' / 'Posted Yesterday' / 'Posted 3 Days Ago' -> ISO date; '30+ Days Ago' is too vague -> ''."""
    s = (s or "").lower()
    today = datetime.now().date()
    if "today" in s:
        return today.isoformat()
    if "yesterday" in s:
        return (today - timedelta(days=1)).isoformat()
    m = re.search(r"(\d+)\s+days?\s+ago", s)
    return (today - timedelta(days=int(m.group(1)))).isoformat() if m and "+" not in s else ""


def workday(host, tenant, site, bank, prefix, search, max_pages=6):
    def run(cities):
        out, seen = [], set()
        for q in search:
            offset, total = 0, None
            for _ in range(max_pages):
                d = post_json(f"https://{host}/wday/cxs/{tenant}/{site}/jobs",
                              {"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": q})
                jobs = d.get("jobPostings", [])
                F.RAW[bank] = F.RAW.get(bank, 0) + len(jobs)
                for j in jobs:
                    path = j.get("externalPath", "")
                    jid = path.rsplit("_", 1)[-1] if "_" in path else path.rsplit("/", 1)[-1]
                    if jid in seen:
                        continue
                    seen.add(jid)
                    title = j.get("title", "")
                    city = city_of(f"{j.get('locationsText', '')} {path} {title}", cities)
                    k = keep(title, bank)
                    if city and k:
                        opened = workday_posted(j.get("postedOn"))
                        out.append(item(prefix, jid, bank, title, city, *k, f"https://{host}/{site}{path}", opened))
                offset += len(jobs)
                # Workday sends the real "total" only on the first page (later pages say 0):
                # reading it on every page stopped every Workday bank at 40 postings (fixed 2026-11-25)
                if total is None:
                    total = d.get("total") or 0
                if not jobs or offset >= total:
                    break
        return out
    return run


# ---------- Oracle HCM (same API as J.P. Morgan / Goldman Sachs) ----------

def lazard(cities):
    return F.oracle("icbpjb.fa.ocs.oraclecloud.com", "LazardStudentCareers", [""], cities, "Lazard", "laz",
                    "https://icbpjb.fa.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/LazardStudentCareers/job/{}",
                    lambda t: not OLD_YEAR.search(t))


# ---------- Citi — Eightfold, /api/pcsx is allowed by robots.txt ----------

def citi(cities):
    out, seen = [], set()
    for c in cities:
        start = 0
        for _ in range(5):
            d = F.get_json(f"https://citi.eightfold.ai/api/pcsx/search?domain=citi.com&query=2027&location={c}&start={start}")
            ps = (d.get("data") or {}).get("positions") or []
            F.RAW["Citi"] = F.RAW.get("Citi", 0) + len(ps)
            for p in ps:
                jid = p.get("displayJobId") or p.get("id")
                if jid in seen:
                    continue
                seen.add(jid)
                title = p.get("name", "")
                city = city_of(" ".join(p.get("locations") or []) + " " + title, cities)
                k = keep(title, "Citi")
                if city and k:
                    ts = p.get("postedTs") or p.get("creationTs")
                    opened = datetime.fromtimestamp(ts, timezone.utc).date().isoformat() if ts else ""
                    out.append(item("citi", jid, "Citi", title, city, *k,
                                    f"https://citi.eightfold.ai/careers/job/{p.get('id')}", opened))
            start += len(ps)
            if len(ps) < 10:
                break
    return out


# ---------- Radancy / TalentBrew sitemaps (search pages are disallowed on some of these sites) ----------

def radancy(host, bank, prefix):
    def run(cities):
        xml = get_text(f"https://{host}/sitemap.xml")
        locs = re.findall(r"<loc>([^<]+)</loc>", xml)
        subs = [u for u in locs if u.endswith(".xml")]
        for u in subs[:4]:
            locs += re.findall(r"<loc>([^<]+)</loc>", get_text(u))
        out, seen = [], set()
        F.RAW[bank] = len(locs)
        for u in locs:
            m = re.search(r"/jobs?/([^/]+)/([^/]+)/(?:\d+/)?(\d+)/?$", u)
            if not m or "/category/" in u:
                continue
            city_slug, slug, jid = m.groups()
            if jid in seen:
                continue
            seen.add(jid)
            title = re.sub(r"\s+", " ", slug.replace("-", " ")).strip().title()
            city = city_of(f"{city_slug} {slug}", cities)
            k = keep(title, bank)
            if city and k:
                out.append(item(prefix, jid, bank, title, city, *k, u))
        return out
    return run


# ---------- HSBC — Eightfold /api/apply (allowed by robots.txt) ----------

def eightfold_apply(host, domain, bank, prefix, queries):
    def run(cities):
        out, seen = [], set()
        for q in queries:
            d = F.get_json(f"https://{host}/api/apply/v2/jobs?domain={domain}&query={q}&start=0&num=100")
            F.RAW[bank] = F.RAW.get(bank, 0) + len(d.get("positions", []))
            for p in d.get("positions", []):
                jid = p.get("display_job_id") or p.get("id")
                if jid in seen:
                    continue
                seen.add(jid)
                title = p.get("name", "")
                city = city_of(f"{p.get('location', '')} {' '.join(p.get('locations') or [])} {title}", cities)
                k = keep(title, bank)
                if city and k:
                    ts = p.get("t_create")
                    opened = datetime.fromtimestamp(ts, timezone.utc).date().isoformat() if ts else ""
                    out.append(item(prefix, jid, bank, title, city, *k,
                                    p.get("canonicalPositionUrl") or f"https://{host}/careers/job/{p.get('id')}", opened))
        return out
    return run


# ---------- SAP SuccessFactors career site — public sitemap.xml (HSBC emerging talent, checked 2026-11-17) ----------

def sf_sitemap(host, bank, prefix):
    def run(cities):
        from urllib.parse import unquote
        locs = re.findall(r"<loc>([^<]+)</loc>", get_text(f"https://{host}/sitemap.xml"))
        F.RAW[bank] = F.RAW.get(bank, 0) + len(locs)
        out, seen = [], set()
        for u in locs:
            m = re.search(r"/job/([^/]+)/(\d+)/?$", u)
            if not m or m.group(2) in seen:
                continue
            seen.add(m.group(2))
            slug = unquote(m.group(1)).replace("-", " ")
            city = city_of(slug, cities)
            # slug = "<City> <Title> <postcode>": drop the leading city and a UK postcode at the end
            title = re.sub(r"\s[A-Z]{1,2}\d{1,2}[A-Z]?\s\d[A-Z]{2}$", "", slug)
            if city and title.lower().startswith(city.lower()):
                title = title[len(city):].strip()
            k = keep(title, bank)
            if city and k:
                out.append(item(prefix, m.group(2), bank, title, city, *k, u))
        return out
    return run


# ---------- Crédit Agricole CIB — official RSS feed of the latest offers ----------

def cacib(cities):
    out = []
    for lcid in ("2057", "1036"):  # English and French feeds
        x = get_text(f"https://jobs.ca-cib.com/handlers/offerRss.ashx?LCID={lcid}")
        its = re.findall(r"<item>(.*?)</item>", x, re.S)
        F.RAW["Crédit Agricole CIB"] = F.RAW.get("Crédit Agricole CIB", 0) + len(its)
        for it in its:
            g = lambda tag: re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(rf"<{tag}>(.*?)</{tag}>", it, re.S) or [None, ""])[1]).strip()
            title, link, cats = g("title"), g("link"), " ".join(re.findall(r"<category>(.*?)</category>", it))
            m = re.match(r"(\d{4}-\d+)\s*-\s*(.*)", title)
            jid, name = (m.group(1), m.group(2)) if m else (link.rsplit("/", 1)[-1], title)
            city = city_of(f"{cats} {name}", cities)
            # contract type lives in the categories ("Internship", "Stage", "VIE Programme"…)
            k = keep(f"{name} {'internship' if re.search(r'intern|stage', cats, re.I) else ''}", "Crédit Agricole CIB")
            if city and k and not any(o["id"] == f"cacib-{jid}" for o in out):
                try:
                    opened = datetime.strptime(g("pubDate")[:16], "%a, %d %b %Y").date().isoformat()
                except ValueError:
                    opened = ""
                out.append(item("cacib", jid, "Crédit Agricole CIB", name, city, *k, link, opened))
    return out


# ---------- Oleeo / tal.net job boards ----------
# robots.txt blocks AI crawlers (ClaudeBot, GPTBot…) but allows other agents with Crawl-delay 10.
# So: only this Python script reads them (Claude never does), 10 s between requests, public job board only.

def talnet(host, base, boards, bank, prefix):
    def run(cities):
        out, seen = [], set()
        for b in boards:
            time.sleep(10)  # Crawl-delay: 10
            h = get_text(f"https://{host}{base}/candidate/jobboard/vacancy/{b}/adv/")
            rows = re.findall(r'<a[^>]+class="subject"[^>]+href="([^"]+/opp/(\d+)[^"]*)"[^>]*>(.*?)</a>', h, re.S)
            F.RAW[bank] = F.RAW.get(bank, 0) + len(rows)
            for url, jid, title in re.findall(r'<a[^>]+class="subject"[^>]+href="([^"]+/opp/(\d+)[^"]*)"[^>]*>(.*?)</a>', h, re.S):
                if jid in seen:
                    continue
                seen.add(jid)
                title = html.unescape(re.sub(r"<[^>]+>|\s+", " ", title)).strip()
                city = city_of(title, cities)
                k = keep(title, bank)
                if city and k:
                    out.append(item(prefix, jid, bank, title, city, *k, url))
        return out
    return run


# ---------- Added 2026-11-19 (robots.txt checked that day, honest User-Agent) ----------

def rothschild(cities):
    """Students & graduates opportunities page: server-rendered cards (title, division tag, city).
    robots.txt only disallows ?taxonomy / search / vacancies?city filters: the plain list and ?page=N are allowed."""
    base = "https://www.rothschildandco.com/en/careers/students-and-graduates/opportunities/"
    card = re.compile(r'card-title">(.*?)</h3>.*?card-tag">(.*?)</span>.*?card-detail">(.*?)</li>.*?'
                      r'href="(/en/careers/students-and-graduates/opportunities/([^"/?]+)/)"', re.S)
    out, seen = [], set()
    for page in range(1, 6):  # all cards fit on one page today; follow ?page=N only while it brings new ones
        h = get_text(base if page == 1 else f"{base}?page={page}")
        cards = card.findall(h)
        fresh = [c for c in cards if c[4] not in seen]
        F.RAW["Rothschild & Co"] = F.RAW.get("Rothschild & Co", 0) + len(fresh)
        for title, tag, place, path, slug in fresh:
            seen.add(slug)
            title, tag, place = (html.unescape(re.sub(r"\s+", " ", x)).strip() for x in (title, tag, place))
            city = city_of(f"{place} {title}", cities)
            ty, area = F.classify_type(title), F.classify_area(title, tag) or "Investment Banking"  # tag "Global Advisory" = IB
            if "redburn" in title.lower() and area != "Research":  # Redburn = equities sales / execution
                area = "Sales & Trading"
            # "Work Experience Programme" = school / insight weeks, not internships
            if city and ty and not OLD_YEAR.search(title) and not re.search(r"work experience", title, re.I):
                out.append(item("roth", slug, "Rothschild & Co", title, city, ty, area, f"https://www.rothschildandco.com{path}"))
        if not fresh or f"?page={page + 1}" not in h:
            break
    return out


def susquehanna(cities):
    """careers.sig.com public jobs API (robots.txt: Allow /, crawl-delay 5). Gives the real posting date."""
    out, seen, page = [], set(), 1
    while page <= 5:
        time.sleep(5)  # crawl-delay: 5
        d = F.get_json(f"https://careers.sig.com/api/jobs?keywords=intern&page={page}&limit=100&internal=false")
        jobs = [j.get("data", j) for j in d.get("jobs", [])]
        F.RAW["Susquehanna"] = F.RAW.get("Susquehanna", 0) + len(jobs)
        for j in jobs:
            jid = str(j.get("slug") or j.get("req_id"))
            if jid in seen:
                continue
            seen.add(jid)
            title = j.get("title", "")
            city = city_of(f"{j.get('city', '')} {j.get('full_location', '')}", cities)
            k = keep(title, "Susquehanna")
            if city and k:
                out.append(item("sig", jid, "Susquehanna", title, city, *k,
                                f"https://careers.sig.com/jobs/{jid}?lang=en-us", (j.get("posted_date") or "")[:10]))
        if len(seen) >= (d.get("totalCount") or 0) or not jobs:
            break
        page += 1
    return out


def intesa(cities):
    """jobs.intesasanpaolo.com/sitemap.xml is the official feed of every open job (title "<role> (<city>, IT)").
    robots.txt allows it. One request a day."""
    x = get_text("https://jobs.intesasanpaolo.com/sitemap.xml")
    items = re.findall(r"<item>(.*?)</item>", x, re.S)
    F.RAW["Intesa Sanpaolo IMI CIB"] = len(items)
    out = []
    for it in items:
        g = lambda tag: html.unescape(re.sub(r"<!\[CDATA\[|\]\]>", "", (re.search(rf"<{tag}>(.*?)</{tag}>", it, re.S) or [None, ""])[1])).strip()
        full, link = g("title"), g("link")
        m = re.match(r"(.*)\(([^()]*)\)\s*$", full)
        title, place = (m.group(1).strip(), m.group(2)) if m else (full, "")
        jid = g("g:id") or (re.search(r"/(\d+)/?$", link) or [None, link])[1]
        city = city_of(f"{place} {title}", cities)
        k = keep(title, "Intesa Sanpaolo IMI CIB")
        if city and k:
            out.append(item("isp", jid, "Intesa Sanpaolo IMI CIB", title, city, *k, link))
    return out


def unicredit(cities):
    """careers.unicredit.eu (Avature): the official 'Internships' filtered list, linked from unicreditgroup.eu.
    robots.txt allows /*/jobsuche (only *qtvc= is disallowed)."""
    base = "https://careers.unicredit.eu/en_GB/jobsuche/SearchJobs/?7619=8516143&7619_format=6449&listFilterMode=1&jobRecordsPerPage=15"
    out, seen = [], set()
    for offset in range(0, 150, 15):  # the site serves 15 per page (≈90 internships, all countries): ≤10 requests
        h = get_text(base + (f"&jobOffset={offset}" if offset else ""))
        arts = re.split(r"<article", h)[1:]
        new = 0
        for a in arts:
            m = re.search(r'href="(https://careers\.unicredit\.eu/en_GB/jobsuche/JobDetail/(?:[^"]*/)?(\d+))"[^>]*>(.*?)</a>', a, re.S)
            if not m or m.group(2) in seen:
                continue
            seen.add(m.group(2))
            new += 1
            title = html.unescape(re.sub(r"<[^>]+>|\s+", " ", m.group(3))).strip()
            text = html.unescape(re.sub(r"<[^>]+>", " ", a))
            city = city_of(f"{title} {text}", cities)
            # the card's category ("Investment Banking Products", "Markets"…) helps the area
            ty = None if OLD_YEAR.search(title) else F.classify_type(title)
            if ty == "Summer Internship" and "summer" not in title.lower():
                ty = "Off-Cycle"  # Italian/German internships without "summer" are year-round stages
            area = F.classify_area(title, re.sub(r"\s+", " ", text))
            if city and ty and area:
                out.append(item("uc", m.group(2), "UniCredit", title, city, ty, area, m.group(1)))
        F.RAW["UniCredit"] = F.RAW.get("UniCredit", 0) + new
        if new == 0 or f"jobOffset={offset + 15}" not in h:
            break
    return out


def combine(bank, *parts):
    """Banks read from two sources: one source failing must not throw away the other (HSBC, 19/11/2026).
    The failure is still reported under the bank's name, so its positions are not marked Closed."""
    def run(cities):
        out = []
        for f in parts:
            try:
                out += f(cities)
            except Exception as e:
                F.PARTIAL_ERRORS.append(f"{bank} (una delle due fonti): {F.short_err(e)}")
        return out
    return run


FETCHERS = {
    "Rothschild & Co": rothschild,
    "Susquehanna": susquehanna,
    "Intesa Sanpaolo IMI CIB": intesa,
    "UniCredit": unicredit,
    "Bank of America": talnet("bankcampuscareers.tal.net", "/vx/lang-en-GB/mobile-0/brand-4", [1], "Bank of America", "bofa"),
    "Jefferies": talnet("jefferies.tal.net", "/vx/lang-en-GB/mobile-0/appcentre-ext/brand-4", [1, 2], "Jefferies", "jef"),
    # 2026-11-17: board 1 of Moelis/Evercore is "Events"; the student jobs are on these boards
    "Moelis & Co": talnet("moelis-careers.tal.net", "/vx/lang-en-GB/mobile-0/appcentre-ext/brand-4", [2], "Moelis & Co", "moe"),
    "Evercore": talnet("evercore.tal.net", "/vx/lang-en-GB/mobile-0/appcentre-ext/brand-6", [2], "Evercore", "evr"),
    "Nomura": talnet("nomuracampus.tal.net", "/vx/lang-en-GB/mobile-0/appcentre-ext/brand-4", [1, 2], "Nomura", "nom"),
    # Workday career sites, robots.txt allows them (checked 2026-11-17)
    "Deutsche Bank": workday("db.wd3.myworkdayjobs.com", "db", "DBWebsite", "Deutsche Bank", "db",
                             ["2027", "intern London", "intern Milano", "intern Zurich"], max_pages=4),
    "Houlihan Lokey": workday("hl.wd1.myworkdayjobs.com", "hl", "Campus", "Houlihan Lokey", "hl", [""]),
    "Blackstone": workday("blackstone.wd1.myworkdayjobs.com", "blackstone", "Blackstone_Campus_Careers", "Blackstone", "bx", [""]),
    "PJT Partners": workday("pjtpartners.wd1.myworkdayjobs.com", "pjtpartners", "Students", "PJT Partners", "pjt", [""]),
    "BBVA": workday("bbva.wd3.myworkdayjobs.com", "bbva", "BBVA", "BBVA", "bbva", ["intern", "becario", "prácticas"]),
    "Fidelity International": combine("Fidelity International",
        talnet("fidelityinternational.tal.net", "/vx/lang-en-GB/mobile-0/brand-5", [1], "Fidelity International", "fils"),
        workday("fil.wd3.myworkdayjobs.com", "fil", "001", "Fidelity International", "fil", ["intern"])),
    "Ardian": workday("ardian.wd103.myworkdayjobs.com", "ardian", "ArdianCareers", "Ardian", "ard", ["intern"]),
    "Lazard": lazard,
    "HSBC": combine("HSBC",
        eightfold_apply("portal.careers.hsbc.com", "hsbc.com", "HSBC", "hsbc", ["internship", "intern", "stage", "summer"]),
        sf_sitemap("apply.careers.hsbc.com", "HSBC", "hsbcet")),  # emerging-talent portal (UK programmes)
    "Crédit Agricole CIB": cacib,
    "Citi": citi,
    "Barclays": radancy("search.jobs.barclays", "Barclays", "barc"),
    "BlackRock": radancy("careers.blackrock.com", "BlackRock", "blk"),
    "Santander": radancy("www.santandercareers.com", "Santander", "san"),
}
