import React, { useRef, useEffect, useState, useCallback } from 'react';
import * as fabric from 'fabric';
import { ComponentType, PCBViewerProps, Component } from '../../types/netlist';
import ComponentDescriptionBox from './ComponentDescriptionBox';

interface PCBCanvasProps extends PCBViewerProps {
  width?: number;
  height?: number;
  className?: string;
}

const PCBCanvas: React.FC<PCBCanvasProps> = ({
  netlist,
  routes = [],
  onComponentSelect,
  onComponentPositionChange,
  showGrid = true,
  gridSize = 10,
  width = 800,
  height = 600,
  className = ''
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [canvas, setCanvas] = useState<fabric.Canvas | null>(null);
  const [selectedComponent, setSelectedComponent] = useState<Component | null>(null);
  const [selectedComponentPosition, setSelectedComponentPosition] = useState<{ x: number; y: number; rotation: number } | null>(null);
  const componentObjectsRef = useRef<Map<string, fabric.Group>>(new Map());

  // Initialize Fabric.js canvas
  useEffect(() => {
    if (!canvasRef.current) return;

    console.log('Initializing simple PCB canvas...');

    try {
      const fabricCanvas = new fabric.Canvas(canvasRef.current, {
        width,
        height,
        backgroundColor: '#1a1a1a',
        selection: true,
        preserveObjectStacking: true
      });

      // Enable mouse wheel zoom
      fabricCanvas.on('mouse:wheel', (opt: any) => {
        const delta = opt.e.deltaY;
        let zoom = fabricCanvas.getZoom();
        zoom *= 0.999 ** delta;
        
        if (zoom > 20) zoom = 20;
        if (zoom < 0.01) zoom = 0.01;
        
        fabricCanvas.zoomToPoint(new fabric.Point(opt.e.offsetX, opt.e.offsetY), zoom);
        opt.e.preventDefault();
        opt.e.stopPropagation();
      });

      setCanvas(fabricCanvas);

      return () => {
        fabricCanvas.dispose();
      };
    } catch (error) {
      console.error('Error initializing canvas:', error);
    }
  }, [width, height]);

  // Clear selection when clicking empty area
  useEffect(() => {
    if (canvas) {
      canvas.on('selection:cleared', () => {
        setSelectedComponent(null);
        setSelectedComponentPosition(null);
      });
    }
  }, [canvas]);

  // Draw grid
  const drawGrid = useCallback(() => {
    if (!canvas || !showGrid) return;

    try {
      // Vertical lines
      for (let i = 0; i <= width; i += gridSize) {
        const line = new fabric.Line([i, 0, i, height], {
          stroke: '#555',
          strokeWidth: 1,
          selectable: false,
          evented: false,
          opacity: 0.7
        });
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
        canvas.add(line);
      }
    } catch (error) {
      console.error('Error drawing grid:', error);
    }
  }, [canvas, showGrid, gridSize, width, height]);

  // Draw board outline
  const drawBoardOutline = useCallback(() => {
    if (!canvas || !netlist?.board_dimensions) return;

    try {
      const { width: boardWidth = 100, height: boardHeight = 80 } = netlist.board_dimensions;
      
      const boardOutline = new fabric.Rect({
        left: 50,
        top: 50,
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

  // Create selectable component
  const createSelectableComponent = useCallback((component: any, index: number) => {
    try {
      const shapes: fabric.Object[] = [];
      const size = 20;
      // Use actual component position if available, otherwise use grid layout
      const x = component.x || (100 + (index % 10) * 60);
      const y = component.y || (100 + Math.floor(index / 10) * 60);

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

      // Add component label
      const label = new fabric.Text(component.reference || `C${index}`, {
        fontSize: 10,
        fill: '#FFFFFF',
        fontFamily: 'Arial',
        originX: 'center',
        originY: 'center',
        top: -15
      });
      shapes.push(label);

      // Create group for selection and movement
      const group = new fabric.Group(shapes, {
        left: x,
        top: y,
        selectable: true,
        evented: true,
        hasControls: true,
        hasBorders: true,
        borderColor: '#00FFFF',
        cornerColor: '#00FFFF',
        cornerSize: 6
      });

      // Store component data
      (group as any).componentData = component;

      // Handle selection events
      group.on('selected', () => {
        setSelectedComponent(component);
        setSelectedComponentPosition({
          x: group.left || 0,
          y: group.top || 0,
          rotation: group.angle || 0
        });
        if (onComponentSelect) {
          onComponentSelect(component);
        }
      });

      group.on('deselected', () => {
        setSelectedComponent(null);
        setSelectedComponentPosition(null);
      });

      // Handle movement
      group.on('moving', () => {
        const newPos = {
          x: group.left || 0,
          y: group.top || 0,
          rotation: group.angle || 0
        };
        setSelectedComponentPosition(newPos);
      });

      group.on('modified', () => {
        const newPos = {
          x: group.left || 0,
          y: group.top || 0,
          rotation: group.angle || 0
        };
        setSelectedComponentPosition(newPos);
        if (onComponentPositionChange) {
          onComponentPositionChange(component.reference, newPos);
        }
      });

      return group;
    } catch (error) {
      console.error('Error creating component:', error);
      // Return simple fallback
      const fallback = new fabric.Rect({
        left: 100 + (index % 10) * 60,
        top: 100 + Math.floor(index / 10) * 60,
        width: 20,
        height: 20,
        fill: '#ff0000',
        stroke: '#000000',
        strokeWidth: 1,
        selectable: true
      });
      return fallback;
    }
  }, [onComponentSelect, onComponentPositionChange]);

  // Draw components
  const drawComponents = useCallback(() => {
    if (!canvas || !netlist?.components) return;

    try {
      console.log('Drawing components:', netlist.components.length);
      
      // Clear existing components
      componentObjectsRef.current.clear();
      
      netlist.components.forEach((component, index) => {
        try {
          const componentGroup = createSelectableComponent(component, index);
          if (componentGroup) {
            canvas.add(componentGroup);
            componentObjectsRef.current.set(component.reference, componentGroup as fabric.Group);
          }
        } catch (error) {
          console.error(`Error drawing component ${component.reference}:`, error);
        }
      });
    } catch (error) {
      console.error('Error in drawComponents:', error);
    }
  }, [canvas, netlist?.components, createSelectableComponent]);

  // Render PCB content
  const renderPCB = useCallback(() => {
    if (!canvas) return;

    try {
      console.log('Rendering PCB content...');
      
      // Clear canvas
      canvas.clear();
      
      // Draw components
      drawGrid();
      drawBoardOutline();
      drawComponents();
      
      canvas.renderAll();
      console.log('PCB render complete');
    } catch (error) {
      console.error('Error rendering PCB:', error);
    }
  }, [canvas, drawGrid, drawBoardOutline, drawComponents]);

  // Re-render when dependencies change
  useEffect(() => {
    if (canvas && netlist) {
      console.log('Re-rendering PCB due to netlist change');
      renderPCB();
    }
  }, [canvas, netlist, renderPCB]);

  return (
    <div className={`pcb-canvas-container ${className}`} style={{
      border: '2px solid #555',
      borderRadius: '8px',
      backgroundColor: '#2a2a2a',
      padding: '10px',
      position: 'relative'
    }}>
      <div style={{ marginBottom: '10px', color: '#ccc', fontSize: '14px' }}>
        Interactive PCB Canvas - {netlist?.components?.length || 0} components
        {selectedComponent && ` | Selected: ${selectedComponent.reference}`}
      </div>
      
      <div style={{ position: 'relative', display: 'inline-block' }}>
        <canvas
          ref={canvasRef}
          style={{
            border: '1px solid #444',
            borderRadius: '4px'
          }}
          width={width}
          height={height}
        />
        
        {/* Component Description Box */}
        <div style={{
          position: 'absolute',
          top: '10px',
          left: '10px',
          zIndex: 1000
        }}>
          <ComponentDescriptionBox
            selectedComponent={selectedComponent}
            position={selectedComponentPosition}
            className="canvas-description-box"
          />
        </div>
      </div>
      
      <div style={{ marginTop: '10px', color: '#888', fontSize: '12px' }}>
        💡 Click to select • Drag to move • Mouse wheel to zoom
      </div>
    </div>
  );
};

export default PCBCanvas;