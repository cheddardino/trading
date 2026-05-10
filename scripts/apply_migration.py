"""
Helper script to apply the SQL migration to Supabase via the REST API.
Usage: python scripts/apply_migration.py
Requires SUPABASE_URL and SUPABASE_SERVICE_KEY in .env.
"""
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from optimizer.config import SUPABASE_URL, SUPABASE_KEY
from supabase import create_client

MIGRATION_FILE = Path(__file__).parent.parent / "migrations" / "001_initial_schema.sql"


def main() -> None:
    sql = MIGRATION_FILE.read_text()
    client = create_client(SUPABASE_URL, SUPABASE_KEY)

    # Supabase REST API does not expose raw SQL execution directly;
    # use the pg extension via rpc or the Supabase dashboard SQL editor.
    # This script prints instructions and the SQL for manual application.
    print("=" * 70)
    print("Apply the following SQL in your Supabase SQL Editor:")
    print("  https://app.supabase.com/project/<your-project>/sql")
    print("=" * 70)
    print(sql)
    print("=" * 70)
    print("Alternatively, use the Supabase CLI:")
    print("  supabase db push")


if __name__ == "__main__":
    main()
