"""Application settings, read from environment variables or .env."""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env", encoding="utf-8-sig")

READONLY_DATABASE_URL = os.getenv("READONLY_DATABASE_URL", "").strip()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.5-flash-lite"

# Paid-tier price in USD per 1M tokens for gemini-3.5-flash-lite. The free tier
# costs nothing; this shows what each query would cost in production.
# Update both numbers if you change GEMINI_MODEL.
INPUT_PRICE_PER_MILLION = 0.30
OUTPUT_PRICE_PER_MILLION = 2.50

MAX_ROWS = 200
STATEMENT_TIMEOUT_MS = 10_000
LLM_TIMEOUT_MS = 30_000

ALLOWED_SCHEMAS = {"humanresources", "person", "production", "purchasing", "sales"}
BLOCKED_TABLES = {"person.password", "sales.creditcard", "sales.personcreditcard"}

# Fixed prompt context: the same tables are sent for every question.
CORE_TABLES = [
    "sales.salesorderheader",
    "sales.salesorderdetail",
    "sales.customer",
    "sales.store",
    "sales.salesterritory",
    "sales.salesperson",
    "production.product",
    "production.productsubcategory",
    "production.productcategory",
    "person.person",
    "humanresources.employee",
    "humanresources.department",
    "purchasing.vendor",
]
