import pandas as pd
from typing import List, Dict, Any, Optional
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

class ExcelBOMParser:
    """
    Robust Excel BOM parser specifically designed for MCU-LED BOM.xlsx files.
    Automatically detects columns and handles various Excel sheet structures.
    """
    
    def __init__(self):
        self.common_reference_cols = ['Reference', 'RefDes', 'Ref', 'Designator', 'Component']
        self.common_value_cols = ['Value', 'Val', 'Part Value', 'Component Value']
        self.common_footprint_cols = ['Footprint', 'Package', 'Pkg', 'Footprint/Package', 'PCB Footprint']
        self.common_description_cols = ['Description', 'Desc', 'Part Description', 'Component Description']
        self.common_partnumber_cols = ['Part Number', 'PN', 'Part#', 'MPN', 'Manufacturer Part Number']
        
    def parse_excel_file(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Parse Excel BOM file and extract component data.
        
        Args:
            file_path: Path to the Excel file
            
        Returns:
            List of component dictionaries
        """
        try:
            # Read Excel file and get all sheet names
            excel_file = pd.ExcelFile(file_path)
            sheet_names = excel_file.sheet_names
            
            logger.info(f"Found {len(sheet_names)} sheets: {sheet_names}")
            
            # Try to find the BOM sheet
            bom_sheet = self._find_bom_sheet(sheet_names)
            
            # Read the BOM sheet
            df = pd.read_excel(file_path, sheet_name=bom_sheet, header=None)
            
            # Find header row
            header_row = self._find_header_row(df)
            
            # Re-read with proper header
            df = pd.read_excel(file_path, sheet_name=bom_sheet, header=header_row)
            
            # Clean up column names
            df.columns = df.columns.str.strip()
            
            # Detect column mappings
            column_mapping = self._detect_columns(df.columns.tolist())
            
            # Extract components
            components = self._extract_components(df, column_mapping)
            
            logger.info(f"Successfully parsed {len(components)} components from {file_path}")
            return components
            
        except Exception as e:
            logger.error(f"Error parsing Excel file {file_path}: {str(e)}")
            raise
    
    def _find_bom_sheet(self, sheet_names: List[str]) -> str:
        """Find the most likely BOM sheet from available sheets."""
        # Common BOM sheet names
        bom_keywords = ['bom', 'bill of materials', 'parts', 'components', 'parts list']
        
        # First try exact matches
        for sheet in sheet_names:
            if sheet.lower() in bom_keywords:
                return sheet
        
        # Then try partial matches
        for sheet in sheet_names:
            for keyword in bom_keywords:
                if keyword in sheet.lower():
                    return sheet
        
        # Default to first sheet if no match found
        logger.warning(f"No BOM sheet found, using first sheet: {sheet_names[0]}")
        return sheet_names[0]
    
    def _find_header_row(self, df: pd.DataFrame) -> int:
        """Find the row that contains column headers."""
        # Look for rows that contain common BOM column names
        header_keywords = ['reference', 'value', 'footprint', 'designator', 'component']
        
        for i in range(min(10, len(df))):  # Check first 10 rows
            row_values = df.iloc[i].astype(str).str.lower()
            matches = sum(1 for keyword in header_keywords if any(keyword in val for val in row_values))
            if matches >= 2:  # At least 2 header keywords found
                return i
        
        return 0  # Default to first row
    
    def _detect_columns(self, columns: List[str]) -> Dict[str, str]:
        """Detect which columns contain reference, value, footprint, etc."""
        mapping = {}
        
        # Convert to lowercase for matching
        lower_columns = [col.lower() for col in columns]
        
        # Find reference column
        for ref_col in self.common_reference_cols:
            for i, col in enumerate(lower_columns):
                if ref_col.lower() in col:
                    mapping['reference'] = columns[i]
                    break
            if 'reference' in mapping:
                break
        
        # Find value column
        for val_col in self.common_value_cols:
            for i, col in enumerate(lower_columns):
                if val_col.lower() in col:
                    mapping['value'] = columns[i]
                    break
            if 'value' in mapping:
                break
        
        # Find footprint column
        for fp_col in self.common_footprint_cols:
            for i, col in enumerate(lower_columns):
                if fp_col.lower() in col:
                    mapping['footprint'] = columns[i]
                    break
            if 'footprint' in mapping:
                break
        
        # Find description column
        for desc_col in self.common_description_cols:
            for i, col in enumerate(lower_columns):
                if desc_col.lower() in col:
                    mapping['description'] = columns[i]
                    break
            if 'description' in mapping:
                break
        
        # Find part number column
        for pn_col in self.common_partnumber_cols:
            for i, col in enumerate(lower_columns):
                if pn_col.lower() in col:
                    mapping['part_number'] = columns[i]
                    break
            if 'part_number' in mapping:
                break
        
        logger.info(f"Detected column mapping: {mapping}")
        return mapping
    
    def _extract_components(self, df: pd.DataFrame, column_mapping: Dict[str, str]) -> List[Dict[str, Any]]:
        """Extract component data from DataFrame using column mapping."""
        components = []
        
        for index, row in df.iterrows():
            # Skip empty rows
            if row.isna().all():
                continue
            
            component = {}
            
            # Extract reference (required)
            if 'reference' in column_mapping:
                ref = str(row[column_mapping['reference']]).strip()
                if ref and ref.lower() not in ['nan', 'none', '']:
                    component['reference'] = ref
                else:
                    continue  # Skip if no reference
            else:
                continue  # Skip if no reference column found
            
            # Extract value
            if 'value' in column_mapping:
                value = str(row[column_mapping['value']]).strip()
                if value and value.lower() not in ['nan', 'none', '']:
                    component['value'] = value
                else:
                    component['value'] = 'Unknown'
            else:
                component['value'] = 'Unknown'
            
            # Extract footprint
            if 'footprint' in column_mapping:
                footprint = str(row[column_mapping['footprint']]).strip()
                if footprint and footprint.lower() not in ['nan', 'none', '']:
                    component['footprint'] = footprint
                else:
                    component['footprint'] = 'Unknown'
            else:
                component['footprint'] = 'Unknown'
            
            # Extract description
            if 'description' in column_mapping:
                desc = str(row[column_mapping['description']]).strip()
                if desc and desc.lower() not in ['nan', 'none', '']:
                    component['description'] = desc
                else:
                    component['description'] = ''
            else:
                component['description'] = ''
            
            # Extract part number
            if 'part_number' in column_mapping:
                pn = str(row[column_mapping['part_number']]).strip()
                if pn and pn.lower() not in ['nan', 'none', '']:
                    component['part_number'] = pn
                else:
                    component['part_number'] = ''
            else:
                component['part_number'] = ''
            
            # Determine component type from reference
            component['type'] = self._determine_component_type(component['reference'])
            
            components.append(component)
        
        return components
    
    def _determine_component_type(self, reference: str) -> str:
        """Determine component type from reference designator."""
        ref_upper = reference.upper()
        
        if ref_upper.startswith('R'):
            return 'Resistor'
        elif ref_upper.startswith('C'):
            return 'Capacitor'
        elif ref_upper.startswith('U'):
            return 'IC'
        elif ref_upper.startswith('L'):
            return 'Inductor'
        elif ref_upper.startswith('D'):
            return 'Diode'
        elif ref_upper.startswith('LED'):
            return 'LED'
        elif ref_upper.startswith('SW'):
            return 'Switch'
        elif ref_upper.startswith('J'):
            return 'Connector'
        elif ref_upper.startswith('Q'):
            return 'Transistor'
        elif ref_upper.startswith('X'):
            return 'Crystal'
        elif ref_upper.startswith('Y'):
            return 'Crystal'
        elif ref_upper.startswith('F'):
            return 'Fuse'
        elif ref_upper.startswith('TP'):
            return 'Test Point'
        else:
            return 'Unknown'