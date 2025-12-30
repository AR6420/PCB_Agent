"""
Robust BOM parser that handles Excel files with comprehensive error handling.
Designed to never crash the server and provide meaningful error messages.
"""

import pandas as pd
import logging
import traceback
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path
import tempfile
import os

logger = logging.getLogger(__name__)

class RobustBOMParser:
    """
    Robust BOM parser with comprehensive error handling.
    Supports Excel, CSV, and JSON formats with fallback parsing.
    """
    
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.parsed_components = []
        
    def clear_state(self):
        """Clear parser state for new parsing operation."""
        self.errors.clear()
        self.warnings.clear()
        self.parsed_components.clear()
    
    def parse_file(self, file_path: str) -> Tuple[List[Dict[str, Any]], List[str], List[str]]:
        """
        Parse BOM file with comprehensive error handling.
        
        Returns:
            Tuple of (components, errors, warnings)
        """
        self.clear_state()
        
        try:
            file_path = Path(file_path)
            
            if not file_path.exists():
                self.errors.append(f"File not found: {file_path}")
                return [], self.errors, self.warnings
            
            file_ext = file_path.suffix.lower()
            
            if file_ext in ['.xlsx', '.xls']:
                return self._parse_excel_file(file_path)
            elif file_ext == '.csv':
                return self._parse_csv_file(file_path)
            elif file_ext == '.json':
                return self._parse_json_file(file_path)
            else:
                self.errors.append(f"Unsupported file format: {file_ext}")
                return self._generate_fallback_components(), self.errors, self.warnings
                
        except Exception as e:
            logger.error(f"Critical parsing error: {e}")
            logger.error(traceback.format_exc())
            self.errors.append(f"Critical parsing error: {str(e)}")
            return self._generate_fallback_components(), self.errors, self.warnings
    
    def _parse_excel_file(self, file_path: Path) -> Tuple[List[Dict[str, Any]], List[str], List[str]]:
        """Parse Excel file with robust error handling."""
        try:
            logger.info(f"Parsing Excel file: {file_path}")
            
            # Try to read Excel file with different engines
            engines = ['openpyxl', 'xlrd']
            df = None
            
            for engine in engines:
                try:
                    if file_path.suffix.lower() == '.xlsx' and engine == 'xlrd':
                        continue  # Skip xlrd for .xlsx files
                    
                    df = pd.read_excel(file_path, engine=engine)
                    logger.info(f"Successfully read Excel file with {engine} engine")
                    break
                except Exception as e:
                    logger.warning(f"Failed to read with {engine}: {e}")
                    continue
            
            if df is None:
                # Try reading with default settings
                try:
                    df = pd.read_excel(file_path)
                except Exception as e:
                    self.errors.append(f"Could not read Excel file: {str(e)}")
                    return self._generate_fallback_components(), self.errors, self.warnings
            
            return self._process_dataframe(df, "Excel")
            
        except Exception as e:
            logger.error(f"Excel parsing error: {e}")
            self.errors.append(f"Excel parsing error: {str(e)}")
            return self._generate_fallback_components(), self.errors, self.warnings
    
    def _parse_csv_file(self, file_path: Path) -> Tuple[List[Dict[str, Any]], List[str], List[str]]:
        """Parse CSV file with robust error handling."""
        try:
            logger.info(f"Parsing CSV file: {file_path}")
            
            # Try different encodings and separators
            encodings = ['utf-8', 'latin-1', 'cp1252']
            separators = [',', ';', '\t']
            
            df = None
            
            for encoding in encodings:
                for sep in separators:
                    try:
                        df = pd.read_csv(file_path, encoding=encoding, sep=sep)
                        if len(df.columns) > 1:  # Must have multiple columns
                            logger.info(f"Successfully read CSV with encoding={encoding}, sep='{sep}'")
                            break
                    except Exception:
                        continue
                
                if df is not None and len(df.columns) > 1:
                    break
            
            if df is None or len(df.columns) <= 1:
                self.errors.append("Could not parse CSV file with any encoding/separator combination")
                return self._generate_fallback_components(), self.errors, self.warnings
            
            return self._process_dataframe(df, "CSV")
            
        except Exception as e:
            logger.error(f"CSV parsing error: {e}")
            self.errors.append(f"CSV parsing error: {str(e)}")
            return self._generate_fallback_components(), self.errors, self.warnings
    
    def _parse_json_file(self, file_path: Path) -> Tuple[List[Dict[str, Any]], List[str], List[str]]:
        """Parse JSON file with robust error handling."""
        try:
            logger.info(f"Parsing JSON file: {file_path}")
            
            import json
            
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            # Handle different JSON structures
            if isinstance(data, list):
                components = data
            elif isinstance(data, dict):
                if 'components' in data:
                    components = data['components']
                elif 'bom' in data:
                    components = data['bom']
                else:
                    # Assume the dict values are components
                    components = list(data.values()) if all(isinstance(v, dict) for v in data.values()) else [data]
            else:
                self.errors.append("JSON file does not contain valid component data")
                return self._generate_fallback_components(), self.errors, self.warnings
            
            # Convert to standardized format
            processed_components = []
            for i, comp in enumerate(components):
                try:
                    processed_comp = self._normalize_component(comp, i + 1)
                    processed_components.append(processed_comp)
                except Exception as e:
                    self.warnings.append(f"Skipped invalid component at index {i}: {str(e)}")
            
            logger.info(f"Parsed {len(processed_components)} components from JSON")
            return processed_components, self.errors, self.warnings
            
        except Exception as e:
            logger.error(f"JSON parsing error: {e}")
            self.errors.append(f"JSON parsing error: {str(e)}")
            return self._generate_fallback_components(), self.errors, self.warnings
    
    def _process_dataframe(self, df: pd.DataFrame, file_type: str) -> Tuple[List[Dict[str, Any]], List[str], List[str]]:
        """Process pandas DataFrame into component data."""
        try:
            logger.info(f"Processing {file_type} DataFrame with shape: {df.shape}")
            logger.info(f"Original columns: {list(df.columns)}")
            
            # Enhanced column cleaning - handle hidden characters, extra spaces, encoding issues
            df_cleaned = self._clean_column_headers(df)
            logger.info(f"Cleaned columns: {list(df_cleaned.columns)}")
            
            # Apply comprehensive column mapping
            df_mapped = self._apply_column_mapping(df_cleaned)
            logger.info(f"Mapped columns: {list(df_mapped.columns)}")
            
            # Validate critical columns are present
            validation_result = self._validate_required_columns(df_mapped)
            if not validation_result['valid']:
                self.warnings.extend(validation_result['warnings'])
                logger.warning(f"Column validation warnings: {validation_result['warnings']}")
            
            df = df_mapped
            
            # Use enhanced validation and filtering
            from app.utils.enhanced_validation import BOMValidator
            validator = BOMValidator()
            
            # Clean and validate DataFrame with enhanced logic
            df_validated = validator.clean_and_validate_dataframe(df)
            
            # Merge validator warnings with our warnings
            self.warnings.extend(validator.warnings)
            
            components = []
            for index, row in df_validated.iterrows():
                try:
                    # Use enhanced component creation
                    component = validator.create_robust_component(row.to_dict(), index + 1)
                    components.append(component)
                except Exception as e:
                    self.warnings.append(f"Failed to create component at row {index + 1}: {str(e)}")
                    logger.error(f"Component creation error at row {index + 1}: {e}")
            
            # Log validation statistics
            validation_report = validator.get_validation_report()
            logger.info(f"Enhanced validation report: {validation_report['statistics']}")
            logger.info(f"Successfully processed {len(components)} components from {file_type}")
            
            return components, self.errors, self.warnings
            
        except Exception as e:
            logger.error(f"DataFrame processing error: {e}")
            self.errors.append(f"DataFrame processing error: {str(e)}")
            return self._generate_fallback_components(), self.errors, self.warnings
    
    def _clean_column_headers(self, df: pd.DataFrame) -> pd.DataFrame:
        """Enhanced column header cleaning with robust encoding and whitespace handling."""
        df_clean = df.copy()
        
        # Convert column names to strings and handle encoding issues
        cleaned_columns = []
        for col in df_clean.columns:
            try:
                # Convert to string and handle potential encoding issues
                col_str = str(col)
                
                # Remove common hidden characters and normalize whitespace
                col_clean = col_str.replace('\ufeff', '')  # Remove BOM
                col_clean = col_clean.replace('\u00a0', ' ')  # Replace non-breaking space
                col_clean = col_clean.replace('\r', '').replace('\n', ' ')  # Remove line breaks
                col_clean = ' '.join(col_clean.split())  # Normalize whitespace
                col_clean = col_clean.strip().lower()  # Strip and lowercase
                
                # Handle completely empty or invalid column names
                if not col_clean or col_clean == 'nan' or col_clean == 'unnamed':
                    col_clean = f'column_{len(cleaned_columns)}'
                    self.warnings.append(f"Empty or invalid column name detected, renamed to '{col_clean}'")
                
                cleaned_columns.append(col_clean)
                
            except Exception as e:
                # Fallback for problematic column names
                fallback_name = f'column_{len(cleaned_columns)}'
                cleaned_columns.append(fallback_name)
                self.warnings.append(f"Column name encoding error, renamed to '{fallback_name}': {str(e)}")
        
        df_clean.columns = cleaned_columns
        return df_clean
    
    def _apply_column_mapping(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply comprehensive column name mapping with fuzzy matching."""
        df_mapped = df.copy()
        
        # Comprehensive column mapping with multiple variations
        column_mapping = {
            # Reference designator variations
            'ref': 'reference',
            'reference': 'reference',
            'designator': 'reference',
            'component': 'reference',
            'part': 'reference',
            'refdes': 'reference',
            'ref_des': 'reference',
            'component_id': 'reference',
            'comp_ref': 'reference',
            
            # Value variations
            'value': 'value',
            'val': 'value',
            'part_value': 'value',
            'component_value': 'value',
            'rating': 'value',
            'specification': 'value',
            
            # Footprint/Package variations
            'footprint': 'footprint',
            'package': 'footprint',
            'footprint_name': 'footprint',
            'pkg': 'footprint',
            'fp': 'footprint',
            'case': 'footprint',
            'enclosure': 'footprint',
            
            # Description variations
            'description': 'description',
            'desc': 'description',
            'comment': 'description',
            'notes': 'description',
            'remarks': 'description',
            'part_description': 'description',
            'component_description': 'description',
            
            # Manufacturer variations
            'manufacturer': 'manufacturer',
            'mfr': 'manufacturer',
            'mfg': 'manufacturer',
            'vendor': 'manufacturer',
            'supplier': 'manufacturer',
            'brand': 'manufacturer',
            'mfr_name': 'manufacturer',
            
            # Part Number variations (space and underscore handling)
            'part_number': 'part_number',
            'partnumber': 'part_number',
            'part number': 'part_number',
            'partno': 'part_number',
            'part_no': 'part_number',
            'pn': 'part_number',
            'mpn': 'part_number',
            'mfr_part_number': 'part_number',
            'manufacturer_part_number': 'part_number',
            'part#': 'part_number',
            'part #': 'part_number',
            
            # Quantity variations
            'quantity': 'quantity',
            'qty': 'quantity',
            'count': 'quantity',
            'amount': 'quantity',
            'pieces': 'quantity',
            'pcs': 'quantity',
            'units': 'quantity',
            
            # Datasheet variations
            'datasheet': 'datasheet',
            'ds': 'datasheet',
            'url': 'datasheet',
            'link': 'datasheet',
            'spec_sheet': 'datasheet',
            'documentation': 'datasheet'
        }
        
        # Apply direct mapping first
        columns_renamed = {}
        for col in df_mapped.columns:
            if col in column_mapping:
                new_name = column_mapping[col]
                columns_renamed[col] = new_name
                logger.info(f"Direct mapping: '{col}' → '{new_name}'")
        
        # Apply fuzzy matching for columns that didn't match directly
        for col in df_mapped.columns:
            if col not in columns_renamed:
                fuzzy_match = self._fuzzy_match_column(col, column_mapping)
                if fuzzy_match:
                    columns_renamed[col] = fuzzy_match
                    logger.info(f"Fuzzy mapping: '{col}' → '{fuzzy_match}'")
                    self.warnings.append(f"Used fuzzy matching for column '{col}' → '{fuzzy_match}'")
        
        # Rename columns
        df_mapped = df_mapped.rename(columns=columns_renamed)
        
        return df_mapped
    
    def _fuzzy_match_column(self, column_name: str, mapping: Dict[str, str]) -> Optional[str]:
        """Attempt fuzzy matching for column names that don't match exactly."""
        column_lower = column_name.lower().strip()
        
        # Check for partial matches and common misspellings
        fuzzy_patterns = {
            'reference': ['ref', 'designator', 'component'],
            'value': ['val', 'rating', 'spec'],
            'footprint': ['package', 'pkg', 'foot', 'case'],
            'description': ['desc', 'comment', 'note'],
            'manufacturer': ['mfr', 'mfg', 'vendor', 'brand'],
            'part_number': ['part', 'mpn', 'pn'],
            'quantity': ['qty', 'count', 'amount']
        }
        
        for target, patterns in fuzzy_patterns.items():
            for pattern in patterns:
                if pattern in column_lower or column_lower in pattern:
                    return target
        
        # Check for columns that contain key words
        if any(word in column_lower for word in ['ref', 'designator']):
            return 'reference'
        if any(word in column_lower for word in ['val', 'rating']):
            return 'value'
        if any(word in column_lower for word in ['foot', 'pack', 'case']):
            return 'footprint'
        if any(word in column_lower for word in ['desc', 'comment']):
            return 'description'
        if any(word in column_lower for word in ['mfr', 'mfg', 'vendor']):
            return 'manufacturer'
        if any(word in column_lower for word in ['part', 'mpn']):
            return 'part_number'
        if any(word in column_lower for word in ['qty', 'count', 'amount']):
            return 'quantity'
        
        return None
    
    def _validate_required_columns(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Validate that required columns are present and suggest alternatives."""
        validation_result = {
            'valid': True,
            'warnings': [],
            'missing_critical': [],
            'missing_optional': []
        }
        
        # Critical columns (must have at least these)
        critical_columns = ['reference', 'value']
        
        # Optional but recommended columns
        optional_columns = ['footprint', 'description', 'manufacturer', 'quantity']
        
        available_columns = list(df.columns)
        
        # Check critical columns
        for col in critical_columns:
            if col not in available_columns:
                validation_result['missing_critical'].append(col)
                validation_result['valid'] = False
        
        # Check optional columns
        for col in optional_columns:
            if col not in available_columns:
                validation_result['missing_optional'].append(col)
        
        # Generate warnings and suggestions
        if validation_result['missing_critical']:
            validation_result['warnings'].append(
                f"Critical columns missing: {validation_result['missing_critical']}. "
                f"BOM parsing may fail or produce incomplete results."
            )
        
        if validation_result['missing_optional']:
            validation_result['warnings'].append(
                f"Optional columns missing: {validation_result['missing_optional']}. "
                f"Component data will be incomplete but parsing can continue."
            )
        
        # Suggest available alternatives
        if 'reference' not in available_columns:
            alternatives = [col for col in available_columns if any(word in col.lower() for word in ['ref', 'designator', 'component', 'part'])]
            if alternatives:
                validation_result['warnings'].append(f"No 'reference' column found. Available alternatives: {alternatives}")
        
        if 'value' not in available_columns:
            alternatives = [col for col in available_columns if any(word in col.lower() for word in ['val', 'rating', 'spec'])]
            if alternatives:
                validation_result['warnings'].append(f"No 'value' column found. Available alternatives: {alternatives}")
        
        logger.info(f"Column validation result: {validation_result}")
        return validation_result
    
    def _normalize_component(self, comp_data: Dict[str, Any], row_number: int) -> Dict[str, Any]:
        """
        Normalize component data to standard format with enhanced subtype detection.

        ENHANCEMENT: Now uses ComponentTypeDetector for comprehensive analysis including
        functional subtype detection (e.g., 'decoupling' for capacitors, 'pull_up' for resistors).
        """
        try:
            # Extract and clean values
            reference = str(comp_data.get('reference', f'U{row_number}')).strip()
            value = str(comp_data.get('value', '')).strip()
            footprint = str(comp_data.get('footprint', '')).strip()
            description = str(comp_data.get('description', '')).strip()
            manufacturer = str(comp_data.get('manufacturer', '')).strip()
            part_number = str(comp_data.get('part_number', '')).strip()
            datasheet = str(comp_data.get('datasheet', '')).strip()

            # Handle quantity
            quantity = comp_data.get('quantity', 1)
            try:
                quantity = int(float(quantity)) if quantity != '' else 1
            except (ValueError, TypeError):
                quantity = 1
                self.warnings.append(f"Invalid quantity for {reference}, defaulting to 1")

            # Ensure reference is not empty
            if not reference or reference == 'nan':
                reference = f'COMP{row_number}'

            # NEW: Use enhanced ComponentTypeDetector for comprehensive analysis including subtypes
            try:
                from app.services.component_type_detector import ComponentTypeDetector
                detector = ComponentTypeDetector()
                analysis = detector.analyze_component({
                    'reference': reference,
                    'value': value,
                    'description': description,
                    'type': ''  # Let detector infer
                })
                component_type = analysis.component_type
                component_subtype = analysis.subtype  # NEW: Extract subtype

                if component_subtype:
                    logger.debug(f"✓ Detected subtype for {reference}: {component_type}/{component_subtype}")
            except Exception as e:
                # Fallback to basic detection if enhanced detector fails
                logger.warning(f"Enhanced detection failed for {reference}, using fallback: {e}")
                component_type = self._detect_component_type(reference, value, description)
                component_subtype = None

            # Add default footprint if missing
            if not footprint or footprint == 'nan':
                footprint = self._suggest_footprint(component_type, value)

            # Clean up 'nan' strings
            for key in ['value', 'footprint', 'description', 'manufacturer', 'part_number', 'datasheet']:
                if locals()[key] == 'nan':
                    locals()[key] = ''

            return {
                'reference': reference,
                'value': value,
                'footprint': footprint,
                'description': description,
                'manufacturer': manufacturer,
                'part_number': part_number,
                'datasheet': datasheet,
                'quantity': quantity,
                'component_type': component_type,
                'component_subtype': component_subtype  # NEW: Include subtype field
            }
            
        except Exception as e:
            logger.error(f"Component normalization error for row {row_number}: {e}")
            # Return minimal valid component
            return {
                'reference': f'COMP{row_number}',
                'value': 'UNKNOWN',
                'footprint': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
                'description': f'Component from row {row_number} (parsing error)',
                'manufacturer': '',
                'part_number': '',
                'datasheet': '',
                'quantity': 1,
                'component_type': 'unknown'
            }
    
    def _detect_component_type(self, reference: str, value: str, description: str) -> str:
        """Enhanced component type detection from reference, value, and description."""
        ref_upper = reference.upper()
        value_upper = value.upper() if value else ''
        desc_upper = description.upper() if description else ''
        
        # Primary detection by reference designator
        if ref_upper.startswith('R'):
            return 'resistor'
        elif ref_upper.startswith('C'):
            return 'capacitor'
        elif ref_upper.startswith('L'):
            return 'inductor'
        elif ref_upper.startswith('D'):
            # Distinguish between regular diodes and LEDs
            if 'LED' in value_upper or 'LED' in desc_upper or 'LIGHT' in desc_upper:
                return 'led'
            return 'diode'
        elif ref_upper.startswith('LED'):
            return 'led'
        elif ref_upper.startswith('U') or ref_upper.startswith('IC'):
            # Detect specific IC types
            if 'MCU' in value_upper or 'MICROCONTROLLER' in desc_upper:
                return 'microcontroller'
            elif 'OPAMP' in value_upper or 'AMPLIFIER' in desc_upper:
                return 'opamp'
            elif 'REGULATOR' in value_upper or 'REGULATOR' in desc_upper:
                return 'regulator'
            return 'ic'
        elif ref_upper.startswith('Q'):
            return 'transistor'
        elif ref_upper.startswith('SW'):
            return 'switch'
        elif ref_upper.startswith('J') or ref_upper.startswith('P') or ref_upper.startswith('CON'):
            return 'connector'
        elif ref_upper.startswith('X') or ref_upper.startswith('Y') or ref_upper.startswith('OSC'):
            return 'crystal'
        elif ref_upper.startswith('F'):
            return 'fuse'
        elif ref_upper.startswith('T'):
            return 'transformer'
        elif ref_upper.startswith('K'):
            return 'relay'
        
        # Secondary detection by value patterns
        if self._is_resistor_value(value_upper):
            return 'resistor'
        elif self._is_capacitor_value(value_upper):
            return 'capacitor'
        elif self._is_inductor_value(value_upper):
            return 'inductor'
        
        # Tertiary detection by description keywords
        if any(keyword in desc_upper for keyword in ['RESISTOR', 'OHM', 'KOHM', 'MOHM']):
            return 'resistor'
        elif any(keyword in desc_upper for keyword in ['CAPACITOR', 'CAP', 'FARAD', 'UF', 'NF', 'PF']):
            return 'capacitor'
        elif any(keyword in desc_upper for keyword in ['INDUCTOR', 'COIL', 'HENRY', 'UH', 'NH', 'MH']):
            return 'inductor'
        elif any(keyword in desc_upper for keyword in ['DIODE', 'RECTIFIER']):
            return 'diode'
        elif any(keyword in desc_upper for keyword in ['LED', 'LIGHT EMITTING']):
            return 'led'
        elif any(keyword in desc_upper for keyword in ['TRANSISTOR', 'FET', 'MOSFET', 'BJT']):
            return 'transistor'
        elif any(keyword in desc_upper for keyword in ['SWITCH', 'BUTTON', 'PUSHBUTTON']):
            return 'switch'
        elif any(keyword in desc_upper for keyword in ['CONNECTOR', 'HEADER', 'SOCKET', 'PLUG']):
            return 'connector'
        elif any(keyword in desc_upper for keyword in ['CRYSTAL', 'OSCILLATOR', 'XTAL']):
            return 'crystal'
        elif any(keyword in desc_upper for keyword in ['MCU', 'MICROCONTROLLER', 'PROCESSOR']):
            return 'microcontroller'
        elif any(keyword in desc_upper for keyword in ['OPAMP', 'OP-AMP', 'AMPLIFIER']):
            return 'opamp'
        elif any(keyword in desc_upper for keyword in ['REGULATOR', 'VOLTAGE REG']):
            return 'regulator'
        elif any(keyword in desc_upper for keyword in ['FUSE', 'PROTECTION']):
            return 'fuse'
        elif any(keyword in desc_upper for keyword in ['TRANSFORMER', 'XFORMER']):
            return 'transformer'
        elif any(keyword in desc_upper for keyword in ['RELAY', 'CONTACTOR']):
            return 'relay'
        
        return 'generic'
    
    def _is_resistor_value(self, value: str) -> bool:
        """Check if value pattern indicates a resistor."""
        if not value:
            return False
        
        # Common resistor value patterns
        resistor_patterns = [
            r'\d+(\.\d+)?\s*[KMG]?OHM',  # 10K OHM, 1.5 MOHM
            r'\d+(\.\d+)?\s*[KMG]?Ω',    # 10KΩ, 1.5MΩ
            r'\d+(\.\d+)?\s*[KMG]?R',    # 10KR, 1R5
            r'\d+[KMG]\d*',               # 10K, 1K5, 2M2
            r'R\d+',                      # R10, R100
            r'\d+R\d*',                   # 10R, 1R5
        ]
        
        import re
        for pattern in resistor_patterns:
            if re.search(pattern, value):
                return True
        
        return False
    
    def _is_capacitor_value(self, value: str) -> bool:
        """Check if value pattern indicates a capacitor."""
        if not value:
            return False
        
        # Common capacitor value patterns
        capacitor_patterns = [
            r'\d+(\.\d+)?\s*[MUNP]?F',   # 100nF, 10uF, 1.5pF
            r'\d+(\.\d+)?\s*[MUNP]FARAD', # 100nFARAD
            r'\d+[NUP]\d*',               # 100N, 10U, 1P5
        ]
        
        import re
        for pattern in capacitor_patterns:
            if re.search(pattern, value):
                return True
        
        return False
    
    def _is_inductor_value(self, value: str) -> bool:
        """Check if value pattern indicates an inductor."""
        if not value:
            return False
        
        # Common inductor value patterns
        inductor_patterns = [
            r'\d+(\.\d+)?\s*[MUNP]?H',   # 100nH, 10uH, 1.5mH
            r'\d+(\.\d+)?\s*[MUNP]HENRY', # 100nHENRY
            r'\d+[NUM]H\d*',              # 100NH, 10UH
        ]
        
        import re
        for pattern in inductor_patterns:
            if re.search(pattern, value):
                return True
        
        return False
    
    def _suggest_footprint(self, component_type: str, value: str) -> str:
        """Suggest appropriate footprint based on component type."""
        footprint_map = {
            'resistor': 'Resistor_SMD:R_0805_2012Metric',
            'capacitor': 'Capacitor_SMD:C_0805_2012Metric',
            'inductor': 'Inductor_SMD:L_0805_2012Metric',
            'diode': 'Diode_SMD:D_SOD-123',
            'led': 'LED_SMD:LED_0805_2012Metric',
            'ic': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
            'microcontroller': 'Package_QFP:LQFP-64_10x10mm_P0.5mm',
            'opamp': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
            'regulator': 'Package_TO_SOT_SMD:SOT-23-5',
            'transistor': 'Package_TO_SOT_SMD:SOT-23',
            'switch': 'Button_Switch_SMD:SW_SPST_CK_RS282G05A3',
            'connector': 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',
            'crystal': 'Crystal:Crystal_SMD_HC49-SD',
            'fuse': 'Fuse:Fuse_1206_3216Metric',
            'transformer': 'Transformer_SMD:Transformer_Ethernet_Bourns_PT61017PEL',
            'relay': 'Relay_SMD:Relay_DPDT_Omron_G6K-2P',
            'generic': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
            'other': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm'
        }
        
        return footprint_map.get(component_type, 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm')
    
    def _generate_fallback_components(self) -> List[Dict[str, Any]]:
        """Generate fallback component data when parsing fails completely."""
        logger.info("Generating fallback component data")
        
        fallback_components = [
            {
                'reference': 'R1',
                'value': '10K',
                'footprint': 'Resistor_SMD:R_0805_2012Metric',
                'description': 'Fallback resistor component',
                'manufacturer': 'Generic',
                'part_number': 'GENERIC-R-10K',
                'datasheet': '',
                'quantity': 1,
                'component_type': 'resistor'
            },
            {
                'reference': 'C1',
                'value': '100nF',
                'footprint': 'Capacitor_SMD:C_0805_2012Metric',
                'description': 'Fallback capacitor component',
                'manufacturer': 'Generic',
                'part_number': 'GENERIC-C-100NF',
                'datasheet': '',
                'quantity': 1,
                'component_type': 'capacitor'
            },
            {
                'reference': 'U1',
                'value': 'Generic_IC',
                'footprint': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
                'description': 'Fallback IC component',
                'manufacturer': 'Generic',
                'part_number': 'GENERIC-IC-8PIN',
                'datasheet': '',
                'quantity': 1,
                'component_type': 'ic'
            }
        ]
        
        self.warnings.append("Using fallback component data due to parsing errors")
        return fallback_components
    
    def get_parsing_summary(self) -> Dict[str, Any]:
        """Get summary of parsing operation."""
        return {
            'success': len(self.errors) == 0,
            'errors': self.errors,
            'warnings': self.warnings,
            'components_parsed': len(self.parsed_components)
        }
    
    def get_statistics(self, components: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate statistics for parsed components."""
        if not components:
            return {
                'total_components': 0,
                'component_types': {},
                'total_quantity': 0,
                'manufacturers': [],
                'unique_manufacturers': 0,
                'components_with_datasheet': 0,
                'components_with_part_number': 0
            }
        
        type_counts = {}
        manufacturers = set()
        total_quantity = 0
        with_datasheet = 0
        with_part_number = 0
        
        for comp in components:
            # Count component types
            comp_type = comp.get('component_type', 'unknown')
            type_counts[comp_type] = type_counts.get(comp_type, 0) + 1
            
            # Count quantities
            total_quantity += comp.get('quantity', 1)
            
            # Track manufacturers
            if comp.get('manufacturer'):
                manufacturers.add(comp['manufacturer'])
            
            # Count components with datasheets and part numbers
            if comp.get('datasheet'):
                with_datasheet += 1
            if comp.get('part_number'):
                with_part_number += 1
        
        return {
            'total_components': len(components),
            'component_types': type_counts,
            'total_quantity': total_quantity,
            'manufacturers': sorted(list(manufacturers)),
            'unique_manufacturers': len(manufacturers),
            'components_with_datasheet': with_datasheet,
            'components_with_part_number': with_part_number
        }

# Convenience function for easy import
def parse_bom_file_robust(file_path: str) -> Dict[str, Any]:
    """
    Parse BOM file with robust error handling.
    
    Returns:
        Dictionary with parsed data and metadata
    """
    parser = RobustBOMParser()
    components, errors, warnings = parser.parse_file(file_path)
    statistics = parser.get_statistics(components)
    
    return {
        'success': len(errors) == 0,
        'components': components,
        'errors': errors,
        'warnings': warnings,
        'statistics': statistics,
        'total_components': len(components)
    }