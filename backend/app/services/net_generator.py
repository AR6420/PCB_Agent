"""
Net Generation Service for KiCad Schematic Wires and Connections

This service generates electrical connections (nets/wires) between components
in a KiCad schematic based on component types and circuit patterns.
"""

import uuid
from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass
import math

try:
    from ..models.netlist import (
        SchematicNetlist, SchematicNet, SchematicPin, Wire, WirePoint, 
        Junction, NetLabel, Component
    )
except ImportError:
    # Fallback for when called from test scripts
    from app.models.netlist import (
        SchematicNetlist, SchematicNet, SchematicPin, Wire, WirePoint, 
        Junction, NetLabel, Component
    )

@dataclass
class ComponentPosition:
    """Component position and dimensions for wire routing"""
    reference: str
    x: float
    y: float
    width: float = 25.4  # Default component width in mm
    height: float = 12.7  # Default component height in mm
    rotation: float = 0.0

@dataclass 
class PinInfo:
    """Pin information for wire routing"""
    component_ref: str
    pin_number: str
    pin_name: str 
    absolute_x: float
    absolute_y: float
    pin_type: str
    net_name: Optional[str] = None

class NetGenerator:
    """Service for generating nets and wires in KiCad schematics with optimized routing"""
    
    def __init__(self):
        self.grid_size = 2.54  # KiCad standard grid in mm
        self.wire_clearance = 5.08  # Minimum wire clearance in mm
        self.power_rail_width = 0.2  # Power rail width in mm (thick)
        self.signal_wire_width = 0.0  # Signal wire width (default)
        self.wire_spacing = 2.54  # Minimum spacing between parallel wires
        self.routing_layers = {
            'power': {'y_offset': 15.24, 'priority': 1},    # Top layer for power
            'ground': {'y_offset': -15.24, 'priority': 1},  # Bottom layer for ground
            'signal': {'y_offset': 0, 'priority': 2}        # Middle layers for signals
        }
        
        # Standard pin layouts for common components
        self.pin_layouts = {
            'resistor': {'1': (-2.54, 0), '2': (2.54, 0)},
            'capacitor': {'1': (-2.54, 0), '2': (2.54, 0)},
            'led': {'1': (-3.81, 0), '2': (3.81, 0)},  # K=1, A=2
            'diode': {'1': (-3.81, 0), '2': (3.81, 0)},
            'inductor': {'1': (-2.54, 0), '2': (2.54, 0)},
            'crystal': {'1': (-2.54, 0), '2': (2.54, 0)},
            'switch': {'1': (-2.54, 0), '2': (2.54, 0)},
            'connector_2pin': {'1': (0, 2.54), '2': (0, 0)},
            'battery': {'1': (0, 2.54), '2': (0, 0)},  # += positive
        }
        
        # Standard microcontroller pin layouts (simplified)
        self.mcu_pin_layouts = {
            'attiny85': {
                '1': (-5.08, -2.54), '2': (5.08, 0), '3': (5.08, -2.54),
                '4': (0, -7.62), '5': (5.08, 2.54), '6': (5.08, 5.08),
                '7': (5.08, 7.62), '8': (0, 7.62)
            },
            'atmega328p': {
                # Simplified 28-pin DIP layout
                '7': (-7.62, 0), '8': (-7.62, 2.54),  # VCC, GND
                '14': (7.62, 5.08), '19': (7.62, 0),  # Digital pins
                '9': (-7.62, -2.54), '10': (-7.62, -5.08),  # Crystal pins
            }
        }
    
    def detect_component_type_from_reference(self, reference: str, value: str = "", description: str = "") -> str:
        """Detect component type from reference designator and value"""
        ref_upper = reference.upper().strip()
        value_lower = value.lower().strip()
        desc_lower = description.lower().strip()
        
        # Check reference designator patterns
        if ref_upper.startswith('R'):
            return 'resistor'
        elif ref_upper.startswith('C'):
            return 'capacitor'
        elif ref_upper.startswith('L'):
            return 'inductor'
        elif ref_upper.startswith('D') and ('led' in value_lower or 'led' in desc_lower):
            return 'led'
        elif ref_upper.startswith('D'):
            return 'diode'
        elif ref_upper.startswith('U') or ref_upper.startswith('IC'):
            if any(mcu in value_lower for mcu in ['atmega', 'attiny', 'stm32', 'esp32']):
                return 'microcontroller'
            return 'ic'
        elif ref_upper.startswith('J'):
            return 'connector'
        elif ref_upper.startswith('SW'):
            return 'switch'
        elif ref_upper.startswith('Y') or ref_upper.startswith('X'):
            return 'crystal'
        elif ref_upper.startswith('BT') or 'battery' in desc_lower:
            return 'battery'
        
        return 'generic'
    
    def get_component_pins(self, component: Component, position: ComponentPosition) -> List[PinInfo]:
        """Get pin information for a component based on its type and position"""
        pins = []
        component_type = self.detect_component_type_from_reference(
            component.reference, 
            getattr(component, 'value', ''),
            ''
        )
        
        # Get pin layout based on component type
        if component_type == 'microcontroller':
            # Check for specific MCU types
            value_lower = getattr(component, 'value', '').lower()
            if 'attiny85' in value_lower:
                pin_layout = self.mcu_pin_layouts.get('attiny85', {})
            elif 'atmega328' in value_lower:
                pin_layout = self.mcu_pin_layouts.get('atmega328p', {})
            else:
                # Default simple 8-pin layout
                pin_layout = self.mcu_pin_layouts.get('attiny85', {})
        else:
            pin_layout = self.pin_layouts.get(component_type, {'1': (-2.54, 0), '2': (2.54, 0)})
        
        # Create pin info for each pin
        for pin_num, (rel_x, rel_y) in pin_layout.items():
            # Calculate absolute position
            abs_x = position.x + rel_x
            abs_y = position.y + rel_y
            
            # Determine pin type and name
            pin_name = self.get_pin_name(component_type, pin_num)
            pin_type = self.get_pin_type(component_type, pin_num, pin_name)
            
            pin_info = PinInfo(
                component_ref=component.reference,
                pin_number=pin_num,
                pin_name=pin_name,
                absolute_x=abs_x,
                absolute_y=abs_y,
                pin_type=pin_type
            )
            pins.append(pin_info)
        
        return pins
    
    def get_pin_name(self, component_type: str, pin_number: str) -> str:
        """Get pin name based on component type and pin number"""
        pin_names = {
            'resistor': {'1': '~', '2': '~'},
            'capacitor': {'1': '~', '2': '~'},
            'led': {'1': 'K', '2': 'A'},  # Cathode, Anode
            'diode': {'1': 'K', '2': 'A'},
            'inductor': {'1': '~', '2': '~'},
            'crystal': {'1': '~', '2': '~'},
            'switch': {'1': '~', '2': '~'},
            'battery': {'1': '+', '2': '-'},
            'microcontroller': {
                '1': 'PB5/RESET', '2': 'PB3/XTAL1', '3': 'PB4/XTAL2',
                '4': 'GND', '5': 'PB0/AREF', '6': 'PB1', '7': 'PB2', '8': 'VCC'
            }
        }
        
        return pin_names.get(component_type, {}).get(pin_number, f'Pin_{pin_number}')
    
    def get_pin_type(self, component_type: str, pin_number: str, pin_name: str) -> str:
        """Determine pin type based on component and pin information"""
        # Power pins
        if pin_name in ['VCC', 'VDD', '+', 'PWR']:
            return 'power_in'
        elif pin_name in ['GND', 'VSS', '-', 'GROUND']:
            return 'power_in'
        
        # Component-specific pin types
        if component_type == 'microcontroller':
            if 'RESET' in pin_name:
                return 'input'
            elif pin_name in ['VCC', 'GND']:
                return 'power_in'
            else:
                return 'bidirectional'
        elif component_type in ['resistor', 'capacitor', 'inductor']:
            return 'passive'
        elif component_type == 'led':
            return 'passive'  # LEDs are typically treated as passive in schematic
        
        return 'passive'
    
    def _create_optimized_power_rail(self, pins: List[PinInfo], net_name: str, is_power: bool = True) -> Tuple[List[Wire], List[Junction]]:
        """Create optimized power/ground rail with professional routing"""
        wires = []
        junctions = []
        
        if not pins:
            return wires, junctions
        
        # Calculate optimal rail placement
        rail_y = self._calculate_optimal_rail_position(pins, is_power)
        
        # Sort pins by X coordinate for ordered routing
        sorted_pins = sorted(pins, key=lambda p: p.absolute_x)
        
        if len(pins) == 1:
            # Single pin: create stub wire
            pin = pins[0]
            stub_wire = Wire(
                net_name=net_name,
                points=[
                    WirePoint(x=pin.absolute_x, y=pin.absolute_y),
                    WirePoint(x=pin.absolute_x, y=rail_y)
                ],
                width=self.power_rail_width
            )
            wires.append(stub_wire)
        else:
            # Multiple pins: create professional power rail
            min_x = min(p.absolute_x for p in pins) - 7.62  # Extra margin
            max_x = max(p.absolute_x for p in pins) + 7.62
            
            # Snap to grid
            min_x = self._snap_to_grid(min_x)
            max_x = self._snap_to_grid(max_x)
            rail_y = self._snap_to_grid(rail_y)
            
            # Main power rail (thick horizontal line)
            main_rail = Wire(
                net_name=net_name,
                points=[
                    WirePoint(x=min_x, y=rail_y),
                    WirePoint(x=max_x, y=rail_y)
                ],
                width=self.power_rail_width
            )
            wires.append(main_rail)
            
            # Connect each pin with Manhattan routing
            for pin in sorted_pins:
                pin_x = self._snap_to_grid(pin.absolute_x)
                
                # Vertical connection from pin to rail
                if abs(pin.absolute_y - rail_y) > 0.1:
                    connect_wire = Wire(
                        net_name=net_name,
                        points=[
                            WirePoint(x=pin_x, y=pin.absolute_y),
                            WirePoint(x=pin_x, y=rail_y)
                        ],
                        width=self.power_rail_width
                    )
                    wires.append(connect_wire)
                    
                    # Add junction at rail intersection
                    junction = Junction(
                        position=WirePoint(x=pin_x, y=rail_y),
                        diameter=0.508  # Larger junction for power nets
                    )
                    junctions.append(junction)
        
        return wires, junctions
    
    def _calculate_optimal_rail_position(self, pins: List[PinInfo], is_power: bool) -> float:
        """Calculate optimal position for power/ground rails"""
        if is_power:
            # Power rails go above components
            base_y = max(p.absolute_y for p in pins) + self.routing_layers['power']['y_offset']
        else:
            # Ground rails go below components
            base_y = min(p.absolute_y for p in pins) + self.routing_layers['ground']['y_offset']
        
        return base_y
    
    def _snap_to_grid(self, coordinate: float) -> float:
        """Snap coordinate to KiCad grid"""
        return round(coordinate / self.grid_size) * self.grid_size
    
    def _calculate_manhattan_route(self, start: WirePoint, end: WirePoint, 
                                   avoid_zones: List[Tuple[float, float, float, float]] = None) -> List[WirePoint]:
        """Calculate Manhattan (L-shaped) route between two points"""
        if avoid_zones is None:
            avoid_zones = []
        
        # Simple L-route: horizontal first, then vertical
        # This can be enhanced with obstacle avoidance
        intermediate = WirePoint(x=end.x, y=start.y)
        
        # Check if we need to avoid obstacles
        route_points = [start, intermediate, end]
        
        # Remove duplicate points
        optimized_route = []
        for i, point in enumerate(route_points):
            if i == 0 or (point.x != route_points[i-1].x or point.y != route_points[i-1].y):
                optimized_route.append(point)
        
        return optimized_route
    
    def _bundle_related_signals(self, signal_nets: List[SchematicNet]) -> List[SchematicNet]:
        """Bundle related signals for cleaner routing"""
        # Group signals by component relationships
        bundled_nets = []
        
        for net in signal_nets:
            # Apply wire bundling logic
            if len(net.wires) > 0:
                # Optimize wire paths to run parallel where possible
                optimized_wires = self._optimize_wire_bundling(net.wires, net.name)
                net.wires = optimized_wires
            
            bundled_nets.append(net)
        
        return bundled_nets
    
    def _optimize_wire_bundling(self, wires: List[Wire], net_name: str) -> List[Wire]:
        """Optimize wire routing for bundling with related signals"""
        optimized_wires = []
        
        for wire in wires:
            if len(wire.points) >= 2:
                # Ensure Manhattan routing (horizontal/vertical only)
                manhattan_points = self._ensure_manhattan_routing(wire.points)
                
                optimized_wire = Wire(
                    net_name=net_name,
                    points=manhattan_points,
                    width=wire.width or self.signal_wire_width
                )
                optimized_wires.append(optimized_wire)
        
        return optimized_wires
    
    def _ensure_manhattan_routing(self, points: List[WirePoint]) -> List[WirePoint]:
        """Ensure all wire segments are horizontal or vertical"""
        if len(points) < 2:
            return points
        
        manhattan_points = [points[0]]  # Start point
        
        for i in range(1, len(points)):
            current = points[i]
            previous = manhattan_points[-1]
            
            # Force Manhattan routing: go horizontal first, then vertical
            if abs(current.x - previous.x) > 0.1 and abs(current.y - previous.y) > 0.1:
                # Need intermediate point
                intermediate = WirePoint(x=current.x, y=previous.y)
                manhattan_points.append(intermediate)
            
            manhattan_points.append(current)
        
        return manhattan_points
    
    def generate_basic_connections(self, pins: List[PinInfo]) -> List[SchematicNet]:
        """Generate basic circuit connections based on component analysis"""
        nets = []
        
        # Group pins by type and function
        power_pins = [p for p in pins if p.pin_type == 'power_in' and p.pin_name in ['VCC', 'VDD', '+']]
        ground_pins = [p for p in pins if p.pin_type == 'power_in' and p.pin_name in ['GND', 'VSS', '-']]
        signal_pins = [p for p in pins if p.pin_type not in ['power_in'] or p.pin_name not in ['VCC', 'VDD', 'GND', 'VSS', '+', '-']]
        
        # Create power net
        if power_pins:
            power_net = self.create_power_net(power_pins, "VCC")
            nets.append(power_net)
        
        # Create ground net
        if ground_pins:
            ground_net = self.create_ground_net(ground_pins, "GND")
            nets.append(ground_net)
        
        # Create optimized signal connections with bundling
        signal_nets = self.create_optimized_signal_connections(signal_pins)
        signal_nets = self._bundle_related_signals(signal_nets)
        nets.extend(signal_nets)
        
        return nets
    
    def create_power_net(self, power_pins: List[PinInfo], net_name: str) -> SchematicNet:
        """Create an optimized power distribution net with professional routing"""
        if not power_pins:
            return SchematicNet(name=net_name, is_power_net=True)
        
        # Create optimized power rail routing
        wires, junctions = self._create_optimized_power_rail(power_pins, net_name, is_power=True)
        
        # Update pin net assignments
        for pin in power_pins:
            pin.net_name = net_name
        
        return SchematicNet(
            name=net_name,
            wires=wires,
            junctions=junctions,
            pins=[pin.component_ref + "_" + pin.pin_number for pin in power_pins],
            is_power_net=True,
            net_class="power"
        )
    
    def create_ground_net(self, ground_pins: List[PinInfo], net_name: str) -> SchematicNet:
        """Create an optimized ground distribution net with professional routing"""
        if not ground_pins:
            return SchematicNet(name=net_name, is_ground_net=True)
        
        # Create optimized ground rail routing
        wires, junctions = self._create_optimized_power_rail(ground_pins, net_name, is_power=False)
        
        # Update pin net assignments
        for pin in ground_pins:
            pin.net_name = net_name
        
        return SchematicNet(
            name=net_name,
            wires=wires,
            junctions=junctions,
            pins=[pin.component_ref + "_" + pin.pin_number for pin in ground_pins],
            is_ground_net=True,
            net_class="power"
        )
    
    def create_optimized_signal_connections(self, signal_pins: List[PinInfo]) -> List[SchematicNet]:
        """Create optimized signal connections with smart routing"""
        nets = []
        
        # Group pins by component type for pattern recognition
        component_groups = {}
        for pin in signal_pins:
            comp_type = self.detect_component_type_from_reference(pin.component_ref)
            if comp_type not in component_groups:
                component_groups[comp_type] = []
            component_groups[comp_type].append(pin)
        
        # Detect and create optimized circuit patterns
        nets.extend(self._detect_optimized_resistor_led_chains(component_groups))
        nets.extend(self._detect_optimized_rc_circuits(component_groups))
        nets.extend(self._detect_crystal_connections(component_groups))
        nets.extend(self._detect_switch_connections(component_groups))
        
        return nets
    
    def detect_resistor_led_chains(self, component_groups: Dict[str, List[PinInfo]]) -> List[SchematicNet]:
        """Detect resistor-LED series chains"""
        nets = []
        
        resistors = component_groups.get('resistor', [])
        leds = component_groups.get('led', [])
        
        if not resistors or not leds:
            return nets
        
        # Simple pairing: connect each resistor to nearest LED
        used_components = set()
        
        for resistor_pin in resistors:
            if resistor_pin.component_ref in used_components:
                continue
                
            # Find nearest LED
            nearest_led = None
            min_distance = float('inf')
            
            for led_pin in leds:
                if led_pin.component_ref in used_components:
                    continue
                    
                distance = math.sqrt(
                    (resistor_pin.absolute_x - led_pin.absolute_x) ** 2 +
                    (resistor_pin.absolute_y - led_pin.absolute_y) ** 2
                )
                
                if distance < min_distance:
                    min_distance = distance
                    nearest_led = led_pin
            
            if nearest_led and min_distance < 50:  # Within reasonable distance
                # Create connection between resistor and LED
                net_name = f"Net_{resistor_pin.component_ref}_{nearest_led.component_ref}"
                
                wire = Wire(
                    net_name=net_name,
                    points=[
                        WirePoint(x=resistor_pin.absolute_x, y=resistor_pin.absolute_y),
                        WirePoint(x=nearest_led.absolute_x, y=nearest_led.absolute_y)
                    ]
                )
                
                net = SchematicNet(
                    name=net_name,
                    wires=[wire],
                    pins=[
                        resistor_pin.component_ref + "_" + resistor_pin.pin_number,
                        nearest_led.component_ref + "_" + nearest_led.pin_number
                    ]
                )
                
                nets.append(net)
                used_components.add(resistor_pin.component_ref)
                used_components.add(nearest_led.component_ref)
        
        return nets
    
    def detect_rc_circuits(self, component_groups: Dict[str, List[PinInfo]]) -> List[SchematicNet]:
        """Detect RC (resistor-capacitor) circuits"""
        nets = []
        
        resistors = component_groups.get('resistor', [])
        capacitors = component_groups.get('capacitor', [])
        
        # Similar logic to resistor-LED chains
        # This is a simplified implementation - can be expanded
        
        return nets
    
    def _detect_optimized_resistor_led_chains(self, component_groups: Dict[str, List[PinInfo]]) -> List[SchematicNet]:
        """Detect resistor-LED chains with optimized Manhattan routing"""
        nets = []
        
        resistors = component_groups.get('resistor', [])
        leds = component_groups.get('led', [])
        
        if not resistors or not leds:
            return nets
        
        used_components = set()
        
        for resistor_pin in resistors:
            if resistor_pin.component_ref in used_components:
                continue
                
            # Find nearest LED with smart proximity
            nearest_led = self._find_nearest_component(resistor_pin, leds, used_components)
            
            if nearest_led:
                # Create optimized Manhattan route
                net_name = f"Net_{resistor_pin.component_ref}_{nearest_led.component_ref}"
                
                # Calculate optimal route points
                route_points = self._calculate_manhattan_route(
                    WirePoint(x=resistor_pin.absolute_x, y=resistor_pin.absolute_y),
                    WirePoint(x=nearest_led.absolute_x, y=nearest_led.absolute_y)
                )
                
                wire = Wire(
                    net_name=net_name,
                    points=route_points,
                    width=self.signal_wire_width
                )
                
                # Add junction if needed
                junctions = []
                if len(route_points) > 2:
                    # Add junction at intermediate point
                    junction = Junction(
                        position=route_points[1],  # Intermediate point
                        diameter=0.254  # Standard junction size
                    )
                    junctions.append(junction)
                
                net = SchematicNet(
                    name=net_name,
                    wires=[wire],
                    junctions=junctions,
                    pins=[
                        resistor_pin.component_ref + "_" + resistor_pin.pin_number,
                        nearest_led.component_ref + "_" + nearest_led.pin_number
                    ]
                )
                
                nets.append(net)
                used_components.add(resistor_pin.component_ref)
                used_components.add(nearest_led.component_ref)
        
        return nets
    
    def _detect_optimized_rc_circuits(self, component_groups: Dict[str, List[PinInfo]]) -> List[SchematicNet]:
        """Detect RC circuits with optimized routing"""
        nets = []
        
        resistors = component_groups.get('resistor', [])
        capacitors = component_groups.get('capacitor', [])
        
        if not resistors or not capacitors:
            return nets
        
        used_components = set()
        
        for resistor_pin in resistors:
            if resistor_pin.component_ref in used_components:
                continue
                
            nearest_cap = self._find_nearest_component(resistor_pin, capacitors, used_components)
            
            if nearest_cap:
                net_name = f"Net_RC_{resistor_pin.component_ref}_{nearest_cap.component_ref}"
                
                # Create optimized route with proper spacing
                route_points = self._calculate_manhattan_route(
                    WirePoint(x=resistor_pin.absolute_x, y=resistor_pin.absolute_y),
                    WirePoint(x=nearest_cap.absolute_x, y=nearest_cap.absolute_y)
                )
                
                wire = Wire(
                    net_name=net_name,
                    points=route_points,
                    width=self.signal_wire_width
                )
                
                net = SchematicNet(
                    name=net_name,
                    wires=[wire],
                    pins=[
                        resistor_pin.component_ref + "_" + resistor_pin.pin_number,
                        nearest_cap.component_ref + "_" + nearest_cap.pin_number
                    ]
                )
                
                nets.append(net)
                used_components.add(resistor_pin.component_ref)
                used_components.add(nearest_cap.component_ref)
        
        return nets
    
    def _detect_crystal_connections(self, component_groups: Dict[str, List[PinInfo]]) -> List[SchematicNet]:
        """Detect crystal oscillator connections with load capacitors"""
        nets = []
        
        crystals = component_groups.get('crystal', [])
        capacitors = component_groups.get('capacitor', [])
        microcontrollers = component_groups.get('microcontroller', [])
        
        if not crystals or not microcontrollers:
            return nets
        
        for crystal_pin in crystals:
            for mcu_pin in microcontrollers:
                # Connect crystal to MCU with short, direct routes
                if 'XTAL' in mcu_pin.pin_name or 'OSC' in mcu_pin.pin_name:
                    net_name = f"Net_XTAL_{crystal_pin.component_ref}_{mcu_pin.component_ref}"
                    
                    # Use direct routing for crystal connections (critical for timing)
                    route_points = [
                        WirePoint(x=crystal_pin.absolute_x, y=crystal_pin.absolute_y),
                        WirePoint(x=mcu_pin.absolute_x, y=mcu_pin.absolute_y)
                    ]
                    
                    wire = Wire(
                        net_name=net_name,
                        points=route_points,
                        width=self.signal_wire_width
                    )
                    
                    net = SchematicNet(
                        name=net_name,
                        wires=[wire],
                        pins=[
                            crystal_pin.component_ref + "_" + crystal_pin.pin_number,
                            mcu_pin.component_ref + "_" + mcu_pin.pin_number
                        ]
                    )
                    
                    nets.append(net)
        
        return nets
    
    def _detect_switch_connections(self, component_groups: Dict[str, List[PinInfo]]) -> List[SchematicNet]:
        """Detect switch connections to digital inputs"""
        nets = []
        
        switches = component_groups.get('switch', [])
        microcontrollers = component_groups.get('microcontroller', [])
        
        if not switches or not microcontrollers:
            return nets
        
        for switch_pin in switches:
            for mcu_pin in microcontrollers:
                # Connect switches to available digital pins
                if ('PB' in mcu_pin.pin_name or 'PD' in mcu_pin.pin_name or 
                    'GPIO' in mcu_pin.pin_name or 'DIO' in mcu_pin.pin_name):
                    
                    net_name = f"Net_SW_{switch_pin.component_ref}_{mcu_pin.component_ref}"
                    
                    route_points = self._calculate_manhattan_route(
                        WirePoint(x=switch_pin.absolute_x, y=switch_pin.absolute_y),
                        WirePoint(x=mcu_pin.absolute_x, y=mcu_pin.absolute_y)
                    )
                    
                    wire = Wire(
                        net_name=net_name,
                        points=route_points,
                        width=self.signal_wire_width
                    )
                    
                    net = SchematicNet(
                        name=net_name,
                        wires=[wire],
                        pins=[
                            switch_pin.component_ref + "_" + switch_pin.pin_number,
                            mcu_pin.component_ref + "_" + mcu_pin.pin_number
                        ]
                    )
                    
                    nets.append(net)
                    break  # One connection per switch
        
        return nets
    
    def _find_nearest_component(self, reference_pin: PinInfo, candidate_pins: List[PinInfo], 
                               used_components: Set[str]) -> Optional[PinInfo]:
        """Find nearest available component pin with smart proximity"""
        nearest_pin = None
        min_distance = float('inf')
        
        for candidate_pin in candidate_pins:
            if candidate_pin.component_ref in used_components:
                continue
                
            # Calculate Manhattan distance (more appropriate for routing)
            manhattan_distance = (abs(reference_pin.absolute_x - candidate_pin.absolute_x) + 
                                abs(reference_pin.absolute_y - candidate_pin.absolute_y))
            
            if manhattan_distance < min_distance:
                min_distance = manhattan_distance
                nearest_pin = candidate_pin
        
        # Only return if within reasonable routing distance
        return nearest_pin if min_distance < 50 else None
    
    def generate_schematic_netlist(self, components: List[Component], 
                                 component_positions: List[ComponentPosition]) -> SchematicNetlist:
        """Generate complete schematic netlist with nets and wires"""
        
        # Create position lookup
        pos_lookup = {pos.reference: pos for pos in component_positions}
        
        # Extract all pins from components
        all_pins = []
        for component in components:
            if component.reference in pos_lookup:
                position = pos_lookup[component.reference]
                pins = self.get_component_pins(component, position)
                all_pins.extend(pins)
        
        # Generate basic connections
        nets = self.generate_basic_connections(all_pins)
        
        # Convert pins to SchematicPin objects
        schematic_pins = []
        for pin in all_pins:
            schematic_pin = SchematicPin(
                component_ref=pin.component_ref,
                pin_number=pin.pin_number,
                pin_name=pin.pin_name,
                position=WirePoint(x=pin.absolute_x, y=pin.absolute_y),
                net_name=pin.net_name,
                pin_type=pin.pin_type
            )
            schematic_pins.append(schematic_pin)
        
        # Collect all wires and junctions
        all_wires = []
        all_junctions = []
        for net in nets:
            all_wires.extend(net.wires)
            all_junctions.extend(net.junctions)
        
        return SchematicNetlist(
            project_name="Generated Schematic",
            components=components,
            schematic_nets=nets,
            schematic_pins=schematic_pins,
            all_wires=all_wires,
            all_junctions=all_junctions
        )