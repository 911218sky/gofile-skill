#!/usr/bin/env bash
# POST /accounts → print data.token
set -euo pipefail
curl -sS -X POST https://api.gofile.io/accounts \
  -H 'Content-Type: application/json' \
  -d '{}' | python3 -c '
import json, sys
j = json.load(sys.stdin)
if j.get("status") != "ok":
    raise SystemExit(j)
d = j["data"]
print(d["token"])
print("account_id=" + d["id"], file=sys.stderr)
print("rootFolder=" + d["rootFolder"], file=sys.stderr)
print("tier=" + d["tier"], file=sys.stderr)
'
