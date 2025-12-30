export enum ComponentType {
  RESISTOR = 'resistor',
  CAPACITOR = 'capacitor',
  INDUCTOR = 'inductor',
  IC = 'ic',
  CONNECTOR = 'connector',
  TRANSISTOR = 'transistor',
  DIODE = 'diode',
  LED = 'led',
  CRYSTAL = 'crystal',
  SWITCH = 'switch'
}

export interface Point {
  x: number;
  y: number;
  layer?: number;
}

export interface Pin {
  pin_id: string;
  pin_number: string;
  x: number;
  y: number;
  layer: number;
  net_name?: string;
  type: 'signal' | 'power' | 'ground';
}

export interface Component {
  component_id: string;
  name: string;
  reference: string;
  type: ComponentType | string; // Allow string for flexibility
  x: number;
  y: number;
  rotation: number;
  pins: Pin[];
  footprint: string;
  value?: string;
  package?: string;
  layer: number;
  // Additional optional properties for BOM compatibility
  manufacturer?: string;
  part_number?: string;
  description?: string;
  datasheet?: string;
  quantity?: number;
}

// Flexible Component interface for partial data during generation
export interface PartialComponent {
  component_id?: string;
  name?: string;
  reference: string; // Always required for identification
  type?: ComponentType | string;
  x?: number;
  y?: number;
  rotation?: number;
  pins?: Pin[];
  footprint?: string;
  value?: string;
  package?: string;
  layer?: number;
  // BOM properties
  manufacturer?: string;
  part_number?: string;
  description?: string;
  datasheet?: string;
  quantity?: number;
}

// Node interface for backward compatibility
export interface NetNode {
  component: string;
  pin: string;
}

export interface Net {
  net_id: string;
  name: string;
  pins: string[];
  // Support both pins array and nodes array for backward compatibility
  nodes?: NetNode[];
  priority?: number; // Optional with default
  width?: number;    // Optional with default
  min_width?: number; // Optional with default
  max_width?: number; // Optional with default
  clearance?: number; // Optional with default
  via_size?: number;  // Optional with default
  net_class?: string; // Optional with default
}

// Flexible Net interface for partial data during generation
export interface PartialNet {
  net_id?: string;
  name: string; // Always required for identification
  pins?: string[];
  nodes?: NetNode[];
  priority?: number;
  width?: number;
  min_width?: number;
  max_width?: number;
  clearance?: number;
  via_size?: number;
  net_class?: string;
}

export interface Layer {
  layer_id: number;
  name: string;
  type: 'signal' | 'power' | 'ground' | 'mixed';
  thickness: number;
  is_copper: boolean;
  color?: string;
  visible?: boolean;
}

export interface BoardDimensions {
  width?: number;     // Optional with default
  height?: number;    // Optional with default
  thickness?: number; // Optional with default 1.6mm
  origin_x?: number;  // Optional with default 0
  origin_y?: number;  // Optional with default 0
}

// Strict BoardDimensions for when all values are required
export interface RequiredBoardDimensions {
  width: number;
  height: number;
  thickness: number;
  origin_x: number;
  origin_y: number;
}

export interface DesignRules {
  min_trace_width: number;
  min_via_size: number;
  min_clearance: number;
  max_via_aspect_ratio: number;
  min_drill_size: number;
  copper_thickness: number;
}

export interface Netlist {
  project_name: string;
  version: string;
  components: Component[];
  nets: Net[];
  board_dimensions: BoardDimensions;
  layers: Layer[];
  layer_count: number;
  design_rules: DesignRules;
  created_at?: string;
  updated_at?: string;
}

export interface RouteSegment {
  start: Point;
  end: Point;
  width: number;
  layer: number;
  length: number;
}

export interface Via {
  x: number;
  y: number;
  from_layer: number;
  to_layer: number;
  size: number;
  drill_size: number;
}

export interface Route {
  route_id: string;
  net_id: string;
  net_name: string;
  segments: RouteSegment[];
  vias: Via[];
  total_length: number;
  via_count: number;
  layer_changes: number;
  start_pin: string;
  end_pin: string;
  priority: number;
}

export interface PCBViewerProps {
  netlist?: Netlist;
  routes?: Route[];
  onComponentSelect?: (component: Component) => void;
  onNetSelect?: (net: Net) => void;
  onComponentPositionChange?: (componentRef: string, position: { x: number; y: number; rotation: number }) => void;
  onCursorMove?: (x: number, y: number, layerId?: number, tool?: string) => void;
  showGrid?: boolean;
  gridSize?: number;
  width?: number;
  height?: number;
}

// All interfaces are already exported above with 'export interface'
// No need for duplicate type exports

// Default values helper
export const DEFAULT_BOARD_DIMENSIONS: RequiredBoardDimensions = {
  width: 100,
  height: 80,
  thickness: 1.6,
  origin_x: 0,
  origin_y: 0
};

export const DEFAULT_DESIGN_RULES: DesignRules = {
  min_trace_width: 0.1,
  min_via_size: 0.15,
  min_clearance: 0.1,
  max_via_aspect_ratio: 10.0,
  min_drill_size: 0.1,
  copper_thickness: 0.035
};

// Default Net properties
export const DEFAULT_NET_PROPERTIES = {
  priority: 1,
  width: 0.2,
  min_width: 0.1,
  max_width: 0.5,
  clearance: 0.1,
  via_size: 0.2,
  net_class: 'default'
};

// Utility functions for handling partial interfaces

// Convert partial component to full component with defaults
export function normalizeComponent(partial: PartialComponent): Component {
  return {
    component_id: partial.component_id || `comp_${partial.reference}`,
    name: partial.name || partial.reference,
    reference: partial.reference,
    type: partial.type || ComponentType.IC,
    x: partial.x || 0,
    y: partial.y || 0,
    rotation: partial.rotation || 0,
    pins: partial.pins || [],
    footprint: partial.footprint || 'Unknown',
    value: partial.value,
    package: partial.package,
    layer: partial.layer || 0,
    manufacturer: partial.manufacturer,
    part_number: partial.part_number,
    description: partial.description,
    datasheet: partial.datasheet,
    quantity: partial.quantity
  };
}

// Convert partial net to full net with defaults
export function normalizeNet(partial: PartialNet): Net {
  return {
    net_id: partial.net_id || `net_${partial.name.toLowerCase().replace(/\s+/g, '_')}`,
    name: partial.name,
    pins: partial.pins || [],
    nodes: partial.nodes,
    priority: partial.priority || DEFAULT_NET_PROPERTIES.priority,
    width: partial.width || DEFAULT_NET_PROPERTIES.width,
    min_width: partial.min_width || DEFAULT_NET_PROPERTIES.min_width,
    max_width: partial.max_width || DEFAULT_NET_PROPERTIES.max_width,
    clearance: partial.clearance || DEFAULT_NET_PROPERTIES.clearance,
    via_size: partial.via_size || DEFAULT_NET_PROPERTIES.via_size,
    net_class: partial.net_class || DEFAULT_NET_PROPERTIES.net_class
  };
}

// Convert partial board dimensions to full board dimensions with defaults
export function normalizeBoardDimensions(partial: BoardDimensions): RequiredBoardDimensions {
  return {
    width: partial.width || DEFAULT_BOARD_DIMENSIONS.width,
    height: partial.height || DEFAULT_BOARD_DIMENSIONS.height,
    thickness: partial.thickness || DEFAULT_BOARD_DIMENSIONS.thickness,
    origin_x: partial.origin_x || DEFAULT_BOARD_DIMENSIONS.origin_x,
    origin_y: partial.origin_y || DEFAULT_BOARD_DIMENSIONS.origin_y
  };
}

// Type guards for interface validation
export function isValidComponent(obj: any): obj is Component {
  return obj && 
         typeof obj.component_id === 'string' &&
         typeof obj.name === 'string' &&
         typeof obj.reference === 'string' &&
         typeof obj.x === 'number' &&
         typeof obj.y === 'number' &&
         typeof obj.rotation === 'number' &&
         Array.isArray(obj.pins) &&
         typeof obj.footprint === 'string' &&
         typeof obj.layer === 'number';
}

export function isValidNet(obj: any): obj is Net {
  return obj &&
         typeof obj.net_id === 'string' &&
         typeof obj.name === 'string' &&
         Array.isArray(obj.pins);
}

export function isValidBoardDimensions(obj: any): obj is BoardDimensions {
  return obj && typeof obj === 'object';
}