"""
Agent 5 Test Suite: Independent Wire Routing with Component Avoidance

Validates:
- Component-first routing strategy (A* when needed)
- 2.54mm component clearance
- No shared wire segments
- Wires route around all components

Test Cases:
1. Component Avoidance Test - Wires route AROUND obstacles
2. User Scenario Test - Real-world capacitor to connector scenario
3. Clearance Test - 2.54mm minimum clearance verification
4. Wire Independence Test - No shared wire segments
5. Performance Test - Routing time benchmarks
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.services.langchain_schematic_service_fixed import get_fixed_langchain_service
from app.services.label_based_sexp_generator import LabelBasedSExpressionGenerator
import re
import time
from typing import List, Tuple, Set, Dict
import json


class TestIndependentWireRouting:
    """Test suite for independent wire routing with component avoidance"""

    def __init__(self):
        self.service = get_fixed_langchain_service()
        self.generator = LabelBasedSExpressionGenerator()
        self.results = []

    def create_base_schematic(self, components: List[Dict]) -> str:
        """Create a base schematic from component data"""
        # Convert component dictionaries to format expected by generator
        # For now, just create a minimal schematic with component positions
        schematic_parts = [
            '(kicad_sch (version 20230121) (generator pcb_agent)',
            '  (paper "A4")',
            '  (lib_symbols)',
        ]

        # Add component symbols
        for comp in components:
            ref = comp['ref']
            comp_type = comp.get('type', 'resistor')
            pos = comp.get('position', (100, 100))
            rotation = comp.get('rotation', 0)

            schematic_parts.append(f'''
  (symbol (lib_id "Device:{comp_type}") (at {pos[0]} {pos[1]} {rotation})
    (uuid "{ref}-uuid")
    (property "Reference" "{ref}" (at {pos[0]} {pos[1]-5} 0))
    (property "Value" "{comp.get('value', '1k')}" (at {pos[0]} {pos[1]+5} 0))
  )''')

        schematic_parts.append(')')

        return '\n'.join(schematic_parts)

    def parse_wire_segments(self, schematic_content: str) -> List[dict]:
        """Extract wire segments from schematic content"""
        wire_pattern = r'\(wire\s+\(pts\s+\(xy\s+([\d.]+)\s+([\d.]+)\)\s+\(xy\s+([\d.]+)\s+([\d.]+)\)\)'
        matches = re.findall(wire_pattern, schematic_content)

        wires = []
        for match in matches:
            x1, y1, x2, y2 = map(float, match)
            wires.append({
                'start': (x1, y1),
                'end': (x2, y2),
                'points': [(x1, y1), (x2, y2)]
            })
        return wires

    def parse_components(self, schematic_content: str) -> List[dict]:
        """Extract component positions and boundaries from schematic"""
        symbol_pattern = r'\(symbol\s+\(lib_id\s+"[^"]+"\)\s+\(at\s+([\d.]+)\s+([\d.]+)\s+\d+\)\s+\(uuid\s+"[^"]+"\)'
        property_pattern = r'\(property\s+"Reference"\s+"([^"]+)"'

        components = []
        # Find all symbol positions
        symbol_matches = list(re.finditer(symbol_pattern, schematic_content))

        for match in symbol_matches:
            x, y = float(match.group(1)), float(match.group(2))

            # Find the reference designator for this symbol
            # Look ahead in the content after this symbol
            start_pos = match.end()
            next_section = schematic_content[start_pos:start_pos+500]
            ref_match = re.search(property_pattern, next_section)

            if ref_match:
                ref = ref_match.group(1)
                # Estimate component boundaries (conservative)
                # Most components are roughly 10mm x 10mm
                components.append({
                    'ref': ref,
                    'center': (x, y),
                    'bounds': {
                        'x_min': x - 5.0,
                        'x_max': x + 5.0,
                        'y_min': y - 5.0,
                        'y_max': y + 5.0
                    }
                })

        return components

    def check_wire_crosses_component(self, wire_segment: dict, component: dict) -> bool:
        """Check if a wire segment crosses through a component boundary"""
        x1, y1 = wire_segment['start']
        x2, y2 = wire_segment['end']
        bounds = component['bounds']

        # Check if either endpoint is inside component boundary
        def point_inside(x, y):
            return (bounds['x_min'] <= x <= bounds['x_max'] and
                    bounds['y_min'] <= y <= bounds['y_max'])

        if point_inside(x1, y1) or point_inside(x2, y2):
            return True

        # Check if wire segment intersects component boundary
        # For simplicity, check if wire passes through component rectangle
        # This is a conservative check

        # Get wire bounding box
        wire_x_min = min(x1, x2)
        wire_x_max = max(x1, x2)
        wire_y_min = min(y1, y2)
        wire_y_max = max(y1, y2)

        # Check for overlap with component boundary
        x_overlap = not (wire_x_max < bounds['x_min'] or wire_x_min > bounds['x_max'])
        y_overlap = not (wire_y_max < bounds['y_min'] or wire_y_min > bounds['y_max'])

        return x_overlap and y_overlap

    def calculate_clearance(self, wire_segment: dict, component: dict) -> float:
        """Calculate minimum clearance between wire segment and component boundary"""
        x1, y1 = wire_segment['start']
        x2, y2 = wire_segment['end']
        bounds = component['bounds']

        # Calculate distance from wire segment to component rectangle
        # This is a simplified calculation - find closest approach

        # Check distances to all four edges
        distances = []

        # Distance to vertical edges
        for x_edge in [bounds['x_min'], bounds['x_max']]:
            # If wire crosses this x coordinate
            if min(x1, x2) <= x_edge <= max(x1, x2):
                # Calculate y at this x
                if x2 != x1:
                    t = (x_edge - x1) / (x2 - x1)
                    y_at_x = y1 + t * (y2 - y1)
                    # Check if this y is within component y range
                    if bounds['y_min'] <= y_at_x <= bounds['y_max']:
                        distances.append(0)  # Wire crosses boundary
                    else:
                        distances.append(min(abs(y_at_x - bounds['y_min']),
                                           abs(y_at_x - bounds['y_max'])))

        # Distance to horizontal edges
        for y_edge in [bounds['y_min'], bounds['y_max']]:
            # If wire crosses this y coordinate
            if min(y1, y2) <= y_edge <= max(y1, y2):
                # Calculate x at this y
                if y2 != y1:
                    t = (y_edge - y1) / (y2 - y1)
                    x_at_y = x1 + t * (x2 - x1)
                    # Check if this x is within component x range
                    if bounds['x_min'] <= x_at_y <= bounds['x_max']:
                        distances.append(0)  # Wire crosses boundary
                    else:
                        distances.append(min(abs(x_at_y - bounds['x_min']),
                                           abs(x_at_y - bounds['x_max'])))

        # Also check corner distances
        corners = [
            (bounds['x_min'], bounds['y_min']),
            (bounds['x_min'], bounds['y_max']),
            (bounds['x_max'], bounds['y_min']),
            (bounds['x_max'], bounds['y_max'])
        ]

        for cx, cy in corners:
            # Point-to-segment distance
            dx = x2 - x1
            dy = y2 - y1
            if dx == 0 and dy == 0:
                dist = ((cx - x1)**2 + (cy - y1)**2)**0.5
            else:
                t = max(0, min(1, ((cx - x1) * dx + (cy - y1) * dy) / (dx*dx + dy*dy)))
                proj_x = x1 + t * dx
                proj_y = y1 + t * dy
                dist = ((cx - proj_x)**2 + (cy - proj_y)**2)**0.5
            distances.append(dist)

        return min(distances) if distances else float('inf')

    def find_shared_segments(self, wires: List[dict]) -> Set[Tuple]:
        """Find wire segments that are shared between different connections"""
        segments = set()
        shared = set()

        for wire in wires:
            seg = tuple(sorted([wire['start'], wire['end']]))
            if seg in segments:
                shared.add(seg)
            segments.add(seg)

        return shared

    def test_1_component_avoidance(self):
        """Test Case 1: Wires route AROUND components in direct path"""
        print("\n" + "="*80)
        print("TEST 1: Component Avoidance")
        print("="*80)

        # Create test components with obstacle in direct path
        components = [
            {
                'ref': 'R1',
                'value': '1k',
                'type': 'resistor',
                'position': (50.0, 50.0),
                'rotation': 0
            },
            {
                'ref': 'R2',
                'value': '1k',
                'type': 'resistor',
                'position': (150.0, 50.0),
                'rotation': 0
            },
            {
                'ref': 'C1',  # Component in direct path
                'value': '100nF',
                'type': 'capacitor',
                'position': (100.0, 50.0),
                'rotation': 0
            }
        ]

        # Create base schematic
        base_schematic = self.create_base_schematic(components)

        # Request connection that would go through C1 if routed directly
        user_connections = "Connect resistor R1 to resistor R2"

        try:
            result = self.service.enhance_base_schematic_with_connections(
                base_schematic=base_schematic,
                user_connections=user_connections,
                model="gpt-oss:120b"
            )

            schematic = result['enhanced_schematic']

            # Parse components and wires
            components = self.parse_components(schematic)
            wires = self.parse_wire_segments(schematic)

            print(f"\nFound {len(components)} components")
            print(f"Found {len(wires)} wire segments")

            # Find C1 component
            c1 = next((c for c in components if c['ref'] == 'C1'), None)

            if not c1:
                print("⚠️  WARNING: Could not find C1 component in schematic")
                return False

            print(f"\nC1 position: {c1['center']}")
            print(f"C1 bounds: {c1['bounds']}")

            # Check if any wire crosses C1
            crossings = 0
            min_clearance = float('inf')

            for i, wire in enumerate(wires):
                crosses = self.check_wire_crosses_component(wire, c1)
                clearance = self.calculate_clearance(wire, c1)
                min_clearance = min(min_clearance, clearance)

                if crosses:
                    crossings += 1
                    print(f"❌ Wire {i+1} crosses C1: {wire['start']} → {wire['end']}")
                else:
                    print(f"✅ Wire {i+1} avoids C1: {wire['start']} → {wire['end']} (clearance: {clearance:.2f}mm)")

            print(f"\nMinimum clearance from C1: {min_clearance:.2f}mm")

            # Test passes if no wires cross C1
            passed = crossings == 0

            self.results.append({
                'test': 'Component Avoidance',
                'passed': passed,
                'details': {
                    'total_wires': len(wires),
                    'crossings': crossings,
                    'min_clearance_mm': min_clearance
                }
            })

            if passed:
                print("\n✅ TEST 1 PASSED: All wires avoid component C1")
            else:
                print(f"\n❌ TEST 1 FAILED: {crossings} wire(s) cross component C1")

            return passed

        except Exception as e:
            print(f"\n❌ TEST 1 FAILED with exception: {e}")
            import traceback
            traceback.print_exc()
            self.results.append({
                'test': 'Component Avoidance',
                'passed': False,
                'error': str(e)
            })
            return False

    def test_2_user_scenario(self):
        """Test Case 2: Real-world user scenario - capacitors to ISP connector"""
        print("\n" + "="*80)
        print("TEST 2: User Scenario - Capacitors to ISP Connector")
        print("="*80)

        # Exact user scenario BOM
        test_bom = {
            'components': [
                {
                    'ref': 'C7',
                    'value': '100nF',
                    'type': 'capacitor',
                    'footprint': '0805',
                    'position': (50.0, 50.0),
                    'pins': {'1': (46.9, 50.0), '2': (53.1, 50.0)}
                },
                {
                    'ref': 'C9',
                    'value': '10µF',
                    'type': 'capacitor',
                    'footprint': '0805',
                    'position': (50.0, 70.0),
                    'pins': {'1': (46.9, 70.0), '2': (53.1, 70.0)}
                },
                {
                    'ref': 'J5',
                    'value': '2x3 ISP',
                    'type': 'connector',
                    'footprint': '2x3_P2.54mm',
                    'position': (150.0, 60.0),
                    'pins': {
                        '1': (148.73, 57.46),
                        '2': (151.27, 57.46),
                        '3': (148.73, 60.0),
                        '4': (151.27, 60.0),
                        '5': (148.73, 62.54),
                        '6': (151.27, 62.54)
                    }
                }
            ]
        }

        user_connections = "Connect both capacitors to each pin of J5"

        try:
            result = self.service.enhance_base_schematic_with_connections(
                base_schematic_content="",
                user_connections=user_connections,
                bom_data=test_bom,
                wizard_session_id="test_user_scenario",
                model="gpt-oss:120b"
            )

            schematic = result['enhanced_schematic']
            wires = self.parse_wire_segments(schematic)

            print(f"\nGenerated {len(wires)} wire segments")

            # Expected: 2 independent wire paths (C7→J5, C9→J5)
            # Each capacitor has 2 pins, connector has 6 pins
            # So we expect multiple wire segments for routing

            # Check for shared segments
            shared = self.find_shared_segments(wires)

            print(f"Found {len(shared)} shared wire segments")

            if shared:
                print("\n⚠️  Shared segments detected:")
                for seg in shared:
                    print(f"  {seg}")

            # Verify minimum clearance
            components = self.parse_components(schematic)
            min_clearances = []

            for wire in wires:
                for comp in components:
                    clearance = self.calculate_clearance(wire, comp)
                    # Only check clearance for components the wire is NOT connected to
                    # (connection points will have zero clearance)
                    if clearance > 0.1:  # Ignore direct connections
                        min_clearances.append(clearance)

            actual_min_clearance = min(min_clearances) if min_clearances else 0
            expected_clearance = 2.54  # mm

            print(f"\nMinimum component clearance: {actual_min_clearance:.2f}mm")
            print(f"Expected clearance: {expected_clearance:.2f}mm")

            # Test passes if:
            # 1. No shared wire segments
            # 2. Minimum clearance >= 2.54mm
            # 3. All components present

            passed = (
                len(shared) == 0 and
                actual_min_clearance >= expected_clearance and
                len(components) >= 3
            )

            self.results.append({
                'test': 'User Scenario',
                'passed': passed,
                'details': {
                    'total_wires': len(wires),
                    'shared_segments': len(shared),
                    'min_clearance_mm': actual_min_clearance,
                    'components_found': len(components)
                }
            })

            if passed:
                print("\n✅ TEST 2 PASSED: User scenario completed successfully")
            else:
                print("\n❌ TEST 2 FAILED:")
                if len(shared) > 0:
                    print(f"  - Found {len(shared)} shared wire segments")
                if actual_min_clearance < expected_clearance:
                    print(f"  - Clearance {actual_min_clearance:.2f}mm < {expected_clearance:.2f}mm")
                if len(components) < 3:
                    print(f"  - Only {len(components)} components found")

            return passed

        except Exception as e:
            print(f"\n❌ TEST 2 FAILED with exception: {e}")
            import traceback
            traceback.print_exc()
            self.results.append({
                'test': 'User Scenario',
                'passed': False,
                'error': str(e)
            })
            return False

    def test_3_clearance_verification(self):
        """Test Case 3: Verify 2.54mm component clearance"""
        print("\n" + "="*80)
        print("TEST 3: Clearance Verification")
        print("="*80)

        # Create test with dense component placement
        test_bom = {
            'components': [
                {
                    'ref': 'R1',
                    'value': '1k',
                    'type': 'resistor',
                    'footprint': '0805',
                    'position': (50.0, 50.0),
                    'pins': {'1': (46.9, 50.0), '2': (53.1, 50.0)}
                },
                {
                    'ref': 'R2',
                    'value': '1k',
                    'type': 'resistor',
                    'footprint': '0805',
                    'position': (200.0, 50.0),
                    'pins': {'1': (196.9, 50.0), '2': (203.1, 50.0)}
                },
                # Dense placement of obstacles
                {
                    'ref': 'C1',
                    'value': '100nF',
                    'type': 'capacitor',
                    'footprint': '0805',
                    'position': (100.0, 50.0),
                    'pins': {'1': (96.9, 50.0), '2': (103.1, 50.0)}
                },
                {
                    'ref': 'C2',
                    'value': '100nF',
                    'type': 'capacitor',
                    'footprint': '0805',
                    'position': (120.0, 50.0),
                    'pins': {'1': (116.9, 50.0), '2': (123.1, 50.0)}
                },
                {
                    'ref': 'C3',
                    'value': '100nF',
                    'type': 'capacitor',
                    'footprint': '0805',
                    'position': (140.0, 50.0),
                    'pins': {'1': (136.9, 50.0), '2': (143.1, 50.0)}
                }
            ]
        }

        user_connections = "Connect R1 to R2"

        try:
            result = self.service.enhance_base_schematic_with_connections(
                base_schematic_content="",
                user_connections=user_connections,
                bom_data=test_bom,
                wizard_session_id="test_clearance",
                model="gpt-oss:120b"
            )

            schematic = result['enhanced_schematic']
            components = self.parse_components(schematic)
            wires = self.parse_wire_segments(schematic)

            print(f"\nFound {len(components)} components")
            print(f"Found {len(wires)} wire segments")

            # Calculate clearances for all wire-component pairs
            clearance_violations = []
            min_clearance = float('inf')
            expected_clearance = 2.54  # mm

            for wire in wires:
                for comp in components:
                    # Skip the components being connected (R1, R2)
                    if comp['ref'] in ['R1', 'R2']:
                        continue

                    clearance = self.calculate_clearance(wire, comp)
                    min_clearance = min(min_clearance, clearance)

                    if clearance < expected_clearance:
                        clearance_violations.append({
                            'wire': f"{wire['start']} → {wire['end']}",
                            'component': comp['ref'],
                            'clearance': clearance
                        })

            print(f"\nMinimum clearance: {min_clearance:.2f}mm")
            print(f"Expected clearance: {expected_clearance:.2f}mm")

            if clearance_violations:
                print(f"\n❌ Found {len(clearance_violations)} clearance violations:")
                for v in clearance_violations:
                    print(f"  - {v['wire']} too close to {v['component']}: {v['clearance']:.2f}mm")
            else:
                print("\n✅ All clearances >= 2.54mm")

            passed = len(clearance_violations) == 0

            self.results.append({
                'test': 'Clearance Verification',
                'passed': passed,
                'details': {
                    'min_clearance_mm': min_clearance,
                    'violations': len(clearance_violations)
                }
            })

            if passed:
                print("\n✅ TEST 3 PASSED: All clearances meet 2.54mm requirement")
            else:
                print(f"\n❌ TEST 3 FAILED: {len(clearance_violations)} clearance violations")

            return passed

        except Exception as e:
            print(f"\n❌ TEST 3 FAILED with exception: {e}")
            import traceback
            traceback.print_exc()
            self.results.append({
                'test': 'Clearance Verification',
                'passed': False,
                'error': str(e)
            })
            return False

    def test_4_wire_independence(self):
        """Test Case 4: Verify no shared wire segments between connections"""
        print("\n" + "="*80)
        print("TEST 4: Wire Independence")
        print("="*80)

        # Create test with multiple independent connections
        test_bom = {
            'components': [
                {
                    'ref': 'R1',
                    'value': '1k',
                    'type': 'resistor',
                    'footprint': '0805',
                    'position': (50.0, 50.0),
                    'pins': {'1': (46.9, 50.0), '2': (53.1, 50.0)}
                },
                {
                    'ref': 'R2',
                    'value': '1k',
                    'type': 'resistor',
                    'footprint': '0805',
                    'position': (150.0, 50.0),
                    'pins': {'1': (146.9, 50.0), '2': (153.1, 50.0)}
                },
                {
                    'ref': 'C1',
                    'value': '100nF',
                    'type': 'capacitor',
                    'footprint': '0805',
                    'position': (50.0, 100.0),
                    'pins': {'1': (46.9, 100.0), '2': (53.1, 100.0)}
                },
                {
                    'ref': 'C2',
                    'value': '100nF',
                    'type': 'capacitor',
                    'footprint': '0805',
                    'position': (150.0, 100.0),
                    'pins': {'1': (146.9, 100.0), '2': (153.1, 100.0)}
                }
            ]
        }

        # Request multiple independent connections
        user_connections = "Connect R1 to R2. Connect C1 to C2."

        try:
            result = self.service.enhance_base_schematic_with_connections(
                base_schematic_content="",
                user_connections=user_connections,
                bom_data=test_bom,
                wizard_session_id="test_independence",
                model="gpt-oss:120b"
            )

            schematic = result['enhanced_schematic']
            wires = self.parse_wire_segments(schematic)

            print(f"\nGenerated {len(wires)} wire segments")

            # Find shared segments
            shared = self.find_shared_segments(wires)

            print(f"Found {len(shared)} shared wire segments")

            if shared:
                print("\n❌ Shared segments detected:")
                for seg in shared:
                    print(f"  {seg}")
            else:
                print("\n✅ All wire segments are independent")

            # Analyze wire grouping
            # We expect two distinct groups of wires
            # Group 1: R1 ↔ R2 (around y=50)
            # Group 2: C1 ↔ C2 (around y=100)

            group_1 = [w for w in wires if abs(w['start'][1] - 50) < 30 or abs(w['end'][1] - 50) < 30]
            group_2 = [w for w in wires if abs(w['start'][1] - 100) < 30 or abs(w['end'][1] - 100) < 30]

            print(f"\nWire grouping:")
            print(f"  Group 1 (R1-R2): {len(group_1)} segments")
            print(f"  Group 2 (C1-C2): {len(group_2)} segments")

            passed = len(shared) == 0

            self.results.append({
                'test': 'Wire Independence',
                'passed': passed,
                'details': {
                    'total_wires': len(wires),
                    'shared_segments': len(shared),
                    'group_1_wires': len(group_1),
                    'group_2_wires': len(group_2)
                }
            })

            if passed:
                print("\n✅ TEST 4 PASSED: All connections are independent")
            else:
                print(f"\n❌ TEST 4 FAILED: {len(shared)} shared segments found")

            return passed

        except Exception as e:
            print(f"\n❌ TEST 4 FAILED with exception: {e}")
            import traceback
            traceback.print_exc()
            self.results.append({
                'test': 'Wire Independence',
                'passed': False,
                'error': str(e)
            })
            return False

    def test_5_performance(self):
        """Test Case 5: Performance benchmarks for component avoidance routing"""
        print("\n" + "="*80)
        print("TEST 5: Performance Benchmarks")
        print("="*80)

        # Create complex test with many obstacles
        components = []

        # Add connection endpoints
        components.append({
            'ref': 'R1',
            'value': '1k',
            'type': 'resistor',
            'footprint': '0805',
            'position': (50.0, 50.0),
            'pins': {'1': (46.9, 50.0), '2': (53.1, 50.0)}
        })
        components.append({
            'ref': 'R2',
            'value': '1k',
            'type': 'resistor',
            'footprint': '0805',
            'position': (200.0, 50.0),
            'pins': {'1': (196.9, 50.0), '2': (203.1, 50.0)}
        })

        # Add grid of obstacles
        obstacle_count = 0
        for y in range(40, 70, 10):
            for x in range(80, 180, 15):
                obstacle_count += 1
                components.append({
                    'ref': f'C{obstacle_count}',
                    'value': '100nF',
                    'type': 'capacitor',
                    'footprint': '0805',
                    'position': (x, y),
                    'pins': {'1': (x - 3.1, y), '2': (x + 3.1, y)}
                })

        print(f"\nCreated test with {obstacle_count} obstacle components")

        test_bom = {'components': components}
        user_connections = "Connect R1 to R2"

        try:
            # Measure routing time
            start_time = time.time()

            result = self.service.enhance_base_schematic_with_connections(
                base_schematic_content="",
                user_connections=user_connections,
                bom_data=test_bom,
                wizard_session_id="test_performance",
                model="gpt-oss:120b"
            )

            routing_time = time.time() - start_time

            schematic = result['enhanced_schematic']
            wires = self.parse_wire_segments(schematic)

            print(f"\nRouting completed in {routing_time:.3f}s")
            print(f"Generated {len(wires)} wire segments")
            print(f"Average time per segment: {(routing_time/len(wires) if wires else 0):.3f}s")

            # Check if routing succeeded
            components_parsed = self.parse_components(schematic)

            # Verify no component crossings
            crossings = 0
            for wire in wires:
                for comp in components_parsed:
                    if comp['ref'] not in ['R1', 'R2']:
                        if self.check_wire_crosses_component(wire, comp):
                            crossings += 1

            print(f"\nComponent crossings: {crossings}")

            # Performance criteria:
            # 1. Routing time < 10 seconds for 20+ obstacles
            # 2. No component crossings
            # 3. Successfully generated wires

            time_threshold = 10.0  # seconds
            passed = (
                routing_time < time_threshold and
                crossings == 0 and
                len(wires) > 0
            )

            self.results.append({
                'test': 'Performance',
                'passed': passed,
                'details': {
                    'routing_time_s': routing_time,
                    'obstacle_count': obstacle_count,
                    'wire_segments': len(wires),
                    'crossings': crossings
                }
            })

            if passed:
                print(f"\n✅ TEST 5 PASSED: Routing completed in {routing_time:.3f}s with no crossings")
            else:
                print(f"\n❌ TEST 5 FAILED:")
                if routing_time >= time_threshold:
                    print(f"  - Routing time {routing_time:.3f}s >= {time_threshold}s")
                if crossings > 0:
                    print(f"  - Found {crossings} component crossings")
                if len(wires) == 0:
                    print(f"  - No wires generated")

            return passed

        except Exception as e:
            print(f"\n❌ TEST 5 FAILED with exception: {e}")
            import traceback
            traceback.print_exc()
            self.results.append({
                'test': 'Performance',
                'passed': False,
                'error': str(e)
            })
            return False

    def generate_report(self):
        """Generate comprehensive test report"""
        print("\n" + "="*80)
        print("TEST SUITE SUMMARY")
        print("="*80)

        total = len(self.results)
        passed = sum(1 for r in self.results if r.get('passed', False))

        print(f"\nTotal Tests: {total}")
        print(f"Passed: {passed}")
        print(f"Failed: {total - passed}")
        print(f"Success Rate: {(passed/total*100 if total > 0 else 0):.1f}%")

        print("\nDetailed Results:")
        print("-" * 80)

        for i, result in enumerate(self.results, 1):
            status = "✅ PASSED" if result.get('passed', False) else "❌ FAILED"
            print(f"\n{i}. {result['test']}: {status}")

            if 'details' in result:
                print("   Details:")
                for key, value in result['details'].items():
                    print(f"     - {key}: {value}")

            if 'error' in result:
                print(f"   Error: {result['error']}")

        print("\n" + "="*80)

        # Save results to JSON
        output_file = Path(__file__).parent / 'test_results_wire_routing.json'
        with open(output_file, 'w') as f:
            json.dump({
                'summary': {
                    'total': total,
                    'passed': passed,
                    'failed': total - passed,
                    'success_rate': passed/total*100 if total > 0 else 0
                },
                'results': self.results
            }, f, indent=2)

        print(f"\nResults saved to: {output_file}")

        return passed == total


def main():
    """Run all tests and generate report"""
    print("\n" + "="*80)
    print("AGENT 5 TEST SUITE: Independent Wire Routing with Component Avoidance")
    print("="*80)
    print("\nTest Suite Overview:")
    print("1. Component Avoidance - Wires route AROUND obstacles")
    print("2. User Scenario - Real-world capacitor to connector case")
    print("3. Clearance Verification - 2.54mm minimum clearance")
    print("4. Wire Independence - No shared wire segments")
    print("5. Performance - Routing time benchmarks")
    print("="*80)

    suite = TestIndependentWireRouting()

    # Run all tests
    results = []
    results.append(suite.test_1_component_avoidance())
    results.append(suite.test_2_user_scenario())
    results.append(suite.test_3_clearance_verification())
    results.append(suite.test_4_wire_independence())
    results.append(suite.test_5_performance())

    # Generate final report
    all_passed = suite.generate_report()

    if all_passed:
        print("\n🎉 ALL TESTS PASSED!")
        return 0
    else:
        print("\n⚠️  SOME TESTS FAILED - Review results above")
        return 1


if __name__ == "__main__":
    sys.exit(main())
