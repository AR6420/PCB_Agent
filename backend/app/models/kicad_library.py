from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from enum import Enum
from datetime import datetime


class PinType(str, Enum):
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
    NOT_CONNECTED = "not_connected"


class PinShape(str, Enum):
    LINE = "line"
    INVERTED = "inverted"
    CLOCK = "clock"
    INVERTED_CLOCK = "inverted_clock"
    INPUT_LOW = "input_low"
    CLOCK_LOW = "clock_low"
    OUTPUT_LOW = "output_low"
    EDGE_CLOCK_HIGH = "edge_clock_high"
    NON_LOGIC = "non_logic"


class PadType(str, Enum):
    THT = "thru_hole"
    SMD = "smd"
    CONNECT = "connect"
    NPTH = "npth"


class PadShape(str, Enum):
    CIRCLE = "circle"
    RECT = "rect"
    OVAL = "oval"
    TRAPEZOID = "trapezoid"
    ROUNDRECT = "roundrect"
    CUSTOM = "custom"


class ComponentCategory(str, Enum):
    RESISTOR = "resistor"
    CAPACITOR = "capacitor"
    INDUCTOR = "inductor"
    DIODE = "diode"
    TRANSISTOR = "transistor"
    IC = "ic"
    CONNECTOR = "connector"
    SWITCH = "switch"
    RELAY = "relay"
    TRANSFORMER = "transformer"
    CRYSTAL = "crystal"
    FUSE = "fuse"
    LED = "led"
    SENSOR = "sensor"
    POWER = "power"
    MECHANICAL = "mechanical"
    OTHER = "other"


class LibraryType(str, Enum):
    SYMBOL = "symbol"
    FOOTPRINT = "footprint"


class Point(BaseModel):
    x: float
    y: float


class Pin(BaseModel):
    number: str
    name: str
    type: PinType
    shape: PinShape = PinShape.LINE
    position: Point
    length: float
    angle: float = 0.0
    hide: bool = False
    electrical_type: Optional[str] = None
    alternate_names: List[str] = Field(default_factory=list)


class Property(BaseModel):
    name: str
    value: str
    position: Point
    angle: float = 0.0
    size: float = 1.27
    hide: bool = False
    italic: bool = False
    bold: bool = False
    justify: str = "left"


class GraphicsElement(BaseModel):
    type: str
    points: List[Point] = Field(default_factory=list)
    width: float = 0.0
    fill: Optional[str] = None
    stroke: Optional[str] = None


class Symbol(BaseModel):
    name: str
    reference: str
    value: str
    footprint: Optional[str] = None
    datasheet: Optional[str] = None
    description: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    pins: List[Pin] = Field(default_factory=list)
    properties: List[Property] = Field(default_factory=list)
    graphics: List[GraphicsElement] = Field(default_factory=list)
    bounding_box: Optional[Dict[str, Point]] = None
    library_name: str
    category: ComponentCategory = ComponentCategory.OTHER
    aliases: List[str] = Field(default_factory=list)
    extends: Optional[str] = None
    unit_count: int = 1
    units_locked: bool = False
    power_symbol: bool = False
    pin_names_offset: float = 0.508
    pin_numbers_hide: bool = False
    pin_names_hide: bool = False
    in_bom: bool = True
    on_board: bool = True
    fields_autoplaced: bool = True


class Pad(BaseModel):
    number: str
    type: PadType
    shape: PadShape
    position: Point
    size: Point
    angle: float = 0.0
    drill: Optional[float] = None
    drill_shape: Optional[str] = None
    layers: List[str] = Field(default_factory=list)
    net: Optional[str] = None
    solder_mask_margin: Optional[float] = None
    solder_paste_margin: Optional[float] = None
    solder_paste_ratio: Optional[float] = None
    thermal_width: Optional[float] = None
    thermal_gap: Optional[float] = None
    clearance: Optional[float] = None
    zone_connect: Optional[int] = None
    roundrect_rratio: Optional[float] = None
    chamfer_ratio: Optional[float] = None
    chamfer: Optional[str] = None


class Model3D(BaseModel):
    path: str
    offset: Point = Field(default_factory=lambda: Point(x=0, y=0))
    scale: Point = Field(default_factory=lambda: Point(x=1, y=1))
    rotate: Point = Field(default_factory=lambda: Point(x=0, y=0))
    opacity: float = 1.0


class FootprintGraphics(BaseModel):
    type: str
    layer: str
    points: List[Point] = Field(default_factory=list)
    width: float = 0.0
    angle: float = 0.0
    tstamp: Optional[str] = None


class Footprint(BaseModel):
    name: str
    description: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    pads: List[Pad] = Field(default_factory=list)
    graphics: List[FootprintGraphics] = Field(default_factory=list)
    models_3d: List[Model3D] = Field(default_factory=list)
    properties: List[Property] = Field(default_factory=list)
    bounding_box: Optional[Dict[str, Point]] = None
    library_name: str
    category: ComponentCategory = ComponentCategory.OTHER
    tags: List[str] = Field(default_factory=list)
    attributes: Dict[str, Any] = Field(default_factory=dict)
    clearance: Optional[float] = None
    solder_mask_margin: Optional[float] = None
    solder_paste_margin: Optional[float] = None
    solder_paste_ratio: Optional[float] = None
    thermal_width: Optional[float] = None
    thermal_gap: Optional[float] = None
    zone_connect: Optional[int] = None
    autoplace_cost90: Optional[int] = None
    autoplace_cost180: Optional[int] = None


class ComponentMapping(BaseModel):
    symbol_name: str
    footprint_name: str
    confidence: float = 1.0
    mapping_type: str = "exact"
    notes: Optional[str] = None


class LibraryInfo(BaseModel):
    name: str
    type: LibraryType
    version: str
    url: Optional[str] = None
    description: Optional[str] = None
    last_updated: datetime
    symbol_count: int = 0
    footprint_count: int = 0
    file_path: Optional[str] = None
    git_hash: Optional[str] = None
    categories: List[ComponentCategory] = Field(default_factory=list)


class LibrarySearchResult(BaseModel):
    symbols: List[Symbol] = Field(default_factory=list)
    footprints: List[Footprint] = Field(default_factory=list)
    total_count: int = 0
    query: str
    filters: Dict[str, Any] = Field(default_factory=dict)
    suggestions: List[str] = Field(default_factory=list)


class LibraryStats(BaseModel):
    total_symbols: int = 0
    total_footprints: int = 0
    total_mappings: int = 0
    categories: Dict[ComponentCategory, int] = Field(default_factory=dict)
    libraries: Dict[str, LibraryInfo] = Field(default_factory=dict)
    last_update: Optional[datetime] = None


class BOMComponentMatch(BaseModel):
    component_name: str
    matched_symbol: Optional[Symbol] = None
    matched_footprint: Optional[Footprint] = None
    confidence: float = 0.0
    match_reasons: List[str] = Field(default_factory=list)
    alternatives: List[Dict[str, Any]] = Field(default_factory=list)


class LibraryUpdateStatus(BaseModel):
    library_name: str
    status: str
    progress: float = 0.0
    message: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    symbols_processed: int = 0
    footprints_processed: int = 0