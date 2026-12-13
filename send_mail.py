#!/usr/bin/env python3
"""Send the daily Control Room email through Apple Mail.

Usage: send_mail.py <positions.json> [--to addr] [--dry-run]
positions.json: {"date": "YYYY-MM-DD", "new": [...], "open": [...], "control_room": url}
each position: {bank, title, location, type, area, deadline, url, cv}
"""
import html
import json
import subprocess
import sys
from datetime import date

from pathlib import Path

# The owner's personal address, set during setup in config/settings.json. Mail goes only from and to it.
SETTINGS = json.loads((Path(__file__).resolve().parent.parent / "config" / "settings.json").read_text())
FROM = SETTINGS["email"]
# Gmail often files a message you send to yourself only under "Sent". The "+controlroom" alias is still
# the owner's own mailbox, but Gmail delivers it to the Inbox like any incoming message.
_local, _domain = FROM.split("@")
ALIAS = f"{_local}+controlroom@{_domain}"
TO = ALIAS
OWN = {FROM.lower(), ALIAS.lower()}

MONTHS = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
          "agosto", "settembre", "ottobre", "novembre", "dicembre"]
DAYS = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]


def it_date(iso):
    d = date.fromisoformat(iso)
    return f"{DAYS[d.weekday()]} {d.day} {MONTHS[d.month - 1]} {d.year}"


def row(p):
    e = html.escape
    title = e(p.get("title", ""))
    if p.get("url"):
        title = f'<a href="{e(p["url"])}" style="color:#111;text-decoration:none">{title}</a>'
    today = date.today()
    age = None
    if p.get("opened"):
        try:
            age = (today - date.fromisoformat(p["opened"])).days
        except ValueError:
            pass
    left = None
    try:
        left = (date.fromisoformat(p.get("deadline") or "") - today).days
    except ValueError:
        pass
    bits = ["pubbl. n.d." if age is None else ("pubblicata oggi" if age == 0 else f"pubblicata {age} gg fa")]
    if left is not None and left >= 0:
        bits.append(f"mancano {left} gg")
    elif p.get("deadline") == "rolling":
        bits.append("rolling")
    bits += [x for x in [p.get("location"), p.get("type")] if x]
    meta = " · ".join(e(x) for x in bits)
    cv = f' · CV {int(p["cv"]):02d}' if p.get("cv") else ""
    # Box edge: bright green when fresh, fading with age; red when closing within 7 days
    if left is not None and 0 <= left <= 7:
        edge = "#b3261e"
    elif age is None or age > 35:
        edge = "#d9d7d1"
    else:
        edge = ["#00c853", "#66dd98", "#a6ebc2", "#d4f5e1"][0 if age <= 3 else 1 if age <= 10 else 2 if age <= 21 else 3]
    return (
        f'<tr><td style="padding:10px 12px;border:2px solid {edge};display:block;margin-top:8px">'
        f'<div style="font:700 11px Arial,sans-serif;letter-spacing:.12em;text-transform:uppercase;color:#4a4a48">{e(p.get("bank",""))}</div>'
        f'<div style="font:700 17px Georgia,serif;margin:2px 0">{title}</div>'
        f'<div style="font:13px Arial,sans-serif;color:#4a4a48">{meta}{cv}</div>'
        "</td></tr>"
    )


def section(label, items, empty, color="#111"):
    head = (f'<div style="font:700 12px Arial,sans-serif;letter-spacing:.16em;text-transform:uppercase;'
            f'color:{color};border-bottom:2px solid {color};padding-bottom:6px;margin-top:28px">'
            f'{label} ({len(items)})</div>')
    if not items:
        return head + f'<p style="font:italic 15px Georgia,serif;color:#4a4a48">{empty}</p>'
    return head + '<table width="100%" cellpadding="0" cellspacing="0">' + "".join(row(p) for p in items) + "</table>"


KIT = Path(__file__).resolve().parent.parent


def _reason(msg):
    """Python reader error -> short Italian reason."""
    import re
    if "HTTP 403" in msg:
        return "il sito blocca il lettore automatico (403)"
    if "HTTP 429" in msg:
        return "troppe richieste, il sito ha rifiutato (429)"
    m = re.search(r"curl exit (\d+)", msg)
    if m:
        return {"28": "il sito non ha risposto in tempo (timeout)", "6": "sito non raggiungibile (DNS)",
                "7": "sito non raggiungibile", "60": "certificato SSL non verificato",
                "35": "errore di connessione sicura"}.get(m.group(1), f"errore di rete (curl {m.group(1)})")
    m = re.search(r"HTTP (\d+)", msg)
    if m:
        return f"il sito ha risposto con errore {m.group(1)}"
    return "errore del lettore automatico"


def manual_checks(data):
    """What must be checked by hand today: Python readers that failed (read straight from
    04_Ricerca_Python/data/delta_<date>.json, so it never depends on Claude) plus what Claude lists in
    data["manual"] ({bank, reason, url, title?}) for the banks it searches on the web. Added 2026-11-26."""
    d = data.get("date") or date.today().isoformat()
    try:
        links = json.loads((KIT / "config" / "careers_links.json").read_text())
    except (OSError, ValueError):
        links = {}
    data_dir = KIT / "04_Ricerca_Python" / "data"
    out, seen = [], set()
    try:
        errors = json.loads((data_dir / f"delta_{d}.json").read_text()).get("errors", [])
    except (OSError, ValueError):
        errors = []
    older = sorted(f for f in data_dir.glob("delta_*.json") if f.stem[6:] < d)[::-1]
    for e in errors:
        if "nessun lettore" in e:
            continue  # web-search banks: Claude reports them in data["manual"] when its search was not enough
        head, _, msg = e.partition(": ")
        partial = "(una delle due fonti)" in head
        bank = head.replace(" (una delle due fonti)", "").strip()
        streak = 1
        for f in older:  # consecutive earlier days with the same bank failing
            try:
                errs = json.loads(f.read_text()).get("errors", [])
            except (OSError, ValueError):
                break
            if any(x.startswith(bank) and "nessun lettore" not in x for x in errs):
                streak += 1
            else:
                break
        reason = _reason(msg)
        if partial:
            reason = "una parte degli annunci non è stata letta: " + reason
        if streak > 1:
            reason += f" · da {streak} giorni"
        out.append({"bank": bank, "reason": reason, "url": links.get(bank, "")})
        seen.add(bank)
    for m in data.get("manual", []) or []:
        if not isinstance(m, dict) or not m.get("bank"):
            continue
        out.append({"bank": m["bank"], "reason": m.get("reason") or "da verificare a mano",
                    "url": m.get("url") or links.get(m["bank"], ""), "title": m.get("title", "")})
    return out


def manual_section(items):
    e = html.escape
    color = "#b26a00"
    head = (f'<div style="font:700 12px Arial,sans-serif;letter-spacing:.16em;text-transform:uppercase;'
            f'color:{color};border-bottom:2px solid {color};padding-bottom:6px;margin-top:28px">'
            f'Da controllare a mano ({len(items)})</div>')
    if not items:
        return head + '<p style="font:italic 15px Georgia,serif;color:#4a4a48">Oggi tutte le fonti hanno funzionato.</p>'
    rows = []
    for m in items:
        name = e(m["bank"]) + (f" – {e(m['title'])}" if m.get("title") else "")
        link = (f' · <a href="{e(m["url"])}" style="color:#0274b6">apri il sito</a>' if m.get("url") else "")
        rows.append(f'<li style="margin:6px 0"><b>{name}</b>: {e(m["reason"])}{link}</li>')
    return (head + '<p style="font:13px Arial,sans-serif;color:#4a4a48;margin:8px 0 0">Queste fonti oggi non sono state '
            'lette (o non è stato possibile verificarle): guardale tu sul sito ufficiale.</p>'
            '<ul style="font:14px Arial,sans-serif;padding-left:18px;margin:6px 0">' + "".join(rows) + "</ul>")


def build(data):
    d = data.get("date") or date.today().isoformat()
    body = (
        '<div style="max-width:620px;margin:0 auto;padding:16px;color:#111;background:#fff">'
        '<div style="border-top:3px double #111;border-bottom:1px solid #111;padding:14px 0 10px;text-align:center">'
        '<div style="font:900 40px Georgia,\'Times New Roman\',serif;line-height:1">Control Room</div>'
        '<div style="font:700 11px Arial,sans-serif;letter-spacing:.2em;text-transform:uppercase;margin-top:6px">Application Research</div>'
        f'<div style="font:italic 13px Georgia,serif;color:#4a4a48;margin-top:4px">{it_date(d)}</div></div>'
        + section("Nuove posizioni", data.get("new", []), "Nessuna nuova posizione oggi.", "#b3261e")
        + manual_section(manual_checks(data))
        + section("Ancora aperte", data.get("open", []), "Nessuna posizione aperta con i tuoi filtri.")
    )
    if data.get("control_room"):
        body += (f'<p style="font:13px Arial,sans-serif;margin-top:24px"><a href="{html.escape(data["control_room"])}" '
                 'style="color:#0274b6">Apri la Control Room →</a></p>')
    body += "</div>"
    n = len(data.get("new", []))
    subject = f"Control Room · {n} nuov{'a' if n == 1 else 'e'} posizion{'e' if n == 1 else 'i'} · {it_date(d)}"
    return subject, body


def send(subject, body, to):
    # Hard rule: only the owner's own personal address, never anyone else's or a work account.
    if to.lower() not in OWN:
        sys.exit(f"refused: this email may only go to {FROM} (or {ALIAS})")

    def q(s):
        return s.replace("\\", "\\\\").replace('"', '\\"')
    # Full "Name <address>" form: Mail matches it to the right account. If Mail still picks another
    # account (it silently falls back to the default one, e.g. iCloud), refuse to send instead.
    sender = f'{SETTINGS.get("name") or FROM} <{FROM}>'
    script = f'''
tell application "Mail"
  set m to make new outgoing message with properties {{subject:"{q(subject)}", sender:"{q(sender)}", visible:false}}
  if (sender of m) does not contain "{q(FROM)}" then
    delete m
    error "mittente sbagliato: Mail non usa {q(FROM)}"
  end if
  tell m to make new to recipient at end of to recipients with properties {{address:"{q(to)}"}}
  set html content of m to "{q(body)}"
  send m
end tell'''
    subprocess.run(["osascript", "-e", script], check=True)


if __name__ == "__main__":
    args = sys.argv[1:]
    to = TO
    if "--to" in args:
        to = args[args.index("--to") + 1]
    data = json.load(open(args[0]))
    subject, body = build(data)
    if "--dry-run" in args:
        open(args[0] + ".html", "w").write(body)
        print(subject)
    else:
        send(subject, body, to)
        print("sent:", subject)
