"""
Investigate Supabase database records for Connection Wizard workflow
to verify data integrity and find where wizard_session_id is being lost.
"""

import asyncio
from datetime import datetime, timedelta
from app.services.supabase_service import get_supabase_client
from supabase import Client
import json

async def investigate_wizard_records():
    """Query Supabase database for wizard workflow records."""
    print("=" * 80)
    print("SUPABASE DATABASE INVESTIGATION - Connection Wizard Workflow")
    print("=" * 80)
    
    # Get Supabase client
    try:
        supabase: Client = get_supabase_client()
        print("✅ Supabase client initialized successfully")
    except Exception as e:
        print(f"❌ Failed to initialize Supabase client: {e}")
        return
    
    # Calculate time window (last 1 hour)
    one_hour_ago = (datetime.utcnow() - timedelta(hours=1)).isoformat()
    print(f"\n📅 Querying records created after: {one_hour_ago}")
    
    # Target session ID from traces
    target_session_id = "fe2ba11b-7e9d-47b7-af6f-6e2e818999bd"
    print(f"🎯 Target session ID: {target_session_id}")
    
    print("\n" + "=" * 80)
    print("1. WIZARD_SESSIONS TABLE - Recent Records")
    print("=" * 80)
    
    try:
        # Query wizard_sessions for recent records
        sessions_response = supabase.table('wizard_sessions').select('*').gte('created_at', one_hour_ago).execute()
        
        if sessions_response.data:
            print(f"\n✅ Found {len(sessions_response.data)} recent session(s)")
            for idx, session in enumerate(sessions_response.data, 1):
                print(f"\n--- Session {idx} ---")
                print(f"  session_id: {session.get('session_id')}")
                print(f"  created_at: {session.get('created_at')}")
                print(f"  mode: {session.get('mode')}")
                print(f"  project_name: {session.get('project_name')}")
                print(f"  component_count: {len(session.get('components', []))}")
                print(f"  metadata: {json.dumps(session.get('metadata', {}), indent=2)}")
                
                # Check if this is the target session
                if session.get('session_id') == target_session_id:
                    print(f"  🎯 THIS IS THE TARGET SESSION")
        else:
            print("\n⚠️ No recent wizard_sessions records found")
            
        # Also check for target session specifically
        print(f"\n--- Checking specifically for target session: {target_session_id} ---")
        target_session_response = supabase.table('wizard_sessions').select('*').eq('session_id', target_session_id).execute()
        
        if target_session_response.data:
            print(f"✅ Found target session")
            session = target_session_response.data[0]
            print(f"  session_id: {session.get('session_id')}")
            print(f"  created_at: {session.get('created_at')}")
            print(f"  mode: {session.get('mode')}")
            print(f"  project_name: {session.get('project_name')}")
            print(f"  component_count: {len(session.get('components', []))}")
        else:
            print(f"❌ Target session {target_session_id} NOT FOUND in wizard_sessions")
            
    except Exception as e:
        print(f"❌ Error querying wizard_sessions: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 80)
    print("2. WIZARD_BASE_SCHEMATICS TABLE - Recent Records")
    print("=" * 80)
    
    try:
        # Query wizard_base_schematics for recent records
        schematics_response = supabase.table('wizard_base_schematics').select('session_id, created_at, updated_at').gte('created_at', one_hour_ago).execute()
        
        if schematics_response.data:
            print(f"\n✅ Found {len(schematics_response.data)} recent base schematic(s)")
            for idx, schematic in enumerate(schematics_response.data, 1):
                print(f"\n--- Base Schematic {idx} ---")
                print(f"  session_id: {schematic.get('session_id')}")
                print(f"  created_at: {schematic.get('created_at')}")
                print(f"  updated_at: {schematic.get('updated_at')}")
                
                # Check if this matches the target session
                if schematic.get('session_id') == target_session_id:
                    print(f"  🎯 THIS MATCHES THE TARGET SESSION")
        else:
            print("\n⚠️ No recent wizard_base_schematics records found")
            
        # Also check for target session specifically
        print(f"\n--- Checking specifically for target session: {target_session_id} ---")
        target_schematic_response = supabase.table('wizard_base_schematics').select('*').eq('session_id', target_session_id).execute()
        
        if target_schematic_response.data:
            print(f"✅ Found base schematic for target session")
            schematic = target_schematic_response.data[0]
            print(f"  session_id: {schematic.get('session_id')}")
            print(f"  created_at: {schematic.get('created_at')}")
            print(f"  updated_at: {schematic.get('updated_at')}")
            print(f"  base_schematic length: {len(schematic.get('base_schematic', ''))}")
        else:
            print(f"❌ Base schematic for target session {target_session_id} NOT FOUND")
            
    except Exception as e:
        print(f"❌ Error querying wizard_base_schematics: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 80)
    print("3. DATA INTEGRITY ANALYSIS")
    print("=" * 80)
    
    try:
        # Get all recent sessions
        all_sessions = supabase.table('wizard_sessions').select('session_id, created_at').gte('created_at', one_hour_ago).execute()
        
        # Get all recent base schematics
        all_schematics = supabase.table('wizard_base_schematics').select('session_id, created_at').gte('created_at', one_hour_ago).execute()
        
        session_ids = {s['session_id'] for s in all_sessions.data} if all_sessions.data else set()
        schematic_ids = {s['session_id'] for s in all_schematics.data} if all_schematics.data else set()
        
        print(f"\n📊 Summary:")
        print(f"  Total wizard_sessions records (last 1h): {len(session_ids)}")
        print(f"  Total wizard_base_schematics records (last 1h): {len(schematic_ids)}")
        
        # Check for orphaned records
        orphaned_sessions = session_ids - schematic_ids
        orphaned_schematics = schematic_ids - session_ids
        matching_records = session_ids & schematic_ids
        
        print(f"\n🔗 Relationship Analysis:")
        print(f"  Matching session_ids in both tables: {len(matching_records)}")
        if matching_records:
            print(f"  Matching IDs: {matching_records}")
        
        print(f"\n⚠️ Orphaned Records:")
        print(f"  Sessions without base_schematics: {len(orphaned_sessions)}")
        if orphaned_sessions:
            print(f"  Orphaned session IDs: {orphaned_sessions}")
            
        print(f"  Base_schematics without sessions: {len(orphaned_schematics)}")
        if orphaned_schematics:
            print(f"  Orphaned schematic IDs: {orphaned_schematics}")
            
        # Check if target session has matching record
        if target_session_id in matching_records:
            print(f"\n✅ Target session {target_session_id} has COMPLETE records in both tables")
        elif target_session_id in orphaned_sessions:
            print(f"\n❌ Target session {target_session_id} has wizard_sessions record but MISSING base_schematic")
        elif target_session_id in orphaned_schematics:
            print(f"\n❌ Target session {target_session_id} has base_schematic but MISSING wizard_sessions record")
        else:
            print(f"\n❌ Target session {target_session_id} NOT FOUND in either table")
            
    except Exception as e:
        print(f"❌ Error during integrity analysis: {e}")
        import traceback
        traceback.print_exc()
    
    print("\n" + "=" * 80)
    print("4. RECOMMENDATIONS")
    print("=" * 80)
    
    print("""
Based on the investigation:

1. If target session exists in wizard_sessions but NOT in wizard_base_schematics:
   → Issue: Base schematic generation succeeded but Supabase write failed
   → Fix: Add error handling in minimal_bom.py lines 604-629
   → Verify: Check backend logs for Supabase write errors

2. If target session exists in wizard_base_schematics but NOT in wizard_sessions:
   → Issue: Session record creation failed but base schematic succeeded
   → Fix: Add transaction handling to ensure both writes succeed or fail together
   → Verify: Check minimal_bom.py lines 579-603 for exceptions

3. If target session NOT FOUND in either table:
   → Issue: Session ID generation or storage completely failed
   → Fix: Verify session_id is being generated and passed correctly
   → Check: Line 567 in minimal_bom.py (wizard_session_id = session_id)

4. If orphaned records exist (sessions without schematics):
   → Issue: Base schematic generation failed after session creation
   → Fix: Add cleanup logic to remove orphaned sessions
   → Implement: Retry logic or transaction rollback

5. General recommendations:
   → Add database transaction wrapping for wizard workflow
   → Implement retry logic for Supabase writes
   → Add comprehensive error logging for each database operation
   → Consider using Supabase RPC for atomic multi-table operations
    """)

# Run the investigation
if __name__ == "__main__":
    asyncio.run(investigate_wizard_records())
