#!/bin/bash
# Starts the API (with the background jobs), waits until it answers, then starts the web app.
# If either one stops, the container stops too, so the host restarts it.
set -u
export PUBLIC_APP_URL="${PUBLIC_APP_URL:-${RENDER_EXTERNAL_URL:-http://localhost:${PORT:-10000}}}"
trap 'kill $(jobs -p) 2>/dev/null' EXIT
trap 'exit 0' TERM INT

cd /app/backend
python -m app.scripts.serve_all &
api=$!
# A bash built-in, not a Python or Node one-liner: starting those every second would eat the
# tenth of a CPU that the API needs to start.
until (exec 3<>/dev/tcp/127.0.0.1/8000) 2>/dev/null; do
  kill -0 "$api" 2>/dev/null || { echo "The API stopped during start-up; see the error above." >&2; exit 1; }
  sleep 1
done

cd /app/web
PORT="${PORT:-10000}" HOSTNAME=0.0.0.0 node server.js &
wait -n
echo "A process stopped; shutting down so the host restarts the app." >&2
exit 1
