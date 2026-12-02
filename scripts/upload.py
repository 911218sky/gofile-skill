#!/usr/bin/env python3
"""Upload to GoFile (streaming, UTF-8 filenames, MD5-verified).

Usage: upload.py <file> [folderId]
Env:   GOFILE_TOKEN (optional; a guest token is auto-created without one)

Improvements over the original:
- Streams the file in 1 MiB chunks (no whole-file RAM copy).
- Random multipart boundary.
- Timeout + 3 attempts with backoff.
- Computes the local MD5 while streaming and verifies it against the
  `md5` field GoFile returns; exits non-zero on mismatch.
- Prints upload speed.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import mimetypes
import os
import secrets
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

CHUNK = 1 << 20
TIMEOUT = 120
ATTEMPTS = 3


def get_server() -> str:
    with urllib.request.urlopen("https://api.gofile.io/servers", timeout=30) as r:
        j = json.load(r)
    if j.get("status") != "ok":
        raise SystemExit(j)
    return j["data"]["servers"][0]["name"]


def upload_once(path: Path, folder_id: str, token: str) -> dict:
    server = get_server()
    host = f"{server}.gofile.io"
    filename = path.name
    mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    ascii_name = filename.encode("ascii", "replace").decode("ascii").replace("?", "_")
    star = "UTF-8''" + urllib.parse.quote(filename, safe="")
    boundary = "----gofileBoundary" + secrets.token_hex(12)

    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; '
        f'filename="{ascii_name}"; filename*={star}\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode()
    tail = b""
    if folder_id:
        tail += (
            f"\r\n--{boundary}\r\n"
            f'Content-Disposition: form-data; name="folderId"\r\n\r\n'
            f"{folder_id}"
        ).encode()
    tail += f"\r\n--{boundary}--\r\n".encode()

    size = path.stat().st_size
    total = len(head) + size + len(tail)

    conn = http.client.HTTPSConnection(host, timeout=TIMEOUT)
    conn.putrequest("POST", "/uploadFile")
    conn.putheader("Content-Type", f"multipart/form-data; boundary={boundary}")
    conn.putheader("Content-Length", str(total))
    if token:
        conn.putheader("Authorization", f"Bearer {token}")
    conn.endheaders()

    md5 = hashlib.md5()
    t0 = time.time()
    conn.send(head)
    with open(path, "rb") as f:
        while True:
            buf = f.read(CHUNK)
            if not buf:
                break
            md5.update(buf)
            conn.send(buf)
    conn.send(tail)
    dt = time.time() - t0

    resp = conn.getresponse()
    payload = json.loads(resp.read().decode("utf-8", "replace"))
    conn.close()
    if payload.get("status") != "ok":
        raise SystemExit(payload)
    d = payload["data"]
    d["_local_md5"] = md5.hexdigest()
    d["_speed_Bps"] = size / dt if dt > 0 else 0
    return d


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: upload.py <file> [folderId]", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    if not path.is_file():
        raise SystemExit(f"not a file: {path}")
    folder_id = sys.argv[2] if len(sys.argv) > 2 else ""
    token = os.environ.get("GOFILE_TOKEN", "").strip()

    last_err: Exception | None = None
    for attempt in range(1, ATTEMPTS + 1):
        try:
            d = upload_once(path, folder_id, token)
            break
        except SystemExit:
            raise
        except Exception as e:  # network hiccup → retry
            last_err = e
            print(f"attempt {attempt} failed: {e}", file=sys.stderr)
            time.sleep(2 * attempt)
    else:
        raise SystemExit(f"upload failed after {ATTEMPTS} attempts: {last_err}")

    remote_md5 = (d.get("md5") or "").lower()
    local_md5 = d["_local_md5"]
    print("status=ok")
    print("downloadPage=" + str(d.get("downloadPage") or ""))
    print("code=" + str(d.get("code") or ""))
    print("fileName=" + str(d.get("name") or ""))
    print("fileSize=" + str(d.get("size") or ""))
    print("md5=" + local_md5)
    print(f"speed_MBps={d['_speed_Bps'] / 1e6:.2f}")
    if d.get("guestToken"):
        print("guestToken=" + d["guestToken"])
    if d.get("parentFolder"):
        print("parentFolder=" + d["parentFolder"])
    if remote_md5 and remote_md5 != local_md5:
        print(f"MD5 MISMATCH: local={local_md5} remote={remote_md5}", file=sys.stderr)
        return 1
    if remote_md5:
        print("md5_verified=yes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
