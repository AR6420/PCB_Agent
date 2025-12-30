"""
Setup wizard_base_schematics table in Supabase.
Run this script once to create the required table for storing base schematics.
"""

import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from supabase import create_client, Client
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def create_wizard_base_schematics_table():
    """Create the wizard_base_schematics table in Supabase."""

    # Get Supabase credentials from environment
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")

    if not url or not key:
        print("❌ Error: SUPABASE_URL and SUPABASE_KEY must be set in .env file")
        return False

    try:
        # Create Supabase client
        supabase: Client = create_client(url, key)
        print(f"✓ Connected to Supabase at {url}")

        # Read SQL schema
        schema_file = Path(__file__).parent.parent / "database" / "wizard_base_schematics.sql"

        if not schema_file.exists():
            print(f"❌ Error: Schema file not found at {schema_file}")
            return False

        with open(schema_file, 'r') as f:
            sql_schema = f.read()

        print(f"✓ Loaded schema from {schema_file}")

        # Execute SQL to create table
        # Note: Supabase Python client doesn't directly support DDL
        # You need to run this via Supabase SQL Editor or use direct PostgreSQL connection

        print("\n" + "="*80)
        print("NEXT STEP: Create the table manually in Supabase SQL Editor")
        print("="*80)
        print("\n1. Go to: https://rkvabzzhudhobpmqyyil.supabase.co/project/_/sql")
        print("2. Copy and paste the following SQL:\n")
        print(sql_schema)
        print("\n3. Click 'Run' to execute")
        print("\n" + "="*80)

        return True

    except Exception as e:
        print(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    print("Setting up wizard_base_schematics table...")
    success = create_wizard_base_schematics_table()

    if success:
        print("\n✅ Setup instructions displayed above")
        print("After creating the table, you can verify it with:")
        print("  SELECT * FROM wizard_base_schematics LIMIT 1;")
    else:
        print("\n❌ Setup failed")
        sys.exit(1)
