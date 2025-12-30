import * as THREE from 'three';
import { Netlist, Component, Route, ComponentType } from '../types/netlist';

export interface Render3DOptions {
  boardThickness: number;
  componentHeight: number;
  showComponents: boolean;
  showBoard: boolean;
  showTraces: boolean;
  enableShadows: boolean;
}

export interface Scene3DData {
  board?: THREE.Mesh;
  components: Map<string, THREE.Mesh>;
  traces: THREE.Mesh[];
  vias: THREE.Mesh[];
}

// Component colors by type
const COMPONENT_COLORS = {
  [ComponentType.RESISTOR]: { base: 0x8B4513, accent: 0xFFD700 },
  [ComponentType.CAPACITOR]: { base: 0x4169E1, accent: 0x87CEEB },
  [ComponentType.IC]: { base: 0x2F2F2F, accent: 0xFFD700 },
  [ComponentType.LED]: { base: 0xFF4500, accent: 0xFFFFFF },
  [ComponentType.DIODE]: { base: 0x8B0000, accent: 0xFFFFFF },
  [ComponentType.TRANSISTOR]: { base: 0x483D8B, accent: 0xC0C0C0 },
  [ComponentType.INDUCTOR]: { base: 0x228B22, accent: 0x90EE90 },
  [ComponentType.CRYSTAL]: { base: 0xC0C0C0, accent: 0xFFFFFF },
  [ComponentType.CONNECTOR]: { base: 0x696969, accent: 0xDCDCDC },
  [ComponentType.SWITCH]: { base: 0x2F4F4F, accent: 0xF0F8FF }
};

// Material cache for performance
const materialCache = new Map<string, THREE.Material>();

// Create or get cached material
function getMaterial(key: string, options: any): THREE.Material {
  if (materialCache.has(key)) {
    return materialCache.get(key)!;
  }
  
  const material = new THREE.MeshStandardMaterial(options);
  materialCache.set(key, material);
  return material;
}

// Create board geometry
function createBoard(netlist: Netlist, options: Render3DOptions): THREE.Mesh | undefined {
  if (!netlist.board_dimensions) return undefined;
  
  const { width = 100, height = 80, origin_x = 0, origin_y = 0 } = netlist.board_dimensions;
  
  // Create board geometry
  const geometry = new THREE.BoxGeometry(width, options.boardThickness, height);
  
  // Create board material
  const material = getMaterial('board', {
    color: 0x2E8B57,
    roughness: 0.8,
    metalness: 0.1,
    transparent: true,
    opacity: 0.9
  }) as THREE.MeshStandardMaterial;
  
  const board = new THREE.Mesh(geometry, material);
  board.position.set(
    origin_x + width / 2,
    0,
    origin_y + height / 2
  );
  
  if (options.enableShadows) {
    board.receiveShadow = true;
  }
  
  // Add PCB traces texture effect
  const tracesGeometry = new THREE.PlaneGeometry(width * 0.9, height * 0.9);
  const tracesMaterial = getMaterial('pcb-traces', {
    color: 0x228B22,
    transparent: true,
    opacity: 0.3,
    side: THREE.DoubleSide
  }) as THREE.MeshStandardMaterial;
  
  const tracesLayer = new THREE.Mesh(tracesGeometry, tracesMaterial);
  tracesLayer.position.set(
    origin_x + width / 2,
    options.boardThickness / 2 + 0.01,
    origin_y + height / 2
  );
  tracesLayer.rotation.x = -Math.PI / 2;
  
  // Group board and traces
  const boardGroup = new THREE.Group();
  boardGroup.add(board);
  boardGroup.add(tracesLayer);
  
  return board;
}

// Create component 3D model
function createComponent(component: Component, options: Render3DOptions): THREE.Mesh {
  const colors = COMPONENT_COLORS[component.type as ComponentType] || { base: 0x808080, accent: 0xD3D3D3 };
  
  let geometry: THREE.BufferGeometry;
  
  // Create different geometries based on component type
  switch (component.type as ComponentType) {
    case ComponentType.RESISTOR:
      geometry = createResistorGeometry(options.componentHeight);
      break;
    
    case ComponentType.CAPACITOR:
      geometry = createCapacitorGeometry(options.componentHeight);
      break;
    
    case ComponentType.IC:
      geometry = createICGeometry(component, options.componentHeight);
      break;
    
    case ComponentType.LED:
      geometry = createLEDGeometry(options.componentHeight);
      break;
    
    case ComponentType.DIODE:
      geometry = createDiodeGeometry(options.componentHeight);
      break;
    
    case ComponentType.TRANSISTOR:
      geometry = createTransistorGeometry(options.componentHeight);
      break;
    
    case ComponentType.INDUCTOR:
      geometry = createInductorGeometry(options.componentHeight);
      break;
    
    case ComponentType.CRYSTAL:
      geometry = createCrystalGeometry(options.componentHeight);
      break;
    
    case ComponentType.CONNECTOR:
      geometry = createConnectorGeometry(component, options.componentHeight);
      break;
    
    case ComponentType.SWITCH:
      geometry = createGenericGeometry(options.componentHeight);
      break;
    
    default:
      geometry = createGenericGeometry(options.componentHeight);
  }
  
  // Create material with proper lighting
  const material = getMaterial(`component-${component.type}`, {
    color: colors.base,
    roughness: 0.3,
    metalness: 0.6,
    transparent: false
  }) as THREE.MeshStandardMaterial;
  
  const mesh = new THREE.Mesh(geometry, material);
  
  // Position component
  mesh.position.set(
    component.x,
    options.boardThickness / 2 + options.componentHeight / 2,
    component.y
  );
  
  // Apply rotation
  if (component.rotation) {
    mesh.rotation.y = (component.rotation * Math.PI) / 180;
  }
  
  if (options.enableShadows) {
    mesh.castShadow = true;
    mesh.receiveShadow = true;
  }
  
  // Add component pins
  const pinsGroup = createComponentPins(component, options);
  mesh.add(pinsGroup);
  
  // Add component label
  const label = createComponentLabel(component.reference, options);
  if (label) {
    mesh.add(label);
  }
  
  return mesh;
}

// Create resistor geometry
function createResistorGeometry(height: number): THREE.BufferGeometry {
  const geometry = new THREE.CylinderGeometry(0.5, 0.5, height * 0.8, 8);
  
  // Add color bands for resistors
  const bandGeometry = new THREE.CylinderGeometry(0.51, 0.51, height * 0.1, 8);
  const bands = new THREE.Group();
  
  for (let i = 0; i < 4; i++) {
    const band = new THREE.Mesh(bandGeometry, getMaterial('resistor-band', {
      color: [0xFF0000, 0x00FF00, 0x0000FF, 0xFFD700][i],
      roughness: 0.1,
      metalness: 0.8
    }));
    band.position.y = (i - 1.5) * height * 0.15;
    bands.add(band);
  }
  
  return geometry;
}

// Create capacitor geometry
function createCapacitorGeometry(height: number): THREE.BufferGeometry {
  const geometry = new THREE.BoxGeometry(height * 0.6, height, height * 0.4);
  return geometry;
}

// Create IC geometry
function createICGeometry(component: Component, height: number): THREE.BufferGeometry {
  const pinCount = component.pins.length;
  const width = Math.max(2, Math.ceil(pinCount / 4) * 0.5);
  const depth = Math.max(2, Math.ceil(pinCount / 4) * 0.5);
  
  const geometry = new THREE.BoxGeometry(width, height, depth);
  
  // Add notch for pin 1 orientation
  const notchGeometry = new THREE.BoxGeometry(width * 0.1, height * 0.2, depth * 0.1);
  const notch = new THREE.Mesh(notchGeometry);
  notch.position.set(-width * 0.4, height * 0.4, -depth * 0.4);
  
  return geometry;
}

// Create LED geometry
function createLEDGeometry(height: number): THREE.BufferGeometry {
  const geometry = new THREE.CylinderGeometry(height * 0.3, height * 0.25, height, 8);
  
  // Add dome top
  const domeGeometry = new THREE.SphereGeometry(height * 0.3, 8, 4, 0, Math.PI * 2, 0, Math.PI / 2);
  const dome = new THREE.Mesh(domeGeometry);
  dome.position.y = height / 2;
  
  return geometry;
}

// Create diode geometry
function createDiodeGeometry(height: number): THREE.BufferGeometry {
  const geometry = new THREE.CylinderGeometry(height * 0.25, height * 0.25, height * 0.8, 6);
  
  // Add cathode band
  const bandGeometry = new THREE.CylinderGeometry(height * 0.26, height * 0.26, height * 0.1, 6);
  const band = new THREE.Mesh(bandGeometry, getMaterial('diode-band', {
    color: 0xFFFFFF,
    roughness: 0.1,
    metalness: 0.9
  }));
  band.position.y = height * 0.3;
  
  return geometry;
}

// Create transistor geometry
function createTransistorGeometry(height: number): THREE.BufferGeometry {
  const geometry = new THREE.BoxGeometry(height * 0.4, height, height * 0.2);
  return geometry;
}

// Create inductor geometry
function createInductorGeometry(height: number): THREE.BufferGeometry {
  // Create coil shape using torus
  const geometry = new THREE.TorusGeometry(height * 0.3, height * 0.1, 4, 8);
  return geometry;
}

// Create crystal geometry
function createCrystalGeometry(height: number): THREE.BufferGeometry {
  const geometry = new THREE.BoxGeometry(height * 0.8, height * 0.3, height * 0.6);
  return geometry;
}

// Create connector geometry
function createConnectorGeometry(component: Component, height: number): THREE.BufferGeometry {
  const pinCount = component.pins.length;
  const width = Math.max(1, pinCount * 0.3);
  const geometry = new THREE.BoxGeometry(width, height, height * 0.5);
  return geometry;
}

// Create generic component geometry
function createGenericGeometry(height: number): THREE.BufferGeometry {
  const geometry = new THREE.BoxGeometry(height * 0.8, height, height * 0.8);
  return geometry;
}

// Create component pins
function createComponentPins(component: Component, options: Render3DOptions): THREE.Group {
  const pinsGroup = new THREE.Group();
  
  const pinMaterial = getMaterial('pin', {
    color: 0xFFD700,
    roughness: 0.1,
    metalness: 0.9
  }) as THREE.MeshStandardMaterial;
  
  component.pins.forEach(pin => {
    const pinGeometry = new THREE.CylinderGeometry(0.1, 0.1, options.boardThickness + 0.5, 6);
    const pinMesh = new THREE.Mesh(pinGeometry, pinMaterial);
    
    pinMesh.position.set(
      pin.x - component.x,
      -options.componentHeight / 2 - options.boardThickness / 4,
      pin.y - component.y
    );
    
    if (options.enableShadows) {
      pinMesh.castShadow = true;
    }
    
    pinsGroup.add(pinMesh);
  });
  
  return pinsGroup;
}

// Create component label
function createComponentLabel(reference: string, options: Render3DOptions): THREE.Mesh | null {
  try {
    // Create canvas for text texture
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('2d');
    if (!context) return null;
    
    canvas.width = 128;
    canvas.height = 32;
    
    context.fillStyle = '#000000';
    context.fillRect(0, 0, canvas.width, canvas.height);
    
    context.fillStyle = '#FFFFFF';
    context.font = '16px Arial';
    context.textAlign = 'center';
    context.fillText(reference, canvas.width / 2, canvas.height / 2 + 6);
    
    // Create texture from canvas
    const texture = new THREE.CanvasTexture(canvas);
    texture.needsUpdate = true;
    
    const labelMaterial = new THREE.MeshBasicMaterial({
      map: texture,
      transparent: true,
      alphaTest: 0.5
    });
    
    const labelGeometry = new THREE.PlaneGeometry(2, 0.5);
    const labelMesh = new THREE.Mesh(labelGeometry, labelMaterial);
    
    labelMesh.position.y = options.componentHeight / 2 + 0.3;
    labelMesh.rotation.x = -Math.PI / 2;
    
    return labelMesh;
  } catch (error) {
    console.warn('Failed to create component label:', error);
    return null;
  }
}

// Create traces
function createTraces(routes: Route[], options: Render3DOptions): THREE.Mesh[] {
  const traces: THREE.Mesh[] = [];
  
  const traceMaterial = getMaterial('trace', {
    color: 0x00FFFF,
    roughness: 0.2,
    metalness: 0.8,
    transparent: true,
    opacity: 0.8
  }) as THREE.MeshStandardMaterial;
  
  routes.forEach(route => {
    route.segments.forEach(segment => {
      const start = new THREE.Vector3(segment.start.x, options.boardThickness / 2 + 0.01, segment.start.y);
      const end = new THREE.Vector3(segment.end.x, options.boardThickness / 2 + 0.01, segment.end.y);
      
      const distance = start.distanceTo(end);
      const traceGeometry = new THREE.CylinderGeometry(
        segment.width / 2,
        segment.width / 2,
        distance,
        6
      );
      
      const traceMesh = new THREE.Mesh(traceGeometry, traceMaterial);
      
      // Position and orient the trace
      const center = new THREE.Vector3().addVectors(start, end).multiplyScalar(0.5);
      traceMesh.position.copy(center);
      
      // Calculate rotation to align with segment direction
      const direction = new THREE.Vector3().subVectors(end, start).normalize();
      const up = new THREE.Vector3(0, 1, 0);
      const quaternion = new THREE.Quaternion().setFromUnitVectors(up, direction);
      traceMesh.quaternion.copy(quaternion);
      
      traces.push(traceMesh);
    });
  });
  
  return traces;
}

// Create vias
function createVias(routes: Route[], options: Render3DOptions): THREE.Mesh[] {
  const vias: THREE.Mesh[] = [];
  
  const viaMaterial = getMaterial('via', {
    color: 0xC0C0C0,
    roughness: 0.1,
    metalness: 0.9
  }) as THREE.MeshStandardMaterial;
  
  routes.forEach(route => {
    route.vias.forEach(via => {
      const viaGeometry = new THREE.CylinderGeometry(
        via.size / 2,
        via.size / 2,
        options.boardThickness,
        8
      );
      
      const viaMesh = new THREE.Mesh(viaGeometry, viaMaterial);
      viaMesh.position.set(via.x, 0, via.y);
      
      if (options.enableShadows) {
        viaMesh.castShadow = true;
        viaMesh.receiveShadow = true;
      }
      
      vias.push(viaMesh);
    });
  });
  
  return vias;
}

// Main function to convert netlist to 3D scene
export async function convertToThreeJSScene(
  netlist: Netlist,
  routes: Route[],
  options: Render3DOptions
): Promise<Scene3DData> {
  const sceneData: Scene3DData = {
    components: new Map(),
    traces: [],
    vias: []
  };
  
  try {
    // Create board
    if (options.showBoard) {
      sceneData.board = createBoard(netlist, options);
    }
    
    // Create components
    if (options.showComponents && netlist.components) {
      netlist.components.forEach(component => {
        const componentMesh = createComponent(component, options);
        sceneData.components.set(component.reference, componentMesh);
      });
    }
    
    // Create traces
    if (options.showTraces && routes.length > 0) {
      sceneData.traces = createTraces(routes, options);
    }
    
    // Create vias
    if (routes.length > 0) {
      sceneData.vias = createVias(routes, options);
    }
    
  } catch (error) {
    console.error('Error converting netlist to 3D scene:', error);
  }
  
  return sceneData;
}

// Cleanup function to dispose of cached materials
export function dispose3DRenderer(): void {
  materialCache.forEach(material => {
    material.dispose();
  });
  materialCache.clear();
}

// Utility function to get component bounds for camera positioning
export function getSceneBounds(sceneData: Scene3DData): THREE.Box3 {
  const box = new THREE.Box3();
  
  if (sceneData.board) {
    box.expandByObject(sceneData.board);
  }
  
  sceneData.components.forEach(component => {
    box.expandByObject(component);
  });
  
  sceneData.traces.forEach(trace => {
    box.expandByObject(trace);
  });
  
  sceneData.vias.forEach(via => {
    box.expandByObject(via);
  });
  
  return box;
}