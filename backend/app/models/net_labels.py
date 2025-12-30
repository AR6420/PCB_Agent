"""
Net Label Models for KiCad Schematic Connectivity

This module defines data structures for net label assignment that replaces
physical wire generation with intelligent label-based connectivity.
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Optional, Set, Tuple, Union
from enum import Enum
import uuid
from dataclasses import dataclass

class LabelOrientation(str, Enum):
    """Label orientation angles in degrees"""
    HORIZONTAL = "0"
    VERTICAL_UP = "90" 
    HORIZONTAL_FLIPPED = "180"
    VERTICAL_DOWN = "270"

class NetPriority(str, Enum):
    """Net priority for label assignment conflicts"""
    CRITICAL = "critical"    # Power, ground, clocks
    HIGH = "high"           # Communication buses, resets
    MEDIUM = "medium"       # General signals
    LOW = "low"            # Optional connections

class CircuitPatternType(str, Enum):
    """Types of circuit patterns that can be detected"""
    POWER_RAIL = "power_rail"
    LED_DRIVER = "led_driver" 
    RC_FILTER = "rc_filter"
    CRYSTAL_OSCILLATOR = "crystal_oscillator"
    VOLTAGE_DIVIDER = "voltage_divider"
    PULL_UP_RESISTOR = "pull_up_resistor"
    DECOUPLING_CAPACITOR = "decoupling_capacitor"
    COMMUNICATION_BUS = "communication_bus"
    RESET_CIRCUIT = "reset_circuit"
    GENERIC_CONNECTION = "generic_connection"

@dataclass
class Position:
    """2D position with grid alignment"""
    x: float
    y: float
    
    def snap_to_grid(self, grid_size: float = 2.54) -> 'Position':
        """Snap position to KiCad standard grid"""
        return Position(
            x=round(self.x / grid_size) * grid_size,
            y=round(self.y / grid_size) * grid_size
        )

class NetLabel(BaseModel):
    """
    Net label for creating electrical connectivity without physical wires.
    
    In KiCad, labels with the same name automatically create electrical connections,
    eliminating the need for physical wire routing.
    """
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str = Field(..., description="Net name like 'VCC', 'GND', 'LED_DRIVE_1'")
    component_ref: str = Field(..., description="Component reference like 'U1', 'R1'")
    pin_number: str = Field(..., description="Pin number/name like '1', '2', 'VCC', 'GND'")
    position: Position = Field(..., description="Label position coordinates")
    orientation: LabelOrientation = Field(default=LabelOrientation.HORIZONTAL)
    priority: NetPriority = Field(default=NetPriority.MEDIUM)
    pattern_type: CircuitPatternType = Field(default=CircuitPatternType.GENERIC_CONNECTION)
    auto_generated: bool = Field(default=True, description="Whether label was auto-generated")
    
    class Config:
        use_enum_values = True

class NetAssignmentRule(BaseModel):
    """
    Rule for assigning net labels based on circuit patterns.
    
    Defines how components should be connected based on their types,
    reference designators, values, and positions.
    """
    rule_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str = Field(..., description="Human-readable rule name")
    pattern_type: CircuitPatternType
    component_patterns: List[str] = Field(..., description="Component patterns to match (e.g., ['R*', 'LED*'])")
    net_names: List[str] = Field(..., description="Net names to assign")
    pin_mapping: Dict[str, str] = Field(..., description="Component pattern -> pin number mapping")
    priority: int = Field(default=100, description="Rule precedence (lower = higher priority)")
    conditions: Dict[str, str] = Field(default_factory=dict, description="Additional matching conditions")
    enabled: bool = Field(default=True)
    
    class Config:
        use_enum_values = True

class LabelPositionCalculator(BaseModel):
    """
    Calculator for optimal label placement avoiding overlaps and conflicts.
    
    Determines the best position and orientation for labels based on component
    layout, pin directions, and existing labels.
    """
    grid_size: float = Field(default=2.54, description="KiCad standard grid size in mm")
    label_offset: float = Field(default=2.54, description="Distance from pin to label")
    min_spacing: float = Field(default=5.08, description="Minimum spacing between labels")
    avoid_zones: List[Tuple[float, float, float, float]] = Field(default_factory=list)
    
    def calculate_position(self, 
                         component_pos: Position,
                         pin_offset: Position, 
                         existing_labels: List[NetLabel]) -> Tuple[Position, LabelOrientation]:
        """
        Calculate optimal label position and orientation.
        
        Args:
            component_pos: Component center position
            pin_offset: Pin offset from component center
            existing_labels: Already placed labels to avoid
            
        Returns:
            Tuple of (position, orientation) for the label
        """
        pin_pos = Position(
            x=component_pos.x + pin_offset.x,
            y=component_pos.y + pin_offset.y
        )
        
        # Determine label orientation based on pin direction
        orientation = self._determine_orientation(pin_offset)
        
        # Calculate label position offset from pin
        label_pos = self._calculate_label_offset(pin_pos, orientation)
        
        # Check for conflicts and adjust if needed
        final_pos = self._avoid_conflicts(label_pos, existing_labels)
        
        return final_pos.snap_to_grid(self.grid_size), orientation
    
    def _determine_orientation(self, pin_offset: Position) -> LabelOrientation:
        """Determine label orientation based on pin direction"""
        if abs(pin_offset.x) > abs(pin_offset.y):
            # Pin is horizontal
            return LabelOrientation.HORIZONTAL if pin_offset.x > 0 else LabelOrientation.HORIZONTAL_FLIPPED
        else:
            # Pin is vertical
            return LabelOrientation.VERTICAL_UP if pin_offset.y > 0 else LabelOrientation.VERTICAL_DOWN
    
    def _calculate_label_offset(self, pin_pos: Position, orientation: LabelOrientation) -> Position:
        """Calculate label position offset from pin position"""
        offset_map = {
            LabelOrientation.HORIZONTAL: Position(self.label_offset, 0),
            LabelOrientation.HORIZONTAL_FLIPPED: Position(-self.label_offset, 0),
            LabelOrientation.VERTICAL_UP: Position(0, self.label_offset),
            LabelOrientation.VERTICAL_DOWN: Position(0, -self.label_offset)
        }
        
        offset = offset_map[orientation]
        return Position(pin_pos.x + offset.x, pin_pos.y + offset.y)
    
    def _avoid_conflicts(self, proposed_pos: Position, existing_labels: List[NetLabel]) -> Position:
        """Adjust position to avoid conflicts with existing labels"""
        final_pos = proposed_pos
        
        for existing_label in existing_labels:
            distance = ((final_pos.x - existing_label.position.x) ** 2 + 
                       (final_pos.y - existing_label.position.y) ** 2) ** 0.5
            
            if distance < self.min_spacing:
                # Move label to avoid conflict
                final_pos = Position(
                    x=final_pos.x + self.min_spacing,
                    y=final_pos.y
                )
        
        return final_pos

class ComponentPinInfo(BaseModel):
    """Information about a component pin for label assignment"""
    component_ref: str
    pin_number: str
    pin_name: str
    component_type: str
    component_value: str
    position: Position
    pin_type: str = Field(default="passive")  # power_in, power_out, input, output, bidirectional, passive
    net_assignment: Optional[str] = None

class CircuitPattern(BaseModel):
    """Detected circuit pattern with component relationships"""
    pattern_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    pattern_type: CircuitPatternType
    components: List[str] = Field(..., description="Component references involved")
    nets: List[str] = Field(..., description="Net names for this pattern")
    confidence: float = Field(default=1.0, description="Pattern detection confidence (0.0-1.0)")
    description: str = Field(default="", description="Pattern description")
    
    class Config:
        use_enum_values = True

class LabelAssignmentResult(BaseModel):
    """Result of net label assignment process"""
    labels: List[NetLabel] = Field(default_factory=list)
    patterns: List[CircuitPattern] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
    statistics: Dict[str, int] = Field(default_factory=dict)
    
    def add_statistics(self):
        """Calculate and add assignment statistics"""
        self.statistics = {
            "total_labels": len(self.labels),
            "total_patterns": len(self.patterns),
            "power_labels": len([l for l in self.labels if "VCC" in l.name or "VDD" in l.name]),
            "ground_labels": len([l for l in self.labels if "GND" in l.name or "VSS" in l.name]),
            "signal_labels": len([l for l in self.labels if l.priority == NetPriority.MEDIUM]),
            "auto_generated": len([l for l in self.labels if l.auto_generated]),
            "unique_nets": len(set(l.name for l in self.labels))
        }