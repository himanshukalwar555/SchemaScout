"""Shared settings and helpers for the setup scripts."""

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BACKEND_DIR / ".env"
DATA_DIR = BACKEND_DIR / "data"

# The five AdventureWorks business schemas.
SCHEMAS = ["humanresources", "person", "production", "purchasing", "sales"]

# Tables the copilot must never read (password hashes, card numbers).
BLOCKED_TABLES = ["person.password", "sales.creditcard", "sales.personcreditcard"]


def get_url(name: str) -> str:
    """Read a connection string from .env, or exit with a clear message."""
    load_dotenv(ENV_FILE, override=True, encoding="utf-8-sig")
    url = os.getenv(name, "").strip()
    if not url:
        sys.exit(f"ERROR: {name} is empty. Set it in {ENV_FILE}")
    if not url.startswith(("postgresql://", "postgres://")):
        sys.exit(
            f"ERROR: {name} must start with postgresql:// "
            "(copy only the URL, without the word psql or any quotes)"
        )
    # Neon's "-pooler" host is for app traffic. Setup work needs a direct connection.
    return url.replace("-pooler.", ".", 1)


def connect(name: str, **kwargs) -> psycopg.Connection:
    """Open a connection, or exit with a clear message."""
    try:
        return psycopg.connect(
            get_url(name), connect_timeout=30, client_encoding="UTF8", **kwargs
        )
    except psycopg.OperationalError as exc:
        sys.exit(f"ERROR: could not connect using {name}:\n{exc}")
