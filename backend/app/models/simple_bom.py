"""
Simple BOM data models without complex validation.
Designed for reliability and compatibility with the emergency backend.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime
import uuid

class SimpleComponent:
    """Simple component class without complex validation."""
    
    def __init__(self, **kwargs):
        self.reference = str(kwargs.get('reference', 'U1'))
        self.value = str(kwargs.get('value', ''))
        self.footprint = str(kwargs.get('footprint', ''))
        self.description = str(kwargs.get('description', ''))
        self.manufacturer = str(kwargs.get('manufacturer', ''))
        self.part_number = str(kwargs.get('part_number', ''))
        self.datasheet = str(kwargs.get('datasheet', ''))
        self.quantity = int(kwargs.get('quantity', 1)) if kwargs.get('quantity') else 1
        self.component_type = str(kwargs.get('component_type', 'unknown'))
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'reference': self.reference,
            'value': self.value,
            'footprint': self.footprint,
            'description': self.description,
            'manufacturer': self.manufacturer,
            'part_number': self.part_number,
            'datasheet': self.datasheet,
            'quantity': self.quantity,
            'component_type': self.component_type
        }
    
    def __repr__(self):
        return f"SimpleComponent(reference='{self.reference}', value='{self.value}')"

class SimpleBOMFile:
    """Simple BOM file representation."""
    
    def __init__(self, filename: str, file_content: bytes = None):
        self.file_id = str(uuid.uuid4())
        self.filename = filename
        self.file_size = len(file_content) if file_content else 0
        self.upload_time = datetime.now()
        self.status = "uploaded"
        self.file_type = self._detect_file_type(filename)
    
    def _detect_file_type(self, filename: str) -> str:
        """Detect file type from extension."""
        if filename.lower().endswith('.xlsx'):
            return 'excel'
        elif filename.lower().endswith('.xls'):
            return 'excel_legacy'
        elif filename.lower().endswith('.csv'):
            return 'csv'
        elif filename.lower().endswith('.json'):
            return 'json'
        else:
            return 'unknown'
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'file_id': self.file_id,
            'filename': self.filename,
            'file_size': self.file_size,
            'upload_time': self.upload_time.isoformat(),
            'status': self.status,
            'file_type': self.file_type
        }

class SimpleBOMParseResult:
    """Simple BOM parsing result."""
    
    def __init__(self):
        self.success = True
        self.components: List[SimpleComponent] = []
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.source_file = ""
        self.total_components = 0
    
    def add_component(self, component: SimpleComponent):
        """Add component to result."""
        self.components.append(component)
        self.total_components = len(self.components)
    
    def add_error(self, error: str):
        """Add error message."""
        self.errors.append(error)
        if self.errors:
            self.success = False
    
    def add_warning(self, warning: str):
        """Add warning message."""
        self.warnings.append(warning)
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get component statistics."""
        if not self.components:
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
        
        for comp in self.components:
            # Count component types
            comp_type = comp.component_type or 'unknown'
            type_counts[comp_type] = type_counts.get(comp_type, 0) + 1
            
            # Count quantities
            total_quantity += comp.quantity
            
            # Track manufacturers
            if comp.manufacturer:
                manufacturers.add(comp.manufacturer)
            
            # Count components with datasheets and part numbers
            if comp.datasheet:
                with_datasheet += 1
            if comp.part_number:
                with_part_number += 1
        
        return {
            'total_components': len(self.components),
            'component_types': type_counts,
            'total_quantity': total_quantity,
            'manufacturers': sorted(list(manufacturers)),
            'unique_manufacturers': len(manufacturers),
            'components_with_datasheet': with_datasheet,
            'components_with_part_number': with_part_number
        }
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'success': self.success,
            'components': [comp.to_dict() for comp in self.components],
            'total_components': self.total_components,
            'validation_errors': [],  # Not used in simple model
            'parsing_errors': self.errors,
            'parsing_warnings': self.warnings,
            'statistics': self.get_statistics(),
            'source_file': self.source_file,
            'message': f"Successfully parsed {self.total_components} components" if self.success else "Parsing completed with errors"
        }

class SimpleConversionJob:
    """Simple conversion job representation."""
    
    def __init__(self, filename: str, title: str = "Generated Schematic", 
                 company: str = "PCB Agent", revision: str = "1.0"):
        self.job_id = str(uuid.uuid4())
        self.filename = filename
        self.status = "started"
        self.created_at = datetime.now()
        self.title = title
        self.company = company
        self.revision = revision
        self.output_filename = f"{self._get_base_name(filename)}_schematic.kicad_sch"
        self.components_processed = 0
        self.schematic_content = ""
        self.lib_table_content = ""
        self.errors: List[str] = []
        self.warnings: List[str] = []
    
    def _get_base_name(self, filename: str) -> str:
        """Get base name without extension."""
        try:
            return filename.rsplit('.', 1)[0]
        except (IndexError, AttributeError):
            return "unknown"
    
    def mark_completed(self, schematic_content: str, lib_table_content: str, 
                      components_processed: int):
        """Mark job as completed."""
        self.status = "completed"
        self.schematic_content = schematic_content
        self.lib_table_content = lib_table_content
        self.components_processed = components_processed
    
    def mark_failed(self, error: str):
        """Mark job as failed."""
        self.status = "failed"
        self.errors.append(error)
    
    def add_warning(self, warning: str):
        """Add warning message."""
        self.warnings.append(warning)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'success': self.status == "completed",
            'job_id': self.job_id,
            'status': self.status,
            'schematic_content': self.schematic_content,
            'lib_table_content': self.lib_table_content,
            'filename': self.filename,
            'output_filename': self.output_filename,
            'components_processed': self.components_processed,
            'schematic_size': len(self.schematic_content),
            'lib_table_size': len(self.lib_table_content),
            'parsing_errors': [],  # These come from parse result
            'parsing_warnings': [],  # These come from parse result
            'generation_warnings': self.warnings,
            'settings': {
                'title': self.title,
                'company': self.company,
                'revision': self.revision,
                'paper_size': 'A4'
            },
            'message': f"Successfully generated S-expression from {self.components_processed} components" if self.status == "completed" else f"Job {self.status}",
            'created_at': self.created_at.isoformat()
        }

class SimpleSchematicSettings:
    """Simple schematic generation settings."""
    
    def __init__(self, title: str = "Generated Schematic", company: str = "PCB Agent", 
                 revision: str = "1.0", paper_size: str = "A4"):
        self.title = self._clean_string(title)
        self.company = self._clean_string(company)
        self.revision = self._clean_string(revision)
        self.paper_size = paper_size
        self.date = datetime.now().strftime('%Y-%m-%d')
    
    def _clean_string(self, value: str) -> str:
        """Clean string for safe use."""
        if not value:
            return "Unknown"
        # Remove special characters that might cause issues
        import re
        cleaned = re.sub(r'[^\w\s\-\.]', '', str(value))
        return cleaned.strip()[:50] or "Unknown"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'title': self.title,
            'company': self.company,
            'revision': self.revision,
            'paper_size': self.paper_size,
            'date': self.date
        }

# Utility functions for simple models
def create_simple_component_from_dict(data: Dict[str, Any]) -> SimpleComponent:
    """Create SimpleComponent from dictionary data."""
    return SimpleComponent(**data)

def create_component_list_from_dicts(data_list: List[Dict[str, Any]]) -> List[SimpleComponent]:
    """Create list of SimpleComponents from list of dictionaries."""
    return [create_simple_component_from_dict(data) for data in data_list]

def get_fallback_components() -> List[SimpleComponent]:
    """Get fallback components for emergency situations."""
    return [
        SimpleComponent(
            reference='R1',
            value='10K',
            footprint='Resistor_SMD:R_0805_2012Metric',
            description='Emergency fallback resistor',
            component_type='resistor',
            quantity=1
        ),
        SimpleComponent(
            reference='C1',
            value='100nF',
            footprint='Capacitor_SMD:C_0805_2012Metric',
            description='Emergency fallback capacitor',
            component_type='capacitor',
            quantity=1
        ),
        SimpleComponent(
            reference='U1',
            value='Generic_IC',
            footprint='Package_SO:SOIC-8_3.9x4.9mm_P1.27mm',
            description='Emergency fallback IC',
            component_type='ic',
            quantity=1
        )
    ]

# Response models for API endpoints
class SimpleBOMUploadResponse:
    """Simple BOM upload response."""
    
    def __init__(self, file_id: str, filename: str, file_size: int):
        self.success = True
        self.file_id = file_id
        self.filename = filename
        self.file_size = file_size
        self.upload_time = datetime.now().isoformat()
        self.format = self._detect_format(filename)
        self.message = "File uploaded successfully"
    
    def _detect_format(self, filename: str) -> str:
        """Detect file format."""
        ext = filename.lower().split('.')[-1] if '.' in filename else 'unknown'
        format_map = {
            'xlsx': 'excel',
            'xls': 'excel',
            'csv': 'csv',
            'json': 'json'
        }
        return format_map.get(ext, 'unknown')
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'success': self.success,
            'file_id': self.file_id,
            'filename': self.filename,
            'format': self.format,
            'size': self.file_size,
            'upload_time': self.upload_time,
            'message': self.message
        }

class SimpleServiceStatus:
    """Simple service status."""
    
    def __init__(self, total_jobs: int = 0):
        self.success = True
        self.service = "Simple BOM Processing Service"
        self.status = "healthy"
        self.total_jobs = total_jobs
        self.timestamp = datetime.now().isoformat()
        self.endpoints = [
            "POST /api/v1/bom/upload",
            "POST /api/v1/bom/parse",
            "POST /api/v1/bom/convert",
            "GET /api/v1/bom/status"
        ]
        self.supported_formats = ["CSV", "Excel (.xlsx, .xls)", "JSON"]
        self.message = "Simple BOM processing service is operational"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'success': self.success,
            'service': self.service,
            'status': self.status,
            'total_jobs': self.total_jobs,
            'endpoints_available': self.endpoints,
            'supported_formats': self.supported_formats,
            'message': self.message,
            'timestamp': self.timestamp,
            'simple_models': True
        }

# Factory functions for creating instances
def create_bom_file(filename: str, file_content: bytes = None) -> SimpleBOMFile:
    """Factory function to create SimpleBOMFile."""
    return SimpleBOMFile(filename, file_content)

def create_parse_result() -> SimpleBOMParseResult:
    """Factory function to create SimpleBOMParseResult."""
    return SimpleBOMParseResult()

def create_conversion_job(filename: str, title: str = "Generated Schematic", 
                         company: str = "PCB Agent", revision: str = "1.0") -> SimpleConversionJob:
    """Factory function to create SimpleConversionJob."""
    return SimpleConversionJob(filename, title, company, revision)

def create_schematic_settings(title: str = "Generated Schematic", company: str = "PCB Agent",
                             revision: str = "1.0") -> SimpleSchematicSettings:
    """Factory function to create SimpleSchematicSettings."""
    return SimpleSchematicSettings(title, company, revision)

# Validation functions (simple, non-crashing)
def validate_component_data(data: Dict[str, Any]) -> bool:
    """Simple validation that doesn't crash."""
    try:
        # Just check if basic required fields can be converted to strings
        str(data.get('reference', ''))
        str(data.get('value', ''))
        return True
    except Exception:
        return False

def validate_file_extension(filename: str) -> bool:
    """Validate file extension."""
    if not filename:
        return False
    
    allowed_extensions = ['.csv', '.xlsx', '.xls', '.json']
    file_ext = '.' + filename.lower().split('.')[-1] if '.' in filename else ''
    return file_ext in allowed_extensions

def sanitize_string_input(value: Any) -> str:
    """Sanitize string input safely."""
    try:
        if value is None:
            return ""
        
        result = str(value).strip()
        
        # Replace common problematic values
        if result.lower() in ['nan', 'none', 'null', '']:
            return ""
        
        return result
    except Exception:
        return ""

def safe_int_conversion(value: Any, default: int = 1) -> int:
    """Safely convert value to integer."""
    try:
        if value is None or value == '':
            return default
        return int(float(value))
    except (ValueError, TypeError):
        return default