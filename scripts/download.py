#!/usr/bin/env python3
"""Download files from a GoFile folder via the contents API.

Usage:
  download.py <code> <guestToken> [outdir]     # download all files in folder
  download.py --list <code> <guestToken>       # list only

How it works (verified 2026-12-02):
- The contents API needs a website token (WT), produced by the site's own
  `generateWT(token)` in https://gofile.io/js/wt.obf.js. The script fetches
  that JS fresh and runs it in a Node `vm` context with a fixed
  navigator (userAgent/language) — robust against salt/formula rotations.
  Requires `node` on PATH; without it, falls back to the last known
  pure-Python formula (may break when GoFile rotates the salt).
- GET https://api.gofile.io/contents/{code} with Authorization: Bearer,
  X-Website-Token: <wt>, X-BL: <language> and the same User-Agent used
  for the WT. Children carry `link` (direct download URL) and `md5`.
- The link serves the file bytes only with `Cookie: accountToken=<token>`.
- Downloads are MD5-verified against the listing.

Requires the guestToken returned at upload time (keep it!).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
LANG = "zh-TW"
FALLBACK_SALT = "12af056daca0b"
CHUNK = 1 << 20


def fetch(url: str, headers: dict | None = None) -> bytes:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def make_wt_node(token: str) -> str:
    """Run the site's generateWT in a Node vm context (always current)."""
    import subprocess
    import tempfile

    js = fetch("https://gofile.io/js/wt.obf.js")
    harness = (
        "const fs=require('fs'),vm=require('vm');"
        "const code=fs.readFileSync(process.argv[2],'utf8');"
        f"const ctx={{navigator:{{userAgent:{UA!r},language:{LANG!r}}},console}};"
        "ctx.window=ctx;vm.createContext(ctx);vm.runInContext(code,ctx);"
        f"console.log(ctx.generateWT({token!r}));"
    )
    with tempfile.NamedTemporaryFile("wb", suffix=".js", delete=False) as f:
        f.write(js)
        js_path = f.name
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as f:
        f.write(harness)
        harness_path = f.name
    out = subprocess.run(
        ["node", harness_path, js_path], capture_output=True, text=True, timeout=60
    )
    wt = out.stdout.strip().splitlines()[-1].strip() if out.stdout.strip() else ""
    if not re.fullmatch(r"[0-9a-f]{64}", wt):
        raise RuntimeError(f"node generateWT failed: {out.stderr[:200]}")
    return wt


def make_wt(token: str) -> str:
    try:
        return make_wt_node(token)
    except Exception:
        # Fallback: last known pure-Python formula (salt may have rotated).
        window = int(time.time()) // 14400
        raw = f"{UA}::{LANG}::{token}::{window}::{FALLBACK_SALT}"
        return hashlib.sha256(raw.encode()).hexdigest()


def list_contents(code: str, token: str) -> list[dict]:
    wt = make_wt(token)
    url = (
        f"https://api.gofile.io/contents/{code}"
        "?page=1&pageSize=1000&sortField=name&sortDirection=1"
    )
    data = json.loads(
        fetch(
            url,
            {
                "Authorization": f"Bearer {token}",
                "X-Website-Token": wt,
                "X-BL": LANG,
                "User-Agent": UA,
            },
        )
    )
    if data.get("status") != "ok":
        raise SystemExit(data)
    children = data["data"].get("children") or {}
    if isinstance(children, dict):
        children = list(children.values())
    return [c for c in children if c.get("type") == "file"]


def download_file(item: dict, token: str, outdir: Path) -> None:
    link = item["link"]
    name = item.get("name") or link.rsplit("/", 1)[-1]
    out = outdir / name
    req = urllib.request.Request(
        link, headers={"Cookie": f"accountToken={token}", "User-Agent": UA}
    )
    md5 = hashlib.md5()
    n = 0
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=120) as r, open(out, "wb") as f:
        while True:
            buf = r.read(CHUNK)
            if not buf:
                break
            md5.update(buf)
            f.write(buf)
            n += len(buf)
    dt = time.time() - t0
    remote = (item.get("md5") or "").lower()
    ok = "?" if not remote else ("yes" if md5.hexdigest() == remote else "NO")
    print(f"{name}: {n} bytes, {n/dt/1e6:.2f} MB/s, md5_verified={ok}")
    if ok == "NO":
        raise SystemExit(f"MD5 mismatch for {name}")


def main() -> int:
    args = sys.argv[1:]
    list_only = "--list" in args
    args = [a for a in args if a != "--list"]
    if len(args) < 2:
        print("usage: download.py [--list] <code> <guestToken> [outdir]", file=sys.stderr)
        return 2
    code, token = args[0], args[1]
    outdir = Path(args[2]) if len(args) > 2 else Path(".")
    files = list_contents(code, token)
    if list_only:
        for f in files:
            print(f"{f.get('name')}\t{f.get('size')}\t{f.get('md5')}")
        return 0
    outdir.mkdir(parents=True, exist_ok=True)
    for f in files:
        download_file(f, token, outdir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
