#!/bin/zsh
# Control Room — wake the Mac before the morning run (added 2026-11-22, owner's request).
# Run once in Terminal:  sudo zsh setup/wake_schedule.sh
# Only ONE repeating wake, 08:58 every day (owner's choice: no 16:58 wake; the 17:00 run happens if the Mac is awake).
# Remove it: sudo pmset repeat cancel
if [[ $EUID -ne 0 ]]; then echo "Serve sudo: sudo zsh setup/wake_schedule.sh"; exit 1; fi
pmset repeat wakeorpoweron MTWRFSU 08:58:00
echo "Risveglio impostato: ogni giorno alle 08:58."
pmset -g sched | head -4
