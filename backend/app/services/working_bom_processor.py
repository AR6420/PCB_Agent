"""
Working BOM Processor Service
Handles BOM file parsing, component processing, and S-expression generation.
Provides a unified interface for BOM to schematic conversion.
"""

import logging
import tempfile
import os
import json
import csv
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional, Union
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)

class WorkingBOMProcessor:
    """Unified BOM processor for file parsing and schematic generation."""
    
    def __init__(self):
        self.supported_formats = ['.csv', '.xlsx', '.xls', '.json']
        self.component_counter = 0
        
    def process_bom_file(self, file_path: str, 
                        title: str = "Generated Schematic",
                        company: str = "PCB Agent",
                        revision: str = "1.0") -> Dict[str, Any]:
        """
        Process BOM file and generate S-expression schematic.
        
        Args:
            file_path: Path to BOM file
            title: Schematic title
            company: Company name
            revision: Revision number
            
        Returns:
            Dictionary with processing results
        """
        try:
            logger.info(f"Processing BOM file: {file_path}")
            
            # Validate file exists
            if not os.path.exists(file_path):
                raise FileNotFoundError(f"BOM file not found: {file_path}")
            
            # Check file format
            file_ext = Path(file_path).suffix.lower()
            if file_ext not in self.supported_formats:
                raise ValueError(f"Unsupported file format: {file_ext}. Supported: {self.supported_formats}")
            
            # Parse components from file
            components = self._parse_file(file_path, file_ext)
            logger.info(f"Parsed {len(components)} components from BOM")
            
            if not components:
                raise ValueError("No components found in BOM file")
            
            # Generate S-expression
            result = self._generate_schematic(components, title, company, revision)
            
            # Add processing metadata
            result.update({
                'source_file': file_path,
                'file_format': file_ext,
                'processor': 'working_bom_processor',
                'processed_at': datetime.now().isoformat()
            })
            
            logger.info(f"BOM processing completed successfully: {result['components_processed']} components")
            return result
            
        except Exception as e:
            logger.error(f"BOM processing failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'schematic_content': '',
                'lib_table_content': '',
                'components_processed': 0,
                'schematic_size': 0,
                'lib_table_size': 0,
                'warnings': [f'Processing failed: {str(e)}'],
                'message': f'BOM processing failed: {str(e)}'
            }
    
    def process_components_data(self, components_data: List[Dict[str, Any]], 
                               title: str = "Generated Schematic",
                               company: str = "PCB Agent", 
                               revision: str = "1.0") -> Dict[str, Any]:
        """
        Process component data directly (no file parsing).
        
        Args:
            components_data: List of component dictionaries
            title: Schematic title
            company: Company name
            revision: Revision number
            
        Returns:
            Dictionary with processing results
        """
        try:
            logger.info(f"Processing {len(components_data)} components directly")
            
            if not components_data:
                raise ValueError("No components provided")
            
            # Validate and clean component data
            components = self._validate_components(components_data)
            
            # Generate S-expression
            result = self._generate_schematic(components, title, company, revision)
            
            # Add processing metadata
            result.update({
                'source_file': 'direct_input',
                'file_format': 'json',
                'processor': 'working_bom_processor',
                'processed_at': datetime.now().isoformat()
            })
            
            logger.info(f"Component processing completed successfully: {result['components_processed']} components")
            return result
            
        except Exception as e:
            logger.error(f"Component processing failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'schematic_content': '',
                'lib_table_content': '', 
                'components_processed': 0,
                'schematic_size': 0,
                'lib_table_size': 0,
                'warnings': [f'Processing failed: {str(e)}'],
                'message': f'Component processing failed: {str(e)}'
            }
    
    def _parse_file(self, file_path: str, file_ext: str) -> List[Dict[str, Any]]:
        """Parse BOM file based on extension."""
        if file_ext == '.json':
            return self._parse_json_file(file_path)
        elif file_ext == '.csv':
            return self._parse_csv_file(file_path)
        elif file_ext in ['.xlsx', '.xls']:
            return self._parse_excel_file(file_path)
        else:
            raise ValueError(f"Unsupported file format: {file_ext}")
    
    def _parse_json_file(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse JSON BOM file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            if isinstance(data, list):
                return data
            elif isinstance(data, dict):
                if 'components' in data:
                    return data['components']
                elif 'parts' in data:
                    return data['parts']
                else:
                    # Try to convert single component object
                    return [data]
            else:
                raise ValueError("JSON file must contain component array or object")
                
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON file: {e}")
        except Exception as e:
            raise ValueError(f"Failed to parse JSON file: {e}")
    
    def _parse_csv_file(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse CSV BOM file."""
        try:
            components = []
            
            with open(file_path, 'r', newline='', encoding='utf-8') as csvfile:
                # Try to detect delimiter
                sample = csvfile.read(1024)
                csvfile.seek(0)
                sniffer = csv.Sniffer()
                try:
                    delimiter = sniffer.sniff(sample).delimiter
                except:
                    delimiter = ','  # Default fallback
                
                reader = csv.DictReader(csvfile, delimiter=delimiter)
                
                for row_num, row in enumerate(reader, 1):
                    # Clean and normalize field names
                    clean_row = {k.strip().lower().replace(' ', '_'): v.strip() if v else '' 
                               for k, v in row.items()}
                    
                    # Map common field variations to standard names
                    component = self._map_csv_fields(clean_row, row_num)
                    
                    if component.get('reference'):  # Only add if has reference
                        components.append(component)
            
            return components
            
        except Exception as e:
            raise ValueError(f"Failed to parse CSV file: {e}")
    
    def _parse_excel_file(self, file_path: str) -> List[Dict[str, Any]]:
        """Parse Excel BOM file."""
        try:
            import pandas as pd
            
            # Read Excel file
            df = pd.read_excel(file_path, engine='openpyxl')
            
            components = []
            for index, row in df.iterrows():
                # Convert row to dictionary and clean
                row_dict = {str(k).strip().lower().replace(' ', '_'): 
                           str(v).strip() if pd.notna(v) else '' 
                           for k, v in row.items()}
                
                # Map fields to standard names
                component = self._map_csv_fields(row_dict, index + 1)
                
                if component.get('reference'):  # Only add if has reference
                    components.append(component)
            
            return components
            
        except ImportError:
            raise ValueError("pandas and openpyxl required for Excel file parsing. Install with: pip install pandas openpyxl")
        except Exception as e:
            raise ValueError(f"Failed to parse Excel file: {e}")
    
    def _map_csv_fields(self, row: Dict[str, str], row_num: int) -> Dict[str, Any]:
        """Map CSV row fields to standard component format."""
        component = {}
        
        # Map common field name variations
        field_mappings = {
            'reference': ['reference', 'ref', 'designator', 'component', 'part_ref', 'item'],
            'value': ['value', 'val', 'component_value', 'part_value', 'rating'],
            'footprint': ['footprint', 'package', 'fp', 'pcb_footprint', 'land_pattern'],
            'description': ['description', 'desc', 'comment', 'notes', 'part_description'],
            'manufacturer': ['manufacturer', 'mfr', 'mfg', 'vendor', 'supplier'],
            'part_number': ['part_number', 'part', 'mpn', 'partnumber', 'manufacturer_part_number'],
            'datasheet': ['datasheet', 'ds', 'data_sheet', 'spec_sheet'],
            'quantity': ['quantity', 'qty', 'count', 'qnt']
        }
        
        # Apply mappings
        for std_field, variations in field_mappings.items():
            for variation in variations:
                if variation in row and row[variation]:
                    if std_field == 'quantity':
                        try:
                            component[std_field] = int(float(row[variation]))
                        except (ValueError, TypeError):
                            component[std_field] = 1
                    else:
                        component[std_field] = row[variation]
                    break
        
        # Set defaults
        if not component.get('reference'):
            component['reference'] = f'U{row_num}'
        if not component.get('value'):
            component['value'] = 'Unknown'
        if not component.get('quantity'):
            component['quantity'] = 1
        
        # Add component type detection
        component['component_type'] = self._detect_component_type(component)
        
        return component
    
    def _detect_component_type(self, component: Dict[str, Any]) -> str:
        """Detect component type from reference, value, and description."""
        ref = component.get('reference', '').upper()
        value = component.get('value', '').lower()
        desc = component.get('description', '').lower()
        
        # Detect by reference prefix
        if ref.startswith('R'):
            return 'resistor'
        elif ref.startswith('C'):
            return 'capacitor'
        elif ref.startswith('L'):
            return 'inductor'
        elif ref.startswith('D'):
            if 'led' in desc or 'led' in value:
                return 'led'
            else:
                return 'diode'
        elif ref.startswith('Q'):
            return 'transistor'
        elif ref.startswith('U') or ref.startswith('IC'):
            return 'ic'
        elif ref.startswith('J') or ref.startswith('P') or ref.startswith('CON'):
            return 'connector'
        elif ref.startswith('SW') or ref.startswith('S'):
            return 'switch'
        elif ref.startswith('BT') or ref.startswith('BAT'):
            return 'battery'
        elif ref.startswith('Y') or ref.startswith('X'):
            return 'crystal'
        elif ref.startswith('F'):
            return 'fuse'
        elif ref.startswith('T'):
            return 'transformer'
        elif ref.startswith('K'):
            return 'relay'
        
        # Detect by value/description keywords
        if any(word in value for word in ['ohm', 'kohm', 'mohm']):
            return 'resistor'
        elif any(word in value for word in ['pf', 'nf', 'uf', 'mf']):
            return 'capacitor'
        elif any(word in desc for word in ['resistor', 'resistance']):
            return 'resistor'
        elif any(word in desc for word in ['capacitor', 'cap']):
            return 'capacitor'
        elif any(word in desc for word in ['inductor', 'coil']):
            return 'inductor'
        elif any(word in desc for word in ['diode', 'rectifier']):
            return 'diode'
        elif any(word in desc for word in ['led', 'light']):
            return 'led'
        elif any(word in desc for word in ['transistor', 'mosfet', 'bjt']):
            return 'transistor'
        elif any(word in desc for word in ['microcontroller', 'processor', 'mcu']):
            return 'microcontroller'
        elif any(word in desc for word in ['connector', 'header', 'socket']):
            return 'connector'
        elif any(word in desc for word in ['switch', 'button']):
            return 'switch'
        elif any(word in desc for word in ['battery', 'cell']):
            return 'battery'
        elif any(word in desc for word in ['crystal', 'oscillator']):
            return 'crystal'
        
        return 'generic'
    
    def _validate_components(self, components_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Validate and clean component data."""
        validated = []
        
        for i, comp in enumerate(components_data):
            if not isinstance(comp, dict):
                logger.warning(f"Component {i} is not a dictionary, skipping")
                continue
            
            # Ensure required fields
            validated_comp = {
                'reference': comp.get('reference', f'U{i+1}'),
                'value': comp.get('value', 'Unknown'),
                'footprint': comp.get('footprint', ''),
                'description': comp.get('description', ''),
                'manufacturer': comp.get('manufacturer', ''),
                'part_number': comp.get('part_number', ''),
                'datasheet': comp.get('datasheet', ''),
                'quantity': comp.get('quantity', 1),
                'component_type': comp.get('component_type', 'generic')
            }
            
            # Auto-detect component type if not provided
            if validated_comp['component_type'] == 'generic':
                validated_comp['component_type'] = self._detect_component_type(validated_comp)
            
            validated.append(validated_comp)
        
        return validated
    
    def _generate_schematic(self, components: List[Dict[str, Any]], 
                           title: str, company: str, revision: str) -> Dict[str, Any]:
        """Generate S-expression schematic from components."""
        try:
            # Try to use the emergency generator first (it's more reliable)
            try:
                from app.services.emergency_sexp_generator import generate_emergency_schematic
                
                result = generate_emergency_schematic(
                    components=components,
                    title=title,
                    company=company,
                    revision=revision
                )
                
                logger.info("Generated schematic using emergency S-expression generator")
                return result
                
            except ImportError as ie2:
                logger.warning(f"Emergency S-expression generator not available: {ie2}")
                
            # Try to use the advanced S-expression generator as fallback
            try:
                from app.services.sexpression_generator import generate_kicad_schematic, SchematicSettings
                
                # Configure schematic settings
                settings = SchematicSettings(
                    title=title,
                    company=company,
                    revision=revision,
                    date=datetime.now().strftime("%Y-%m-%d"),
                    paper_size="A4"
                )
                
                # Generate schematic
                schematic_content, lib_table_content, warnings = generate_kicad_schematic(
                    components, settings
                )
                
                logger.info("Generated schematic using advanced S-expression generator")
                
                return {
                    'success': True,
                    'schematic_content': schematic_content,
                    'lib_table_content': lib_table_content,
                    'warnings': warnings,
                    'components_processed': len(components),
                    'schematic_size': len(schematic_content),
                    'lib_table_size': len(lib_table_content),
                    'generator': 'advanced_sexp',
                    'message': f'Successfully generated schematic with {len(components)} components'
                }
                
            except ImportError as ie:
                logger.error(f"Advanced S-expression generator not available: {ie}")
                raise ImportError("No S-expression generator available")
                
        except Exception as e:
            logger.error(f"S-expression generation failed: {e}")
            return {
                'success': False,
                'error': str(e),
                'schematic_content': '',
                'lib_table_content': '',
                'components_processed': len(components),
                'schematic_size': 0,
                'lib_table_size': 0,
                'warnings': [f'Generation failed: {str(e)}'],
                'message': f'S-expression generation failed: {str(e)}'
            }
    
    def get_supported_formats(self) -> List[str]:
        """Get list of supported file formats."""
        return self.supported_formats.copy()
    
    def validate_file(self, file_path: str) -> Tuple[bool, str]:
        """Validate if file can be processed."""
        try:
            if not os.path.exists(file_path):
                return False, "File does not exist"
            
            file_ext = Path(file_path).suffix.lower()
            if file_ext not in self.supported_formats:
                return False, f"Unsupported format: {file_ext}"
            
            # Check file size (limit to 10MB)
            file_size = os.path.getsize(file_path)
            if file_size > 10 * 1024 * 1024:
                return False, "File too large (max 10MB)"
            
            # Try to read first few lines/bytes to check format
            if file_ext == '.json':
                with open(file_path, 'r', encoding='utf-8') as f:
                    try:
                        json.load(f)
                    except json.JSONDecodeError:
                        return False, "Invalid JSON format"
            
            return True, "File is valid"
            
        except Exception as e:
            return False, f"Validation failed: {e}"


# Utility functions for external use
def process_bom_file(file_path: str, 
                    title: str = "Generated Schematic",
                    company: str = "PCB Agent", 
                    revision: str = "1.0") -> Dict[str, Any]:
    """
    Convenience function to process BOM file.
    
    Args:
        file_path: Path to BOM file
        title: Schematic title
        company: Company name
        revision: Revision number
        
    Returns:
        Dictionary with processing results
    """
    processor = WorkingBOMProcessor()
    return processor.process_bom_file(file_path, title, company, revision)


def process_components(components_data: List[Dict[str, Any]], 
                      title: str = "Generated Schematic",
                      company: str = "PCB Agent",
                      revision: str = "1.0") -> Dict[str, Any]:
    """
    Convenience function to process component data.
    
    Args:
        components_data: List of component dictionaries
        title: Schematic title
        company: Company name
        revision: Revision number
        
    Returns:
        Dictionary with processing results
    """
    processor = WorkingBOMProcessor()
    return processor.process_components_data(components_data, title, company, revision)


# Example usage
if __name__ == "__main__":
    # Test with sample data
    sample_components = [
        {
            'reference': 'R1',
            'value': '10K',
            'footprint': 'Resistor_SMD:R_0805_2012Metric',
            'description': '10k resistor'
        },
        {
            'reference': 'C1', 
            'value': '100nF',
            'footprint': 'Capacitor_SMD:C_0805_2012Metric',
            'description': '100nF ceramic capacitor'
        },
        {
            'reference': 'D1',
            'value': 'Red LED',
            'footprint': 'LED_SMD:LED_0805_2012Metric',
            'description': 'Red LED indicator'
        }
    ]
    
    # Test component processing
    result = process_components(sample_components, "Test Circuit", "Test Company", "1.0")
    
    print("BOM Processor Test Results:")
    print(f"Success: {result['success']}")
    print(f"Components Processed: {result['components_processed']}")
    print(f"Schematic Size: {result['schematic_size']} characters")
    print(f"Generator Used: {result.get('generator', 'unknown')}")
    
    if result['warnings']:
        print("Warnings:")
        for warning in result['warnings']:
            print(f"  - {warning}")
    
    if result['success']:
        print("\n✅ BOM processor working correctly!")
    else:
        print(f"\n❌ BOM processor failed: {result.get('error', 'Unknown error')}")