"""
Label Deduplication System for KiCad Schematic Generation

This module fixes critical issues with net label generation:
1. Removes duplicate VCC/GND labels at same positions
2. Uses consistent label naming conventions
3. Positions labels logically near component pins
4. Removes overly long auto-generated label names
5. Ensures unique label positioning

CRITICAL FIXES:
- Remove duplicate labels at same coordinates
- Standardize VCC/GND naming conventions
- Clean up verbose auto-generated names
- Ensure optimal label positioning
- Prevent label overlap issues
"""

import logging
import uuid
from typing import Dict, List, Set, Tuple, Optional
from dataclasses import dataclass
from collections import defaultdict
import math

try:
    from ..models.net_labels import NetLabel, Position, LabelOrientation
except ImportError:
    from app.models.net_labels import NetLabel, Position, LabelOrientation

logger = logging.getLogger(__name__)

@dataclass
class LabelCluster:
    """Group of labels at similar positions"""
    position: Position
    labels: List[NetLabel]
    priority_score: float
    net_type: str  # 'power', 'ground', 'signal'

class LabelDeduplicator:
    """
    Removes duplicate labels and optimizes label positioning.
    
    Solves critical issues:
    - Duplicate VCC/GND labels at same positions
    - Overly verbose auto-generated names
    - Poor label positioning causing overlap
    - Inconsistent naming conventions
    """
    
    def __init__(self):
        self.position_tolerance = 5.0  # mm tolerance for position similarity
        self.standard_names = self._build_standard_names()
        self.name_priorities = self._build_name_priorities()
        
    def _build_standard_names(self) -> Dict[str, str]:
        """Build standard name mappings for cleanup"""
        return {
            # Power rail standardization
            'VCC': 'VCC',
            'VDD': 'VDD', 
            '5V': '+5V',
            '3V3': '+3V3',
            '12V': '+12V',
            'VBAT': 'VBAT',
            'POWER_IN': 'VCC',
            'POWER': 'VCC',
            'V+': 'VCC',
            
            # Ground standardization
            'GND': 'GND',
            'VSS': 'VSS',
            'GROUND': 'GND',
            'DGND': 'DGND',
            'AGND': 'AGND',
            'V-': 'GND',
            
            # Communication buses
            'I2C_SDA': 'SDA',
            'I2C_SCL': 'SCL',
            'SPI_MOSI': 'MOSI',
            'SPI_MISO': 'MISO',
            'SPI_SCK': 'SCK',
            'SPI_CS': 'CS',
            'UART_TX': 'TX',
            'UART_RX': 'RX',
            
            # Reset and control
            'RESET': 'RESET',
            'NRST': 'NRST',
            'RST': 'RESET',
            
            # Crystal/Clock
            'XTAL1': 'XTAL1',
            'XTAL2': 'XTAL2',
            'CLK': 'CLK',
            'CLOCK': 'CLK'
        }
    
    def _build_name_priorities(self) -> Dict[str, int]:
        """Build name priority scores for deduplication"""
        return {
            # Power (highest priority)
            'VCC': 100, 'VDD': 100, '+5V': 95, '+3V3': 95, '+12V': 95,
            'VBAT': 90, 'POWER_IN': 85,
            
            # Ground (highest priority)
            'GND': 100, 'VSS': 100, 'DGND': 95, 'AGND': 95,
            
            # Communication (high priority)
            'SDA': 80, 'SCL': 80, 'MOSI': 80, 'MISO': 80, 'SCK': 80, 'CS': 80,
            'TX': 80, 'RX': 80,
            
            # Control (medium priority)
            'RESET': 70, 'NRST': 70, 'CLK': 70,
            
            # Crystal (medium priority)
            'XTAL1': 60, 'XTAL2': 60,
            
            # Generic signals (lower priority)
            'LED_DRIVE': 50, 'RC_FILT': 50, 'VDIV': 50
        }
    
    def deduplicate_labels(self, labels: List[NetLabel]) -> List[NetLabel]:
        """
        Remove duplicate labels and optimize positioning.
        
        Args:
            labels: List of NetLabel objects to deduplicate
            
        Returns:
            Deduplicated and optimized list of NetLabel objects
        """
        if not labels:
            return []
        
        logger.info(f"🔧 Deduplicating {len(labels)} labels")
        
        # Step 1: Clean up label names
        cleaned_labels = [self._clean_label(label) for label in labels]
        
        # Step 2: Group labels by position similarity
        clusters = self._cluster_labels_by_position(cleaned_labels)
        
        # Step 3: Deduplicate within each cluster
        deduplicated_labels = []
        for cluster in clusters:
            best_label = self._select_best_label_from_cluster(cluster)
            if best_label:
                deduplicated_labels.append(best_label)
        
        # Step 4: Optimize label positioning to prevent overlap
        optimized_labels = self._optimize_label_positions(deduplicated_labels)
        
        # Step 5: Final validation and cleanup
        final_labels = self._validate_and_cleanup(optimized_labels)
        
        removed_count = len(labels) - len(final_labels)
        logger.info(f"✅ Label deduplication complete: {len(final_labels)} labels retained, {removed_count} duplicates removed")
        
        return final_labels
    
    def _clean_label(self, label: NetLabel) -> NetLabel:
        """Clean up individual label name and properties"""
        original_name = label.name
        cleaned_name = original_name
        
        # Remove excessive prefixes/suffixes
        cleaned_name = self._remove_verbose_prefixes(cleaned_name)
        
        # Apply standard name mappings
        if cleaned_name in self.standard_names:
            cleaned_name = self.standard_names[cleaned_name]
        
        # Clean up auto-generated names
        cleaned_name = self._simplify_auto_generated_names(cleaned_name)
        
        # Create new label with cleaned name
        if cleaned_name != original_name:
            return NetLabel(
                name=cleaned_name,
                component_ref=label.component_ref,
                pin_number=label.pin_number,
                position=label.position,
                orientation=label.orientation,
                priority=label.priority,
                uuid=label.uuid
            )
        
        return label
    
    def _remove_verbose_prefixes(self, name: str) -> str:
        """Remove verbose prefixes from auto-generated names"""
        # Remove common verbose patterns
        verbose_patterns = [
            r'^GENERATED_',
            r'^AUTO_',
            r'^NET_LABEL_',
            r'^SCHEMATIC_',
            r'^COMPONENT_'
        ]
        
        import re
        for pattern in verbose_patterns:
            name = re.sub(pattern, '', name, flags=re.IGNORECASE)
        
        return name.strip()
    
    def _simplify_auto_generated_names(self, name: str) -> str:
        """Simplify overly complex auto-generated names"""
        # Simplify LED driver names
        import re
        
        # LED_DRIVE_COMPONENT_1_TO_COMPONENT_2 -> LED_DRIVE_1
        name = re.sub(r'LED_DRIVE_COMPONENT_(\d+)_TO_COMPONENT_\d+', r'LED_DRIVE_\1', name)
        
        # RC_FILTER_R1_C1_OUTPUT -> RC_FILT_1
        name = re.sub(r'RC_FILTER_R(\d+)_C\d+_OUTPUT', r'RC_FILT_\1', name)
        
        # VOLTAGE_DIVIDER_R1_R2_MIDDLE -> VDIV_1
        name = re.sub(r'VOLTAGE_DIVIDER_R(\d+)_R\d+_MIDDLE', r'VDIV_\1', name)
        
        # Remove excessive underscores and spaces
        name = re.sub(r'_{2,}', '_', name)
        name = re.sub(r'\s{2,}', ' ', name)
        
        return name.strip()
    
    def _cluster_labels_by_position(self, labels: List[NetLabel]) -> List[LabelCluster]:
        """Group labels by position similarity"""
        clusters = []
        processed = set()
        
        for i, label in enumerate(labels):
            if i in processed:
                continue
            
            # Start new cluster
            cluster_labels = [label]
            processed.add(i)
            
            # Find similar positions
            for j, other_label in enumerate(labels[i+1:], i+1):
                if j in processed:
                    continue
                
                if self._positions_similar(label.position, other_label.position):
                    cluster_labels.append(other_label)
                    processed.add(j)
            
            # Create cluster
            cluster = LabelCluster(
                position=self._calculate_cluster_center(cluster_labels),
                labels=cluster_labels,
                priority_score=max(self._get_label_priority(l) for l in cluster_labels),
                net_type=self._determine_net_type(cluster_labels[0].name)
            )
            clusters.append(cluster)
        
        return clusters
    
    def _positions_similar(self, pos1: Position, pos2: Position) -> bool:
        """Check if two positions are similar within tolerance"""
        distance = math.sqrt((pos1.x - pos2.x)**2 + (pos1.y - pos2.y)**2)
        return distance <= self.position_tolerance
    
    def _calculate_cluster_center(self, labels: List[NetLabel]) -> Position:
        """Calculate optimal center position for cluster"""
        avg_x = sum(label.position.x for label in labels) / len(labels)
        avg_y = sum(label.position.y for label in labels) / len(labels)
        return Position(x=avg_x, y=avg_y)
    
    def _get_label_priority(self, label: NetLabel) -> int:
        """Get priority score for label based on name"""
        name = label.name.upper()
        
        # Check for exact matches
        if name in self.name_priorities:
            return self.name_priorities[name]
        
        # Check for partial matches
        for key, priority in self.name_priorities.items():
            if key in name:
                return priority - 10  # Slightly lower for partial matches
        
        return 10  # Default low priority
    
    def _determine_net_type(self, name: str) -> str:
        """Determine net type from name"""
        name_upper = name.upper()
        
        if any(power in name_upper for power in ['VCC', 'VDD', 'V+', '+5V', '+3V3', '+12V', 'VBAT', 'POWER']):
            return 'power'
        elif any(gnd in name_upper for gnd in ['GND', 'VSS', 'V-', 'GROUND']):
            return 'ground'
        else:
            return 'signal'
    
    def _select_best_label_from_cluster(self, cluster: LabelCluster) -> Optional[NetLabel]:
        """Select the best label from a cluster"""
        if not cluster.labels:
            return None
        
        if len(cluster.labels) == 1:
            return cluster.labels[0]
        
        # Find label with highest priority
        best_label = max(cluster.labels, key=self._get_label_priority)
        
        # Use cluster center position for optimal placement
        return NetLabel(
            name=best_label.name,
            component_ref=best_label.component_ref,
            pin_number=best_label.pin_number,
            position=cluster.position,
            orientation=best_label.orientation,
            priority=best_label.priority,
            uuid=str(uuid.uuid4())  # Generate new UUID for deduplicated label
        )
    
    def _optimize_label_positions(self, labels: List[NetLabel]) -> List[NetLabel]:
        """Optimize label positions to prevent overlap"""
        if len(labels) <= 1:
            return labels
        
        optimized = []
        position_grid = {}  # Track used positions
        grid_size = 10.0  # 10mm grid
        
        for label in labels:
            # Find optimal grid position
            grid_x = round(label.position.x / grid_size) * grid_size
            grid_y = round(label.position.y / grid_size) * grid_size
            
            # Check for conflicts and resolve
            while (grid_x, grid_y) in position_grid:
                # Move to next available position
                net_type = self._determine_net_type(label.name)
                if net_type == 'power':
                    grid_y += grid_size  # Move power labels up
                elif net_type == 'ground':
                    grid_y -= grid_size  # Move ground labels down
                else:
                    grid_x += grid_size  # Move signal labels right
            
            # Update position and track usage
            optimized_position = Position(x=grid_x, y=grid_y)
            position_grid[(grid_x, grid_y)] = label.name
            
            optimized_label = NetLabel(
                name=label.name,
                component_ref=label.component_ref,
                pin_number=label.pin_number,
                position=optimized_position,
                orientation=label.orientation,
                priority=label.priority,
                uuid=label.uuid
            )
            optimized.append(optimized_label)
        
        return optimized
    
    def _validate_and_cleanup(self, labels: List[NetLabel]) -> List[NetLabel]:
        """Final validation and cleanup of labels"""
        validated = []
        used_names = set()
        
        for label in labels:
            # Skip labels with empty names
            if not label.name or label.name.strip() == '':
                continue
            
            # Handle duplicate names by adding suffix
            original_name = label.name
            counter = 1
            while label.name in used_names:
                label.name = f"{original_name}_{counter}"
                counter += 1
            
            used_names.add(label.name)
            validated.append(label)
        
        return validated

# Global deduplicator instance
label_deduplicator = LabelDeduplicator()

def deduplicate_net_labels(labels: List[NetLabel]) -> List[NetLabel]:
    """
    Convenience function to deduplicate net labels.
    
    Args:
        labels: List of NetLabel objects
        
    Returns:
        Deduplicated and optimized list of NetLabel objects
    """
    return label_deduplicator.deduplicate_labels(labels)

def clean_label_names(labels: List[NetLabel]) -> List[NetLabel]:
    """
    Clean up label names without full deduplication.
    
    Args:
        labels: List of NetLabel objects
        
    Returns:
        List of NetLabel objects with cleaned names
    """
    return [label_deduplicator._clean_label(label) for label in labels]