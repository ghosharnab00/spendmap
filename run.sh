#!/bin/zsh
# Start Spend Map in the foreground (the launcher app keeps it alive) and open the browser.
cd "$(dirname "$0")"
mkdir -p data
if curl -s -m 1 http://127.0.0.1:8765/api/version >/dev/null; then
  open http://127.0.0.1:8765
  exit 0
fi
(sleep 2; open http://127.0.0.1:8765) &
exec /usr/bin/python3 server.py >> data/server.log 2>&1
