#!/usr/bin/env bash
# upload.sh <file> [folderId]  — env: GOFILE_TOKEN optional
# Verifies the MD5 GoFile returns against the local file; prints speed.
set -euo pipefail
FILE=${1:?usage: upload.sh <file> [folderId]}
FOLDER_ID=${2:-}
[[ -f $FILE ]]

SERVER=$(curl -sS https://api.gofile.io/servers | python3 -c '
import json, sys
print(json.load(sys.stdin)["data"]["servers"][0]["name"])
')
URL="https://${SERVER}.gofile.io/uploadFile"

args=(-sS --retry 3 --retry-delay 2 -F "file=@${FILE}")
[[ -n ${GOFILE_TOKEN:-} ]] && args+=(-H "Authorization: Bearer ${GOFILE_TOKEN}")
[[ -n $FOLDER_ID ]] && args+=(-F "folderId=${FOLDER_ID}")

LOCAL_MD5=$(md5sum "$FILE" | awk '{print $1}')
START=$(date +%s.%N)
RESP=$(curl "${args[@]}" "$URL")
END=$(date +%s.%N)

RESP="$RESP" LOCAL_MD5="$LOCAL_MD5" START="$START" END="$END" python3 -c '
import json, os, sys
j = json.loads(os.environ["RESP"])
if j.get("status") != "ok":
    raise SystemExit(j)
d = j["data"]
local = os.environ["LOCAL_MD5"].lower()
remote = (d.get("md5") or "").lower()
size = int(d.get("size") or 0)
dt = float(os.environ["END"]) - float(os.environ["START"])
print("status=ok")
print("downloadPage=" + str(d.get("downloadPage") or ""))
print("code=" + str(d.get("code") or ""))
print("fileName=" + str(d.get("name") or ""))
print("fileSize=" + str(d.get("size") or ""))
print("md5=" + local)
if dt > 0:
    print(f"speed_MBps={size/dt/1e6:.2f}")
if d.get("guestToken"):
    print("guestToken=" + d["guestToken"])
if d.get("parentFolder"):
    print("parentFolder=" + d["parentFolder"])
if remote and remote != local:
    print(f"MD5 MISMATCH: local={local} remote={remote}", file=sys.stderr)
    raise SystemExit(1)
if remote:
    print("md5_verified=yes")
'
