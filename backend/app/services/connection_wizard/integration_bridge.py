"""
Integration Bridge for Connection Wizard and Two-Stage Schematic Enhancement

This module provides the bridge between the Connection Wizard system and the new
two-stage schematic enhancement pipeline, supporting both traditional and enhanced
workflows for professional schematic generation.

The bridge handles:
- Two-stage workflow: Base schematic generation → Connection enhancement
- Converting wizard ConnectionSet to schematic enhancement format
- Merging wizard-defined connections with auto-generated connections
- Integration with new SchematicEnhancer services
- Maintaining full backward compatibility with existing generation logic
- Handling edge cases (empty connections, partial connections, conflicts)
"""

from typing import Dict, List, Optional, Any, Set, Tuple
from dataclasses import dataclass
import logging
from datetime import datetime
import uuid

from .connection_models import (
    ConnectionSet, 
    Connection, 
    PinReference, 
    ConnectionCategory, 
    ConnectionType,
    ValidationResult
)

# Import new schematic enhancement services for two-stage workflow
try:
    from ..schematic_enhancement.schematic_enhancer import (
        SchematicEnhancer, 
        Connection as EnhancementConnection,
        EnhancementConfig
    )
    from ..schematic_enhancement.kicad_parser import Position
    ENHANCEMENT_AVAILABLE = True
except ImportError:
    ENHANCEMENT_AVAILABLE = False
    logger.warning("Schematic enhancement services not available, falling back to traditional workflow")

logger = logging.getLogger(__name__)


# ============================================================================
# Data Structures for Integration
# ============================================================================

@dataclass
class NetLabelInfo:
    """Information about a net label for schematic generation"""
    net_name: str
    pins: List[Dict[str, str]]  # [{"component": "R1", "pin": "1"}, ...]
    category: str  # power, ground, signal, etc.
    voltage_level: Optional[float] = None
    current_rating: Optional[float] = None
    description: Optional[str] = None


@dataclass
class IntegrationResult:
    """Result of integration bridge conversion"""
    success: bool
    net_labels: Dict[str, NetLabelInfo]
    component_data: List[Dict[str, Any]]
    generation_metadata: Dict[str, Any]
    warnings: List[str]
    errors: List[str]
    conversion_stats: Dict[str, int]
    # New fields for two-stage workflow
    enhancement_compatible: bool = True
    base_schematic: Optional[str] = None
    enhanced_schematic: Optional[str] = None

@dataclass
class TwoStageResult:
    """Result of two-stage schematic generation"""
    success: bool
    base_schematic: str
    enhanced_schematic: Optional[str] = None
    connections_added: int = 0
    labels_added: int = 0
    wires_added: int = 0
    validation_results: Dict[str, Any] = None
    performance_metrics: Dict[str, float] = None
    error_message: Optional[str] = None


# ============================================================================
# Integration Bridge Class
# ============================================================================

class IntegrationBridge:
    """
    Enhanced bridge supporting both traditional and two-stage schematic generation.
    
    This class provides the interface layer between the Connection Wizard system
    and both traditional label_based_sexp_generator and new SchematicEnhancer
    services, enabling:
    
    1. Traditional Workflow: Components + connections → complete schematic
    2. Two-Stage Workflow: Components → base schematic → enhanced with connections
    3. Backward compatibility with existing generation logic
    """
    
    def __init__(self, enable_two_stage: bool = True):
        """Initialize the integration bridge"""
        self.logger = logging.getLogger(__name__ + ".IntegrationBridge")
        self.enable_two_stage = enable_two_stage and ENHANCEMENT_AVAILABLE
        self.schematic_enhancer = SchematicEnhancer() if self.enable_two_stage else None
        
        self.conversion_stats = {
            'connections_processed': 0,
            'net_labels_created': 0,
            'components_processed': 0,
            'warnings_generated': 0,
            'conflicts_resolved': 0,
            'two_stage_used': False,
            'enhancement_success': False
        }
        
        if self.enable_two_stage:
            self.logger.info("Two-stage workflow enabled with SchematicEnhancer")
        else:
            self.logger.info("Two-stage workflow not available, using traditional workflow")
        
    def convert_to_net_labels(self, connections: ConnectionSet) -> Dict[str, NetLabelInfo]:
        """
        Convert wizard ConnectionSet to net label format expected by schematic generation.
        
        Args:
            connections: ConnectionSet from wizard with all connections
            
        Returns:
            Dictionary of net names to NetLabelInfo for schematic generation
            
        Raises:
            ValueError: If connections contain invalid data
        """
        self.logger.info(f"Converting {len(connections.connections)} wizard connections to net labels")
        
        net_labels = {}
        warnings = []
        
        try:
            for connection in connections.connections:
                # Convert connection to net label format
                net_info = self._convert_connection_to_net_label(connection)
                
                if net_info.net_name in net_labels:
                    # Merge with existing net (multiple connections to same net)
                    existing_net = net_labels[net_info.net_name]
                    existing_net.pins.extend(net_info.pins)
                    
                    # Deduplicate pins
                    seen_pins = set()
                    unique_pins = []
                    for pin in existing_net.pins:
                        pin_key = f"{pin['component']}:{pin['pin']}"
                        if pin_key not in seen_pins:
                            seen_pins.add(pin_key)
                            unique_pins.append(pin)
                    existing_net.pins = unique_pins
                    
                    self.logger.debug(f"Merged connection into existing net '{net_info.net_name}'")
                else:
                    net_labels[net_info.net_name] = net_info
                    self.logger.debug(f"Created new net label '{net_info.net_name}' with {len(net_info.pins)} pins")
                    
                self.conversion_stats['connections_processed'] += 1
                
            self.conversion_stats['net_labels_created'] = len(net_labels)
            self.logger.info(f"Successfully converted to {len(net_labels)} net labels")
            
            return net_labels
            
        except Exception as e:
            self.logger.error(f"Error converting connections to net labels: {e}")
            raise ValueError(f"Failed to convert connections: {e}")
    
    def merge_with_auto_connections(self, wizard_connections: ConnectionSet, 
                                  auto_connections: Dict[str, Any]) -> Dict[str, NetLabelInfo]:
        """
        Merge wizard-defined connections with auto-generated connections.
        
        This handles cases where some connections are defined by the wizard
        and others are auto-generated by existing logic. Wizard connections
        take precedence over auto-generated ones.
        
        Args:
            wizard_connections: ConnectionSet from wizard
            auto_connections: Auto-generated connections from existing logic
            
        Returns:
            Merged net labels for schematic generation
        """
        self.logger.info("Merging wizard connections with auto-generated connections")
        
        # Start with wizard connections (higher priority)
        merged_nets = self.convert_to_net_labels(wizard_connections)
        wizard_components = wizard_connections.get_components()
        
        conflicts_resolved = 0
        auto_nets_added = 0
        
        try:
            # Process auto-generated connections
            auto_net_labels = self._convert_auto_connections(auto_connections)
            
            for net_name, auto_net in auto_net_labels.items():
                if net_name in merged_nets:
                    # Conflict: wizard and auto both define this net
                    conflicts_resolved += 1
                    self.logger.warning(f"Net '{net_name}' defined by both wizard and auto-generation, using wizard version")
                    continue
                
                # Check if auto connection involves components already connected by wizard
                auto_components = {pin['component'] for pin in auto_net.pins}
                overlap = auto_components.intersection(wizard_components)
                
                if overlap:
                    # Some components already connected by wizard
                    remaining_components = auto_components - wizard_components
                    if remaining_components:
                        # Create filtered net for remaining components
                        filtered_pins = [pin for pin in auto_net.pins 
                                       if pin['component'] in remaining_components]
                        if filtered_pins:
                            auto_net.pins = filtered_pins
                            merged_nets[f"AUTO_{net_name}"] = auto_net
                            auto_nets_added += 1
                            self.logger.debug(f"Added filtered auto net 'AUTO_{net_name}' for remaining components")
                else:
                    # No overlap, safe to add auto connection
                    merged_nets[net_name] = auto_net
                    auto_nets_added += 1
                    self.logger.debug(f"Added auto net '{net_name}'")
            
            self.conversion_stats['conflicts_resolved'] = conflicts_resolved
            self.logger.info(f"Merge complete: {len(merged_nets)} total nets "
                           f"({auto_nets_added} auto, {conflicts_resolved} conflicts resolved)")
            
            return merged_nets
            
        except Exception as e:
            self.logger.error(f"Error merging connections: {e}")
            return merged_nets  # Return partial results
    
    def prepare_for_sexp_generator(self, bom_data: List[Dict[str, Any]], 
                                 connections: ConnectionSet) -> Dict[str, Any]:
        """
        Prepare complete data package for label_based_sexp_generator.
        
        This method formats all necessary data (components, connections, metadata)
        in the exact format expected by the existing schematic generation logic.
        
        Args:
            bom_data: Original BOM component data
            connections: ConnectionSet from wizard (may be empty if skipped)
            
        Returns:
            Complete data package ready for schematic generation
        """
        self.logger.info(f"Preparing data for S-expression generation: "
                        f"{len(bom_data)} components, {len(connections.connections)} connections")
        
        try:
            # Convert connections to net labels
            net_labels = self.convert_to_net_labels(connections)
            
            # Enhance component data with connection information
            enhanced_components = self._enhance_components_with_connections(bom_data, net_labels)
            
            # Prepare metadata for generation
            generation_metadata = self._prepare_generation_metadata(connections, net_labels)
            
            # Create complete data package
            result_package = {
                'components': enhanced_components,
                'net_labels': {name: self._net_label_to_dict(info) for name, info in net_labels.items()},
                'metadata': generation_metadata,
                'original_bom': bom_data,
                'wizard_used': len(connections.connections) > 0,
                'connection_stats': {
                    'total_connections': len(connections.connections),
                    'total_nets': len(net_labels),
                    'components_connected': len(connections.get_components()),
                    'components_total': len(bom_data)
                }
            }
            
            self.conversion_stats['components_processed'] = len(enhanced_components)
            self.logger.info("Data package prepared successfully for schematic generation")
            
            return result_package
            
        except Exception as e:
            self.logger.error(f"Error preparing data for S-expression generator: {e}")
            raise ValueError(f"Failed to prepare generation data: {e}")
    
    def handle_empty_connections(self, bom_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Handle case when wizard is skipped (no connections defined).
        
        Creates empty connection set that still works with existing generation logic.
        
        Args:
            bom_data: Component data without connections
            
        Returns:
            Data package for components-only schematic generation
        """
        self.logger.info("Handling empty connections (wizard skipped)")
        
        # Create empty ConnectionSet
        empty_connections = ConnectionSet(
            project_name="Components Only",
            connections=[],
            components=bom_data,
            metadata={'wizard_skipped': True}
        )
        
        return self.prepare_for_sexp_generator(bom_data, empty_connections)
    
    def handle_partial_connections(self, bom_data: List[Dict[str, Any]], 
                                 connections: ConnectionSet) -> Dict[str, Any]:
        """
        Handle partial connections where some components are not connected.
        
        Args:
            bom_data: All component data
            connections: Partial ConnectionSet
            
        Returns:
            Data package highlighting connected vs unconnected components
        """
        self.logger.info("Handling partial connections")
        
        connected_components = connections.get_components()
        all_components = {comp.get('reference', comp.get('designator', '')) for comp in bom_data}
        unconnected = all_components - connected_components
        
        if unconnected:
            self.logger.warning(f"Found {len(unconnected)} unconnected components: {sorted(unconnected)}")
        
        result = self.prepare_for_sexp_generator(bom_data, connections)
        result['partial_connections'] = {
            'connected_components': list(connected_components),
            'unconnected_components': list(unconnected),
            'connection_coverage': len(connected_components) / len(all_components) if all_components else 0
        }
        
        return result
    
    def validate_integration_data(self, data_package: Dict[str, Any]) -> IntegrationResult:
        """
        Validate prepared data package before sending to schematic generation.
        
        Args:
            data_package: Data prepared by prepare_for_sexp_generator
            
        Returns:
            IntegrationResult with validation status and details
        """
        warnings = []
        errors = []
        
        try:
            # Validate required fields
            required_fields = ['components', 'net_labels', 'metadata']
            for field in required_fields:
                if field not in data_package:
                    errors.append(f"Missing required field: {field}")
            
            # Validate components
            components = data_package.get('components', [])
            if not isinstance(components, list):
                errors.append("Components must be a list")
            elif len(components) == 0:
                warnings.append("No components found in data package")
            
            # Validate net labels
            net_labels = data_package.get('net_labels', {})
            if not isinstance(net_labels, dict):
                errors.append("Net labels must be a dictionary")
            
            # Check for common issues
            if len(net_labels) == 0:
                warnings.append("No connections defined - generating components-only schematic")
            
            # Validate component-connection consistency
            connected_refs = set()
            for net_name, net_data in net_labels.items():
                for pin in net_data.get('pins', []):
                    connected_refs.add(pin.get('component'))
            
            component_refs = {comp.get('reference', comp.get('designator')) for comp in components}
            missing_components = connected_refs - component_refs
            if missing_components:
                errors.append(f"Connections reference missing components: {missing_components}")
            
            success = len(errors) == 0
            
            return IntegrationResult(
                success=success,
                net_labels={name: NetLabelInfo(**data) if isinstance(data, dict) else data 
                          for name, data in net_labels.items()},
                component_data=components,
                generation_metadata=data_package.get('metadata', {}),
                warnings=warnings,
                errors=errors,
                conversion_stats=self.conversion_stats.copy()
            )
            
        except Exception as e:
            errors.append(f"Validation error: {e}")
            return IntegrationResult(
                success=False,
                net_labels={},
                component_data=[],
                generation_metadata={},
                warnings=warnings,
                errors=errors,
                conversion_stats=self.conversion_stats.copy()
            )
    
    # ========================================================================
    # Private Helper Methods
    # ========================================================================
    
    def _convert_connection_to_net_label(self, connection: Connection) -> NetLabelInfo:
        """Convert a single Connection to NetLabelInfo"""
        pins = []
        
        # Add from pin
        pins.append({
            'component': connection.from_pin.component_ref,
            'pin': connection.from_pin.pin_id,
            'pin_name': connection.from_pin.pin_name,
            'pin_type': connection.from_pin.pin_type.value if connection.from_pin.pin_type else None
        })
        
        # Add to pins
        for to_pin in connection.to_pins:
            pins.append({
                'component': to_pin.component_ref,
                'pin': to_pin.pin_id,
                'pin_name': to_pin.pin_name,
                'pin_type': to_pin.pin_type.value if to_pin.pin_type else None
            })
        
        return NetLabelInfo(
            net_name=connection.net_name,
            pins=pins,
            category=connection.category.value,
            voltage_level=connection.voltage_level,
            current_rating=connection.current_rating,
            description=connection.description
        )
    
    def _convert_auto_connections(self, auto_connections: Dict[str, Any]) -> Dict[str, NetLabelInfo]:
        """Convert auto-generated connections to NetLabelInfo format"""
        net_labels = {}
        
        # This would convert existing auto-connection format to NetLabelInfo
        # Implementation depends on the exact format of auto_connections
        # For now, we'll handle common formats
        
        if isinstance(auto_connections, dict):
            for net_name, net_data in auto_connections.items():
                if isinstance(net_data, dict) and 'pins' in net_data:
                    net_labels[net_name] = NetLabelInfo(
                        net_name=net_name,
                        pins=net_data['pins'],
                        category=net_data.get('category', 'signal'),
                        voltage_level=net_data.get('voltage_level'),
                        current_rating=net_data.get('current_rating'),
                        description=net_data.get('description')
                    )
        
        return net_labels
    
    def _enhance_components_with_connections(self, bom_data: List[Dict[str, Any]], 
                                          net_labels: Dict[str, NetLabelInfo]) -> List[Dict[str, Any]]:
        """Add connection information to component data"""
        enhanced_components = []
        
        # Create component reference to nets mapping
        component_nets = {}
        for net_name, net_info in net_labels.items():
            for pin in net_info.pins:
                comp_ref = pin['component']
                if comp_ref not in component_nets:
                    component_nets[comp_ref] = []
                component_nets[comp_ref].append({
                    'net_name': net_name,
                    'pin': pin['pin'],
                    'category': net_info.category
                })
        
        # Enhance each component with connection info
        for component in bom_data:
            enhanced_comp = component.copy()
            comp_ref = component.get('reference', component.get('designator', ''))
            
            if comp_ref in component_nets:
                enhanced_comp['connections'] = component_nets[comp_ref]
                enhanced_comp['is_connected'] = True
            else:
                enhanced_comp['connections'] = []
                enhanced_comp['is_connected'] = False
            
            enhanced_components.append(enhanced_comp)
        
        return enhanced_components
    
    def _prepare_generation_metadata(self, connections: ConnectionSet, 
                                   net_labels: Dict[str, NetLabelInfo]) -> Dict[str, Any]:
        """Prepare metadata for schematic generation"""
        return {
            'generation_method': 'wizard_integration',
            'wizard_version': '1.0.0',
            'connection_set_id': connections.set_id,
            'project_name': connections.project_name,
            'created_at': datetime.utcnow().isoformat(),
            'total_nets': len(net_labels),
            'total_connections': len(connections.connections),
            'net_categories': {
                category: len([net for net in net_labels.values() if net.category == category])
                for category in set(net.category for net in net_labels.values())
            },
            'validation_passed': connections.validation_result is not None and connections.validation_result.is_valid if connections.validation_result else False,
            'conversion_stats': self.conversion_stats.copy()
        }
    
    def _net_label_to_dict(self, net_info: NetLabelInfo) -> Dict[str, Any]:
        """Convert NetLabelInfo to dictionary format"""
        return {
            'net_name': net_info.net_name,
            'pins': net_info.pins,
            'category': net_info.category,
            'voltage_level': net_info.voltage_level,
            'current_rating': net_info.current_rating,
            'description': net_info.description
        }

    def generate_two_stage_schematic(
        self,
        bom_data: List[Dict[str, Any]],
        connections: ConnectionSet,
        base_schematic: Optional[str] = None
    ) -> TwoStageResult:
        """
        Generate schematic using two-stage workflow: base → enhancement
        
        Args:
            bom_data: Component data from BOM parsing
            connections: ConnectionSet from wizard (may be empty)
            base_schematic: Optional pre-generated base schematic
            
        Returns:
            TwoStageResult with both base and enhanced schematics
        """
        if not self.enable_two_stage:
            return TwoStageResult(
                success=False,
                base_schematic="",
                error_message="Two-stage workflow not available"
            )
        
        self.logger.info(f"Starting two-stage generation: {len(bom_data)} components, {len(connections.connections)} connections")
        
        try:
            # Stage 1: Generate or use base schematic (components only)
            if base_schematic is None:
                base_schematic = self._generate_base_schematic(bom_data)
            
            self.logger.debug("Base schematic generated/provided")
            
            # Stage 2: Enhance with connections if any exist
            if len(connections.connections) > 0:
                enhancement_connections = self._convert_to_enhancement_connections(connections)
                enhancement_result = self.schematic_enhancer.enhance_schematic(
                    base_schematic,
                    enhancement_connections,
                    EnhancementConfig(
                        add_wires=True,
                        optimize_routing=True,
                        validate_connections=True,
                        preserve_existing=True
                    )
                )
                
                if enhancement_result.success:
                    self.conversion_stats['two_stage_used'] = True
                    self.conversion_stats['enhancement_success'] = True
                    
                    self.logger.info(f"Enhancement successful: {enhancement_result.connections_added} connections, "
                                   f"{enhancement_result.labels_added} labels, {enhancement_result.wires_added} wires")
                    
                    return TwoStageResult(
                        success=True,
                        base_schematic=base_schematic,
                        enhanced_schematic=enhancement_result.enhanced_schematic,
                        connections_added=enhancement_result.connections_added,
                        labels_added=enhancement_result.labels_added,
                        wires_added=enhancement_result.wires_added,
                        validation_results=enhancement_result.validation_results,
                        performance_metrics=enhancement_result.performance_metrics
                    )
                else:
                    self.logger.warning(f"Enhancement failed: {enhancement_result.error_message}")
                    # Return base schematic if enhancement fails
                    return TwoStageResult(
                        success=True,
                        base_schematic=base_schematic,
                        enhanced_schematic=None,
                        error_message=f"Enhancement failed: {enhancement_result.error_message}"
                    )
            else:
                # No connections to add, return base schematic
                self.logger.info("No connections provided, returning base schematic")
                return TwoStageResult(
                    success=True,
                    base_schematic=base_schematic,
                    enhanced_schematic=None
                )
                
        except Exception as e:
            self.logger.error(f"Two-stage generation failed: {e}")
            return TwoStageResult(
                success=False,
                base_schematic=base_schematic or "",
                error_message=f"Two-stage generation failed: {str(e)}"
            )
    
    def _generate_base_schematic(self, bom_data: List[Dict[str, Any]]) -> str:
        """Generate base schematic with components only"""
        try:
            # Use existing label_based_sexp_generator for base schematic
            from ..label_based_sexp_generator import LabelBasedSExpressionGenerator
            generator = LabelBasedSExpressionGenerator()
            
            # Generate components-only schematic
            result = generator.generate_schematic_with_labels(
                components=bom_data,
                net_labels={},  # No connections for base
                config={'components_only': True}
            )
            
            return result.schematic_content if hasattr(result, 'schematic_content') else str(result)
            
        except Exception as e:
            self.logger.error(f"Base schematic generation failed: {e}")
            raise ValueError(f"Failed to generate base schematic: {e}")
    
    def _convert_to_enhancement_connections(self, connections: ConnectionSet) -> List['EnhancementConnection']:
        """Convert wizard connections to schematic enhancement format"""
        enhancement_connections = []
        
        for connection in connections.connections:
            # Convert each wizard connection to enhancement format
            for to_pin in connection.to_pins:
                enhancement_conn = EnhancementConnection(
                    from_component=connection.from_pin.component_ref,
                    from_pin=connection.from_pin.pin_id,
                    to_component=to_pin.component_ref,
                    to_pin=to_pin.pin_id,
                    net_name=connection.net_name,
                    connection_type="direct"  # Default connection type
                )
                enhancement_connections.append(enhancement_conn)
        
        self.logger.debug(f"Converted {len(connections.connections)} wizard connections to {len(enhancement_connections)} enhancement connections")
        return enhancement_connections

    def validate_two_stage_compatibility(self, bom_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Validate that data is compatible with two-stage workflow
        
        Args:
            bom_data: Component data to validate
            
        Returns:
            Validation report for two-stage compatibility
        """
        report = {
            'compatible': self.enable_two_stage,
            'services_available': ENHANCEMENT_AVAILABLE,
            'component_count': len(bom_data),
            'issues': [],
            'recommendations': []
        }
        
        if not ENHANCEMENT_AVAILABLE:
            report['issues'].append("Schematic enhancement services not available")
            report['recommendations'].append("Install schematic enhancement dependencies")
        
        if len(bom_data) == 0:
            report['issues'].append("No components provided for schematic generation")
            report['recommendations'].append("Provide valid BOM data with components")
        
        # Check for required component fields
        required_fields = ['reference', 'value', 'lib_id']
        for i, component in enumerate(bom_data):
            missing_fields = [field for field in required_fields if field not in component]
            if missing_fields:
                report['issues'].append(f"Component {i} missing required fields: {missing_fields}")
        
        report['compatible'] = report['compatible'] and len(report['issues']) == 0
        return report


# ============================================================================
# Convenience Functions
# ============================================================================

def create_integration_bridge() -> IntegrationBridge:
    """
    Create a new integration bridge instance.
    
    Returns:
        Configured IntegrationBridge ready for use
    """
    return IntegrationBridge()


def convert_wizard_connections_for_schematic(bom_data: List[Dict[str, Any]], 
                                           connections: ConnectionSet) -> Dict[str, Any]:
    """
    Convenience function to convert wizard connections for schematic generation.
    
    Args:
        bom_data: Original BOM component data
        connections: ConnectionSet from wizard
        
    Returns:
        Data package ready for label_based_sexp_generator
    """
    bridge = create_integration_bridge()
    return bridge.prepare_for_sexp_generator(bom_data, connections)


def handle_wizard_skip(bom_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Convenience function for handling skipped wizard (components only).
    
    Args:
        bom_data: Component data without connections
        
    Returns:
        Data package for components-only schematic
    """
    bridge = create_integration_bridge()
    return bridge.handle_empty_connections(bom_data)


def generate_two_stage_schematic(
    bom_data: List[Dict[str, Any]], 
    connections: ConnectionSet,
    base_schematic: Optional[str] = None
) -> TwoStageResult:
    """
    Convenience function for two-stage schematic generation.
    
    Args:
        bom_data: Component data from BOM parsing
        connections: ConnectionSet from wizard
        base_schematic: Optional pre-generated base schematic
        
    Returns:
        TwoStageResult with base and enhanced schematics
    """
    bridge = create_integration_bridge()
    return bridge.generate_two_stage_schematic(bom_data, connections, base_schematic)


def validate_enhancement_compatibility(bom_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Convenience function to validate two-stage workflow compatibility.
    
    Args:
        bom_data: Component data to validate
        
    Returns:
        Compatibility validation report
    """
    bridge = create_integration_bridge()
    return bridge.validate_two_stage_compatibility(bom_data)


# ============================================================================
# Integration Utilities
# ============================================================================

def validate_bridge_compatibility() -> Dict[str, Any]:
    """
    Validate that the integration bridge is compatible with existing services.
    
    Returns:
        Compatibility report
    """
    compatibility_report = {
        'bridge_available': True,
        'services_compatible': {},
        'warnings': [],
        'recommendations': []
    }
    
    try:
        # Test imports of services we integrate with
        services_to_test = [
            ('label_based_sexp_generator', 'app.services.label_based_sexp_generator'),
            ('net_label_generator', 'app.services.net_label_generator'),
            ('component_type_detector', 'app.services.component_type_detector')
        ]
        
        for service_name, import_path in services_to_test:
            try:
                __import__(import_path)
                compatibility_report['services_compatible'][service_name] = True
            except ImportError:
                compatibility_report['services_compatible'][service_name] = False
                compatibility_report['warnings'].append(f"Service {service_name} not available")
        
        # Check if any critical services are missing
        critical_services = ['label_based_sexp_generator']
        missing_critical = [svc for svc in critical_services 
                          if not compatibility_report['services_compatible'].get(svc, False)]
        
        if missing_critical:
            compatibility_report['warnings'].append(f"Critical services missing: {missing_critical}")
            compatibility_report['recommendations'].append("Ensure all PCB Agent services are properly installed")
        
        return compatibility_report
        
    except Exception as e:
        logger.error(f"Error validating bridge compatibility: {e}")
        compatibility_report['bridge_available'] = False
        compatibility_report['warnings'].append(f"Bridge validation error: {e}")
        return compatibility_report


# ============================================================================
# Export List
# ============================================================================

__all__ = [
    # Core classes
    'IntegrationBridge',
    'NetLabelInfo',
    'IntegrationResult',
    'TwoStageResult',
    # Convenience functions
    'create_integration_bridge',
    'convert_wizard_connections_for_schematic',
    'handle_wizard_skip',
    'generate_two_stage_schematic',
    'validate_enhancement_compatibility',
    'validate_bridge_compatibility'
]