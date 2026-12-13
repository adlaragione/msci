#!/bin/zsh
# Install the daily job. Usage: zsh setup/install_schedule.sh 09 00
#
# Why a small "runner" app: macOS protects the Desktop folder, and a script started by launchd
# cannot read it ("can't open input file"). The runner app lives outside the Desktop and is the one
# that gets permission ("ControlRoom Runner" → Desktop folder, asked once), instead of giving
# Full Disk Access to zsh or Terminal.
set -e
H=$((10#${1:-9})); M=$((10#${2:-0}))
ROOT="${0:A:h:h}"
chmod +x "$ROOT/03_Ricerca_Giornaliera/run_daily.sh"

APPDIR="$HOME/Library/Application Support/ControlRoom"
APP="$APPDIR/ControlRoom Runner.app"
mkdir -p "$APPDIR"
rm -rf "$APP"
osacompile -o "$APP" -e "do shell script \"/bin/zsh \" & quoted form of \"$ROOT/03_Ricerca_Giornaliera/run_daily.sh\""
# Run in the background without a Dock icon
/usr/libexec/PlistBuddy -c "Add :LSUIElement bool true" "$APP/Contents/Info.plist" 2>/dev/null || true
/usr/libexec/PlistBuddy -c "Set :CFBundleIdentifier com.controlroom.runner" "$APP/Contents/Info.plist" 2>/dev/null \
  || /usr/libexec/PlistBuddy -c "Add :CFBundleIdentifier string com.controlroom.runner" "$APP/Contents/Info.plist"
xattr -cr "$APP"
codesign --force --deep -s - "$APP" 2>/dev/null || true

P="$HOME/Library/LaunchAgents/com.controlroom.daily.plist"
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$P" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.controlroom.daily</string>
  <key>ProgramArguments</key><array><string>/usr/bin/open</string><string>-g</string><string>-j</string><string>$APP</string></array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>$H</integer><key>Minute</key><integer>$M</integer></dict>
  <key>StandardErrorPath</key><string>$APPDIR/launchd.err</string>
</dict></plist>
EOF
launchctl unload "$P" 2>/dev/null || true
launchctl load "$P"
printf "Job giornaliero attivo alle %02d:%02d — %s\n" $H $M "$(launchctl list | grep com.controlroom.daily)"
echo "Prima volta: lancia a mano l'app e consenti l'accesso alla Scrivania →  open \"$APP\""
