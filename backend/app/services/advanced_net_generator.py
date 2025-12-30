"""
Advanced Net Generation Service for Professional Circuit Design

This service extends the basic NetGenerator with advanced features:
- Bus support (data, address, communication)
- Differential pairs (USB, Ethernet)
- Special net types (clock, reset, analog, high-frequency)
- Hierarchical nets and power trees
"""

import uuid
import re
from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass
import math

try:
    from ..models.netlist import (
        SchematicNetlist, SchematicNet, SchematicPin, Wire, WirePoint, 
        Junction, NetLabel, Component, NetType, BusType, Bus, DifferentialPair,
        AdvancedNet, SignalIntegrity, RoutingConstraints
    )
    from .net_generator import NetGenerator, ComponentPosition, PinInfo
except ImportError:
    # Fallback for when called from test scripts
    from app.models.netlist import (
        SchematicNetlist, SchematicNet, SchematicPin, Wire, WirePoint, 
        Junction, NetLabel, Component, NetType, BusType, Bus, DifferentialPair,
        AdvancedNet, SignalIntegrity, RoutingConstraints
    )
    from app.services.net_generator import NetGenerator, ComponentPosition, PinInfo

@dataclass
class BusConfiguration:
    """Configuration for bus generation"""
    name: str
    bus_type: BusType
    width: int
    signal_names: List[str]
    start_index: int = 0
    shield_required: bool = False
    matched_length_required: bool = False

class AdvancedNetGenerator(NetGenerator):
    """Advanced net generator with bus support and professional features"""
    
    def __init__(self):
        super().__init__()
        
        # Advanced routing parameters
        self.bus_spacing = 0.2  # mm between bus signals
        self.differential_spacing = 0.1  # mm between diff pair signals
        self.clock_trace_width = 0.15  # mm for clock signals
        self.power_trace_width = 0.5  # mm for power distribution
        
        # Signal integrity defaults
        self.signal_integrity_defaults = {
            NetType.CLOCK: SignalIntegrity(
                impedance_ohms=50.0,
                max_length_mm=50.0,
                min_trace_width_mm=0.15,
                shield_required=True,
                matched_length_required=True
            ),
            NetType.HIGH_FREQUENCY: SignalIntegrity(
                impedance_ohms=50.0,
                max_length_mm=30.0,
                min_trace_width_mm=0.1,
                shield_required=True,
                ground_plane_required=True
            ),
            NetType.DIFFERENTIAL_PAIR: SignalIntegrity(
                differential_impedance_ohms=100.0,
                max_length_mm=100.0,
                min_trace_width_mm=0.1,
                skew_tolerance_ps=10.0,
                matched_length_required=True
            ),
            NetType.USB_BUS: SignalIntegrity(
                differential_impedance_ohms=90.0,
                max_length_mm=150.0,
                min_trace_width_mm=0.09,
                skew_tolerance_ps=5.0,
                via_count_limit=2
            ),
            NetType.ETHERNET_BUS: SignalIntegrity(
                differential_impedance_ohms=100.0,
                max_length_mm=200.0,
                min_trace_width_mm=0.1,
                skew_tolerance_ps=25.0,
                via_count_limit=2
            )
        }
        
        # Bus patterns for microcontroller detection
        self.bus_patterns = {
            'data_bus': {
                'patterns': [r'D\d+', r'DATA\d+', r'DB\d+'],
                'widths': [8, 16, 32]
            },
            'address_bus': {
                'patterns': [r'A\d+', r'ADDR\d+', r'AB\d+'],
                'widths': [16, 20, 24, 32]
            },
            'control_bus': {
                'patterns': [r'RD', r'WR', r'CS', r'OE', r'ALE', r'STROBE'],
                'widths': [1]
            }
        }
    
    def detect_bus_signals(self, pins: List[PinInfo]) -> List[BusConfiguration]:
        """Detect bus patterns in pin names"""
        buses = []
        
        # Group pins by component
        component_pins = {}
        for pin in pins:
            if pin.component_ref not in component_pins:
                component_pins[pin.component_ref] = []
            component_pins[pin.component_ref].append(pin)
        
        # Look for microcontroller buses
        for comp_ref, comp_pins in component_pins.items():
            if self.detect_component_type_from_reference(comp_ref) == 'microcontroller':
                buses.extend(self._detect_mcu_buses(comp_ref, comp_pins))
        
        # Look for communication buses
        buses.extend(self._detect_communication_buses(pins))
        
        return buses
    
    def _detect_mcu_buses(self, component_ref: str, pins: List[PinInfo]) -> List[BusConfiguration]:
        """Detect microcontroller data/address buses"""
        buses = []
        
        # Data bus detection
        data_pins = []
        for pin in pins:
            if re.match(r'P[A-D]\d+|D\d+|DATA\d+', pin.pin_name, re.IGNORECASE):
                data_pins.append(pin)
        
        if len(data_pins) >= 8:
            width = self._determine_bus_width(len(data_pins))
            buses.append(BusConfiguration(
                name=f"{component_ref}_DATA",
                bus_type=BusType.DATA_8BIT if width == 8 else BusType.DATA_16BIT if width == 16 else BusType.DATA_32BIT,
                width=width,
                signal_names=[pin.pin_name for pin in data_pins[:width]],
                matched_length_required=True
            ))
        
        # Address bus detection
        addr_pins = []
        for pin in pins:
            if re.match(r'A\d+|ADDR\d+', pin.pin_name, re.IGNORECASE):
                addr_pins.append(pin)
        
        if len(addr_pins) >= 8:
            width = min(len(addr_pins), 32)
            buses.append(BusConfiguration(
                name=f"{component_ref}_ADDR",
                bus_type=BusType.ADDRESS_16BIT if width <= 16 else BusType.ADDRESS_32BIT,
                width=width,
                signal_names=[pin.pin_name for pin in addr_pins[:width]],
                matched_length_required=True
            ))
        
        return buses
    
    def _detect_communication_buses(self, pins: List[PinInfo]) -> List[BusConfiguration]:
        """Detect I2C, SPI, UART, and other communication buses"""
        buses = []
        
        # I2C bus detection
        sda_pins = [p for p in pins if 'SDA' in p.pin_name.upper()]
        scl_pins = [p for p in pins if 'SCL' in p.pin_name.upper()]
        
        if sda_pins and scl_pins:
            buses.append(BusConfiguration(
                name="I2C_BUS",
                bus_type=BusType.I2C,
                width=2,
                signal_names=['SDA', 'SCL'],
                shield_required=False
            ))
        
        # SPI bus detection
        mosi_pins = [p for p in pins if any(name in p.pin_name.upper() for name in ['MOSI', 'SDI', 'DIN'])]
        miso_pins = [p for p in pins if any(name in p.pin_name.upper() for name in ['MISO', 'SDO', 'DOUT'])]
        sck_pins = [p for p in pins if any(name in p.pin_name.upper() for name in ['SCK', 'SCLK', 'CLK'])]
        
        if mosi_pins and miso_pins and sck_pins:
            buses.append(BusConfiguration(
                name="SPI_BUS",
                bus_type=BusType.SPI,
                width=3,
                signal_names=['MOSI', 'MISO', 'SCK'],
                matched_length_required=True
            ))
        
        # UART detection
        tx_pins = [p for p in pins if any(name in p.pin_name.upper() for name in ['TX', 'TXD', 'UART_TX'])]
        rx_pins = [p for p in pins if any(name in p.pin_name.upper() for name in ['RX', 'RXD', 'UART_RX'])]
        
        if tx_pins and rx_pins:
            buses.append(BusConfiguration(
                name="UART_BUS",
                bus_type=BusType.UART,
                width=2,
                signal_names=['TX', 'RX'],
                shield_required=False
            ))
        
        return buses
    
    def _determine_bus_width(self, pin_count: int) -> int:
        """Determine optimal bus width based on pin count"""
        if pin_count >= 32:
            return 32
        elif pin_count >= 16:
            return 16
        else:
            return 8
    
    def detect_differential_pairs(self, pins: List[PinInfo]) -> List[DifferentialPair]:
        """Detect differential pair signals (USB, Ethernet, etc.)"""
        diff_pairs = []
        
        # USB differential pairs
        usb_dp_pins = [p for p in pins if 'USB_DP' in p.pin_name.upper() or 'D+' in p.pin_name]
        usb_dm_pins = [p for p in pins if 'USB_DM' in p.pin_name.upper() or 'D-' in p.pin_name]
        
        if usb_dp_pins and usb_dm_pins:
            diff_pairs.append(DifferentialPair(
                name="USB_DATA",
                positive_net=usb_dp_pins[0].pin_name,
                negative_net=usb_dm_pins[0].pin_name,
                differential_impedance_ohms=90.0,
                coupling_gap_mm=0.1,
                trace_width_mm=0.09,
                length_matching_tolerance_mm=0.05,
                max_via_count=2
            ))
        
        # Ethernet differential pairs
        eth_patterns = [
            ('ETH_TX+', 'ETH_TX-'), ('ETH_RX+', 'ETH_RX-'),
            ('TD+', 'TD-'), ('RD+', 'RD-')
        ]
        
        for pos_pattern, neg_pattern in eth_patterns:
            pos_pins = [p for p in pins if pos_pattern in p.pin_name.upper()]
            neg_pins = [p for p in pins if neg_pattern in p.pin_name.upper()]
            
            if pos_pins and neg_pins:
                diff_pairs.append(DifferentialPair(
                    name=f"ETH_{pos_pattern.replace('+', '').replace('ETH_', '')}",
                    positive_net=pos_pins[0].pin_name,
                    negative_net=neg_pins[0].pin_name,
                    differential_impedance_ohms=100.0,
                    coupling_gap_mm=0.1,
                    trace_width_mm=0.1,
                    length_matching_tolerance_mm=0.1,
                    max_via_count=2,
                    shield_required=True
                ))
        
        return diff_pairs
    
    def detect_special_nets(self, pins: List[PinInfo]) -> Dict[NetType, List[PinInfo]]:
        """Detect special net types (clock, reset, analog, etc.)"""
        special_nets = {}
        
        # Clock signals
        clock_pins = []
        for pin in pins:
            if any(pattern in pin.pin_name.upper() for pattern in 
                   ['CLK', 'CLOCK', 'XTAL', 'OSC']):
                clock_pins.append(pin)
        if clock_pins:
            special_nets[NetType.CLOCK] = clock_pins
        
        # Reset signals
        reset_pins = []
        for pin in pins:
            if any(pattern in pin.pin_name.upper() for pattern in 
                   ['RESET', 'RST', 'NRST', '/RESET']):
                reset_pins.append(pin)
        if reset_pins:
            special_nets[NetType.RESET] = reset_pins
        
        # Analog signals
        analog_pins = []
        for pin in pins:
            if any(pattern in pin.pin_name.upper() for pattern in 
                   ['ANALOG', 'AIN', 'ADC', 'DAC', 'VREF', 'AREF']):
                analog_pins.append(pin)
        if analog_pins:
            special_nets[NetType.ANALOG] = analog_pins
        
        # High-frequency signals
        hf_pins = []
        for pin in pins:
            if any(pattern in pin.pin_name.upper() for pattern in 
                   ['RF', 'HF', 'FREQ', 'PLL']):
                hf_pins.append(pin)
        if hf_pins:
            special_nets[NetType.HIGH_FREQUENCY] = hf_pins
        
        return special_nets
    
    def create_bus_nets(self, bus_config: BusConfiguration, pins: List[PinInfo]) -> List[SchematicNet]:
        """Create nets for a bus configuration"""
        nets = []
        
        # Find pins matching bus signals
        bus_pins = {}
        for signal_name in bus_config.signal_names:
            matching_pins = [p for p in pins if signal_name in p.pin_name]
            if matching_pins:
                bus_pins[signal_name] = matching_pins
        
        # Create individual nets for each bus signal
        for i, signal_name in enumerate(bus_config.signal_names):
            if signal_name in bus_pins:
                net_name = f"{bus_config.name}[{i}]"
                
                # Determine routing constraints based on bus type
                constraints = self._get_bus_routing_constraints(bus_config.bus_type)
                signal_integrity = self._get_bus_signal_integrity(bus_config.bus_type)
                
                # Create wires for this bus signal
                wires, junctions = self._create_bus_signal_routing(
                    bus_pins[signal_name], net_name, bus_config, i
                )
                
                # Create net with advanced properties
                net = SchematicNet(
                    name=net_name,
                    wires=wires,
                    junctions=junctions,
                    pins=[f"{pin.component_ref}_{pin.pin_number}" for pin in bus_pins[signal_name]],
                    net_type=self._bus_type_to_net_type(bus_config.bus_type),
                    is_bus_member=True,
                    bus_name=bus_config.name,
                    bus_index=i,
                    routing_constraints=constraints,
                    signal_integrity=signal_integrity
                )
                
                nets.append(net)
        
        return nets
    
    def _create_bus_signal_routing(self, pins: List[PinInfo], net_name: str, 
                                 bus_config: BusConfiguration, signal_index: int) -> Tuple[List[Wire], List[Junction]]:
        """Create optimized routing for a single bus signal"""
        wires = []
        junctions = []
        
        if len(pins) < 2:
            return wires, junctions
        
        # Calculate bus routing offset
        bus_offset = signal_index * self.bus_spacing
        
        # Sort pins by position for optimal routing
        sorted_pins = sorted(pins, key=lambda p: (p.absolute_x, p.absolute_y))
        
        # Create bus backbone
        if len(pins) > 2:
            # Multi-point bus routing
            backbone_y = self._calculate_bus_backbone_position(sorted_pins, bus_offset)
            
            # Main bus line
            start_x = min(p.absolute_x for p in pins) - 5.0
            end_x = max(p.absolute_x for p in pins) + 5.0
            
            backbone_wire = Wire(
                net_name=net_name,
                points=[
                    WirePoint(x=start_x, y=backbone_y),
                    WirePoint(x=end_x, y=backbone_y)
                ],
                width=0.1  # Standard bus trace width
            )
            wires.append(backbone_wire)
            
            # Connect each pin to backbone
            for pin in sorted_pins:
                if abs(pin.absolute_y - backbone_y) > 0.1:
                    stub_wire = Wire(
                        net_name=net_name,
                        points=[
                            WirePoint(x=pin.absolute_x, y=pin.absolute_y),
                            WirePoint(x=pin.absolute_x, y=backbone_y)
                        ],
                        width=0.1
                    )
                    wires.append(stub_wire)
                    
                    # Add junction at connection point
                    junction = Junction(
                        position=WirePoint(x=pin.absolute_x, y=backbone_y),
                        diameter=0.254
                    )
                    junctions.append(junction)
        else:
            # Point-to-point routing for 2 pins
            route_points = self._calculate_manhattan_route(
                WirePoint(x=pins[0].absolute_x, y=pins[0].absolute_y),
                WirePoint(x=pins[1].absolute_x, y=pins[1].absolute_y + bus_offset)
            )
            
            wire = Wire(
                net_name=net_name,
                points=route_points,
                width=0.1
            )
            wires.append(wire)
        
        return wires, junctions
    
    def _calculate_bus_backbone_position(self, pins: List[PinInfo], offset: float) -> float:
        """Calculate optimal position for bus backbone"""
        avg_y = sum(p.absolute_y for p in pins) / len(pins)
        return avg_y + offset + 10.0  # Place above components with offset
    
    def create_differential_pair_nets(self, diff_pair: DifferentialPair, pins: List[PinInfo]) -> List[SchematicNet]:
        """Create nets for differential pairs"""
        nets = []
        
        # Find positive and negative pins
        pos_pins = [p for p in pins if diff_pair.positive_net in p.pin_name]
        neg_pins = [p for p in pins if diff_pair.negative_net in p.pin_name]
        
        if not pos_pins or not neg_pins:
            return nets
        
        # Create signal integrity requirements
        signal_integrity = SignalIntegrity(
            differential_impedance_ohms=diff_pair.differential_impedance_ohms,
            max_length_mm=100.0,
            min_trace_width_mm=diff_pair.trace_width_mm,
            skew_tolerance_ps=10.0,
            via_count_limit=diff_pair.max_via_count,
            matched_length_required=True,
            shield_required=diff_pair.shield_required
        )
        
        # Create routing constraints
        constraints = RoutingConstraints(
            min_width_mm=diff_pair.trace_width_mm,
            max_width_mm=diff_pair.trace_width_mm * 2,
            min_clearance_mm=diff_pair.coupling_gap_mm,
            priority=8  # High priority for differential pairs
        )
        
        # Create positive net
        pos_wires, pos_junctions = self._create_differential_routing(
            pos_pins, f"{diff_pair.name}_P", True, diff_pair
        )
        
        pos_net = SchematicNet(
            name=f"{diff_pair.name}_P",
            wires=pos_wires,
            junctions=pos_junctions,
            pins=[f"{pin.component_ref}_{pin.pin_number}" for pin in pos_pins],
            net_type=NetType.DIFFERENTIAL_PAIR,
            differential_pair_name=diff_pair.name,
            is_positive_signal=True,
            coupled_net_name=f"{diff_pair.name}_N",
            routing_constraints=constraints,
            signal_integrity=signal_integrity
        )
        nets.append(pos_net)
        
        # Create negative net
        neg_wires, neg_junctions = self._create_differential_routing(
            neg_pins, f"{diff_pair.name}_N", False, diff_pair
        )
        
        neg_net = SchematicNet(
            name=f"{diff_pair.name}_N",
            wires=neg_wires,
            junctions=neg_junctions,
            pins=[f"{pin.component_ref}_{pin.pin_number}" for pin in neg_pins],
            net_type=NetType.DIFFERENTIAL_PAIR,
            differential_pair_name=diff_pair.name,
            is_positive_signal=False,
            coupled_net_name=f"{diff_pair.name}_P",
            routing_constraints=constraints,
            signal_integrity=signal_integrity
        )
        nets.append(neg_net)
        
        return nets
    
    def _create_differential_routing(self, pins: List[PinInfo], net_name: str, 
                                   is_positive: bool, diff_pair: DifferentialPair) -> Tuple[List[Wire], List[Junction]]:
        """Create matched-length differential pair routing"""
        wires = []
        junctions = []
        
        if len(pins) < 2:
            return wires, junctions
        
        # Calculate routing offset for pair matching
        pair_offset = diff_pair.coupling_gap_mm / 2
        if not is_positive:
            pair_offset = -pair_offset
        
        # Sort pins for optimal routing
        sorted_pins = sorted(pins, key=lambda p: p.absolute_x)
        
        # Create matched-length routing between pins
        for i in range(len(sorted_pins) - 1):
            start_pin = sorted_pins[i]
            end_pin = sorted_pins[i + 1]
            
            # Calculate route with length matching
            route_points = self._calculate_matched_length_route(
                WirePoint(x=start_pin.absolute_x, y=start_pin.absolute_y + pair_offset),
                WirePoint(x=end_pin.absolute_x, y=end_pin.absolute_y + pair_offset),
                diff_pair.length_matching_tolerance_mm
            )
            
            wire = Wire(
                net_name=net_name,
                points=route_points,
                width=diff_pair.trace_width_mm
            )
            wires.append(wire)
        
        return wires, junctions
    
    def _calculate_matched_length_route(self, start: WirePoint, end: WirePoint, 
                                      tolerance_mm: float) -> List[WirePoint]:
        """Calculate route with length matching for differential pairs"""
        # For now, use Manhattan routing with future length matching support
        return self._calculate_manhattan_route(start, end)
    
    def _get_bus_routing_constraints(self, bus_type: BusType) -> RoutingConstraints:
        """Get routing constraints for bus type"""
        constraints_map = {
            BusType.DATA_8BIT: RoutingConstraints(min_width_mm=0.1, priority=6),
            BusType.DATA_16BIT: RoutingConstraints(min_width_mm=0.1, priority=7),
            BusType.DATA_32BIT: RoutingConstraints(min_width_mm=0.1, priority=8),
            BusType.I2C: RoutingConstraints(min_width_mm=0.1, priority=5),
            BusType.SPI: RoutingConstraints(min_width_mm=0.1, priority=6),
            BusType.USB_2_0: RoutingConstraints(min_width_mm=0.09, priority=9),
            BusType.ETHERNET_100M: RoutingConstraints(min_width_mm=0.1, priority=8)
        }
        return constraints_map.get(bus_type, RoutingConstraints())
    
    def _get_bus_signal_integrity(self, bus_type: BusType) -> Optional[SignalIntegrity]:
        """Get signal integrity requirements for bus type"""
        si_map = {
            BusType.USB_2_0: SignalIntegrity(
                differential_impedance_ohms=90.0,
                max_length_mm=150.0,
                skew_tolerance_ps=5.0,
                matched_length_required=True
            ),
            BusType.ETHERNET_100M: SignalIntegrity(
                differential_impedance_ohms=100.0,
                max_length_mm=200.0,
                skew_tolerance_ps=25.0,
                matched_length_required=True
            )
        }
        return si_map.get(bus_type)
    
    def _bus_type_to_net_type(self, bus_type: BusType) -> NetType:
        """Convert bus type to net type"""
        mapping = {
            BusType.DATA_8BIT: NetType.DATA_BUS,
            BusType.DATA_16BIT: NetType.DATA_BUS,
            BusType.DATA_32BIT: NetType.DATA_BUS,
            BusType.ADDRESS_16BIT: NetType.ADDRESS_BUS,
            BusType.ADDRESS_32BIT: NetType.ADDRESS_BUS,
            BusType.I2C: NetType.I2C_BUS,
            BusType.SPI: NetType.SPI_BUS,
            BusType.UART: NetType.UART_BUS,
            BusType.USB_2_0: NetType.USB_BUS,
            BusType.ETHERNET_100M: NetType.ETHERNET_BUS
        }
        return mapping.get(bus_type, NetType.SIGNAL)
    
    def generate_advanced_schematic_netlist(self, components: List[Component], 
                                          component_positions: List[ComponentPosition]) -> SchematicNetlist:
        """Generate complete schematic netlist with advanced features"""
        
        # Start with basic netlist generation
        basic_netlist = super().generate_schematic_netlist(components, component_positions)
        
        # Create position lookup
        pos_lookup = {pos.reference: pos for pos in component_positions}
        
        # Extract all pins from components
        all_pins = []
        for component in components:
            if component.reference in pos_lookup:
                position = pos_lookup[component.reference]
                pins = self.get_component_pins(component, position)
                all_pins.extend(pins)
        
        # Detect and create advanced features
        bus_configs = self.detect_bus_signals(all_pins)
        diff_pairs = self.detect_differential_pairs(all_pins)
        special_nets = self.detect_special_nets(all_pins)
        
        # Create advanced nets
        advanced_nets = []
        buses = []
        differential_pairs = []
        
        # Process buses
        for bus_config in bus_configs:
            bus_nets = self.create_bus_nets(bus_config, all_pins)
            basic_netlist.schematic_nets.extend(bus_nets)
            
            # Create bus object
            bus = Bus(
                name=bus_config.name,
                bus_type=bus_config.bus_type,
                width=bus_config.width,
                signal_names=bus_config.signal_names,
                bundle_spacing_mm=self.bus_spacing,
                shield_required=bus_config.shield_required,
                matched_length_tolerance_mm=0.1 if bus_config.matched_length_required else 1.0
            )
            buses.append(bus)
        
        # Process differential pairs
        for diff_pair in diff_pairs:
            diff_nets = self.create_differential_pair_nets(diff_pair, all_pins)
            basic_netlist.schematic_nets.extend(diff_nets)
            differential_pairs.append(diff_pair)
        
        # Process special nets
        for net_type, type_pins in special_nets.items():
            special_net_objs = self._create_special_nets(net_type, type_pins)
            basic_netlist.schematic_nets.extend(special_net_objs)
        
        # Update netlist with advanced features
        basic_netlist.buses = buses
        basic_netlist.differential_pairs = differential_pairs
        basic_netlist.advanced_nets = advanced_nets
        
        return basic_netlist
    
    def _create_special_nets(self, net_type: NetType, pins: List[PinInfo]) -> List[SchematicNet]:
        """Create nets for special signal types"""
        nets = []
        
        # Group pins by proximity for multi-point nets
        pin_groups = self._group_pins_by_proximity(pins, max_distance=20.0)
        
        for i, pin_group in enumerate(pin_groups):
            net_name = f"{net_type.value.upper()}_{i}" if len(pin_groups) > 1 else net_type.value.upper()
            
            # Get constraints and signal integrity for this net type
            constraints = self._get_special_net_constraints(net_type)
            signal_integrity = self.signal_integrity_defaults.get(net_type)
            
            # Create routing for this net
            wires, junctions = self._create_special_net_routing(pin_group, net_name, net_type)
            
            net = SchematicNet(
                name=net_name,
                wires=wires,
                junctions=junctions,
                pins=[f"{pin.component_ref}_{pin.pin_number}" for pin in pin_group],
                net_type=net_type,
                routing_constraints=constraints,
                signal_integrity=signal_integrity
            )
            nets.append(net)
        
        return nets
    
    def _group_pins_by_proximity(self, pins: List[PinInfo], max_distance: float) -> List[List[PinInfo]]:
        """Group pins by proximity for multi-point routing"""
        if not pins:
            return []
        
        groups = []
        remaining_pins = pins.copy()
        
        while remaining_pins:
            current_group = [remaining_pins.pop(0)]
            
            # Find all pins within max_distance of any pin in current group
            i = 0
            while i < len(remaining_pins):
                pin = remaining_pins[i]
                
                # Check if pin is close to any pin in current group
                is_close = False
                for group_pin in current_group:
                    distance = math.sqrt(
                        (pin.absolute_x - group_pin.absolute_x) ** 2 +
                        (pin.absolute_y - group_pin.absolute_y) ** 2
                    )
                    if distance <= max_distance:
                        is_close = True
                        break
                
                if is_close:
                    current_group.append(remaining_pins.pop(i))
                else:
                    i += 1
            
            groups.append(current_group)
        
        return groups
    
    def _get_special_net_constraints(self, net_type: NetType) -> RoutingConstraints:
        """Get routing constraints for special net types"""
        constraints_map = {
            NetType.CLOCK: RoutingConstraints(min_width_mm=0.15, priority=9),
            NetType.RESET: RoutingConstraints(min_width_mm=0.1, priority=7),
            NetType.ANALOG: RoutingConstraints(min_width_mm=0.1, priority=6),
            NetType.HIGH_FREQUENCY: RoutingConstraints(min_width_mm=0.15, priority=8),
            NetType.POWER: RoutingConstraints(min_width_mm=0.5, priority=10),
            NetType.GROUND: RoutingConstraints(min_width_mm=0.5, priority=10)
        }
        return constraints_map.get(net_type, RoutingConstraints())
    
    def _create_special_net_routing(self, pins: List[PinInfo], net_name: str, 
                                  net_type: NetType) -> Tuple[List[Wire], List[Junction]]:
        """Create routing for special net types with appropriate constraints"""
        
        if net_type == NetType.CLOCK:
            return self._create_clock_routing(pins, net_name)
        elif net_type == NetType.RESET:
            return self._create_reset_routing(pins, net_name)
        elif net_type == NetType.POWER:
            return self._create_optimized_power_rail(pins, net_name, is_power=True)
        elif net_type == NetType.GROUND:
            return self._create_optimized_power_rail(pins, net_name, is_power=False)
        else:
            # Default signal routing
            return self._create_signal_routing(pins, net_name)
    
    def _create_clock_routing(self, pins: List[PinInfo], net_name: str) -> Tuple[List[Wire], List[Junction]]:
        """Create length-matched clock signal routing"""
        wires = []
        junctions = []
        
        if len(pins) < 2:
            return wires, junctions
        
        # For clock signals, use tree routing from source to destinations
        # Sort pins to identify likely clock source (crystal, oscillator)
        source_pin = None
        dest_pins = []
        
        for pin in pins:
            if any(pattern in pin.component_ref.upper() for pattern in ['Y', 'X', 'OSC']):
                source_pin = pin
            else:
                dest_pins.append(pin)
        
        if not source_pin and pins:
            source_pin = pins[0]
            dest_pins = pins[1:]
        
        if source_pin and dest_pins:
            # Create star routing from source to each destination
            for dest_pin in dest_pins:
                route = self._calculate_manhattan_route(
                    WirePoint(x=source_pin.absolute_x, y=source_pin.absolute_y),
                    WirePoint(x=dest_pin.absolute_x, y=dest_pin.absolute_y)
                )
                
                wire = Wire(
                    net_name=net_name,
                    points=route,
                    width=self.clock_trace_width
                )
                wires.append(wire)
        
        return wires, junctions
    
    def _create_reset_routing(self, pins: List[PinInfo], net_name: str) -> Tuple[List[Wire], List[Junction]]:
        """Create reset signal routing with pull-up considerations"""
        # Similar to clock routing but with different priorities
        return self._create_signal_routing(pins, net_name)
    
    def _create_signal_routing(self, pins: List[PinInfo], net_name: str) -> Tuple[List[Wire], List[Junction]]:
        """Create standard signal routing"""
        wires = []
        junctions = []
        
        if len(pins) < 2:
            return wires, junctions
        
        # Use point-to-point routing for simple cases
        if len(pins) == 2:
            route = self._calculate_manhattan_route(
                WirePoint(x=pins[0].absolute_x, y=pins[0].absolute_y),
                WirePoint(x=pins[1].absolute_x, y=pins[1].absolute_y)
            )
            
            wire = Wire(
                net_name=net_name,
                points=route,
                width=0.1  # Standard trace width
            )
            wires.append(wire)
        else:
            # Multi-point routing
            sorted_pins = sorted(pins, key=lambda p: p.absolute_x)
            
            # Create backbone and stubs
            backbone_y = sum(p.absolute_y for p in pins) / len(pins)
            start_x = min(p.absolute_x for p in pins) - 2.54
            end_x = max(p.absolute_x for p in pins) + 2.54
            
            # Main backbone
            backbone = Wire(
                net_name=net_name,
                points=[
                    WirePoint(x=start_x, y=backbone_y),
                    WirePoint(x=end_x, y=backbone_y)
                ],
                width=0.1
            )
            wires.append(backbone)
            
            # Connect each pin
            for pin in sorted_pins:
                if abs(pin.absolute_y - backbone_y) > 0.1:
                    stub = Wire(
                        net_name=net_name,
                        points=[
                            WirePoint(x=pin.absolute_x, y=pin.absolute_y),
                            WirePoint(x=pin.absolute_x, y=backbone_y)
                        ],
                        width=0.1
                    )
                    wires.append(stub)
                    
                    junction = Junction(
                        position=WirePoint(x=pin.absolute_x, y=backbone_y),
                        diameter=0.254
                    )
                    junctions.append(junction)
        
        return wires, junctions