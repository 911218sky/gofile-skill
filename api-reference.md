# GoFile API reference

Source: https://gofile.io/api (beta). Guide: [SKILL.md](./SKILL.md).

Base: `https://api.gofile.io` (uploads use `upload.gofile.io` / regional hosts).  
All responses:

```json
{ "status": "ok", "data": { } }
```

or `{ "status": "error-…" }`. Branch on `status`.

## Auth

| Method | Form |
|--------|------|
| Header (preferred) | `Authorization: Bearer <token>` |
| Query (GET only) | `?token=<token>` |
| JSON body (non-GET) | `"token": "<token>"` |

Premium-badged routes need Premium. Upload / createFolder / update / delete / accounts work for guests.

Timestamps are Unix seconds. Content ids are UUIDs; folders/files also have a share `code` (8 chars new, 6 legacy). Mutations need UUID; `GET /contents/{id}` accepts UUID or code.

## Errors

| status | HTTP | Meaning |
|--------|------|---------|
| `error-token` | 401 | Missing / bad token |
| `error-accountId` | 403 | accountId ≠ token account |
| `error-notPremium` | 401 | Premium required |
| `error-rateLimit` | 429 | Back off |
| `error-limits` | 403 | Storage / content quota |
| `error-notFound` | 404 | Unknown / inaccessible content |
| `error-owner` / `error-notOwner` | 401 | Not owner |
| `error-field` / `error-*` | 400 | Validation (`error-contentsId`, …) |

Rate limits: per IP and per account; values unpublished. Abuse may ban the IP.

## Account tree

Each account has a permanent `rootFolder`. Everything lives under it. Root cannot be deleted, moved, or expired.

## Server discovery

```http
GET https://api.gofile.io/servers
```

Use `data.servers[0].name` → `https://{name}.gofile.io/uploadFile`.

---

## Upload

### `POST https://{server}.gofile.io/uploadFile`

`multipart/form-data`. Not on `api.gofile.io`. Get `{server}` from
`GET /servers` (`data.servers[0].name`). The response `data` includes `md5`
— always verify it against the local file. (The legacy host
`upload.gofile.io/uploadfile` exists in older docs; the regional form above
is the tested one.)

### Download (scripted, verified 2026-12-02)

`GET /contents/{code}` needs a website token (WT):

- WT is produced by `generateWT(token)` in `https://gofile.io/js/wt.obf.js`
  (obfuscated; salt/formula rotate). Run it in a Node `vm` context with a
  fixed `navigator` {userAgent, language} — see `scripts/download.py`.
  A pure-Python equivalent existed (`sha256(UA::lang::token::floor(now/14400)::salt)`)
  but the salt rotates, so prefer executing the JS.
- Headers: `Authorization: Bearer <guestToken>`, `X-Website-Token: <wt>`,
  `X-BL: <language>`, and the **same** `User-Agent` used in the WT.
- Each child file carries `link`
  (`https://{server}.gofile.io/download/web/{fileId}/{url-encoded name}`)
  and `md5`.
- Fetch `link` with `Cookie: accountToken=<guestToken>` to get the raw
  bytes; without the cookie it redirects to the HTML download page.
- Working implementation: `scripts/download.py`.

| Param | Type | Required | Notes |
|-------|------|----------|-------|
| `file` | file | yes | |
| `folderId` | string | no | Destination UUID; omit → new public folder at root |
| `token` | string | no | Or Bearer header; omit → new guest + `guestToken` in response |

Free: max ~10,000 contents (`error-limits` past that).

Regional hosts (same path `/uploadfile`):

| Host | Region |
|------|--------|
| `upload.gofile.io` | Auto |
| `upload-eu-par.gofile.io` | EU Paris |
| `upload-na-phx.gofile.io` | NA Phoenix |
| `upload-na-nyc.gofile.io` | NA NYC |
| `upload-ap-sgp.gofile.io` | AP Singapore |
| `upload-ap-hkg.gofile.io` | AP Hong Kong |
| `upload-ap-tyo.gofile.io` | AP Tokyo |
| `upload-ap-syd.gofile.io` | AP Sydney |
| `upload-sa-sao.gofile.io` | SA São Paulo |

```bash
curl -X POST https://upload.gofile.io/uploadfile \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@report.pdf" \
  -F "folderId=$FOLDER_ID"
```

```json
{
  "status": "ok",
  "data": {
    "id": "…",
    "type": "file",
    "name": "report.pdf",
    "parentFolder": "…",
    "parentFolderCode": "x7k2p9Qm",
    "downloadPage": "https://gofile.io/d/x7k2p9Qm",
    "code": "Qp9w8eR7",
    "size": 2481621,
    "md5": "…",
    "mimetype": "application/pdf",
    "createTime": 1754512800,
    "modTime": 1754512800,
    "servers": ["store-1"]
  }
}
```

---

## Contents

### `POST /contents/createFolder`

| Param | Type | Required | Notes |
|-------|------|----------|-------|
| `parentFolderId` | string | yes | Parent UUID |
| `folderName` | string | no | Auto-name if omitted |
| `public` | boolean | no | Inherit parent if omitted; `code` returned when shareable |

```bash
curl -X POST https://api.gofile.io/contents/createFolder \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"parentFolderId":"…","folderName":"Invoices","public":true}'
```

```json
{
  "status": "ok",
  "data": {
    "id": "…", "type": "folder", "name": "Invoices",
    "parentFolder": "…", "code": "k41xz7Qm",
    "createTime": 1754512800, "modTime": 1754512800
  }
}
```

### `GET /contents/{contentId}` · Premium

UUID or share code. Folder → metadata + children; file → file payload.

| Param | Type | Required | Notes |
|-------|------|----------|-------|
| `contentId` | path | yes | UUID or code |
| `password` | query | no | SHA-256 of folder password |
| `page` / `pageSize` | query | no | Pagination; totals in `metadata` |
| `sortField` | query | no | `createTime` (default), `name`, `size`, `downloads`, `mimetype` |
| `sortDirection` | query | no | `1` asc, `-1` desc (default) |
| `contentFilter` | query | no | Substring on names/tags |
| `maxdepth` | query | no | 1–16, default 1 |

```json
{
  "status": "ok",
  "data": {
    "id": "…", "type": "folder", "name": "Invoices", "code": "x7k2p9",
    "public": true, "isOwner": true, "childrenCount": 1,
    "children": {
      "…": {
        "id": "…", "type": "file", "name": "report.pdf", "size": 2481621,
        "link": "https://store-1.gofile.io/download/web/…/report.pdf"
      }
    }
  },
  "metadata": { "page": 1, "pageSize": 100, "totalCount": 1, "totalPages": 1, "hasNextPage": false }
}
```

### `PUT /contents/{contentId}/update`

One attribute per call. `contentId` must be UUID.

| Param | Type | Required | Notes |
|-------|------|----------|-------|
| `attribute` | string | yes | See table |
| `attributeValue` | mixed | yes | Empty clears removable attrs |
| `deleteAfterExpiry` | boolean | no | With `expiry` only (Premium) |

| attribute | Applies to | Value |
|-----------|------------|-------|
| `name` | file/folder | ≤255 chars |
| `description` | folder | markdown, ≤2000; empty clears |
| `tags` | file/folder | comma-separated; empty clears |
| `public` | folder | `true` / `false` |
| `password` | folder | 4–100 chars; empty clears. Readers send SHA-256 hex |
| `expiry` | folder | Unix ts; empty clears. Guest: deletes tree. Not on root |
| `modTime` | file/folder | Unix ts |

```bash
curl -X PUT https://api.gofile.io/contents/$ID/update \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"attribute":"tags","attributeValue":"invoices,2026"}'
```

### `DELETE /contents`

Recursive. Recycle bin (if enabled) first; else permanent. Root/bin protected.

| Param | Type | Required | Notes |
|-------|------|----------|-------|
| `contentsId` | string | yes | Comma-separated UUIDs |

```bash
curl -X DELETE https://api.gofile.io/contents \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"contentsId":"uuid1,uuid2"}'
```

```json
{ "status": "ok", "data": {} }
```

### `POST /contents/copy` · Premium

| Param | Type | Required | Notes |
|-------|------|----------|-------|
| `contentsId` | string | yes | Comma-separated UUIDs |
| `folderId` | string | yes | Destination |
| `password` | string | no | SHA-256 if protected |

### `PUT /contents/move` · Premium

| Param | Type | Required | Notes |
|-------|------|----------|-------|
| `contentsId` | string | yes | Comma-separated UUIDs |
| `folderId` | string | yes | Destination |

### `POST /contents/import` · Premium

Copy shared content into your root.

| Param | Type | Required | Notes |
|-------|------|----------|-------|
| `contentsId` | string | yes | Comma-separated UUIDs |
| `password` | string | no | SHA-256 if protected |

```json
{
  "status": "ok",
  "data": {
    "old-uuid": { "status": "ok", "data": { "id": "new-uuid" } }
  }
}
```

### `GET /contents/search` · Premium

Recursive name/tag substring match. Keys = content UUIDs.

| Param | Type | Required | Notes |
|-------|------|----------|-------|
| `contentId` | query | yes | Folder UUID or code |
| `searchedString` | query | yes | |
| `password` | query | no | SHA-256 |
| `createTimeFrom` / `createTimeTo` | query | no | Unix ts |

---

## Direct links · Premium

Bypass download page (file = raw; folder = ZIP). Max 100 links per content.

### `POST /contents/{contentId}/directlinks`

| Param | Type | Required | Notes |
|-------|------|----------|-------|
| `expireTime` | int | no | Unix ts; omit = never |
| `sourceIpsAllowed` | string[] | no | IPv4 allowlist |
| `domainsAllowed` | string[] | no | Referer allow |
| `domainsBlocked` | string[] | no | Referer block |
| `auth` | string[] | no | `"user:pass"` basic auth |

```json
{
  "status": "ok",
  "data": {
    "id": "…",
    "directLink": "https://store.gofile.io/download/direct/…/report.pdf",
    "expireTime": 1786051200,
    "sourceIpsAllowed": ["203.0.113.10"],
    "domainsAllowed": [],
    "domainsBlocked": [],
    "auth": []
  }
}
```

### `PUT /contents/{contentId}/directlinks/{directLinkId}`

PATCH-like: omitted fields keep current value. Clear lists with `[]`. Never-expire: `expireTime: 4102444800`.

### `DELETE /contents/{contentId}/directlinks/{directLinkId}`

Removes the link only.

```json
{ "status": "ok", "data": {} }
```

---

## Accounts

### `POST /accounts`

No auth. Empty body → guest + `token`. With `email` → standard account; sign-in link emailed.

| Param | Type | Required | Notes |
|-------|------|----------|-------|
| `email` | string | no | Omit for guest |

```bash
curl -X POST https://api.gofile.io/accounts \
  -H "Content-Type: application/json" -d '{}'
```

```json
{
  "status": "ok",
  "data": {
    "id": "…",
    "rootFolder": "…",
    "tier": "guest",
    "token": "…"
  }
}
```

### `GET /accounts/getid`

```json
{
  "status": "ok",
  "data": { "id": "…", "email": "…", "tier": "guest" }
}
```

### `GET /accounts/{accountId}`

Must match token (`error-accountId` otherwise). Includes `rootFolder`, `statsCurrent`, and often nested `ipTraffic`.

```json
{
  "status": "ok",
  "data": {
    "id": "…",
    "tier": "guest",
    "token": "…",
    "rootFolder": "…",
    "createTime": 1719856800,
    "statsCurrent": { "storage": 2481621, "fileCount": 1, "folderCount": 2 }
  }
}
```

### `POST /accounts/{accountId}/resettoken`

Invalidates token immediately; new token emailed. **Do not use on guests** — no inbox, account unrecoverable.

```json
{ "status": "ok", "data": {} }
```
