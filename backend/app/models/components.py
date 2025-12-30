from pydantic import BaseModel
from typing import List, Optional, Dict
from enum import Enum

class ComponentCategory(str, Enum):
    PASSIVE = "passive"
    ACTIVE = "active" 
    CONNECTOR = "connector"
    MECHANICAL = "mechanical"

class ComponentLibrary(BaseModel):
    """Component library with footprint information"""
    name: str
    manufacturer: str
    part_number: str
    category: ComponentCategory
    footprint_name: str
    pin_count: int
    package_type: str
    dimensions: Dict[str, float]  # width, height, thickness
    thermal_properties: Optional[Dict[str, float]] = None
    electrical_properties: Optional[Dict[str, float]] = None
