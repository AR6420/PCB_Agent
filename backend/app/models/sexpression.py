"""
Pydantic models representing KiCad S-expression structure.
Defines data structures for schematic elements with proper validation.
"""

from pydantic import BaseModel, Field, validator, root_validator
from typing import List, Dict, Optional, Any, Union, Tuple
from datetime import datetime
from enum import Enum
import uuid
import re


class PaperSize(str, Enum):
    """Standard paper sizes for schematics."""
    A4 = "A4"
    A3 = "A3"
    A2 = "A2"
    A1 = "A1"
    A0 = "A0"
    LETTER = "Letter"
    LEGAL = "Legal"
    TABLOID = "Tabloid"


class PinType(str, Enum):
    """KiCad pin types."""
    INPUT = "input"
    OUTPUT = "output"
    BIDIRECTIONAL = "bidirectional"
    TRISTATE = "tri_state"
    PASSIVE = "passive"
    UNSPECIFIED = "unspecified"
    POWER_IN = "power_in"
    POWER_OUT = "power_out"
    OPEN_COLLECTOR = "open_collector"
    OPEN_EMITTER = "open_emitter"
    NO_CONNECT = "no_connect"


class PinShape(str, Enum):
    """KiCad pin shapes."""
    LINE = "line"
    INVERTED = "inverted"
    CLOCK = "clock"
    INVERTED_CLOCK = "inverted_clock"
    INPUT_LOW = "input_low"
    CLOCK_LOW = "clock_low"
    OUTPUT_LOW = "output_low"
    EDGE_CLOCK_HIGH = "edge_clock_high"
    NON_LOGIC = "non_logic"


class PropertyEffect(BaseModel):
    """Font effects for properties."""
    font_size: float = Field(default=1.27, gt=0, description="Font size in mm")
    thickness: Optional[float] = Field(None, gt=0, description="Font thickness")
    bold: bool = Field(default=False, description="Bold text")
    italic: bool = Field(default=False, description="Italic text")
    hide: bool = Field(default=False, description="Hide property")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "font_size": 1.27,
                "bold": False,
                "hide": False
            }
        }


class Position(BaseModel):
    """2D position with rotation."""
    x: float = Field(..., description="X coordinate in mm")
    y: float = Field(..., description="Y coordinate in mm")
    rotation: float = Field(default=0.0, description="Rotation angle in degrees")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "x": 25.4,
                "y": 50.8,
                "rotation": 0.0
            }
        }
    
    @validator('rotation')
    def normalize_rotation(cls, v):
        """Normalize rotation to 0-359 degrees."""
        return v % 360


class Property(BaseModel):
    """Component or symbol property."""
    name: str = Field(..., description="Property name")
    value: str = Field(..., description="Property value")
    position: Position = Field(..., description="Property position")
    effects: PropertyEffect = Field(default_factory=PropertyEffect, description="Font effects")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "name": "Reference",
                "value": "R1",
                "position": {"x": 0, "y": 0, "rotation": 0},
                "effects": {"font_size": 1.27, "hide": False}
            }
        }
    
    @validator('name')
    def validate_property_name(cls, v):
        """Validate property name."""
        if not v or not isinstance(v, str):
            raise ValueError("Property name cannot be empty")
        
        # Standard KiCad property names
        standard_props = [
            "Reference", "Value", "Footprint", "Datasheet",
            "Manufacturer", "MPN", "Description", "Keywords",
            "ki_keywords", "ki_description", "ki_fp_filters"
        ]
        
        return v.strip()
    
    @validator('value')
    def validate_property_value(cls, v):
        """Validate property value."""
        return str(v).strip() if v is not None else ""


class Pin(BaseModel):
    """Symbol pin definition."""
    number: str = Field(..., description="Pin number")
    name: str = Field(..., description="Pin name")
    position: Position = Field(..., description="Pin position")
    length: float = Field(default=2.54, gt=0, description="Pin length in mm")
    pin_type: PinType = Field(default=PinType.PASSIVE, description="Pin electrical type")
    pin_shape: PinShape = Field(default=PinShape.LINE, description="Pin graphical shape")
    hide_number: bool = Field(default=False, description="Hide pin number")
    hide_name: bool = Field(default=False, description="Hide pin name")
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        schema_extra = {
            "example": {
                "number": "1",
                "name": "VCC",
                "position": {"x": -7.62, "y": 2.54, "rotation": 0},
                "length": 2.54,
                "pin_type": "power_in",
                "pin_shape": "line"
            }
        }
    
    @validator('number')
    def validate_pin_number(cls, v):
        """Validate pin number."""
        if not v or not isinstance(v, str):
            raise ValueError("Pin number cannot be empty")
        return str(v).strip()


class GraphicElement(BaseModel):
    """Base class for graphic elements."""
    stroke_width: float = Field(default=0.254, ge=0, description="Stroke width in mm")
    stroke_type: str = Field(default="default", description="Stroke type")
    fill_type: str = Field(default="none", description="Fill type")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "stroke_width": 0.254,
                "stroke_type": "default",
                "fill_type": "none"
            }
        }


class Rectangle(GraphicElement):
    """Rectangle graphic element."""
    start: Position = Field(..., description="Start position")
    end: Position = Field(..., description="End position")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "start": {"x": -5.08, "y": 5.08, "rotation": 0},
                "end": {"x": 5.08, "y": -5.08, "rotation": 0},
                "stroke_width": 0.254
            }
        }


class Circle(GraphicElement):
    """Circle graphic element."""
    center: Position = Field(..., description="Center position")
    radius: float = Field(..., gt=0, description="Circle radius in mm")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "center": {"x": 0, "y": 0, "rotation": 0},
                "radius": 2.54,
                "stroke_width": 0.254
            }
        }


class Text(GraphicElement):
    """Text graphic element."""
    text: str = Field(..., description="Text content")
    position: Position = Field(..., description="Text position")
    effects: PropertyEffect = Field(default_factory=PropertyEffect, description="Text effects")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "text": "IC1",
                "position": {"x": 0, "y": 0, "rotation": 0},
                "effects": {"font_size": 1.27}
            }
        }


class SymbolDefinition(BaseModel):
    """Symbol definition in library."""
    lib_id: str = Field(..., description="Library symbol identifier")
    in_bom: bool = Field(default=True, description="Include in BOM")
    on_board: bool = Field(default=True, description="Place on board")
    
    # Symbol properties
    properties: List[Property] = Field(default_factory=list, description="Symbol properties")
    
    # Symbol graphics (for each unit)
    rectangles: List[Rectangle] = Field(default_factory=list, description="Rectangle elements")
    circles: List[Circle] = Field(default_factory=list, description="Circle elements")
    texts: List[Text] = Field(default_factory=list, description="Text elements")
    
    # Symbol pins (for each unit)
    pins: List[Pin] = Field(default_factory=list, description="Symbol pins")
    
    # Symbol metadata
    unit_count: int = Field(default=1, ge=1, description="Number of units in symbol")
    units_locked: bool = Field(default=False, description="Units are locked together")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "lib_id": "Device:R",
                "in_bom": True,
                "on_board": True,
                "unit_count": 1,
                "properties": [
                    {
                        "name": "Reference",
                        "value": "R",
                        "position": {"x": 0, "y": 0, "rotation": 0},
                        "effects": {"font_size": 1.27}
                    }
                ]
            }
        }
    
    @validator('lib_id')
    def validate_lib_id(cls, v):
        """Validate library identifier."""
        if not v or not isinstance(v, str):
            raise ValueError("Library ID cannot be empty")
        
        # Should be in format "Library:Symbol"
        if ':' not in v:
            raise ValueError("Library ID must be in format 'Library:Symbol'")
        
        return v.strip()


class SymbolInstance(BaseModel):
    """Instance of a symbol placed in schematic."""
    lib_id: str = Field(..., description="Reference to symbol definition")
    position: Position = Field(..., description="Symbol position")
    unit: int = Field(default=1, ge=1, description="Unit number")
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique identifier")
    
    # Symbol state
    in_bom: bool = Field(default=True, description="Include in BOM")
    on_board: bool = Field(default=True, description="Place on board")
    dnp: bool = Field(default=False, description="Do not populate")
    
    # Instance properties (override symbol defaults)
    properties: List[Property] = Field(default_factory=list, description="Instance properties")
    
    # Mirror and rotation
    mirror_x: bool = Field(default=False, description="Mirror around X axis")
    mirror_y: bool = Field(default=False, description="Mirror around Y axis")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "lib_id": "Device:R",
                "position": {"x": 25.4, "y": 50.8, "rotation": 0},
                "unit": 1,
                "in_bom": True,
                "on_board": True,
                "properties": [
                    {
                        "name": "Reference",
                        "value": "R1",
                        "position": {"x": 25.4, "y": 53.34, "rotation": 0},
                        "effects": {"font_size": 1.27}
                    }
                ]
            }
        }
    
    def get_property(self, name: str) -> Optional[Property]:
        """Get property by name."""
        for prop in self.properties:
            if prop.name == name:
                return prop
        return None
    
    def set_property(self, name: str, value: str, position: Optional[Position] = None):
        """Set or update a property."""
        # Find existing property
        for prop in self.properties:
            if prop.name == name:
                prop.value = value
                if position:
                    prop.position = position
                return
        
        # Create new property
        if not position:
            position = Position(x=self.position.x, y=self.position.y - 2.54)
        
        new_prop = Property(
            name=name,
            value=value,
            position=position
        )
        self.properties.append(new_prop)


class Wire(BaseModel):
    """Wire connection between points."""
    points: List[Position] = Field(..., min_items=2, description="Wire path points")
    stroke_width: float = Field(default=0.0, ge=0, description="Wire width")
    stroke_type: str = Field(default="default", description="Wire style")
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique identifier")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "points": [
                    {"x": 25.4, "y": 50.8, "rotation": 0},
                    {"x": 50.8, "y": 50.8, "rotation": 0}
                ],
                "stroke_width": 0.0
            }
        }


class Junction(BaseModel):
    """Wire junction point."""
    position: Position = Field(..., description="Junction position")
    diameter: float = Field(default=0.0, ge=0, description="Junction diameter")
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique identifier")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "position": {"x": 50.8, "y": 50.8, "rotation": 0},
                "diameter": 0.0
            }
        }


class TitleBlock(BaseModel):
    """Schematic title block information."""
    title: str = Field(default="", description="Schematic title")
    date: str = Field(default="", description="Creation date")
    revision: str = Field(default="1", description="Revision number")
    company: str = Field(default="", description="Company name")
    comment1: str = Field(default="", description="Comment line 1")
    comment2: str = Field(default="", description="Comment line 2")
    comment3: str = Field(default="", description="Comment line 3")
    comment4: str = Field(default="", description="Comment line 4")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "title": "My Project Schematic",
                "date": "2024-01-01",
                "revision": "1.0",
                "company": "ACME Electronics"
            }
        }
    
    @validator('date')
    def validate_date(cls, v):
        """Validate date format."""
        if v:
            try:
                datetime.strptime(v, '%Y-%m-%d')
            except ValueError:
                raise ValueError("Date must be in YYYY-MM-DD format")
        return v


class SchematicHeader(BaseModel):
    """Schematic file header information."""
    version: int = Field(default=20230819, description="KiCad schematic format version")
    generator: str = Field(default="BOM Converter", description="Generator application name")
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()), description="Schematic UUID")
    paper_size: PaperSize = Field(default=PaperSize.A4, description="Paper size")
    
    class Config:
        """Pydantic configuration."""
        use_enum_values = True
        schema_extra = {
            "example": {
                "version": 20230819,
                "generator": "BOM Converter",
                "paper_size": "A4"
            }
        }


class SheetInstance(BaseModel):
    """Sheet instance in hierarchical design."""
    path: str = Field(default="/", description="Hierarchical path")
    page: str = Field(default="1", description="Page number")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "path": "/",
                "page": "1"
            }
        }


class KiCadSchematic(BaseModel):
    """Complete KiCad schematic representation."""
    
    # Header information
    header: SchematicHeader = Field(default_factory=SchematicHeader, description="Schematic header")
    title_block: TitleBlock = Field(default_factory=TitleBlock, description="Title block")
    
    # Symbol library and instances
    lib_symbols: List[SymbolDefinition] = Field(default_factory=list, description="Symbol definitions")
    symbol_instances: List[SymbolInstance] = Field(default_factory=list, description="Placed symbols")
    
    # Connectivity
    wires: List[Wire] = Field(default_factory=list, description="Wire connections")
    junctions: List[Junction] = Field(default_factory=list, description="Wire junctions")
    
    # Sheet management
    sheet_instances: List[SheetInstance] = Field(default_factory=list, description="Sheet instances")
    
    class Config:
        """Pydantic configuration."""
        schema_extra = {
            "example": {
                "header": {
                    "version": 20230819,
                    "generator": "BOM Converter",
                    "paper_size": "A4"
                },
                "title_block": {
                    "title": "Example Schematic",
                    "company": "ACME Corp"
                }
            }
        }
    
    def add_symbol_instance(
        self,
        lib_id: str,
        reference: str,
        value: str,
        position: Position,
        footprint: str = "",
        **kwargs
    ) -> SymbolInstance:
        """Add a symbol instance to the schematic."""
        
        instance = SymbolInstance(
            lib_id=lib_id,
            position=position,
            **kwargs
        )
        
        # Set required properties
        instance.set_property("Reference", reference, Position(
            x=position.x, y=position.y + 3.0, rotation=0
        ))
        instance.set_property("Value", value, Position(
            x=position.x, y=position.y - 3.0, rotation=0
        ))
        
        if footprint:
            instance.set_property("Footprint", footprint, Position(
                x=position.x, y=position.y - 5.0, rotation=0
            ))
        
        self.symbol_instances.append(instance)
        return instance
    
    def get_symbol_by_reference(self, reference: str) -> Optional[SymbolInstance]:
        """Find symbol instance by reference designator."""
        for symbol in self.symbol_instances:
            ref_prop = symbol.get_property("Reference")
            if ref_prop and ref_prop.value == reference:
                return symbol
        return None
    
    def validate_schematic(self) -> List[str]:
        """Validate schematic for common issues."""
        errors = []
        
        # Check for duplicate references
        references = []
        for symbol in self.symbol_instances:
            ref_prop = symbol.get_property("Reference")
            if ref_prop:
                if ref_prop.value in references:
                    errors.append(f"Duplicate reference: {ref_prop.value}")
                else:
                    references.append(ref_prop.value)
        
        # Check for missing required properties
        for symbol in self.symbol_instances:
            if not symbol.get_property("Reference"):
                errors.append(f"Symbol at {symbol.position.x},{symbol.position.y} missing Reference")
            if not symbol.get_property("Value"):
                errors.append(f"Symbol at {symbol.position.x},{symbol.position.y} missing Value")
        
        # Check for undefined symbols
        defined_lib_ids = {sym.lib_id for sym in self.lib_symbols}
        for symbol in self.symbol_instances:
            if symbol.lib_id not in defined_lib_ids:
                errors.append(f"Undefined symbol: {symbol.lib_id}")
        
        return errors
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get schematic statistics."""
        return {
            "total_symbols": len(self.symbol_instances),
            "total_wires": len(self.wires),
            "total_junctions": len(self.junctions),
            "lib_symbols": len(self.lib_symbols),
            "validation_errors": len(self.validate_schematic())
        }