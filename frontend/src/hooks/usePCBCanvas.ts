import { useState, useRef, useCallback, useEffect } from 'react';
import * as fabric from 'fabric';
import { Component, Net, Netlist, Route } from '../types/netlist';

export interface PCBCanvasState {
  canvas: fabric.Canvas | null;
  zoom: number;
  pan: { x: number; y: number };
  selectedComponent: Component | null;
  selectedNet: Net | null;
  highlightedNets: string[];
  measurementMode: boolean;
  measurements: Array<{
    id: string;
    start: { x: number; y: number };
    end: { x: number; y: number };
    distance: number;
    label: string;
  }>;
}

export interface PCBCanvasActions {
  // Canvas management
  initializeCanvas: (canvasElement: HTMLCanvasElement, options?: any) => void;
  disposeCanvas: () => void;
  clearCanvas: () => void;
  
  // Zoom and pan
  zoomIn: () => void;
  zoomOut: () => void;
  zoomToFit: () => void;
  resetView: () => void;
  setZoom: (zoom: number) => void;
  panTo: (x: number, y: number) => void;
  
  // Selection
  selectComponent: (component: Component | null) => void;
  selectNet: (net: Net | null) => void;
  clearSelection: () => void;
  
  // Highlighting
  highlightNet: (netId: string) => void;
  unhighlightNet: (netId: string) => void;
  clearHighlights: () => void;
  
  // Measurements
  toggleMeasurementMode: () => void;
  addMeasurement: (start: { x: number; y: number }, end: { x: number; y: number }) => void;
  removeMeasurement: (id: string) => void;
  clearMeasurements: () => void;
  
  // Canvas events
  onCanvasClick: (callback: (point: { x: number; y: number }, target?: fabric.Object) => void) => void;
  onCanvasMouseMove: (callback: (point: { x: number; y: number }) => void) => void;
}

export interface UsePCBCanvasOptions {
  width?: number;
  height?: number;
  backgroundColor?: string;
  onComponentSelect?: (component: Component | null) => void;
  onNetSelect?: (net: Net | null) => void;
  onZoomChange?: (zoom: number) => void;
}

export const usePCBCanvas = (options: UsePCBCanvasOptions = {}): [PCBCanvasState, PCBCanvasActions] => {
  const {
    width = 800,
    height = 600,
    backgroundColor = '#1a1a1a',
    onComponentSelect,
    onNetSelect,
    onZoomChange
  } = options;

  // State
  const [state, setState] = useState<PCBCanvasState>({
    canvas: null,
    zoom: 1,
    pan: { x: 0, y: 0 },
    selectedComponent: null,
    selectedNet: null,
    highlightedNets: [],
    measurementMode: false,
    measurements: []
  });

  // Refs for event handlers
  const clickHandlerRef = useRef<((point: { x: number; y: number }, target?: fabric.Object) => void) | null>(null);
  const mouseMoveHandlerRef = useRef<((point: { x: number; y: number }) => void) | null>(null);
  const objectPoolRef = useRef<Map<string, fabric.Object>>(new Map());
  const measurementPointsRef = useRef<{ x: number; y: number } | null>(null);

  // Update external callbacks
  useEffect(() => {
    if (onComponentSelect) {
      onComponentSelect(state.selectedComponent);
    }
  }, [state.selectedComponent, onComponentSelect]);

  useEffect(() => {
    if (onNetSelect) {
      onNetSelect(state.selectedNet);
    }
  }, [state.selectedNet, onNetSelect]);

  useEffect(() => {
    if (onZoomChange) {
      onZoomChange(state.zoom);
    }
  }, [state.zoom, onZoomChange]);

  // Helper functions
  const updateState = useCallback((updates: Partial<PCBCanvasState>) => {
    setState(prev => ({ ...prev, ...updates }));
  }, []);

  const generateId = useCallback(() => {
    return Math.random().toString(36).substr(2, 9);
  }, []);

  const calculateDistance = useCallback((start: { x: number; y: number }, end: { x: number; y: number }) => {
    const dx = end.x - start.x;
    const dy = end.y - start.y;
    return Math.sqrt(dx * dx + dy * dy);
  }, []);

  const formatDistance = useCallback((distance: number) => {
    if (distance >= 10) {
      return `${distance.toFixed(1)}mm`;
    } else {
      return `${distance.toFixed(2)}mm`;
    }
  }, []);

  // Canvas management actions
  const initializeCanvas = useCallback((canvasElement: HTMLCanvasElement, canvasOptions?: any) => {
    if (state.canvas) {
      state.canvas.dispose();
    }

    const fabricCanvas = new fabric.Canvas(canvasElement, {
      width,
      height,
      backgroundColor,
      selection: true,
      preserveObjectStacking: true,
      ...canvasOptions
    });

    // Enable zoom with mouse wheel
    fabricCanvas.on('mouse:wheel', (opt: any) => {
      const delta = opt.e.deltaY;
      let newZoom = fabricCanvas.getZoom();
      newZoom *= 0.999 ** delta;
      
      if (newZoom > 20) newZoom = 20;
      if (newZoom < 0.01) newZoom = 0.01;
      
      fabricCanvas.zoomToPoint(new fabric.Point(opt.e.offsetX, opt.e.offsetY), newZoom);
      updateState({ zoom: newZoom });
      opt.e.preventDefault();
      opt.e.stopPropagation();
    });

    // Enable panning with middle mouse button or ctrl+drag
    let isDragging = false;
    let lastPosX = 0;
    let lastPosY = 0;

    fabricCanvas.on('mouse:down', (opt: any) => {
      const evt = opt.e;
      if (evt.ctrlKey || evt.button === 1) {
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
          
          updateState({ pan: { x: vpt[4], y: vpt[5] } });
        }
      }

      // Call custom mouse move handler
      if (mouseMoveHandlerRef.current) {
        const pointer = fabricCanvas.getPointer(opt.e);
        mouseMoveHandlerRef.current({ x: pointer.x, y: pointer.y });
      }
    });

    fabricCanvas.on('mouse:up', () => {
      isDragging = false;
      fabricCanvas.selection = true;
    });

    // Handle canvas clicks
    fabricCanvas.on('mouse:down', (opt: any) => {
      if (!isDragging && clickHandlerRef.current) {
        const pointer = fabricCanvas.getPointer(opt.e);
        clickHandlerRef.current({ x: pointer.x, y: pointer.y }, opt.target);
      }

      // Handle measurement mode
      if (state.measurementMode && !isDragging) {
        const pointer = fabricCanvas.getPointer(opt.e);
        
        if (!measurementPointsRef.current) {
          // First click - start measurement
          measurementPointsRef.current = { x: pointer.x, y: pointer.y };
        } else {
          // Second click - complete measurement
          const start = measurementPointsRef.current;
          const end = { x: pointer.x, y: pointer.y };
          const distance = calculateDistance(start, end);
          
          const measurement = {
            id: generateId(),
            start,
            end,
            distance,
            label: formatDistance(distance)
          };

          setState(prev => ({
            ...prev,
            measurements: [...prev.measurements, measurement]
          }));

          measurementPointsRef.current = null;
        }
      }
    });

    updateState({ canvas: fabricCanvas });
  }, [width, height, backgroundColor, state.canvas, state.measurementMode, updateState, calculateDistance, formatDistance, generateId]);

  const disposeCanvas = useCallback(() => {
    if (state.canvas) {
      // Clear object pool
      objectPoolRef.current.forEach(obj => {
        if (obj.dispose && typeof obj.dispose === 'function') {
          obj.dispose();
        }
      });
      objectPoolRef.current.clear();

      // Dispose canvas
      state.canvas.dispose();
      updateState({ canvas: null });
    }
  }, [state.canvas, updateState]);

  const clearCanvas = useCallback(() => {
    if (state.canvas) {
      state.canvas.clear();
      objectPoolRef.current.clear();
    }
  }, [state.canvas]);

  // Zoom and pan actions
  const zoomIn = useCallback(() => {
    if (state.canvas) {
      const newZoom = Math.min(state.zoom * 1.2, 20);
      state.canvas.setZoom(newZoom);
      updateState({ zoom: newZoom });
    }
  }, [state.canvas, state.zoom, updateState]);

  const zoomOut = useCallback(() => {
    if (state.canvas) {
      const newZoom = Math.max(state.zoom / 1.2, 0.01);
      state.canvas.setZoom(newZoom);
      updateState({ zoom: newZoom });
    }
  }, [state.canvas, state.zoom, updateState]);

  const zoomToFit = useCallback(() => {
    if (state.canvas) {
      const objects = state.canvas.getObjects();
      if (objects.length === 0) return;

      const group = new fabric.Group(objects, { includeDefaultValues: false });
      const boundingRect = group.getBoundingRect();
      
      const canvasWidth = state.canvas.getWidth();
      const canvasHeight = state.canvas.getHeight();
      
      const scaleX = (canvasWidth * 0.8) / boundingRect.width;
      const scaleY = (canvasHeight * 0.8) / boundingRect.height;
      const newZoom = Math.min(scaleX, scaleY);
      
      const centerX = boundingRect.left + boundingRect.width / 2;
      const centerY = boundingRect.top + boundingRect.height / 2;
      
      state.canvas.setZoom(newZoom);
      state.canvas.setViewportTransform([
        newZoom, 0, 0, newZoom,
        canvasWidth / 2 - centerX * newZoom,
        canvasHeight / 2 - centerY * newZoom
      ]);
      
      updateState({ 
        zoom: newZoom,
        pan: { 
          x: canvasWidth / 2 - centerX * newZoom,
          y: canvasHeight / 2 - centerY * newZoom
        }
      });
    }
  }, [state.canvas, updateState]);

  const resetView = useCallback(() => {
    if (state.canvas) {
      state.canvas.setZoom(1);
      state.canvas.setViewportTransform([1, 0, 0, 1, 0, 0]);
      updateState({ zoom: 1, pan: { x: 0, y: 0 } });
    }
  }, [state.canvas, updateState]);

  const setZoom = useCallback((zoom: number) => {
    if (state.canvas) {
      const clampedZoom = Math.max(0.01, Math.min(20, zoom));
      state.canvas.setZoom(clampedZoom);
      updateState({ zoom: clampedZoom });
    }
  }, [state.canvas, updateState]);

  const panTo = useCallback((x: number, y: number) => {
    if (state.canvas) {
      const vpt = state.canvas.viewportTransform;
      if (vpt) {
        vpt[4] = x;
        vpt[5] = y;
        state.canvas.requestRenderAll();
        updateState({ pan: { x, y } });
      }
    }
  }, [state.canvas, updateState]);

  // Selection actions
  const selectComponent = useCallback((component: Component | null) => {
    updateState({ selectedComponent: component, selectedNet: null });
  }, [updateState]);

  const selectNet = useCallback((net: Net | null) => {
    updateState({ selectedNet: net, selectedComponent: null });
  }, [updateState]);

  const clearSelection = useCallback(() => {
    updateState({ selectedComponent: null, selectedNet: null });
  }, [updateState]);

  // Highlighting actions
  const highlightNet = useCallback((netId: string) => {
    setState(prev => ({
      ...prev,
      highlightedNets: [...prev.highlightedNets.filter(id => id !== netId), netId]
    }));
  }, []);

  const unhighlightNet = useCallback((netId: string) => {
    setState(prev => ({
      ...prev,
      highlightedNets: prev.highlightedNets.filter(id => id !== netId)
    }));
  }, []);

  const clearHighlights = useCallback(() => {
    updateState({ highlightedNets: [] });
  }, [updateState]);

  // Measurement actions
  const toggleMeasurementMode = useCallback(() => {
    setState(prev => ({ ...prev, measurementMode: !prev.measurementMode }));
    measurementPointsRef.current = null;
  }, []);

  const addMeasurement = useCallback((start: { x: number; y: number }, end: { x: number; y: number }) => {
    const distance = calculateDistance(start, end);
    const measurement = {
      id: generateId(),
      start,
      end,
      distance,
      label: formatDistance(distance)
    };

    setState(prev => ({
      ...prev,
      measurements: [...prev.measurements, measurement]
    }));
  }, [calculateDistance, formatDistance, generateId]);

  const removeMeasurement = useCallback((id: string) => {
    setState(prev => ({
      ...prev,
      measurements: prev.measurements.filter(m => m.id !== id)
    }));
  }, []);

  const clearMeasurements = useCallback(() => {
    updateState({ measurements: [] });
    measurementPointsRef.current = null;
  }, [updateState]);

  // Event handlers
  const onCanvasClick = useCallback((callback: (point: { x: number; y: number }, target?: fabric.Object) => void) => {
    clickHandlerRef.current = callback;
  }, []);

  const onCanvasMouseMove = useCallback((callback: (point: { x: number; y: number }) => void) => {
    mouseMoveHandlerRef.current = callback;
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      disposeCanvas();
    };
  }, [disposeCanvas]);

  const actions: PCBCanvasActions = {
    initializeCanvas,
    disposeCanvas,
    clearCanvas,
    zoomIn,
    zoomOut,
    zoomToFit,
    resetView,
    setZoom,
    panTo,
    selectComponent,
    selectNet,
    clearSelection,
    highlightNet,
    unhighlightNet,
    clearHighlights,
    toggleMeasurementMode,
    addMeasurement,
    removeMeasurement,
    clearMeasurements,
    onCanvasClick,
    onCanvasMouseMove
  };

  return [state, actions];
};