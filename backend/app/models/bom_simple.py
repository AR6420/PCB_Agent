"""
Simple BOM models with minimal validation to prevent crashes.
Basic data structures for BOM processing without complex validation.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime


class SimpleComponent:
    """Basic component class with no validation that could fail."""
    
    def __init__(self, **kwargs):
        self.reference = kwargs.get('reference', 'Unknown')
        self.value = kwargs.get('value', '')
        self.footprint = kwargs.get('footprint', 'Unknown')
        self.quantity = kwargs.get('quantity', 1)
        self.manufacturer = kwargs.get('manufacturer', '')
        self.part_number = kwargs.get('part_number', '')
        self.description = kwargs.get('description', '')
        self.datasheet = kwargs.get('datasheet', '')
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'reference': self.reference,
            'value': self.value,
            'footprint': self.footprint,
            'quantity': self.quantity,
            'manufacturer': self.manufacturer,
            'part_number': self.part_number,
            'description': self.description,
            'datasheet': self.datasheet
        }


class SimpleBOMResponse:
    """Basic response model for BOM operations."""
    
    def __init__(self, success: bool = True, message: str = "Success"):
        self.success = success
        self.message = message
        self.timestamp = datetime.now().isoformat()
        self.data = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'success': self.success,
            'message': self.message,
            'timestamp': self.timestamp,
            'data': self.data
        }


class SimpleUploadResponse(SimpleBOMResponse):
    """Response for file upload."""
    
    def __init__(self, filename: str = "unknown.csv"):
        super().__init__(message="File uploaded successfully")
        self.data = {
            'filename': filename,
            'file_id': f"upload_{int(datetime.now().timestamp())}",
            'size': 0,
            'format': 'csv'
        }


class SimpleParseResponse(SimpleBOMResponse):
    """Response for BOM parsing."""
    
    def __init__(self, components: List[SimpleComponent] = None):
        super().__init__(message="BOM parsed successfully")
        if components is None:
            components = []
        self.data = {
            'components': [comp.to_dict() for comp in components],
            'total_components': len(components),
            'parsing_errors': [],
            'parsing_warnings': []
        }


class SimpleConvertResponse(SimpleBOMResponse):
    """Response for S-expression conversion."""
    
    def __init__(self, schematic_content: str = "", components_count: int = 0):
        super().__init__(message="BOM converted to S-expression successfully")
        self.data = {
            'schematic_content': schematic_content,
            'components_processed': components_count,
            'schematic_size': len(schematic_content),
            'output_filename': 'schematic.kicad_sch',
            'generation_warnings': []
        }