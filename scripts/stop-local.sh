#!/bin/sh
# Stop the server started by run-local.sh.
ROOT=$(cd "$(dirname "$0")/.." && pwd)
PIDFILE="$ROOT/tmp/local-server.pid"
[ -f "$PIDFILE" ] || { echo "Not running."; exit 0; }
PID=$(cat "$PIDFILE")
# uv may run uvicorn as a child: stop children first
pkill -P "$PID" 2>/dev/null || true
kill "$PID" 2>/dev/null || true
rm -f "$PIDFILE"
echo "Stopped."
