#!/bin/zsh
# Daily Control Room job — started by launchd (com.controlroom.daily) at the time chosen during setup.
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
ROOT="${0:A:h:h}"  # the kit folder, wherever it lives
LOG="$ROOT/05_Dati_e_Log"
cd "$ROOT" || exit 1
TODAY=$(date +%F)
# Slots: morning run (before 15:00) and afternoon run (from 15:00, launchd 17:00). Both read the bank sites (owner's choice, 2026-11-19).
if (( $(date +%H) >= 15 )); then SLOT_START="$TODAY 15:00:00"; else SLOT_START="$TODAY 00:00:00"; fi
done_today() { awk -v s="$SLOT_START" -v d="$TODAY" 'index($0,d)==1 { t=substr($0,1,19); sub(/T/," ",t); if (t>=s) f=1 } END{exit !f}' "$LOG/run.log" 2>/dev/null; }
done_today && exit 0   # this slot already done (Mac woke up twice)
# Keep the Mac awake for up to 60 minutes: at 9:00 it is often in a short "dark wake" and would go back to sleep mid-run
caffeinate -i -t 3600 &!
# 1. Free part: read the banks' public feeds (no Claude tokens) — at most TWICE a day (REGOLE_DI_USO §2).
#    The afternoon run overwrites feed_<today>.json / delta_<today>.json with fresh data.
python3 "$ROOT/04_Ricerca_Python/fetch_feeds.py" >> "$LOG/python.log" 2>&1
# 2. Claude: update the Control Room page and send the email
# Only a --bg session has the Artifact tools (claude -p does not). Right after the Mac wakes, the
# session can be killed during start-up (seen 2026-11-16: "SIGKILL before init"), so: wait for the
# network, launch, check it is still alive after 2 minutes, retry up to 3 times. The script then waits
# for the run.log line, so the Runner app (and caffeinate) stay alive until the job is done.
for i in {1..30}; do curl -s -o /dev/null -m 5 https://claude.ai && break; sleep 10; done
for attempt in 1 2 3; do
  echo "$(date '+%F %T') start (attempt $attempt)" >> "$LOG/launch.log"
  OUT=$(claude --bg --permission-mode auto "$(cat "$ROOT/03_Ricerca_Giornaliera/daily_prompt.md")" 2>&1)
  echo "$OUT" >> "$LOG/launch.log"
  SID=$(echo "$OUT" | sed -n 's/.*backgrounded · \([0-9a-f]*\).*/\1/p' | head -1)
  sleep 120
  done_today && exit 0
  if [[ -n "$SID" ]] && claude agents --json 2>/dev/null | grep -q "$SID"; then
    # alive: wait (max 40 min) for the job to write today's line in run.log
    for j in {1..80}; do done_today && exit 0; sleep 30; done
    echo "$(date '+%F %T') session $SID still running after 40 min" >> "$LOG/launch.log"; exit 0
  fi
  echo "$(date '+%F %T') session ${SID:-?} died at start-up, retrying" >> "$LOG/launch.log"
  sleep 60
done
echo "$(date '+%F %T') FAILED: 3 attempts, no run today" >> "$LOG/launch.log"
