"""
Quick script to create airguard_db database without needing psql CLI on PATH.
Reads credentials from .env or defaults to postgres superuser.
"""
import os
import sys
from urllib.parse import urlparse
from dotenv import load_dotenv

load_dotenv()

database_url = os.environ.get("DATABASE_URL", "postgresql+asyncpg://postgres:postgres@localhost:5432/airguard_db")

# Clean driver prefix for psycopg2 / asyncpg
url = database_url.replace("postgresql+asyncpg://", "postgresql://").replace("postgres://", "postgresql://")
parsed = urlparse(url)

user = parsed.username or "postgres"
password = parsed.password or ""
host = parsed.hostname or "localhost"
port = parsed.port or 5432
target_db = parsed.path.lstrip("/") or "airguard_db"

print(f"Connecting to PostgreSQL server at {host}:{port} as user '{user}'...")

try:
    import psycopg2
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT

    conn = psycopg2.connect(
        dbname="postgres",
        user=user,
        password=password,
        host=host,
        port=port,
    )
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()

    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (target_db,))
    exists = cur.fetchone()

    if exists:
        print(f"Database '{target_db}' already exists!")
    else:
        cur.execute(f'CREATE DATABASE "{target_db}"')
        print(f"SUCCESS: Database '{target_db}' created successfully!")

    cur.close()
    conn.close()

except psycopg2.OperationalError as e:
    err = str(e)
    if "Connection refused" in err or "Is the server running" in err:
        print("\nERROR: Could not connect to PostgreSQL on localhost:5432.")
        print("Possible causes:")
        print("  1. PostgreSQL service is not started. Start it from Windows Services (services.msc).")
        print("  2. PostgreSQL is not installed on your system.")
    elif "password authentication failed" in err:
        print(f"\nERROR: Password authentication failed for user '{user}'.")
        print("Please update the password in your .env file: DATABASE_URL=postgresql+asyncpg://postgres:YOUR_PASSWORD@localhost:5432/airguard_db")
    else:
        print(f"\nError: {e}")
    sys.exit(1)
except Exception as e:
    print(f"\nUnexpected error: {e}")
    sys.exit(1)
