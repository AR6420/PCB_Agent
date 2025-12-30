"""
File handling utilities for multi-format processing.
Provides secure file detection, parsing, and validation for uploaded files.
"""

import os
import io
import csv
import json
import tempfile
import mimetypes
import chardet
try:
    import magic
except ImportError:
    magic = None
from typing import Dict, List, Optional, Tuple, Union, BinaryIO, Any
from pathlib import Path
import pandas as pd
import openpyxl
from openpyxl.workbook import Workbook
import xlrd
import logging
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class FileFormat(Enum):
    """Supported file formats."""
    CSV = "csv"
    EXCEL_XLSX = "xlsx" 
    EXCEL_XLS = "xls"
    JSON = "json"
    UNKNOWN = "unknown"


@dataclass
class FileMetadata:
    """File metadata and analysis results."""
    filename: str
    format: FileFormat
    size: int
    encoding: str
    mime_type: str
    is_safe: bool
    security_issues: List[str]
    sheets: List[str] = None  # For Excel files
    delimiter: str = None     # For CSV files
    has_header: bool = True
    estimated_rows: int = 0
    estimated_columns: int = 0


@dataclass
class ParsedContent:
    """Parsed file content."""
    data: List[Dict[str, Any]]
    headers: List[str]
    metadata: FileMetadata
    warnings: List[str]
    errors: List[str]


class SecurityValidator:
    """Security validation for uploaded files."""
    
    # Maximum file sizes (in bytes)
    MAX_FILE_SIZES = {
        FileFormat.CSV: 10 * 1024 * 1024,      # 10MB
        FileFormat.EXCEL_XLSX: 25 * 1024 * 1024,  # 25MB
        FileFormat.EXCEL_XLS: 25 * 1024 * 1024,   # 25MB
        FileFormat.JSON: 5 * 1024 * 1024,      # 5MB
    }
    
    # Allowed MIME types
    ALLOWED_MIME_TYPES = {
        'text/csv',
        'application/csv',
        'text/plain',
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        'application/vnd.ms-excel',
        'application/json',
        'text/json'
    }
    
    # Dangerous file patterns
    DANGEROUS_PATTERNS = [
        b'<script',
        b'javascript:',
        b'vbscript:',
        b'onload=',
        b'onerror=',
        b'eval(',
        b'document.cookie',
        b'=HYPERLINK(',
        b'=cmd|',
        b'DDE|',
    ]
    
    @classmethod
    def validate_file(cls, file_content: bytes, filename: str) -> Tuple[bool, List[str]]:
        """Validate file for security issues."""
        issues = []
        
        # Check file size
        file_size = len(file_content)
        format_detected = FileFormatDetector.detect_format(filename, file_content)
        
        max_size = cls.MAX_FILE_SIZES.get(format_detected, 1024 * 1024)  # 1MB default
        if file_size > max_size:
            issues.append(f"File too large: {file_size} bytes (max: {max_size})")
        
        # Check MIME type
        try:
            if magic:
                mime_type = magic.from_buffer(file_content, mime=True)
                if mime_type not in cls.ALLOWED_MIME_TYPES:
                    issues.append(f"Unsupported MIME type: {mime_type}")
            else:
                logger.warning("python-magic not available, skipping MIME type check")
        except Exception as e:
            logger.warning(f"Could not detect MIME type: {e}")
        
        # Check for dangerous patterns
        content_lower = file_content.lower()
        for pattern in cls.DANGEROUS_PATTERNS:
            if pattern in content_lower:
                issues.append(f"Dangerous pattern detected: {pattern.decode('utf-8', errors='ignore')}")
        
        # Check filename
        if not cls._validate_filename(filename):
            issues.append("Invalid filename characters")
        
        return len(issues) == 0, issues
    
    @staticmethod
    def _validate_filename(filename: str) -> bool:
        """Validate filename for security."""
        # Check for path traversal
        if '..' in filename or '/' in filename or '\\' in filename:
            return False
        
        # Check for invalid characters
        invalid_chars = '<>:"|?*'
        if any(char in filename for char in invalid_chars):
            return False
        
        # Check length
        if len(filename) > 255:
            return False
        
        return True


class EncodingDetector:
    """Detect and handle file encoding."""
    
    @staticmethod
    def detect_encoding(file_content: bytes) -> Tuple[str, float]:
        """Detect file encoding with confidence score."""
        try:
            result = chardet.detect(file_content)
            encoding = result.get('encoding', 'utf-8')
            confidence = result.get('confidence', 0.0)
            
            # Fallback to common encodings if confidence is low
            if confidence < 0.7:
                for fallback in ['utf-8', 'latin1', 'cp1252', 'iso-8859-1']:
                    try:
                        file_content.decode(fallback)
                        return fallback, 0.9
                    except UnicodeDecodeError:
                        continue
            
            return encoding or 'utf-8', confidence
            
        except Exception as e:
            logger.warning(f"Encoding detection failed: {e}")
            return 'utf-8', 0.5
    
    @staticmethod
    def decode_content(file_content: bytes, encoding: str = None) -> str:
        """Decode file content with encoding fallback."""
        if encoding:
            try:
                return file_content.decode(encoding)
            except UnicodeDecodeError:
                pass
        
        # Try multiple encodings
        encodings = ['utf-8', 'utf-8-sig', 'latin1', 'cp1252', 'iso-8859-1']
        
        for enc in encodings:
            try:
                return file_content.decode(enc)
            except UnicodeDecodeError:
                continue
        
        # Last resort - decode with error replacement
        return file_content.decode('utf-8', errors='replace')


class FileFormatDetector:
    """Detect file format from content and filename."""
    
    @staticmethod
    def detect_format(filename: str, content: bytes = None) -> FileFormat:
        """Detect file format from filename and optionally content."""
        # Get extension
        ext = Path(filename).suffix.lower()
        
        # Primary detection by extension
        if ext == '.csv':
            return FileFormat.CSV
        elif ext == '.xlsx':
            return FileFormat.EXCEL_XLSX
        elif ext == '.xls':
            return FileFormat.EXCEL_XLS
        elif ext == '.json':
            return FileFormat.JSON
        
        # Secondary detection by content if available
        if content:
            return FileFormatDetector._detect_by_content(content)
        
        return FileFormat.UNKNOWN
    
    @staticmethod
    def _detect_by_content(content: bytes) -> FileFormat:
        """Detect format by analyzing file content."""
        # Check for Excel signatures
        if content.startswith(b'PK'):  # ZIP-based (XLSX)
            return FileFormat.EXCEL_XLSX
        
        if content.startswith(b'\xd0\xcf\x11\xe0'):  # OLE2 (XLS)
            return FileFormat.EXCEL_XLS
        
        # Try to decode as text for CSV/JSON detection
        try:
            text_content = content.decode('utf-8', errors='ignore')[:1000]
            
            # JSON detection
            text_stripped = text_content.strip()
            if (text_stripped.startswith('{') and text_stripped.endswith('}')) or \
               (text_stripped.startswith('[') and text_stripped.endswith(']')):
                try:
                    json.loads(text_stripped)
                    return FileFormat.JSON
                except json.JSONDecodeError:
                    pass
            
            # CSV detection - look for common delimiters
            if ',' in text_content or ';' in text_content or '\t' in text_content:
                return FileFormat.CSV
                
        except Exception:
            pass
        
        return FileFormat.UNKNOWN


class CSVAnalyzer:
    """Analyze and parse CSV files."""
    
    @staticmethod
    def detect_delimiter(content: str, sample_size: int = 1024) -> str:
        """Detect CSV delimiter."""
        sample = content[:sample_size]
        
        # Common delimiters in order of preference
        delimiters = [',', ';', '\t', '|']
        
        delimiter_scores = {}
        
        for delimiter in delimiters:
            try:
                # Count occurrences in first few lines
                lines = sample.split('\n')[:5]
                counts = []
                
                for line in lines:
                    if line.strip():
                        counts.append(line.count(delimiter))
                
                # Good delimiter should have consistent count across lines
                if counts and max(counts) > 0:
                    consistency = 1.0 - (max(counts) - min(counts)) / max(max(counts), 1)
                    frequency = sum(counts) / len(counts)
                    delimiter_scores[delimiter] = consistency * frequency
                    
            except Exception:
                continue
        
        if delimiter_scores:
            return max(delimiter_scores, key=delimiter_scores.get)
        
        return ','  # Default fallback
    
    @staticmethod
    def detect_has_header(content: str, delimiter: str) -> bool:
        """Detect if CSV has header row."""
        lines = content.split('\n')
        if len(lines) < 2:
            return True  # Assume header if only one line
        
        try:
            reader = csv.reader(lines[:3], delimiter=delimiter)
            rows = list(reader)
            
            if len(rows) < 2:
                return True
            
            header_row = rows[0]
            data_row = rows[1]
            
            # Check if first row has different data types than second
            header_numeric = sum(1 for cell in header_row if cell.strip().replace('.', '').replace('-', '').isdigit())
            data_numeric = sum(1 for cell in data_row if cell.strip().replace('.', '').replace('-', '').isdigit())
            
            # If first row has fewer numbers, likely a header
            return header_numeric < data_numeric
            
        except Exception:
            return True  # Default to assuming header


class ExcelAnalyzer:
    """Analyze and parse Excel files."""
    
    @staticmethod
    def get_sheet_names(file_content: bytes, file_format: FileFormat) -> List[str]:
        """Get list of sheet names from Excel file."""
        try:
            if file_format == FileFormat.EXCEL_XLSX:
                # Use openpyxl for .xlsx
                with io.BytesIO(file_content) as bio:
                    workbook = openpyxl.load_workbook(bio, read_only=True)
                    return workbook.sheetnames
            
            elif file_format == FileFormat.EXCEL_XLS:
                # Use xlrd for .xls
                with io.BytesIO(file_content) as bio:
                    workbook = xlrd.open_workbook(file_contents=bio.read())
                    return workbook.sheet_names()
                    
        except Exception as e:
            logger.error(f"Failed to read Excel sheet names: {e}")
            
        return ['Sheet1']  # Default fallback
    
    @staticmethod
    def estimate_data_range(file_content: bytes, file_format: FileFormat, 
                          sheet_name: str = None) -> Tuple[int, int]:
        """Estimate number of rows and columns with data."""
        try:
            if file_format == FileFormat.EXCEL_XLSX:
                with io.BytesIO(file_content) as bio:
                    workbook = openpyxl.load_workbook(bio, read_only=True)
                    sheet = workbook[sheet_name] if sheet_name else workbook.active
                    
                    max_row = 0
                    max_col = 0
                    
                    for row in sheet.iter_rows():
                        for cell in row:
                            if cell.value is not None:
                                max_row = max(max_row, cell.row)
                                max_col = max(max_col, cell.column)
                    
                    return max_row, max_col
            
            elif file_format == FileFormat.EXCEL_XLS:
                with io.BytesIO(file_content) as bio:
                    workbook = xlrd.open_workbook(file_contents=bio.read())
                    sheet = workbook.sheet_by_name(sheet_name) if sheet_name else workbook.sheet_by_index(0)
                    
                    return sheet.nrows, sheet.ncols
                    
        except Exception as e:
            logger.error(f"Failed to estimate Excel data range: {e}")
            
        return 0, 0


class TempFileManager:
    """Manage temporary files securely."""
    
    def __init__(self, cleanup_on_exit: bool = True):
        self.temp_files: List[str] = []
        self.cleanup_on_exit = cleanup_on_exit
    
    def create_temp_file(self, content: bytes, suffix: str = None) -> str:
        """Create a temporary file with content."""
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
                temp_file.write(content)
                temp_path = temp_file.name
                
            self.temp_files.append(temp_path)
            return temp_path
            
        except Exception as e:
            logger.error(f"Failed to create temp file: {e}")
            raise
    
    def cleanup(self):
        """Clean up all temporary files."""
        for temp_path in self.temp_files:
            try:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
            except Exception as e:
                logger.warning(f"Failed to cleanup temp file {temp_path}: {e}")
        
        self.temp_files.clear()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.cleanup_on_exit:
            self.cleanup()


class MultiFormatParser:
    """Main parser for multiple file formats."""
    
    def __init__(self):
        self.temp_manager = TempFileManager()
    
    def analyze_file(self, file_content: bytes, filename: str) -> FileMetadata:
        """Analyze file and return metadata."""
        # Security validation
        is_safe, security_issues = SecurityValidator.validate_file(file_content, filename)
        
        # Format detection
        file_format = FileFormatDetector.detect_format(filename, file_content)
        
        # Encoding detection
        encoding, _ = EncodingDetector.detect_encoding(file_content)
        
        # MIME type detection
        try:
            if magic:
                mime_type = magic.from_buffer(file_content, mime=True)
            else:
                mime_type = mimetypes.guess_type(filename)[0] or 'unknown'
        except:
            mime_type = mimetypes.guess_type(filename)[0] or 'unknown'
        
        metadata = FileMetadata(
            filename=filename,
            format=file_format,
            size=len(file_content),
            encoding=encoding,
            mime_type=mime_type,
            is_safe=is_safe,
            security_issues=security_issues
        )
        
        # Format-specific analysis
        if file_format in [FileFormat.EXCEL_XLSX, FileFormat.EXCEL_XLS]:
            metadata.sheets = ExcelAnalyzer.get_sheet_names(file_content, file_format)
            if metadata.sheets:
                rows, cols = ExcelAnalyzer.estimate_data_range(file_content, file_format, metadata.sheets[0])
                metadata.estimated_rows = rows
                metadata.estimated_columns = cols
        
        elif file_format == FileFormat.CSV:
            text_content = EncodingDetector.decode_content(file_content, encoding)
            metadata.delimiter = CSVAnalyzer.detect_delimiter(text_content)
            metadata.has_header = CSVAnalyzer.detect_has_header(text_content, metadata.delimiter)
            
            # Estimate rows/columns
            lines = text_content.split('\n')
            metadata.estimated_rows = len([line for line in lines if line.strip()])
            if lines:
                first_line = lines[0].strip()
                if first_line:
                    metadata.estimated_columns = len(first_line.split(metadata.delimiter))
        
        return metadata
    
    def parse_file(self, file_content: bytes, filename: str, 
                  sheet_name: str = None) -> ParsedContent:
        """Parse file content and return structured data."""
        warnings = []
        errors = []
        
        # Analyze file first
        metadata = self.analyze_file(file_content, filename)
        
        if not metadata.is_safe:
            errors.extend(metadata.security_issues)
            return ParsedContent([], [], metadata, warnings, errors)
        
        try:
            if metadata.format == FileFormat.CSV:
                return self._parse_csv(file_content, metadata, warnings, errors)
            
            elif metadata.format in [FileFormat.EXCEL_XLSX, FileFormat.EXCEL_XLS]:
                return self._parse_excel(file_content, metadata, sheet_name, warnings, errors)
            
            elif metadata.format == FileFormat.JSON:
                return self._parse_json(file_content, metadata, warnings, errors)
            
            else:
                errors.append(f"Unsupported file format: {metadata.format}")
                return ParsedContent([], [], metadata, warnings, errors)
                
        except Exception as e:
            errors.append(f"Parsing failed: {str(e)}")
            logger.error(f"File parsing error: {e}")
            return ParsedContent([], [], metadata, warnings, errors)
    
    def _parse_csv(self, file_content: bytes, metadata: FileMetadata, 
                  warnings: List[str], errors: List[str]) -> ParsedContent:
        """Parse CSV file content."""
        text_content = EncodingDetector.decode_content(file_content, metadata.encoding)
        
        try:
            # Use pandas for robust CSV parsing
            df = pd.read_csv(
                io.StringIO(text_content),
                delimiter=metadata.delimiter,
                header=0 if metadata.has_header else None,
                encoding=None,  # Already decoded
                low_memory=False,
                na_filter=False  # Keep empty strings as empty strings
            )
            
            # Convert to list of dictionaries
            data = df.to_dict('records')
            headers = list(df.columns)
            
            return ParsedContent(data, headers, metadata, warnings, errors)
            
        except Exception as e:
            # Fallback to basic CSV reader
            try:
                reader = csv.DictReader(
                    io.StringIO(text_content),
                    delimiter=metadata.delimiter
                )
                data = list(reader)
                headers = list(reader.fieldnames) if reader.fieldnames else []
                
                warnings.append("Used fallback CSV parser")
                return ParsedContent(data, headers, metadata, warnings, errors)
                
            except Exception as e2:
                errors.append(f"CSV parsing failed: {str(e2)}")
                return ParsedContent([], [], metadata, warnings, errors)
    
    def _parse_excel(self, file_content: bytes, metadata: FileMetadata, 
                    sheet_name: str, warnings: List[str], errors: List[str]) -> ParsedContent:
        """Parse Excel file content."""
        try:
            # Use the first sheet if no sheet specified
            if not sheet_name and metadata.sheets:
                sheet_name = metadata.sheets[0]
            
            # Use pandas for Excel parsing
            df = pd.read_excel(
                io.BytesIO(file_content),
                sheet_name=sheet_name,
                header=0,
                na_filter=False
            )
            
            # Convert to list of dictionaries
            data = df.to_dict('records')
            headers = list(df.columns)
            
            return ParsedContent(data, headers, metadata, warnings, errors)
            
        except Exception as e:
            errors.append(f"Excel parsing failed: {str(e)}")
            return ParsedContent([], [], metadata, warnings, errors)
    
    def _parse_json(self, file_content: bytes, metadata: FileMetadata, 
                   warnings: List[str], errors: List[str]) -> ParsedContent:
        """Parse JSON file content."""
        try:
            text_content = EncodingDetector.decode_content(file_content, metadata.encoding)
            json_data = json.loads(text_content)
            
            # Handle different JSON structures
            if isinstance(json_data, list):
                data = json_data
                headers = list(data[0].keys()) if data else []
            
            elif isinstance(json_data, dict):
                # Look for common array keys
                array_keys = ['components', 'parts', 'items', 'data', 'records']
                
                data = None
                for key in array_keys:
                    if key in json_data and isinstance(json_data[key], list):
                        data = json_data[key]
                        break
                
                if data is None:
                    # Treat the dict as a single record
                    data = [json_data]
                
                headers = list(data[0].keys()) if data else []
            
            else:
                errors.append("Invalid JSON structure - expected object or array")
                return ParsedContent([], [], metadata, warnings, errors)
            
            return ParsedContent(data, headers, metadata, warnings, errors)
            
        except json.JSONDecodeError as e:
            errors.append(f"Invalid JSON format: {str(e)}")
            return ParsedContent([], [], metadata, warnings, errors)
    
    def __del__(self):
        """Cleanup temp files on destruction."""
        try:
            self.temp_manager.cleanup()
        except:
            pass