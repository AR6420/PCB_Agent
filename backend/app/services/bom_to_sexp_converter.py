"""
Complete BOM to S-expression converter
Takes parsed component data and generates valid KiCad .kicad_sch file content.
"""

import uuid
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import logging

from ..utils.kicad_templates import KiCadTemplates, ComponentProperties

logger = logging.getLogger(__name__)


@dataclass
class ComponentData:
    """Component data from BOM parser"""
    reference: str
    value: str
    footprint: str
    description: str = ""
    datasheet: str = ""
    manufacturer: str = ""
    part_number: str = ""
    quantity: int = 1


class BOMToSExpressionConverter:
    """Convert BOM component data to valid KiCad S-expression format"""
    
    def __init__(self):
        self.templates = KiCadTemplates()
        # Add job management functionality
        self.jobs = {}  # Store job information
        self.job_counter = 0
        logger.info("BOM to S-expression converter initialized")
    
    def convert_components_to_schematic(self, 
                                     components: List[ComponentData],
                                     title: str = "Generated Schematic",
                                     company: str = "",
                                     revision: str = "1") -> Tuple[str, str, List[str]]:
        """
        Convert BOM components to KiCad schematic format
        
        Returns:
            Tuple of (schematic_content, lib_table_content, warnings)
        """
        try:
            warnings = []
            
            if not components:
                logger.warning("No components provided for conversion")
                return self._generate_empty_schematic(title, company, revision), "", ["No components to convert"]
            
            logger.info(f"Converting {len(components)} components to schematic")
            
            # Validate and process components
            validated_components = []
            used_libraries = set()
            
            for comp in components:
                validated_comp = self._validate_and_process_component(comp)
                validated_components.append(validated_comp)
                
                # Get library for this component
                lib_name, _ = self.templates.get_component_mapping(validated_comp.reference)
                used_libraries.add(lib_name)
            
            # Calculate component positions
            positions = self.templates.calculate_grid_positions(len(validated_components))
            
            # Generate schematic content
            schematic_content = self._generate_schematic_content(
                validated_components, 
                positions,
                title, 
                company, 
                revision
            )
            
            # Generate library table
            lib_table_content = self.templates.generate_symbol_lib_table(list(used_libraries))
            
            logger.info(f"Successfully generated schematic: {len(schematic_content)} characters")
            
            return schematic_content, lib_table_content, warnings
            
        except Exception as e:
            logger.error(f"Error converting BOM to schematic: {e}")
            raise
    
    def _validate_and_process_component(self, comp: ComponentData) -> ComponentData:
        """Validate and clean component data"""
        
        # Sanitize reference
        clean_ref = self.templates.validate_reference(comp.reference)
        
        # Sanitize text fields
        clean_value = self.templates.sanitize_for_kicad(comp.value) or "Unknown"
        clean_footprint = self._get_default_footprint_if_empty(comp.footprint, clean_ref)
        clean_description = self.templates.sanitize_for_kicad(comp.description)
        clean_datasheet = self.templates.sanitize_for_kicad(comp.datasheet)
        clean_manufacturer = self.templates.sanitize_for_kicad(comp.manufacturer)
        clean_part_number = self.templates.sanitize_for_kicad(comp.part_number)
        
        return ComponentData(
            reference=clean_ref,
            value=clean_value,
            footprint=clean_footprint,
            description=clean_description,
            datasheet=clean_datasheet,
            manufacturer=clean_manufacturer,
            part_number=clean_part_number,
            quantity=comp.quantity
        )
    
    def _get_default_footprint_if_empty(self, footprint: str, reference: str) -> str:
        """Get default footprint if none provided"""
        if footprint and footprint.strip():
            return footprint.strip()
        
        # Default footprints based on component type
        ref_upper = reference.upper()
        if ref_upper.startswith('R'):
            return "Resistor_SMD:R_0805_2012Metric"
        elif ref_upper.startswith('C'):
            return "Capacitor_SMD:C_0805_2012Metric"
        elif ref_upper.startswith('L'):
            return "Inductor_SMD:L_0805_2012Metric"
        elif ref_upper.startswith('D'):
            return "Diode_SMD:D_0805_2012Metric"
        elif ref_upper.startswith('U') or ref_upper.startswith('IC'):
            return "Package_DIP:DIP-8_W7.62mm"
        elif ref_upper.startswith('Q'):
            return "Package_TO_SOT_THT:TO-92_Inline"
        elif ref_upper.startswith('J'):
            return "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
        else:
            return "Package_DIP:DIP-8_W7.62mm"  # Default fallback
    
    def _generate_schematic_content(self, 
                                  components: List[ComponentData],
                                  positions: List[Tuple[float, float]],
                                  title: str,
                                  company: str,
                                  revision: str) -> str:
        """Generate complete schematic S-expression content"""
        
        # Generate file header
        header = self.templates.generate_file_header(title, company, revision)
        
        # Generate component instances
        component_instances = []
        
        for i, (comp, pos) in enumerate(zip(components, positions)):
            # Get library and symbol for this component
            lib_name, symbol_name = self.templates.get_component_mapping(comp.reference)
            lib_id = f"{lib_name}:{symbol_name}"
            
            # Create component properties
            props = ComponentProperties(
                reference=comp.reference,
                value=comp.value,
                footprint=comp.footprint,
                description=comp.description,
                datasheet=comp.datasheet,
                manufacturer=comp.manufacturer,
                part_number=comp.part_number
            )
            
            # Generate component instance
            instance = self.templates.generate_component_instance(
                lib_id=lib_id,
                reference=comp.reference,
                value=comp.value,
                footprint=comp.footprint,
                x=pos[0],
                y=pos[1],
                properties=props
            )
            
            component_instances.append(instance)
        
        # Combine all parts
        instances_content = "\n\n".join(component_instances)
        
        # Complete schematic
        schematic = header + instances_content + "\n\n)\n"
        
        return schematic
    
    def _generate_empty_schematic(self, title: str, company: str, revision: str) -> str:
        """Generate empty schematic with just header and footer"""
        header = self.templates.generate_file_header(title, company, revision)
        return header + ")\n"
    
    def convert_bom_dict_to_components(self, bom_data: List[Dict[str, Any]]) -> List[ComponentData]:
        """Convert BOM dictionary data to ComponentData objects"""
        components = []
        
        for item in bom_data:
            component = ComponentData(
                reference=str(item.get('reference', '')),
                value=str(item.get('value', '')),
                footprint=str(item.get('footprint', '')),
                description=str(item.get('description', '')),
                datasheet=str(item.get('datasheet', '')),
                manufacturer=str(item.get('manufacturer', '')),
                part_number=str(item.get('part_number', '')),
                quantity=int(item.get('quantity', 1))
            )
            components.append(component)
        
        return components
    
    def convert_bom_objects_to_components(self, bom_objects: List[Any]) -> List[ComponentData]:
        """Convert BOM parser objects to ComponentData objects"""
        components = []
        
        for obj in bom_objects:
            component = ComponentData(
                reference=getattr(obj, 'reference', ''),
                value=getattr(obj, 'value', ''),
                footprint=getattr(obj, 'footprint', ''),
                description=getattr(obj, 'description', ''),
                datasheet=getattr(obj, 'datasheet', ''),
                manufacturer=getattr(obj, 'manufacturer', ''),
                part_number=getattr(obj, 'part_number', ''),
                quantity=getattr(obj, 'quantity', 1)
            )
            components.append(component)
        
        return components

    # Job management methods
    def get_conversion_statistics(self) -> Dict[str, Any]:
        """Get conversion statistics"""
        completed_jobs = [job for job in self.jobs.values() if job.get('status') == 'completed']
        failed_jobs = [job for job in self.jobs.values() if job.get('status') == 'failed']
        
        return {
            "total_jobs": len(self.jobs),
            "completed_jobs": len(completed_jobs),
            "failed_jobs": len(failed_jobs),
            "active_jobs": len(self.jobs) - len(completed_jobs) - len(failed_jobs)
        }
    
    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a specific job"""
        return self.jobs.get(job_id)
    
    def get_all_jobs(self) -> List[Dict[str, Any]]:
        """Get all job summaries"""
        return [
            {
                "job_id": job_id,
                "status": job_data.get("status", "unknown"),
                "created_at": job_data.get("created_at"),
                "filename": job_data.get("filename", "")
            }
            for job_id, job_data in self.jobs.items()
        ]
    
    def get_output_file(self, job_id: str) -> Optional[Any]:
        """Get output file path for a job (stub implementation)"""
        # This would return a file path in a real implementation
        return None
    
    def get_lib_table_file(self, job_id: str) -> Optional[Any]:
        """Get library table file path for a job (stub implementation)"""
        # This would return a file path in a real implementation
        return None
    
    def delete_job(self, job_id: str) -> bool:
        """Delete a job and its associated files"""
        if job_id in self.jobs:
            del self.jobs[job_id]
            return True
        return False
    
    async def cleanup_old_jobs(self, max_age_hours: int) -> int:
        """Clean up old jobs (stub implementation)"""
        # This would implement actual cleanup logic
        return 0


def create_test_schematic() -> Tuple[str, str]:
    """Create a test schematic with sample components"""
    converter = BOMToSExpressionConverter()
    
    # Sample components
    test_components = [
        ComponentData(
            reference="R1",
            value="10K",
            footprint="Resistor_SMD:R_0805_2012Metric",
            description="10k resistor",
            manufacturer="Yageo",
            part_number="RC0805FR-0710KL",
            datasheet="http://example.com/R1.pdf"
        ),
        ComponentData(
            reference="C1",
            value="100nF",
            footprint="Capacitor_SMD:C_0805_2012Metric",
            description="100nF ceramic capacitor",
            manufacturer="Murata",
            part_number="GRM21BR71C104KA01L"
        )
    ]
    
    schematic, lib_table, warnings = converter.convert_components_to_schematic(
        test_components,
        title="Test Schematic",
        company="PCB Agent",
        revision="1.0"
    )
    
    return schematic, lib_table


if __name__ == "__main__":
    # Test the converter
    print("Testing BOM to S-expression converter...")
    
    try:
        schematic, lib_table = create_test_schematic()
        
        print(f"Generated schematic: {len(schematic)} characters")
        print(f"Generated lib table: {len(lib_table)} characters")
        
        print("\nFirst 500 characters of schematic:")
        print(schematic[:500])
        
        print("\nLibrary table:")
        print(lib_table)
        
        print("\nConverter test completed successfully!")
        
    except Exception as e:
        print(f"Error testing converter: {e}")
        import traceback
        traceback.print_exc()