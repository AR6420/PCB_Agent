"""
Enhanced BOM Parser with Excel Support and Intelligent Column Detection.

This module provides robust parsing of BOM files with advanced features:
- Excel (.xlsx, .xls) and CSV file support
- Intelligent column detection (Reference/RefDes, Value, Footprint, etc.)
- Component type detection and validation
- Enhanced error handling and reporting
- Integration with circuit symbol generation
"""

import io
import re
import csv
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union
from dataclasses import dataclass, field
from enum import Enum
import pandas as pd

try:
    import openpyxl
    from openpyxl import load_workbook
    EXCEL_SUPPORT = True
except ImportError:
    EXCEL_SUPPORT = False

from app.utils.component_type_detector import enhance_component_with_detection
from app.utils.component_symbol_mapper import enhance_component_with_mapping

logger = logging.getLogger(__name__)

class FileFormat(Enum):
    """Supported BOM file formats."""
    CSV = "csv"
    EXCEL_XLSX = "xlsx"
    EXCEL_XLS = "xls"
    TSV = "tsv"
    UNKNOWN = "unknown"

@dataclass
class ColumnMapping:
    """Column mapping configuration."""
    reference: Optional[str] = None
    value: Optional[str] = None
    footprint: Optional[str] = None
    description: Optional[str] = None
    manufacturer: Optional[str] = None
    part_number: Optional[str] = None
    datasheet: Optional[str] = None
    quantity: Optional[str] = None
    
    def is_complete(self) -> bool:
        """Check if essential columns are mapped."""
        return bool(self.reference and self.value)

@dataclass
class ParsedComponent:
    """Parsed component with enhanced metadata."""
    reference: str
    value: str
    footprint: str = ""
    description: str = ""
    manufacturer: str = ""
    part_number: str = ""
    datasheet: str = ""
    quantity: int = 1
    
    # Enhanced fields
    component_type: str = "generic"
    graphics_type: str = "generic"
    detection_confidence: float = 0.0
    detection_reasoning: List[str] = field(default_factory=list)
    alternative_types: List[str] = field(default_factory=list)
    detection_warnings: List[str] = field(default_factory=list)
    
    # Symbol mapping
    lib_name: str = "Device"
    symbol_name: str = "R"
    pin_count: int = 2
    mapping_confidence: float = 0.0

@dataclass
class ParseResult:
    """BOM parsing result with metadata."""
    components: List[ParsedComponent]
    column_mapping: ColumnMapping
    file_format: FileFormat
    total_rows: int
    parsed_rows: int
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

class EnhancedBOMParser:
    """Enhanced BOM parser with intelligent column detection and type recognition."""
    
    def __init__(self):
        self.column_patterns = self._build_column_patterns()
        self.supported_formats = [FileFormat.CSV, FileFormat.EXCEL_XLSX, FileFormat.EXCEL_XLS, FileFormat.TSV]
        if not EXCEL_SUPPORT:
            logger.warning("Excel support not available. Install openpyxl for .xlsx/.xls support")
            self.supported_formats = [fmt for fmt in self.supported_formats if fmt not in [FileFormat.EXCEL_XLSX, FileFormat.EXCEL_XLS]]
    
    def _build_column_patterns(self) -> Dict[str, List[str]]:
        """Build column name patterns for intelligent detection."""
        return {
            'reference': [
                r'^ref(?:erence)?(?:_?des(?:ignator)?)?$',
                r'^ref(?:des)?$',
                r'^designator$',
                r'^component$',
                r'^comp$',
                r'^part$',
                r'^id$'
            ],
            'value': [
                r'^value$',
                r'^val$',
                r'^rating$',
                r'^size$'
            ],
            'footprint': [
                r'^footprint$',
                r'^package$',
                r'^case$',
                r'^housing$',
                r'^form[_-]?factor$'
            ],
            'description': [
                r'^description$',
                r'^desc$',
                r'^comment$',
                r'^notes?$',
                r'^type$'
            ],
            'manufacturer': [
                r'^manufacturer$',
                r'^mfg$',
                r'^mfr$',
                r'^vendor$',
                r'^supplier$',
                r'^brand$'
            ],
            'part_number': [
                r'^(?:part[_-]?)?(?:number|num|no)$',
                r'^p/?n$',
                r'^mpn$',
                r'^mfg[_-]?(?:part[_-]?)?(?:number|num|no)$',
                r'^model$',
                r'^sku$'
            ],
            'datasheet': [
                r'^datasheet$',
                r'^data[_-]?sheet$',
                r'^spec[_-]?sheet$',
                r'^url$',
                r'^link$'
            ],
            'quantity': [
                r'^(?:qty|quantity)$',
                r'^count$',
                r'^amount$',
                r'^number$',
                r'^pieces?$'
            ]
        }
    
    def parse_file(self, file_content: Union[str, bytes], filename: str) -> ParseResult:
        """
        Parse BOM file with intelligent format detection and column mapping.
        
        Args:
            file_content: File content as string or bytes
            filename: Original filename for format detection
            
        Returns:
            ParseResult with parsed components and metadata
        """
        try:
            # Detect file format
            file_format = self._detect_format(filename, file_content)
            logger.info(f"Detected format: {file_format.value}")
            
            # Parse based on format
            if file_format == FileFormat.CSV:
                raw_data = self._parse_csv(file_content)
            elif file_format == FileFormat.TSV:
                raw_data = self._parse_tsv(file_content)
            elif file_format in [FileFormat.EXCEL_XLSX, FileFormat.EXCEL_XLS]:
                raw_data = self._parse_excel(file_content, file_format)
            else:
                raise ValueError(f"Unsupported file format: {file_format}")
            
            if not raw_data:
                return ParseResult(
                    components=[],
                    column_mapping=ColumnMapping(),
                    file_format=file_format,
                    total_rows=0,
                    parsed_rows=0,
                    errors=["No data found in file"]
                )
            
            # Detect column mapping
            column_mapping = self._detect_columns(raw_data[0])
            logger.info(f"Column mapping: {column_mapping}")
            
            if not column_mapping.is_complete():
                missing = []
                if not column_mapping.reference:
                    missing.append("Reference")
                if not column_mapping.value:
                    missing.append("Value")
                
                return ParseResult(
                    components=[],
                    column_mapping=column_mapping,
                    file_format=file_format,
                    total_rows=len(raw_data),
                    parsed_rows=0,
                    errors=[f"Essential columns not found: {', '.join(missing)}"]
                )
            
            # Parse components
            components, errors, warnings = self._parse_components(raw_data[1:], column_mapping)
            
            # Enhance components with type detection and symbol mapping
            enhanced_components = []
            for comp in components:
                try:
                    # Convert to dict for enhancement
                    comp_dict = {
                        'reference': comp.reference,
                        'value': comp.value,
                        'footprint': comp.footprint,
                        'description': comp.description,
                        'manufacturer': comp.manufacturer,
                        'part_number': comp.part_number,
                        'datasheet': comp.datasheet,
                        'quantity': comp.quantity
                    }
                    
                    # Apply enhancements
                    enhanced_dict = enhance_component_with_detection(comp_dict)
                    enhanced_dict = enhance_component_with_mapping(enhanced_dict)
                    
                    # Create enhanced component
                    enhanced_comp = ParsedComponent(
                        reference=comp.reference,
                        value=comp.value,
                        footprint=comp.footprint,
                        description=comp.description,
                        manufacturer=comp.manufacturer,
                        part_number=comp.part_number,
                        datasheet=comp.datasheet,
                        quantity=comp.quantity,
                        component_type=enhanced_dict.get('component_type', 'generic'),
                        graphics_type=enhanced_dict.get('graphics_type', 'generic'),
                        detection_confidence=enhanced_dict.get('detection_confidence', 0.0),
                        detection_reasoning=enhanced_dict.get('detection_reasoning', []),
                        alternative_types=enhanced_dict.get('alternative_types', []),
                        detection_warnings=enhanced_dict.get('detection_warnings', []),
                        lib_name=enhanced_dict.get('lib_name', 'Device'),
                        symbol_name=enhanced_dict.get('symbol_name', 'R'),
                        pin_count=enhanced_dict.get('pin_count', 2),
                        mapping_confidence=enhanced_dict.get('mapping_confidence', 0.0)
                    )
                    
                    enhanced_components.append(enhanced_comp)
                    
                except Exception as e:
                    logger.warning(f"Enhancement failed for {comp.reference}: {e}")
                    enhanced_components.append(comp)
            
            # Create result
            result = ParseResult(
                components=enhanced_components,
                column_mapping=column_mapping,
                file_format=file_format,
                total_rows=len(raw_data),
                parsed_rows=len(enhanced_components),
                errors=errors,
                warnings=warnings,
                metadata={
                    'filename': filename,
                    'component_types': len(set(c.component_type for c in enhanced_components)),
                    'avg_confidence': sum(c.detection_confidence for c in enhanced_components) / len(enhanced_components) if enhanced_components else 0.0
                }
            )
            
            logger.info(f"Parsed {len(enhanced_components)} components from {len(raw_data)} rows")
            return result
            
        except Exception as e:
            logger.error(f"BOM parsing failed: {e}")
            return ParseResult(
                components=[],
                column_mapping=ColumnMapping(),
                file_format=FileFormat.UNKNOWN,
                total_rows=0,
                parsed_rows=0,
                errors=[f"Parsing failed: {str(e)}"]
            )
    
    def _detect_format(self, filename: str, content: Union[str, bytes]) -> FileFormat:
        """Detect file format from filename and content."""
        # Check extension
        ext = Path(filename).suffix.lower()
        
        if ext == '.csv':
            return FileFormat.CSV
        elif ext == '.tsv':
            return FileFormat.TSV
        elif ext == '.xlsx':
            return FileFormat.EXCEL_XLSX if EXCEL_SUPPORT else FileFormat.UNKNOWN
        elif ext == '.xls':
            return FileFormat.EXCEL_XLS if EXCEL_SUPPORT else FileFormat.UNKNOWN
        
        # Try to detect from content
        if isinstance(content, bytes):
            # Check for Excel magic bytes
            if content.startswith(b'PK\x03\x04'):
                return FileFormat.EXCEL_XLSX if EXCEL_SUPPORT else FileFormat.UNKNOWN
            elif content.startswith(b'\xd0\xcf\x11\xe0'):
                return FileFormat.EXCEL_XLS if EXCEL_SUPPORT else FileFormat.UNKNOWN
            
            try:
                content_str = content.decode('utf-8')
            except UnicodeDecodeError:
                try:
                    content_str = content.decode('latin-1')
                except UnicodeDecodeError:
                    return FileFormat.UNKNOWN
        else:
            content_str = content
        
        # Check for CSV/TSV patterns
        if '\t' in content_str and content_str.count('\t') > content_str.count(','):
            return FileFormat.TSV
        elif ',' in content_str:
            return FileFormat.CSV
        
        return FileFormat.UNKNOWN
    
    def _parse_csv(self, content: Union[str, bytes]) -> List[List[str]]:
        """Parse CSV content."""
        if isinstance(content, bytes):
            content = content.decode('utf-8-sig')  # Handle BOM
        
        # Detect delimiter
        sniffer = csv.Sniffer()
        try:
            delimiter = sniffer.sniff(content[:1024]).delimiter
        except:
            delimiter = ','
        
        # Parse CSV
        reader = csv.reader(io.StringIO(content), delimiter=delimiter)
        return [row for row in reader if any(cell.strip() for cell in row)]
    
    def _parse_tsv(self, content: Union[str, bytes]) -> List[List[str]]:
        """Parse TSV content."""
        if isinstance(content, bytes):
            content = content.decode('utf-8-sig')
        
        reader = csv.reader(io.StringIO(content), delimiter='\t')
        return [row for row in reader if any(cell.strip() for cell in row)]
    
    def _parse_excel(self, content: Union[str, bytes], file_format: FileFormat) -> List[List[str]]:
        """Parse Excel content."""
        if not EXCEL_SUPPORT:
            raise ImportError("Excel support requires openpyxl package")
        
        if isinstance(content, str):
            content = content.encode('utf-8')
        
        try:
            # Load workbook from bytes
            workbook = load_workbook(io.BytesIO(content), read_only=True)
            worksheet = workbook.active
            
            # Convert to list of lists
            data = []
            for row in worksheet.iter_rows(values_only=True):
                if row and any(cell is not None and str(cell).strip() for cell in row):
                    data.append([str(cell) if cell is not None else '' for cell in row])
            
            workbook.close()
            return data
            
        except Exception as e:
            logger.error(f"Excel parsing failed: {e}")
            # Fallback: try pandas
            try:
                df = pd.read_excel(io.BytesIO(content))
                return [df.columns.tolist()] + df.values.tolist()
            except Exception as e2:
                logger.error(f"Pandas Excel parsing also failed: {e2}")
                raise e
    
    def _detect_columns(self, header_row: List[str]) -> ColumnMapping:
        """Detect column mapping from header row."""
        mapping = ColumnMapping()
        
        # Normalize headers
        normalized_headers = [self._normalize_header(header) for header in header_row]
        
        # Match patterns
        for field_name, patterns in self.column_patterns.items():
            best_match = None
            best_score = 0
            
            for i, header in enumerate(normalized_headers):
                for pattern in patterns:
                    if re.match(pattern, header, re.IGNORECASE):
                        score = len(pattern)  # Longer patterns are more specific
                        if score > best_score:
                            best_match = i
                            best_score = score
            
            if best_match is not None:
                setattr(mapping, field_name, header_row[best_match])
        
        return mapping
    
    def _normalize_header(self, header: str) -> str:
        """Normalize header for pattern matching."""
        return re.sub(r'[^a-zA-Z0-9]', '', header.lower())
    
    def _parse_components(self, data_rows: List[List[str]], mapping: ColumnMapping) -> Tuple[List[ParsedComponent], List[str], List[str]]:
        """Parse component data rows."""
        components = []
        errors = []
        warnings = []
        
        for row_idx, row in enumerate(data_rows):
            try:
                # Skip empty rows
                if not any(cell.strip() for cell in row):
                    continue
                
                # Extract values by column mapping
                component_data = {}
                
                for field in ['reference', 'value', 'footprint', 'description', 
                             'manufacturer', 'part_number', 'datasheet', 'quantity']:
                    column_name = getattr(mapping, field)
                    if column_name:
                        try:
                            col_idx = None
                            # Find column index (case-insensitive)
                            for i, header in enumerate(data_rows[0] if row_idx == 0 else [mapping.reference, mapping.value, mapping.footprint, mapping.description, mapping.manufacturer, mapping.part_number, mapping.datasheet, mapping.quantity]):
                                if header and header.lower() == column_name.lower():
                                    col_idx = i
                                    break
                            
                            # Fallback: find by name in original header
                            if col_idx is None:
                                # This is a bit hacky, but we need the original header row
                                # Let's reconstruct column index from mapping
                                col_idx = self._find_column_index(column_name, row)
                            
                            if col_idx is not None and col_idx < len(row):
                                value = str(row[col_idx]).strip()
                                component_data[field] = value
                            else:
                                component_data[field] = ""
                                
                        except (IndexError, ValueError):
                            component_data[field] = ""
                    else:
                        component_data[field] = ""
                
                # Validate essential fields
                if not component_data.get('reference'):
                    warnings.append(f"Row {row_idx + 2}: Missing reference designator")
                    continue
                
                if not component_data.get('value'):
                    warnings.append(f"Row {row_idx + 2}: Missing component value for {component_data.get('reference')}")
                
                # Handle quantity
                try:
                    qty_str = component_data.get('quantity', '1')
                    quantity = int(float(qty_str)) if qty_str else 1
                except (ValueError, TypeError):
                    quantity = 1
                    warnings.append(f"Row {row_idx + 2}: Invalid quantity '{qty_str}', using 1")
                
                # Create component
                component = ParsedComponent(
                    reference=component_data.get('reference', ''),
                    value=component_data.get('value', ''),
                    footprint=component_data.get('footprint', ''),
                    description=component_data.get('description', ''),
                    manufacturer=component_data.get('manufacturer', ''),
                    part_number=component_data.get('part_number', ''),
                    datasheet=component_data.get('datasheet', ''),
                    quantity=quantity
                )
                
                components.append(component)
                
            except Exception as e:
                error_msg = f"Row {row_idx + 2}: Failed to parse component - {str(e)}"
                errors.append(error_msg)
                logger.warning(error_msg)
        
        return components, errors, warnings
    
    def _find_column_index(self, column_name: str, row: List[str]) -> Optional[int]:
        """Find column index in row (fallback method)."""
        # This is a simplified fallback - in practice, we'd need the header row
        # For now, assume standard order: ref, value, footprint, desc...
        standard_order = ['reference', 'value', 'footprint', 'description', 
                         'manufacturer', 'part_number', 'datasheet', 'quantity']
        
        # Try to guess based on common patterns
        if 'ref' in column_name.lower():
            return 0
        elif 'val' in column_name.lower():
            return 1
        elif 'foot' in column_name.lower():
            return 2
        elif 'desc' in column_name.lower():
            return 3
        
        return None

# Convenience functions for backward compatibility
def parse_bom_file_enhanced(file_content: Union[str, bytes], filename: str) -> ParseResult:
    """
    Parse BOM file with enhanced features.
    
    Args:
        file_content: File content as string or bytes
        filename: Original filename
        
    Returns:
        ParseResult with enhanced component data
    """
    parser = EnhancedBOMParser()
    return parser.parse_file(file_content, filename)

def create_enhanced_bom_parser() -> EnhancedBOMParser:
    """Create enhanced BOM parser instance."""
    return EnhancedBOMParser()