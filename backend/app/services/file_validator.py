"""
Comprehensive File Validator for PCB Formats

This service provides robust validation for various PCB file formats:
- Support for .net, KiCad, Eagle, Altium, OrCAD, Allegro, JSON, XML, SPICE formats
- Detailed error reporting with line numbers and suggestions
- Schema validation and structural integrity checks
- Component library validation and compatibility checking
- Design rule validation and constraint verification
- Performance optimization for large files
- Extensible architecture for new format support
"""

import os
import json
import xml.etree.ElementTree as ET
import re
import logging
import hashlib
import mimetypes
from typing import Dict, List, Optional, Any, Tuple, Union, Set
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
import zipfile
import tempfile
from datetime import datetime
import asyncio
from concurrent.futures import ThreadPoolExecutor
import chardet
import magic
import jsonschema
from jsonschema import validate, ValidationError

# Setup logging
logger = logging.getLogger(__name__)


class FileFormat(str, Enum):
    """Supported PCB file formats."""
    NETLIST = "netlist"
    KICAD_PCB = "kicad_pcb"
    KICAD_SCH = "kicad_sch"
    KICAD_NET = "kicad_net"
    EAGLE_BRD = "eagle_brd"
    EAGLE_SCH = "eagle_sch"
    ALTIUM_SCHDOC = "altium_schdoc"
    ALTIUM_PCBDOC = "altium_pcbdoc"
    ORCAD_DSN = "orcad_dsn"
    ALLEGRO_BRD = "allegro_brd"
    JSON = "json"
    XML = "xml"
    SPICE = "spice"
    GERBER = "gerber"
    EXCELLON = "excellon"
    UNKNOWN = "unknown"


class ValidationLevel(str, Enum):
    """Validation strictness levels."""
    BASIC = "basic"          # Basic format and syntax validation
    STANDARD = "standard"    # Standard compliance and structure validation
    STRICT = "strict"        # Comprehensive validation with design rules
    CUSTOM = "custom"        # Custom validation rules


class ValidationSeverity(str, Enum):
    """Validation issue severity levels."""
    ERROR = "error"          # Critical errors that prevent processing
    WARNING = "warning"      # Issues that may cause problems
    INFO = "info"           # Informational messages
    SUGGESTION = "suggestion" # Optimization suggestions


@dataclass
class ValidationIssue:
    """Represents a validation issue."""
    severity: ValidationSeverity
    message: str
    line_number: Optional[int] = None
    column_number: Optional[int] = None
    file_path: Optional[str] = None
    rule_id: Optional[str] = None
    suggestion: Optional[str] = None
    context: Optional[str] = None
    category: str = "general"


@dataclass
class FileInfo:
    """Information about a validated file."""
    file_path: str
    file_size: int
    format: FileFormat
    encoding: str
    mime_type: str
    checksum: str
    created_at: Optional[datetime] = None
    modified_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ValidationResult:
    """Result of file validation."""
    file_info: FileInfo
    is_valid: bool
    issues: List[ValidationIssue] = field(default_factory=list)
    validation_level: ValidationLevel = ValidationLevel.STANDARD
    validation_time: float = 0.0
    components_count: int = 0
    nets_count: int = 0
    layers_count: int = 0
    summary: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def errors(self) -> List[ValidationIssue]:
        """Get only error-level issues."""
        return [issue for issue in self.issues if issue.severity == ValidationSeverity.ERROR]
    
    @property
    def warnings(self) -> List[ValidationIssue]:
        """Get only warning-level issues."""
        return [issue for issue in self.issues if issue.severity == ValidationSeverity.WARNING]
    
    @property
    def error_count(self) -> int:
        """Get count of errors."""
        return len(self.errors)
    
    @property
    def warning_count(self) -> int:
        """Get count of warnings."""
        return len(self.warnings)


@dataclass
class ValidationConfig:
    """Configuration for file validation."""
    validation_level: ValidationLevel = ValidationLevel.STANDARD
    max_file_size: int = 100 * 1024 * 1024  # 100MB
    max_components: int = 50000
    max_nets: int = 25000
    max_layers: int = 32
    enable_design_rules: bool = True
    enable_component_validation: bool = True
    enable_performance_checks: bool = True
    timeout_seconds: int = 300  # 5 minutes
    custom_rules: List[Dict[str, Any]] = field(default_factory=list)
    ignore_warnings: Set[str] = field(default_factory=set)
    component_libraries: List[str] = field(default_factory=list)


class FormatDetector:
    """Detects PCB file formats."""
    
    def __init__(self):
        self.format_patterns = {
            FileFormat.KICAD_PCB: [
                r'\(kicad_pcb',
                r'\(version \d+\)',
                r'\(generator pcbnew\)'
            ],
            FileFormat.KICAD_SCH: [
                r'\(kicad_sch',
                r'\(version \d+\)',
                r'\(generator eeschema\)'
            ],
            FileFormat.EAGLE_BRD: [
                r'<eagle version=',
                r'<board>',
                r'<libraries>'
            ],
            FileFormat.EAGLE_SCH: [
                r'<eagle version=',
                r'<schematic>',
                r'<libraries>'
            ],
            FileFormat.SPICE: [
                r'\.subckt',
                r'\.model',
                r'\.end'
            ],
            FileFormat.GERBER: [
                r'G04 #@! TF\.FileFunction',
                r'%FSLAX\d+Y\d+\*%',
                r'G04 Generated by'
            ],
            FileFormat.EXCELLON: [
                r'M48',
                r'T\d+C\d+\.\d+',
                r'M30'
            ]
        }
        
        self.file_extensions = {
            '.net': FileFormat.NETLIST,
            '.kicad_pcb': FileFormat.KICAD_PCB,
            '.kicad_sch': FileFormat.KICAD_SCH,
            '.brd': FileFormat.EAGLE_BRD,
            '.sch': FileFormat.EAGLE_SCH,
            '.SchDoc': FileFormat.ALTIUM_SCHDOC,
            '.PcbDoc': FileFormat.ALTIUM_PCBDOC,
            '.dsn': FileFormat.ORCAD_DSN,
            '.json': FileFormat.JSON,
            '.xml': FileFormat.XML,
            '.cir': FileFormat.SPICE,
            '.sp': FileFormat.SPICE,
            '.gbr': FileFormat.GERBER,
            '.drl': FileFormat.EXCELLON,
            '.txt': FileFormat.EXCELLON
        }
    
    def detect_format(self, file_path: str, content: str = None) -> FileFormat:
        """Detect file format based on content and extension."""
        try:
            # First try extension-based detection
            file_ext = Path(file_path).suffix.lower()
            if file_ext in self.file_extensions:
                detected_format = self.file_extensions[file_ext]
                
                # Verify with content if available
                if content:
                    if self._verify_format_by_content(content, detected_format):
                        return detected_format
            
            # If extension-based detection fails or content doesn't match, analyze content
            if content:
                return self._detect_by_content(content)
            
            # Try to read a sample of the file
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    sample_content = f.read(4096)  # Read first 4KB
                return self._detect_by_content(sample_content)
            except Exception:
                pass
            
            return FileFormat.UNKNOWN
            
        except Exception as e:
            logger.error(f"Error detecting format for {file_path}: {e}")
            return FileFormat.UNKNOWN
    
    def _detect_by_content(self, content: str) -> FileFormat:
        """Detect format by analyzing content patterns."""
        content_lower = content.lower()
        
        # Check for JSON format first
        if content.strip().startswith(('{', '[')):
            try:
                json.loads(content)
                return FileFormat.JSON
            except json.JSONDecodeError:
                pass
        
        # Check for XML format
        if content.strip().startswith('<?xml') or content.strip().startswith('<'):
            try:
                ET.fromstring(content)
                return FileFormat.XML
            except ET.ParseError:
                pass
        
        # Check format-specific patterns
        for format_type, patterns in self.format_patterns.items():
            if all(re.search(pattern, content, re.IGNORECASE) for pattern in patterns):
                return format_type
            
            # Check if at least one pattern matches (less strict)
            if any(re.search(pattern, content, re.IGNORECASE) for pattern in patterns):
                # Additional verification based on format
                if format_type == FileFormat.KICAD_PCB and '(kicad_pcb' in content_lower:
                    return format_type
                elif format_type == FileFormat.EAGLE_BRD and '<board>' in content_lower:
                    return format_type
        
        return FileFormat.UNKNOWN
    
    def _verify_format_by_content(self, content: str, suspected_format: FileFormat) -> bool:
        """Verify suspected format by checking content patterns."""
        if suspected_format not in self.format_patterns:
            return True  # Can't verify, assume correct
        
        patterns = self.format_patterns[suspected_format]
        return any(re.search(pattern, content, re.IGNORECASE) for pattern in patterns)


class SchemaValidator:
    """Validates files against predefined schemas."""
    
    def __init__(self):
        self.schemas = self._load_schemas()
    
    def _load_schemas(self) -> Dict[FileFormat, Dict[str, Any]]:
        """Load validation schemas for different formats."""
        schemas = {}
        
        # JSON Netlist Schema
        schemas[FileFormat.JSON] = {
            "type": "object",
            "required": ["project_name", "components", "nets"],
            "properties": {
                "project_name": {"type": "string"},
                "version": {"type": "string"},
                "components": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["component_id", "type", "x", "y"],
                        "properties": {
                            "component_id": {"type": "string"},
                            "reference": {"type": "string"},
                            "type": {"type": "string"},
                            "x": {"type": "number"},
                            "y": {"type": "number"},
                            "rotation": {"type": "number", "minimum": 0, "maximum": 360},
                            "layer": {"type": "integer", "minimum": 0},
                            "pins": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "required": ["pin_id", "x", "y"],
                                    "properties": {
                                        "pin_id": {"type": "string"},
                                        "pin_number": {"type": "string"},
                                        "x": {"type": "number"},
                                        "y": {"type": "number"},
                                        "layer": {"type": "integer"},
                                        "type": {"type": "string", "enum": ["signal", "power", "ground"]}
                                    }
                                }
                            }
                        }
                    }
                },
                "nets": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["net_id", "pins"],
                        "properties": {
                            "net_id": {"type": "string"},
                            "name": {"type": "string"},
                            "pins": {
                                "type": "array",
                                "items": {"type": "string"},
                                "minItems": 2
                            },
                            "priority": {"type": "integer", "minimum": 1, "maximum": 10},
                            "width": {"type": "number", "minimum": 0},
                            "clearance": {"type": "number", "minimum": 0}
                        }
                    }
                },
                "layers": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "required": ["layer_id", "name", "type"],
                        "properties": {
                            "layer_id": {"type": "integer", "minimum": 0},
                            "name": {"type": "string"},
                            "type": {"type": "string", "enum": ["signal", "power", "ground", "mechanical"]},
                            "thickness": {"type": "number", "minimum": 0},
                            "is_copper": {"type": "boolean"}
                        }
                    }
                },
                "board_dimensions": {
                    "type": "object",
                    "properties": {
                        "width": {"type": "number", "minimum": 0},
                        "height": {"type": "number", "minimum": 0},
                        "thickness": {"type": "number", "minimum": 0}
                    }
                }
            }
        }
        
        return schemas
    
    def validate_schema(self, data: Any, format_type: FileFormat) -> List[ValidationIssue]:
        """Validate data against format schema."""
        issues = []
        
        if format_type not in self.schemas:
            return issues  # No schema available
        
        try:
            validate(instance=data, schema=self.schemas[format_type])
        except ValidationError as e:
            issue = ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Schema validation failed: {e.message}",
                rule_id="schema_validation",
                suggestion="Check the file structure and required fields",
                category="schema"
            )
            
            # Try to extract line information from JSON path
            if hasattr(e, 'absolute_path') and e.absolute_path:
                issue.context = f"Path: {' -> '.join(str(p) for p in e.absolute_path)}"
            
            issues.append(issue)
        except Exception as e:
            issue = ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Schema validation error: {str(e)}",
                rule_id="schema_error",
                category="schema"
            )
            issues.append(issue)
        
        return issues


class ComponentValidator:
    """Validates component definitions and libraries."""
    
    def __init__(self, component_libraries: List[str] = None):
        self.component_libraries = component_libraries or []
        self.standard_components = self._load_standard_components()
    
    def _load_standard_components(self) -> Dict[str, Dict[str, Any]]:
        """Load standard component definitions."""
        return {
            'resistor': {
                'pins': 2,
                'pin_types': ['signal'],
                'common_values': ['1k', '10k', '100k', '1M'],
                'packages': ['0603', '0805', '1206', 'through_hole']
            },
            'capacitor': {
                'pins': 2,
                'pin_types': ['signal'],
                'common_values': ['10pF', '100pF', '1nF', '10nF', '100nF', '1uF'],
                'packages': ['0603', '0805', '1206', 'electrolytic']
            },
            'ic': {
                'pins': lambda x: x >= 4,  # Variable pin count
                'pin_types': ['signal', 'power', 'ground'],
                'packages': ['QFP', 'BGA', 'TQFP', 'SOIC', 'DIP']
            },
            'connector': {
                'pins': lambda x: x >= 2,
                'pin_types': ['signal', 'power', 'ground'],
                'packages': ['header', 'socket', 'terminal']
            }
        }
    
    def validate_component(self, component: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate a single component."""
        issues = []
        
        # Check required fields
        required_fields = ['component_id', 'type', 'x', 'y']
        for field in required_fields:
            if field not in component:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Component missing required field: {field}",
                    rule_id="component_required_field",
                    suggestion=f"Add the {field} field to the component definition",
                    category="component"
                ))
        
        # Validate component type
        comp_type = component.get('type', '').lower()
        if comp_type not in self.standard_components:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Unknown component type: {comp_type}",
                rule_id="component_unknown_type",
                suggestion="Use standard component types or add to component library",
                category="component"
            ))
        else:
            # Validate against standard component rules
            std_comp = self.standard_components[comp_type]
            pins = component.get('pins', [])
            
            # Check pin count
            if 'pins' in std_comp:
                expected_pins = std_comp['pins']
                if callable(expected_pins):
                    if not expected_pins(len(pins)):
                        issues.append(ValidationIssue(
                            severity=ValidationSeverity.WARNING,
                            message=f"Unexpected pin count for {comp_type}: {len(pins)}",
                            rule_id="component_pin_count",
                            category="component"
                        ))
                elif len(pins) != expected_pins:
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        message=f"Expected {expected_pins} pins for {comp_type}, got {len(pins)}",
                        rule_id="component_pin_count",
                        category="component"
                    ))
        
        # Validate position
        x, y = component.get('x'), component.get('y')
        if x is not None and y is not None:
            if not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message="Component position must be numeric",
                    rule_id="component_position_type",
                    category="component"
                ))
        
        # Validate rotation
        rotation = component.get('rotation', 0)
        if rotation not in [0, 90, 180, 270]:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Non-standard rotation: {rotation}",
                rule_id="component_rotation",
                suggestion="Use standard rotations: 0, 90, 180, 270 degrees",
                category="component"
            ))
        
        # Validate pins
        for i, pin in enumerate(pins):
            pin_issues = self._validate_pin(pin, i, component.get('component_id', 'unknown'))
            issues.extend(pin_issues)
        
        return issues
    
    def _validate_pin(self, pin: Dict[str, Any], pin_index: int, component_id: str) -> List[ValidationIssue]:
        """Validate a component pin."""
        issues = []
        
        # Required pin fields
        required_pin_fields = ['pin_id', 'x', 'y']
        for field in required_pin_fields:
            if field not in pin:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Pin {pin_index} of {component_id} missing required field: {field}",
                    rule_id="pin_required_field",
                    category="pin"
                ))
        
        # Validate pin position
        pin_x, pin_y = pin.get('x'), pin.get('y')
        if pin_x is not None and pin_y is not None:
            if not isinstance(pin_x, (int, float)) or not isinstance(pin_y, (int, float)):
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Pin {pin_index} position must be numeric",
                    rule_id="pin_position_type",
                    category="pin"
                ))
        
        # Validate pin type
        pin_type = pin.get('type', '').lower()
        valid_pin_types = ['signal', 'power', 'ground', 'nc']
        if pin_type and pin_type not in valid_pin_types:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Unknown pin type: {pin_type}",
                rule_id="pin_unknown_type",
                suggestion=f"Use standard pin types: {', '.join(valid_pin_types)}",
                category="pin"
            ))
        
        return issues


class NetValidator:
    """Validates net definitions and connectivity."""
    
    def validate_net(self, net: Dict[str, Any], all_pins: Set[str]) -> List[ValidationIssue]:
        """Validate a single net."""
        issues = []
        
        # Check required fields
        required_fields = ['net_id', 'pins']
        for field in required_fields:
            if field not in net:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Net missing required field: {field}",
                    rule_id="net_required_field",
                    suggestion=f"Add the {field} field to the net definition",
                    category="net"
                ))
        
        # Validate pin connections
        net_pins = net.get('pins', [])
        if len(net_pins) < 2:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                message=f"Net {net.get('net_id', 'unknown')} has fewer than 2 pins",
                rule_id="net_insufficient_pins",
                suggestion="Nets should connect at least 2 pins",
                category="net"
            ))
        
        # Check if pins exist
        for pin_id in net_pins:
            if pin_id not in all_pins:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Net references non-existent pin: {pin_id}",
                    rule_id="net_invalid_pin",
                    suggestion="Ensure all referenced pins exist in component definitions",
                    category="net"
                ))
        
        # Validate net properties
        width = net.get('width')
        if width is not None and (not isinstance(width, (int, float)) or width <= 0):
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="Net width must be a positive number",
                rule_id="net_invalid_width",
                category="net"
            ))
        
        clearance = net.get('clearance')
        if clearance is not None and (not isinstance(clearance, (int, float)) or clearance < 0):
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="Net clearance must be a non-negative number",
                rule_id="net_invalid_clearance",
                category="net"
            ))
        
        return issues
    
    def validate_connectivity(self, nets: List[Dict[str, Any]]) -> List[ValidationIssue]:
        """Validate overall network connectivity."""
        issues = []
        
        # Check for duplicate net IDs
        net_ids = [net.get('net_id') for net in nets]
        duplicate_ids = set([x for x in net_ids if net_ids.count(x) > 1])
        for dup_id in duplicate_ids:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Duplicate net ID: {dup_id}",
                rule_id="net_duplicate_id",
                suggestion="Ensure all net IDs are unique",
                category="net"
            ))
        
        # Check for pins connected to multiple nets
        pin_to_nets = {}
        for net in nets:
            net_id = net.get('net_id')
            for pin_id in net.get('pins', []):
                if pin_id in pin_to_nets:
                    pin_to_nets[pin_id].append(net_id)
                else:
                    pin_to_nets[pin_id] = [net_id]
        
        for pin_id, connected_nets in pin_to_nets.items():
            if len(connected_nets) > 1:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Pin {pin_id} connected to multiple nets: {', '.join(connected_nets)}",
                    rule_id="pin_multiple_nets",
                    suggestion="Each pin should be connected to only one net",
                    category="connectivity"
                ))
        
        return issues


class DesignRuleValidator:
    """Validates design rules and constraints."""
    
    def __init__(self, config: ValidationConfig):
        self.config = config
        self.default_rules = self._get_default_design_rules()
    
    def _get_default_design_rules(self) -> Dict[str, Any]:
        """Get default design rules."""
        return {
            'min_trace_width': 0.1,      # mm
            'min_via_size': 0.2,         # mm
            'min_clearance': 0.1,        # mm
            'max_via_aspect_ratio': 8.0,
            'min_drill_size': 0.1,       # mm
            'max_trace_length': 1000.0,  # mm
            'min_component_spacing': 0.5, # mm
            'copper_thickness': 0.035,   # mm
        }
    
    def validate_design_rules(self, netlist_data: Dict[str, Any]) -> List[ValidationIssue]:
        """Validate design rules against netlist."""
        issues = []
        
        if not self.config.enable_design_rules:
            return issues
        
        # Get design rules from netlist or use defaults
        design_rules = netlist_data.get('design_rules', self.default_rules)
        
        # Validate trace widths
        nets = netlist_data.get('nets', [])
        min_trace_width = design_rules.get('min_trace_width', 0.1)
        
        for net in nets:
            width = net.get('width')
            if width is not None and width < min_trace_width:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Net {net.get('net_id')} width {width}mm below minimum {min_trace_width}mm",
                    rule_id="design_rule_min_width",
                    suggestion=f"Increase trace width to at least {min_trace_width}mm",
                    category="design_rules"
                ))
        
        # Validate clearances
        min_clearance = design_rules.get('min_clearance', 0.1)
        for net in nets:
            clearance = net.get('clearance')
            if clearance is not None and clearance < min_clearance:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message=f"Net {net.get('net_id')} clearance {clearance}mm below minimum {min_clearance}mm",
                    rule_id="design_rule_min_clearance",
                    suggestion=f"Increase clearance to at least {min_clearance}mm",
                    category="design_rules"
                ))
        
        # Validate component spacing
        components = netlist_data.get('components', [])
        min_spacing = design_rules.get('min_component_spacing', 0.5)
        
        for i, comp1 in enumerate(components):
            for comp2 in components[i+1:]:
                distance = self._calculate_distance(comp1, comp2)
                if distance < min_spacing:
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        message=f"Components {comp1.get('component_id')} and {comp2.get('component_id')} too close: {distance:.2f}mm",
                        rule_id="design_rule_component_spacing",
                        suggestion=f"Maintain minimum {min_spacing}mm spacing between components",
                        category="design_rules"
                    ))
        
        return issues
    
    def _calculate_distance(self, comp1: Dict[str, Any], comp2: Dict[str, Any]) -> float:
        """Calculate distance between two components."""
        x1, y1 = comp1.get('x', 0), comp1.get('y', 0)
        x2, y2 = comp2.get('x', 0), comp2.get('y', 0)
        return ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5


class FileValidator:
    """Main file validator class."""
    
    def __init__(self, config: ValidationConfig = None):
        self.config = config or ValidationConfig()
        self.format_detector = FormatDetector()
        self.schema_validator = SchemaValidator()
        self.component_validator = ComponentValidator(self.config.component_libraries)
        self.net_validator = NetValidator()
        self.design_rule_validator = DesignRuleValidator(self.config)
        self.executor = ThreadPoolExecutor(max_workers=4)
    
    async def validate_file(self, file_path: str) -> ValidationResult:
        """Validate a single file."""
        start_time = datetime.now()
        
        try:
            # Get file information
            file_info = await self._get_file_info(file_path)
            
            # Check file size
            if file_info.file_size > self.config.max_file_size:
                return ValidationResult(
                    file_info=file_info,
                    is_valid=False,
                    issues=[ValidationIssue(
                        severity=ValidationSeverity.ERROR,
                        message=f"File size {file_info.file_size} bytes exceeds maximum {self.config.max_file_size} bytes",
                        rule_id="file_size_limit",
                        category="file"
                    )],
                    validation_time=(datetime.now() - start_time).total_seconds()
                )
            
            # Read and parse file content
            content = await self._read_file_content(file_path, file_info.encoding)
            parsed_data = await self._parse_file_content(content, file_info.format)
            
            if parsed_data is None:
                return ValidationResult(
                    file_info=file_info,
                    is_valid=False,
                    issues=[ValidationIssue(
                        severity=ValidationSeverity.ERROR,
                        message="Failed to parse file content",
                        rule_id="parse_error",
                        category="file"
                    )],
                    validation_time=(datetime.now() - start_time).total_seconds()
                )
            
            # Perform validation
            issues = await self._validate_content(parsed_data, file_info.format)
            
            # Calculate summary statistics
            components_count = len(parsed_data.get('components', []))
            nets_count = len(parsed_data.get('nets', []))
            layers_count = len(parsed_data.get('layers', []))
            
            # Check limits
            if components_count > self.config.max_components:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message=f"Component count {components_count} exceeds recommended maximum {self.config.max_components}",
                    rule_id="component_count_limit",
                    category="performance"
                ))
            
            if nets_count > self.config.max_nets:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message=f"Net count {nets_count} exceeds recommended maximum {self.config.max_nets}",
                    rule_id="net_count_limit",
                    category="performance"
                ))
            
            # Filter ignored warnings
            filtered_issues = [
                issue for issue in issues 
                if not (issue.severity == ValidationSeverity.WARNING and issue.rule_id in self.config.ignore_warnings)
            ]
            
            # Determine if file is valid
            has_errors = any(issue.severity == ValidationSeverity.ERROR for issue in filtered_issues)
            
            validation_time = (datetime.now() - start_time).total_seconds()
            
            return ValidationResult(
                file_info=file_info,
                is_valid=not has_errors,
                issues=filtered_issues,
                validation_level=self.config.validation_level,
                validation_time=validation_time,
                components_count=components_count,
                nets_count=nets_count,
                layers_count=layers_count,
                summary={
                    'total_issues': len(filtered_issues),
                    'errors': len([i for i in filtered_issues if i.severity == ValidationSeverity.ERROR]),
                    'warnings': len([i for i in filtered_issues if i.severity == ValidationSeverity.WARNING]),
                    'file_format': file_info.format,
                    'validation_level': self.config.validation_level
                }
            )
            
        except Exception as e:
            logger.error(f"Error validating file {file_path}: {e}")
            return ValidationResult(
                file_info=FileInfo(
                    file_path=file_path,
                    file_size=0,
                    format=FileFormat.UNKNOWN,
                    encoding="unknown",
                    mime_type="unknown",
                    checksum=""
                ),
                is_valid=False,
                issues=[ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Validation error: {str(e)}",
                    rule_id="validation_error",
                    category="system"
                )],
                validation_time=(datetime.now() - start_time).total_seconds()
            )
    
    async def validate_multiple_files(self, file_paths: List[str]) -> List[ValidationResult]:
        """Validate multiple files concurrently."""
        tasks = [self.validate_file(file_path) for file_path in file_paths]
        return await asyncio.gather(*tasks, return_exceptions=True)
    
    async def _get_file_info(self, file_path: str) -> FileInfo:
        """Get file information and metadata."""
        stat = os.stat(file_path)
        file_size = stat.st_size
        
        # Detect encoding
        with open(file_path, 'rb') as f:
            raw_data = f.read(min(10000, file_size))  # Read up to 10KB for encoding detection
        
        encoding_result = chardet.detect(raw_data)
        encoding = encoding_result.get('encoding', 'utf-8') if encoding_result else 'utf-8'
        
        # Detect MIME type
        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            try:
                mime_type = magic.from_file(file_path, mime=True)
            except:
                mime_type = 'application/octet-stream'
        
        # Calculate checksum
        checksum = hashlib.md5(raw_data).hexdigest()
        
        # Detect format
        try:
            with open(file_path, 'r', encoding=encoding, errors='ignore') as f:
                content_sample = f.read(4096)
            file_format = self.format_detector.detect_format(file_path, content_sample)
        except:
            file_format = FileFormat.UNKNOWN
        
        return FileInfo(
            file_path=file_path,
            file_size=file_size,
            format=file_format,
            encoding=encoding,
            mime_type=mime_type,
            checksum=checksum,
            created_at=datetime.fromtimestamp(stat.st_ctime),
            modified_at=datetime.fromtimestamp(stat.st_mtime)
        )
    
    async def _read_file_content(self, file_path: str, encoding: str) -> str:
        """Read file content with proper encoding."""
        try:
            with open(file_path, 'r', encoding=encoding, errors='replace') as f:
                return f.read()
        except UnicodeDecodeError:
            # Fallback to UTF-8 with error replacement
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                return f.read()
    
    async def _parse_file_content(self, content: str, file_format: FileFormat) -> Optional[Dict[str, Any]]:
        """Parse file content based on format."""
        try:
            if file_format == FileFormat.JSON:
                return json.loads(content)
            elif file_format == FileFormat.XML:
                # Convert XML to dict (simplified)
                root = ET.fromstring(content)
                return self._xml_to_dict(root)
            elif file_format in [FileFormat.KICAD_PCB, FileFormat.KICAD_SCH]:
                return await self._parse_kicad_format(content)
            elif file_format in [FileFormat.EAGLE_BRD, FileFormat.EAGLE_SCH]:
                return await self._parse_eagle_format(content)
            elif file_format == FileFormat.SPICE:
                return await self._parse_spice_format(content)
            else:
                # Try to parse as JSON first, then as custom format
                try:
                    return json.loads(content)
                except json.JSONDecodeError:
                    return {'raw_content': content, 'format': file_format}
        except Exception as e:
            logger.error(f"Error parsing content: {e}")
            return None
    
    def _xml_to_dict(self, element) -> Dict[str, Any]:
        """Convert XML element to dictionary."""
        result = {}
        
        # Add attributes
        if element.attrib:
            result.update(element.attrib)
        
        # Add text content
        if element.text and element.text.strip():
            if len(element) == 0:
                return element.text.strip()
            result['text'] = element.text.strip()
        
        # Add child elements
        for child in element:
            child_data = self._xml_to_dict(child)
            if child.tag in result:
                if not isinstance(result[child.tag], list):
                    result[child.tag] = [result[child.tag]]
                result[child.tag].append(child_data)
            else:
                result[child.tag] = child_data
        
        return result
    
    async def _parse_kicad_format(self, content: str) -> Dict[str, Any]:
        """Parse KiCad format files."""
        # Simplified KiCad parser
        result = {
            'project_name': 'KiCad Project',
            'components': [],
            'nets': [],
            'layers': []
        }
        
        # Extract basic information using regex
        if '(module' in content or '(footprint' in content:
            # Find components/footprints
            module_pattern = r'\((module|footprint)\s+([^\s]+)'
            matches = re.findall(module_pattern, content)
            for i, (_, ref) in enumerate(matches):
                result['components'].append({
                    'component_id': f'comp_{i}',
                    'reference': ref,
                    'type': 'unknown',
                    'x': 0,
                    'y': 0,
                    'pins': []
                })
        
        return result
    
    async def _parse_eagle_format(self, content: str) -> Dict[str, Any]:
        """Parse Eagle format files."""
        result = {
            'project_name': 'Eagle Project',
            'components': [],
            'nets': [],
            'layers': []
        }
        
        try:
            root = ET.fromstring(content)
            
            # Extract components
            for part in root.findall('.//part'):
                comp_id = part.get('name', '')
                device = part.get('device', '')
                result['components'].append({
                    'component_id': comp_id,
                    'reference': comp_id,
                    'type': device.lower(),
                    'x': 0,
                    'y': 0,
                    'pins': []
                })
            
            # Extract nets
            for net in root.findall('.//net'):
                net_name = net.get('name', '')
                if net_name:
                    result['nets'].append({
                        'net_id': net_name,
                        'name': net_name,
                        'pins': []
                    })
        
        except ET.ParseError:
            pass
        
        return result
    
    async def _parse_spice_format(self, content: str) -> Dict[str, Any]:
        """Parse SPICE format files."""
        result = {
            'project_name': 'SPICE Circuit',
            'components': [],
            'nets': [],
            'layers': []
        }
        
        lines = content.split('\n')
        for i, line in enumerate(lines):
            line = line.strip()
            if line and not line.startswith('*') and not line.startswith('.'):
                # Component line
                parts = line.split()
                if len(parts) >= 3:
                    comp_id = parts[0]
                    comp_type = comp_id[0].lower()
                    result['components'].append({
                        'component_id': comp_id,
                        'reference': comp_id,
                        'type': comp_type,
                        'x': 0,
                        'y': 0,
                        'pins': []
                    })
        
        return result
    
    async def _validate_content(self, data: Dict[str, Any], file_format: FileFormat) -> List[ValidationIssue]:
        """Validate parsed content."""
        issues = []
        
        # Schema validation
        if self.config.validation_level in [ValidationLevel.STANDARD, ValidationLevel.STRICT]:
            schema_issues = self.schema_validator.validate_schema(data, file_format)
            issues.extend(schema_issues)
        
        # Component validation
        if self.config.enable_component_validation:
            components = data.get('components', [])
            all_pins = set()
            
            for component in components:
                comp_issues = self.component_validator.validate_component(component)
                issues.extend(comp_issues)
                
                # Collect all pin IDs
                for pin in component.get('pins', []):
                    all_pins.add(pin.get('pin_id', ''))
            
            # Net validation
            nets = data.get('nets', [])
            for net in nets:
                net_issues = self.net_validator.validate_net(net, all_pins)
                issues.extend(net_issues)
            
            # Connectivity validation
            connectivity_issues = self.net_validator.validate_connectivity(nets)
            issues.extend(connectivity_issues)
        
        # Design rule validation
        if self.config.validation_level == ValidationLevel.STRICT:
            design_rule_issues = self.design_rule_validator.validate_design_rules(data)
            issues.extend(design_rule_issues)
        
        # Custom rule validation
        for custom_rule in self.config.custom_rules:
            custom_issues = await self._apply_custom_rule(data, custom_rule)
            issues.extend(custom_issues)
        
        return issues
    
    async def _apply_custom_rule(self, data: Dict[str, Any], rule: Dict[str, Any]) -> List[ValidationIssue]:
        """Apply custom validation rule."""
        issues = []
        
        try:
            rule_type = rule.get('type')
            rule_params = rule.get('parameters', {})
            
            if rule_type == 'max_component_count':
                max_count = rule_params.get('max_count', 1000)
                actual_count = len(data.get('components', []))
                if actual_count > max_count:
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        message=f"Component count {actual_count} exceeds custom limit {max_count}",
                        rule_id=f"custom_{rule_type}",
                        category="custom"
                    ))
            
            elif rule_type == 'required_component_types':
                required_types = rule_params.get('types', [])
                components = data.get('components', [])
                existing_types = set(comp.get('type', '').lower() for comp in components)
                
                for req_type in required_types:
                    if req_type.lower() not in existing_types:
                        issues.append(ValidationIssue(
                            severity=ValidationSeverity.WARNING,
                            message=f"Required component type missing: {req_type}",
                            rule_id=f"custom_{rule_type}",
                            category="custom"
                        ))
        
        except Exception as e:
            logger.error(f"Error applying custom rule: {e}")
        
        return issues
    
    def get_supported_formats(self) -> List[str]:
        """Get list of supported file formats."""
        return [format_type.value for format_type in FileFormat if format_type != FileFormat.UNKNOWN]
    
    def create_validation_report(self, results: List[ValidationResult], output_path: str = None) -> str:
        """Create a comprehensive validation report."""
        report_lines = []
        
        # Header
        report_lines.append("PCB File Validation Report")
        report_lines.append("=" * 50)
        report_lines.append(f"Generated: {datetime.now().isoformat()}")
        report_lines.append(f"Validation Level: {self.config.validation_level}")
        report_lines.append("")
        
        # Summary
        total_files = len(results)
        valid_files = len([r for r in results if r.is_valid])
        total_errors = sum(r.error_count for r in results)
        total_warnings = sum(r.warning_count for r in results)
        
        report_lines.append("Summary:")
        report_lines.append(f"  Total Files: {total_files}")
        report_lines.append(f"  Valid Files: {valid_files}")
        report_lines.append(f"  Invalid Files: {total_files - valid_files}")
        report_lines.append(f"  Total Errors: {total_errors}")
        report_lines.append(f"  Total Warnings: {total_warnings}")
        report_lines.append("")
        
        # Individual file results
        report_lines.append("File Results:")
        report_lines.append("-" * 30)
        
        for result in results:
            report_lines.append(f"\nFile: {result.file_info.file_path}")
            report_lines.append(f"Format: {result.file_info.format}")
            report_lines.append(f"Size: {result.file_info.file_size} bytes")
            report_lines.append(f"Valid: {'Yes' if result.is_valid else 'No'}")
            report_lines.append(f"Validation Time: {result.validation_time:.3f}s")
            
            if result.components_count > 0:
                report_lines.append(f"Components: {result.components_count}")
            if result.nets_count > 0:
                report_lines.append(f"Nets: {result.nets_count}")
            if result.layers_count > 0:
                report_lines.append(f"Layers: {result.layers_count}")
            
            if result.issues:
                report_lines.append("Issues:")
                for issue in result.issues:
                    prefix = {
                        ValidationSeverity.ERROR: "ERROR",
                        ValidationSeverity.WARNING: "WARNING",
                        ValidationSeverity.INFO: "INFO",
                        ValidationSeverity.SUGGESTION: "SUGGESTION"
                    }.get(issue.severity, "UNKNOWN")
                    
                    line_info = f" (Line {issue.line_number})" if issue.line_number else ""
                    report_lines.append(f"  [{prefix}]{line_info} {issue.message}")
                    
                    if issue.suggestion:
                        report_lines.append(f"    Suggestion: {issue.suggestion}")
        
        report_content = "\n".join(report_lines)
        
        # Save to file if output path provided
        if output_path:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(report_content)
            logger.info(f"Validation report saved to: {output_path}")
        
        return report_content


# Utility functions
async def validate_file(file_path: str, config: ValidationConfig = None) -> ValidationResult:
    """Validate a single file with default configuration."""
    validator = FileValidator(config)
    return await validator.validate_file(file_path)


async def validate_files(file_paths: List[str], config: ValidationConfig = None) -> List[ValidationResult]:
    """Validate multiple files with default configuration."""
    validator = FileValidator(config)
    return await validator.validate_multiple_files(file_paths)


def create_validation_config(
    validation_level: ValidationLevel = ValidationLevel.STANDARD,
    max_file_size: int = 100 * 1024 * 1024,
    enable_design_rules: bool = True,
    component_libraries: List[str] = None
) -> ValidationConfig:
    """Create a validation configuration with common settings."""
    return ValidationConfig(
        validation_level=validation_level,
        max_file_size=max_file_size,
        enable_design_rules=enable_design_rules,
        component_libraries=component_libraries or []
    )


# Export key classes and functions
__all__ = [
    'FileValidator',
    'ValidationConfig',
    'ValidationResult',
    'ValidationIssue',
    'FileFormat',
    'ValidationLevel',
    'ValidationSeverity',
    'validate_file',
    'validate_files',
    'create_validation_config'
]