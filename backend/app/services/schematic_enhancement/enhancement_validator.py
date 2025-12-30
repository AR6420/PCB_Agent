"""
Enhancement Validator Service

Comprehensive validation service for enhanced KiCad schematics ensuring
quality, electrical correctness, and KiCad compatibility.
"""

import logging
import re
from typing import List, Dict, Any, Optional, Tuple, Set
from dataclasses import dataclass, field
from enum import Enum

from .kicad_parser import ParsedSchematic, Position, Component, NetLabel, Wire

logger = logging.getLogger(__name__)

class ValidationSeverity(Enum):
    """Validation issue severity levels"""
    ERROR = "error"      # Critical issues that prevent proper operation
    WARNING = "warning"  # Issues that should be addressed but don't break functionality
    INFO = "info"        # Informational notes for optimization

@dataclass
class ValidationIssue:
    """Individual validation issue"""
    severity: ValidationSeverity
    category: str
    message: str
    location: Optional[str] = None
    suggested_fix: Optional[str] = None
    component_ref: Optional[str] = None

@dataclass
class ValidationResult:
    """Comprehensive validation result"""
    valid: bool
    score: float  # 0.0-1.0 quality score
    issues: List[ValidationIssue] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def error_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == ValidationSeverity.ERROR)
    
    @property
    def warning_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == ValidationSeverity.WARNING)
    
    @property
    def info_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == ValidationSeverity.INFO)

class EnhancementValidator:
    """
    Comprehensive validation service for enhanced KiCad schematics
    
    Validates electrical correctness, KiCad compatibility, and enhancement quality
    """
    
    def __init__(self):
        # KiCad compatibility patterns
        self.valid_lib_id_pattern = re.compile(r'^[a-zA-Z0-9_-]+:[a-zA-Z0-9_-]+$')
        self.uuid_pattern = re.compile(r'^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$')
        
        # Electrical validation thresholds
        self.min_net_connections = 2  # Minimum connections per net
        self.max_label_distance = 50.0  # Maximum distance between labels on same net
        
    def validate_enhanced_schematic(
        self,
        schematic_content: str,
        connection_requests: List[Dict[str, Any]]
    ) -> ValidationResult:
        """
        Validate complete enhanced schematic for quality and correctness
        
        Args:
            schematic_content: Generated KiCad schematic S-expression content
            connection_requests: Original connection requests for validation
            
        Returns:
            ValidationResult with comprehensive analysis
        """
        logger.info("Starting enhanced schematic validation")
        
        issues = []
        metrics = {}
        
        try:
            # Parse the schematic content for analysis
            from .kicad_parser import KiCadParser
            parser = KiCadParser()
            parsed_schematic = parser.parse(schematic_content)
            
            # 1. S-Expression Format Validation
            format_issues = self._validate_sexp_format(schematic_content)
            issues.extend(format_issues)
            
            # 2. KiCad Compatibility Validation
            compat_issues = self._validate_kicad_compatibility(parsed_schematic)
            issues.extend(compat_issues)
            
            # 3. Electrical Rules Check (ERC)
            electrical_issues = self._validate_electrical_rules(parsed_schematic)
            issues.extend(electrical_issues)
            
            # 4. Net Label Validation
            label_issues = self._validate_net_labels(parsed_schematic)
            issues.extend(label_issues)
            
            # 5. Component Placement Validation
            placement_issues = self._validate_component_placement(parsed_schematic)
            issues.extend(placement_issues)
            
            # 6. Connection Request Fulfillment
            fulfillment_issues = self._validate_connection_fulfillment(
                parsed_schematic, connection_requests
            )
            issues.extend(fulfillment_issues)
            
            # 7. Quality Metrics Calculation
            metrics = self._calculate_quality_metrics(parsed_schematic, issues)
            
            # 8. Overall Score Calculation
            score = self._calculate_overall_score(issues, metrics)
            
            # Determine overall validity
            valid = len([i for i in issues if i.severity == ValidationSeverity.ERROR]) == 0
            
            logger.info(f"Validation completed: valid={valid}, score={score:.2f}, issues={len(issues)}")
            
            return ValidationResult(
                valid=valid,
                score=score,
                issues=issues,
                metrics=metrics
            )
            
        except Exception as e:
            logger.error(f"Validation failed: {e}")
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="validation_error",
                message=f"Validation process failed: {str(e)}",
                suggested_fix="Check schematic format and try again"
            ))
            
            return ValidationResult(
                valid=False,
                score=0.0,
                issues=issues,
                metrics={"validation_error": True}
            )
    
    def _validate_sexp_format(self, content: str) -> List[ValidationIssue]:
        """Validate S-expression format correctness"""
        issues = []
        
        try:
            # Basic S-expression structure validation
            if not content.strip().startswith('(kicad_sch'):
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="format",
                    message="Invalid KiCad schematic format: must start with (kicad_sch",
                    suggested_fix="Ensure proper S-expression format"
                ))
                return issues
            
            # Check for balanced parentheses
            paren_count = 0
            for char in content:
                if char == '(':
                    paren_count += 1
                elif char == ')':
                    paren_count -= 1
                    if paren_count < 0:
                        break
            
            if paren_count != 0:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="format",
                    message="Unbalanced parentheses in S-expression",
                    suggested_fix="Check for missing opening or closing parentheses"
                ))
            
            # Check for required sections
            required_sections = ['general', 'title_block']
            for section in required_sections:
                if f'({section}' not in content:
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        category="format",
                        message=f"Missing recommended section: {section}",
                        suggested_fix=f"Add {section} section for KiCad compatibility"
                    ))
            
        except Exception as e:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="format",
                message=f"S-expression validation failed: {str(e)}"
            ))
        
        return issues
    
    def _validate_kicad_compatibility(self, schematic: ParsedSchematic) -> List[ValidationIssue]:
        """Validate KiCad compatibility requirements"""
        issues = []
        
        # Check component lib_id format
        for ref, component in schematic.components.items():
            if not self.valid_lib_id_pattern.match(component.lib_id):
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="compatibility",
                    message=f"Invalid lib_id format for {ref}: {component.lib_id}",
                    component_ref=ref,
                    suggested_fix="Use format 'library:symbol'"
                ))
            
            # Check UUID format if present
            if component.uuid and not self.uuid_pattern.match(component.uuid):
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="compatibility",
                    message=f"Invalid UUID format for {ref}",
                    component_ref=ref,
                    suggested_fix="Generate valid UUID v4"
                ))
        
        # Check for lib_symbols section
        if 'lib_symbols' not in schematic.raw_sections:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="compatibility",
                message="Missing lib_symbols section required by KiCad",
                suggested_fix="Add lib_symbols section with component definitions"
            ))
        
        return issues
    
    def _validate_electrical_rules(self, schematic: ParsedSchematic) -> List[ValidationIssue]:
        """Validate electrical rules (ERC)"""
        issues = []
        
        # Check for floating nets (nets with only one connection)
        net_connections = {}
        
        # Count connections from net labels
        for net_name, labels in schematic.net_labels.items():
            net_connections[net_name] = len(labels)
        
        for net_name, connection_count in net_connections.items():
            if connection_count < self.min_net_connections:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="electrical",
                    message=f"Net '{net_name}' has only {connection_count} connection(s)",
                    suggested_fix="Connect to at least 2 pins or remove unused net"
                ))
        
        # Check for overlapping components
        component_positions = [(ref, comp.position) for ref, comp in schematic.components.items()]
        for i, (ref1, pos1) in enumerate(component_positions):
            for ref2, pos2 in component_positions[i+1:]:
                distance = ((pos1.x - pos2.x) ** 2 + (pos1.y - pos2.y) ** 2) ** 0.5
                if distance < 10.0:  # Components too close
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        category="electrical",
                        message=f"Components {ref1} and {ref2} may be overlapping",
                        suggested_fix="Increase spacing between components"
                    ))
        
        return issues
    
    def _validate_net_labels(self, schematic: ParsedSchematic) -> List[ValidationIssue]:
        """Validate net label placement and naming"""
        issues = []
        
        for net_name, labels in schematic.net_labels.items():
            # Check net name validity
            if not net_name or not net_name.strip():
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="net_labels",
                    message="Empty net label name found",
                    suggested_fix="Provide meaningful net names"
                ))
                continue
            
            # Check for invalid characters in net names
            if re.search(r'[<>"\\\n\r\t]', net_name):
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="net_labels",
                    message=f"Invalid characters in net name: '{net_name}'",
                    suggested_fix="Use alphanumeric characters and underscores"
                ))
            
            # Check label spacing for same net
            if len(labels) > 1:
                for i, label1 in enumerate(labels):
                    for label2 in labels[i+1:]:
                        distance = ((label1.position.x - label2.position.x) ** 2 + 
                                  (label1.position.y - label2.position.y) ** 2) ** 0.5
                        if distance > self.max_label_distance:
                            issues.append(ValidationIssue(
                                severity=ValidationSeverity.INFO,
                                category="net_labels",
                                message=f"Net '{net_name}' labels are far apart ({distance:.1f})",
                                suggested_fix="Consider grouping related connections"
                            ))
        
        # Check for missing power/ground nets
        power_nets = [name for name in schematic.net_labels.keys() 
                     if any(pwr in name.upper() for pwr in ['VCC', 'VDD', 'POWER', '+5V', '+3V3'])]
        ground_nets = [name for name in schematic.net_labels.keys() 
                      if any(gnd in name.upper() for gnd in ['GND', 'VSS', 'GROUND'])]
        
        if schematic.components and not power_nets:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                category="net_labels",
                message="No power nets detected",
                suggested_fix="Add VCC/VDD power connections"
            ))
        
        if schematic.components and not ground_nets:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.WARNING,
                category="net_labels",
                message="No ground nets detected",
                suggested_fix="Add GND ground connections"
            ))
        
        return issues
    
    def _validate_component_placement(self, schematic: ParsedSchematic) -> List[ValidationIssue]:
        """Validate component placement and layout"""
        issues = []
        
        if not schematic.components:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="placement",
                message="No components found in schematic",
                suggested_fix="Add components before generating schematic"
            ))
            return issues
        
        # Check for components outside reasonable bounds
        positions = [comp.position for comp in schematic.components.values()]
        if schematic.bounds:
            for ref, component in schematic.components.items():
                pos = component.position
                if (pos.x < schematic.bounds.get('min_x', -1000) or 
                    pos.x > schematic.bounds.get('max_x', 1000) or
                    pos.y < schematic.bounds.get('min_y', -1000) or 
                    pos.y > schematic.bounds.get('max_y', 1000)):
                    issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        category="placement",
                        message=f"Component {ref} is placed outside reasonable bounds",
                        component_ref=ref,
                        suggested_fix="Adjust component placement within schematic bounds"
                    ))
        
        # Check for good component distribution
        if len(positions) > 1:
            x_coords = [pos.x for pos in positions]
            y_coords = [pos.y for pos in positions]
            x_range = max(x_coords) - min(x_coords)
            y_range = max(y_coords) - min(y_coords)
            
            if x_range < 50 and len(positions) > 3:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.INFO,
                    category="placement",
                    message="Components are clustered horizontally",
                    suggested_fix="Consider spreading components for better layout"
                ))
            
            if y_range < 50 and len(positions) > 3:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.INFO,
                    category="placement",
                    message="Components are clustered vertically",
                    suggested_fix="Consider spreading components for better layout"
                ))
        
        return issues
    
    def _validate_connection_fulfillment(
        self,
        schematic: ParsedSchematic,
        connection_requests: List[Dict[str, Any]]
    ) -> List[ValidationIssue]:
        """Validate that connection requests were properly fulfilled"""
        issues = []
        
        fulfilled_connections = set()
        for net_name, labels in schematic.net_labels.items():
            if len(labels) >= 2:
                fulfilled_connections.add(net_name)
        
        # Check if requested connections have corresponding net labels
        for request in connection_requests:
            net_name = request.get('net_name', '')
            if net_name and net_name not in fulfilled_connections:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    category="fulfillment",
                    message=f"Connection request for '{net_name}' not fulfilled",
                    suggested_fix="Verify connection request parameters and component availability"
                ))
        
        return issues
    
    def _calculate_quality_metrics(
        self,
        schematic: ParsedSchematic,
        issues: List[ValidationIssue]
    ) -> Dict[str, Any]:
        """Calculate quality metrics for the enhanced schematic"""
        metrics = {}
        
        # Basic counts
        metrics['component_count'] = len(schematic.components)
        metrics['net_label_count'] = sum(len(labels) for labels in schematic.net_labels.values())
        metrics['unique_nets'] = len(schematic.net_labels)
        metrics['wire_count'] = len(schematic.wires)
        
        # Issue statistics
        metrics['error_count'] = sum(1 for i in issues if i.severity == ValidationSeverity.ERROR)
        metrics['warning_count'] = sum(1 for i in issues if i.severity == ValidationSeverity.WARNING)
        metrics['info_count'] = sum(1 for i in issues if i.severity == ValidationSeverity.INFO)
        
        # Quality ratios
        if schematic.components:
            metrics['nets_per_component'] = metrics['unique_nets'] / metrics['component_count']
            metrics['labels_per_component'] = metrics['net_label_count'] / metrics['component_count']
        else:
            metrics['nets_per_component'] = 0.0
            metrics['labels_per_component'] = 0.0
        
        # Layout metrics
        if schematic.bounds:
            metrics['layout_width'] = schematic.bounds.get('width', 0)
            metrics['layout_height'] = schematic.bounds.get('height', 0)
            metrics['layout_area'] = metrics['layout_width'] * metrics['layout_height']
            if metrics['layout_area'] > 0:
                metrics['component_density'] = metrics['component_count'] / (metrics['layout_area'] / 10000)
        
        # Connectivity health
        connected_nets = sum(1 for labels in schematic.net_labels.values() if len(labels) >= 2)
        if metrics['unique_nets'] > 0:
            metrics['connectivity_ratio'] = connected_nets / metrics['unique_nets']
        else:
            metrics['connectivity_ratio'] = 0.0
        
        return metrics
    
    def _calculate_overall_score(
        self,
        issues: List[ValidationIssue],
        metrics: Dict[str, Any]
    ) -> float:
        """Calculate overall quality score (0.0-1.0)"""
        
        # Start with perfect score
        score = 1.0
        
        # Deduct for issues
        error_penalty = metrics.get('error_count', 0) * 0.2
        warning_penalty = metrics.get('warning_count', 0) * 0.1
        info_penalty = metrics.get('info_count', 0) * 0.02
        
        score -= min(error_penalty + warning_penalty + info_penalty, 0.8)
        
        # Bonus for good connectivity
        connectivity_bonus = metrics.get('connectivity_ratio', 0.0) * 0.1
        score += min(connectivity_bonus, 0.1)
        
        # Bonus for reasonable component density
        density = metrics.get('component_density', 0.0)
        if 0.5 <= density <= 2.0:  # Good density range
            score += 0.05
        
        # Ensure score stays in valid range
        return max(0.0, min(1.0, score))
    
    def validate_connection_request(
        self,
        request: Dict[str, Any],
        available_components: List[str]
    ) -> ValidationResult:
        """
        Validate individual connection request for feasibility
        
        Args:
            request: Connection request with from_component, to_component, etc.
            available_components: List of available component references
            
        Returns:
            ValidationResult for the specific connection request
        """
        issues = []
        
        # Required fields check
        required_fields = ['from_component', 'from_pin', 'to_component', 'to_pin', 'net_name']
        for field in required_fields:
            if field not in request or not request[field]:
                issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    category="request_validation",
                    message=f"Missing required field: {field}",
                    suggested_fix=f"Provide {field} in connection request"
                ))
        
        # Component availability check
        from_comp = request.get('from_component', '')
        to_comp = request.get('to_component', '')
        
        if from_comp and from_comp not in available_components:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="request_validation",
                message=f"From component not available: {from_comp}",
                suggested_fix="Use available component reference"
            ))
        
        if to_comp and to_comp not in available_components:
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="request_validation",
                message=f"To component not available: {to_comp}",
                suggested_fix="Use available component reference"
            ))
        
        # Net name validation
        net_name = request.get('net_name', '')
        if net_name and re.search(r'[<>"\\\n\r\t]', net_name):
            issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                category="request_validation",
                message=f"Invalid characters in net name: '{net_name}'",
                suggested_fix="Use alphanumeric characters and underscores"
            ))
        
        valid = len([i for i in issues if i.severity == ValidationSeverity.ERROR]) == 0
        score = 1.0 if valid else 0.0
        
        return ValidationResult(
            valid=valid,
            score=score,
            issues=issues,
            metrics={'request_validation': True}
        )