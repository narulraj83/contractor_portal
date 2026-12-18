"""Create backend/.env from .env.example with freshly generated secrets (idempotent)."""

from __future__ import annotations

import secrets
import sys
from pathlib import Path

from cryptography.fernet import Fernet

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    env, example = ROOT / ".env", ROOT / ".env.example"
    if env.exists():
        print(".env already exists - left unchanged.")
        return 0
    lines = []
    for line in example.read_text(encoding="utf-8").splitlines():
        if line.startswith("SECRET_KEY="):
            line = "SECRET_KEY=" + secrets.token_urlsafe(48)
        elif line.startswith("PII_ENCRYPTION_KEYS="):
            line = "PII_ENCRYPTION_KEYS=" + Fernet.generate_key().decode()
        lines.append(line)
    env.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Created .env with generated SECRET_KEY and PII_ENCRYPTION_KEYS. Back up the PII key.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
