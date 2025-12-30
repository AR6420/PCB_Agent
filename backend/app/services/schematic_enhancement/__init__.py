"""
Schematic Enhancement Services

Two-stage schematic generation system that enhances base KiCad schematics
with Connection Wizard connections.
"""

from .schematic_enhancer import SchematicEnhancer, Connection, EnhancementConfig, EnhancementResult
from .kicad_parser import KiCadParser, ParsedSchematic, Position, Component, NetLabel, Wire
from .connection_adder import ConnectionAdder, ConnectionRequest
from .wire_router import WireRouter, RoutingConstraints, RoutingStyle
from .enhancement_validator import EnhancementValidator, ValidationResult, ValidationIssue

__all__ = [
    # Main services
    'SchematicEnhancer',
    'KiCadParser', 
    'ParsedSchematic',
    'ConnectionAdder',
    'WireRouter',
    'EnhancementValidator',
    # Data models
    'Connection',
    'EnhancementConfig',
    'EnhancementResult',
    'Position',
    'Component', 
    'NetLabel',
    'Wire',
    'ConnectionRequest',
    'RoutingConstraints',
    'RoutingStyle',
    'ValidationResult',
    'ValidationIssue'
]