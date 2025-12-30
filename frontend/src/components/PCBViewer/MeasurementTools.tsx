import React, { useState, useCallback, useRef, useEffect } from 'react';
import {
  Ruler,
  Triangle,
  Square,
  Crosshair,
  RotateCw,
  Move,
  X,
  Eye,
  EyeOff,
  Trash2,
  Copy,
  Settings,
  Grid,
  Plus,
  Minus
} from 'lucide-react';
import * as fabric from 'fabric';
import './MeasurementTools.css';

export interface MeasurementPoint {
  x: number;
  y: number;
  id: string;
}

export interface DistanceMeasurement {
  id: string;
  type: 'distance';
  points: [MeasurementPoint, MeasurementPoint];
  distance: number;
  units: 'mm' | 'mil' | 'inch';
  label?: string;
  visible: boolean;
  color: string;
  timestamp: number;
}

export interface AreaMeasurement {
  id: string;
  type: 'area';
  points: MeasurementPoint[];
  area: number;
  perimeter: number;
  units: 'mm' | 'mil' | 'inch';
  label?: string;
  visible: boolean;
  color: string;
  timestamp: number;
}

export interface AngleMeasurement {
  id: string;
  type: 'angle';
  points: [MeasurementPoint, MeasurementPoint, MeasurementPoint]; // vertex, point1, point2
  angle: number; // in degrees
  label?: string;
  visible: boolean;
  color: string;
  timestamp: number;
}

export type Measurement = DistanceMeasurement | AreaMeasurement | AngleMeasurement;

export interface MeasurementToolsProps {
  canvas: fabric.Canvas | null;
  enabled: boolean;
  units: 'mm' | 'mil' | 'inch';
  scale: number; // pixels per unit
  onMeasurementsChange?: (measurements: Measurement[]) => void;
  className?: string;
}

export interface MeasurementToolsState {
  activeTool: 'distance' | 'area' | 'angle' | null;
  measurements: Measurement[];
  currentMeasurement: Partial<Measurement> | null;
  tempPoints: MeasurementPoint[];
  showLabels: boolean;
  showGrid: boolean;
  precision: number;
  defaultColor: string;
}

const MeasurementTools: React.FC<MeasurementToolsProps> = ({
  canvas,
  enabled,
  units,
  scale,
  onMeasurementsChange,
  className = ''
}) => {
  const [state, setState] = useState<MeasurementToolsState>({
    activeTool: null,
    measurements: [],
    currentMeasurement: null,
    tempPoints: [],
    showLabels: true,
    showGrid: false,
    precision: 3,
    defaultColor: '#00FFFF'
  });

  const measurementObjectsRef = useRef<Map<string, fabric.Object[]>>(new Map());
  const isCapturingRef = useRef(false);

  // Unit conversion utilities
  const convertUnits = useCallback((value: number, fromUnit: string, toUnit: string): number => {
    const mmToInch = 0.0393701;
    const mmToMil = 39.3701;
    
    let valueInMm = value;
    
    // Convert to mm first
    switch (fromUnit) {
      case 'inch':
        valueInMm = value / mmToInch;
        break;
      case 'mil':
        valueInMm = value / mmToMil;
        break;
      case 'mm':
      default:
        valueInMm = value;
        break;
    }
    
    // Convert from mm to target unit
    switch (toUnit) {
      case 'inch':
        return valueInMm * mmToInch;
      case 'mil':
        return valueInMm * mmToMil;
      case 'mm':
      default:
        return valueInMm;
    }
  }, []);

  const pixelsToUnits = useCallback((pixels: number): number => {
    return pixels / scale;
  }, [scale]);

  const unitsToPixels = useCallback((unitValue: number): number => {
    return unitValue * scale;
  }, [scale]);

  const formatMeasurement = useCallback((value: number, unit: string, precision: number = 3): string => {
    return `${value.toFixed(precision)} ${unit}`;
  }, []);

  // Distance calculation
  const calculateDistance = useCallback((p1: MeasurementPoint, p2: MeasurementPoint): number => {
    const dx = p2.x - p1.x;
    const dy = p2.y - p1.y;
    return Math.sqrt(dx * dx + dy * dy);
  }, []);

  // Area calculation using shoelace formula
  const calculateArea = useCallback((points: MeasurementPoint[]): { area: number; perimeter: number } => {
    if (points.length < 3) return { area: 0, perimeter: 0 };

    let area = 0;
    let perimeter = 0;
    const n = points.length;

    for (let i = 0; i < n; i++) {
      const current = points[i];
      const next = points[(i + 1) % n];
      
      // Shoelace formula for area
      area += current.x * next.y - next.x * current.y;
      
      // Perimeter calculation
      perimeter += calculateDistance(current, next);
    }

    return {
      area: Math.abs(area) / 2,
      perimeter
    };
  }, [calculateDistance]);

  // Angle calculation
  const calculateAngle = useCallback((vertex: MeasurementPoint, p1: MeasurementPoint, p2: MeasurementPoint): number => {
    const v1x = p1.x - vertex.x;
    const v1y = p1.y - vertex.y;
    const v2x = p2.x - vertex.x;
    const v2y = p2.y - vertex.y;

    const dot = v1x * v2x + v1y * v2y;
    const mag1 = Math.sqrt(v1x * v1x + v1y * v1y);
    const mag2 = Math.sqrt(v2x * v2x + v2y * v2y);

    if (mag1 === 0 || mag2 === 0) return 0;

    const cos = dot / (mag1 * mag2);
    const angleRad = Math.acos(Math.max(-1, Math.min(1, cos)));
    return (angleRad * 180) / Math.PI;
  }, []);

  // Visual guide creation
  const createDistanceGuide = useCallback((measurement: DistanceMeasurement): fabric.Object[] => {
    const objects: fabric.Object[] = [];
    const [p1, p2] = measurement.points;

    // Main line
    const line = new fabric.Line([p1.x, p1.y, p2.x, p2.y], {
      stroke: measurement.color,
      strokeWidth: 2,
      strokeDashArray: [5, 5],
      selectable: false,
      evented: false,
      excludeFromExport: true
    });
    objects.push(line);

    // End points
    [p1, p2].forEach(point => {
      const circle = new fabric.Circle({
        left: point.x - 3,
        top: point.y - 3,
        radius: 3,
        fill: measurement.color,
        selectable: false,
        evented: false,
        excludeFromExport: true
      });
      objects.push(circle);
    });

    // Label
    if (state.showLabels) {
      const distance = pixelsToUnits(measurement.distance);
      const labelText = measurement.label || formatMeasurement(distance, units, state.precision);
      
      const midX = (p1.x + p2.x) / 2;
      const midY = (p1.y + p2.y) / 2;

      const label = new fabric.Text(labelText, {
        left: midX,
        top: midY - 15,
        fontSize: 12,
        fill: measurement.color,
        backgroundColor: 'rgba(0, 0, 0, 0.7)',
        fontFamily: 'monospace',
        selectable: false,
        evented: false,
        excludeFromExport: true,
        originX: 'center',
        originY: 'center'
      });
      objects.push(label);
    }

    return objects;
  }, [pixelsToUnits, units, state.precision, state.showLabels, formatMeasurement]);

  const createAreaGuide = useCallback((measurement: AreaMeasurement): fabric.Object[] => {
    const objects: fabric.Object[] = [];
    const points = measurement.points;

    if (points.length < 3) return objects;

    // Polygon outline
    const polygon = new fabric.Polygon(
      points.map(p => ({ x: p.x, y: p.y })),
      {
        fill: 'transparent',
        stroke: measurement.color,
        strokeWidth: 2,
        strokeDashArray: [8, 4],
        selectable: false,
        evented: false,
        excludeFromExport: true
      }
    );
    objects.push(polygon);

    // Fill with transparency
    const fillPolygon = new fabric.Polygon(
      points.map(p => ({ x: p.x, y: p.y })),
      {
        fill: measurement.color,
        opacity: 0.2,
        stroke: 'transparent',
        selectable: false,
        evented: false,
        excludeFromExport: true
      }
    );
    objects.push(fillPolygon);

    // Vertices
    points.forEach((point, index) => {
      const circle = new fabric.Circle({
        left: point.x - 4,
        top: point.y - 4,
        radius: 4,
        fill: measurement.color,
        stroke: '#fff',
        strokeWidth: 1,
        selectable: false,
        evented: false,
        excludeFromExport: true
      });
      objects.push(circle);

      // Vertex numbers
      const text = new fabric.Text((index + 1).toString(), {
        left: point.x + 8,
        top: point.y - 8,
        fontSize: 10,
        fill: measurement.color,
        backgroundColor: 'rgba(0, 0, 0, 0.7)',
        fontFamily: 'Arial',
        selectable: false,
        evented: false,
        excludeFromExport: true
      });
      objects.push(text);
    });

    // Label
    if (state.showLabels) {
      const area = pixelsToUnits(measurement.area);
      const areaInUnits = convertUnits(area, 'px', units);
      const labelText = measurement.label || 
        `Area: ${formatMeasurement(areaInUnits, units + '²', state.precision)}`;
      
      // Calculate centroid for label placement
      const centroidX = points.reduce((sum, p) => sum + p.x, 0) / points.length;
      const centroidY = points.reduce((sum, p) => sum + p.y, 0) / points.length;

      const label = new fabric.Text(labelText, {
        left: centroidX,
        top: centroidY,
        fontSize: 12,
        fill: measurement.color,
        backgroundColor: 'rgba(0, 0, 0, 0.8)',
        fontFamily: 'monospace',
        selectable: false,
        evented: false,
        excludeFromExport: true,
        originX: 'center',
        originY: 'center'
      });
      objects.push(label);
    }

    return objects;
  }, [pixelsToUnits, units, state.precision, state.showLabels, formatMeasurement, convertUnits]);

  const createAngleGuide = useCallback((measurement: AngleMeasurement): fabric.Object[] => {
    const objects: fabric.Object[] = [];
    const [vertex, p1, p2] = measurement.points;

    // Lines from vertex to points
    const line1 = new fabric.Line([vertex.x, vertex.y, p1.x, p1.y], {
      stroke: measurement.color,
      strokeWidth: 2,
      selectable: false,
      evented: false,
      excludeFromExport: true
    });
    objects.push(line1);

    const line2 = new fabric.Line([vertex.x, vertex.y, p2.x, p2.y], {
      stroke: measurement.color,
      strokeWidth: 2,
      selectable: false,
      evented: false,
      excludeFromExport: true
    });
    objects.push(line2);

    // Angle arc
    const radius = Math.min(
      calculateDistance(vertex, p1),
      calculateDistance(vertex, p2),
      50
    ) * 0.3;

    const angle1 = Math.atan2(p1.y - vertex.y, p1.x - vertex.x);
    const angle2 = Math.atan2(p2.y - vertex.y, p2.x - vertex.x);
    
    let startAngle = angle1;
    let endAngle = angle2;
    
    // Ensure we draw the smaller angle
    if (Math.abs(endAngle - startAngle) > Math.PI) {
      if (startAngle < endAngle) {
        startAngle += 2 * Math.PI;
      } else {
        endAngle += 2 * Math.PI;
      }
    }

    const arc = new fabric.Circle({
      left: vertex.x - radius,
      top: vertex.y - radius,
      radius: radius,
      fill: 'transparent',
      stroke: measurement.color,
      strokeWidth: 2,
      startAngle: startAngle,
      endAngle: endAngle,
      selectable: false,
      evented: false,
      excludeFromExport: true
    });
    objects.push(arc);

    // Points
    [vertex, p1, p2].forEach((point, index) => {
      const circle = new fabric.Circle({
        left: point.x - 3,
        top: point.y - 3,
        radius: index === 0 ? 5 : 3, // Vertex is larger
        fill: measurement.color,
        stroke: index === 0 ? '#fff' : 'transparent',
        strokeWidth: 1,
        selectable: false,
        evented: false,
        excludeFromExport: true
      });
      objects.push(circle);
    });

    // Label
    if (state.showLabels) {
      const labelText = measurement.label || 
        `${measurement.angle.toFixed(state.precision)}°`;
      
      const labelX = vertex.x + Math.cos((angle1 + angle2) / 2) * (radius + 15);
      const labelY = vertex.y + Math.sin((angle1 + angle2) / 2) * (radius + 15);

      const label = new fabric.Text(labelText, {
        left: labelX,
        top: labelY,
        fontSize: 12,
        fill: measurement.color,
        backgroundColor: 'rgba(0, 0, 0, 0.7)',
        fontFamily: 'monospace',
        selectable: false,
        evented: false,
        excludeFromExport: true,
        originX: 'center',
        originY: 'center'
      });
      objects.push(label);
    }

    return objects;
  }, [calculateDistance, state.showLabels, state.precision]);

  // Render measurement on canvas
  const renderMeasurement = useCallback((measurement: Measurement) => {
    if (!canvas || !measurement.visible) return;

    // Remove existing objects for this measurement
    const existingObjects = measurementObjectsRef.current.get(measurement.id);
    if (existingObjects) {
      existingObjects.forEach(obj => canvas.remove(obj));
    }

    // Create new objects
    let objects: fabric.Object[] = [];
    
    switch (measurement.type) {
      case 'distance':
        objects = createDistanceGuide(measurement as DistanceMeasurement);
        break;
      case 'area':
        objects = createAreaGuide(measurement as AreaMeasurement);
        break;
      case 'angle':
        objects = createAngleGuide(measurement as AngleMeasurement);
        break;
    }

    // Add objects to canvas
    objects.forEach(obj => canvas.add(obj));
    measurementObjectsRef.current.set(measurement.id, objects);
    
    canvas.renderAll();
  }, [canvas, createDistanceGuide, createAreaGuide, createAngleGuide]);

  // Handle canvas clicks for measurement creation
  const handleCanvasClick = useCallback((e: any) => {
    if (!canvas || !enabled || !state.activeTool || isCapturingRef.current) return;

    const pointer = canvas.getPointer(e.e as MouseEvent);
    const point: MeasurementPoint = {
      x: pointer.x,
      y: pointer.y,
      id: `point_${Date.now()}_${Math.random()}`
    };

    setState(prevState => {
      const newTempPoints = [...prevState.tempPoints, point];

      // Check if measurement is complete
      let newMeasurement: Measurement | null = null;
      let resetPoints = false;

      if (state.activeTool === 'distance' && newTempPoints.length === 2) {
        const distance = calculateDistance(newTempPoints[0], newTempPoints[1]);
        newMeasurement = {
          id: `distance_${Date.now()}`,
          type: 'distance',
          points: [newTempPoints[0], newTempPoints[1]],
          distance,
          units,
          visible: true,
          color: prevState.defaultColor,
          timestamp: Date.now()
        };
        resetPoints = true;
      } else if (state.activeTool === 'angle' && newTempPoints.length === 3) {
        const angle = calculateAngle(newTempPoints[1], newTempPoints[0], newTempPoints[2]);
        newMeasurement = {
          id: `angle_${Date.now()}`,
          type: 'angle',
          points: [newTempPoints[1], newTempPoints[0], newTempPoints[2]], // vertex, p1, p2
          angle,
          visible: true,
          color: prevState.defaultColor,
          timestamp: Date.now()
        };
        resetPoints = true;
      }

      const updatedMeasurements = newMeasurement 
        ? [...prevState.measurements, newMeasurement]
        : prevState.measurements;

      // Trigger callback
      if (newMeasurement && onMeasurementsChange) {
        onMeasurementsChange(updatedMeasurements);
      }

      return {
        ...prevState,
        tempPoints: resetPoints ? [] : newTempPoints,
        measurements: updatedMeasurements,
        currentMeasurement: newMeasurement ? null : prevState.currentMeasurement
      };
    });
  }, [canvas, enabled, state.activeTool, calculateDistance, calculateAngle, units, onMeasurementsChange]);

  // Handle area measurement completion (double-click or right-click)
  const completeAreaMeasurement = useCallback(() => {
    if (state.activeTool !== 'area' || state.tempPoints.length < 3) return;

    const { area, perimeter } = calculateArea(state.tempPoints);
    const newMeasurement: AreaMeasurement = {
      id: `area_${Date.now()}`,
      type: 'area',
      points: state.tempPoints,
      area,
      perimeter,
      units,
      visible: true,
      color: state.defaultColor,
      timestamp: Date.now()
    };

    setState(prevState => ({
      ...prevState,
      measurements: [...prevState.measurements, newMeasurement],
      tempPoints: [],
      currentMeasurement: null
    }));

    if (onMeasurementsChange) {
      onMeasurementsChange([...state.measurements, newMeasurement]);
    }
  }, [state.activeTool, state.tempPoints, state.measurements, state.defaultColor, calculateArea, units, onMeasurementsChange]);

  // Canvas event handlers
  useEffect(() => {
    if (!canvas) return;

    canvas.on('mouse:down', handleCanvasClick);
    canvas.on('mouse:dblclick', completeAreaMeasurement);

    return () => {
      canvas.off('mouse:down', handleCanvasClick);
      canvas.off('mouse:dblclick', completeAreaMeasurement);
    };
  }, [canvas, handleCanvasClick, completeAreaMeasurement]);

  // Render all measurements when state changes
  useEffect(() => {
    state.measurements.forEach(measurement => {
      renderMeasurement(measurement);
    });
  }, [state.measurements, state.showLabels, renderMeasurement]);

  // Tool selection handlers
  const selectTool = useCallback((tool: 'distance' | 'area' | 'angle' | null) => {
    setState(prevState => ({
      ...prevState,
      activeTool: tool,
      tempPoints: [],
      currentMeasurement: null
    }));
  }, []);

  const clearAllMeasurements = useCallback(() => {
    if (!canvas) return;

    // Remove all measurement objects from canvas
    measurementObjectsRef.current.forEach(objects => {
      objects.forEach(obj => canvas.remove(obj));
    });
    measurementObjectsRef.current.clear();

    setState(prevState => ({
      ...prevState,
      measurements: [],
      tempPoints: [],
      currentMeasurement: null
    }));

    canvas.renderAll();

    if (onMeasurementsChange) {
      onMeasurementsChange([]);
    }
  }, [canvas, onMeasurementsChange]);

  const toggleMeasurementVisibility = useCallback((id: string) => {
    setState(prevState => ({
      ...prevState,
      measurements: prevState.measurements.map(m =>
        m.id === id ? { ...m, visible: !m.visible } : m
      )
    }));
  }, []);

  const deleteMeasurement = useCallback((id: string) => {
    if (!canvas) return;

    // Remove objects from canvas
    const objects = measurementObjectsRef.current.get(id);
    if (objects) {
      objects.forEach(obj => canvas.remove(obj));
      measurementObjectsRef.current.delete(id);
    }

    setState(prevState => ({
      ...prevState,
      measurements: prevState.measurements.filter(m => m.id !== id)
    }));

    canvas.renderAll();

    if (onMeasurementsChange) {
      const updatedMeasurements = state.measurements.filter(m => m.id !== id);
      onMeasurementsChange(updatedMeasurements);
    }
  }, [canvas, state.measurements, onMeasurementsChange]);

  if (!enabled) return null;

  return (
    <div className={`measurement-tools ${className}`}>
      {/* Tool Selection */}
      <div className="measurement-toolbar">
        <div className="tool-group">
          <button
            className={`tool-btn ${state.activeTool === 'distance' ? 'active' : ''}`}
            onClick={() => selectTool(state.activeTool === 'distance' ? null : 'distance')}
            title="Distance Measurement"
          >
            <Ruler size={16} />
            <span>Distance</span>
          </button>
          
          <button
            className={`tool-btn ${state.activeTool === 'area' ? 'active' : ''}`}
            onClick={() => selectTool(state.activeTool === 'area' ? null : 'area')}
            title="Area Measurement"
          >
            <Square size={16} />
            <span>Area</span>
          </button>
          
          <button
            className={`tool-btn ${state.activeTool === 'angle' ? 'active' : ''}`}
            onClick={() => selectTool(state.activeTool === 'angle' ? null : 'angle')}
            title="Angle Measurement"
          >
            <Triangle size={16} />
            <span>Angle</span>
          </button>
        </div>

        <div className="tool-group">
          <button
            className={`setting-btn ${state.showLabels ? 'active' : ''}`}
            onClick={() => setState(prev => ({ ...prev, showLabels: !prev.showLabels }))}
            title="Toggle Labels"
          >
            {state.showLabels ? <Eye size={16} /> : <EyeOff size={16} />}
          </button>
          
          <button
            className="setting-btn"
            onClick={clearAllMeasurements}
            title="Clear All Measurements"
          >
            <Trash2 size={16} />
          </button>
        </div>
      </div>

      {/* Active Tool Instruction */}
      {state.activeTool && (
        <div className="tool-instruction">
          {state.activeTool === 'distance' && (
            <span>Click two points to measure distance</span>
          )}
          {state.activeTool === 'area' && (
            <span>Click points to define area, double-click to finish</span>
          )}
          {state.activeTool === 'angle' && (
            <span>Click three points: point1, vertex, point2</span>
          )}
        </div>
      )}

      {/* Measurements List */}
      {state.measurements.length > 0 && (
        <div className="measurements-list">
          <h4>Measurements</h4>
          {state.measurements.map(measurement => (
            <div key={measurement.id} className="measurement-item">
              <div className="measurement-info">
                <div className="measurement-type">
                  {measurement.type === 'distance' && <Ruler size={14} />}
                  {measurement.type === 'area' && <Square size={14} />}
                  {measurement.type === 'angle' && <Triangle size={14} />}
                  <span>{measurement.type}</span>
                </div>
                
                <div className="measurement-value">
                  {measurement.type === 'distance' && (
                    <span>
                      {formatMeasurement(
                        pixelsToUnits((measurement as DistanceMeasurement).distance),
                        units,
                        state.precision
                      )}
                    </span>
                  )}
                  {measurement.type === 'area' && (
                    <span>
                      {formatMeasurement(
                        convertUnits(pixelsToUnits((measurement as AreaMeasurement).area), 'px', units),
                        units + '²',
                        state.precision
                      )}
                    </span>
                  )}
                  {measurement.type === 'angle' && (
                    <span>{(measurement as AngleMeasurement).angle.toFixed(state.precision)}°</span>
                  )}
                </div>
              </div>

              <div className="measurement-actions">
                <button
                  className={`action-btn ${measurement.visible ? 'active' : ''}`}
                  onClick={() => toggleMeasurementVisibility(measurement.id)}
                  title="Toggle Visibility"
                >
                  {measurement.visible ? <Eye size={12} /> : <EyeOff size={12} />}
                </button>
                
                <button
                  className="action-btn"
                  onClick={() => deleteMeasurement(measurement.id)}
                  title="Delete Measurement"
                >
                  <X size={12} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Temporary Points Display */}
      {state.tempPoints.length > 0 && (
        <div className="temp-points-info">
          <span>Points: {state.tempPoints.length}</span>
          {state.activeTool === 'area' && state.tempPoints.length >= 3 && (
            <button
              className="complete-btn"
              onClick={completeAreaMeasurement}
            >
              Complete Area
            </button>
          )}
        </div>
      )}

      {/* Settings Panel */}
      <div className="measurement-settings">
        <div className="setting-row">
          <label>Precision:</label>
          <select
            value={state.precision}
            onChange={(e) => setState(prev => ({ ...prev, precision: Number(e.target.value) }))}
          >
            <option value={1}>1 decimal</option>
            <option value={2}>2 decimals</option>
            <option value={3}>3 decimals</option>
            <option value={4}>4 decimals</option>
          </select>
        </div>
        
        <div className="setting-row">
          <label>Color:</label>
          <input
            type="color"
            value={state.defaultColor}
            onChange={(e) => setState(prev => ({ ...prev, defaultColor: e.target.value }))}
          />
        </div>
      </div>
    </div>
  );
};

export default MeasurementTools;