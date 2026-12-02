---
name: gofile
description: >-
  GoFile uploads, guest tokens, quotas, free-tier limits, and the full REST API.
  Use when the user mentions GoFile, gofile.io, downloadPage, uploadfile, or
  sharing files via GoFile.
---

# gofile

Ship files with GoFile only. Do not use Litterbox, catbox, 0x0, Pixeldrain, file.io, or transfer.sh.

| Path | Role |
|------|------|
| [api-reference.md](./api-reference.md) | Endpoints, params, response shapes |
| [scripts/create_guest_token.sh](./scripts/create_guest_token.sh) | Create guest → `token` |
| [scripts/upload.py](./scripts/upload.py) | Upload (streaming, UTF-8 / CJK names, MD5-verified) |
| [scripts/upload.sh](./scripts/upload.sh) | Upload via curl (MD5-verified) |
| [scripts/download.py](./scripts/download.py) | Download a folder's files (WT + contents API, MD5-verified) |
| [scripts/quota.sh](./scripts/quota.sh) | Storage + 30-day `ipTraffic` |

Docs: https://gofile.io/api (beta).

## Workflow

```bash
chmod +x scripts/*.sh scripts/upload.py
TOKEN=$(./scripts/create_guest_token.sh)
export GOFILE_TOKEN="$TOKEN"
python3 scripts/upload.py /path/to/file
./scripts/quota.sh
```

Always report: `downloadPage`, `code`, `name`, `size`.

## Guest token

```http
POST https://api.gofile.io/accounts
Content-Type: application/json

{}
```

Save `data.token`. Reuse it. Never `resettoken` a guest (new token is emailed nowhere → account lost).

## Upload

```http
GET https://api.gofile.io/servers          → data.servers[0].name
POST https://{name}.gofile.io/uploadFile
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

Fields: `file` (required), `folderId` (optional).

No token → guest is auto-created; response may include `guestToken` and
`parentFolder` — **keep both**: to put several files under ONE download
link, upload the first file, then pass its `parentFolder` as `folderId`
(and the `guestToken` as token) for the rest.

The response includes `md5` — always verify it against the local file
(both scripts do). Measured speed with curl: 11–15 MB/s single stream.

### Filenames

UTF-8 multipart works. Windows curl often corrupts CJK names → use `upload.py` (`filename` + `filename*=UTF-8''…`). `upload.py` streams the file (constant memory), retries, and verifies MD5.

### Large files

```bash
tar czf out.tar.gz file
split -b 100m -d -a 3 out.tar.gz out.tar.gz.part
```

Upload each `part000`, `part001`, … Receiver: `cat …part* > out.tar.gz && tar xzf out.tar.gz`.

## Free tier (observed)

| Limit | Value |
|-------|-------|
| File size | No published hard cap |
| Traffic | ~100 GB / 30 days, by **egress IP** (`ipTraffic`) |
| Idle expiry | ~10 days; downloads refresh |
| Contents | ~10,000 |

New guest ≠ new traffic budget. Same IP shares the same `ipTraffic`.

## Quota

```http
GET /accounts/getid
GET /accounts/{id}
```

- Storage: `data.statsCurrent.storage`
- Traffic: sum `data.ipTraffic` over last 30 calendar days; compare to `100000000000`
- No `remainingTraffic` field

## Download

Give the user `downloadPage` (`https://gofile.io/d/{code}`) for manual
downloads. For scripted downloads (verified 2026-12-02, no browser):

```bash
python3 scripts/download.py <code> <guestToken> [outdir]
python3 scripts/download.py --list <code> <guestToken>
```

How it works: the contents API needs a website token (WT) from the site's
own `generateWT()` in `https://gofile.io/js/wt.obf.js`. The script fetches
that JS fresh and runs it in a Node `vm` context (requires `node` on PATH;
falls back to the last known pure-Python formula). Call
`GET /contents/{code}` with `Authorization: Bearer`, `X-Website-Token`,
`X-BL`, and the same User-Agent; each child has a `link` and `md5`. Fetch
`link` with `Cookie: accountToken=<guestToken>` for the raw bytes.
Downloads are MD5-verified. Measured: single stream ~15 MB/s, two files
in parallel ≥27 MB/s aggregate.

## Auth & errors

Prefer `Authorization: Bearer <token>`. Also accepted: `?token=` (GET) or `"token"` in JSON body (non-GET).

Branch on JSON `status`, not HTTP alone. Common: `error-token`, `error-rateLimit`, `error-limits`, `error-notPremium`, `error-notFound`.

## Full API

See [api-reference.md](./api-reference.md).

## License

MIT — Chiu Chun-Hsien (911218sky).
