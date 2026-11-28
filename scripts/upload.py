#!/usr/bin/env python3
"""Upload to GoFile with UTF-8 multipart filenames.

Usage: upload.py <file> [folderId]
Env: GOFILE_TOKEN (optional)
"""
from __future__ import annotations

import json
import mimetypes
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path


def die(msg: object) -> None:
    raise SystemExit(msg)


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: upload.py <file> [folderId]", file=sys.stderr)
        return 2

    path = Path(sys.argv[1])
    if not path.is_file():
        die(f"not a file: {path}")

    folder_id = sys.argv[2] if len(sys.argv) > 2 else ""
    token = os.environ.get("GOFILE_TOKEN", "").strip()

    servers = json.load(urllib.request.urlopen("https://api.gofile.io/servers"))
    if servers.get("status") != "ok":
        die(servers)
    server = servers["data"]["servers"][0]["name"]
    url = f"https://{server}.gofile.io/uploadFile"

    filename = path.name
    mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    ascii_name = filename.encode("ascii", "replace").decode("ascii").replace("?", "_")
    star = "UTF-8''" + urllib.parse.quote(filename, safe="")
    disposition = (
        f'form-data; name="file"; filename="{ascii_name}"; filename*={star}'
    )

    boundary = "----gofileBoundary7MA4YWxkTrZu0gW"
    body = bytearray()
    raw = path.read_bytes()

    def add(headers: str, data: bytes) -> None:
        body.extend(f"--{boundary}\r\n".encode())
        body.extend(headers.encode())
        body.extend(b"\r\n\r\n")
        body.extend(data)
        body.extend(b"\r\n")

    add(f"Content-Disposition: {disposition}\r\nContent-Type: {mime}", raw)
    if folder_id:
        add('Content-Disposition: form-data; name="folderId"', folder_id.encode())
    body.extend(f"--{boundary}--\r\n".encode())

    req = urllib.request.Request(url, data=bytes(body), method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    if token:
        req.add_header("Authorization", f"Bearer {token}")

    with urllib.request.urlopen(req) as resp:
        payload = json.load(resp)
    if payload.get("status") != "ok":
        die(payload)

    d = payload["data"]
    print("status=ok")
    print("downloadPage=" + str(d.get("downloadPage") or ""))
    print("code=" + str(d.get("code") or ""))
    print("fileName=" + str(d.get("name") or ""))
    print("fileSize=" + str(d.get("size") or ""))
    if d.get("guestToken"):
        print("guestToken=" + d["guestToken"])
    if d.get("parentFolder"):
        print("parentFolder=" + d["parentFolder"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
