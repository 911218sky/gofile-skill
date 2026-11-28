#!/usr/bin/env bash
# Requires GOFILE_TOKEN — prints storage + last-30-day ipTraffic
set -euo pipefail
TOKEN=${GOFILE_TOKEN:?set GOFILE_TOKEN}

ID=$(curl -sS https://api.gofile.io/accounts/getid \
  -H "Authorization: Bearer ${TOKEN}" | python3 -c '
import json, sys
print(json.load(sys.stdin)["data"]["id"])
')

curl -sS "https://api.gofile.io/accounts/${ID}" \
  -H "Authorization: Bearer ${TOKEN}" | python3 -c '
import json, sys
from datetime import date, timedelta
j = json.load(sys.stdin)
if j.get("status") != "ok":
    raise SystemExit(j)
d = j["data"]
s = d.get("statsCurrent") or {}
print("tier=" + str(d.get("tier")))
print("account_id=" + str(d.get("id")))
print("storage_bytes=" + str(s.get("storage")))
print("fileCount=" + str(s.get("fileCount")))
print("folderCount=" + str(s.get("folderCount")))
ip = d.get("ipTraffic") or {}
total = 0
end = date.today()
for i in range(30):
    day = end - timedelta(days=i)
    v = ((ip.get(str(day.year)) or {}).get(str(day.month)) or {}).get(str(day.day))
    if isinstance(v, (int, float)):
        total += v
print("ipTraffic_last30_bytes=" + str(total))
print("free_traffic_cap_ref_bytes=100000000000")
'
