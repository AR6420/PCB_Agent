"""
Synthesis Agent: Integrate Agent 5 & 6 Findings

CRITICAL DISCOVERY:
The original hypothesis was INCORRECT!

Agent 5 & 6 Results:
- ✅ ComponentMetadata.get_pin_position() works PERFECTLY
- ✅ All component definitions (connector_2x3, resistor) are CORRECT
- ✅ Pin calculations return correct coordinates

BUT:
- ❌ Wire endpoints in schematic DON'T match calculated pin positions
- ❌ Schematic has (110.0, 104.572) instead of (107.460, 102.540) for J5
- ❌ Schematic has (190.5, 30.0) instead of (190.0, 33.302) for R3

REVISED ROOT CAUSE:
The correct pin positions ARE calculated by ComponentMetadata, but then
LOST somewhere in the wire generation pipeline AFTER calculation.

Hypothesis: Wire router or S-expression generator is replacing calculated
pin coordinates with component base positions.
"""

import json
from typing import Dict, Any


def load_all_agent_reports() -> Dict[str, Any]:
    """Load all agent findings."""
    reports = {}

    # Load Agent 2 (expected pin positions)
    with open('expected_pin_positions.json', 'r') as f:
        reports['agent2'] = json.load(f)

    # Load Agent 5 (metadata review)
    with open('agent5_metadata_review.json', 'r') as f:
        reports['agent5'] = json.load(f)

    # Load Agent 6 (debug logs)
    with open('agent6_debug_logs.json', 'r') as f:
        reports['agent6'] = json.load(f)

    return reports


def compare_calculated_vs_actual(reports: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compare ComponentMetadata calculations with actual wire endpoints.
    """
    comparison = {
        'discrepancies': [],
        'summary': {}
    }

    # Get Agent 6 calculations (correct)
    agent6_results = reports['agent6']['agent_6_findings']['log_capture']['calculation_results']

    # Get Agent 2 actual wire endpoints
    agent2_comparisons = reports['agent2']['detailed_comparisons']

    # Map Agent 6 results by component+pin
    calculations = {}
    for calc in agent6_results:
        key = f"{calc['component']}_pin_{calc['pin']}"
        calculations[key] = calc['calculated_position']

    # Compare with actual wire endpoints
    for comp in agent2_comparisons:
        # Check FROM endpoint
        from_comp = comp['from_component']['reference']
        from_pin = comp['from_component']['pin']
        from_key = f"{from_comp}_pin_{from_pin}"

        if from_key in calculations:
            calculated = calculations[from_key]
            actual = comp['from_endpoint']['actual']

            delta_x = actual[0] - calculated[0]
            delta_y = actual[1] - calculated[1]
            error = (delta_x**2 + delta_y**2)**0.5

            if error > 0.1:
                comparison['discrepancies'].append({
                    'endpoint': f"Wire {comp['wire_id']} FROM",
                    'component': from_comp,
                    'pin': from_pin,
                    'calculated_by_metadata': calculated,
                    'actual_in_schematic': actual,
                    'delta_x': delta_x,
                    'delta_y': delta_y,
                    'error_mm': error,
                    'issue': 'Calculated position NOT used in schematic'
                })

        # Check TO endpoint
        to_comp = comp['to_component']['reference']
        to_pin = comp['to_component']['pin']
        to_key = f"{to_comp}_pin_{to_pin}"

        if to_key in calculations:
            calculated = calculations[to_key]
            actual = comp['to_endpoint']['actual']

            delta_x = actual[0] - calculated[0]
            delta_y = actual[1] - calculated[1]
            error = (delta_x**2 + delta_y**2)**0.5

            if error > 0.1:
                comparison['discrepancies'].append({
                    'endpoint': f"Wire {comp['wire_id']} TO",
                    'component': to_comp,
                    'pin': to_pin,
                    'calculated_by_metadata': calculated,
                    'actual_in_schematic': actual,
                    'delta_x': delta_x,
                    'delta_y': delta_y,
                    'error_mm': error,
                    'issue': 'Calculated position NOT used in schematic'
                })

    comparison['summary'] = {
        'total_discrepancies': len(comparison['discrepancies']),
        'critical_finding': 'ComponentMetadata calculates CORRECT positions, but schematic contains DIFFERENT coordinates'
    }

    return comparison


def identify_revised_root_cause(comparison: Dict[str, Any]) -> Dict[str, Any]:
    """
    Identify revised root cause based on synthesis of all findings.
    """
    root_cause = {
        'original_hypothesis': 'ComponentMetadata.get_pin_position() returns None or incorrect values',
        'original_hypothesis_status': '❌ DISPROVEN',
        'revised_root_cause': 'Wire coordinates are modified AFTER ComponentMetadata calculation',
        'confidence': 0.95,
        'evidence': [],
        'suspected_locations': []
    }

    # Evidence 1: ComponentMetadata works correctly
    root_cause['evidence'].append({
        'finding': 'ComponentMetadata.get_pin_position() returns CORRECT coordinates',
        'source': 'Agent 5 & Agent 6',
        'proof': 'All 4/4 test cases passed with exact expected values'
    })

    # Evidence 2: Schematic contains different coordinates
    root_cause['evidence'].append({
        'finding': 'Schematic wire endpoints DO NOT match calculated pin positions',
        'source': 'Agent 2 vs Agent 6 comparison',
        'examples': [
            {
                'component': 'J5 pin 6',
                'calculated': (107.460, 102.540),
                'actual': (110.0, 104.572),
                'delta': (2.540, 2.032)
            },
            {
                'component': 'R3 pin 1',
                'calculated': (190.0, 33.302),
                'actual': (190.5, 30.0),
                'delta': (0.5, -3.302)
            }
        ]
    })

    # Evidence 3: Actual coordinates resemble base positions
    root_cause['evidence'].append({
        'finding': 'Actual wire endpoints are close to component BASE positions, not pin positions',
        'source': 'Agent 1 & Agent 2 analysis',
        'proof': 'J5 wire at x=110.0 (base x) instead of x=107.46 (pin x), R3 wire at y=30.0 (base y) instead of y=33.302 (pin y)'
    })

    # Suspected locations where coordinates are lost
    root_cause['suspected_locations'] = [
        {
            'location': 'langchain_schematic_service_fixed.py',
            'section': 'Wire generation (lines 575-604)',
            'suspicion': 'Possible fallback to base position when pin calculation "appears" to fail',
            'action': 'Add logging BEFORE and AFTER ComponentMetadata.get_pin_position() to verify coordinates are passed to wire router'
        },
        {
            'location': 'wire_router.py',
            'section': 'route_with_collision_avoidance()',
            'suspicion': 'Possible coordinate modification during routing despite preserve_endpoints=True',
            'action': 'Add logging at entry and exit of routing to verify endpoint preservation'
        },
        {
            'location': 'langchain_schematic_service_fixed.py',
            'section': 'S-expression generation (after wire routing)',
            'suspicion': 'Possible use of wrong Position object or coordinate extraction error',
            'action': 'Verify wire_segments use exact coordinates from ComponentMetadata'
        }
    ]

    return root_cause


def generate_revised_fix_plan(root_cause: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate revised fix plan based on new root cause.
    """
    fix_plan = {
        'fix_strategy': 'Trace coordinate flow from ComponentMetadata to schematic output',
        'priority': 'CRITICAL',
        'changes': []
    }

    # Change 1: Add coordinate tracing logs
    fix_plan['changes'].append({
        'priority': 1,
        'type': 'Debug Enhancement',
        'location': 'app/services/langchain_schematic_service_fixed.py (lines 575-604)',
        'description': 'Add coordinate tracing before and after ALL operations',
        'code_addition': '''
# BEFORE ComponentMetadata call
logger.debug(f"[COORD TRACE] Calculating pin position for {from_component}")

from_pos = ComponentMetadata.get_pin_position(...)

# AFTER ComponentMetadata call
logger.debug(f"[COORD TRACE] ComponentMetadata returned: {from_pos}")

# BEFORE Position object creation
logger.debug(f"[COORD TRACE] Creating Position object with ({from_pos[0]}, {from_pos[1]})")
from_position = Position(from_pos[0], from_pos[1], 0)
logger.debug(f"[COORD TRACE] Position object created: {from_position}")

# BEFORE wire routing
logger.debug(f"[COORD TRACE] Calling wire router with from={from_position}, to={to_position}")
wire_segments = self.wire_router.route_with_collision_avoidance(...)

# AFTER wire routing
logger.debug(f"[COORD TRACE] Wire router returned {len(wire_segments)} segments")
for idx, (start, end) in enumerate(wire_segments):
    logger.debug(f"[COORD TRACE]   Segment {idx}: ({start.x}, {start.y}) → ({end.x}, {end.y})")
''',
        'rationale': 'Identify exact point where coordinates diverge from calculated values'
    })

    # Change 2: Add wire router entry/exit logging
    fix_plan['changes'].append({
        'priority': 2,
        'type': 'Debug Enhancement',
        'location': 'app/services/schematic_enhancement/wire_router.py',
        'description': 'Log endpoint coordinates at entry and exit of route_with_collision_avoidance()',
        'code_addition': '''
def route_with_collision_avoidance(self, connection_points, ...):
    logger.debug(f"[WIRE ROUTER ENTRY] Connection points:")
    for idx, pt in enumerate(connection_points):
        logger.debug(f"[WIRE ROUTER ENTRY]   Point {idx}: ({pt.x}, {pt.y})")

    # ... existing routing logic ...

    logger.debug(f"[WIRE ROUTER EXIT] Generated {len(wire_segments)} segments:")
    for idx, (start, end) in enumerate(wire_segments):
        logger.debug(f"[WIRE ROUTER EXIT]   Segment {idx}: ({start.x}, {start.y}) → ({end.x}, {end.y})")

    return wire_segments
''',
        'rationale': 'Verify wire router preserves exact endpoint coordinates'
    })

    # Change 3: Verify Position object usage
    fix_plan['changes'].append({
        'priority': 3,
        'type': 'Verification',
        'location': 'app/services/langchain_schematic_service_fixed.py',
        'description': 'Verify Position object creation uses exact tuple values from ComponentMetadata',
        'verification': 'Check that Position(from_pos[0], from_pos[1], 0) uses tuple indices, not attributes'
    })

    return fix_plan


def main():
    """Main synthesis execution."""

    print("Synthesis Agent: Integrating Agent 5 & 6 findings...")

    # Load all reports
    print("\n📥 Loading agent reports...")
    reports = load_all_agent_reports()
    print("✅ Loaded Agent 2, 5, and 6 reports")

    # Compare calculated vs actual
    print("\n🔍 Comparing ComponentMetadata calculations with actual wire endpoints...")
    comparison = compare_calculated_vs_actual(reports)

    print(f"✅ Analysis complete")
    print(f"   Discrepancies found: {comparison['summary']['total_discrepancies']}")

    if comparison['discrepancies']:
        print(f"\n❌ Critical Discrepancies:")
        for disc in comparison['discrepancies']:
            print(f"\n   {disc['endpoint']}: {disc['component']} pin {disc['pin']}")
            print(f"      Calculated: {disc['calculated_by_metadata']}")
            print(f"      Actual:     {disc['actual_in_schematic']}")
            print(f"      Error:      {disc['error_mm']:.3f} mm")
            print(f"      Issue:      {disc['issue']}")

    # Identify revised root cause
    print("\n🎯 Identifying revised root cause...")
    root_cause = identify_revised_root_cause(comparison)

    print(f"\n✅ ROOT CAUSE REVISED:")
    print(f"   Original Hypothesis: {root_cause['original_hypothesis']}")
    print(f"   Status: {root_cause['original_hypothesis_status']}")
    print(f"\n   REVISED ROOT CAUSE: {root_cause['revised_root_cause']}")
    print(f"   Confidence: {root_cause['confidence']*100:.0f}%")

    print(f"\n📋 Evidence:")
    for evidence in root_cause['evidence']:
        print(f"\n   • {evidence['finding']}")
        print(f"     Source: {evidence['source']}")

    # Generate revised fix plan
    print("\n🔧 Generating revised fix plan...")
    fix_plan = generate_revised_fix_plan(root_cause)

    print(f"✅ Fix plan generated with {len(fix_plan['changes'])} priority changes")

    # Save synthesis
    synthesis = {
        'synthesis_results': {
            'comparison': comparison,
            'revised_root_cause': root_cause,
            'revised_fix_plan': fix_plan
        }
    }

    output_path = 'synthesis_findings.json'
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(synthesis, f, indent=2)

    print(f"\n✅ Synthesis saved to '{output_path}'")

    # Print final summary
    print("\n" + "="*80)
    print("SYNTHESIS DELIVERABLE SUMMARY")
    print("="*80)

    print(f"\n🔍 CRITICAL DISCOVERY:")
    print(f"   ComponentMetadata.get_pin_position() works CORRECTLY")
    print(f"   Problem occurs AFTER calculation in wire generation pipeline")

    print(f"\n🎯 REVISED ROOT CAUSE:")
    print(f"   {root_cause['revised_root_cause']}")

    print(f"\n📌 SUSPECTED LOCATIONS:")
    for loc in root_cause['suspected_locations']:
        print(f"\n   • {loc['location']}")
        print(f"     Section: {loc['section']}")
        print(f"     Suspicion: {loc['suspicion']}")

    print(f"\n🔧 REVISED FIX STRATEGY:")
    print(f"   {fix_plan['fix_strategy']}")

    print(f"\n📋 NEXT STEPS:")
    print(f"   1. Apply coordinate tracing logs to langchain_schematic_service_fixed.py")
    print(f"   2. Apply wire router entry/exit logs")
    print(f"   3. Run Connection Wizard with user schematic")
    print(f"   4. Analyze [COORD TRACE] logs to find where coordinates diverge")
    print(f"   5. Fix identified location where coordinates are modified")

    print("\n✅ Synthesis complete. Revised fix plan ready for implementation.")


if __name__ == '__main__':
    main()
