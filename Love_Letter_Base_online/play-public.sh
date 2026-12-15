#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8000}"
PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "Python 3 is required (set PYTHON to the Python 3 executable if needed)."
  exit 1
fi

if ! command -v cloudflared >/dev/null 2>&1; then
  if command -v brew >/dev/null 2>&1; then
    echo "cloudflared is not installed. Installing with Homebrew..."
    brew install cloudflared
  else
    echo "cloudflared is required. Install it from https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/ and run this script again."
    exit 1
  fi
fi

SERVER_LOG="$(mktemp "${TMPDIR:-/tmp}/love-letter-server.XXXXXX")"
TUNNEL_LOG="$(mktemp "${TMPDIR:-/tmp}/love-letter-tunnel.XXXXXX")"
SERVER_PID=""
TUNNEL_PID=""

cleanup() {
  status=$?
  trap - EXIT INT TERM
  if [ -n "$TUNNEL_PID" ]; then
    kill "$TUNNEL_PID" 2>/dev/null || true
  fi
  if [ -n "$SERVER_PID" ]; then
    kill "$SERVER_PID" 2>/dev/null || true
  fi
  rm -f "$SERVER_LOG" "$TUNNEL_LOG"
  exit "$status"
}
trap cleanup EXIT INT TERM

echo "Starting Love Letter web server on http://127.0.0.1:$PORT ..."
"$PYTHON" web_server.py --host 127.0.0.1 --port "$PORT" >"$SERVER_LOG" 2>&1 &
SERVER_PID=$!

ready=0
for _ in {1..50}; do
  if ! kill -0 "$SERVER_PID" 2>/dev/null; then
    echo "Web server exited unexpectedly:"
    cat "$SERVER_LOG"
    exit 1
  fi
  if curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 0.2
done

if [ "$ready" -ne 1 ]; then
  echo "Web server did not become ready:"
  cat "$SERVER_LOG"
  exit 1
fi

echo "Opening public tunnel..."
cloudflared tunnel --no-autoupdate --url "http://127.0.0.1:$PORT" >"$TUNNEL_LOG" 2>&1 &
TUNNEL_PID=$!

PUBLIC_URL=""
for _ in {1..120}; do
  if ! kill -0 "$TUNNEL_PID" 2>/dev/null; then
    echo "cloudflared exited unexpectedly:"
    cat "$TUNNEL_LOG"
    exit 1
  fi
  PUBLIC_URL="$(grep -Eo 'https://[a-zA-Z0-9.-]+\.trycloudflare\.com' "$TUNNEL_LOG" | head -n 1 || true)"
  if [ -n "$PUBLIC_URL" ]; then
    break
  fi
  sleep 0.25
done

if [ -z "$PUBLIC_URL" ]; then
  echo "Could not read the public URL from cloudflared:"
  cat "$TUNNEL_LOG"
  exit 1
fi

printf '\nPublic game link:\n  %s\n\n' "$PUBLIC_URL"
printf 'Share this link with your friends. Keep this terminal open while playing.\n'
printf 'Press Ctrl+C to stop the server and close the public link.\n\n'
wait "$TUNNEL_PID"
