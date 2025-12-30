"""
Agent 2: Expected Pin Position Calculator

Calculates expected pin positions using ComponentMetadata for comparison with actual wire endpoints.

Input: schematic_wire_analysis.json (from Agent 1)
Output: expected_pin_positions.json (for Agent 3)
"""

import json
import sys
from typing import Dict, List, Tuple, Any
from app.utils.component_metadata import ComponentMetadata


def load_agent1_report(filepath: str = 'schematic_wire_analysis.json') -> Dict:
    """Load Agent 1's schematic analysis report."""
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def infer_pin_from_wire_endpoint(component_ref: str, component_data: Dict,
                                  wire_endpoint: Dict[str, float],
                                  components: Dict) -> str:
    """
    Infer which pin of a component is connected based on wire endpoint proximity.

    Args:
        component_ref: Component reference (e.g., "C4", "LED2")
        component_data: Component metadata from Agent 1
        wire_endpoint: Wire endpoint coordinates {'x': float, 'y': float}
        components: All components data for context

    Returns:
        Pin number/name (e.g., "1", "2", "A", "K")
    """
    component_type = component_data['component_type']
    position = component_data['position']
    rotation = component_data['rotation']

    # Get all pin definitions for this component type
    from app.utils.component_metadata import COMPONENT_SIZES

    if component_type not in COMPONENT_SIZES:
        return "1"  # Default to pin 1

    pin_config = COMPONENT_SIZES[component_type].get('pins', {})

    if not pin_config:
        return "1"

    # Calculate distance from wire endpoint to each pin
    min_distance = float('inf')
    closest_pin = None

    for pin_name in pin_config.keys():
        pin_pos = ComponentMetadata.get_pin_position(
            component_ref=component_ref,
            component_type=component_type,
            pin_number=pin_name,
            base_position=(position['x'], position['y']),
            rotation=int(rotation)
        )

        if pin_pos:
            distance = ((pin_pos[0] - wire_endpoint['x'])**2 +
                       (pin_pos[1] - wire_endpoint['y'])**2)**0.5

            if distance < min_distance:
                min_distance = distance
                closest_pin = pin_name

    return closest_pin if closest_pin else "1"


def calculate_expected_positions(agent1_report: Dict) -> Dict[str, Any]:
    """
    Calculate expected pin positions for all wire endpoints.

    Returns structured data comparing expected vs actual coordinates.
    """
    components = agent1_report['components']
    wires = agent1_report['wires']

    results = []

    for wire in wires:
        wire_id = wire['wire_id']
        from_comp = wire['from_component']
        to_comp = wire['to_component']

        print(f"\n🔍 Analyzing Wire {wire_id}: {from_comp} → {to_comp}")

        # Skip if components not found
        if from_comp not in components or to_comp not in components:
            print(f"⚠️  Component not found in database")
            continue

        from_data = components[from_comp]
        to_data = components[to_comp]

        # Infer which pins are connected
        from_pin = infer_pin_from_wire_endpoint(
            from_comp, from_data, wire['start'], components
        )
        to_pin = infer_pin_from_wire_endpoint(
            to_comp, to_data, wire['end'], components
        )

        print(f"   From: {from_comp} pin {from_pin}")
        print(f"   To: {to_comp} pin {to_pin}")

        # Calculate expected pin positions using ComponentMetadata
        expected_from = ComponentMetadata.get_pin_position(
            component_ref=from_comp,
            component_type=from_data['component_type'],
            pin_number=from_pin,
            base_position=(from_data['position']['x'], from_data['position']['y']),
            rotation=int(from_data['rotation'])
        )

        expected_to = ComponentMetadata.get_pin_position(
            component_ref=to_comp,
            component_type=to_data['component_type'],
            pin_number=to_pin,
            base_position=(to_data['position']['x'], to_data['position']['y']),
            rotation=int(to_data['rotation'])
        )

        # Get actual wire coordinates
        actual_from = (wire['start']['x'], wire['start']['y'])
        actual_to = (wire['end']['x'], wire['end']['y'])

        # Calculate discrepancies
        from_delta_x = actual_from[0] - expected_from[0] if expected_from else None
        from_delta_y = actual_from[1] - expected_from[1] if expected_from else None
        to_delta_x = actual_to[0] - expected_to[0] if expected_to else None
        to_delta_y = actual_to[1] - expected_to[1] if expected_to else None

        # Calculate total error
        from_error = ((from_delta_x**2 + from_delta_y**2)**0.5
                     if from_delta_x is not None else None)
        to_error = ((to_delta_x**2 + to_delta_y**2)**0.5
                   if to_delta_x is not None else None)

        result = {
            'wire_id': wire_id,
            'connection': f"{from_comp}.{from_pin} → {to_comp}.{to_pin}",
            'from_component': {
                'reference': from_comp,
                'type': from_data['component_type'],
                'pin': from_pin,
                'position': from_data['position'],
                'rotation': from_data['rotation']
            },
            'to_component': {
                'reference': to_comp,
                'type': to_data['component_type'],
                'pin': to_pin,
                'position': to_data['position'],
                'rotation': to_data['rotation']
            },
            'from_endpoint': {
                'actual': actual_from,
                'expected': expected_from,
                'delta_x': from_delta_x,
                'delta_y': from_delta_y,
                'total_error_mm': from_error
            },
            'to_endpoint': {
                'actual': actual_to,
                'expected': expected_to,
                'delta_x': to_delta_x,
                'delta_y': to_delta_y,
                'total_error_mm': to_error
            }
        }

        results.append(result)

        # Print comparison
        print(f"\n   FROM ENDPOINT:")
        print(f"     Expected: ({expected_from[0]:.3f}, {expected_from[1]:.3f})")
        print(f"     Actual:   ({actual_from[0]:.3f}, {actual_from[1]:.3f})")
        if from_delta_x is not None:
            print(f"     Delta:    (Δx={from_delta_x:+.3f}, Δy={from_delta_y:+.3f})")
            print(f"     Error:    {from_error:.3f} mm")

        print(f"\n   TO ENDPOINT:")
        print(f"     Expected: ({expected_to[0]:.3f}, {expected_to[1]:.3f})")
        print(f"     Actual:   ({actual_to[0]:.3f}, {actual_to[1]:.3f})")
        if to_delta_x is not None:
            print(f"     Delta:    (Δx={to_delta_x:+.3f}, Δy={to_delta_y:+.3f})")
            print(f"     Error:    {to_error:.3f} mm")

    return {'pin_comparisons': results}


def generate_summary_statistics(results: Dict) -> Dict[str, Any]:
    """Generate summary statistics on discrepancies."""
    comparisons = results['pin_comparisons']

    total_endpoints = len(comparisons) * 2

    errors = []
    for comp in comparisons:
        if comp['from_endpoint']['total_error_mm'] is not None:
            errors.append(comp['from_endpoint']['total_error_mm'])
        if comp['to_endpoint']['total_error_mm'] is not None:
            errors.append(comp['to_endpoint']['total_error_mm'])

    if errors:
        avg_error = sum(errors) / len(errors)
        max_error = max(errors)
        min_error = min(errors)
    else:
        avg_error = max_error = min_error = 0.0

    # Count how many endpoints have significant errors (>0.1mm)
    significant_errors = sum(1 for e in errors if e > 0.1)

    return {
        'total_endpoints_analyzed': total_endpoints,
        'average_error_mm': avg_error,
        'max_error_mm': max_error,
        'min_error_mm': min_error,
        'endpoints_with_significant_error': significant_errors,
        'error_threshold_mm': 0.1
    }


def main():
    """Main execution function."""

    print("Agent 2: Calculating expected pin positions using ComponentMetadata...")

    # Load Agent 1 report
    print("\n📥 Loading Agent 1 analysis report...")
    agent1_report = load_agent1_report()
    print(f"✅ Loaded {len(agent1_report['wires'])} wires, {len(agent1_report['components'])} components")

    # Calculate expected positions
    print("\n🧮 Calculating expected pin positions...")
    results = calculate_expected_positions(agent1_report)

    # Generate statistics
    print("\n📊 Generating summary statistics...")
    stats = generate_summary_statistics(results)

    # Combine results
    output = {
        'summary_statistics': stats,
        'detailed_comparisons': results['pin_comparisons']
    }

    # Save output
    output_path = 'expected_pin_positions.json'
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2)

    print(f"\n✅ Analysis saved to '{output_path}'")

    # Print summary
    print("\n" + "="*80)
    print("AGENT 2 DELIVERABLE SUMMARY")
    print("="*80)
    print(f"Total Endpoints Analyzed: {stats['total_endpoints_analyzed']}")
    print(f"Average Error: {stats['average_error_mm']:.3f} mm")
    print(f"Max Error: {stats['max_error_mm']:.3f} mm")
    print(f"Min Error: {stats['min_error_mm']:.3f} mm")
    print(f"Endpoints with Significant Error (>0.1mm): {stats['endpoints_with_significant_error']}")

    print("\n✅ Agent 2 complete. Output ready for Agent 3 (discrepancy analyzer).")


if __name__ == '__main__':
    main()
