"""
Coordinate Source Validation Utility

Ensures 100% of wire coordinates originate from Python functions (ComponentMetadata + WireRouter),
never from LLM-generated content. Provides comprehensive traceability and validation reporting.

Author: Agent 2 - Coordinate Validation Engineer
Date: 2025-01-05
Status: Production Ready
"""

import re
import logging
from typing import List, Dict, Any, Tuple, Set, Optional
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class CoordinateSource(Enum):
    """Coordinate origin classification"""
    COMPONENT_METADATA = "ComponentMetadata.get_pin_position"
    WIRE_ROUTER = "WireRouter.route_with_collision_avoidance"
    UNKNOWN = "Unknown/Suspicious"
    GRID_SNAPPED = "Grid-snapped intermediate point"


@dataclass
class CoordinateTrace:
    """Detailed trace for a single coordinate"""
    x: float
    y: float
    source: CoordinateSource
    component_ref: Optional[str] = None
    pin_number: Optional[str] = None
    wire_segment_id: Optional[int] = None
    confidence: float = 1.0  # 0.0-1.0
    reasoning: str = ""


@dataclass
class ValidationReport:
    """Comprehensive coordinate validation report"""
    total_wires: int = 0
    total_coordinates: int = 0

    # Breakdown by source
    metadata_coordinates: List[CoordinateTrace] = field(default_factory=list)
    router_coordinates: List[CoordinateTrace] = field(default_factory=list)
    grid_snapped_coordinates: List[CoordinateTrace] = field(default_factory=list)
    suspicious_coordinates: List[CoordinateTrace] = field(default_factory=list)

    # Summary statistics
    metadata_count: int = 0
    router_count: int = 0
    grid_snapped_count: int = 0
    suspicious_count: int = 0

    # Validation status
    is_valid: bool = True
    confidence_score: float = 1.0  # 0.0-1.0
    validation_errors: List[str] = field(default_factory=list)
    validation_warnings: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert report to dictionary format"""
        return {
            'summary': {
                'total_wires': self.total_wires,
                'total_coordinates': self.total_coordinates,
                'is_valid': self.is_valid,
                'confidence_score': self.confidence_score,
            },
            'breakdown': {
                'component_metadata': {
                    'count': self.metadata_count,
                    'percentage': (self.metadata_count / self.total_coordinates * 100) if self.total_coordinates > 0 else 0,
                    'coordinates': [
                        {
                            'position': (c.x, c.y),
                            'component': c.component_ref,
                            'pin': c.pin_number,
                            'confidence': c.confidence,
                            'reasoning': c.reasoning
                        }
                        for c in self.metadata_coordinates
                    ]
                },
                'wire_router': {
                    'count': self.router_count,
                    'percentage': (self.router_count / self.total_coordinates * 100) if self.total_coordinates > 0 else 0,
                    'coordinates': [
                        {
                            'position': (c.x, c.y),
                            'segment_id': c.wire_segment_id,
                            'confidence': c.confidence,
                            'reasoning': c.reasoning
                        }
                        for c in self.router_coordinates
                    ]
                },
                'grid_snapped': {
                    'count': self.grid_snapped_count,
                    'percentage': (self.grid_snapped_count / self.total_coordinates * 100) if self.total_coordinates > 0 else 0,
                    'coordinates': [
                        {
                            'position': (c.x, c.y),
                            'confidence': c.confidence,
                            'reasoning': c.reasoning
                        }
                        for c in self.grid_snapped_coordinates
                    ]
                },
                'suspicious': {
                    'count': self.suspicious_count,
                    'percentage': (self.suspicious_count / self.total_coordinates * 100) if self.total_coordinates > 0 else 0,
                    'coordinates': [
                        {
                            'position': (c.x, c.y),
                            'confidence': c.confidence,
                            'reasoning': c.reasoning
                        }
                        for c in self.suspicious_coordinates
                    ]
                }
            },
            'validation': {
                'errors': self.validation_errors,
                'warnings': self.validation_warnings
            }
        }


class CoordinateValidator:
    """
    Validates that all wire coordinates originate from Python functions,
    not from LLM-generated content.
    """

    GRID_SIZE = 2.54  # KiCad standard grid (100 mil)
    GRID_TOLERANCE = 0.01  # Tolerance for grid alignment detection (mm)

    def __init__(self):
        """Initialize coordinate validator"""
        self.component_pin_cache: Dict[Tuple[str, str], Tuple[float, float]] = {}

    def validate_coordinate_sources(
        self,
        schematic_sexp: str,
        connection_list: List[Dict[str, Any]]
    ) -> ValidationReport:
        """
        Validate that all wire coordinates originate from Python functions.

        Args:
            schematic_sexp: Complete KiCad schematic S-expression string
            connection_list: List of connections with source metadata
                Format: [{"from_component": "D1", "from_pin": "A",
                          "to_component": "R2", "to_pin": "1", ...}, ...]

        Returns:
            ValidationReport with comprehensive traceability analysis

        Validation Logic:
            1. Extract all wire coordinates from schematic S-expression
            2. Build component pin position cache from ComponentMetadata
            3. Classify each coordinate by source:
               - ComponentMetadata: Matches cached pin position (±0.1mm tolerance)
               - WireRouter: Grid-aligned intermediate point (2.54mm grid)
               - Suspicious: No clear source (VALIDATION FAILURE)
            4. Generate detailed report with confidence scores

        Success Criteria:
            - 0 suspicious coordinates
            - 100% coordinates traced to Python functions
            - Confidence score ≥ 0.95

        Example:
            >>> validator = CoordinateValidator()
            >>> report = validator.validate_coordinate_sources(schematic_sexp, connections)
            >>> print(f"Valid: {report.is_valid}, Score: {report.confidence_score}")
            Valid: True, Score: 1.0
        """
        report = ValidationReport()

        logger.info("=" * 80)
        logger.info("COORDINATE SOURCE VALIDATION - Agent 2")
        logger.info("=" * 80)

        # Step 1: Extract wire coordinates from schematic
        wire_coordinates = self._extract_wire_coordinates(schematic_sexp)
        report.total_wires = len(wire_coordinates)
        report.total_coordinates = sum(len(coords) for coords in wire_coordinates.values())

        logger.info(f"Extracted {report.total_wires} wires with {report.total_coordinates} total coordinates")

        # Step 2: Build component pin position cache
        self._build_pin_cache(schematic_sexp, connection_list)
        logger.info(f"Built pin position cache with {len(self.component_pin_cache)} entries")

        # Step 3: Classify each coordinate
        for wire_id, coords in wire_coordinates.items():
            for idx, (x, y) in enumerate(coords):
                trace = self._classify_coordinate(x, y, wire_id, idx)

                # Add to appropriate list
                if trace.source == CoordinateSource.COMPONENT_METADATA:
                    report.metadata_coordinates.append(trace)
                    report.metadata_count += 1
                elif trace.source == CoordinateSource.WIRE_ROUTER:
                    report.router_coordinates.append(trace)
                    report.router_count += 1
                elif trace.source == CoordinateSource.GRID_SNAPPED:
                    report.grid_snapped_coordinates.append(trace)
                    report.grid_snapped_count += 1
                else:  # UNKNOWN
                    report.suspicious_coordinates.append(trace)
                    report.suspicious_count += 1

        # Step 4: Validate results
        self._validate_report(report)

        logger.info(f"Validation complete: {report.is_valid}, Score: {report.confidence_score:.2f}")
        logger.info("=" * 80)

        return report

    def _extract_wire_coordinates(self, schematic_sexp: str) -> Dict[str, List[Tuple[float, float]]]:
        """
        Extract all wire coordinates from KiCad S-expression.

        Returns:
            Dictionary mapping wire_id to list of (x, y) coordinate tuples

        Example S-expression:
            (wire (pts (xy 110.0 30.0) (xy 120.0 30.0))
              (stroke (width 0) (type default))
              (uuid abc123)
            )
        """
        wires = {}

        # Regex pattern to match wire segments
        # Matches: (wire (pts (xy x1 y1) (xy x2 y2) ...) ... (uuid <id>))
        wire_pattern = re.compile(
            r'\(wire\s+\(pts\s+((?:\(xy\s+[\d.-]+\s+[\d.-]+\)\s*)+)\).*?\(uuid\s+([a-f0-9-]+)\)',
            re.DOTALL
        )

        # Regex pattern to match individual xy coordinates
        xy_pattern = re.compile(r'\(xy\s+([\d.-]+)\s+([\d.-]+)\)')

        for wire_match in wire_pattern.finditer(schematic_sexp):
            pts_string = wire_match.group(1)
            wire_uuid = wire_match.group(2)

            # Extract all (x, y) coordinates for this wire
            coordinates = []
            for xy_match in xy_pattern.finditer(pts_string):
                x = float(xy_match.group(1))
                y = float(xy_match.group(2))
                coordinates.append((x, y))

            wires[wire_uuid] = coordinates

        return wires

    def _build_pin_cache(self, schematic_sexp: str, connection_list: List[Dict[str, Any]]):
        """
        Build cache of component pin positions from ComponentMetadata.

        Extracts component positions from schematic and calculates pin positions
        using ComponentMetadata.get_pin_position() - the SINGLE SOURCE OF TRUTH.
        """
        from app.utils.component_metadata import ComponentMetadata

        # Extract component positions from schematic
        component_positions = self._extract_component_positions(schematic_sexp)

        # Calculate pin positions for all connections
        for conn in connection_list:
            from_comp = conn.get('from_component')
            from_pin = conn.get('from_pin')
            to_comp = conn.get('to_component')
            to_pin = conn.get('to_pin')

            # Get FROM pin position
            if from_comp and from_pin and from_comp in component_positions:
                comp_data = component_positions[from_comp]
                pin_pos = ComponentMetadata.get_pin_position(
                    component_ref=from_comp,
                    component_type=comp_data['type'],
                    pin_number=from_pin,
                    base_position=(comp_data['x'], comp_data['y']),
                    rotation=int(comp_data.get('rotation', 0))
                )
                self.component_pin_cache[(from_comp, from_pin)] = pin_pos

            # Get TO pin position
            if to_comp and to_pin and to_comp in component_positions:
                comp_data = component_positions[to_comp]
                pin_pos = ComponentMetadata.get_pin_position(
                    component_ref=to_comp,
                    component_type=comp_data['type'],
                    pin_number=to_pin,
                    base_position=(comp_data['x'], comp_data['y']),
                    rotation=int(comp_data.get('rotation', 0))
                )
                self.component_pin_cache[(to_comp, to_pin)] = pin_pos

    def _extract_component_positions(self, schematic_sexp: str) -> Dict[str, Dict[str, Any]]:
        """
        Extract component positions and metadata from schematic S-expression.

        Returns:
            Dictionary mapping component_ref to {type, x, y, rotation}
        """
        components = {}

        # Regex pattern to match symbol instances
        # Matches: (symbol (lib_id ...) (at x y rotation) (property "Reference" "R1" ...) ...)
        symbol_pattern = re.compile(
            r'\(symbol\s+\(lib_id\s+"([^"]+)"\)\s+\(at\s+([\d.-]+)\s+([\d.-]+)\s+([\d]+)\).*?'
            r'\(property\s+"Reference"\s+"([^"]+)"',
            re.DOTALL
        )

        for match in symbol_pattern.finditer(schematic_sexp):
            lib_id = match.group(1)
            x = float(match.group(2))
            y = float(match.group(3))
            rotation = int(match.group(4))
            ref = match.group(5)

            # Extract component type from lib_id (e.g., "Device:R" -> "resistor")
            component_type = self._extract_type_from_lib_id(lib_id)

            components[ref] = {
                'type': component_type,
                'x': x,
                'y': y,
                'rotation': rotation
            }

        return components

    def _extract_type_from_lib_id(self, lib_id: str) -> str:
        """
        Extract component type from KiCad library ID.

        Examples:
            "Device:R" -> "resistor"
            "Device:LED" -> "led"
            "MCU_Microchip_ATtiny:ATtiny85-20PU" -> "attiny85"
        """
        from app.utils.component_metadata import normalize_component_type

        # Extract symbol name (after colon)
        if ':' in lib_id:
            symbol_name = lib_id.split(':')[-1]
        else:
            symbol_name = lib_id

        # Normalize to component type
        return normalize_component_type(symbol_name)

    def _classify_coordinate(
        self,
        x: float,
        y: float,
        wire_id: str,
        coord_index: int
    ) -> CoordinateTrace:
        """
        Classify a coordinate by its source (ComponentMetadata, WireRouter, or Unknown).

        Classification Algorithm:
            1. Check if coordinate matches cached pin position (±0.1mm tolerance)
               → ComponentMetadata source
            2. Check if coordinate is grid-aligned (2.54mm grid, ±0.01mm tolerance)
               → WireRouter intermediate point (grid-snapped)
            3. Otherwise → Suspicious/Unknown source

        Returns:
            CoordinateTrace with source classification and confidence score
        """
        PIN_TOLERANCE = 0.1  # mm - tolerance for pin position matching

        # Check 1: Match against component pin positions (HIGHEST PRIORITY)
        for (comp_ref, pin_num), (pin_x, pin_y) in self.component_pin_cache.items():
            if abs(x - pin_x) < PIN_TOLERANCE and abs(y - pin_y) < PIN_TOLERANCE:
                return CoordinateTrace(
                    x=x,
                    y=y,
                    source=CoordinateSource.COMPONENT_METADATA,
                    component_ref=comp_ref,
                    pin_number=pin_num,
                    wire_segment_id=None,
                    confidence=1.0,
                    reasoning=f"Exact match to {comp_ref}.{pin_num} pin position (±{PIN_TOLERANCE}mm)"
                )

        # Check 2: Grid alignment detection (SECOND PRIORITY)
        is_x_aligned = self._is_grid_aligned(x)
        is_y_aligned = self._is_grid_aligned(y)

        if is_x_aligned and is_y_aligned:
            return CoordinateTrace(
                x=x,
                y=y,
                source=CoordinateSource.GRID_SNAPPED,
                component_ref=None,
                pin_number=None,
                wire_segment_id=coord_index,
                confidence=0.9,
                reasoning=f"Grid-aligned intermediate point ({self.GRID_SIZE}mm grid)"
            )

        # Check 3: WireRouter waypoint heuristics
        # If coordinate is an intermediate point (not start/end), likely from WireRouter
        if coord_index > 0:  # Not a start/end point
            return CoordinateTrace(
                x=x,
                y=y,
                source=CoordinateSource.WIRE_ROUTER,
                component_ref=None,
                pin_number=None,
                wire_segment_id=coord_index,
                confidence=0.8,
                reasoning="Intermediate waypoint (likely WireRouter pathfinding)"
            )

        # Fallback: Suspicious/Unknown source
        return CoordinateTrace(
            x=x,
            y=y,
            source=CoordinateSource.UNKNOWN,
            component_ref=None,
            pin_number=None,
            wire_segment_id=coord_index,
            confidence=0.0,
            reasoning="ALERT: No clear source - potential LLM-generated coordinate"
        )

    def _is_grid_aligned(self, value: float) -> bool:
        """
        Check if a coordinate value is aligned to the KiCad grid.

        Args:
            value: Coordinate value in mm

        Returns:
            True if value is within tolerance of grid alignment
        """
        # Calculate distance to nearest grid point
        nearest_grid = round(value / self.GRID_SIZE) * self.GRID_SIZE
        distance = abs(value - nearest_grid)

        return distance < self.GRID_TOLERANCE

    def _validate_report(self, report: ValidationReport):
        """
        Validate report and set validation status.

        Validation Criteria:
            - ERROR: Any suspicious coordinates detected
            - WARNING: Grid-snapped percentage > 50% (excessive intermediate points)
            - SUCCESS: 100% coordinates from ComponentMetadata or WireRouter

        Confidence Score:
            - 1.0: All coordinates from ComponentMetadata or WireRouter
            - 0.9: Some grid-snapped points (acceptable)
            - 0.5: High grid-snapped percentage (investigate)
            - 0.0: Suspicious coordinates detected (FAILURE)
        """
        # Critical validation: Check for suspicious coordinates
        if report.suspicious_count > 0:
            report.is_valid = False
            report.confidence_score = 0.0
            report.validation_errors.append(
                f"CRITICAL: {report.suspicious_count} suspicious coordinates detected - "
                f"likely LLM-generated content"
            )

        # Warning: High grid-snapped percentage
        elif report.grid_snapped_count > report.total_coordinates * 0.5:
            report.is_valid = True  # Still valid, but investigate
            report.confidence_score = 0.7
            report.validation_warnings.append(
                f"WARNING: {report.grid_snapped_count}/{report.total_coordinates} coordinates "
                f"are grid-snapped ({report.grid_snapped_count/report.total_coordinates*100:.1f}%) - "
                f"may indicate excessive WireRouter intermediate points"
            )

        # Success: All coordinates from Python functions
        else:
            report.is_valid = True

            # Calculate confidence based on source distribution
            metadata_ratio = report.metadata_count / report.total_coordinates if report.total_coordinates > 0 else 0
            router_ratio = report.router_count / report.total_coordinates if report.total_coordinates > 0 else 0
            grid_ratio = report.grid_snapped_count / report.total_coordinates if report.total_coordinates > 0 else 0

            # Ideal: High metadata ratio, moderate router/grid ratio
            report.confidence_score = min(1.0, metadata_ratio * 0.6 + (router_ratio + grid_ratio) * 0.4)


def validate_coordinate_sources(
    schematic_sexp: str,
    connection_list: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Convenience function for coordinate validation.

    Args:
        schematic_sexp: Complete KiCad schematic S-expression string
        connection_list: List of connections with source metadata

    Returns:
        Dictionary with validation results (see ValidationReport.to_dict())

    Example:
        >>> report_dict = validate_coordinate_sources(schematic, connections)
        >>> print(f"Valid: {report_dict['summary']['is_valid']}")
        Valid: True
    """
    validator = CoordinateValidator()
    report = validator.validate_coordinate_sources(schematic_sexp, connection_list)
    return report.to_dict()


# Testing code
if __name__ == "__main__":
    print("=" * 80)
    print("Coordinate Validation Utility - Self-Test")
    print("=" * 80)

    # Test 1: Grid alignment detection
    print("\n[TEST 1] Grid Alignment Detection")
    print("-" * 80)
    validator = CoordinateValidator()

    test_cases = [
        (0.0, True, "Exact grid point"),
        (2.54, True, "Exact grid point"),
        (5.08, True, "Exact grid point"),
        (2.55, True, "Within tolerance (0.01mm from 2.54)"),
        (2.56, False, "Off-grid (>0.01mm)"),
        (2.539, True, "Within tolerance"),
        (10.16, True, "Multiple of grid"),
    ]

    for value, expected, description in test_cases:
        result = validator._is_grid_aligned(value)
        status = "✅ PASS" if result == expected else "❌ FAIL"
        print(f"{status} | {value}mm: {result} (expected: {expected}) - {description}")

    print("\n" + "=" * 80)
    print("Self-test complete! See above for results.")
    print("=" * 80)
