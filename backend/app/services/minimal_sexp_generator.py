"""
Minimal S-expression Generator
Focused on generating basic but valid KiCad schematics for resistors and capacitors.
Handles exactly what we need: 1R + 1C components with proper placement and downloadable output.
"""

import uuid
from datetime import datetime
from typing import List, Dict, Any, Tuple
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class MinimalComponent:
    """Simple component data structure"""
    reference: str
    value: str
    footprint: str = ""
    description: str = ""


class MinimalSExpressionGenerator:
    """Minimal KiCad S-expression generator for basic components"""
    
    def __init__(self):
        self.component_spacing = 25.4  # mm spacing between components
        self.start_x = 50.8  # mm
        self.start_y = 50.8  # mm
    
    def generate_basic_schematic(self, 
                                components: List[MinimalComponent],
                                title: str = "Generated Schematic",
                                company: str = "",
                                revision: str = "1") -> str:
        """Generate a minimal but valid KiCad schematic"""
        
        # Generate file header
        main_uuid = str(uuid.uuid4())
        date = datetime.now().strftime("%Y-%m-%d")
        
        header = f'''(kicad_sch (version 20230121) (generator "PCB Agent Minimal")

  (uuid "{main_uuid}")

  (paper "A4")

  (lib_symbols
  )

  (title_block
    (title "{title}")
    (date "{date}")
    (rev "{revision}")
    (company "{company}")
  )

  (sheet_instances
    (path "/" (page "1"))
  )

'''
        
        # Generate components
        component_instances = []
        for i, comp in enumerate(components):
            x = self.start_x + (i * self.component_spacing)
            y = self.start_y
            
            instance = self._generate_component_instance(comp, x, y)
            component_instances.append(instance)
        
        # Combine everything
        components_section = "\n\n".join(component_instances)
        schematic = header + components_section + "\n\n)\n"
        
        return schematic
    
    def _generate_component_instance(self, comp: MinimalComponent, x: float, y: float) -> str:
        """Generate a single component instance"""
        
        # Determine component type and library
        ref_upper = comp.reference.upper()
        if ref_upper.startswith('R'):
            lib_id = "Device:R"
            symbol_type = "resistor"
        elif ref_upper.startswith('C'):
            lib_id = "Device:C"
            symbol_type = "capacitor"
        else:
            lib_id = "Device:R"  # Default fallback
            symbol_type = "resistor"
        
        # Generate UUIDs
        main_uuid = str(uuid.uuid4())
        pin1_uuid = str(uuid.uuid4())
        pin2_uuid = str(uuid.uuid4())
        project_uuid = str(uuid.uuid4())
        
        # Set default footprint if empty
        footprint = comp.footprint
        if not footprint:
            if symbol_type == "resistor":
                footprint = "Resistor_SMD:R_0805_2012Metric"
            elif symbol_type == "capacitor":
                footprint = "Capacitor_SMD:C_0805_2012Metric"
            else:
                footprint = "Resistor_SMD:R_0805_2012Metric"
        
        # Calculate property positions
        ref_x = x - 2.54
        ref_y = y + 2.54
        val_x = x - 2.54
        val_y = y - 2.54
        
        # Generate component instance
        return f'''  (symbol (lib_id "{lib_id}") (at {x:.1f} {y:.1f} 0) (unit 1)
    (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (fields_autoplaced)
    (uuid "{main_uuid}")
    (property "Reference" "{comp.reference}"
      (at {ref_x:.1f} {ref_y:.1f} 0)
      (effects (font (size 1.27 1.27)))
    )
    (property "Value" "{comp.value}"
      (at {val_x:.1f} {val_y:.1f} 0)
      (effects (font (size 1.27 1.27)))
    )
    (property "Footprint" "{footprint}"
      (at {x:.1f} {y:.1f} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Datasheet" "~"
      (at {x:.1f} {y:.1f} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Description" "{comp.description}"
      (at {x:.1f} {y:.1f} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (pin "1" (uuid "{pin1_uuid}"))
    (pin "2" (uuid "{pin2_uuid}"))
    (instances
      (project "generated_schematic"
        (path "/{project_uuid}"
          (reference "{comp.reference}") (unit 1)
        )
      )
    )
  )'''
    
    def generate_basic_lib_table(self) -> str:
        """Generate minimal symbol library table"""
        return '''(sym_lib_table
  (lib (name "Device") (type "KiCad") (uri "${KICAD7_SYMBOL_DIR}/Device.kicad_sym") (options "") (descr ""))
)'''
    
    def validate_component_reference(self, reference: str) -> str:
        """Simple reference validation"""
        if not reference:
            return "R1"
        
        # Basic cleanup
        ref = reference.strip().upper()
        
        # Ensure it has letters and numbers
        import re
        if not re.match(r'^[A-Z]+\d+$', ref):
            # Try to fix common issues
            letters = re.findall(r'[A-Z]+', ref)
            numbers = re.findall(r'\d+', ref)
            
            if letters and numbers:
                ref = letters[0] + numbers[0]
            else:
                ref = "R1"  # Fallback
        
        return ref
    
    def create_test_components(self) -> List[MinimalComponent]:
        """Create test components (1R + 1C)"""
        return [
            MinimalComponent(
                reference="R1",
                value="10K",
                footprint="Resistor_SMD:R_0805_2012Metric",
                description="10k resistor"
            ),
            MinimalComponent(
                reference="C1", 
                value="100nF",
                footprint="Capacitor_SMD:C_0805_2012Metric",
                description="100nF ceramic capacitor"
            )
        ]


def generate_minimal_schematic_for_testing() -> Tuple[str, str]:
    """Generate a minimal test schematic with R1 and C1"""
    generator = MinimalSExpressionGenerator()
    
    # Create test components
    components = generator.create_test_components()
    
    # Generate schematic
    schematic = generator.generate_basic_schematic(
        components,
        title="Minimal Test Schematic",
        company="PCB Agent Minimal",
        revision="1.0"
    )
    
    # Generate library table
    lib_table = generator.generate_basic_lib_table()
    
    return schematic, lib_table


def convert_dict_components_to_minimal(component_dicts: List[Dict[str, Any]]) -> List[MinimalComponent]:
    """Convert dictionary component data to MinimalComponent objects"""
    components = []
    
    for comp_dict in component_dicts:
        component = MinimalComponent(
            reference=str(comp_dict.get('reference', '')),
            value=str(comp_dict.get('value', '')),
            footprint=str(comp_dict.get('footprint', '')),
            description=str(comp_dict.get('description', ''))
        )
        components.append(component)
    
    return components


def convert_bom_objects_to_minimal(bom_objects: List[Any]) -> List[MinimalComponent]:
    """Convert BOM parser objects to MinimalComponent objects"""
    components = []
    
    for obj in bom_objects:
        component = MinimalComponent(
            reference=getattr(obj, 'reference', ''),
            value=getattr(obj, 'value', ''),
            footprint=getattr(obj, 'footprint', ''),
            description=getattr(obj, 'description', '')
        )
        components.append(component)
    
    return components


def generate_downloadable_schematic(components: List[MinimalComponent],
                                  title: str = "Generated Schematic",
                                  company: str = "",
                                  revision: str = "1") -> Dict[str, Any]:
    """Generate schematic and prepare for download"""
    generator = MinimalSExpressionGenerator()
    
    # Validate components
    validated_components = []
    for comp in components:
        validated_ref = generator.validate_component_reference(comp.reference)
        validated_comp = MinimalComponent(
            reference=validated_ref,
            value=comp.value or "Unknown",
            footprint=comp.footprint,
            description=comp.description
        )
        validated_components.append(validated_comp)
    
    # Generate content
    schematic_content = generator.generate_basic_schematic(
        validated_components, title, company, revision
    )
    lib_table_content = generator.generate_basic_lib_table()
    
    # Prepare response
    result = {
        "schematic_content": schematic_content,
        "lib_table_content": lib_table_content,
        "components_processed": len(validated_components),
        "output_filename": f"{title.replace(' ', '_').lower()}.kicad_sch",
        "schematic_size": len(schematic_content),
        "lib_table_size": len(lib_table_content),
        "warnings": []
    }
    
    # Add warnings for any issues
    if len(components) > 10:
        result["warnings"].append("Large number of components may affect layout")
    
    for comp in validated_components:
        if not comp.footprint:
            result["warnings"].append(f"Component {comp.reference} missing footprint")
    
    return result


if __name__ == "__main__":
    # Test the minimal generator
    print("Testing Minimal S-expression Generator...")
    
    try:
        # Generate test schematic
        schematic, lib_table = generate_minimal_schematic_for_testing()
        
        print(f"Generated schematic: {len(schematic)} characters")
        print(f"Generated lib table: {len(lib_table)} characters")
        
        print("\n--- Schematic Header (first 400 chars) ---")
        print(schematic[:400])
        
        print("\n--- Library Table ---")
        print(lib_table)
        
        # Test downloadable format
        test_components = [
            MinimalComponent("R1", "10K", "Resistor_SMD:R_0805_2012Metric", "10k resistor"),
            MinimalComponent("C1", "100nF", "Capacitor_SMD:C_0805_2012Metric", "100nF capacitor")
        ]
        
        download_result = generate_downloadable_schematic(
            test_components,
            "Minimal Download Test",
            "PCB Agent",
            "1.0"
        )
        
        print(f"\n--- Download Result Summary ---")
        print(f"Components processed: {download_result['components_processed']}")
        print(f"Output filename: {download_result['output_filename']}")
        print(f"Schematic size: {download_result['schematic_size']} bytes")
        print(f"Warnings: {download_result['warnings']}")
        
        print("\nMinimal generator test completed successfully!")
        
    except Exception as e:
        print(f"Error testing minimal generator: {e}")
        import traceback
        traceback.print_exc()