import React, { useState, useCallback, useEffect, useRef } from 'react';
import {
  Grid,
  Grid3x3,
  AlignLeft,
  AlignCenter,
  AlignRight,
  AlignJustify,
  Move,
  RotateCw,
  Square,
  Circle,
  Crosshair,
  Eye,
  EyeOff,
  Settings,
  Ruler,
  Plus,
  Minus,
  Lock,
  Unlock,
  Target
} from 'lucide-react';
import * as fabric from 'fabric';
import './GridSystem.css';

export interface GridSettings {
  enabled: boolean;
  visible: boolean;
  size: number; // in current units
  subdivisions: number;
  color: string;
  opacity: number;
  style: 'dots' | 'lines' | 'cross';
  majorGridEnabled: boolean;
  majorGridMultiplier: number;
  majorGridColor: string;
}

export interface SnapSettings {
  enabled: boolean;
  snapToGrid: boolean;
  snapToObjects: boolean;
  snapToGuides: boolean;
  snapTolerance: number; // in pixels
  showSnapIndicators: boolean;
}

export interface RulerSettings {
  enabled: boolean;
  visible: boolean;
  position: 'top-left' | 'all-sides';
  units: 'mm' | 'mil' | 'inch';
  color: string;
  backgroundColor: string;
  fontSize: number;
  tickSpacing: number;
  showSubTicks: boolean;
}

export interface AlignmentGuide {
  id: string;
  type: 'horizontal' | 'vertical';
  position: number;
  color: string;
  temporary: boolean;
  label?: string;
}

export interface GridSystemProps {
  canvas: fabric.Canvas | null;
  enabled: boolean;
  units: 'mm' | 'mil' | 'inch';
  scale: number; // pixels per unit
  canvasWidth: number;
  canvasHeight: number;
  onGridChange?: (settings: GridSettings) => void;
  onSnapChange?: (settings: SnapSettings) => void;
  className?: string;
}

export interface GridSystemState {
  gridSettings: GridSettings;
  snapSettings: SnapSettings;
  rulerSettings: RulerSettings;
  alignmentGuides: AlignmentGuide[];
  isSnapActive: boolean;
  snapPreview: { x: number; y: number } | null;
  showSettings: boolean;
}

const GridSystem: React.FC<GridSystemProps> = ({
  canvas,
  enabled,
  units,
  scale,
  canvasWidth,
  canvasHeight,
  onGridChange,
  onSnapChange,
  className = ''
}) => {
  const [state, setState] = useState<GridSystemState>({
    gridSettings: {
      enabled: true,
      visible: true,
      size: units === 'mm' ? 1 : units === 'mil' ? 50 : 0.05,
      subdivisions: 5,
      color: '#333333',
      opacity: 0.6,
      style: 'dots',
      majorGridEnabled: true,
      majorGridMultiplier: 5,
      majorGridColor: '#555555'
    },
    snapSettings: {
      enabled: true,
      snapToGrid: true,
      snapToObjects: true,
      snapToGuides: true,
      snapTolerance: 10,
      showSnapIndicators: true
    },
    rulerSettings: {
      enabled: true,
      visible: true,
      position: 'top-left',
      units,
      color: '#CCCCCC',
      backgroundColor: '#2D2D2D',
      fontSize: 10,
      tickSpacing: units === 'mm' ? 1 : units === 'mil' ? 50 : 0.05,
      showSubTicks: true
    },
    alignmentGuides: [],
    isSnapActive: false,
    snapPreview: null,
    showSettings: false
  });

  const gridObjectsRef = useRef<fabric.Object[]>([]);
  const rulerObjectsRef = useRef<fabric.Object[]>([]);
  const guideObjectsRef = useRef<Map<string, fabric.Object>>(new Map());
  const snapIndicatorRef = useRef<fabric.Circle | null>(null);

  // Unit conversion utilities
  const unitsToPixels = useCallback((value: number): number => {
    return value * scale;
  }, [scale]);

  const pixelsToUnits = useCallback((pixels: number): number => {
    return pixels / scale;
  }, [scale]);

  // Grid rendering
  const createGridPattern = useCallback((): fabric.Object[] => {
    const objects: fabric.Object[] = [];
    const { gridSettings } = state;
    
    if (!gridSettings.enabled || !gridSettings.visible) return objects;

    const gridSpacing = unitsToPixels(gridSettings.size);
    const majorSpacing = gridSpacing * gridSettings.majorGridMultiplier;

    // Calculate grid bounds with some padding
    const padding = gridSpacing * 2;
    const startX = -padding;
    const endX = canvasWidth + padding;
    const startY = -padding;
    const endY = canvasHeight + padding;

    if (gridSettings.style === 'lines') {
      // Vertical lines
      for (let x = startX; x <= endX; x += gridSpacing) {
        const isMajor = gridSettings.majorGridEnabled && 
          Math.abs(x % majorSpacing) < 1;
        
        const line = new fabric.Line([x, startY, x, endY], {
          stroke: isMajor ? gridSettings.majorGridColor : gridSettings.color,
          strokeWidth: isMajor ? 1 : 0.5,
          opacity: gridSettings.opacity,
          selectable: false,
          evented: false,
          excludeFromExport: true
        });
        objects.push(line);
      }

      // Horizontal lines
      for (let y = startY; y <= endY; y += gridSpacing) {
        const isMajor = gridSettings.majorGridEnabled && 
          Math.abs(y % majorSpacing) < 1;
        
        const line = new fabric.Line([startX, y, endX, y], {
          stroke: isMajor ? gridSettings.majorGridColor : gridSettings.color,
          strokeWidth: isMajor ? 1 : 0.5,
          opacity: gridSettings.opacity,
          selectable: false,
          evented: false,
          excludeFromExport: true
        });
        objects.push(line);
      }
    } else if (gridSettings.style === 'dots') {
      // Grid dots
      for (let x = startX; x <= endX; x += gridSpacing) {
        for (let y = startY; y <= endY; y += gridSpacing) {
          const isMajor = gridSettings.majorGridEnabled && 
            Math.abs(x % majorSpacing) < 1 && Math.abs(y % majorSpacing) < 1;
          
          const dot = new fabric.Circle({
            left: x - (isMajor ? 1.5 : 1),
            top: y - (isMajor ? 1.5 : 1),
            radius: isMajor ? 1.5 : 1,
            fill: isMajor ? gridSettings.majorGridColor : gridSettings.color,
            opacity: gridSettings.opacity,
            selectable: false,
            evented: false,
            excludeFromExport: true
          });
          objects.push(dot);
        }
      }
    } else if (gridSettings.style === 'cross') {
      // Cross marks
      for (let x = startX; x <= endX; x += gridSpacing) {
        for (let y = startY; y <= endY; y += gridSpacing) {
          const isMajor = gridSettings.majorGridEnabled && 
            Math.abs(x % majorSpacing) < 1 && Math.abs(y % majorSpacing) < 1;
          
          const size = isMajor ? 4 : 2;
          const strokeWidth = isMajor ? 1 : 0.5;
          const color = isMajor ? gridSettings.majorGridColor : gridSettings.color;

          // Horizontal line
          const hLine = new fabric.Line([x - size, y, x + size, y], {
            stroke: color,
            strokeWidth,
            opacity: gridSettings.opacity,
            selectable: false,
            evented: false,
            excludeFromExport: true
          });
          objects.push(hLine);

          // Vertical line
          const vLine = new fabric.Line([x, y - size, x, y + size], {
            stroke: color,
            strokeWidth,
            opacity: gridSettings.opacity,
            selectable: false,
            evented: false,
            excludeFromExport: true
          });
          objects.push(vLine);
        }
      }
    }

    return objects;
  }, [state.gridSettings, unitsToPixels, canvasWidth, canvasHeight]);

  // Ruler rendering
  const createRulers = useCallback((): fabric.Object[] => {
    const objects: fabric.Object[] = [];
    const { rulerSettings } = state;
    
    if (!rulerSettings.enabled || !rulerSettings.visible) return objects;

    const tickSpacing = unitsToPixels(rulerSettings.tickSpacing);
    const subTickSpacing = tickSpacing / 5;

    // Top ruler
    const topRuler = new fabric.Rect({
      left: 0,
      top: 0,
      width: canvasWidth,
      height: 25,
      fill: rulerSettings.backgroundColor,
      opacity: 0.9,
      selectable: false,
      evented: false,
      excludeFromExport: true
    });
    objects.push(topRuler);

    // Left ruler
    const leftRuler = new fabric.Rect({
      left: 0,
      top: 0,
      width: 25,
      height: canvasHeight,
      fill: rulerSettings.backgroundColor,
      opacity: 0.9,
      selectable: false,
      evented: false,
      excludeFromExport: true
    });
    objects.push(leftRuler);

    // Top ruler ticks and labels
    for (let x = 0; x <= canvasWidth; x += tickSpacing) {
      const value = pixelsToUnits(x);
      
      // Major tick
      const majorTick = new fabric.Line([x, 20, x, 25], {
        stroke: rulerSettings.color,
        strokeWidth: 1,
        selectable: false,
        evented: false,
        excludeFromExport: true
      });
      objects.push(majorTick);

      // Label
      if (x % (tickSpacing * 2) === 0) { // Show every other label to avoid crowding
        const label = new fabric.Text(value.toFixed(1), {
          left: x + 2,
          top: 2,
          fontSize: rulerSettings.fontSize,
          fill: rulerSettings.color,
          fontFamily: 'Arial',
          selectable: false,
          evented: false,
          excludeFromExport: true
        });
        objects.push(label);
      }

      // Sub ticks
      if (rulerSettings.showSubTicks) {
        for (let i = 1; i < 5; i++) {
          const subX = x + i * subTickSpacing;
          if (subX <= canvasWidth) {
            const subTick = new fabric.Line([subX, 22, subX, 25], {
              stroke: rulerSettings.color,
              strokeWidth: 0.5,
              opacity: 0.7,
              selectable: false,
              evented: false,
              excludeFromExport: true
            });
            objects.push(subTick);
          }
        }
      }
    }

    // Left ruler ticks and labels
    for (let y = 0; y <= canvasHeight; y += tickSpacing) {
      const value = pixelsToUnits(y);
      
      // Major tick
      const majorTick = new fabric.Line([20, y, 25, y], {
        stroke: rulerSettings.color,
        strokeWidth: 1,
        selectable: false,
        evented: false,
        excludeFromExport: true
      });
      objects.push(majorTick);

      // Label (rotated)
      if (y % (tickSpacing * 2) === 0) {
        const label = new fabric.Text(value.toFixed(1), {
          left: 2,
          top: y + 2,
          fontSize: rulerSettings.fontSize,
          fill: rulerSettings.color,
          fontFamily: 'Arial',
          angle: -90,
          selectable: false,
          evented: false,
          excludeFromExport: true
        });
        objects.push(label);
      }

      // Sub ticks
      if (rulerSettings.showSubTicks) {
        for (let i = 1; i < 5; i++) {
          const subY = y + i * subTickSpacing;
          if (subY <= canvasHeight) {
            const subTick = new fabric.Line([22, subY, 25, subY], {
              stroke: rulerSettings.color,
              strokeWidth: 0.5,
              opacity: 0.7,
              selectable: false,
              evented: false,
              excludeFromExport: true
            });
            objects.push(subTick);
          }
        }
      }
    }

    // Unit label in corner
    const unitLabel = new fabric.Text(units, {
      left: 2,
      top: 15,
      fontSize: rulerSettings.fontSize - 2,
      fill: rulerSettings.color,
      fontFamily: 'Arial',
      fontWeight: 'bold',
      selectable: false,
      evented: false,
      excludeFromExport: true
    });
    objects.push(unitLabel);

    return objects;
  }, [state.rulerSettings, unitsToPixels, pixelsToUnits, canvasWidth, canvasHeight, units]);

  // Snap functionality
  const snapToGrid = useCallback((point: { x: number; y: number }): { x: number; y: number } => {
    if (!state.snapSettings.snapToGrid || !state.gridSettings.enabled) return point;

    const gridSpacing = unitsToPixels(state.gridSettings.size);
    const snappedX = Math.round(point.x / gridSpacing) * gridSpacing;
    const snappedY = Math.round(point.y / gridSpacing) * gridSpacing;

    return { x: snappedX, y: snappedY };
  }, [state.snapSettings.snapToGrid, state.gridSettings.enabled, state.gridSettings.size, unitsToPixels]);

  const snapToObjects = useCallback((point: { x: number; y: number }, targetObject?: fabric.Object): { x: number; y: number } => {
    if (!state.snapSettings.snapToObjects || !canvas) return point;

    const tolerance = state.snapSettings.snapTolerance;
    let closestPoint = point;
    let minDistance = tolerance;

    canvas.getObjects().forEach(obj => {
      if (obj === targetObject || !obj.selectable) return;

      const objBounds = obj.getBoundingRect();
      const snapPoints = [
        { x: objBounds.left, y: objBounds.top }, // Top-left
        { x: objBounds.left + objBounds.width / 2, y: objBounds.top }, // Top-center
        { x: objBounds.left + objBounds.width, y: objBounds.top }, // Top-right
        { x: objBounds.left, y: objBounds.top + objBounds.height / 2 }, // Middle-left
        { x: objBounds.left + objBounds.width / 2, y: objBounds.top + objBounds.height / 2 }, // Center
        { x: objBounds.left + objBounds.width, y: objBounds.top + objBounds.height / 2 }, // Middle-right
        { x: objBounds.left, y: objBounds.top + objBounds.height }, // Bottom-left
        { x: objBounds.left + objBounds.width / 2, y: objBounds.top + objBounds.height }, // Bottom-center
        { x: objBounds.left + objBounds.width, y: objBounds.top + objBounds.height } // Bottom-right
      ];

      snapPoints.forEach(snapPoint => {
        const distance = Math.sqrt(
          Math.pow(point.x - snapPoint.x, 2) + Math.pow(point.y - snapPoint.y, 2)
        );

        if (distance < minDistance) {
          minDistance = distance;
          closestPoint = snapPoint;
        }
      });
    });

    return closestPoint;
  }, [state.snapSettings.snapToObjects, state.snapSettings.snapTolerance, canvas]);

  const performSnap = useCallback((point: { x: number; y: number }, targetObject?: fabric.Object): { x: number; y: number } => {
    let snappedPoint = point;

    if (state.snapSettings.enabled) {
      // Try grid snap first
      if (state.snapSettings.snapToGrid) {
        const gridSnapped = snapToGrid(point);
        const gridDistance = Math.sqrt(
          Math.pow(point.x - gridSnapped.x, 2) + Math.pow(point.y - gridSnapped.y, 2)
        );
        
        if (gridDistance <= state.snapSettings.snapTolerance) {
          snappedPoint = gridSnapped;
        }
      }

      // Try object snap if grid snap didn't work
      if (snappedPoint === point && state.snapSettings.snapToObjects) {
        snappedPoint = snapToObjects(point, targetObject);
      }
    }

    return snappedPoint;
  }, [state.snapSettings, snapToGrid, snapToObjects]);

  // Snap indicator
  const showSnapIndicator = useCallback((point: { x: number; y: number }) => {
    if (!canvas || !state.snapSettings.showSnapIndicators) return;

    // Remove existing indicator
    if (snapIndicatorRef.current) {
      canvas.remove(snapIndicatorRef.current);
    }

    // Create new indicator
    const indicator = new fabric.Circle({
      left: point.x - 5,
      top: point.y - 5,
      radius: 5,
      fill: 'transparent',
      stroke: '#00FFFF',
      strokeWidth: 2,
      selectable: false,
      evented: false,
      excludeFromExport: true
    });

    snapIndicatorRef.current = indicator;
    canvas.add(indicator);
    canvas.renderAll();

    // Auto-hide after a short delay
    setTimeout(() => {
      if (snapIndicatorRef.current === indicator) {
        canvas.remove(indicator);
        snapIndicatorRef.current = null;
        canvas.renderAll();
      }
    }, 1000);
  }, [canvas, state.snapSettings.showSnapIndicators]);

  // Canvas event handlers for snapping
  const handleObjectMoving = useCallback((e: any) => {
    if (!state.snapSettings.enabled) return;

    const obj = e.target;
    if (!obj) return;

    const objCenter = obj.getCenterPoint();
    const snappedPoint = performSnap(objCenter, obj);

    if (snappedPoint.x !== objCenter.x || snappedPoint.y !== objCenter.y) {
      obj.setXY(snappedPoint, 'center', 'center');
      showSnapIndicator(snappedPoint);
      setState(prev => ({ ...prev, isSnapActive: true }));
    } else {
      setState(prev => ({ ...prev, isSnapActive: false }));
    }
  }, [state.snapSettings.enabled, performSnap, showSnapIndicator]);

  // Render grid and rulers
  const renderGridAndRulers = useCallback(() => {
    if (!canvas) return;

    // Clear existing grid objects
    gridObjectsRef.current.forEach(obj => canvas.remove(obj));
    gridObjectsRef.current = [];

    // Clear existing ruler objects
    rulerObjectsRef.current.forEach(obj => canvas.remove(obj));
    rulerObjectsRef.current = [];

    // Create and add grid
    const gridObjects = createGridPattern();
    gridObjects.forEach(obj => {
      canvas.add(obj);
      canvas.sendObjectToBack(obj); // Send to back
    });
    gridObjectsRef.current = gridObjects;

    // Create and add rulers
    const rulerObjects = createRulers();
    rulerObjects.forEach(obj => {
      canvas.add(obj);
      canvas.bringObjectToFront(obj); // Bring to front
    });
    rulerObjectsRef.current = rulerObjects;

    canvas.renderAll();
  }, [canvas, createGridPattern, createRulers]);

  // Alignment guides
  const addAlignmentGuide = useCallback((type: 'horizontal' | 'vertical', position: number) => {
    const guide: AlignmentGuide = {
      id: `guide_${Date.now()}`,
      type,
      position,
      color: '#FF6B6B',
      temporary: false
    };

    setState(prev => ({
      ...prev,
      alignmentGuides: [...prev.alignmentGuides, guide]
    }));
  }, []);

  const removeAlignmentGuide = useCallback((id: string) => {
    setState(prev => ({
      ...prev,
      alignmentGuides: prev.alignmentGuides.filter(g => g.id !== id)
    }));
  }, []);

  // Setup canvas event listeners
  useEffect(() => {
    if (!canvas) return;

    canvas.on('object:moving', handleObjectMoving);

    return () => {
      canvas.off('object:moving', handleObjectMoving);
    };
  }, [canvas, handleObjectMoving]);

  // Re-render when settings change
  useEffect(() => {
    if (enabled) {
      renderGridAndRulers();
    }
  }, [enabled, state.gridSettings, state.rulerSettings, renderGridAndRulers]);

  // Trigger callbacks
  useEffect(() => {
    if (onGridChange) {
      onGridChange(state.gridSettings);
    }
  }, [state.gridSettings, onGridChange]);

  useEffect(() => {
    if (onSnapChange) {
      onSnapChange(state.snapSettings);
    }
  }, [state.snapSettings, onSnapChange]);

  if (!enabled) return null;

  return (
    <div className={`grid-system ${className}`}>
      {/* Grid Controls */}
      <div className="grid-toolbar">
        <div className="control-group">
          <button
            className={`control-btn ${state.gridSettings.visible ? 'active' : ''}`}
            onClick={() => setState(prev => ({
              ...prev,
              gridSettings: { ...prev.gridSettings, visible: !prev.gridSettings.visible }
            }))}
            title="Toggle Grid Visibility"
          >
            <Grid size={16} />
            <span>Grid</span>
          </button>

          <button
            className={`control-btn ${state.snapSettings.enabled ? 'active' : ''}`}
            onClick={() => setState(prev => ({
              ...prev,
              snapSettings: { ...prev.snapSettings, enabled: !prev.snapSettings.enabled }
            }))}
            title="Toggle Snap"
          >
            <Target size={16} />
            <span>Snap</span>
          </button>

          <button
            className={`control-btn ${state.rulerSettings.visible ? 'active' : ''}`}
            onClick={() => setState(prev => ({
              ...prev,
              rulerSettings: { ...prev.rulerSettings, visible: !prev.rulerSettings.visible }
            }))}
            title="Toggle Rulers"
          >
            <Ruler size={16} />
            <span>Rulers</span>
          </button>
        </div>

        <div className="control-group">
          <button
            className="control-btn"
            onClick={() => setState(prev => ({ ...prev, showSettings: !prev.showSettings }))}
            title="Grid Settings"
          >
            <Settings size={16} />
          </button>
        </div>
      </div>

      {/* Quick Grid Size Controls */}
      <div className="grid-size-controls">
        <span>Grid: {state.gridSettings.size} {units}</span>
        <div className="size-buttons">
          <button
            onClick={() => setState(prev => ({
              ...prev,
              gridSettings: {
                ...prev.gridSettings,
                size: Math.max(0.1, prev.gridSettings.size / 2)
              }
            }))}
            title="Decrease Grid Size"
          >
            <Minus size={14} />
          </button>
          <button
            onClick={() => setState(prev => ({
              ...prev,
              gridSettings: {
                ...prev.gridSettings,
                size: prev.gridSettings.size * 2
              }
            }))}
            title="Increase Grid Size"
          >
            <Plus size={14} />
          </button>
        </div>
      </div>

      {/* Settings Panel */}
      {state.showSettings && (
        <div className="grid-settings-panel">
          <h4>Grid & Snap Settings</h4>
          
          {/* Grid Settings */}
          <div className="settings-section">
            <h5>Grid</h5>
            <div className="setting-row">
              <label>Size ({units}):</label>
              <input
                type="number"
                min="0.01"
                step="0.1"
                value={state.gridSettings.size}
                onChange={(e) => setState(prev => ({
                  ...prev,
                  gridSettings: { ...prev.gridSettings, size: Number(e.target.value) }
                }))}
              />
            </div>
            
            <div className="setting-row">
              <label>Style:</label>
              <select
                value={state.gridSettings.style}
                onChange={(e) => setState(prev => ({
                  ...prev,
                  gridSettings: { ...prev.gridSettings, style: e.target.value as 'dots' | 'lines' | 'cross' }
                }))}
              >
                <option value="dots">Dots</option>
                <option value="lines">Lines</option>
                <option value="cross">Cross</option>
              </select>
            </div>
            
            <div className="setting-row">
              <label>Opacity:</label>
              <input
                type="range"
                min="0.1"
                max="1"
                step="0.1"
                value={state.gridSettings.opacity}
                onChange={(e) => setState(prev => ({
                  ...prev,
                  gridSettings: { ...prev.gridSettings, opacity: Number(e.target.value) }
                }))}
              />
              <span>{(state.gridSettings.opacity * 100).toFixed(0)}%</span>
            </div>
            
            <div className="setting-row">
              <label>Color:</label>
              <input
                type="color"
                value={state.gridSettings.color}
                onChange={(e) => setState(prev => ({
                  ...prev,
                  gridSettings: { ...prev.gridSettings, color: e.target.value }
                }))}
              />
            </div>
          </div>

          {/* Snap Settings */}
          <div className="settings-section">
            <h5>Snap</h5>
            <div className="setting-row">
              <label>
                <input
                  type="checkbox"
                  checked={state.snapSettings.snapToGrid}
                  onChange={(e) => setState(prev => ({
                    ...prev,
                    snapSettings: { ...prev.snapSettings, snapToGrid: e.target.checked }
                  }))}
                />
                Snap to Grid
              </label>
            </div>
            
            <div className="setting-row">
              <label>
                <input
                  type="checkbox"
                  checked={state.snapSettings.snapToObjects}
                  onChange={(e) => setState(prev => ({
                    ...prev,
                    snapSettings: { ...prev.snapSettings, snapToObjects: e.target.checked }
                  }))}
                />
                Snap to Objects
              </label>
            </div>
            
            <div className="setting-row">
              <label>Tolerance (px):</label>
              <input
                type="number"
                min="1"
                max="50"
                value={state.snapSettings.snapTolerance}
                onChange={(e) => setState(prev => ({
                  ...prev,
                  snapSettings: { ...prev.snapSettings, snapTolerance: Number(e.target.value) }
                }))}
              />
            </div>
          </div>
        </div>
      )}

      {/* Snap Status Indicator */}
      {state.isSnapActive && (
        <div className="snap-indicator">
          <Target size={12} />
          <span>Snapped</span>
        </div>
      )}
    </div>
  );
};

export default GridSystem;