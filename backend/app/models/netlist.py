from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Union, Tuple
from enum import Enum
import uuid

class ComponentType(str, Enum):
    RESISTOR = "resistor"
    CAPACITOR = "capacitor"
    INDUCTOR = "inductor"
    IC = "ic"
    CONNECTOR = "connector"
    TRANSISTOR = "transistor"
    DIODE = "diode"
    LED = "led"
    CRYSTAL = "crystal"
    SWITCH = "switch"
    MICROCONTROLLER = "microcontroller"
    OPAMP = "opamp"
    MOSFET = "mosfet"
    BATTERY = "battery"

class NetType(str, Enum):
    """Advanced net types for professional circuit design"""
    SIGNAL = "signal"
    POWER = "power"
    GROUND = "ground"
    CLOCK = "clock"
    RESET = "reset"
    ANALOG = "analog"
    DIFFERENTIAL_PAIR = "differential_pair"
    HIGH_FREQUENCY = "high_frequency"
    DATA_BUS = "data_bus"
    ADDRESS_BUS = "address_bus"
    I2C_BUS = "i2c_bus"
    SPI_BUS = "spi_bus"
    UART_BUS = "uart_bus"
    USB_BUS = "usb_bus"
    ETHERNET_BUS = "ethernet_bus"
    CAN_BUS = "can_bus"

class BusType(str, Enum):
    """Bus classification for grouped signals"""
    DATA_8BIT = "data_8bit"
    DATA_16BIT = "data_16bit"
    DATA_32BIT = "data_32bit"
    ADDRESS_16BIT = "address_16bit"
    ADDRESS_32BIT = "address_32bit"
    I2C = "i2c"
    SPI = "spi"
    UART = "uart"
    USB_2_0 = "usb_2_0"
    USB_3_0 = "usb_3_0"
    ETHERNET_100M = "ethernet_100m"
    ETHERNET_1G = "ethernet_1g"
    CAN = "can"

class SignalIntegrity(BaseModel):
    """Signal integrity requirements for advanced nets"""
    impedance_ohms: Optional[float] = None
    max_length_mm: Optional[float] = None
    min_trace_width_mm: Optional[float] = None
    differential_impedance_ohms: Optional[float] = None
    skew_tolerance_ps: Optional[float] = None
    via_count_limit: Optional[int] = None
    shield_required: bool = False
    ground_plane_required: bool = False
    matched_length_required: bool = False

class RoutingConstraints(BaseModel):
    """Routing constraints for professional PCB design"""
    min_width_mm: float = 0.1
    max_width_mm: float = 1.0
    min_clearance_mm: float = 0.1
    via_size_mm: float = 0.2
    priority: int = Field(default=1, ge=1, le=10)
    layer_preference: Optional[List[int]] = None
    keep_out_areas: Optional[List[Dict]] = None

class Pin(BaseModel):
    pin_id: str
    pin_number: str
    x: float = Field(..., description="X coordinate relative to component")
    y: float = Field(..., description="Y coordinate relative to component")
    layer: int = Field(default=0, ge=0, le=15)
    net_name: Optional[str] = None
    type: str = "signal"  # signal, power, ground

class Component(BaseModel):
    component_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    reference: str  # e.g., R1, C1, U1
    type: ComponentType
    x: float = Field(..., description="X coordinate on board")
    y: float = Field(..., description="Y coordinate on board")
    rotation: float = Field(default=0.0, ge=0, lt=360)
    pins: List[Pin]
    footprint: str
    value: Optional[str] = None
    package: Optional[str] = None
    layer: int = Field(default=0, description="Component layer (0=top, 1=bottom)")

class Bus(BaseModel):
    """Bus model for grouped signals"""
    bus_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    bus_type: BusType
    width: int = Field(..., description="Bus width in bits")
    signal_names: List[str] = Field(..., description="Individual signal names in bus")
    routing_constraints: RoutingConstraints = Field(default_factory=RoutingConstraints)
    signal_integrity: Optional[SignalIntegrity] = None
    
    # Bus-specific routing properties
    bundle_spacing_mm: float = 0.2
    shield_required: bool = False
    ground_plane_required: bool = True
    matched_length_tolerance_mm: float = 0.1

class DifferentialPair(BaseModel):
    """Differential pair model for high-speed signaling"""
    pair_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    positive_net: str
    negative_net: str
    differential_impedance_ohms: float = 100.0
    coupling_gap_mm: float = 0.1
    trace_width_mm: float = 0.1
    length_matching_tolerance_mm: float = 0.05
    max_via_count: int = 2
    shield_required: bool = False

class AdvancedNet(BaseModel):
    """Enhanced net model with professional PCB design features"""
    net_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    pins: List[str] = Field(..., description="List of pin IDs connected to this net")
    net_type: NetType = NetType.SIGNAL
    routing_constraints: RoutingConstraints = Field(default_factory=RoutingConstraints)
    signal_integrity: Optional[SignalIntegrity] = None
    net_class: str = Field(default="default")
    
    # Bus-specific properties
    is_bus_member: bool = False
    bus_name: Optional[str] = None
    bus_index: Optional[int] = None
    
    # Differential pair properties
    differential_pair_name: Optional[str] = None
    is_positive_signal: Optional[bool] = None  # True for P, False for N
    coupled_net_name: Optional[str] = None
    
    # Hierarchical properties
    parent_net: Optional[str] = None
    child_nets: List[str] = Field(default_factory=list)
    is_tree_root: bool = False

class Net(BaseModel):
    net_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    pins: List[str] = Field(..., description="List of pin IDs connected to this net")
    priority: int = Field(default=1, ge=1, le=10)
    width: float = Field(default=0.1, description="Trace width in mm")
    min_width: float = Field(default=0.1, description="Minimum trace width in mm")
    max_width: float = Field(default=1.0, description="Maximum trace width in mm")
    clearance: float = Field(default=0.1, description="Minimum clearance to other traces")
    via_size: float = Field(default=0.2, description="Via size in mm")
    net_class: str = Field(default="default")

class DesignRules(BaseModel):
    min_trace_width: float = 0.1
    min_via_size: float = 0.2
    min_clearance: float = 0.1
    max_via_aspect_ratio: float = 8.0
    min_drill_size: float = 0.1
    copper_thickness: float = 0.035  # mm

class Layer(BaseModel):
    layer_id: int
    name: str
    type: str  # signal, power, ground, mixed
    thickness: float = 0.035  # mm
    is_copper: bool = True

class BoardDimensions(BaseModel):
    width: float
    height: float
    thickness: float = 1.6  # mm
    origin_x: float = 0.0
    origin_y: float = 0.0

# Schematic-specific models for wire/net representation

class WirePoint(BaseModel):
    """Represents a point in a wire path"""
    x: float = Field(..., description="X coordinate in mm")
    y: float = Field(..., description="Y coordinate in mm")

class Wire(BaseModel):
    """Represents a wire connection in a schematic"""
    wire_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    net_name: str = Field(..., description="Name of the net this wire belongs to")
    points: List[WirePoint] = Field(..., description="List of points defining the wire path")
    width: float = Field(default=0.0, description="Wire width (0 for default)")
    stroke_type: str = Field(default="default", description="Wire stroke type")
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))

class Junction(BaseModel):
    """Represents a junction point where multiple wires meet"""
    junction_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    position: WirePoint = Field(..., description="Junction position")
    diameter: float = Field(default=0.0, description="Junction diameter (0 for default)")
    color: Tuple[int, int, int, int] = Field(default=(0, 0, 0, 0), description="RGBA color")
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))

class NetLabel(BaseModel):
    """Represents a net label for identification"""
    label_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    net_name: str = Field(..., description="Name of the net")
    position: WirePoint = Field(..., description="Label position")
    text_size: float = Field(default=1.27, description="Text size in mm")
    justify: str = Field(default="left bottom", description="Text justification")
    uuid: str = Field(default_factory=lambda: str(uuid.uuid4()))

class SchematicPin(BaseModel):
    """Enhanced pin model for schematic connections"""
    pin_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    component_ref: str = Field(..., description="Component reference (e.g., U1, R1)")
    pin_number: str = Field(..., description="Pin number on component")
    pin_name: str = Field(..., description="Pin name/function")
    position: WirePoint = Field(..., description="Absolute pin position in schematic")
    net_name: Optional[str] = None
    pin_type: str = Field(default="passive", description="Pin type: input, output, bidirectional, power_in, power_out, passive")

class SchematicNet(BaseModel):
    """Enhanced net model for schematic representation with advanced features"""
    net_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str = Field(..., description="Net name")
    wires: List[Wire] = Field(default_factory=list, description="Wires belonging to this net")
    junctions: List[Junction] = Field(default_factory=list, description="Junctions in this net")
    labels: List[NetLabel] = Field(default_factory=list, description="Labels for this net")
    pins: List[str] = Field(default_factory=list, description="Pin IDs connected to this net")
    net_class: str = Field(default="default", description="Net class (power, signal, etc.)")
    is_power_net: bool = Field(default=False, description="Whether this is a power net")
    is_ground_net: bool = Field(default=False, description="Whether this is a ground net")
    
    # Advanced net properties
    net_type: NetType = NetType.SIGNAL
    routing_constraints: RoutingConstraints = Field(default_factory=RoutingConstraints)
    signal_integrity: Optional[SignalIntegrity] = None
    
    # Bus support
    is_bus_member: bool = False
    bus_name: Optional[str] = None
    bus_index: Optional[int] = None
    
    # Differential pair support
    differential_pair_name: Optional[str] = None
    is_positive_signal: Optional[bool] = None
    coupled_net_name: Optional[str] = None
    
    # Hierarchical support
    parent_net: Optional[str] = None
    child_nets: List[str] = Field(default_factory=list)
    is_tree_root: bool = False

class Netlist(BaseModel):
    project_name: str
    version: str = "1.0"
    components: List[Component]
    nets: List[Net]
    board_dimensions: BoardDimensions
    layers: List[Layer]
    layer_count: int = Field(default=2, ge=2, le=16)
    design_rules: DesignRules = Field(default_factory=DesignRules)
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    class Config:
        json_encoders = {
            # Add custom encoders if needed
        }

class SchematicNetlist(BaseModel):
    """Enhanced netlist model specifically for schematic representation with advanced features"""
    project_name: str
    version: str = "1.0"
    components: List[Component]
    schematic_nets: List[SchematicNet] = Field(default_factory=list)
    schematic_pins: List[SchematicPin] = Field(default_factory=list)
    all_wires: List[Wire] = Field(default_factory=list, description="All wires in the schematic")
    all_junctions: List[Junction] = Field(default_factory=list, description="All junctions in the schematic")
    all_labels: List[NetLabel] = Field(default_factory=list, description="All net labels in the schematic")
    
    # Advanced features
    buses: List[Bus] = Field(default_factory=list, description="All buses in the schematic")
    differential_pairs: List[DifferentialPair] = Field(default_factory=list, description="All differential pairs")
    advanced_nets: List[AdvancedNet] = Field(default_factory=list, description="Advanced net definitions")
    
    # Design information
    title: str = Field(default="Untitled", description="Schematic title")
    company: str = Field(default="", description="Company name")
    revision: str = Field(default="1.0", description="Revision number")
    created_at: Optional[str] = None
    updated_at: Optional[str] = None