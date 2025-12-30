import { 
  Netlist, 
  Component, 
  ComponentType, 
  Net, 
  Layer, 
  Pin, 
  BoardDimensions, 
  DesignRules,
  Route
} from '../types/netlist';

// Sample pins for components
const createResistorPins = (componentId: string, baseX: number, baseY: number): Pin[] => [
  {
    pin_id: `${componentId}_pin_1`,
    pin_number: '1',
    x: baseX - 10,
    y: baseY,
    layer: 0,
    net_name: undefined,
    type: 'signal'
  },
  {
    pin_id: `${componentId}_pin_2`,
    pin_number: '2',
    x: baseX + 10,
    y: baseY,
    layer: 0,
    net_name: undefined,
    type: 'signal'
  }
];

const createCapacitorPins = (componentId: string, baseX: number, baseY: number): Pin[] => [
  {
    pin_id: `${componentId}_pin_1`,
    pin_number: '1',
    x: baseX - 8,
    y: baseY,
    layer: 0,
    net_name: undefined,
    type: 'signal'
  },
  {
    pin_id: `${componentId}_pin_2`,
    pin_number: '2',
    x: baseX + 8,
    y: baseY,
    layer: 0,
    net_name: undefined,
    type: 'signal'
  }
];

const createICPins = (componentId: string, baseX: number, baseY: number): Pin[] => {
  const pins: Pin[] = [];
  // 8-pin IC (4 pins per side)
  for (let i = 1; i <= 4; i++) {
    // Left side pins
    pins.push({
      pin_id: `${componentId}_pin_${i}`,
      pin_number: i.toString(),
      x: baseX - 15,
      y: baseY - 15 + (i - 1) * 10,
      layer: 0,
      net_name: undefined,
      type: i === 4 ? 'power' : 'signal'
    });
    
    // Right side pins
    pins.push({
      pin_id: `${componentId}_pin_${i + 4}`,
      pin_number: (i + 4).toString(),
      x: baseX + 15,
      y: baseY + 15 - (i - 1) * 10,
      layer: 0,
      net_name: undefined,
      type: i === 1 ? 'ground' : 'signal'
    });
  }
  return pins;
};

const createLEDPins = (componentId: string, baseX: number, baseY: number): Pin[] => [
  {
    pin_id: `${componentId}_pin_anode`,
    pin_number: 'A',
    x: baseX - 6,
    y: baseY,
    layer: 0,
    net_name: undefined,
    type: 'signal'
  },
  {
    pin_id: `${componentId}_pin_cathode`,
    pin_number: 'K',
    x: baseX + 6,
    y: baseY,
    layer: 0,
    net_name: undefined,
    type: 'signal'
  }
];

// Sample board layers
const sampleLayers: Layer[] = [
  {
    layer_id: 0,
    name: 'Top Copper',
    type: 'signal',
    thickness: 0.035,
    is_copper: true,
    color: '#00FFFF',
    visible: true
  },
  {
    layer_id: 1,
    name: 'Ground Plane',
    type: 'ground',
    thickness: 0.035,
    is_copper: true,
    color: '#00FF00',
    visible: true
  },
  {
    layer_id: 2,
    name: 'Power Plane',
    type: 'power',
    thickness: 0.035,
    is_copper: true,
    color: '#FF0000',
    visible: true
  },
  {
    layer_id: 3,
    name: 'Bottom Copper',
    type: 'signal',
    thickness: 0.035,
    is_copper: true,
    color: '#FFFF00',
    visible: true
  }
];

// Sample components
const sampleComponents: Component[] = [
  {
    component_id: 'R1_id',
    name: 'R1',
    reference: 'R1',
    type: ComponentType.RESISTOR,
    x: 100,
    y: 100,
    rotation: 0,
    pins: createResistorPins('R1_id', 100, 100),
    footprint: '0805',
    value: '10kΩ',
    package: '0805',
    layer: 0
  },
  {
    component_id: 'R2_id',
    name: 'R2',
    reference: 'R2',
    type: ComponentType.RESISTOR,
    x: 200,
    y: 100,
    rotation: 0,
    pins: createResistorPins('R2_id', 200, 100),
    footprint: '0805',
    value: '1kΩ',
    package: '0805',
    layer: 0
  },
  {
    component_id: 'C1_id',
    name: 'C1',
    reference: 'C1',
    type: ComponentType.CAPACITOR,
    x: 300,
    y: 100,
    rotation: 0,
    pins: createCapacitorPins('C1_id', 300, 100),
    footprint: '0603',
    value: '100nF',
    package: '0603',
    layer: 0
  },
  {
    component_id: 'C2_id',
    name: 'C2',
    reference: 'C2',
    type: ComponentType.CAPACITOR,
    x: 400,
    y: 100,
    rotation: 90,
    pins: createCapacitorPins('C2_id', 400, 100),
    footprint: '0603',
    value: '10µF',
    package: '0603',
    layer: 0
  },
  {
    component_id: 'U1_id',
    name: 'U1',
    reference: 'U1',
    type: ComponentType.IC,
    x: 250,
    y: 200,
    rotation: 0,
    pins: createICPins('U1_id', 250, 200),
    footprint: 'SOIC-8',
    value: 'LM358',
    package: 'SOIC-8',
    layer: 0
  },
  {
    component_id: 'LED1_id',
    name: 'LED1',
    reference: 'LED1',
    type: ComponentType.LED,
    x: 150,
    y: 300,
    rotation: 0,
    pins: createLEDPins('LED1_id', 150, 300),
    footprint: '0805',
    value: 'Red',
    package: '0805',
    layer: 0
  },
  {
    component_id: 'LED2_id',
    name: 'LED2',
    reference: 'LED2',
    type: ComponentType.LED,
    x: 350,
    y: 300,
    rotation: 0,
    pins: createLEDPins('LED2_id', 350, 300),
    footprint: '0805',
    value: 'Green',
    package: '0805',
    layer: 0
  }
];

// Sample nets connecting components
const sampleNets: Net[] = [
  {
    net_id: 'net_vcc',
    name: 'VCC',
    pins: ['U1_id_pin_8', 'C1_id_pin_1', 'C2_id_pin_1'],
    priority: 10,
    width: 0.2,
    min_width: 0.15,
    max_width: 0.5,
    clearance: 0.1,
    via_size: 0.2,
    net_class: 'power'
  },
  {
    net_id: 'net_gnd',
    name: 'GND',
    pins: ['U1_id_pin_4', 'C1_id_pin_2', 'C2_id_pin_2', 'LED1_id_pin_cathode', 'LED2_id_pin_cathode'],
    priority: 10,
    width: 0.2,
    min_width: 0.15,
    max_width: 0.5,
    clearance: 0.1,
    via_size: 0.2,
    net_class: 'ground'
  },
  {
    net_id: 'net_signal1',
    name: 'SIGNAL1',
    pins: ['R1_id_pin_1', 'U1_id_pin_2'],
    priority: 5,
    width: 0.1,
    min_width: 0.1,
    max_width: 0.3,
    clearance: 0.1,
    via_size: 0.2,
    net_class: 'signal'
  },
  {
    net_id: 'net_signal2',
    name: 'SIGNAL2',
    pins: ['R1_id_pin_2', 'R2_id_pin_1'],
    priority: 5,
    width: 0.1,
    min_width: 0.1,
    max_width: 0.3,
    clearance: 0.1,
    via_size: 0.2,
    net_class: 'signal'
  },
  {
    net_id: 'net_output1',
    name: 'OUTPUT1',
    pins: ['U1_id_pin_1', 'LED1_id_pin_anode'],
    priority: 5,
    width: 0.1,
    min_width: 0.1,
    max_width: 0.3,
    clearance: 0.1,
    via_size: 0.2,
    net_class: 'signal'
  },
  {
    net_id: 'net_output2',
    name: 'OUTPUT2',
    pins: ['U1_id_pin_7', 'LED2_id_pin_anode'],
    priority: 5,
    width: 0.1,
    min_width: 0.1,
    max_width: 0.3,
    clearance: 0.1,
    via_size: 0.2,
    net_class: 'signal'
  }
];

// Sample board dimensions
const sampleBoardDimensions: BoardDimensions = {
  width: 500,
  height: 400,
  thickness: 1.6,
  origin_x: 0,
  origin_y: 0
};

// Sample design rules
const sampleDesignRules: DesignRules = {
  min_trace_width: 0.1,
  min_via_size: 0.2,
  min_clearance: 0.1,
  max_via_aspect_ratio: 8.0,
  min_drill_size: 0.1,
  copper_thickness: 0.035
};

// Sample routes for visualization
const routesData: Route[] = [
  {
    route_id: 'route_signal1',
    net_id: 'net_signal1',
    net_name: 'SIGNAL1',
    segments: [
      {
        start: { x: 90, y: 100, layer: 0 },
        end: { x: 235, y: 100, layer: 0 },
        width: 0.1,
        layer: 0,
        length: 145
      },
      {
        start: { x: 235, y: 100, layer: 0 },
        end: { x: 235, y: 185, layer: 0 },
        width: 0.1,
        layer: 0,
        length: 85
      }
    ],
    vias: [],
    total_length: 230,
    via_count: 0,
    layer_changes: 0,
    start_pin: 'R1_id_pin_1',
    end_pin: 'U1_id_pin_2',
    priority: 5
  },
  {
    route_id: 'route_signal2',
    net_id: 'net_signal2',
    net_name: 'SIGNAL2',
    segments: [
      {
        start: { x: 110, y: 100, layer: 0 },
        end: { x: 190, y: 100, layer: 0 },
        width: 0.1,
        layer: 0,
        length: 80
      }
    ],
    vias: [],
    total_length: 80,
    via_count: 0,
    layer_changes: 0,
    start_pin: 'R1_id_pin_2',
    end_pin: 'R2_id_pin_1',
    priority: 5
  },
  {
    route_id: 'route_power',
    net_id: 'net_vcc',
    net_name: 'VCC',
    segments: [
      {
        start: { x: 265, y: 185, layer: 0 },
        end: { x: 300, y: 185, layer: 0 },
        width: 0.2,
        layer: 0,
        length: 35
      },
      {
        start: { x: 300, y: 185, layer: 0 },
        end: { x: 300, y: 108, layer: 0 },
        width: 0.2,
        layer: 0,
        length: 77
      },
      {
        start: { x: 300, y: 108, layer: 0 },
        end: { x: 292, y: 100, layer: 0 },
        width: 0.2,
        layer: 0,
        length: 11
      }
    ],
    vias: [
      {
        x: 350,
        y: 140,
        from_layer: 0,
        to_layer: 2,
        size: 0.2,
        drill_size: 0.1
      }
    ],
    total_length: 123,
    via_count: 1,
    layer_changes: 1,
    start_pin: 'U1_id_pin_8',
    end_pin: 'C1_id_pin_1',
    priority: 10
  },
  {
    route_id: 'route_led1',
    net_id: 'net_output1',
    net_name: 'OUTPUT1',
    segments: [
      {
        start: { x: 235, y: 185, layer: 0 },
        end: { x: 150, y: 185, layer: 0 },
        width: 0.1,
        layer: 0,
        length: 85
      },
      {
        start: { x: 150, y: 185, layer: 0 },
        end: { x: 150, y: 294, layer: 0 },
        width: 0.1,
        layer: 0,
        length: 109
      }
    ],
    vias: [],
    total_length: 194,
    via_count: 0,
    layer_changes: 0,
    start_pin: 'U1_id_pin_1',
    end_pin: 'LED1_id_pin_anode',
    priority: 5
  }
];

// Main sample netlist
export const sampleNetlist: Netlist = {
  project_name: 'Sample PCB Design',
  version: '1.0',
  components: sampleComponents,
  nets: sampleNets,
  board_dimensions: sampleBoardDimensions,
  layers: sampleLayers,
  layer_count: 4,
  design_rules: sampleDesignRules,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString()
};

export const sampleRoutes: Route[] = routesData;

// Additional sample data variations
export const simpleSampleNetlist: Netlist = {
  project_name: 'Simple LED Circuit',
  version: '1.0',
  components: sampleComponents.slice(0, 3), // Only R1, R2, C1
  nets: sampleNets.slice(0, 2), // Only VCC and GND
  board_dimensions: {
    width: 300,
    height: 200,
    thickness: 1.6,
    origin_x: 0,
    origin_y: 0
  },
  layers: sampleLayers.slice(0, 2), // Only top and ground layers
  layer_count: 2,
  design_rules: sampleDesignRules,
  created_at: new Date().toISOString(),
  updated_at: new Date().toISOString()
};

export const complexSampleNetlist: Netlist = {
  ...sampleNetlist,
  project_name: 'Complex PCB Design',
  components: [
    ...sampleComponents,
    // Add more complex components
    {
      component_id: 'U2_id',
      name: 'U2',
      reference: 'U2',
      type: ComponentType.IC,
      x: 400,
      y: 250,
      rotation: 180,
      pins: createICPins('U2_id', 400, 250),
      footprint: 'QFN-16',
      value: 'STM32F103',
      package: 'QFN-16',
      layer: 0
    }
  ]
};