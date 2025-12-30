import React, { useRef, useEffect, useState, useCallback } from 'react';
import * as fabric from 'fabric';
import { 
  ZoomIn, 
  ZoomOut, 
  RotateCcw,
  Layers, 
  Grid, 
  Eye, 
  EyeOff
} from 'lucide-react';
import { 
  Component, 
  Net, 
  ComponentType, 
  PCBViewerProps 
} from '../../types/netlist';
import './PCBCanvas.css';

interface PCBCanvasProps extends PCBViewerProps {
  width?: number;
  height?: number;
  className?: string;
}

const PCBCanvas: React.FC<PCBCanvasProps> = ({
  netlist,
  routes = [],
  onComponentSelect,
  onNetSelect,
  onComponentPositionChange,
  onCursorMove,
  showGrid = true,
  gridSize = 10,
  width = 800,
  height = 600,
  className = ''
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [canvas, setCanvas] = useState<fabric.Canvas | null>(null);
  const [zoom, setZoom] = useState(1);
  const [selectedComponent, setSelectedComponent] = useState<Component | null>(null);
  const [selectedNet, setSelectedNet] = useState<Net | null>(null);
  const [selectedComponentPosition, setSelectedComponentPosition] = useState<{ x: number; y: number; rotation: number } | null>(null);
  const [layerVisibility, setLayerVisibility] = useState<Record<number, boolean>>({});
  const [componentPositions, setComponentPositions] = useState<Record<string, { x: number; y: number; rotation: number }>>({});
  const componentObjectsRef = useRef<Map<string, fabric.Group>>(new Map());


  // Initialize layer visibility when netlist changes
  useEffect(() => {
    if (netlist) {
      const initialLayerVisibility: Record<number, boolean> = {};
      
      // Initialize all layers as visible
      if (netlist.layers) {
        netlist.layers.forEach(layer => {
          initialLayerVisibility[layer.layer_id] = layer.visible !== false;
        });
      }
      
      // Also check component layers
      if (netlist.components) {
        netlist.components.forEach(component => {
          if (!(component.layer in initialLayerVisibility)) {
            initialLayerVisibility[component.layer] = true;
          }
        });
      }
      
      // Set default layers if none defined
      if (Object.keys(initialLayerVisibility).length === 0) {
        initialLayerVisibility[0] = true; // Top layer
        initialLayerVisibility[1] = true; // Bottom layer
      }
      
      setLayerVisibility(initialLayerVisibility);
    }
  }, [netlist]);

  // Initialize Fabric.js canvas
  useEffect(() => {
    if (!canvasRef.current) return;

    console.log('Initializing PCB canvas...');

    try {
      const fabricCanvas = new fabric.Canvas(canvasRef.current, {
        width,
        height,
        backgroundColor: '#1a1a1a',
        selection: true,
        preserveObjectStacking: true
      });

      // Enable zoom with mouse wheel
      fabricCanvas.on('mouse:wheel', (opt: any) => {
        const delta = opt.e.deltaY;
        let newZoom = fabricCanvas.getZoom();
        newZoom *= 0.999 ** delta;
        
        if (newZoom > 20) newZoom = 20;
        if (newZoom < 0.01) newZoom = 0.01;
        
        fabricCanvas.zoomToPoint(new fabric.Point(opt.e.offsetX, opt.e.offsetY), newZoom);
        setZoom(newZoom);
        opt.e.preventDefault();
        opt.e.stopPropagation();
      });

      // Enable panning with middle mouse button or ctrl+drag
      let isDragging = false;
      let lastPosX = 0;
      let lastPosY = 0;

      fabricCanvas.on('mouse:down', (opt: any) => {
        const evt = opt.e;
        // Only enable panning with middle mouse button or ctrl+shift
        if (evt.button === 1 || (evt.ctrlKey && evt.shiftKey)) {
          isDragging = true;
          fabricCanvas.selection = false;
          lastPosX = evt.clientX;
          lastPosY = evt.clientY;
        }
      });

      fabricCanvas.on('mouse:move', (opt: any) => {
        if (isDragging) {
          const evt = opt.e;
          const vpt = fabricCanvas.viewportTransform;
          if (vpt) {
            vpt[4] += evt.clientX - lastPosX;
            vpt[5] += evt.clientY - lastPosY;
            fabricCanvas.requestRenderAll();
            lastPosX = evt.clientX;
            lastPosY = evt.clientY;
          }
        }
        
        // Send cursor position for collaboration
        if (onCursorMove && !isDragging) {
          const pointer = fabricCanvas.getPointer(opt.e);
          onCursorMove(pointer.x, pointer.y, 0, 'select');
        }
      });

      fabricCanvas.on('mouse:up', () => {
        isDragging = false;
        fabricCanvas.selection = true;
      });

          // Handle selection events
      fabricCanvas.on('selection:created', (opt: any) => {
        const activeObject = fabricCanvas.getActiveObject();
        if (activeObject && (activeObject as any).componentData) {
          const component = (activeObject as any).componentData;
          setSelectedComponent(component);
          setSelectedComponentPosition({
            x: activeObject.left || 0,
            y: activeObject.top || 0,
            rotation: activeObject.angle || 0
          });
          if (onComponentSelect) {
            onComponentSelect(component);
          }
        }
      });

      fabricCanvas.on('selection:updated', (opt: any) => {
        const activeObject = fabricCanvas.getActiveObject();
        if (activeObject && (activeObject as any).componentData) {
          const component = (activeObject as any).componentData;
          setSelectedComponent(component);
          setSelectedComponentPosition({
            x: activeObject.left || 0,
            y: activeObject.top || 0,
            rotation: activeObject.angle || 0
          });
          if (onComponentSelect) {
            onComponentSelect(component);
          }
        }
      });

      fabricCanvas.on('selection:cleared', () => {
        // Only clear if no object is actually selected
        setTimeout(() => {
          if (!fabricCanvas.getActiveObject()) {
            setSelectedComponent(null);
            setSelectedComponentPosition(null);
          }
        }, 10);
      });

      setCanvas(fabricCanvas);

      return () => {
        componentObjectsRef.current.clear();
        fabricCanvas.dispose();
      };
    } catch (error) {
      console.error('Error initializing canvas:', error);
    }
  }, [width, height, onCursorMove]);

  // Draw grid
  const drawGrid = useCallback(() => {
    if (!canvas || !showGrid) return;

    try {
      // Remove existing grid lines
      const existingGridLines = canvas.getObjects().filter(obj => (obj as any).isGridLine);
      existingGridLines.forEach(line => canvas.remove(line));

      // Vertical lines
      for (let i = 0; i <= width; i += gridSize) {
        const line = new fabric.Line([i, 0, i, height], {
          stroke: '#555',
          strokeWidth: 1,
          selectable: false,
          evented: false,
          opacity: 0.7
        });
        (line as any).isGridLine = true;
        canvas.add(line);
      }

      // Horizontal lines
      for (let i = 0; i <= height; i += gridSize) {
        const line = new fabric.Line([0, i, width, i], {
          stroke: '#555',
          strokeWidth: 1,
          selectable: false,
          evented: false,
          opacity: 0.7
        });
        (line as any).isGridLine = true;
        canvas.add(line);
      }

      // Send grid lines to back by recreating canvas stack order
      const allObjects = canvas.getObjects();
      const gridLines = allObjects.filter(obj => (obj as any).isGridLine);
      const nonGridObjects = allObjects.filter(obj => !(obj as any).isGridLine);
      
      // Clear canvas and add grid lines first, then other objects
      canvas.clear();
      gridLines.forEach(line => canvas.add(line));
      nonGridObjects.forEach(obj => canvas.add(obj));
    } catch (error) {
      console.error('Error drawing grid:', error);
    }
  }, [canvas, showGrid, gridSize, width, height]);

  // Draw board outline
  const drawBoardOutline = useCallback(() => {
    if (!canvas || !netlist?.board_dimensions) return;

    try {
      const { width: boardWidth = 100, height: boardHeight = 80, origin_x = 0, origin_y = 0 } = netlist.board_dimensions;
      
      const boardOutline = new fabric.Rect({
        left: origin_x || 50,
        top: origin_y || 50,
        width: Math.min(boardWidth, width - 100),
        height: Math.min(boardHeight, height - 100),
        fill: 'transparent',
        stroke: '#00ff00',
        strokeWidth: 2,
        selectable: false,
        evented: false
      });

      canvas.add(boardOutline);
    } catch (error) {
      console.error('Error drawing board outline:', error);
    }
  }, [canvas, netlist?.board_dimensions, width, height]);

  // Get current component position (moved position takes precedence)
  const getComponentPosition = useCallback((component: Component, index: number) => {
    const movedPosition = componentPositions[component.reference];
    if (movedPosition) {
      return movedPosition;
    }
    return {
      x: component.x || (100 + (index % 10) * 60),
      y: component.y || (100 + Math.floor(index / 10) * 60),
      rotation: component.rotation || 0
    };
  }, [componentPositions]);

  // Create component shape based on type
  const createComponentShape = useCallback((component: Component, index: number): fabric.Group => {
    try {
      const shapes: fabric.Object[] = [];
      const size = 20;
      // Use moved position if available, otherwise use original or grid layout
      const position = getComponentPosition(component, index);
      const x = position.x;
      const y = position.y;

      let mainShape;
      switch (component.type) {
        case ComponentType.RESISTOR:
          mainShape = new fabric.Rect({
            width: size * 2,
            height: size,
            fill: '#8B4513',
            stroke: '#654321',
            strokeWidth: 1,
            originX: 'center',
            originY: 'center'
          });
          break;

        case ComponentType.CAPACITOR:
          mainShape = new fabric.Rect({
            width: size * 1.5,
            height: size * 0.8,
            fill: '#4169E1',
            stroke: '#1E90FF',
            strokeWidth: 1,
            originX: 'center',
            originY: 'center'
          });
          break;

        case ComponentType.IC:
          mainShape = new fabric.Rect({
            width: size * 2,
            height: size * 1.5,
            fill: '#2F2F2F',
            stroke: '#FFD700',
            strokeWidth: 1,
            originX: 'center',
            originY: 'center'
          });
          break;

        case ComponentType.LED:
          mainShape = new fabric.Triangle({
            width: size,
            height: size,
            fill: '#FF0000',
            stroke: '#CC0000',
            strokeWidth: 1,
            originX: 'center',
            originY: 'center'
          });
          break;

        default:
          mainShape = new fabric.Circle({
            radius: size / 2,
            fill: '#808080',
            stroke: '#606060',
            strokeWidth: 1,
            originX: 'center',
            originY: 'center'
          });
      }

      shapes.push(mainShape);

      // Add component reference text
      const text = new fabric.Text(component.reference, {
        fontSize: 10,
        fill: '#FFFFFF',
        fontFamily: 'Arial',
        textAlign: 'center',
        originX: 'center',
        originY: 'center',
        top: -15
      });
      shapes.push(text);

      // Add pins if available
      if (component.pins && component.pins.length > 0) {
        component.pins.forEach((pin, pinIndex) => {
          if (pinIndex < 4) { // Show only first 4 pins for simplicity
            const pinX = (pinIndex % 2) * 30 - 15;
            const pinY = Math.floor(pinIndex / 2) * 20 - 10;
            
            const pinShape = new fabric.Circle({
              radius: 2,
              fill: '#FF6B35',
              stroke: '#333',
              strokeWidth: 1,
              left: pinX,
              top: pinY,
              originX: 'center',
              originY: 'center'
            });
            shapes.push(pinShape);
          }
        });
      }

      const group = new fabric.Group(shapes, {
        left: x,
        top: y,
        angle: position.rotation,
        selectable: true,
        evented: true,
        hasControls: true,
        hasBorders: true,
        borderColor: '#00FFFF',
        cornerColor: '#00FFFF',
        cornerSize: 6
      });

      // Add component data to the group
      (group as any).componentData = component;

      // Handle object-level events for real-time updates
      group.on('selected', () => {
        console.log('Component selected:', component.reference);
      });

      group.on('deselected', () => {
        console.log('Component deselected:', component.reference);
      });

      // Handle position updates during movement
      group.on('moving', () => {
        const newPosition = {
          x: group.left || 0,
          y: group.top || 0,
          rotation: group.angle || 0
        };
        setSelectedComponentPosition(newPosition);
      });

      group.on('rotating', () => {
        const newPosition = {
          x: group.left || 0,
          y: group.top || 0,
          rotation: group.angle || 0
        };
        setSelectedComponentPosition(newPosition);
      });

      group.on('scaling', () => {
        const newPosition = {
          x: group.left || 0,
          y: group.top || 0,
          rotation: group.angle || 0
        };
        setSelectedComponentPosition(newPosition);
      });

      group.on('modified', () => {
        const newPosition = {
          x: group.left || 0,
          y: group.top || 0,
          rotation: group.angle || 0
        };
        
        // Update component position state to persist the move
        setComponentPositions(prev => ({
          ...prev,
          [component.reference]: newPosition
        }));
        
        setSelectedComponentPosition(newPosition);
        
        // Trigger position change callback
        if (onComponentPositionChange) {
          onComponentPositionChange(component.reference, newPosition);
        }
      });

      return group;
    } catch (error) {
      console.error('Error creating component shape:', error);
      // Return a simple fallback rectangle
      const fallbackRect = new fabric.Rect({
        width: 20,
        height: 20,
        fill: '#ff0000',
        stroke: '#000000',
        strokeWidth: 1
      });
      return new fabric.Group([fallbackRect], {
        left: component.x || (100 + (index % 10) * 60),
        top: component.y || (100 + Math.floor(index / 10) * 60),
        selectable: true
      });
    }
  }, [onComponentSelect, onComponentPositionChange, getComponentPosition]);

  // Draw components
  const drawComponents = useCallback(() => {
    if (!canvas || !netlist?.components) return;

    try {
      console.log('Drawing components:', netlist.components.length);
      
      // Clear existing components first
      componentObjectsRef.current.forEach((obj) => {
        canvas.remove(obj);
      });
      componentObjectsRef.current.clear();

      // Draw components
      netlist.components.forEach((component, index) => {
        try {
          // Handle layer visibility
          if (layerVisibility[component.layer] === false) {
            return; // Skip invisible layers
          }

          // Create component representation
          const componentShape = createComponentShape(component, index);
          
          // Store reference and add to canvas
          componentObjectsRef.current.set(component.reference, componentShape);
          canvas.add(componentShape);
          
        } catch (compError) {
          console.error(`Error drawing component ${component.reference}:`, compError);
        }
      });
      
      canvas.requestRenderAll();
    } catch (error) {
      console.error('Error drawing components:', error);
    }
  }, [canvas, netlist?.components, layerVisibility, createComponentShape]);

  // Only redraw components when netlist changes, not when positions change
  const shouldRedrawComponents = useRef(true);
  
  useEffect(() => {
    if (netlist?.components) {
      shouldRedrawComponents.current = true;
    }
  }, [netlist?.components]);

  // Draw traces/routes
  const drawRoutes = useCallback(() => {
    if (!canvas || !routes.length) return;

    routes.forEach(route => {
      route.segments.forEach(segment => {
        if (layerVisibility[segment.layer] === false) return;

        const line = new fabric.Line([
          segment.start.x,
          segment.start.y,
          segment.end.x,
          segment.end.y
        ], {
          stroke: '#00FFFF',
          strokeWidth: segment.width * 10, // Scale up for visibility
          selectable: false,
          evented: true,
          hoverCursor: 'pointer'
        });

        (line as any).routeData = route;

        line.on('mousedown', () => {
          const net = netlist?.nets.find(n => n.net_id === route.net_id);
          if (net) {
            setSelectedNet(net);
            setSelectedComponent(null);
            setSelectedComponentPosition(null);
            if (onNetSelect) {
              onNetSelect(net);
            }
          }
        });

        canvas.add(line);
      });

      // Draw vias
      route.vias.forEach(via => {
        const viaShape = new fabric.Circle({
          radius: via.size * 5, // Scale up for visibility
          left: via.x,
          top: via.y,
          fill: '#FF00FF',
          stroke: '#CC00CC',
          strokeWidth: 1,
          selectable: false,
          evented: false,
          originX: 'center',
          originY: 'center'
        });

        canvas.add(viaShape);
      });
    });
  }, [canvas, routes, layerVisibility, onNetSelect, netlist?.nets]);

  // Render PCB content
  const renderPCB = useCallback(() => {
    if (!canvas) return;

    try {
      console.log('Rendering PCB content...');
      
      // Only clear non-component objects (preserve moved components)
      const existingObjects = canvas.getObjects().slice();
      existingObjects.forEach(obj => {
        if (!(obj as any).componentData && !(obj as any).routeData && !(obj as any).isGridLine) {
          canvas.remove(obj);
        }
      });
      
      // Clear existing routes before redrawing
      const routeObjects = canvas.getObjects().filter(obj => (obj as any).routeData);
      routeObjects.forEach(obj => canvas.remove(obj));
      
      drawGrid();
      drawBoardOutline();
      
      // Only draw components if we don't have any existing ones or if forced
      const existingComponents = canvas.getObjects().filter(obj => (obj as any).componentData);
      if (existingComponents.length === 0 || shouldRedrawComponents.current) {
        drawComponents();
      }
      
      drawRoutes();
      canvas.renderAll();
      
      console.log('PCB render complete');
    } catch (error) {
      console.error('Error rendering PCB:', error);
    }
  }, [canvas, drawGrid, drawBoardOutline, drawComponents, drawRoutes]);

  // Re-render when netlist changes (but not when positions change)
  useEffect(() => {
    if (canvas && netlist && shouldRedrawComponents.current) {
      console.log('Re-rendering PCB due to netlist change');
      renderPCB();
      shouldRedrawComponents.current = false;
    }
  }, [canvas, netlist, renderPCB]);

  // Control functions
  const handleZoomIn = () => {
    if (canvas) {
      const newZoom = Math.min(zoom * 1.2, 20);
      canvas.setZoom(newZoom);
      setZoom(newZoom);
    }
  };

  const handleZoomOut = () => {
    if (canvas) {
      const newZoom = Math.max(zoom / 1.2, 0.01);
      canvas.setZoom(newZoom);
      setZoom(newZoom);
    }
  };

  const handleResetView = () => {
    if (canvas) {
      canvas.setZoom(1);
      canvas.setViewportTransform([1, 0, 0, 1, 0, 0]);
      setZoom(1);
    }
  };

  const toggleLayerVisibility = (layerId: number) => {
    setLayerVisibility(prev => ({
      ...prev,
      [layerId]: !prev[layerId]
    }));
  };

  return (
    <div className={`pcb-canvas-container ${className}`}>
      <div className="pcb-canvas-toolbar">
        <div className="toolbar-group">
          <button onClick={handleZoomIn} title="Zoom In">
            <ZoomIn size={16} />
          </button>
          <button onClick={handleZoomOut} title="Zoom Out">
            <ZoomOut size={16} />
          </button>
          <button onClick={handleResetView} title="Reset View">
            <RotateCcw size={16} />
          </button>
          <span className="zoom-indicator">{Math.round(zoom * 100)}%</span>
        </div>

        <div className="toolbar-group">
          <button title="Toggle Grid">
            <Grid size={16} />
          </button>
        </div>

        {netlist?.layers && (
          <div className="toolbar-group layers-panel">
            <Layers size={16} />
            <div className="layers-dropdown">
              {netlist.layers.map(layer => (
                <div key={layer.layer_id} className="layer-item">
                  <button
                    onClick={() => toggleLayerVisibility(layer.layer_id)}
                    className={`layer-toggle ${layerVisibility[layer.layer_id] ? 'visible' : 'hidden'}`}
                    title={`Toggle ${layer.name}`}
                  >
                    {layerVisibility[layer.layer_id] ? <Eye size={14} /> : <EyeOff size={14} />}
                  </button>
                  <span className="layer-name">{layer.name}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="pcb-canvas-wrapper">
        <canvas
          ref={canvasRef}
          className="pcb-canvas"
          width={width}
          height={height}
        />
        
      </div>

      <div className="pcb-canvas-status">
        <span>Zoom: {Math.round(zoom * 100)}%</span>
        {selectedComponent && (
          <span>Selected: {selectedComponent.reference}</span>
        )}
        {netlist && (
          <span>
            Components: {netlist.components.length} | 
            Nets: {netlist.nets.length} | 
            Layers: {netlist.layer_count}
          </span>
        )}
      </div>
    </div>
  );
};

export default PCBCanvas;