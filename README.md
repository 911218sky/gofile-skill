# gofile-skill

GoFile agent skill: guest token, upload, quota, free-tier notes, full REST reference.

Author: [911218sky](https://github.com/911218sky) (Chiu Chun-Hsien)

```text
├── SKILL.md
├── api-reference.md
├── LICENSE
└── scripts/
    ├── create_guest_token.sh
    ├── upload.py
    ├── upload.sh
    └── quota.sh
```

```bash
chmod +x scripts/*.sh scripts/upload.py
export GOFILE_TOKEN=$(./scripts/create_guest_token.sh)
python3 scripts/upload.py ./file.bin
./scripts/quota.sh
```

MIT. Not affiliated with WOJTEK SAS / GoFile.
