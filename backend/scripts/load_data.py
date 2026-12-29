"""Download AdventureWorks and load it into PostgreSQL.

Usage (from the backend folder):
    python scripts/load_data.py
    python scripts/load_data.py --reset     # delete the tables and load again

Everything runs in one transaction, so a failed load leaves nothing behind.
The CSV clean-up is a Python version of update_csvs.rb from
https://github.com/lorint/AdventureWorks-for-Postgres (MIT licence).
"""

import argparse
import hashlib
import re
import sys
import time
import urllib.request
import zipfile

from common import DATA_DIR, SCHEMAS, connect

# Pinned to one commit so the script can never change under us.
SQL_URL = (
    "https://raw.githubusercontent.com/lorint/AdventureWorks-for-Postgres/"
    "b474991f0df1c4bf55ca4735eb0254ca0709eed2/install.sql"
)
SQL_SHA256 = "27f71c99365aa5f44dba5d3b7ca092a654fcf50e6931c4dbe96ba2a13f8b7e0e"
ZIP_URL = (
    "https://github.com/Microsoft/sql-server-samples/releases/download/"
    "adventureworks/AdventureWorks-oltp-install-script.zip"
)
ZIP_SHA256 = "58962e94ea386ef7cd3d8a08211bfd42a79d9b81bdd68fd4b6b0051de6c5bd42"

# Shorthand views (pe.p, sa.soh, ...) that would only confuse the LLM.
SHORTHAND_SCHEMAS = ["pe", "hr", "pr", "pu", "sa"]

# Custom types that install.sql creates in the public schema.
CUSTOM_TYPES = ["OrderNumber", "AccountNumber", "Flag", "NameStyle", "Name", "Phone"]

COPY_LINE = re.compile(r"^\\copy\s+(\S+)\s+FROM\s+'(?:\./)?([^']+)'\s+(.*?);?\s*$", re.I)


def download(url: str, filename: str, sha256: str):
    """Download a file once and check that it is exactly the one we tested."""
    path = DATA_DIR / filename
    if not path.exists():
        print(f"Downloading {filename} ...")
        temp = path.with_name(path.name + ".part")
        with urllib.request.urlopen(url, timeout=120) as response, temp.open("wb") as out:
            while chunk := response.read(1024 * 1024):
                out.write(chunk)
        temp.replace(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
        path.unlink()
        sys.exit(f"ERROR: {filename} is not the expected file. Run the script again.")
    return path


def clean_csv(raw: bytes) -> bytes:
    """Convert a SQL Server export into CSV that PostgreSQL can read."""
    text = raw.decode("utf-8")
    first_line = text.split("\n", 1)[0]
    text = text.removeprefix("\ufeff")

    if "+|" in first_line:
        return clean_pipe_csv(text).encode("utf-8")

    if "&|" in first_line or "\tE6100000010C" in first_line:
        text = text.replace('"', '""')
        text = text.replace("&|\r\n", "\n").replace("&|\n", "\n")
        text = text.replace("\tE6100000010C", "\t\\xE6100000010C")  # map coordinates
        text = text.replace("\r\n", "\n")
    return text.encode("utf-8")


def clean_pipe_csv(text: str) -> str:
    """Handle files that use +| between fields and &| between rows."""
    rows = []
    current = ""
    for line in re.findall(r"[^\n]*\n|[^\n]+$", text):
        line = line.replace("|474946383961", "|\\x474946383961")  # GIF images
        line = line.replace('"', '""')
        while (end := line.find("&|")) != -1:
            current += line[:end].strip(" \t\r\n\f\v")
            fields = [
                clean_field(field, position)
                for position, field in enumerate(current.split("+|"))
            ]
            rows.append("\t".join(fields) + "\n")
            current = ""
            line = line[end + 2 :]
        if line.strip():
            current += re.sub(r"\r?\n", r"\\n", line)
    return "".join(rows)


def clean_field(field: str, position: int) -> str:
    # PostgreSQL text cannot contain NUL characters.
    field = "00" if position == 0 and field == "\0" else field.replace("\0", "")
    if field.startswith("<") and field.endswith(">"):
        return f'"{field}"'
    if field[1:2] == "<" and field.endswith(">"):
        return f'"{field[1:]}"'
    return f'"{field}"' if "\t" in field else field


def split_script(script: str):
    """Yield ("sql", text) and ("copy", match) steps in the order they appear."""
    block = []
    for line in script.splitlines():
        if match := COPY_LINE.match(line):
            yield "sql", "\n".join(block)
            block = []
            yield "copy", match
        elif line.startswith(("\\", "SET CLIENT_ENCODING")):
            continue  # psql-only commands
        else:
            block.append(line)
    yield "sql", "\n".join(block)


def has_sql(text: str) -> bool:
    return bool(re.sub(r"--[^\n]*", "", text).strip())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="delete existing tables first")
    args = parser.parse_args()

    DATA_DIR.mkdir(exist_ok=True)
    script = download(SQL_URL, "install.sql", SQL_SHA256).read_text(encoding="utf-8")
    script = script.replace(
        "CREATE EXTENSION tablefunc", "CREATE EXTENSION IF NOT EXISTS tablefunc"
    )
    zip_path = download(ZIP_URL, "adventureworks.zip", ZIP_SHA256)

    started = time.perf_counter()
    with zipfile.ZipFile(zip_path) as archive, connect("ADMIN_DATABASE_URL") as conn:
        exists = conn.execute(
            "SELECT count(*) FROM pg_namespace WHERE nspname = ANY(%s)", (SCHEMAS,)
        ).fetchone()[0]
        if exists and not args.reset:
            sys.exit("The data is already loaded. Use --reset to delete it and load again.")
        if exists:
            print("Removing the existing tables ...")
            for schema in SCHEMAS:
                conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
            for name in CUSTOM_TYPES:
                conn.execute(f'DROP DOMAIN IF EXISTS public."{name}"')

        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")

        steps = list(split_script(script))
        total = sum(1 for kind, _ in steps if kind == "copy")
        done = 0
        for kind, step in steps:
            if kind == "sql":
                if has_sql(step):
                    conn.execute(step)
                continue
            table, filename, options = step.groups()
            done += 1
            print(f"[{done:2}/{total}] {table}", flush=True)
            data = clean_csv(archive.read(filename))
            with conn.cursor().copy(f"COPY {table} FROM STDIN {options}") as copy:
                for start in range(0, len(data), 256 * 1024):
                    copy.write(data[start : start + 256 * 1024])

        print("Finishing up ...")
        for schema in SHORTHAND_SCHEMAS:
            conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")

    # The load is saved at this point. Tidy up and measure the final size.
    with connect("ADMIN_DATABASE_URL", autocommit=True) as conn:
        conn.execute("VACUUM ANALYZE")
        tables = conn.execute(
            "SELECT count(*) FROM pg_tables WHERE schemaname = ANY(%s)", (SCHEMAS,)
        ).fetchone()[0]
        size = conn.execute(
            "SELECT pg_size_pretty(pg_database_size(current_database()))"
        ).fetchone()[0]

    print(f"Done: {tables} tables, {size}, {time.perf_counter() - started:.0f} seconds.")
    print("Next: python scripts/create_readonly_user.py")


if __name__ == "__main__":
    main()
