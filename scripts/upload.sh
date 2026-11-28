#!/usr/bin/env bash
# upload.sh <file> [folderId]  — env: GOFILE_TOKEN optional
set -euo pipefail
FILE=${1:?usage: upload.sh <file> [folderId]}
FOLDER_ID=${2:-}
[[ -f $FILE ]]

SERVER=$(curl -sS https://api.gofile.io/servers | python3 -c '
import json, sys
print(json.load(sys.stdin)["data"]["servers"][0]["name"])
')
URL="https://${SERVER}.gofile.io/uploadFile"

args=(-sS -F "file=@${FILE}")
[[ -n ${GOFILE_TOKEN:-} ]] && args+=(-H "Authorization: Bearer ${GOFILE_TOKEN}")
[[ -n $FOLDER_ID ]] && args+=(-F "folderId=${FOLDER_ID}")

curl "${args[@]}" "$URL" | python3 -c '
import json, sys
j = json.load(sys.stdin)
if j.get("status") != "ok":
    raise SystemExit(j)
d = j["data"]
print("status=ok")
print("downloadPage=" + str(d.get("downloadPage") or ""))
print("code=" + str(d.get("code") or ""))
print("fileName=" + str(d.get("name") or ""))
print("fileSize=" + str(d.get("size") or ""))
if d.get("guestToken"):
    print("guestToken=" + d["guestToken"])
if d.get("parentFolder"):
    print("parentFolder=" + d["parentFolder"])
'
