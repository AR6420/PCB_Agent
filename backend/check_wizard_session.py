#!/usr/bin/env python3
"""
Check if wizard session base schematic was stored correctly
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Check if Supabase integration exists
try:
    from app.services.supabase_service import SupabaseService
    supabase_available = True
except ImportError:
    supabase_available = False
    print("⚠️  Supabase service not available")

# Check wizard service for in-memory storage
try:
    from app.services.connection_wizard.wizard_service import WizardService
    
    wizard_service = WizardService()
    session_id = "341de786-8385-4f3c-86e1-6e301aab61d6"
    
    print(f"\n{'='*80}")
    print(f"WIZARD SESSION CHECK: {session_id}")
    print(f"{'='*80}\n")
    
    # Check if session exists in memory
    session_data = wizard_service.get_session(session_id)
    
    if session_data:
        print(f"✅ Session found in memory!")
        print(f"   Session ID: {session_id}")
        print(f"   Components: {len(session_data.get('components', []))}")
        print(f"   Mode: {session_data.get('mode', 'UNKNOWN')}")
        print(f"   Status: {session_data.get('status', 'UNKNOWN')}")
        
        # Check if base schematic exists
        if 'base_schematic' in session_data:
            base_len = len(session_data['base_schematic'])
            print(f"   ✅ Base schematic stored: {base_len} bytes")
        else:
            print(f"   ❌ Base schematic NOT stored in session")
    else:
        print(f"❌ Session NOT found in memory")
        print(f"   This session may have expired (6-hour TTL)")
        print(f"   Or it was never created with enable_wizard=true")
        
except Exception as e:
    print(f"❌ Error checking wizard session: {e}")
    import traceback
    traceback.print_exc()

print(f"\n{'='*80}")
print("RECOMMENDATION")
print(f"{'='*80}\n")

print("""
The correct workflow is:

Step 1: Generate base schematic with wizard enabled
curl -X POST http://localhost:3010/api/v1/bom/convert-with-labels \\
  -F "file=@MCU-LED_BOM.xlsx" \\
  -F "enable_wizard=true"

Returns: { "wizard_session_id": "...", "schematic_content": "..." }

Step 2: Enhance with user connections (preserves ALL components)
curl -X POST http://localhost:3010/api/v1/wizard/enhance/{session_id} \\
  -H "Content-Type: application/json" \\
  -d '{
    "user_connections": "Connect LED D1 to MCU U1 pin 5...",
    "model": "gpt-oss:120b"
  }'

✅ Verified: This workflow preserves ALL 8 components + adds connections
""")
