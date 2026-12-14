#!/bin/sh
# Create and delete only a fresh, uniquely named demo stack.
set -eu
cd "$(dirname "$0")/.."
project="dgtest$(python3 -c 'import secrets;print(secrets.token_hex(7))')"
stack() { docker compose -p "$project" -f compose.yaml "$@"; }
trap 'stack down --volumes --timeout 3' EXIT
stack build setup
stack up -d --wait gateway
ip=$(stack exec -T fixture python -c 'import socket;print(socket.gethostbyname(socket.gethostname()))')
stack run --rm --no-deps agent python server_lab.py probe --ip "$ip"
stack exec -T fixture python -c 'from pathlib import Path; assert Path("/vault/lab/receipts").read_text().splitlines()==["forecast"];print("Verified exactly one receipt at the fixture")'
stack exec -T gateway python server.py status --root /state/server
