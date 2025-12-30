"""
Enhanced BOM service for file processing and component extraction.
Provides working implementation for BOM API endpoints with LLM integration.
"""

import pandas as pd
import json
import uuid
import logging
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
from datetime import datetime

from ..workflows.llm_generation_workflow import LLMGenerationWorkflow, generate_schematic_with_llm
from ..utils.llm_error_handler import handle_llm_error

logger = logging.getLogger(__name__)

class BOMService:
    """Service for BOM file processing and component extraction."""
    
    def __init__(self):
        self.supported_formats = ['.csv', '.xlsx', '.xls', '.json']
    
    def validate_file(self, filename: str, file_size: int) -> Dict[str, Any]:
        """Validate BOM file format and size."""
        result = {
            "is_valid": False,
            "error": None,
            "format": None,
            "size_mb": round(file_size / (1024 * 1024), 2)
        }
        
        if not filename:
            result["error"] = "No filename provided"
            return result
        
        # Check file extension
        file_ext = Path(filename).suffix.lower()
        if file_ext not in self.supported_formats:
            result["error"] = f"Unsupported format {file_ext}. Supported: {self.supported_formats}"
            return result
        
        # Check file size (max 10MB)
        max_size = 10 * 1024 * 1024  # 10MB
        if file_size > max_size:
            result["error"] = f"File too large ({result['size_mb']}MB). Maximum: 10MB"
            return result
        
        if file_size == 0:
            result["error"] = "Empty file"
            return result
        
        result["is_valid"] = True
        result["format"] = file_ext.replace('.', '')
        return result
    
    def parse_bom_file(self, file_path: str, filename: str) -> Dict[str, Any]:
        """Parse BOM file and extract components."""
        try:
            file_ext = Path(filename).suffix.lower()
            
            if file_ext == '.csv':
                components = self._parse_csv(file_path)
            elif file_ext in ['.xlsx', '.xls']:
                components = self._parse_excel(file_path)
            elif file_ext == '.json':
                components = self._parse_json(file_path)
            else:
                raise ValueError(f"Unsupported file format: {file_ext}")
            
            # Generate statistics
            statistics = self._generate_statistics(components)
            
            logger.info(f"Successfully parsed {len(components)} components from {filename}")
            
            return {
                "success": True,
                "components": components,
                "total_components": len(components),
                "statistics": statistics,
                "errors": [],
                "warnings": [],
                "source_file": filename,
                "parsed_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error parsing BOM file {filename}: {e}")
            return {
                "success": False,
                "components": [],
                "total_components": 0,
                "statistics": {},
                "errors": [str(e)],
                "warnings": [],
                "source_file": filename,
                "parsed_at": datetime.now().isoformat()
            }
    
    def _parse_csv(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse CSV BOM file."""
        try:
            # Try different encodings
            encodings = ['utf-8', 'latin1', 'cp1252']
            df = None
            
            for encoding in encodings:
                try:
                    df = pd.read_csv(file_path, encoding=encoding)
                    break
                except UnicodeDecodeError:
                    continue
            
            if df is None:
                raise ValueError("Could not read CSV file with any supported encoding")
            
            return self._dataframe_to_components(df)
            
        except Exception as e:
            logger.error(f"CSV parsing error: {e}")
            raise
    
    def _parse_excel(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse Excel BOM file."""
        try:
            # Try to read the first sheet
            df = pd.read_excel(file_path, sheet_name=0)
            return self._dataframe_to_components(df)
            
        except Exception as e:
            logger.error(f"Excel parsing error: {e}")
            raise
    
    def _parse_json(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse JSON BOM file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if isinstance(data, dict) and 'components' in data:
                components = data['components']
            elif isinstance(data, list):
                components = data
            else:
                raise ValueError("JSON must contain a 'components' array or be an array itself")
            
            # Normalize component data
            normalized_components = []
            for comp in components:
                normalized_comp = self._normalize_component(comp)
                normalized_components.append(normalized_comp)
            
            return normalized_components
            
        except Exception as e:
            logger.error(f"JSON parsing error: {e}")
            raise
    
    def _dataframe_to_components(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Convert pandas DataFrame to component list."""
        components = []
        
        # Column mapping for common BOM formats
        column_mapping = {
            # Reference
            'ref': 'reference',
            'reference': 'reference',
            'designator': 'reference',
            'refdes': 'reference',
            'component': 'reference',
            # Value
            'val': 'value',
            'value': 'value',
            'part': 'value',
            'part_value': 'value',
            # Footprint
            'footprint': 'footprint',
            'package': 'footprint',
            'case': 'footprint',
            'form_factor': 'footprint',
            # Quantity
            'qty': 'quantity',
            'quantity': 'quantity',
            'count': 'quantity',
            'amount': 'quantity',
            # Manufacturer
            'manufacturer': 'manufacturer',
            'mfr': 'manufacturer',
            'mfg': 'manufacturer',
            'supplier': 'manufacturer',
            # Part Number
            'part_number': 'part_number',
            'partnumber': 'part_number',
            'mpn': 'part_number',
            'mfr_part_number': 'part_number',
            # Description
            'description': 'description',
            'desc': 'description',
            'comment': 'description',
            'notes': 'description',
            # Datasheet
            'datasheet': 'datasheet',
            'datasheet_url': 'datasheet',
            'spec_sheet': 'datasheet'
        }
        
        # Normalize column names (lowercase, strip spaces)
        df.columns = df.columns.str.lower().str.strip().str.replace(' ', '_')
        
        for index, row in df.iterrows():
            try:
                component = self._create_default_component()
                
                # Map DataFrame columns to component fields
                for col in df.columns:
                    if col in column_mapping:
                        field = column_mapping[col]
                        value = row[col]
                        if pd.notna(value) and str(value).strip():
                            component[field] = str(value).strip()
                
                # Generate reference if missing
                if not component["reference"]:
                    component["reference"] = f"U{index + 1}"
                
                # Ensure value is not empty
                if not component["value"]:
                    component["value"] = "Unknown"
                
                # Set default footprint if missing
                if not component["footprint"]:
                    component["footprint"] = "Generic"
                
                # Convert quantity to integer
                try:
                    qty_str = str(component["quantity"]).replace(',', '')
                    component["quantity"] = int(float(qty_str))
                except:
                    component["quantity"] = 1
                
                # Detect component type from reference
                component["component_type"] = self._detect_component_type(component["reference"])
                
                components.append(component)
                
            except Exception as e:
                logger.warning(f"Error processing row {index}: {e}")
                continue
        
        return components
    
    def _normalize_component(self, comp_data: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize component data to standard format."""
        component = self._create_default_component()
        
        # Map input data to standard fields
        field_mapping = {
            'ref': 'reference',
            'reference': 'reference',
            'designator': 'reference',
            'val': 'value',
            'value': 'value',
            'part': 'value',
            'footprint': 'footprint',
            'package': 'footprint',
            'qty': 'quantity',
            'quantity': 'quantity',
            'count': 'quantity',
            'manufacturer': 'manufacturer',
            'mfr': 'manufacturer',
            'part_number': 'part_number',
            'partnumber': 'part_number',
            'mpn': 'part_number',
            'description': 'description',
            'desc': 'description',
            'datasheet': 'datasheet'
        }
        
        for key, value in comp_data.items():
            key_lower = key.lower().strip()
            if key_lower in field_mapping:
                field = field_mapping[key_lower]
                if value is not None and str(value).strip():
                    component[field] = str(value).strip()
        
        # Detect component type
        component["component_type"] = self._detect_component_type(component["reference"])
        
        return component
    
    def _create_default_component(self) -> Dict[str, Any]:
        """Create a component with default values."""
        return {
            "reference": "",
            "value": "",
            "footprint": "",
            "quantity": 1,
            "manufacturer": "",
            "part_number": "",
            "description": "",
            "datasheet": "",
            "component_type": "generic"
        }
    
    def _detect_component_type(self, reference: str) -> str:
        """Detect component type from reference designator."""
        if not reference:
            return "generic"
        
        ref_upper = reference.upper().strip()
        
        # Common component type prefixes
        type_mapping = {
            'R': 'resistor',
            'C': 'capacitor',
            'L': 'inductor',
            'D': 'diode',
            'Q': 'transistor',
            'U': 'ic',
            'IC': 'ic',
            'J': 'connector',
            'P': 'connector',
            'SW': 'switch',
            'S': 'switch',
            'F': 'fuse',
            'T': 'transformer',
            'K': 'relay',
            'Y': 'crystal',
            'X': 'crystal',
            'BT': 'battery',
            'B': 'battery',
            'LED': 'led',
            'TP': 'test_point'
        }
        
        # Check for exact matches first
        if ref_upper in type_mapping:
            return type_mapping[ref_upper]
        
        # Check for prefix matches
        for prefix, comp_type in type_mapping.items():
            if ref_upper.startswith(prefix):
                return comp_type
        
        return "generic"
    
    def _generate_statistics(self, components: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate statistics for BOM components."""
        if not components:
            return {
                "total_quantity": 0,
                "component_types": {},
                "manufacturers": [],
                "unique_manufacturers": 0,
                "components_with_datasheet": 0,
                "components_with_part_number": 0
            }
        
        total_quantity = sum(comp.get("quantity", 1) for comp in components)
        component_types = {}
        manufacturers = set()
        components_with_datasheet = 0
        components_with_part_number = 0
        
        for comp in components:
            # Count component types
            comp_type = comp.get("component_type", "generic")
            component_types[comp_type] = component_types.get(comp_type, 0) + 1
            
            # Track manufacturers
            mfr = comp.get("manufacturer", "").strip()
            if mfr:
                manufacturers.add(mfr)
            
            # Count components with datasheet
            if comp.get("datasheet", "").strip():
                components_with_datasheet += 1
            
            # Count components with part number
            if comp.get("part_number", "").strip():
                components_with_part_number += 1
        
        return {
            "total_quantity": total_quantity,
            "component_types": component_types,
            "manufacturers": list(manufacturers),
            "unique_manufacturers": len(manufacturers),
            "components_with_datasheet": components_with_datasheet,
            "components_with_part_number": components_with_part_number
        }
    
    def generate_schematic(self, components: List[Dict[str, Any]], 
                          title: str = "Generated Schematic",
                          company: str = "PCB Agent",
                          revision: str = "1.0",
                          use_llm: bool = False,
                          generation_options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Generate KiCad S-expression schematic from components."""
        logger.info(f"🚀 Starting schematic generation for {len(components)} components")
        logger.info(f"📊 Project: '{title}' by '{company}' (rev {revision})")
        logger.info(f"🤖 AI Generation: {'Enabled' if use_llm else 'Disabled'}")
        
        try:
            # Choose generation method based on use_llm flag
            if use_llm:
                return self._generate_with_llm(components, title, company, revision, generation_options)
            else:
                return self._generate_traditional(components, title, company, revision)
                
        except Exception as e:
            error_details = handle_llm_error(
                e,
                context={
                    'method': 'generate_schematic',
                    'use_llm': use_llm,
                    'components_count': len(components)
                }
            )
            
            logger.error(f"💥 Schematic generation failed: {error_details.user_friendly_message}")
            return {
                "success": False,
                "schematic_content": "",
                "lib_table_content": "",
                "components_processed": 0,
                "schematic_size": 0,
                "lib_table_size": 0,
                "warnings": [error_details.user_friendly_message],
                "error_details": error_details.__dict__,
                "generated_at": datetime.now().isoformat()
            }
    
    def _generate_with_llm(self, components: List[Dict[str, Any]], 
                          title: str, company: str, revision: str,
                          generation_options: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Generate schematic using LLM workflow."""
        logger.info("🤖 Starting AI-powered S-expression generation...")
        
        # Initialize LLM workflow
        try:
            workflow = LLMGenerationWorkflow()
            
            # Check if LLM is available
            if not workflow.is_available():
                logger.warning("⚠️ LLM service not available, falling back to traditional generation")
                return self._generate_traditional(components, title, company, revision)
            
            # Prepare project information
            project_info = {
                'title': title,
                'company': company,
                'revision': revision
            }
            
            # Generate with LLM
            logger.info(f"🔧 AI Parameters: model={workflow.model_name}, timeout={workflow.timeout}s")
            success, schematic_content, metadata = workflow.generate_schematic(
                components, project_info, generation_options
            )
            
            if success:
                logger.info("🎉 AI S-expression generation successful!")
                lib_table_content = self._create_lib_table()
                
                return {
                    "success": True,
                    "schematic_content": schematic_content,
                    "lib_table_content": lib_table_content,
                    "components_processed": len(components),
                    "schematic_size": len(schematic_content),
                    "lib_table_size": len(lib_table_content),
                    "warnings": [],
                    "generation_method": "llm_assisted",
                    "llm_metadata": metadata,
                    "generated_at": datetime.now().isoformat()
                }
            else:
                # LLM generation failed, try fallback
                logger.warning(f"⚠️ AI generation failed: {schematic_content}")
                logger.info("🔄 Attempting fallback to traditional generation...")
                
                fallback_result = self._generate_traditional(components, title, company, revision)
                fallback_result["warnings"].append(f"AI generation failed: {schematic_content}")
                fallback_result["generation_method"] = "traditional_fallback"
                fallback_result["llm_error"] = metadata
                
                return fallback_result
                
        except Exception as e:
            error_details = handle_llm_error(
                e,
                context={'stage': 'llm_workflow_initialization', 'components_count': len(components)}
            )
            
            logger.error(f"❌ AI workflow initialization failed: {error_details.user_friendly_message}")
            logger.info("🔄 Falling back to traditional generation...")
            
            # Fallback to traditional generation
            fallback_result = self._generate_traditional(components, title, company, revision)
            fallback_result["warnings"].append(f"AI generation unavailable: {error_details.user_friendly_message}")
            fallback_result["generation_method"] = "traditional_fallback"
            fallback_result["llm_error"] = error_details.__dict__
            
            return fallback_result
    
    def _generate_traditional(self, components: List[Dict[str, Any]], 
                             title: str, company: str, revision: str) -> Dict[str, Any]:
        """Generate schematic using traditional S-expression method."""
        logger.info("📝 Using traditional S-expression generation...")
        
        try:
            schematic_content = self._create_sexpression(components, title, company, revision)
            lib_table_content = self._create_lib_table()
            
            logger.info(f"✅ Traditional generation successful ({len(schematic_content)} chars)")
            
            return {
                "success": True,
                "schematic_content": schematic_content,
                "lib_table_content": lib_table_content,
                "components_processed": len(components),
                "schematic_size": len(schematic_content),
                "lib_table_size": len(lib_table_content),
                "warnings": [],
                "generation_method": "traditional",
                "generated_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"❌ Traditional generation failed: {e}")
            raise e
    
    def _create_sexpression(self, components: List[Dict[str, Any]], 
                           title: str, company: str, revision: str) -> str:
        """Create KiCad S-expression schematic."""
        job_id = str(uuid.uuid4())
        
        # Generate component symbols
        component_symbols = []
        for i, comp in enumerate(components):
            x_pos = (i % 6) * 25.4  # 6 components per row, 1 inch spacing
            y_pos = (i // 6) * 25.4  # New row every 6 components
            
            symbol = f'''  (symbol (lib_id "Device:{comp['component_type'].title()}") (at {x_pos:.2f} {y_pos:.2f} 0) (unit 1)
    (in_bom yes) (on_board yes) (dnp no)
    (uuid "{uuid.uuid4()}")
    (property "Reference" "{comp['reference']}" (at {x_pos:.2f} {y_pos - 2.54:.2f} 0)
      (effects (font (size 1.27 1.27)))
    )
    (property "Value" "{comp['value']}" (at {x_pos:.2f} {y_pos + 2.54:.2f} 0)
      (effects (font (size 1.27 1.27)))
    )
    (property "Footprint" "{comp['footprint']}" (at {x_pos:.2f} {y_pos + 5.08:.2f} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
    (property "Datasheet" "{comp.get('datasheet', '')}" (at {x_pos:.2f} {y_pos + 7.62:.2f} 0)
      (effects (font (size 1.27 1.27)) hide)
    )
  )'''
            component_symbols.append(symbol)
        
        schematic = f'''(kicad_sch (version 20230121) (generator "PCB Agent BOM Service")

  (uuid "{job_id}")

  (paper "A4")

  (title_block
    (title "{title}")
    (date "{datetime.now().strftime('%Y-%m-%d')}")
    (rev "{revision}")
    (company "{company}")
    (comment 1 "Generated from BOM file")
    (comment 2 "Components: {len(components)}")
    (comment 3 "Generated by PCB Agent BOM Service")
  )

  (lib_symbols
    (symbol "Device:Generic" (pin_numbers hide) (pin_names (offset 0))
      (in_bom yes) (on_board yes)
      (property "Reference" "U" (at 0 2.54 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Value" "Generic" (at 0 0 0)
        (effects (font (size 1.27 1.27)))
      )
      (property "Footprint" "" (at 0 -2.54 0)
        (effects (font (size 1.27 1.27)) hide)
      )
      (symbol "Generic_0_1"
        (rectangle (start -2.54 -2.54) (end 2.54 2.54)
          (stroke (width 0.254) (type default))
          (fill (type none))
        )
      )
      (symbol "Generic_1_1"
        (pin passive line (at -5.08 0 0) (length 2.54)
          (name "1" (effects (font (size 1.27 1.27))))
          (number "1" (effects (font (size 1.27 1.27))))
        )
        (pin passive line (at 5.08 0 180) (length 2.54)
          (name "2" (effects (font (size 1.27 1.27))))
          (number "2" (effects (font (size 1.27 1.27))))
        )
      )
    )
  )

{chr(10).join(component_symbols)}

)'''
        
        return schematic
    
    def _create_lib_table(self) -> str:
        """Create KiCad symbol library table."""
        return '''(sym_lib_table
  (version 7)
  (lib (name "Device")(type "KiCad")(uri "${KICAD7_SYMBOL_DIR}/Device.kicad_sym")(options "")(descr "A KiCad symbol library"))
)'''

# Global service instance
bom_service = BOMService()