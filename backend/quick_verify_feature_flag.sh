#!/bin/bash

echo "=================================="
echo "Feature Flag Quick Verification"
echo "=================================="
echo ""

echo "1. Testing NEW format (coordinate-free):"
echo "   export USE_COORDINATE_FREE_PROMPT=true"
export USE_COORDINATE_FREE_PROMPT=true
python -c "
import os
os.environ['USE_COORDINATE_FREE_PROMPT'] = 'true'
from app.services.langchain_schematic_service_fixed import LangChainSchematicServiceFixed
service = LangChainSchematicServiceFixed()
component_positions = {
    'R1': {'type': 'resistor', 'x': 120.0, 'y': 30.0, 'rotation': 0, 'description': 'Current Limiting 330Ω'}
}
output = service._format_component_list(component_positions)
print(output)
print('')
if 'at position' in output:
    print('   ❌ FAIL - Contains coordinates')
else:
    print('   ✅ PASS - Coordinate-free')
" 2>&1 | grep -v "LangChainDeprecationWarning" | grep -v "deprecated"

echo ""
echo "2. Testing OLD format (rollback):"
echo "   export USE_COORDINATE_FREE_PROMPT=false"
export USE_COORDINATE_FREE_PROMPT=false
python -c "
import os
os.environ['USE_COORDINATE_FREE_PROMPT'] = 'false'
from app.services.langchain_schematic_service_fixed import LangChainSchematicServiceFixed
service = LangChainSchematicServiceFixed()
component_positions = {
    'R1': {'type': 'resistor', 'x': 120.0, 'y': 30.0, 'rotation': 0, 'description': 'Current Limiting 330Ω'}
}
output = service._format_component_list(component_positions)
print(output)
print('')
if 'at position' in output:
    print('   ✅ PASS - Has coordinates')
else:
    print('   ❌ FAIL - Missing coordinates')
" 2>&1 | grep -v "LangChainDeprecationWarning" | grep -v "deprecated"

echo ""
echo "=================================="
echo "Feature Flag Verification Complete"
echo "=================================="
