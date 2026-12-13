#!/usr/bin/env python3
"""Send the daily Control Room alert as an iMessage to the owner's OWN number (Messages app on this Mac).

Usage: send_imessage.py <today.json> [--dry-run]
Same input as send_mail.py. Goes only to config/settings.json → "imessage" (the owner's own handle).
"""
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

SETTINGS = json.loads((Path(__file__).resolve().parent.parent / "config" / "settings.json").read_text())
TO = SETTINGS["imessage"]  # the owner's own number: never anyone else's


def days_left(p):
    try:
        return (date.fromisoformat(p.get("deadline") or "") - date.today()).days
    except ValueError:
        return None


def build(data):
    new, open_ = data.get("new", []), data.get("open", [])
    d = date.fromisoformat(data.get("date") or date.today().isoformat())
    lines = [f"Control Room · {d.day}/{d.month}: {len(new)} nuov{'a' if len(new) == 1 else 'e'} · {len(open_) + len(new)} aperte"]
    for p in new[:12]:
        cv = f" · CV {int(p['cv']):02d}" if p.get("cv") else ""
        lines.append(f"• {p.get('bank')} – {p.get('title', '')[:70]} ({p.get('location')}, {p.get('type')}){cv}")
    if len(new) > 12:
        lines.append(f"…e altre {len(new) - 12}")
    due = sorted((p for p in new + open_ if (days_left(p) is not None and 0 <= days_left(p) <= 7)), key=days_left)
    if due:
        lines.append(f"Scadono entro 7 giorni: {len(due)}")
        for p in due[:5]:
            lines.append(f"⏰ {p.get('bank')} – {p.get('title', '')[:60]} ({days_left(p)} gg)")
    try:  # same "check by hand" list as the email (added 2026-11-26)
        import send_mail
        manual = send_mail.manual_checks(data)
    except Exception:
        manual = []
    if manual:
        lines.append("⚠️ Da controllare a mano: " + ", ".join(dict.fromkeys(m["bank"] for m in manual)))
    if data.get("control_room"):
        lines.append(data["control_room"])
    return "\n".join(lines)


def send(text):
    q = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
    script = f'''
tell application "Messages"
  set svc to 1st account whose service type = iMessage
  send "{q(text)}" to participant "{q(TO)}" of svc
end tell'''
    subprocess.run(["osascript", "-e", script], check=True)


if __name__ == "__main__":
    text = build(json.load(open(sys.argv[1])))
    if "--dry-run" in sys.argv:
        print(text)
    else:
        send(text)
        print("iMessage inviato a", TO)
