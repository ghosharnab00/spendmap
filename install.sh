#!/bin/zsh
# Spend Map installer for macOS. Safe to run again.
#   ./install.sh                 set up and start
#   ./install.sh --app           also build a double-clickable "Spend Map.app" next to this folder
#   ./install.sh --autostart     also keep it running from login
#   ./install.sh --no-open       do not open the browser
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"
APP=0; AUTO=0; OPEN=1
for a in "$@"; do case "$a" in --app) APP=1;; --autostart) AUTO=1;; --no-open) OPEN=0;; -h|--help) sed -n '2,7p' "$0"; exit 0;; esac; done

say() { printf "\033[1m==>\033[0m %s\n" "$1"; }

[[ "$(uname)" == "Darwin" ]] || { echo "This installer is for macOS. On Linux run: python3 server.py"; exit 1; }

say "Checking Python 3"
if ! /usr/bin/python3 --version >/dev/null 2>&1; then
  echo "Python 3 is missing. Run: xcode-select --install   then run this installer again."; exit 1
fi
/usr/bin/python3 --version

say "Running the tests"
/usr/bin/python3 -I tests/test_sms_parser.py 2>&1 | tail -3

say "Creating your private data folder (never uploaded anywhere)"
mkdir -p data
chmod 700 data

ICLOUD="$HOME/Library/Mobile Documents/com~apple~CloudDocs"
if [[ -d "$ICLOUD" ]]; then
  say "Creating the iCloud Drive inbox for the iPhone Shortcut"
  mkdir -p "$ICLOUD/SpendMap"
  [[ -f "$ICLOUD/SpendMap/bank-sms.txt" ]] || : > "$ICLOUD/SpendMap/bank-sms.txt"
  echo "    $ICLOUD/SpendMap/bank-sms.txt"
else
  echo "    iCloud Drive is not turned on on this Mac. You can still paste SMS into the Setup tab."
fi

if [[ $APP -eq 1 ]]; then say "Building Spend Map.app"; ./make-app.sh; fi
if [[ $AUTO -eq 1 ]]; then say "Keeping Spend Map running from login"; ./install-autostart.sh; fi

if ! curl -s -m 1 http://127.0.0.1:8765/api/version >/dev/null; then
  say "Starting Spend Map"
  nohup /usr/bin/python3 server.py >> data/server.log 2>&1 &
  sleep 1.5
fi
say "Spend Map is running at http://127.0.0.1:8765"
[[ $OPEN -eq 1 ]] && open http://127.0.0.1:8765

cat <<MSG

Next: connect your iPhone (about 15 minutes, once).
  docs/iphone-shortcut.md

Optional:
  python3 server.py --set-password      turn on a login
  export ANTHROPIC_API_KEY=...           allow the optional Claude mode in the Ask tab (start the server from that shell)
MSG
