#!/bin/zsh
# Create "Control Room.app" on the Desktop: opens the page in its own Chrome window (Safari if Chrome is missing).
# Usage: zsh setup/make_app.sh https://claude.ai/artifact/<ID>
set -e
URL="$1"
[[ "$URL" == https://claude.ai/* ]] || { echo "Uso: zsh setup/make_app.sh https://claude.ai/artifact/<ID>"; exit 1; }
if [[ -d "/Applications/Google Chrome.app" ]]; then
  CMD="open -na \\\"Google Chrome\\\" --args --app=$URL --window-size=1280,860"
else
  CMD="open -a Safari $URL"
fi
TMP=$(mktemp -d)
osacompile -o "$TMP/Control Room.app" -e "do shell script \"$CMD\""
xattr -cr "$TMP/Control Room.app"
rm -rf "$HOME/Desktop/Control Room.app"
ditto "$TMP/Control Room.app" "$HOME/Desktop/Control Room.app"
echo "Creata ~/Desktop/Control Room.app"
