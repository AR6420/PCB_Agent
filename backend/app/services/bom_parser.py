"""
Comprehensive BOM parser supporting multiple file formats.
Handles CSV, Excel (.xlsx, .xls), and JSON formats with flexible column mapping.
"""

import pandas as pd
import json
import re
from typing import Dict, List, Optional, Union, Any
from pathlib import Path
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class BOMFormat(Enum):
    CSV = "csv"
    EXCEL = "excel"
    JSON = "json"


@dataclass
class BOMComponent:
    """Represents a single component from BOM data."""
    reference: str
    value: str
    footprint: str
    quantity: int = 1
    manufacturer: str = ""
    part_number: str = ""
    description: str = ""
    datasheet: str = ""
    cost: float = 0.0
    supplier: str = ""
    # Enhanced fields from component library
    component_type: str = ""
    symbol_lib_id: str = ""
    pin_count: int = 2
    mounting_type: str = ""
    confidence: float = 1.0
    
    def __post_init__(self):
        """Clean and validate component data."""
        self.reference = str(self.reference).strip()
        self.value = str(self.value).strip()
        self.footprint = str(self.footprint).strip()
        self.manufacturer = str(self.manufacturer).strip()
        self.part_number = str(self.part_number).strip()
        self.description = str(self.description).strip()
        self.datasheet = str(self.datasheet).strip()
        self.supplier = str(self.supplier).strip()
        self.component_type = str(self.component_type).strip()
        self.symbol_lib_id = str(self.symbol_lib_id).strip()
        self.mounting_type = str(self.mounting_type).strip()
        
        # Ensure quantity is positive integer
        try:
            self.quantity = max(1, int(self.quantity))
        except (ValueError, TypeError):
            self.quantity = 1
        
        # Ensure cost is non-negative float
        try:
            self.cost = max(0.0, float(self.cost))
        except (ValueError, TypeError):
            self.cost = 0.0
        
        # Ensure pin count is positive integer
        try:
            self.pin_count = max(1, int(self.pin_count))
        except (ValueError, TypeError):
            self.pin_count = 2
        
        # Ensure confidence is between 0 and 1
        try:
            self.confidence = max(0.0, min(1.0, float(self.confidence)))
        except (ValueError, TypeError):
            self.confidence = 1.0


class BOMParser:
    """Main BOM parser class supporting multiple formats."""
    
    # Column name mappings for flexible parsing
    COLUMN_MAPPINGS = {
        'reference': ['reference', 'ref', 'refdes', 'designator', 'component', 'part_ref'],
        'value': ['value', 'val', 'component_value', 'part_value'],
        'footprint': ['footprint', 'package', 'pkg', 'package_type', 'footprint_name'],
        'quantity': ['quantity', 'qty', 'count', 'amount', 'num'],
        'manufacturer': ['manufacturer', 'mfg', 'mfr', 'vendor', 'supplier'],
        'part_number': ['part_number', 'mpn', 'manufacturer_part_number', 'part_no', 'p_n'],
        'description': ['description', 'desc', 'component_description', 'notes'],
        'datasheet': ['datasheet', 'datasheet_url', 'spec_sheet', 'data_sheet']
    }
    
    def __init__(self):
        self.components: List[BOMComponent] = []
        self.errors: List[str] = []
        self.warnings: List[str] = []
    
    def detect_format(self, file_path: Union[str, Path]) -> BOMFormat:
        """Detect file format based on extension."""
        file_path = Path(file_path)
        extension = file_path.suffix.lower()
        
        if extension == '.csv':
            return BOMFormat.CSV
        elif extension in ['.xlsx', '.xls']:
            return BOMFormat.EXCEL
        elif extension == '.json':
            return BOMFormat.JSON
        else:
            raise ValueError(f"Unsupported file format: {extension}")
    
    def parse_file(self, file_path: Union[str, Path]) -> List[BOMComponent]:
        """Parse BOM file and return list of components."""
        self.components = []
        self.errors = []
        self.warnings = []
        
        try:
            file_format = self.detect_format(file_path)
            
            if file_format == BOMFormat.CSV:
                return self._parse_csv(file_path)
            elif file_format == BOMFormat.EXCEL:
                return self._parse_excel(file_path)
            elif file_format == BOMFormat.JSON:
                return self._parse_json(file_path)
            else:
                raise ValueError(f"Unsupported format: {file_format}")
                
        except Exception as e:
            self.errors.append(f"Failed to parse file: {str(e)}")
            logger.error(f"BOM parsing error: {e}")
            return []
    
    def _parse_csv(self, file_path: Union[str, Path]) -> List[BOMComponent]:
        """Parse CSV file."""
        try:
            # Try different encodings and separators
            encodings = ['utf-8', 'utf-8-sig', 'latin1', 'cp1252']
            separators = [',', ';', '\t']
            
            df = None
            for encoding in encodings:
                for sep in separators:
                    try:
                        df = pd.read_csv(file_path, encoding=encoding, sep=sep)
                        if len(df.columns) > 1:  # Valid separation found
                            break
                    except:
                        continue
                if df is not None and len(df.columns) > 1:
                    break
            
            if df is None or len(df.columns) <= 1:
                raise ValueError("Could not parse CSV file with any encoding/separator combination")
            
            return self._parse_dataframe(df)
            
        except Exception as e:
            self.errors.append(f"CSV parsing error: {str(e)}")
            return []
    
    def _parse_excel(self, file_path: Union[str, Path]) -> List[BOMComponent]:
        """Parse Excel file."""
        try:
            # Try to read the first sheet
            df = pd.read_excel(file_path, sheet_name=0)
            return self._parse_dataframe(df)
            
        except Exception as e:
            self.errors.append(f"Excel parsing error: {str(e)}")
            return []
    
    def _parse_json(self, file_path: Union[str, Path]) -> List[BOMComponent]:
        """Parse JSON file."""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Handle different JSON structures
            if isinstance(data, list):
                # Array of components
                components_data = data
            elif isinstance(data, dict):
                # Object with components array
                if 'components' in data:
                    components_data = data['components']
                elif 'bom' in data:
                    components_data = data['bom']
                elif 'parts' in data:
                    components_data = data['parts']
                else:
                    # Assume the dict itself contains component data
                    components_data = [data]
            else:
                raise ValueError("Invalid JSON structure")
            
            return self._parse_json_components(components_data)
            
        except Exception as e:
            self.errors.append(f"JSON parsing error: {str(e)}")
            return []
    
    def _parse_dataframe(self, df: pd.DataFrame) -> List[BOMComponent]:
        """Parse pandas DataFrame into BOM components."""
        components = []
        
        # Clean column names
        df.columns = df.columns.str.strip().str.lower()
        
        # Map columns to standard names
        column_map = self._map_columns(df.columns.tolist())
        
        # Check for required columns
        required_fields = ['reference', 'value', 'footprint']
        missing_fields = [field for field in required_fields if field not in column_map]
        
        if missing_fields:
            self.errors.append(f"Missing required columns: {missing_fields}")
            return []
        
        # Parse each row
        for idx, row in df.iterrows():
            try:
                component_data = {}
                for field, column in column_map.items():
                    if column in df.columns:
                        value = row[column]
                        if pd.isna(value):
                            component_data[field] = ""
                        else:
                            component_data[field] = str(value).strip()
                    else:
                        component_data[field] = ""
                
                # Create component
                component = BOMComponent(**component_data)
                
                # Validate component
                if self._validate_component(component, idx + 1):
                    components.append(component)
                    
            except Exception as e:
                self.warnings.append(f"Row {idx + 1}: {str(e)}")
                continue
        
        self.components = components
        return components
    
    def _parse_json_components(self, components_data: List[Dict]) -> List[BOMComponent]:
        """Parse JSON component data."""
        components = []
        
        for idx, comp_data in enumerate(components_data):
            try:
                # Map JSON keys to standard fields
                component_data = {}
                for field, possible_keys in self.COLUMN_MAPPINGS.items():
                    value = ""
                    for key in possible_keys:
                        if key in comp_data:
                            value = str(comp_data[key]).strip()
                            break
                    component_data[field] = value
                
                # Create component
                component = BOMComponent(**component_data)
                
                # Validate component
                if self._validate_component(component, idx + 1):
                    components.append(component)
                    
            except Exception as e:
                self.warnings.append(f"Component {idx + 1}: {str(e)}")
                continue
        
        self.components = components
        return components
    
    def _map_columns(self, columns: List[str]) -> Dict[str, str]:
        """Map DataFrame columns to standard field names."""
        column_map = {}
        
        for field, possible_names in self.COLUMN_MAPPINGS.items():
            for col in columns:
                col_clean = col.lower().strip()
                if col_clean in [name.lower() for name in possible_names]:
                    column_map[field] = col
                    break
        
        return column_map
    
    def _validate_component(self, component: BOMComponent, row_num: int) -> bool:
        """Validate component data."""
        valid = True
        
        # Check required fields
        if not component.reference:
            self.warnings.append(f"Row {row_num}: Missing reference designator")
            valid = False
        
        if not component.value:
            self.warnings.append(f"Row {row_num}: Missing component value")
            valid = False
        
        if not component.footprint:
            self.warnings.append(f"Row {row_num}: Missing footprint")
            valid = False
        
        # Validate reference format (should contain letters and numbers)
        if component.reference and not re.match(r'^[A-Za-z]+\d+', component.reference):
            self.warnings.append(f"Row {row_num}: Invalid reference format: {component.reference}")
        
        return valid
    
    def get_parsing_summary(self) -> Dict[str, Any]:
        """Get summary of parsing results."""
        return {
            'total_components': len(self.components),
            'errors': self.errors,
            'warnings': self.warnings,
            'success': len(self.errors) == 0
        }
    
    def get_component_statistics(self) -> Dict[str, Any]:
        """Get statistics about parsed components."""
        if not self.components:
            return {}
        
        # Count by component type (first letter of reference)
        type_counts = {}
        for comp in self.components:
            comp_type = re.match(r'^([A-Za-z]+)', comp.reference)
            if comp_type:
                prefix = comp_type.group(1).upper()
                type_counts[prefix] = type_counts.get(prefix, 0) + 1
        
        # Get unique manufacturers
        manufacturers = set(comp.manufacturer for comp in self.components if comp.manufacturer)
        
        return {
            'component_types': type_counts,
            'total_quantity': sum(comp.quantity for comp in self.components),
            'unique_manufacturers': len(manufacturers),
            'manufacturers': list(manufacturers),
            'components_with_datasheet': len([c for c in self.components if c.datasheet]),
            'components_with_part_number': len([c for c in self.components if c.part_number])
        }