"""
Pydantic models for BOM processing and validation.
Defines data structures for components, files, configuration, and results.
"""

from pydantic import BaseModel, Field, validator, root_validator
from typing import List, Dict, Optional, Any, Union
from datetime import datetime
from enum import Enum
import re
import uuid


class BOMFormat(str, Enum):
    """Supported BOM file formats."""
    CSV = "csv"
    EXCEL = "excel"
    JSON = "json"


class ComponentType(str, Enum):
    """Standard component types based on reference designator prefix."""
    RESISTOR = "R"
    CAPACITOR = "C"
    INDUCTOR = "L"
    DIODE = "D"
    TRANSISTOR = "Q"
    IC = "U"
    CONNECTOR = "J"
    SWITCH = "SW"
    RELAY = "K"
    TRANSFORMER = "T"
    FUSE = "F"
    CRYSTAL = "Y"
    TEST_POINT = "TP"
    JUMPER = "JP"
    OTHER = "OTHER"


class BOMComponent(BaseModel):
    """Represents a single component from BOM data with validation."""
    
    reference: str = Field(..., description="Component reference designator (e.g., R1, U2)")
    value: str = Field(..., description="Component value (e.g., 10K, 100nF)")
    footprint: str = Field(..., description="PCB footprint package name")
    quantity: int = Field(default=1, ge=1, description="Number of components required")
    manufacturer: str = Field(default="", description="Component manufacturer name")
    part_number: str = Field(default="", description="Manufacturer part number")
    description: str = Field(default="", description="Component description")
    datasheet: str = Field(default="", description="URL to component datasheet")
    
    # Derived fields
    component_type: Optional[ComponentType] = Field(None, description="Auto-detected component type")
    unit_price: Optional[float] = Field(None, ge=0, description="Unit price in USD")
    total_price: Optional[float] = Field(None, ge=0, description="Total price (quantity * unit_price)")
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        extra = "forbid"
        schema_extra = {
            "example": {
                "reference": "R1",
                "value": "10K",
                "footprint": "Resistor_SMD:R_0805_2012Metric",
                "quantity": 2,
                "manufacturer": "Yageo",
                "part_number": "RC0805FR-0710KL",
                "description": "10kΩ ±1% 0.125W, 1/8W Chip Resistor 0805",
                "datasheet": "https://www.yageo.com/documents/recent/PYu-RC_Group_51_RoHS_L_11.pdf"
            }
        }
    
    @validator('reference')
    def validate_reference(cls, v):
        """Validate reference designator format."""
        if not v or not isinstance(v, str):
            raise ValueError("Reference designator cannot be empty")
        
        v = v.strip().upper()
        
        # Must start with letters followed by numbers
        if not re.match(r'^[A-Z]+\d+$', v):
            raise ValueError(f"Invalid reference format: {v}. Must be letters followed by numbers (e.g., R1, U10)")
        
        return v
    
    @validator('value')
    def validate_value(cls, v):
        """Validate component value."""
        if not v or not isinstance(v, str):
            raise ValueError("Component value cannot be empty")
        return v.strip()
    
    @validator('footprint')
    def validate_footprint(cls, v):
        """Validate footprint name."""
        if not v or not isinstance(v, str):
            raise ValueError("Footprint cannot be empty")
        return v.strip()
    
    @validator('datasheet')
    def validate_datasheet(cls, v):
        """Validate datasheet URL if provided."""
        if v and isinstance(v, str):
            v = v.strip()
            if v and not (v.startswith('http://') or v.startswith('https://')):
                raise ValueError("Datasheet must be a valid HTTP/HTTPS URL")
        return v or ""
    
    @root_validator(skip_on_failure=True)
    def calculate_derived_fields(cls, values):
        """Calculate derived fields after validation."""
        # Auto-detect component type from reference
        reference = values.get('reference', '')
        if reference:
            prefix = re.match(r'^([A-Z]+)', reference)
            if prefix:
                prefix_str = prefix.group(1)
                try:
                    values['component_type'] = ComponentType(prefix_str)
                except ValueError:
                    values['component_type'] = ComponentType.OTHER
        
        # Calculate total price if unit price is provided
        unit_price = values.get('unit_price')
        quantity = values.get('quantity', 1)
        if unit_price is not None:
            values['total_price'] = unit_price * quantity
        
        return values


class BOMFile(BaseModel):
    """Metadata for uploaded BOM file."""
    
    file_id: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique file identifier")
    filename: str = Field(..., description="Original filename")
    file_format: BOMFormat = Field(..., description="Detected file format")
    file_size: int = Field(..., ge=0, description="File size in bytes")
    upload_time: datetime = Field(default_factory=datetime.now, description="File upload timestamp")
    component_count: int = Field(default=0, ge=0, description="Number of components parsed")
    parsing_errors: List[str] = Field(default_factory=list, description="Parsing error messages")
    parsing_warnings: List[str] = Field(default_factory=list, description="Parsing warning messages")
    
    # File processing status
    status: str = Field(default="uploaded", description="Processing status")
    processed_at: Optional[datetime] = Field(None, description="Processing completion time")
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        schema_extra = {
            "example": {
                "filename": "project_bom.csv",
                "file_format": "csv",
                "file_size": 2048,
                "component_count": 25,
                "status": "processed"
            }
        }
    
    @validator('filename')
    def validate_filename(cls, v):
        """Validate filename."""
        if not v or not isinstance(v, str):
            raise ValueError("Filename cannot be empty")
        
        v = v.strip()
        if not v:
            raise ValueError("Filename cannot be empty")
        
        # Check for valid file extension
        valid_extensions = ['.csv', '.xlsx', '.xls', '.json']
        if not any(v.lower().endswith(ext) for ext in valid_extensions):
            raise ValueError(f"Unsupported file extension. Must be one of: {valid_extensions}")
        
        return v
    
    @validator('status')
    def validate_status(cls, v):
        """Validate processing status."""
        valid_statuses = ['uploaded', 'parsing', 'parsed', 'processing', 'completed', 'failed']
        if v not in valid_statuses:
            raise ValueError(f"Invalid status. Must be one of: {valid_statuses}")
        return v


class SExpressionConfig(BaseModel):
    """Configuration for S-expression generation."""
    
    # Paper and layout settings
    paper_size: str = Field(default="A4", description="Schematic paper size")
    grid_spacing: float = Field(default=2.54, gt=0, description="Grid spacing in mm")
    component_spacing: float = Field(default=12.7, gt=0, description="Component spacing in mm")
    components_per_row: int = Field(default=8, ge=1, description="Components per row in grid layout")
    
    # Starting position
    start_x: float = Field(default=25.4, ge=0, description="Starting X position in mm")
    start_y: float = Field(default=25.4, ge=0, description="Starting Y position in mm")
    
    # Title block information
    title: str = Field(default="Generated Schematic", description="Schematic title")
    company: str = Field(default="", description="Company name")
    revision: str = Field(default="1", description="Schematic revision")
    date: Optional[str] = Field(None, description="Schematic date (auto-generated if not provided)")
    
    # Property inclusion settings
    include_datasheet: bool = Field(default=True, description="Include datasheet properties")
    include_manufacturer: bool = Field(default=True, description="Include manufacturer properties")
    include_part_number: bool = Field(default=True, description="Include part number properties")
    include_description: bool = Field(default=True, description="Include description properties")
    
    # Output options
    generate_lib_table: bool = Field(default=True, description="Generate symbol library table")
    validate_references: bool = Field(default=True, description="Validate reference designators")
    auto_arrange: bool = Field(default=True, description="Auto-arrange components in grid")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "paper_size": "A4",
                "grid_spacing": 2.54,
                "component_spacing": 12.7,
                "components_per_row": 8,
                "title": "My Project Schematic",
                "company": "ACME Electronics",
                "include_datasheet": True,
                "include_manufacturer": True
            }
        }
    
    @validator('paper_size')
    def validate_paper_size(cls, v):
        """Validate paper size."""
        valid_sizes = ['A4', 'A3', 'A2', 'A1', 'A0', 'Letter', 'Legal', 'Tabloid']
        if v not in valid_sizes:
            raise ValueError(f"Invalid paper size. Must be one of: {valid_sizes}")
        return v
    
    @validator('date')
    def validate_date(cls, v):
        """Validate date format if provided."""
        if v:
            try:
                datetime.strptime(v, '%Y-%m-%d')
            except ValueError:
                raise ValueError("Date must be in YYYY-MM-DD format")
        return v


class BOMProcessingResult(BaseModel):
    """Result of BOM processing and S-expression generation."""
    
    # Processing metadata
    job_id: str = Field(..., description="Unique job identifier")
    success: bool = Field(..., description="Whether processing was successful")
    started_at: datetime = Field(..., description="Processing start time")
    completed_at: Optional[datetime] = Field(None, description="Processing completion time")
    
    # Input information
    input_file: BOMFile = Field(..., description="Input BOM file information")
    config: SExpressionConfig = Field(..., description="Configuration used for generation")
    
    # Processing results
    components_processed: int = Field(default=0, ge=0, description="Number of components processed")
    components_failed: int = Field(default=0, ge=0, description="Number of components that failed processing")
    
    # Generated content
    sexpression_content: Optional[str] = Field(None, description="Generated S-expression content")
    lib_table_content: Optional[str] = Field(None, description="Generated library table content")
    
    # Output files
    output_filename: str = Field(..., description="Generated output filename")
    output_file_size: Optional[int] = Field(None, ge=0, description="Output file size in bytes")
    
    # Error and warning tracking
    errors: List[str] = Field(default_factory=list, description="Processing errors")
    warnings: List[str] = Field(default_factory=list, description="Processing warnings")
    
    # Statistics
    processing_time_seconds: Optional[float] = Field(None, ge=0, description="Total processing time")
    component_types: Dict[str, int] = Field(default_factory=dict, description="Count by component type")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "job_id": "550e8400-e29b-41d4-a716-446655440000",
                "success": True,
                "components_processed": 25,
                "components_failed": 0,
                "output_filename": "project_schematic.kicad_sch",
                "processing_time_seconds": 1.5,
                "component_types": {"R": 10, "C": 8, "U": 3, "D": 4}
            }
        }
    
    @root_validator(skip_on_failure=True)
    def calculate_processing_time(cls, values):
        """Calculate processing time if both timestamps are available."""
        started_at = values.get('started_at')
        completed_at = values.get('completed_at')
        
        if started_at and completed_at:
            delta = completed_at - started_at
            values['processing_time_seconds'] = delta.total_seconds()
        
        return values
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate of component processing."""
        total = self.components_processed + self.components_failed
        if total == 0:
            return 0.0
        return self.components_processed / total
    
    @property
    def has_errors(self) -> bool:
        """Check if there are any errors."""
        return len(self.errors) > 0
    
    @property
    def has_warnings(self) -> bool:
        """Check if there are any warnings."""
        return len(self.warnings) > 0


class BOMValidationError(BaseModel):
    """Represents a validation error in BOM data."""
    
    row_number: int = Field(..., ge=1, description="Row number where error occurred")
    field_name: str = Field(..., description="Field name that failed validation")
    error_message: str = Field(..., description="Description of the validation error")
    invalid_value: Optional[str] = Field(None, description="The invalid value that caused the error")
    suggested_fix: Optional[str] = Field(None, description="Suggested fix for the error")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "row_number": 5,
                "field_name": "reference",
                "error_message": "Invalid reference format",
                "invalid_value": "R",
                "suggested_fix": "Reference should include a number (e.g., R1, R2)"
            }
        }


class BOMStatistics(BaseModel):
    """Statistics about processed BOM data."""
    
    total_components: int = Field(..., ge=0, description="Total number of components")
    total_quantity: int = Field(..., ge=0, description="Total quantity of all components")
    unique_values: int = Field(..., ge=0, description="Number of unique component values")
    unique_footprints: int = Field(..., ge=0, description="Number of unique footprints")
    unique_manufacturers: int = Field(..., ge=0, description="Number of unique manufacturers")
    
    # Component type distribution
    component_type_distribution: Dict[ComponentType, int] = Field(
        default_factory=dict, 
        description="Distribution of components by type"
    )
    
    # Cost analysis (if price data available)
    total_cost: Optional[float] = Field(None, ge=0, description="Total BOM cost")
    average_component_cost: Optional[float] = Field(None, ge=0, description="Average cost per component")
    
    # Completeness metrics
    components_with_datasheet: int = Field(default=0, ge=0, description="Components with datasheet URLs")
    components_with_part_number: int = Field(default=0, ge=0, description="Components with part numbers")
    components_with_manufacturer: int = Field(default=0, ge=0, description="Components with manufacturer info")
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        
    @property
    def datasheet_completeness(self) -> float:
        """Calculate percentage of components with datasheets."""
        if self.total_components == 0:
            return 0.0
        return (self.components_with_datasheet / self.total_components) * 100
    
    @property
    def part_number_completeness(self) -> float:
        """Calculate percentage of components with part numbers."""
        if self.total_components == 0:
            return 0.0
        return (self.components_with_part_number / self.total_components) * 100
    
    @property
    def manufacturer_completeness(self) -> float:
        """Calculate percentage of components with manufacturer info."""
        if self.total_components == 0:
            return 0.0
        return (self.components_with_manufacturer / self.total_components) * 100