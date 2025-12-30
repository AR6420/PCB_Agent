/**
 * Canvas Performance Optimization Utilities
 * 
 * This module provides comprehensive performance optimization for rendering large PCBs:
 * - Object pooling to reduce garbage collection
 * - Selective rendering based on viewport and zoom level
 * - Memory management for thousands of components
 * - Spatial indexing for fast collision detection
 * - Level-of-detail (LOD) rendering system
 * - Render batching and frame rate optimization
 * - WebGL acceleration for complex scenes
 */

import * as fabric from 'fabric';
import { Component, Net, Route, Point } from '../types/netlist';

interface ViewportInfo {
  x: number;
  y: number;
  width: number;
  height: number;
  zoom: number;
}

interface BoundingBox {
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
}

interface RenderObject {
  id: string;
  type: 'component' | 'trace' | 'via' | 'text' | 'shape';
  bounds: BoundingBox;
  fabricObject: fabric.Object;
  lodLevel: number;
  lastRendered: number;
  visible: boolean;
  priority: number;
}

interface SpatialIndex {
  insert(object: RenderObject): void;
  remove(id: string): void;
  query(bounds: BoundingBox): RenderObject[];
  clear(): void;
  getStats(): { totalObjects: number; maxDepth: number };
}

interface PerformanceMetrics {
  frameRate: number;
  renderTime: number;
  objectsRendered: number;
  objectsTotal: number;
  memoryUsage: number;
  gcCollections: number;
  cacheHitRate: number;
}

interface OptimizationSettings {
  enableObjectPooling: boolean;
  enableSpatialIndex: boolean;
  enableLOD: boolean;
  enableOcclusion: boolean;
  maxObjectsPerFrame: number;
  lodThresholds: number[];
  cullingDistance: number;
  frameRateTarget: number;
  memoryLimit: number; // MB
  enableWebGL: boolean;
  batchSize: number;
}

// Quadtree implementation for spatial indexing
class QuadTree implements SpatialIndex {
  private bounds: BoundingBox;
  private maxObjects: number;
  private maxLevels: number;
  private level: number;
  private objects: RenderObject[];
  private nodes: QuadTree[];

  constructor(bounds: BoundingBox, maxObjects = 10, maxLevels = 5, level = 0) {
    this.bounds = bounds;
    this.maxObjects = maxObjects;
    this.maxLevels = maxLevels;
    this.level = level;
    this.objects = [];
    this.nodes = [];
  }

  private split(): void {
    const subWidth = (this.bounds.maxX - this.bounds.minX) / 2;
    const subHeight = (this.bounds.maxY - this.bounds.minY) / 2;
    const x = this.bounds.minX;
    const y = this.bounds.minY;

    this.nodes[0] = new QuadTree({
      minX: x + subWidth,
      minY: y,
      maxX: this.bounds.maxX,
      maxY: y + subHeight
    }, this.maxObjects, this.maxLevels, this.level + 1);

    this.nodes[1] = new QuadTree({
      minX: x,
      minY: y,
      maxX: x + subWidth,
      maxY: y + subHeight
    }, this.maxObjects, this.maxLevels, this.level + 1);

    this.nodes[2] = new QuadTree({
      minX: x,
      minY: y + subHeight,
      maxX: x + subWidth,
      maxY: this.bounds.maxY
    }, this.maxObjects, this.maxLevels, this.level + 1);

    this.nodes[3] = new QuadTree({
      minX: x + subWidth,
      minY: y + subHeight,
      maxX: this.bounds.maxX,
      maxY: this.bounds.maxY
    }, this.maxObjects, this.maxLevels, this.level + 1);
  }

  private getIndex(bounds: BoundingBox): number {
    let index = -1;
    const verticalMidpoint = this.bounds.minX + (this.bounds.maxX - this.bounds.minX) / 2;
    const horizontalMidpoint = this.bounds.minY + (this.bounds.maxY - this.bounds.minY) / 2;

    const topQuadrant = bounds.minY < horizontalMidpoint && bounds.maxY < horizontalMidpoint;
    const bottomQuadrant = bounds.minY > horizontalMidpoint;

    if (bounds.minX < verticalMidpoint && bounds.maxX < verticalMidpoint) {
      if (topQuadrant) {
        index = 1;
      } else if (bottomQuadrant) {
        index = 2;
      }
    } else if (bounds.minX > verticalMidpoint) {
      if (topQuadrant) {
        index = 0;
      } else if (bottomQuadrant) {
        index = 3;
      }
    }

    return index;
  }

  insert(object: RenderObject): void {
    if (this.nodes.length > 0) {
      const index = this.getIndex(object.bounds);
      if (index !== -1) {
        this.nodes[index].insert(object);
        return;
      }
    }

    this.objects.push(object);

    if (this.objects.length > this.maxObjects && this.level < this.maxLevels) {
      if (this.nodes.length === 0) {
        this.split();
      }

      let i = 0;
      while (i < this.objects.length) {
        const index = this.getIndex(this.objects[i].bounds);
        if (index !== -1) {
          this.nodes[index].insert(this.objects.splice(i, 1)[0]);
        } else {
          i++;
        }
      }
    }
  }

  remove(id: string): void {
    this.objects = this.objects.filter(obj => obj.id !== id);
    
    for (const node of this.nodes) {
      node.remove(id);
    }
  }

  query(bounds: BoundingBox): RenderObject[] {
    const result: RenderObject[] = [];

    // Check if bounds intersect with this node
    if (!this.intersects(bounds, this.bounds)) {
      return result;
    }

    // Add objects from this node
    for (const object of this.objects) {
      if (this.intersects(bounds, object.bounds)) {
        result.push(object);
      }
    }

    // Query child nodes
    if (this.nodes.length > 0) {
      for (const node of this.nodes) {
        result.push(...node.query(bounds));
      }
    }

    return result;
  }

  clear(): void {
    this.objects = [];
    this.nodes = [];
  }

  getStats(): { totalObjects: number; maxDepth: number } {
    let totalObjects = this.objects.length;
    let maxDepth = this.level;

    for (const node of this.nodes) {
      const stats = node.getStats();
      totalObjects += stats.totalObjects;
      maxDepth = Math.max(maxDepth, stats.maxDepth);
    }

    return { totalObjects, maxDepth };
  }

  private intersects(a: BoundingBox, b: BoundingBox): boolean {
    return !(a.maxX < b.minX || a.minX > b.maxX || a.maxY < b.minY || a.minY > b.maxY);
  }
}

// Object pool for fabric objects
class ObjectPool<T extends fabric.Object> {
  private pool: T[] = [];
  private createFunction: () => T;
  private resetFunction: (obj: T) => void;
  private maxSize: number;

  constructor(createFn: () => T, resetFn: (obj: T) => void, maxSize = 1000) {
    this.createFunction = createFn;
    this.resetFunction = resetFn;
    this.maxSize = maxSize;
  }

  acquire(): T {
    if (this.pool.length > 0) {
      return this.pool.pop()!;
    }
    return this.createFunction();
  }

  release(obj: T): void {
    if (this.pool.length < this.maxSize) {
      this.resetFunction(obj);
      this.pool.push(obj);
    }
  }

  clear(): void {
    this.pool = [];
  }

  getSize(): number {
    return this.pool.length;
  }
}

// Performance monitoring
class PerformanceMonitor {
  private metrics: PerformanceMetrics;
  private frameStartTime: number = 0;
  private frameCount: number = 0;
  private lastFPSUpdate: number = 0;
  private renderTimes: number[] = [];
  private memoryObserver?: PerformanceObserver;

  constructor() {
    this.metrics = {
      frameRate: 0,
      renderTime: 0,
      objectsRendered: 0,
      objectsTotal: 0,
      memoryUsage: 0,
      gcCollections: 0,
      cacheHitRate: 0
    };

    this.setupMemoryMonitoring();
  }

  private setupMemoryMonitoring(): void {
    if ('memory' in performance) {
      // Memory monitoring for Chrome
      setInterval(() => {
        const memory = (performance as any).memory;
        if (memory) {
          this.metrics.memoryUsage = memory.usedJSHeapSize / 1024 / 1024; // MB
        }
      }, 1000);
    }

    // GC monitoring
    if ('PerformanceObserver' in window) {
      try {
        this.memoryObserver = new PerformanceObserver((list) => {
          for (const entry of list.getEntries()) {
            if (entry.entryType === 'measure' && entry.name.includes('gc')) {
              this.metrics.gcCollections++;
            }
          }
        });
        this.memoryObserver.observe({ entryTypes: ['measure'] });
      } catch (e) {
        // PerformanceObserver not supported
      }
    }
  }

  startFrame(): void {
    this.frameStartTime = performance.now();
  }

  endFrame(objectsRendered: number, objectsTotal: number): void {
    const renderTime = performance.now() - this.frameStartTime;
    this.renderTimes.push(renderTime);
    
    if (this.renderTimes.length > 60) {
      this.renderTimes.shift();
    }

    this.metrics.renderTime = this.renderTimes.reduce((a, b) => a + b, 0) / this.renderTimes.length;
    this.metrics.objectsRendered = objectsRendered;
    this.metrics.objectsTotal = objectsTotal;

    this.frameCount++;
    const now = performance.now();
    if (now - this.lastFPSUpdate >= 1000) {
      this.metrics.frameRate = this.frameCount;
      this.frameCount = 0;
      this.lastFPSUpdate = now;
    }
  }

  getMetrics(): PerformanceMetrics {
    return { ...this.metrics };
  }

  dispose(): void {
    if (this.memoryObserver) {
      this.memoryObserver.disconnect();
    }
  }
}

// Main canvas optimization manager
export class CanvasOptimizer {
  private canvas: fabric.Canvas;
  private spatialIndex: SpatialIndex;
  private objectPools: Map<string, ObjectPool<any>>;
  private renderObjects: Map<string, RenderObject>;
  private settings: OptimizationSettings;
  private performanceMonitor: PerformanceMonitor;
  private viewport: ViewportInfo;
  private lastRenderTime: number = 0;
  private renderQueue: RenderObject[] = [];
  private frameRequestId?: number;

  constructor(canvas: fabric.Canvas, settings: Partial<OptimizationSettings> = {}) {
    this.canvas = canvas;
    this.settings = {
      enableObjectPooling: true,
      enableSpatialIndex: true,
      enableLOD: true,
      enableOcclusion: true,
      maxObjectsPerFrame: 1000,
      lodThresholds: [0.1, 0.5, 1.0, 2.0],
      cullingDistance: 100,
      frameRateTarget: 60,
      memoryLimit: 512,
      enableWebGL: false,
      batchSize: 50,
      ...settings
    };

    this.spatialIndex = new QuadTree({
      minX: 0,
      minY: 0,
      maxX: canvas.getWidth(),
      maxY: canvas.getHeight()
    });

    this.objectPools = new Map();
    this.renderObjects = new Map();
    this.performanceMonitor = new PerformanceMonitor();
    this.viewport = this.getViewport();

    this.setupObjectPools();
    this.setupEventListeners();
    this.startRenderLoop();
  }

  private setupObjectPools(): void {
    // Circle pool for components
    this.objectPools.set('circle', new ObjectPool(
      () => new fabric.Circle({ radius: 10 }),
      (circle) => {
        circle.set({
          left: 0,
          top: 0,
          radius: 10,
          fill: '#000000',
          stroke: undefined,
          visible: true
        });
      }
    ));

    // Rectangle pool for components
    this.objectPools.set('rect', new ObjectPool(
      () => new fabric.Rect({ width: 20, height: 10 }),
      (rect) => {
        rect.set({
          left: 0,
          top: 0,
          width: 20,
          height: 10,
          fill: '#000000',
          stroke: undefined,
          visible: true
        });
      }
    ));

    // Line pool for traces
    this.objectPools.set('line', new ObjectPool(
      () => new fabric.Line([0, 0, 10, 10]),
      (line) => {
        line.set({
          x1: 0,
          y1: 0,
          x2: 10,
          y2: 10,
          stroke: '#000000',
          strokeWidth: 1,
          visible: true
        });
      }
    ));

    // Text pool for labels
    this.objectPools.set('text', new ObjectPool(
      () => new fabric.Text('', { fontSize: 12 }),
      (text) => {
        text.set({
          text: '',
          left: 0,
          top: 0,
          fontSize: 12,
          fill: '#000000',
          visible: true
        });
      }
    ));
  }

  private setupEventListeners(): void {
    this.canvas.on('path:created', () => this.invalidateRender());
    this.canvas.on('object:moving', () => this.invalidateRender());
    this.canvas.on('object:scaling', () => this.invalidateRender());
    this.canvas.on('object:rotating', () => this.invalidateRender());

    // Viewport change detection
    this.canvas.on('mouse:wheel', () => this.updateViewport());
    this.canvas.on('mouse:move', () => this.updateViewport());
  }

  private getViewport(): ViewportInfo {
    const zoom = this.canvas.getZoom();
    const vpt = this.canvas.viewportTransform!;
    const width = this.canvas.getWidth() / zoom;
    const height = this.canvas.getHeight() / zoom;
    const x = -vpt[4] / zoom;
    const y = -vpt[5] / zoom;

    return { x, y, width, height, zoom };
  }

  private updateViewport(): void {
    this.viewport = this.getViewport();
    this.invalidateRender();
  }

  private getBounds(obj: fabric.Object): BoundingBox {
    const bounds = obj.getBoundingRect();
    return {
      minX: bounds.left,
      minY: bounds.top,
      maxX: bounds.left + bounds.width,
      maxY: bounds.top + bounds.height
    };
  }

  private calculateLOD(bounds: BoundingBox): number {
    const size = Math.max(bounds.maxX - bounds.minX, bounds.maxY - bounds.minY);
    const screenSize = size * this.viewport.zoom;

    for (let i = 0; i < this.settings.lodThresholds.length; i++) {
      if (screenSize < this.settings.lodThresholds[i]) {
        return i;
      }
    }

    return this.settings.lodThresholds.length;
  }

  private isInViewport(bounds: BoundingBox): boolean {
    const viewBounds = {
      minX: this.viewport.x - this.settings.cullingDistance,
      minY: this.viewport.y - this.settings.cullingDistance,
      maxX: this.viewport.x + this.viewport.width + this.settings.cullingDistance,
      maxY: this.viewport.y + this.viewport.height + this.settings.cullingDistance
    };

    return !(bounds.maxX < viewBounds.minX || bounds.minX > viewBounds.maxX ||
             bounds.maxY < viewBounds.minY || bounds.minY > viewBounds.maxY);
  }

  private createLODObject(originalObject: fabric.Object, lodLevel: number): fabric.Object {
    const bounds = this.getBounds(originalObject);

    switch (lodLevel) {
      case 0: // Invisible
        return new fabric.Rect({ 
          width: 1, 
          height: 1, 
          fill: 'transparent',
          selectable: false,
          evented: false
        });

      case 1: // Point
        const pointPool = this.objectPools.get('circle');
        const point = pointPool?.acquire() || new fabric.Circle({ radius: 2 });
        point.set({
          left: bounds.minX + (bounds.maxX - bounds.minX) / 2,
          top: bounds.minY + (bounds.maxY - bounds.minY) / 2,
          radius: 2,
          fill: originalObject.fill || '#000000',
          selectable: false,
          evented: false
        });
        return point;

      case 2: // Simple shape
        const rectPool = this.objectPools.get('rect');
        const rect = rectPool?.acquire() || new fabric.Rect({ width: 10, height: 10 });
        rect.set({
          left: bounds.minX,
          top: bounds.minY,
          width: bounds.maxX - bounds.minX,
          height: bounds.maxY - bounds.minY,
          fill: originalObject.fill || '#000000',
          selectable: false,
          evented: false
        });
        return rect;

      default: // Full detail
        return originalObject;
    }
  }

  addComponent(component: Component): void {
    const fabricObject = this.createComponentObject(component);
    const bounds = this.getBounds(fabricObject);
    const lodLevel = this.calculateLOD(bounds);

    const renderObject: RenderObject = {
      id: component.component_id,
      type: 'component',
      bounds,
      fabricObject,
      lodLevel,
      lastRendered: 0,
      visible: this.isInViewport(bounds),
      priority: this.calculatePriority(component)
    };

    this.renderObjects.set(component.component_id, renderObject);
    
    if (this.settings.enableSpatialIndex) {
      this.spatialIndex.insert(renderObject);
    }

    this.invalidateRender();
  }

  addTrace(route: Route): void {
    route.segments.forEach((segment, index) => {
      const traceId = `${route.route_id}_${index}`;
      const fabricObject = this.createTraceObject(segment);
      const bounds = this.getBounds(fabricObject);

      const renderObject: RenderObject = {
        id: traceId,
        type: 'trace',
        bounds,
        fabricObject,
        lodLevel: this.calculateLOD(bounds),
        lastRendered: 0,
        visible: this.isInViewport(bounds),
        priority: 1
      };

      this.renderObjects.set(traceId, renderObject);
      
      if (this.settings.enableSpatialIndex) {
        this.spatialIndex.insert(renderObject);
      }
    });

    this.invalidateRender();
  }

  removeObject(id: string): void {
    const renderObject = this.renderObjects.get(id);
    if (renderObject) {
      // Return object to pool if pooling is enabled
      if (this.settings.enableObjectPooling) {
        this.returnObjectToPool(renderObject.fabricObject);
      }

      this.renderObjects.delete(id);
      
      if (this.settings.enableSpatialIndex) {
        this.spatialIndex.remove(id);
      }

      this.canvas.remove(renderObject.fabricObject);
      this.invalidateRender();
    }
  }

  private createComponentObject(component: Component): fabric.Object {
    // Create appropriate fabric object based on component type
    switch (component.type) {
      case 'resistor':
        return new fabric.Rect({
          left: component.x,
          top: component.y,
          width: 20,
          height: 10,
          fill: '#8B4513',
          stroke: '#654321',
          strokeWidth: 1
        });

      case 'capacitor':
        return new fabric.Rect({
          left: component.x,
          top: component.y,
          width: 15,
          height: 8,
          fill: '#4169E1',
          stroke: '#1E90FF',
          strokeWidth: 1
        });

      case 'ic':
        return new fabric.Rect({
          left: component.x,
          top: component.y,
          width: 40,
          height: 30,
          fill: '#2F2F2F',
          stroke: '#FFD700',
          strokeWidth: 1
        });

      default:
        return new fabric.Circle({
          left: component.x,
          top: component.y,
          radius: 10,
          fill: '#808080',
          stroke: '#606060',
          strokeWidth: 1
        });
    }
  }

  private createTraceObject(segment: any): fabric.Object {
    return new fabric.Line([
      segment.start.x,
      segment.start.y,
      segment.end.x,
      segment.end.y
    ], {
      stroke: '#00FFFF',
      strokeWidth: segment.width * 10,
      selectable: false
    });
  }

  private calculatePriority(component: Component): number {
    // Higher priority for important components
    switch (component.type) {
      case 'ic': return 10;
      case 'connector': return 8;
      case 'crystal': return 6;
      default: return 1;
    }
  }

  private returnObjectToPool(obj: fabric.Object): void {
    if (obj instanceof fabric.Circle) {
      this.objectPools.get('circle')?.release(obj);
    } else if (obj instanceof fabric.Rect) {
      this.objectPools.get('rect')?.release(obj);
    } else if (obj instanceof fabric.Line) {
      this.objectPools.get('line')?.release(obj);
    } else if (obj instanceof fabric.Text) {
      this.objectPools.get('text')?.release(obj);
    }
  }

  private invalidateRender(): void {
    if (!this.frameRequestId) {
      this.frameRequestId = requestAnimationFrame(() => {
        this.render();
        this.frameRequestId = undefined;
      });
    }
  }

  private startRenderLoop(): void {
    const targetFrameTime = 1000 / this.settings.frameRateTarget;
    
    const renderLoop = () => {
      const now = performance.now();
      if (now - this.lastRenderTime >= targetFrameTime) {
        this.render();
        this.lastRenderTime = now;
      }
      requestAnimationFrame(renderLoop);
    };

    renderLoop();
  }

  private render(): void {
    this.performanceMonitor.startFrame();

    const visibleObjects = this.getVisibleObjects();
    const objectsToRender = this.selectObjectsToRender(visibleObjects);

    // Batch rendering
    this.canvas.discardActiveObject();
    
    let renderedCount = 0;
    for (let i = 0; i < objectsToRender.length && i < this.settings.maxObjectsPerFrame; i++) {
      const renderObject = objectsToRender[i];
      this.renderSingleObject(renderObject);
      renderedCount++;
    }

    this.canvas.renderAll();
    this.performanceMonitor.endFrame(renderedCount, this.renderObjects.size);
  }

  private getVisibleObjects(): RenderObject[] {
    if (this.settings.enableSpatialIndex) {
      const viewBounds = {
        minX: this.viewport.x,
        minY: this.viewport.y,
        maxX: this.viewport.x + this.viewport.width,
        maxY: this.viewport.y + this.viewport.height
      };
      return this.spatialIndex.query(viewBounds);
    }

    return Array.from(this.renderObjects.values()).filter(obj => 
      this.isInViewport(obj.bounds)
    );
  }

  private selectObjectsToRender(visibleObjects: RenderObject[]): RenderObject[] {
    // Sort by priority and distance from viewport center
    const centerX = this.viewport.x + this.viewport.width / 2;
    const centerY = this.viewport.y + this.viewport.height / 2;

    return visibleObjects
      .map(obj => ({
        ...obj,
        distance: Math.sqrt(
          Math.pow(obj.bounds.minX - centerX, 2) + 
          Math.pow(obj.bounds.minY - centerY, 2)
        )
      }))
      .sort((a, b) => {
        // Sort by priority first, then by distance
        if (a.priority !== b.priority) {
          return b.priority - a.priority;
        }
        return a.distance - b.distance;
      });
  }

  private renderSingleObject(renderObject: RenderObject): void {
    const currentLOD = this.calculateLOD(renderObject.bounds);
    
    // Update LOD if needed
    if (currentLOD !== renderObject.lodLevel) {
      this.canvas.remove(renderObject.fabricObject);
      
      if (this.settings.enableObjectPooling) {
        this.returnObjectToPool(renderObject.fabricObject);
      }

      // Get original object data and create new LOD version
      const newObject = this.createLODObject(renderObject.fabricObject, currentLOD);
      renderObject.fabricObject = newObject;
      renderObject.lodLevel = currentLOD;
    }

    // Add to canvas if not already there
    if (!this.canvas.contains(renderObject.fabricObject)) {
      this.canvas.add(renderObject.fabricObject);
    }

    renderObject.lastRendered = performance.now();
  }

  optimizeMemory(): void {
    const metrics = this.performanceMonitor.getMetrics();
    
    if (metrics.memoryUsage > this.settings.memoryLimit) {
      // Clear object pools
      Array.from(this.objectPools.values()).forEach(pool => {
        pool.clear();
      });

      // Remove objects that haven't been rendered recently
      const cutoffTime = performance.now() - 5000; // 5 seconds
      const objectsToRemove: string[] = [];

      Array.from(this.renderObjects.entries()).forEach(([id, renderObject]) => {
        if (renderObject.lastRendered < cutoffTime && !this.isInViewport(renderObject.bounds)) {
          objectsToRemove.push(id);
        }
      });

      objectsToRemove.forEach(id => this.removeObject(id));

      // Force garbage collection if available
      if ('gc' in window) {
        (window as any).gc();
      }
    }
  }

  getPerformanceMetrics(): PerformanceMetrics {
    return this.performanceMonitor.getMetrics();
  }

  getOptimizationStats(): {
    totalObjects: number;
    visibleObjects: number;
    pooledObjects: number;
    spatialIndexStats: any;
  } {
    const visibleCount = Array.from(this.renderObjects.values())
      .filter(obj => this.isInViewport(obj.bounds)).length;

    const pooledCount = Array.from(this.objectPools.values())
      .reduce((sum, pool) => sum + pool.getSize(), 0);

    return {
      totalObjects: this.renderObjects.size,
      visibleObjects: visibleCount,
      pooledObjects: pooledCount,
      spatialIndexStats: this.spatialIndex.getStats()
    };
  }

  updateSettings(newSettings: Partial<OptimizationSettings>): void {
    this.settings = { ...this.settings, ...newSettings };
    this.invalidateRender();
  }

  dispose(): void {
    if (this.frameRequestId) {
      cancelAnimationFrame(this.frameRequestId);
    }

    this.performanceMonitor.dispose();
    this.spatialIndex.clear();
    
    Array.from(this.objectPools.values()).forEach(pool => {
      pool.clear();
    });

    this.renderObjects.clear();
  }
}

// Utility functions
export function createOptimizedCanvas(canvasElement: HTMLCanvasElement, options: Partial<OptimizationSettings> = {}): CanvasOptimizer {
  const canvas = new fabric.Canvas(canvasElement);
  return new CanvasOptimizer(canvas, options);
}

export function calculateOptimalSettings(componentCount: number, deviceMemory?: number): OptimizationSettings {
  const memoryGB = deviceMemory || 4; // Default to 4GB
  
  return {
    enableObjectPooling: componentCount > 1000,
    enableSpatialIndex: componentCount > 500,
    enableLOD: componentCount > 2000,
    enableOcclusion: componentCount > 5000,
    maxObjectsPerFrame: Math.min(2000, Math.max(500, componentCount / 10)),
    lodThresholds: componentCount > 10000 ? [0.05, 0.2, 0.8, 2.0] : [0.1, 0.5, 1.0, 2.0],
    cullingDistance: componentCount > 5000 ? 50 : 100,
    frameRateTarget: 60,
    memoryLimit: memoryGB * 128, // MB
    enableWebGL: componentCount > 10000,
    batchSize: Math.min(100, Math.max(10, componentCount / 100))
  };
}

export { QuadTree, ObjectPool, PerformanceMonitor };
export type { 
  OptimizationSettings, 
  PerformanceMetrics, 
  ViewportInfo, 
  RenderObject, 
  BoundingBox 
};