/**
 * Connection Visualizer - Interactive Circuit Visualization
 * 
 * Comprehensive visual component for displaying and editing electrical connections
 * between components with SVG-based rendering, interactive editing, and advanced
 * layout algorithms.
 */

import React, { useState, useRef, useEffect, useCallback, useMemo } from 'react';
import {
  ComponentData,
  Connection,
  ComponentPin,
  ConnectionCategory,
  CircuitPattern,
  ValidationIssue
} from './ConnectionWizard.types';
import { useWizard } from './WizardContext';
import styles from './ConnectionWizard.module.css';

interface Point {
  x: number;
  y: number;
}

interface ComponentLayout {
  id: string;
  component: ComponentData;
  position: Point;
  size: { width: number; height: number };
  pins: PinLayout[];
}

interface PinLayout {
  pin: ComponentPin;
  position: Point;
  direction: 'left' | 'right' | 'top' | 'bottom';
  connected: boolean;
}

interface ConnectionPath {
  connection: Connection;
  path: Point[];
  selected: boolean;
  invalid: boolean;
  issues: ValidationIssue[];
}

interface ViewState {
  zoom: number;
  pan: Point;
  mode: 'schematic' | 'physical';
  showGrid: boolean;
}

interface ConnectionVisualizerProps {
  components: ComponentData[];
  connections: Connection[];
  onConnectionCreate: (connection: Connection) => void;
  onConnectionEdit: (connection: Connection, index: number) => void;
  onConnectionDelete: (index: number) => void;
  onComponentMove: (componentId: string, position: Point) => void;
  validationResults?: ValidationIssue[];
  className?: string;
  readonly?: boolean;
}

interface VisualizerControls {
  onZoomIn: () => void;
  onZoomOut: () => void;
  onZoomFit: () => void;
  onToggleGrid: () => void;
  onToggleMode: () => void;
  onAutoLayout: () => void;
  onCenterView: () => void;
}

interface Minimap {
  viewBox: { x: number; y: number; width: number; height: number };
  contentBounds: { x: number; y: number; width: number; height: number };
  onNavigate: (point: Point) => void;
}

interface FilterControls {
  showPower: boolean;
  showSignal: boolean;
  showGround: boolean;
  showCommunication: boolean;
  highlightedNets: string[];
  searchTerm: string;
  onFilterChange: (filters: Partial<FilterControls>) => void;
}

// Component type icons and colors
const COMPONENT_STYLES = {
  resistor: { icon: '⚡', color: '#f59e0b', symbol: 'R' },
  capacitor: { icon: '⚡', color: '#3b82f6', symbol: 'C' },
  inductor: { icon: '🔗', color: '#8b5cf6', symbol: 'L' },
  diode: { icon: '▷', color: '#ef4444', symbol: 'D' },
  led: { icon: '💡', color: '#f59e0b', symbol: 'D' },
  transistor: { icon: '△', color: '#10b981', symbol: 'Q' },
  ic: { icon: '⬛', color: '#374151', symbol: 'U' },
  microcontroller: { icon: '🧠', color: '#6366f1', symbol: 'U' },
  connector: { icon: '🔌', color: '#64748b', symbol: 'J' },
  switch: { icon: '🔘', color: '#78716c', symbol: 'SW' },
  crystal: { icon: '⏰', color: '#06b6d4', symbol: 'X' },
  default: { icon: '📦', color: '#9ca3af', symbol: '?' }
};

// Connection category colors
const CONNECTION_COLORS = {
  [ConnectionCategory.POWER]: '#dc2626',
  [ConnectionCategory.GROUND]: '#166534',
  [ConnectionCategory.SIGNAL]: '#2563eb',
  [ConnectionCategory.CLOCK]: '#7c3aed',
  [ConnectionCategory.DATA]: '#059669',
  [ConnectionCategory.CONTROL]: '#ea580c',
  [ConnectionCategory.ANALOG]: '#be123c',
  [ConnectionCategory.COMMUNICATION]: '#0891b2'
};

// Layout algorithms
const LAYOUT_ALGORITHMS = {
  GRID: 'grid',
  FORCE_DIRECTED: 'force_directed',
  HIERARCHICAL: 'hierarchical',
  CIRCULAR: 'circular'
} as const;

// Visualization Controls Component
const VisualizerControls: React.FC<VisualizerControls & { viewState: ViewState; filterControls: FilterControls }> = ({
  onZoomIn,
  onZoomOut,
  onZoomFit,
  onToggleGrid,
  onToggleMode,
  onAutoLayout,
  onCenterView,
  viewState,
  filterControls
}) => {
  return (
    <div className={styles.visualizerControls}>
      <div className={styles.controlGroup}>
        <h4>View</h4>
        <button onClick={onZoomIn} className={styles.controlButton} title="Zoom In">
          🔍+
        </button>
        <button onClick={onZoomOut} className={styles.controlButton} title="Zoom Out">
          🔍-
        </button>
        <button onClick={onZoomFit} className={styles.controlButton} title="Fit to View">
          📐
        </button>
        <button onClick={onCenterView} className={styles.controlButton} title="Center View">
          🎯
        </button>
      </div>

      <div className={styles.controlGroup}>
        <h4>Display</h4>
        <button 
          onClick={onToggleGrid} 
          className={`${styles.controlButton} ${viewState.showGrid ? styles.active : ''}`}
          title="Toggle Grid"
        >
          📊
        </button>
        <button 
          onClick={onToggleMode} 
          className={styles.controlButton}
          title={`Switch to ${viewState.mode === 'schematic' ? 'Physical' : 'Schematic'} View`}
        >
          {viewState.mode === 'schematic' ? '🔌' : '📋'}
        </button>
        <button onClick={onAutoLayout} className={styles.controlButton} title="Auto Layout">
          🔄
        </button>
      </div>

      <div className={styles.controlGroup}>
        <h4>Filters</h4>
        <div className={styles.filterCheckboxes}>
          <label>
            <input 
              type="checkbox" 
              checked={filterControls.showPower}
              onChange={(e) => filterControls.onFilterChange({ showPower: e.target.checked })}
            />
            ⚡ Power
          </label>
          <label>
            <input 
              type="checkbox" 
              checked={filterControls.showSignal}
              onChange={(e) => filterControls.onFilterChange({ showSignal: e.target.checked })}
            />
            📶 Signal
          </label>
          <label>
            <input 
              type="checkbox" 
              checked={filterControls.showGround}
              onChange={(e) => filterControls.onFilterChange({ showGround: e.target.checked })}
            />
            🔌 Ground
          </label>
          <label>
            <input 
              type="checkbox" 
              checked={filterControls.showCommunication}
              onChange={(e) => filterControls.onFilterChange({ showCommunication: e.target.checked })}
            />
            📡 Comm
          </label>
        </div>
      </div>
    </div>
  );
};

// Minimap Component
const MinimapComponent: React.FC<Minimap & { componentLayouts: ComponentLayout[] }> = ({
  viewBox,
  contentBounds,
  onNavigate,
  componentLayouts
}) => {
  const minimapSize = { width: 200, height: 150 };
  const scale = Math.min(
    minimapSize.width / contentBounds.width,
    minimapSize.height / contentBounds.height
  );

  return (
    <div className={styles.minimap}>
      <h4>Overview</h4>
      <svg 
        width={minimapSize.width} 
        height={minimapSize.height}
        className={styles.minimapSvg}
        onClick={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const x = (e.clientX - rect.left) / scale + contentBounds.x;
          const y = (e.clientY - rect.top) / scale + contentBounds.y;
          onNavigate({ x, y });
        }}
      >
        {/* Content bounds */}
        <rect
          x={0}
          y={0}
          width={contentBounds.width * scale}
          height={contentBounds.height * scale}
          fill="#f8fafc"
          stroke="#e2e8f0"
        />
        
        {/* Components */}
        {componentLayouts.map(layout => (
          <rect
            key={layout.id}
            x={(layout.position.x - contentBounds.x) * scale}
            y={(layout.position.y - contentBounds.y) * scale}
            width={layout.size.width * scale}
            height={layout.size.height * scale}
            fill="#3b82f6"
            opacity={0.7}
          />
        ))}
        
        {/* Current viewport */}
        <rect
          x={(viewBox.x - contentBounds.x) * scale}
          y={(viewBox.y - contentBounds.y) * scale}
          width={viewBox.width * scale}
          height={viewBox.height * scale}
          fill="none"
          stroke="#dc2626"
          strokeWidth="2"
          opacity={0.8}
        />
      </svg>
    </div>
  );
};

// Main Connection Visualizer Component
const ConnectionVisualizer: React.FC<ConnectionVisualizerProps> = ({
  components,
  connections,
  onConnectionCreate,
  onConnectionEdit,
  onConnectionDelete,
  onComponentMove,
  validationResults = [],
  className,
  readonly = false
}) => {
  // Component state
  const [viewState, setViewState] = useState<ViewState>({
    zoom: 1,
    pan: { x: 0, y: 0 },
    mode: 'schematic',
    showGrid: true
  });

  const [selectedConnection, setSelectedConnection] = useState<number | null>(null);
  const [connectingFrom, setConnectingFrom] = useState<{ componentId: string; pinId: string } | null>(null);
  const [draggedComponent, setDraggedComponent] = useState<string | null>(null);
  const [componentLayouts, setComponentLayouts] = useState<ComponentLayout[]>([]);
  const [connectionPaths, setConnectionPaths] = useState<ConnectionPath[]>([]);
  const [filterControls, setFilterControls] = useState<FilterControls>({
    showPower: true,
    showSignal: true,
    showGround: true,
    showCommunication: true,
    highlightedNets: [],
    searchTerm: '',
    onFilterChange: (filters) => setFilterControls(prev => ({ ...prev, ...filters }))
  });

  // Refs
  const svgRef = useRef<SVGSVGElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  // Constants
  const COMPONENT_WIDTH = 120;
  const COMPONENT_HEIGHT = 80;
  const PIN_SIZE = 8;
  const GRID_SIZE = 20;

  // Generate component type from reference or description
  const getComponentType = useCallback((component: ComponentData): keyof typeof COMPONENT_STYLES => {
    const ref = component.reference.toLowerCase();
    const desc = component.description.toLowerCase();
    const type = component.type?.toLowerCase() || '';

    if (ref.startsWith('r')) return 'resistor';
    if (ref.startsWith('c')) return 'capacitor';
    if (ref.startsWith('l')) return 'inductor';
    if (ref.startsWith('d') && (desc.includes('led') || type.includes('led'))) return 'led';
    if (ref.startsWith('d')) return 'diode';
    if (ref.startsWith('q') || ref.startsWith('t')) return 'transistor';
    if (ref.startsWith('u') && (desc.includes('mcu') || desc.includes('microcontroller'))) return 'microcontroller';
    if (ref.startsWith('u')) return 'ic';
    if (ref.startsWith('j') || ref.startsWith('p')) return 'connector';
    if (ref.startsWith('sw') || ref.startsWith('s')) return 'switch';
    if (ref.startsWith('x') || ref.startsWith('y')) return 'crystal';
    
    return 'default';
  }, []);

  // Generate default pins for a component
  const generateDefaultPins = useCallback((component: ComponentData): ComponentPin[] => {
    const ref = component.reference.toLowerCase();
    const type = getComponentType(component);

    switch (type) {
      case 'resistor':
      case 'capacitor':
      case 'inductor':
        return [
          { component_ref: component.reference, pin_id: '1', pin_name: 'Pin 1' },
          { component_ref: component.reference, pin_id: '2', pin_name: 'Pin 2' }
        ];
      
      case 'diode':
      case 'led':
        return [
          { component_ref: component.reference, pin_id: 'anode', pin_name: 'Anode' },
          { component_ref: component.reference, pin_id: 'cathode', pin_name: 'Cathode' }
        ];
      
      case 'transistor':
        return [
          { component_ref: component.reference, pin_id: 'base', pin_name: 'Base' },
          { component_ref: component.reference, pin_id: 'collector', pin_name: 'Collector' },
          { component_ref: component.reference, pin_id: 'emitter', pin_name: 'Emitter' }
        ];
      
      case 'microcontroller':
      case 'ic':
        const pins: ComponentPin[] = [];
        // Add power pins
        pins.push(
          { component_ref: component.reference, pin_id: 'VCC', pin_name: 'VCC' },
          { component_ref: component.reference, pin_id: 'GND', pin_name: 'GND' }
        );
        // Add numbered pins
        for (let i = 1; i <= 20; i++) {
          pins.push({
            component_ref: component.reference,
            pin_id: i.toString(),
            pin_name: `Pin ${i}`
          });
        }
        return pins;
      
      case 'connector':
        const connPins: ComponentPin[] = [];
        for (let i = 1; i <= 8; i++) {
          connPins.push({
            component_ref: component.reference,
            pin_id: i.toString(),
            pin_name: `Pin ${i}`
          });
        }
        return connPins;
      
      case 'crystal':
        return [
          { component_ref: component.reference, pin_id: '1', pin_name: 'X1' },
          { component_ref: component.reference, pin_id: '2', pin_name: 'X2' }
        ];
      
      default:
        return [
          { component_ref: component.reference, pin_id: '1', pin_name: 'Pin 1' },
          { component_ref: component.reference, pin_id: '2', pin_name: 'Pin 2' }
        ];
    }
  }, [getComponentType]);

  // Check if pin is connected
  const isPinConnected = useCallback((componentRef: string, pinId: string): boolean => {
    return connections.some(conn => 
      (conn.from_pin.component_ref === componentRef && conn.from_pin.pin_id === pinId) ||
      conn.to_pins.some(pin => pin.component_ref === componentRef && pin.pin_id === pinId)
    );
  }, [connections]);

  // Generate pin layouts for a component
  const generatePinLayouts = useCallback((component: ComponentData, position: Point): PinLayout[] => {
    const pins = component.pins || generateDefaultPins(component);
    const pinLayouts: PinLayout[] = [];
    
    const leftPins = Math.ceil(pins.length / 4);
    const rightPins = Math.ceil(pins.length / 4);
    const topPins = Math.floor((pins.length - leftPins - rightPins) / 2);
    const bottomPins = pins.length - leftPins - rightPins - topPins;

    let pinIndex = 0;

    // Left side pins
    for (let i = 0; i < leftPins && pinIndex < pins.length; i++) {
      const pin = pins[pinIndex++];
      pinLayouts.push({
        pin,
        position: {
          x: position.x - PIN_SIZE,
          y: position.y + (i + 1) * (COMPONENT_HEIGHT / (leftPins + 1))
        },
        direction: 'left',
        connected: isPinConnected(component.reference, pin.pin_id)
      });
    }

    // Top pins
    for (let i = 0; i < topPins && pinIndex < pins.length; i++) {
      const pin = pins[pinIndex++];
      pinLayouts.push({
        pin,
        position: {
          x: position.x + (i + 1) * (COMPONENT_WIDTH / (topPins + 1)),
          y: position.y - PIN_SIZE
        },
        direction: 'top',
        connected: isPinConnected(component.reference, pin.pin_id)
      });
    }

    // Right side pins
    for (let i = 0; i < rightPins && pinIndex < pins.length; i++) {
      const pin = pins[pinIndex++];
      pinLayouts.push({
        pin,
        position: {
          x: position.x + COMPONENT_WIDTH + PIN_SIZE,
          y: position.y + (i + 1) * (COMPONENT_HEIGHT / (rightPins + 1))
        },
        direction: 'right',
        connected: isPinConnected(component.reference, pin.pin_id)
      });
    }

    // Bottom pins
    for (let i = 0; i < bottomPins && pinIndex < pins.length; i++) {
      const pin = pins[pinIndex++];
      pinLayouts.push({
        pin,
        position: {
          x: position.x + (i + 1) * (COMPONENT_WIDTH / (bottomPins + 1)),
          y: position.y + COMPONENT_HEIGHT + PIN_SIZE
        },
        direction: 'bottom',
        connected: isPinConnected(component.reference, pin.pin_id)
      });
    }

    return pinLayouts;
  }, [generateDefaultPins, isPinConnected]);

  // Auto-layout algorithm - Grid layout
  const autoLayoutComponents = useCallback(() => {
    const layouts: ComponentLayout[] = [];
    const cols = Math.ceil(Math.sqrt(components.length));
    const margin = 50;
    const spacing = { x: COMPONENT_WIDTH + margin, y: COMPONENT_HEIGHT + margin };

    components.forEach((component, index) => {
      const row = Math.floor(index / cols);
      const col = index % cols;
      const position = {
        x: col * spacing.x + margin,
        y: row * spacing.y + margin
      };

      layouts.push({
        id: component.reference,
        component,
        position,
        size: { width: COMPONENT_WIDTH, height: COMPONENT_HEIGHT },
        pins: generatePinLayouts(component, position)
      });
    });

    setComponentLayouts(layouts);
  }, [components, generatePinLayouts]);

  // Initialize component layouts
  useEffect(() => {
    if (components.length > 0 && componentLayouts.length === 0) {
      autoLayoutComponents();
    }
  }, [components, componentLayouts.length, autoLayoutComponents]);

  // Update pin layouts when connections change
  useEffect(() => {
    setComponentLayouts(prev => 
      prev.map(layout => ({
        ...layout,
        pins: generatePinLayouts(layout.component, layout.position)
      }))
    );
  }, [connections, generatePinLayouts]);

  // Generate connection paths
  const generateConnectionPaths = useCallback(() => {
    const paths: ConnectionPath[] = [];

    connections.forEach((connection, index) => {
      const fromLayout = componentLayouts.find(l => l.id === connection.from_pin.component_ref);
      const fromPinLayout = fromLayout?.pins.find(p => p.pin.pin_id === connection.from_pin.pin_id);

      if (!fromLayout || !fromPinLayout) return;

      connection.to_pins.forEach(toPin => {
        const toLayout = componentLayouts.find(l => l.id === toPin.component_ref);
        const toPinLayout = toLayout?.pins.find(p => p.pin.pin_id === toPin.pin_id);

        if (!toLayout || !toPinLayout) return;

        // Simple straight line for now - can be enhanced with routing algorithms
        const path = [fromPinLayout.position, toPinLayout.position];

        // Check for validation issues
        const issues = validationResults.filter(issue => 
          issue.net_name === connection.net_name
        );

        paths.push({
          connection,
          path,
          selected: selectedConnection === index,
          invalid: issues.some(issue => issue.severity === 'error'),
          issues
        });
      });
    });

    setConnectionPaths(paths);
  }, [connections, componentLayouts, selectedConnection, validationResults]);

  // Update connection paths when layouts change
  useEffect(() => {
    generateConnectionPaths();
  }, [generateConnectionPaths]);

  // Handle zoom
  const handleZoom = useCallback((delta: number, center?: Point) => {
    setViewState(prev => {
      const newZoom = Math.max(0.1, Math.min(5, prev.zoom + delta));
      const zoomCenter = center || { x: 0, y: 0 };
      
      // Adjust pan to zoom towards center
      const panAdjust = {
        x: (zoomCenter.x * (newZoom - prev.zoom)) / newZoom,
        y: (zoomCenter.y * (newZoom - prev.zoom)) / newZoom
      };

      return {
        ...prev,
        zoom: newZoom,
        pan: {
          x: prev.pan.x - panAdjust.x,
          y: prev.pan.y - panAdjust.y
        }
      };
    });
  }, []);

  // Handle pan
  const handlePan = useCallback((delta: Point) => {
    setViewState(prev => ({
      ...prev,
      pan: {
        x: prev.pan.x + delta.x,
        y: prev.pan.y + delta.y
      }
    }));
  }, []);

  // Handle pin click
  const handlePinClick = useCallback((componentId: string, pinId: string) => {
    if (readonly) return;

    if (connectingFrom) {
      // Complete connection
      if (connectingFrom.componentId !== componentId || connectingFrom.pinId !== pinId) {
        const fromComponent = components.find(c => c.reference === connectingFrom.componentId);
        const toComponent = components.find(c => c.reference === componentId);
        
        if (fromComponent && toComponent) {
          const newConnection: Connection = {
            net_name: `NET_${Date.now()}`,
            from_pin: {
              component_ref: connectingFrom.componentId,
              pin_id: connectingFrom.pinId,
              pin_name: connectingFrom.pinId
            },
            to_pins: [{
              component_ref: componentId,
              pin_id: pinId,
              pin_name: pinId
            }],
            category: ConnectionCategory.SIGNAL
          };

          onConnectionCreate(newConnection);
        }
      }
      setConnectingFrom(null);
    } else {
      // Start connection
      setConnectingFrom({ componentId, pinId });
    }
  }, [readonly, connectingFrom, components, onConnectionCreate]);

  // Handle connection click
  const handleConnectionClick = useCallback((index: number) => {
    setSelectedConnection(selectedConnection === index ? null : index);
  }, [selectedConnection]);

  // Visualizer controls
  const visualizerControls: VisualizerControls = {
    onZoomIn: () => handleZoom(0.2),
    onZoomOut: () => handleZoom(-0.2),
    onZoomFit: () => {
      // Calculate bounds and fit to view
      if (componentLayouts.length > 0) {
        const bounds = componentLayouts.reduce(
          (acc, layout) => ({
            minX: Math.min(acc.minX, layout.position.x),
            minY: Math.min(acc.minY, layout.position.y),
            maxX: Math.max(acc.maxX, layout.position.x + layout.size.width),
            maxY: Math.max(acc.maxY, layout.position.y + layout.size.height)
          }),
          { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity }
        );

        const containerSize = containerRef.current?.getBoundingClientRect();
        if (containerSize) {
          const scaleX = containerSize.width / (bounds.maxX - bounds.minX + 100);
          const scaleY = containerSize.height / (bounds.maxY - bounds.minY + 100);
          const newZoom = Math.min(scaleX, scaleY, 2);

          setViewState(prev => ({
            ...prev,
            zoom: newZoom,
            pan: {
              x: -(bounds.minX + bounds.maxX) / 2,
              y: -(bounds.minY + bounds.maxY) / 2
            }
          }));
        }
      }
    },
    onToggleGrid: () => setViewState(prev => ({ ...prev, showGrid: !prev.showGrid })),
    onToggleMode: () => setViewState(prev => ({ 
      ...prev, 
      mode: prev.mode === 'schematic' ? 'physical' : 'schematic' 
    })),
    onAutoLayout: autoLayoutComponents,
    onCenterView: () => setViewState(prev => ({ ...prev, pan: { x: 0, y: 0 } }))
  };

  // Minimap props
  const minimapProps: Minimap = {
    viewBox: {
      x: -viewState.pan.x - 400,
      y: -viewState.pan.y - 300,
      width: 800 / viewState.zoom,
      height: 600 / viewState.zoom
    },
    contentBounds: componentLayouts.length > 0 ? componentLayouts.reduce(
      (acc, layout) => ({
        x: Math.min(acc.x, layout.position.x - 50),
        y: Math.min(acc.y, layout.position.y - 50),
        width: Math.max(acc.width, layout.position.x + layout.size.width + 100),
        height: Math.max(acc.height, layout.position.y + layout.size.height + 100)
      }),
      { x: 0, y: 0, width: 800, height: 600 }
    ) : { x: 0, y: 0, width: 800, height: 600 },
    onNavigate: (point) => {
      setViewState(prev => ({
        ...prev,
        pan: { x: -point.x + 400, y: -point.y + 300 }
      }));
    }
  };

  return (
    <div ref={containerRef} className={`${styles.connectionVisualizer} ${className || ''}`}>
      {/* Controls Panel */}
      <div className={styles.visualizerSidebar}>
        <VisualizerControls 
          {...visualizerControls}
          viewState={viewState}
          filterControls={filterControls}
        />
        
        <MinimapComponent 
          {...minimapProps}
          componentLayouts={componentLayouts}
        />

        {/* Connection Details */}
        {selectedConnection !== null && (
          <div className={styles.connectionDetails}>
            <h4>Connection Details</h4>
            <div className={styles.connectionInfo}>
              <div><strong>Net:</strong> {connections[selectedConnection]?.net_name}</div>
              <div><strong>Category:</strong> {connections[selectedConnection]?.category}</div>
              {connections[selectedConnection]?.voltage_level && (
                <div><strong>Voltage:</strong> {connections[selectedConnection].voltage_level}V</div>
              )}
              {!readonly && (
                <div className={styles.connectionActions}>
                  <button
                    onClick={() => onConnectionEdit(connections[selectedConnection], selectedConnection)}
                    className={styles.editButton}
                  >
                    ✏️ Edit
                  </button>
                  <button
                    onClick={() => {
                      onConnectionDelete(selectedConnection);
                      setSelectedConnection(null);
                    }}
                    className={styles.deleteButton}
                  >
                    🗑️ Delete
                  </button>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Main SVG Canvas */}
      <div className={styles.visualizerCanvas}>
        <svg
          ref={svgRef}
          className={styles.mainSvg}
          viewBox={`${-viewState.pan.x - 400} ${-viewState.pan.y - 300} ${800 / viewState.zoom} ${600 / viewState.zoom}`}
          onWheel={(e) => {
            e.preventDefault();
            const rect = e.currentTarget.getBoundingClientRect();
            const center = {
              x: (e.clientX - rect.left) / viewState.zoom,
              y: (e.clientY - rect.top) / viewState.zoom
            };
            handleZoom(e.deltaY > 0 ? -0.1 : 0.1, center);
          }}
        >
          {/* Grid */}
          {viewState.showGrid && (
            <defs>
              <pattern
                id="grid"
                width={GRID_SIZE}
                height={GRID_SIZE}
                patternUnits="userSpaceOnUse"
              >
                <path
                  d={`M ${GRID_SIZE} 0 L 0 0 0 ${GRID_SIZE}`}
                  fill="none"
                  stroke="#e2e8f0"
                  strokeWidth="1"
                />
              </pattern>
            </defs>
          )}
          
          {viewState.showGrid && (
            <rect
              x={-viewState.pan.x - 1000}
              y={-viewState.pan.y - 1000}
              width={2000 / viewState.zoom}
              height={2000 / viewState.zoom}
              fill="url(#grid)"
            />
          )}

          {/* Connection Paths */}
          {connectionPaths.map((connPath, index) => {
            const color = CONNECTION_COLORS[connPath.connection.category] || '#64748b';
            const strokeWidth = connPath.selected ? 4 : 2;
            const opacity = connPath.invalid ? 0.5 : 1;

            return (
              <g key={`connection-${index}`}>
                <path
                  d={`M ${connPath.path[0].x} ${connPath.path[0].y} L ${connPath.path[1].x} ${connPath.path[1].y}`}
                  stroke={connPath.invalid ? '#dc2626' : color}
                  strokeWidth={strokeWidth}
                  fill="none"
                  opacity={opacity}
                  onClick={() => handleConnectionClick(index)}
                  className={styles.connectionPath}
                />
                
                {/* Connection label */}
                <text
                  x={(connPath.path[0].x + connPath.path[1].x) / 2}
                  y={(connPath.path[0].y + connPath.path[1].y) / 2 - 5}
                  textAnchor="middle"
                  fontSize="10"
                  fill={color}
                  className={styles.connectionLabel}
                >
                  {connPath.connection.net_name}
                </text>
              </g>
            );
          })}

          {/* Components */}
          {componentLayouts.map(layout => {
            const componentStyle = COMPONENT_STYLES[getComponentType(layout.component)];
            
            return (
              <g 
                key={layout.id}
                className={styles.componentGroup}
                transform={`translate(${layout.position.x}, ${layout.position.y})`}
              >
                {/* Component body */}
                <rect
                  width={layout.size.width}
                  height={layout.size.height}
                  fill={componentStyle.color}
                  stroke="#374151"
                  strokeWidth="2"
                  rx="4"
                  opacity={0.9}
                  className={styles.componentBody}
                />

                {/* Component icon */}
                <text
                  x={layout.size.width / 2}
                  y={20}
                  textAnchor="middle"
                  fontSize="16"
                >
                  {componentStyle.icon}
                </text>

                {/* Component reference */}
                <text
                  x={layout.size.width / 2}
                  y={35}
                  textAnchor="middle"
                  fontSize="12"
                  fontWeight="bold"
                  fill="white"
                >
                  {layout.component.reference}
                </text>

                {/* Component value */}
                <text
                  x={layout.size.width / 2}
                  y={50}
                  textAnchor="middle"
                  fontSize="10"
                  fill="white"
                  opacity={0.9}
                >
                  {layout.component.value}
                </text>

                {/* Component description */}
                <text
                  x={layout.size.width / 2}
                  y={65}
                  textAnchor="middle"
                  fontSize="8"
                  fill="white"
                  opacity={0.7}
                >
                  {layout.component.description.length > 15 
                    ? layout.component.description.substring(0, 15) + '...'
                    : layout.component.description
                  }
                </text>

                {/* Pins */}
                {layout.pins.map(pinLayout => (
                  <g key={pinLayout.pin.pin_id}>
                    {/* Pin circle */}
                    <circle
                      cx={pinLayout.position.x - layout.position.x}
                      cy={pinLayout.position.y - layout.position.y}
                      r={PIN_SIZE}
                      fill={pinLayout.connected ? '#10b981' : '#94a3b8'}
                      stroke="#374151"
                      strokeWidth="1"
                      className={styles.pin}
                      onClick={() => handlePinClick(layout.id, pinLayout.pin.pin_id)}
                    />
                    
                    {/* Pin label */}
                    <text
                      x={pinLayout.position.x - layout.position.x + (pinLayout.direction === 'left' ? -15 : pinLayout.direction === 'right' ? 15 : 0)}
                      y={pinLayout.position.y - layout.position.y + (pinLayout.direction === 'top' ? -10 : pinLayout.direction === 'bottom' ? 15 : 3)}
                      textAnchor={pinLayout.direction === 'left' ? 'end' : pinLayout.direction === 'right' ? 'start' : 'middle'}
                      fontSize="8"
                      fill="#374151"
                      className={styles.pinLabel}
                    >
                      {pinLayout.pin.pin_name || pinLayout.pin.pin_id}
                    </text>
                  </g>
                ))}
              </g>
            );
          })}

          {/* Connecting preview */}
          {connectingFrom && (
            <g className={styles.connectingPreview}>
              <circle
                cx={0}
                cy={0}
                r="20"
                fill="none"
                stroke="#3b82f6"
                strokeWidth="2"
                strokeDasharray="5,5"
                opacity="0.7"
              />
              <text
                x={0}
                y={35}
                textAnchor="middle"
                fontSize="10"
                fill="#3b82f6"
                fontWeight="bold"
              >
                Click pin to connect
              </text>
            </g>
          )}
        </svg>
      </div>
    </div>
  );
};

export default ConnectionVisualizer;