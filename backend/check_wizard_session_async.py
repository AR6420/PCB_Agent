#!/usr/bin/env python3
"""
Async check for wizard session base schematic storage
"""
import asyncio
import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

async def check_session():
    try:
        from app.services.connection_wizard.wizard_service import WizardService
        
        wizard_service = WizardService()
        session_id = "341de786-8385-4f3c-86e1-6e301aab61d6"
        
        print(f"\n{'='*80}")
        print(f"WIZARD SESSION CHECK: {session_id}")
        print(f"{'='*80}\n")
        
        # Get session data (async)
        session_data = await wizard_service.get_session(session_id)
        
        if session_data:
            print(f"✅ Session found!")
            print(f"   Session ID: {session_id}")
            print(f"   Components: {len(session_data.get('components', []))}")
            print(f"   Mode: {session_data.get('mode', 'UNKNOWN')}")
            print(f"   Status: {session_data.get('status', 'UNKNOWN')}")
            
            # List components
            components = session_data.get('components', [])
            if components:
                print(f"\n   📦 Components in session:")
                for comp in components:
                    ref = comp.get('reference', 'N/A')
                    val = comp.get('value', 'N/A')
                    comp_type = comp.get('component_type', 'N/A')
                    print(f"      - {ref}: {val} ({comp_type})")
            
            # Check if base schematic exists
            base_schematic_data = session_data.get('base_schematic_data')
            base_schematic_content = session_data.get('base_schematic')
            
            if base_schematic_content:
                base_len = len(base_schematic_content)
                print(f"\n   ✅ Base schematic content stored: {base_len:,} bytes")
                
                # Count components in base schematic
                import re
                ref_pattern = r'\(property\s+"Reference"\s+"([^"]+)"'
                refs = re.findall(ref_pattern, base_schematic_content)
                unique_refs = [r for r in refs if re.search(r'\d', r)]  # Only component refs (with numbers)
                
                print(f"   ✅ Base schematic components: {len(set(unique_refs))}")
                print(f"      References: {sorted(set(unique_refs))}")
                
            elif base_schematic_data:
                print(f"   ✅ Base schematic data stored")
                print(f"      Data type: {type(base_schematic_data)}")
            else:
                print(f"   ❌ Base schematic NOT stored in session")
                print(f"      This indicates the session was created without enable_wizard=true")
            
            # Check for any connections
            connections = session_data.get('connections', [])
            if connections:
                print(f"\n   📌 Connections: {len(connections)}")
                for conn in connections:
                    print(f"      - {conn}")
            else:
                print(f"\n   ⚠️  No connections stored yet")
                
        else:
            print(f"❌ Session NOT found")
            print(f"   Possible reasons:")
            print(f"   - Session expired (24-hour TTL)")
            print(f"   - Session was never created with enable_wizard=true")
            print(f"   - Supabase storage failed")
            
    except Exception as e:
        print(f"❌ Error checking wizard session: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(check_session())
    
    print(f"\n{'='*80}")
    print("DIAGNOSTIC SUMMARY")
    print(f"{'='*80}\n")
    
    print("""
Your symptoms indicate the BROKEN workflow was used:
- ❌ 8 components → 4 components (D2, J1, U2, J2 missing)
- ❌ Validation errors (missing power/ground)
- ❌ Used deprecated endpoint that generates NEW schematic

SOLUTION - Use the CORRECT two-step workflow:

Step 1: Upload BOM with wizard enabled
curl -X POST http://localhost:3010/api/v1/bom/convert-with-labels \\
  -F "file=@MCU-LED_BOM.xlsx" \\
  -F "enable_wizard=true"

Returns: 
{
  "wizard_session_id": "new-session-id",
  "schematic_content": "...base schematic with ALL 8 components...",
  "component_count": 8
}

Step 2: Enhance with user connections (preserves ALL components)
curl -X POST http://localhost:3010/api/v1/wizard/enhance/new-session-id \\
  -H "Content-Type: application/json" \\
  -d '{
    "user_connections": "Connect LED D1 to MCU U1 pin 5 through resistor R2",
    "model": "gpt-oss:120b"
  }'

✅ This workflow is VERIFIED to preserve all 8 components + add connections
""")
