#!/usr/bin/env python3
"""Control Room — when does each bank publish? (added 2026-11-19, no network, no Claude tokens)

Reads data/first_seen.json (written by fetch_feeds.py) and the feed_<date>.json files, and prints per bank:
  - how many postings appeared after the first week of data (the first week is "everything already open")
  - on which weekday they appeared
  - delay between the real publication date (`opened`, when the site gives it) and our first sighting

  python3 publish_stats.py
"""
import json
import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
DAYS = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]


def main():
    fs = json.loads((DATA / "first_seen.json").read_text())
    info = {}
    for f in sorted(DATA.glob("feed_*.json")):
        for p in json.loads(f.read_text()):
            info.setdefault(p["id"], p)
            if p.get("opened") and not info[p["id"]].get("opened"):
                info[p["id"]]["opened"] = p["opened"]
    start = date.fromisoformat(min(v[:10] for v in fs.values()))
    warmup = start + timedelta(days=7)  # postings seen in the first week were mostly already open
    per_bank, lags = defaultdict(Counter), defaultdict(list)
    for pid, seen in fs.items():
        p = info.get(pid)
        if not p:
            continue
        d = date.fromisoformat(seen[:10])
        if d >= warmup:
            per_bank[p["bank"]][DAYS[d.weekday()]] += 1
        # delay only for postings found after the warm-up: older ones were open before we started
        if d >= warmup and len(p.get("opened") or "") == 10:
            lag = (d - date.fromisoformat(p["opened"])).days
            if lag >= 0:
                lags[p["bank"]].append(lag)
    print(f"Dati dal {start}; 'nuove' contate dal {warmup} (prima settimana = annunci già aperti)\n")
    for bank in sorted(set(per_bank) | set(lags)):
        c, l = per_bank.get(bank, Counter()), lags.get(bank, [])
        days = " ".join(f"{k}={c[k]}" for k in DAYS if c[k]) or "-"
        lag = f"ritardo mediano {statistics.median(l):.0f} gg su {len(l)}" if l else "data di pubblicazione non disponibile"
        print(f"{bank:26} nuove={sum(c.values()):3}  giorni: {days:30}  {lag}")


if __name__ == "__main__":
    main()
