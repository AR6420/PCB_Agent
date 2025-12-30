"""
Enhanced validation and filtering logic for BOM parsing.
Handles Excel formatting quirks, provides detailed logging, and is more lenient with missing data.
"""

import pandas as pd
import numpy as np
import logging
from typing import Dict, Any, List, Tuple, Optional
import re

logger = logging.getLogger(__name__)

class BOMValidator:
    """Enhanced BOM validation with detailed logging and flexible filtering."""
    
    def __init__(self):
        self.validation_stats = {
            'total_rows': 0,
            'empty_rows_filtered': 0,
            'header_rows_filtered': 0,
            'invalid_components_filtered': 0,
            'components_created': 0,
            'warnings_generated': 0,
            'reference_auto_generated': 0,
            'value_auto_generated': 0
        }
        self.warnings = []
        self.filtered_rows = []  # Track what was filtered and why
        
    def clean_and_validate_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean DataFrame and handle Excel formatting issues."""
        logger.info(f"Starting DataFrame validation with shape: {df.shape}")
        self.validation_stats['total_rows'] = len(df)
        
        # Handle Excel formatting issues
        df_clean = self._handle_excel_quirks(df)
        
        # Filter out problematic rows
        df_filtered = self._filter_problematic_rows(df_clean)
        
        # Log validation statistics
        self._log_validation_stats()
        
        return df_filtered
    
    def _handle_excel_quirks(self, df: pd.DataFrame) -> pd.DataFrame:
        """Handle common Excel formatting issues."""
        df_clean = df.copy()
        
        # 1. Handle merged cells - Excel often leaves NaN in merged cell areas
        df_clean = self._handle_merged_cells(df_clean)
        
        # 2. Handle numeric columns that became object due to formatting
        df_clean = self._fix_data_types(df_clean)
        
        # 3. Handle Excel's tendency to add empty columns/rows
        df_clean = self._remove_excel_artifacts(df_clean)
        
        return df_clean
    
    def _handle_merged_cells(self, df: pd.DataFrame) -> pd.DataFrame:
        """Handle merged cells by forward-filling where appropriate."""
        df_merged = df.copy()
        
        # Forward fill reference column if it looks like merged cells
        if 'reference' in df_merged.columns:
            ref_col = df_merged['reference']
            # If we have a pattern like: R1, NaN, NaN, R2, NaN, NaN
            # This might be merged cells, so forward fill
            consecutive_nans = 0
            for i in range(len(ref_col)):
                if pd.isna(ref_col.iloc[i]) or str(ref_col.iloc[i]).strip() == '':
                    consecutive_nans += 1
                else:
                    consecutive_nans = 0
                
                # If we have more than 5 consecutive NaNs, probably not merged cells
                if consecutive_nans > 5:
                    break
            
            if consecutive_nans <= 5:  # Reasonable merged cell pattern
                original_nas = df_merged['reference'].isna().sum()
                df_merged['reference'] = df_merged['reference'].ffill()
                filled_count = original_nas - df_merged['reference'].isna().sum()
                if filled_count > 0:
                    self.warnings.append(f"Forward-filled {filled_count} reference values (likely merged cells)")
                    logger.info(f"Forward-filled {filled_count} reference values from merged cells")
        
        return df_merged
    
    def _fix_data_types(self, df: pd.DataFrame) -> pd.DataFrame:
        """Fix data types that Excel might have mangled."""
        df_fixed = df.copy()
        
        # Handle quantity column - might be stored as text
        if 'quantity' in df_fixed.columns:
            original_col = df_fixed['quantity'].copy()
            try:
                # Try to convert to numeric, keeping NaN as NaN
                df_fixed['quantity'] = pd.to_numeric(df_fixed['quantity'], errors='coerce')
                
                # Count how many failed conversions
                failed_conversions = original_col.notna().sum() - df_fixed['quantity'].notna().sum()
                if failed_conversions > 0:
                    self.warnings.append(f"Could not convert {failed_conversions} quantity values to numbers")
                    logger.warning(f"Failed to convert {failed_conversions} quantity values to numeric")
                
            except Exception as e:
                logger.warning(f"Failed to fix quantity data types: {e}")
        
        return df_fixed
    
    def _remove_excel_artifacts(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove Excel artifacts like completely empty columns."""
        df_clean = df.copy()
        
        # Remove columns that are completely empty or have only whitespace
        original_cols = len(df_clean.columns)
        
        cols_to_drop = []
        for col in df_clean.columns:
            # Check if column is entirely empty or whitespace
            non_empty_count = 0
            for val in df_clean[col]:
                if pd.notna(val) and str(val).strip():
                    non_empty_count += 1
            
            if non_empty_count == 0:
                cols_to_drop.append(col)
        
        if cols_to_drop:
            df_clean = df_clean.drop(columns=cols_to_drop)
            logger.info(f"Removed {len(cols_to_drop)} empty columns: {cols_to_drop}")
        
        return df_clean
    
    def _filter_problematic_rows(self, df: pd.DataFrame) -> pd.DataFrame:
        """Filter out rows that are clearly not component data."""
        if len(df) == 0:
            return df
        
        rows_to_keep = []
        
        for idx, row in df.iterrows():
            filter_reason = self._should_filter_row(row, idx)
            
            if filter_reason:
                self.filtered_rows.append({
                    'row_index': idx,
                    'reason': filter_reason,
                    'data': dict(row)
                })
                
                if 'empty' in filter_reason.lower():
                    self.validation_stats['empty_rows_filtered'] += 1
                elif 'header' in filter_reason.lower():
                    self.validation_stats['header_rows_filtered'] += 1
                else:
                    self.validation_stats['invalid_components_filtered'] += 1
            else:
                rows_to_keep.append(idx)
        
        df_filtered = df.loc[rows_to_keep].copy()
        
        logger.info(f"Filtered {len(df) - len(df_filtered)} rows, keeping {len(df_filtered)} rows")
        
        return df_filtered
    
    def _should_filter_row(self, row: pd.Series, row_idx: int) -> Optional[str]:
        """Determine if a row should be filtered out and why."""
        
        # Convert row to dict for easier handling
        row_dict = {}
        for key, value in row.items():
            # Handle NaN values properly
            if pd.isna(value):
                row_dict[key] = None
            else:
                row_dict[key] = str(value).strip() if str(value).strip() != 'nan' else None
        
        # 1. Check if row is completely empty
        non_empty_values = [v for v in row_dict.values() if v is not None and v != '']
        if len(non_empty_values) == 0:
            return f"Completely empty row"
        
        # 2. Check if row looks like a header row (contains column names)
        if self._looks_like_header_row(row_dict):
            return f"Appears to be header row"
        
        # 3. Check if row looks like a separator or summary row
        if self._looks_like_separator_row(row_dict):
            return f"Appears to be separator/summary row"
        
        # 4. More lenient component validation - only require ONE identifying field
        has_reference = row_dict.get('reference') is not None and row_dict.get('reference') != ''
        has_value = row_dict.get('value') is not None and row_dict.get('value') != ''
        has_description = row_dict.get('description') is not None and row_dict.get('description') != ''
        has_part_number = row_dict.get('part_number') is not None and row_dict.get('part_number') != ''
        
        # Accept row if it has at least one identifying field
        if not (has_reference or has_value or has_description or has_part_number):
            return f"No identifying component data (no reference, value, description, or part number)"
        
        # Row passes all filters
        return None
    
    def _looks_like_header_row(self, row_dict: Dict[str, Any]) -> bool:
        """Check if row contains header-like data."""
        header_keywords = [
            'reference', 'ref', 'designator', 'component',
            'value', 'val', 'rating',
            'footprint', 'package', 'case',
            'description', 'desc', 'comment',
            'manufacturer', 'mfr', 'mfg', 'vendor',
            'quantity', 'qty', 'count',
            'part number', 'part_number', 'mpn', 'pn'
        ]

        values = [str(v).lower() for v in row_dict.values() if v is not None]

        # FIXED: Be MORE STRICT - require ALL values to be header keywords (not just half)
        # This prevents mistakenly filtering component rows as headers
        if len(values) == 0:
            return False

        header_matches = sum(1 for val in values if any(keyword in val for keyword in header_keywords))

        # Only consider it a header if ALL non-empty values are header keywords
        return header_matches == len(values) and len(values) > 0
    
    def _looks_like_separator_row(self, row_dict: Dict[str, Any]) -> bool:
        """Check if row is a separator or summary row."""
        values = [str(v).lower() for v in row_dict.values() if v is not None and v != '']
        
        if not values:
            return False
        
        separator_patterns = [
            'total', 'subtotal', 'sum', 'count',
            '---', '===', '***', '...',
            'end', 'finish', 'complete',
            'page', 'sheet', 'section'
        ]
        
        # Check if any value looks like a separator
        for val in values:
            if any(pattern in val for pattern in separator_patterns):
                return True
            
            # Check for repeated characters (like ---- or ====)
            if len(set(val)) == 1 and len(val) > 2:
                return True
        
        return False
    
    def create_robust_component(self, row_dict: Dict[str, Any], row_number: int) -> Dict[str, Any]:
        """Create component with robust validation and auto-generation of missing fields."""
        component = {}
        
        # Extract and validate reference
        reference = self._extract_and_validate_reference(row_dict, row_number)
        component['reference'] = reference
        
        # Extract and validate value
        value = self._extract_and_validate_value(row_dict, row_number, reference)
        component['value'] = value
        
        # Extract other fields with proper null handling
        component['footprint'] = self._safe_extract_string(row_dict, 'footprint', '')
        component['description'] = self._safe_extract_string(row_dict, 'description', '')
        component['manufacturer'] = self._safe_extract_string(row_dict, 'manufacturer', 'Generic')
        component['part_number'] = self._safe_extract_string(row_dict, 'part_number', '')
        component['datasheet'] = self._safe_extract_string(row_dict, 'datasheet', '')
        
        # Handle quantity with robust conversion
        component['quantity'] = self._extract_and_validate_quantity(row_dict, row_number)
        
        # Detect component type
        component['component_type'] = self._detect_component_type(
            component['reference'], 
            component['value'], 
            component['description']
        )
        
        # Suggest footprint if missing
        if not component['footprint']:
            component['footprint'] = self._suggest_footprint(component['component_type'], component['value'])
        
        self.validation_stats['components_created'] += 1
        
        return component
    
    def _extract_and_validate_reference(self, row_dict: Dict[str, Any], row_number: int) -> str:
        """Extract and validate component reference with auto-generation."""
        import re

        reference = self._safe_extract_string(row_dict, 'reference', '')

        # Check if reference looks like a full component name rather than a designator
        # Valid designators: R1, C1, U1, LED1, IC1, Q1, etc. (prefix + number)
        valid_designator_pattern = r'^[A-Z]+\d+$'

        if reference and not re.match(valid_designator_pattern, reference.replace(' ', '')):
            # Reference contains a full component name, not a valid designator
            # Move it to description if description is empty, and generate proper reference
            component_name = reference

            # If the original component name contains useful info, save it
            if not row_dict.get('description') or row_dict.get('description') == '':
                row_dict['description'] = component_name

            # Also try to extract value from component name (e.g., "Resistor (330Ω)" -> "330")
            if not row_dict.get('value') or row_dict.get('value') == '':
                extracted_value = self._extract_value_from_component_name(component_name)
                if extracted_value:
                    row_dict['value'] = extracted_value

            # Generate proper reference from component name
            component_type = self._guess_component_type_from_name(component_name)
            prefix_map = {
                'resistor': 'R',
                'capacitor': 'C',
                'inductor': 'L',
                'diode': 'D',
                'led': 'LED',
                'transistor': 'Q',
                'ic': 'U',
                'microcontroller': 'U',
                'regulator': 'U',
                'switch': 'SW',
                'connector': 'J',
                'header': 'J',
                'crystal': 'Y'
            }

            prefix = prefix_map.get(component_type, 'U')
            reference = f"{prefix}{row_number}"

            self.validation_stats['reference_auto_generated'] += 1
            self.warnings.append(f"Auto-generated reference '{reference}' from component name '{component_name}'")
            logger.info(f"Auto-generated reference '{reference}' from component name '{component_name}' (row {row_number})")

        elif not reference:
            # Empty reference - try to generate from other data
            component_type = self._guess_component_type_from_data(row_dict)
            prefix_map = {
                'resistor': 'R',
                'capacitor': 'C',
                'inductor': 'L',
                'diode': 'D',
                'led': 'LED',
                'transistor': 'Q',
                'ic': 'U',
                'microcontroller': 'U',
                'switch': 'SW',
                'connector': 'J',
                'crystal': 'Y'
            }

            prefix = prefix_map.get(component_type, 'U')
            reference = f"{prefix}{row_number}"

            self.validation_stats['reference_auto_generated'] += 1
            self.warnings.append(f"Auto-generated reference '{reference}' for row {row_number}")
            logger.info(f"Auto-generated reference '{reference}' for row {row_number}")

        return reference
    
    def _extract_and_validate_value(self, row_dict: Dict[str, Any], row_number: int, reference: str) -> str:
        """Extract and validate component value with auto-generation."""
        value = self._safe_extract_string(row_dict, 'value', '')
        
        if not value:
            # Try to extract value from description or part number
            desc = self._safe_extract_string(row_dict, 'description', '')
            part_num = self._safe_extract_string(row_dict, 'part_number', '')
            
            # Look for value patterns in description
            value = self._extract_value_from_text(desc) or self._extract_value_from_text(part_num)
            
            if not value:
                # Generate generic value based on component type
                component_type = self._guess_component_type_from_reference(reference)
                value_defaults = {
                    'resistor': '1K',
                    'capacitor': '100nF',
                    'inductor': '10uH',
                    'led': 'Generic',
                    'diode': 'Generic',
                    'transistor': 'Generic',
                    'ic': 'Generic_IC',
                    'microcontroller': 'Generic_MCU',
                    'switch': 'SPST',
                    'connector': 'Generic'
                }
                value = value_defaults.get(component_type, 'Unknown')
                
                self.validation_stats['value_auto_generated'] += 1
                self.warnings.append(f"Auto-generated value '{value}' for {reference} (row {row_number})")
                logger.info(f"Auto-generated value '{value}' for {reference}")
        
        return value
    
    def _extract_and_validate_quantity(self, row_dict: Dict[str, Any], row_number: int) -> int:
        """Extract and validate quantity with robust conversion."""
        quantity_raw = row_dict.get('quantity')
        
        if quantity_raw is None or quantity_raw == '':
            return 1
        
        try:
            # Handle pandas NaN
            if pd.isna(quantity_raw):
                return 1
            
            # Convert to string and clean
            qty_str = str(quantity_raw).strip().lower()
            
            # Handle common Excel quantity formats
            qty_str = qty_str.replace(',', '')  # Remove thousands separators
            
            # Extract numbers from mixed strings like "10 pcs" or "5 units"
            import re
            number_match = re.search(r'(\d+(?:\.\d+)?)', qty_str)
            if number_match:
                quantity = float(number_match.group(1))
                return max(1, int(quantity))  # Ensure at least 1
            
            # Try direct conversion
            quantity = float(qty_str)
            return max(1, int(quantity))
            
        except (ValueError, TypeError) as e:
            self.warnings.append(f"Invalid quantity '{quantity_raw}' in row {row_number}, defaulting to 1")
            logger.warning(f"Invalid quantity '{quantity_raw}' in row {row_number}: {e}")
            return 1
    
    def _safe_extract_string(self, row_dict: Dict[str, Any], key: str, default: str = '') -> str:
        """Safely extract string value with proper null handling."""
        value = row_dict.get(key)
        
        if value is None:
            return default
        
        if pd.isna(value):
            return default
        
        value_str = str(value).strip()
        
        # Handle pandas 'nan' string
        if value_str.lower() in ['nan', 'none', 'null', '']:
            return default
        
        return value_str
    
    def _extract_value_from_text(self, text: str) -> Optional[str]:
        """Extract component value from description or part number text."""
        if not text:
            return None
        
        # Common value patterns
        patterns = [
            r'(\d+(?:\.\d+)?\s*[kKmMgGnNpPuU]?[ΩΩohmOHMohm]+)',  # Resistor values
            r'(\d+(?:\.\d+)?\s*[kKmMgGnNpPuU]?[fFaradFARAD]+)',   # Capacitor values
            r'(\d+(?:\.\d+)?\s*[kKmMgGnNpPuU]?[hHenryHENRY]+)',   # Inductor values
            r'(\d+(?:\.\d+)?\s*[kKmMgG])',                         # Generic values with multipliers
            r'(\d+(?:\.\d+)?\s*[ΩΩΩΩ])',                            # Ohm symbols
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return None

    def _guess_component_type_from_name(self, component_name: str) -> str:
        """Guess component type from full component name."""
        name_lower = component_name.lower()

        # Check for specific component types in the name
        if 'microcontroller' in name_lower or 'mcu' in name_lower or any(mcu in name_lower for mcu in ['attiny', 'atmega', 'stm32', 'esp32', 'pic']):
            return 'microcontroller'
        elif 'regulator' in name_lower or 'ams1117' in name_lower or 'lm1117' in name_lower or 'lm317' in name_lower:
            return 'regulator'
        elif 'led' in name_lower or 'light emitting' in name_lower:
            return 'led'
        elif 'resistor' in name_lower or 'ohm' in name_lower or 'Ω' in component_name:
            return 'resistor'
        elif 'capacitor' in name_lower or 'cap' in name_lower or any(unit in name_lower for unit in ['uf', 'nf', 'pf', 'farad']):
            return 'capacitor'
        elif 'inductor' in name_lower or 'coil' in name_lower:
            return 'inductor'
        elif 'diode' in name_lower and 'led' not in name_lower:
            return 'diode'
        elif 'transistor' in name_lower or 'fet' in name_lower or 'mosfet' in name_lower:
            return 'transistor'
        elif 'connector' in name_lower or 'header' in name_lower or 'socket' in name_lower or 'pin' in name_lower:
            return 'connector'
        elif 'switch' in name_lower or 'button' in name_lower:
            return 'switch'
        elif 'crystal' in name_lower or 'oscillator' in name_lower or 'xtal' in name_lower:
            return 'crystal'
        elif 'battery' in name_lower:
            return 'battery'
        elif 'fuse' in name_lower:
            return 'fuse'
        else:
            return 'generic'

    def _extract_value_from_component_name(self, component_name: str) -> str:
        """Extract component value from full component name."""
        import re

        # Look for patterns like "Resistor (330Ω)", "Capacitor (10µF)", "LED (Red)"
        # Extract content within parentheses first
        paren_match = re.search(r'\(([^)]+)\)', component_name)
        if paren_match:
            value_candidate = paren_match.group(1)
            # Remove common non-value text
            if not any(word in value_candidate.lower() for word in ['for', 'between', 'via', 'if', 'e.g.', 'near']):
                # If it looks like a value (contains numbers or color names), use it
                if re.search(r'\d|red|green|blue|yellow|white', value_candidate, re.IGNORECASE):
                    return value_candidate

        # If no parentheses or parentheses didn't contain value, look for value patterns
        # Common patterns: 330Ω, 10µF, 100nF, 0.1uF, 10K, 4.7K, etc.
        value_patterns = [
            r'(\d+(?:\.\d+)?\s*[kKmMgGnNpPµuU]?[ΩΩohmOHM]+)',  # Resistor: 330Ω, 10K, 4.7KΩ
            r'(\d+(?:\.\d+)?\s*[µuU][fF])',  # Capacitor: 10µF, 100uF
            r'(\d+(?:\.\d+)?\s*[nN][fF])',  # Capacitor: 100nF
            r'(\d+(?:\.\d+)?\s*[pP][fF])',  # Capacitor: 22pF
            r'(\d+(?:\.\d+)?\s*[kKmM])',  # Generic: 10K, 4.7M
            r'(red|green|blue|yellow|white|amber)',  # LED colors
        ]

        for pattern in value_patterns:
            match = re.search(pattern, component_name, re.IGNORECASE)
            if match:
                return match.group(1).strip()

        return ''

    def _guess_component_type_from_data(self, row_dict: Dict[str, Any]) -> str:
        """Guess component type from available data."""
        # Try reference first
        reference = self._safe_extract_string(row_dict, 'reference', '')
        if reference:
            return self._guess_component_type_from_reference(reference)
        
        # Try value and description
        value = self._safe_extract_string(row_dict, 'value', '')
        description = self._safe_extract_string(row_dict, 'description', '')
        
        combined_text = f"{value} {description}".lower()
        
        if any(word in combined_text for word in ['resistor', 'ohm', 'kohm', 'mohm']):
            return 'resistor'
        elif any(word in combined_text for word in ['capacitor', 'cap', 'farad', 'uf', 'nf', 'pf']):
            return 'capacitor'
        elif any(word in combined_text for word in ['inductor', 'coil', 'henry', 'uh', 'nh', 'mh']):
            return 'inductor'
        elif any(word in combined_text for word in ['led', 'light emitting']):
            return 'led'
        elif any(word in combined_text for word in ['diode', 'rectifier']):
            return 'diode'
        elif any(word in combined_text for word in ['transistor', 'fet', 'mosfet', 'bjt']):
            return 'transistor'
        elif any(word in combined_text for word in ['mcu', 'microcontroller', 'processor']):
            return 'microcontroller'
        elif any(word in combined_text for word in ['switch', 'button']):
            return 'switch'
        elif any(word in combined_text for word in ['connector', 'header', 'socket']):
            return 'connector'
        elif any(word in combined_text for word in ['crystal', 'oscillator', 'xtal']):
            return 'crystal'
        
        return 'generic'
    
    def _guess_component_type_from_reference(self, reference: str) -> str:
        """Guess component type from reference designator."""
        ref_upper = reference.upper()
        
        if ref_upper.startswith('LED'):
            return 'led'
        elif ref_upper.startswith('R'):
            return 'resistor'
        elif ref_upper.startswith('C'):
            return 'capacitor'
        elif ref_upper.startswith('L'):
            return 'inductor'
        elif ref_upper.startswith('D'):
            return 'diode'
        elif ref_upper.startswith('Q'):
            return 'transistor'
        elif ref_upper.startswith('U') or ref_upper.startswith('IC'):
            return 'ic'
        elif ref_upper.startswith('SW'):
            return 'switch'
        elif ref_upper.startswith('J') or ref_upper.startswith('P'):
            return 'connector'
        elif ref_upper.startswith('Y') or ref_upper.startswith('X'):
            return 'crystal'
        
        return 'generic'
    
    def _detect_component_type(self, reference: str, value: str, description: str) -> str:
        """Detect component type with enhanced logic."""
        # Implement component type detection directly to avoid import issues
        ref_upper = reference.upper()
        value_lower = value.lower() if value else ''
        desc_lower = description.lower() if description else ''
        
        # Component type detection patterns (order matters for prefix matching!)
        if ref_upper.startswith('LED'):
            return 'led'
        elif ref_upper.startswith('R'):
            return 'resistor'
        elif ref_upper.startswith('C'):
            return 'capacitor'
        elif ref_upper.startswith('L'):
            return 'inductor'
        elif ref_upper.startswith('D'):
            if 'led' in value_lower or 'led' in desc_lower:
                return 'led'
            elif 'zener' in desc_lower:
                return 'zener'
            else:
                return 'diode'
        elif ref_upper.startswith('Q'):
            if 'mosfet' in desc_lower or 'fet' in desc_lower:
                return 'mosfet'
            else:
                return 'transistor'
        elif ref_upper.startswith('U') or ref_upper.startswith('IC'):
            if 'op-amp' in desc_lower or 'amplifier' in desc_lower:
                return 'opamp'
            elif 'micro' in desc_lower or 'mcu' in desc_lower:
                return 'microcontroller'
            else:
                return 'ic'
        elif ref_upper.startswith('BT') or ref_upper.startswith('BAT'):
            return 'battery'
        elif ref_upper.startswith('SW') or ref_upper.startswith('S'):
            return 'switch'
        elif ref_upper.startswith('J') or ref_upper.startswith('P') or ref_upper.startswith('CON'):
            return 'connector'
        elif ref_upper.startswith('Y') or ref_upper.startswith('X'):
            return 'crystal'
        elif ref_upper.startswith('F'):
            return 'fuse'
        else:
            return 'generic'
    
    def _suggest_footprint(self, component_type: str, value: str) -> str:
        """Suggest footprint based on component type and value."""
        footprint_map = {
            'resistor': 'Resistor_SMD:R_0805_2012Metric',
            'capacitor': 'Capacitor_SMD:C_0805_2012Metric',
            'inductor': 'Inductor_SMD:L_0805_2012Metric',
            'diode': 'Diode_SMD:D_SOD-123',
            'led': 'LED_SMD:LED_0805_2012Metric',
            'ic': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
            'microcontroller': 'Package_QFP:LQFP-64_10x10mm_P0.5mm',
            'transistor': 'Package_TO_SOT_SMD:SOT-23',
            'switch': 'Button_Switch_SMD:SW_SPST_CK_RS282G05A3',
            'connector': 'Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical',
            'crystal': 'Crystal:Crystal_SMD_HC49-SD',
            'generic': 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm'
        }
        
        return footprint_map.get(component_type, 'Package_SO:SOIC-8_3.9x4.9mm_P1.27mm')
    
    def _log_validation_stats(self):
        """Log detailed validation statistics."""
        stats = self.validation_stats
        
        logger.info("BOM Validation Summary:")
        logger.info(f"  Total rows processed: {stats['total_rows']}")
        logger.info(f"  Empty rows filtered: {stats['empty_rows_filtered']}")
        logger.info(f"  Header rows filtered: {stats['header_rows_filtered']}")
        logger.info(f"  Invalid components filtered: {stats['invalid_components_filtered']}")
        logger.info(f"  Components created: {stats['components_created']}")
        logger.info(f"  Warnings generated: {len(self.warnings)}")
        logger.info(f"  References auto-generated: {stats['reference_auto_generated']}")
        logger.info(f"  Values auto-generated: {stats['value_auto_generated']}")
        
        if self.filtered_rows:
            logger.info("Filtered rows details:")
            for filtered in self.filtered_rows[:5]:  # Show first 5
                logger.info(f"  Row {filtered['row_index']}: {filtered['reason']}")
            
            if len(self.filtered_rows) > 5:
                logger.info(f"  ... and {len(self.filtered_rows) - 5} more filtered rows")
    
    def get_validation_report(self) -> Dict[str, Any]:
        """Get comprehensive validation report."""
        return {
            'statistics': self.validation_stats,
            'warnings': self.warnings,
            'filtered_rows': self.filtered_rows,
            'success_rate': self.validation_stats['components_created'] / max(1, self.validation_stats['total_rows'])
        }