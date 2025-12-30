#!/usr/bin/env python3
"""
Setup Supabase Database Schema for PCB Agent v2 Connection Wizard
This script initializes the database schema in Supabase.
"""

import os
import sys
import asyncio
from dotenv import load_dotenv
from supabase import create_client

# Add the parent directory to the path so we can import our modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Load environment variables
load_dotenv()

def read_schema_file():
    """Read the SQL schema file."""
    schema_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "database", "supabase_schema.sql")

    try:
        with open(schema_path, 'r') as f:
            return f.read()
    except FileNotFoundError:
        print(f"❌ Schema file not found: {schema_path}")
        return None

async def setup_supabase():
    """Set up Supabase database schema."""
    print("🚀 PCB Agent v2 - Supabase Setup")
    print("=" * 50)

    # Check environment variables
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_KEY")

    if not supabase_url or not supabase_key:
        print("❌ Missing Supabase credentials!")
        print("Please set SUPABASE_URL and SUPABASE_KEY in your .env file")
        return False

    print(f"🔗 Connecting to Supabase...")
    print(f"   URL: {supabase_url}")

    try:
        # Create Supabase client
        supabase = create_client(supabase_url, supabase_key)

        # Test connection
        print("🧪 Testing connection...")

        # Try a simple query to test the connection
        result = supabase.table("wizard_sessions").select("*").limit(1).execute()
        print("✅ Connection successful!")

        # Check if tables already exist
        try:
            existing_result = supabase.table("wizard_sessions").select("count", count="exact").limit(1).execute()
            if existing_result.count is not None:
                print("ℹ️ Tables already exist")
                print(f"   Current sessions: {existing_result.count}")

                response = input("Do you want to proceed anyway? This will recreate the schema. (y/N): ")
                if response.lower() != 'y':
                    print("⏹️ Setup cancelled")
                    return True
        except:
            print("📋 Tables don't exist yet - proceeding with setup")

        # Note: Direct SQL execution requires service role key
        # For now, we'll provide manual instructions
        schema_sql = read_schema_file()
        if not schema_sql:
            return False

        print("\n🔧 Database Schema Setup Instructions:")
        print("=" * 50)
        print("1. Go to your Supabase dashboard: https://app.supabase.com/")
        print(f"2. Navigate to your project: {supabase_url}")
        print("3. Go to SQL Editor")
        print("4. Copy and execute the following SQL schema:")
        print("\n" + "=" * 50)
        print("SQL SCHEMA TO EXECUTE:")
        print("=" * 50)
        print(schema_sql)
        print("=" * 50)

        print("\n✅ Manual setup instructions provided!")
        print("After executing the schema, the Connection Wizard will use persistent storage.")

        return True

    except Exception as e:
        print(f"❌ Error setting up Supabase: {e}")
        return False

async def verify_setup():
    """Verify that the setup was successful."""
    print("\n🔍 Verifying Setup...")

    try:
        supabase_url = os.getenv("SUPABASE_URL")
        supabase_key = os.getenv("SUPABASE_KEY")
        supabase = create_client(supabase_url, supabase_key)

        # Test each table
        tables_to_test = [
            "wizard_sessions",
            "wizard_connections",
            "finalized_connections",
            "session_activity",
            "ai_suggestions_cache"
        ]

        for table in tables_to_test:
            try:
                result = supabase.table(table).select("count", count="exact").limit(1).execute()
                print(f"   ✅ {table}: {result.count} records")
            except Exception as e:
                print(f"   ❌ {table}: {e}")

        # Test our service layer
        print("\n🧪 Testing Service Layer...")
        from app.services.supabase_service import supabase_service

        health = await supabase_service.health_check()
        if health["status"] == "healthy":
            print("   ✅ Supabase service healthy")
        else:
            print(f"   ❌ Supabase service: {health['message']}")

        return True

    except Exception as e:
        print(f"❌ Verification failed: {e}")
        return False

def main():
    """Main setup function."""
    if "--verify" in sys.argv:
        success = asyncio.run(verify_setup())
    else:
        success = asyncio.run(setup_supabase())

    if success:
        print("\n🎉 Setup completed successfully!")
        print("The Connection Wizard can now use persistent storage.")
    else:
        print("\n💥 Setup failed!")
        print("Please check the error messages above.")

    return 0 if success else 1

if __name__ == "__main__":
    exit(main())