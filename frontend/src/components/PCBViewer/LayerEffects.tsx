import React, { useEffect, useRef, useCallback } from 'react';
import * as fabric from 'fabric';
import { LayerStyle } from './LayerManager';

export interface LayerEffectsProps {
  canvas: fabric.Canvas | null;
  layerId: number;
  style: LayerStyle;
  objects: fabric.Object[];
  enabled: boolean;
}

export interface EffectFilter {
  type: 'glow' | 'outline' | 'shadow' | 'blur' | 'copper' | 'transparency';
  enabled: boolean;
  parameters: Record<string, any>;
}

// Custom fabric.js filters for layer effects
class GlowFilter extends (fabric.filters.BaseFilter as any) {
  type = 'Glow';
  color: string;
  intensity: number;
  blur: number;

  constructor(options: { color?: string; intensity?: number; blur?: number } = {}) {
    super();
    this.color = options.color || '#00FFFF';
    this.intensity = options.intensity || 0.5;
    this.blur = options.blur || 10;
  }

  applyTo2d(options: { imageData: ImageData; canvasEl: HTMLCanvasElement }) {
    const { imageData, canvasEl } = options;
    const ctx = canvasEl.getContext('2d')!;
    
    // Create glow effect using shadow blur
    ctx.shadowColor = this.color;
    ctx.shadowBlur = this.blur * this.intensity;
    ctx.globalCompositeOperation = 'source-over';
    
    // Draw the glow
    ctx.drawImage(canvasEl, 0, 0);
    
    // Reset shadow
    ctx.shadowColor = 'transparent';
    ctx.shadowBlur = 0;
  }

  toObject() {
    return {
      type: this.type,
      color: this.color,
      intensity: this.intensity,
      blur: this.blur
    };
  }

  static fromObject(object: any) {
    return new GlowFilter(object);
  }
}

class OutlineFilter extends (fabric.filters.BaseFilter as any) {
  type = 'Outline';
  color: string;
  width: number;

  constructor(options: { color?: string; width?: number } = {}) {
    super();
    this.color = options.color || '#FFFFFF';
    this.width = options.width || 1;
  }

  applyTo2d(options: { imageData: ImageData; canvasEl: HTMLCanvasElement }) {
    const { canvasEl } = options;
    const ctx = canvasEl.getContext('2d')!;
    
    // Store original composite operation
    const originalComposite = ctx.globalCompositeOperation;
    
    // Draw outline by drawing the same image multiple times with offset
    ctx.strokeStyle = this.color;
    ctx.lineWidth = this.width;
    ctx.globalCompositeOperation = 'source-over';
    
    // Draw outline in 8 directions
    for (let angle = 0; angle < Math.PI * 2; angle += Math.PI / 4) {
      const x = Math.cos(angle) * this.width;
      const y = Math.sin(angle) * this.width;
      ctx.drawImage(canvasEl, x, y);
    }
    
    // Restore original composite operation
    ctx.globalCompositeOperation = originalComposite;
  }

  toObject() {
    return {
      type: this.type,
      color: this.color,
      width: this.width
    };
  }

  static fromObject(object: any) {
    return new OutlineFilter(object);
  }
}

class CopperFilter extends (fabric.filters.BaseFilter as any) {
  type = 'Copper';
  reflectivity: number;
  roughness: number;
  patina: boolean;

  constructor(options: { reflectivity?: number; roughness?: number; patina?: boolean } = {}) {
    super();
    this.reflectivity = options.reflectivity || 0.8;
    this.roughness = options.roughness || 0.3;
    this.patina = options.patina || false;
  }

  applyTo2d(options: { imageData: ImageData; canvasEl: HTMLCanvasElement }) {
    const { imageData } = options;
    const data = imageData.data;
    
    // Apply copper coloring and texture
    for (let i = 0; i < data.length; i += 4) {
      if (data[i + 3] > 0) { // Only process non-transparent pixels
        // Copper base color (184, 115, 51)
        const baseR = 184;
        const baseG = 115;
        const baseB = 51;
        
        // Add noise for texture based on roughness
        const noise = (Math.random() - 0.5) * this.roughness * 50;
        
        // Apply copper coloring
        data[i] = Math.min(255, Math.max(0, baseR + noise * this.reflectivity));
        data[i + 1] = Math.min(255, Math.max(0, baseG + noise * this.reflectivity));
        data[i + 2] = Math.min(255, Math.max(0, baseB + noise * this.reflectivity));
        
        // Add patina effect if enabled
        if (this.patina && Math.random() < 0.1) {
          data[i] = Math.min(255, data[i] + 30); // Add green tint
          data[i + 1] = Math.min(255, data[i + 1] + 50);
          data[i + 2] = Math.min(255, data[i + 2] + 30);
        }
      }
    }
  }

  toObject() {
    return {
      type: this.type,
      reflectivity: this.reflectivity,
      roughness: this.roughness,
      patina: this.patina
    };
  }

  static fromObject(object: any) {
    return new CopperFilter(object);
  }
}

// Register custom filters
(fabric.filters as any).Glow = GlowFilter;
(fabric.filters as any).Outline = OutlineFilter;
(fabric.filters as any).Copper = CopperFilter;

const LayerEffects: React.FC<LayerEffectsProps> = ({
  canvas,
  layerId,
  style,
  objects,
  enabled
}) => {
  const effectsRef = useRef<Map<string, any>>(new Map());
  const animationRef = useRef<number | null>(null);

  // Create glow effect using shadow
  const createGlowEffect = useCallback((object: fabric.Object, index: number) => {
    if (!style.glowEnabled) return;
    
    const glowShadow = new fabric.Shadow({
      color: style.glowColor,
      blur: style.glowIntensity * 20,
      offsetX: 0,
      offsetY: 0
    });
    
    object.set({ shadow: glowShadow });
    effectsRef.current.set(`${layerId}-${index}-glow`, glowShadow);
  }, [style.glowEnabled, style.glowColor, style.glowIntensity, layerId]);

  // Create outline effect using stroke
  const createOutlineEffect = useCallback((object: fabric.Object, index: number) => {
    if (!style.outlineEnabled) return;
    
    object.set({
      stroke: style.outlineColor,
      strokeWidth: style.outlineWidth
    });
    
    effectsRef.current.set(`${layerId}-${index}-outline`, { 
      color: style.outlineColor, 
      width: style.outlineWidth 
    });
  }, [style.outlineEnabled, style.outlineColor, style.outlineWidth, layerId]);

  // Create copper appearance effect
  const createCopperEffect = useCallback((object: fabric.Object, index: number) => {
    if (!style.copperAppearance) return;
    
    // Apply copper material properties using basic fabric.js features
    object.set({
      fill: '#B87333', // Copper base color
      stroke: '#8B4513', // Darker copper for stroke
      shadow: new fabric.Shadow({
        color: 'rgba(255, 215, 0, 0.3)', // Golden reflection
        blur: 5,
        offsetX: 2,
        offsetY: 2
      })
    });
    
    effectsRef.current.set(`${layerId}-${index}-copper`, {
      reflectivity: style.reflectivity,
      roughness: style.roughness
    });
  }, [style.copperAppearance, style.reflectivity, style.roughness, layerId]);

  // Apply transparency with blend mode
  const applyTransparency = useCallback((object: fabric.Object) => {
    if (object instanceof fabric.Group || object instanceof fabric.Object) {
      object.set({
        opacity: style.opacity,
        globalCompositeOperation: style.blendMode
      });
    }
  }, [style.opacity, style.blendMode]);

  // Create animated glow effect
  const createAnimatedGlow = useCallback((object: fabric.Object, index: number) => {
    if (!style.glowEnabled) return;
    
    let glowPhase = 0;
    const baseIntensity = style.glowIntensity;
    
    const animate = () => {
      glowPhase += 0.05;
      const currentIntensity = baseIntensity + Math.sin(glowPhase) * 0.2;
      
      // Update glow shadow if it exists
      const glowShadow = effectsRef.current.get(`${layerId}-${index}-glow`);
      if (glowShadow) {
        const newShadow = new fabric.Shadow({
          color: style.glowColor,
          blur: Math.max(0, Math.min(40, currentIntensity * 20)),
          offsetX: 0,
          offsetY: 0
        });
        object.set({ shadow: newShadow });
        canvas?.renderAll();
      }
      
      if (style.glowEnabled) {
        animationRef.current = requestAnimationFrame(animate);
      }
    };
    
    animationRef.current = requestAnimationFrame(animate);
  }, [canvas, style.glowEnabled, style.glowIntensity, style.glowColor, layerId]);

  // Create trace glow effect for copper layers
  const createTraceGlow = useCallback((object: fabric.Object) => {
    if (!style.copperAppearance || !style.glowEnabled) return;
    
    // Create a more intense glow for copper traces
    const traceGlow = new fabric.Shadow({
      color: style.glowColor,
      blur: style.glowIntensity * 20,
      offsetX: 0,
      offsetY: 0
    });
    
    object.set({ shadow: traceGlow });
  }, [style.copperAppearance, style.glowEnabled, style.glowColor, style.glowIntensity]);

  // Apply all effects to objects
  const applyEffects = useCallback(() => {
    if (!canvas || !enabled) return;
    
    objects.forEach((object, index) => {
      // Clear existing effects
      effectsRef.current.clear();
      
      // Apply transparency first
      applyTransparency(object);
      
      // Apply visual effects
      if (style.glowEnabled) {
        createGlowEffect(object, index);
        if (style.copperAppearance) {
          createTraceGlow(object);
        }
      }
      
      if (style.outlineEnabled) {
        createOutlineEffect(object, index);
      }
      
      if (style.copperAppearance) {
        createCopperEffect(object, index);
      }
      
      // Update object color
      if (object.fill !== style.color) {
        object.set({ fill: style.color });
      }
    });
    
    // Start animations if needed
    if (style.glowEnabled && objects.length > 0) {
      createAnimatedGlow(objects[0], 0); // Animate the first object as a sample
    }
    
    canvas.renderAll();
  }, [
    canvas,
    objects,
    enabled,
    style,
    applyTransparency,
    createGlowEffect,
    createOutlineEffect,
    createCopperEffect,
    createTraceGlow,
    createAnimatedGlow
  ]);

  // Remove all effects
  const removeEffects = useCallback(() => {
    if (!canvas) return;
    
    // Stop animations
    if (animationRef.current) {
      cancelAnimationFrame(animationRef.current);
      animationRef.current = null;
    }
    
    objects.forEach(object => {
      // Reset properties
      object.set({
        opacity: 1,
        globalCompositeOperation: 'source-over',
        shadow: null,
        stroke: undefined,
        strokeWidth: 0
      });
    });
    
    effectsRef.current.clear();
    canvas.renderAll();
  }, [canvas, objects]);

  // Apply effects when style changes
  useEffect(() => {
    if (enabled) {
      applyEffects();
    } else {
      removeEffects();
    }
    
    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
    };
  }, [enabled, applyEffects, removeEffects]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (animationRef.current) {
        cancelAnimationFrame(animationRef.current);
      }
      removeEffects();
    };
  }, [removeEffects]);

  // LayerEffects is a logic-only component, no rendering
  return null;
};

// Utility functions for creating effects
export const createLayerEffects = {
  // Create solder mask effect
  solderMask: (color: string = '#2E8B57'): Partial<LayerStyle> => ({
    color,
    opacity: 0.8,
    blendMode: 'multiply',
    glowEnabled: false,
    outlineEnabled: false,
    copperAppearance: false,
    roughness: 0.9,
    reflectivity: 0.1
  }),

  // Create silkscreen effect
  silkscreen: (color: string = '#FFFFFF'): Partial<LayerStyle> => ({
    color,
    opacity: 0.9,
    blendMode: 'screen',
    glowEnabled: false,
    outlineEnabled: true,
    outlineColor: '#000000',
    outlineWidth: 0.5,
    copperAppearance: false
  }),

  // Create copper trace effect
  copperTrace: (color: string = '#B87333'): Partial<LayerStyle> => ({
    color,
    opacity: 1.0,
    blendMode: 'normal',
    glowEnabled: true,
    glowColor: '#FFD700',
    glowIntensity: 0.3,
    outlineEnabled: false,
    copperAppearance: true,
    reflectivity: 0.8,
    roughness: 0.3
  }),

  // Create drill layer effect
  drillLayer: (color: string = '#000000'): Partial<LayerStyle> => ({
    color,
    opacity: 0.8,
    blendMode: 'multiply',
    glowEnabled: false,
    outlineEnabled: true,
    outlineColor: '#FFFFFF',
    outlineWidth: 1,
    copperAppearance: false
  }),

  // Create highlight effect
  highlight: (color: string = '#FFFF00'): Partial<LayerStyle> => ({
    color,
    opacity: 0.6,
    blendMode: 'screen',
    glowEnabled: true,
    glowColor: color,
    glowIntensity: 0.8,
    outlineEnabled: true,
    outlineColor: color,
    outlineWidth: 2,
    copperAppearance: false
  }),

  // Create x-ray effect
  xray: (color: string = '#00FFFF'): Partial<LayerStyle> => ({
    color,
    opacity: 0.3,
    blendMode: 'screen',
    glowEnabled: true,
    glowColor: color,
    glowIntensity: 0.5,
    outlineEnabled: true,
    outlineColor: '#FFFFFF',
    outlineWidth: 1,
    copperAppearance: false
  })
};

// Export filter classes for external use
export { GlowFilter, OutlineFilter, CopperFilter };
export default LayerEffects;