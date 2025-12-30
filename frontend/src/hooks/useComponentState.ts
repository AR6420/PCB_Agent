import { useState, useCallback, useRef, useEffect } from 'react';
import { Component } from '../types/netlist';

export interface ComponentState {
  x: number;
  y: number;
  rotation: number;
  selected: boolean;
  highlighted: boolean;
  locked: boolean;
  visible: boolean;
}

export interface ComponentStateUpdate {
  x?: number;
  y?: number;
  rotation?: number;
  selected?: boolean;
  highlighted?: boolean;
  locked?: boolean;
  visible?: boolean;
}

export interface UseComponentStateOptions {
  onPositionChange?: (componentRef: string, position: { x: number; y: number; rotation: number }) => void;
  onSelectionChange?: (componentRef: string, selected: boolean) => void;
  onHighlightChange?: (componentRef: string, highlighted: boolean) => void;
  persistToLocalStorage?: boolean;
  storageKey?: string;
}

export interface UseComponentStateReturn {
  // State access
  getComponentState: (componentRef: string) => ComponentState | undefined;
  getAllComponentStates: () => Record<string, ComponentState>;
  
  // State updates
  updateComponentState: (componentRef: string, updates: ComponentStateUpdate) => void;
  setComponentPosition: (componentRef: string, x: number, y: number, rotation?: number) => void;
  setComponentSelection: (componentRef: string, selected: boolean) => void;
  setComponentHighlight: (componentRef: string, highlighted: boolean) => void;
  setComponentLocked: (componentRef: string, locked: boolean) => void;
  setComponentVisible: (componentRef: string, visible: boolean) => void;
  
  // Bulk operations
  initializeComponents: (components: Component[]) => void;
  resetComponentStates: () => void;
  clearSelection: () => void;
  clearHighlights: () => void;
  
  // Utility functions
  getSelectedComponents: () => string[];
  getHighlightedComponents: () => string[];
  getVisibleComponents: () => string[];
  getLockedComponents: () => string[];
  
  // Position helpers
  getComponentPosition: (componentRef: string) => { x: number; y: number; rotation: number } | undefined;
  hasComponentMoved: (componentRef: string, originalPosition: { x: number; y: number; rotation: number }) => boolean;
  resetComponentPosition: (componentRef: string, originalPosition: { x: number; y: number; rotation: number }) => void;
}

const createDefaultState = (component: Component): ComponentState => ({
  x: component.x,
  y: component.y,
  rotation: component.rotation,
  selected: false,
  highlighted: false,
  locked: false,
  visible: true
});

export const useComponentState = (options: UseComponentStateOptions = {}): UseComponentStateReturn => {
  const {
    onPositionChange,
    onSelectionChange,
    onHighlightChange,
    persistToLocalStorage = false,
    storageKey = 'pcb-component-state'
  } = options;

  // State storage
  const [componentStates, setComponentStates] = useState<Record<string, ComponentState>>({});
  
  // Reference to original positions for reset functionality
  const originalPositionsRef = useRef<Record<string, { x: number; y: number; rotation: number }>>({});
  
  // Load from localStorage on mount
  useEffect(() => {
    if (persistToLocalStorage) {
      try {
        const stored = localStorage.getItem(storageKey);
        if (stored) {
          const parsedState = JSON.parse(stored);
          setComponentStates(parsedState);
        }
      } catch (error) {
        console.warn('Failed to load component state from localStorage:', error);
      }
    }
  }, [persistToLocalStorage, storageKey]);

  // Save to localStorage when state changes
  useEffect(() => {
    if (persistToLocalStorage && Object.keys(componentStates).length > 0) {
      try {
        localStorage.setItem(storageKey, JSON.stringify(componentStates));
      } catch (error) {
        console.warn('Failed to save component state to localStorage:', error);
      }
    }
  }, [componentStates, persistToLocalStorage, storageKey]);

  // Get component state
  const getComponentState = useCallback((componentRef: string): ComponentState | undefined => {
    return componentStates[componentRef];
  }, [componentStates]);

  // Get all component states
  const getAllComponentStates = useCallback((): Record<string, ComponentState> => {
    return componentStates;
  }, [componentStates]);

  // Update component state
  const updateComponentState = useCallback((componentRef: string, updates: ComponentStateUpdate) => {
    setComponentStates(prev => {
      const currentState = prev[componentRef];
      if (!currentState) return prev;

      const newState = { ...currentState, ...updates };
      
      // Trigger callbacks for specific changes
      if (updates.x !== undefined || updates.y !== undefined || updates.rotation !== undefined) {
        if (onPositionChange) {
          onPositionChange(componentRef, {
            x: newState.x,
            y: newState.y,
            rotation: newState.rotation
          });
        }
      }
      
      if (updates.selected !== undefined && onSelectionChange) {
        onSelectionChange(componentRef, newState.selected);
      }
      
      if (updates.highlighted !== undefined && onHighlightChange) {
        onHighlightChange(componentRef, newState.highlighted);
      }

      return {
        ...prev,
        [componentRef]: newState
      };
    });
  }, [onPositionChange, onSelectionChange, onHighlightChange]);

  // Set component position
  const setComponentPosition = useCallback((componentRef: string, x: number, y: number, rotation?: number) => {
    const updates: ComponentStateUpdate = { x, y };
    if (rotation !== undefined) {
      updates.rotation = rotation;
    }
    updateComponentState(componentRef, updates);
  }, [updateComponentState]);

  // Set component selection
  const setComponentSelection = useCallback((componentRef: string, selected: boolean) => {
    updateComponentState(componentRef, { selected });
  }, [updateComponentState]);

  // Set component highlight
  const setComponentHighlight = useCallback((componentRef: string, highlighted: boolean) => {
    updateComponentState(componentRef, { highlighted });
  }, [updateComponentState]);

  // Set component locked state
  const setComponentLocked = useCallback((componentRef: string, locked: boolean) => {
    updateComponentState(componentRef, { locked });
  }, [updateComponentState]);

  // Set component visibility
  const setComponentVisible = useCallback((componentRef: string, visible: boolean) => {
    updateComponentState(componentRef, { visible });
  }, [updateComponentState]);

  // Initialize components
  const initializeComponents = useCallback((components: Component[]) => {
    const newStates: Record<string, ComponentState> = {};
    const newOriginalPositions: Record<string, { x: number; y: number; rotation: number }> = {};

    components.forEach(component => {
      // Preserve existing state if it exists, otherwise create default
      const existingState = componentStates[component.reference];
      newStates[component.reference] = existingState || createDefaultState(component);
      
      // Store original positions
      newOriginalPositions[component.reference] = {
        x: component.x,
        y: component.y,
        rotation: component.rotation
      };
    });

    setComponentStates(newStates);
    originalPositionsRef.current = newOriginalPositions;
  }, [componentStates]);

  // Reset all component states
  const resetComponentStates = useCallback(() => {
    setComponentStates({});
    originalPositionsRef.current = {};
  }, []);

  // Clear all selections
  const clearSelection = useCallback(() => {
    setComponentStates(prev => {
      const updated = { ...prev };
      Object.keys(updated).forEach(ref => {
        if (updated[ref].selected) {
          updated[ref] = { ...updated[ref], selected: false };
          if (onSelectionChange) {
            onSelectionChange(ref, false);
          }
        }
      });
      return updated;
    });
  }, [onSelectionChange]);

  // Clear all highlights
  const clearHighlights = useCallback(() => {
    setComponentStates(prev => {
      const updated = { ...prev };
      Object.keys(updated).forEach(ref => {
        if (updated[ref].highlighted) {
          updated[ref] = { ...updated[ref], highlighted: false };
          if (onHighlightChange) {
            onHighlightChange(ref, false);
          }
        }
      });
      return updated;
    });
  }, [onHighlightChange]);

  // Get selected components
  const getSelectedComponents = useCallback((): string[] => {
    return Object.entries(componentStates)
      .filter(([, state]) => state.selected)
      .map(([ref]) => ref);
  }, [componentStates]);

  // Get highlighted components
  const getHighlightedComponents = useCallback((): string[] => {
    return Object.entries(componentStates)
      .filter(([, state]) => state.highlighted)
      .map(([ref]) => ref);
  }, [componentStates]);

  // Get visible components
  const getVisibleComponents = useCallback((): string[] => {
    return Object.entries(componentStates)
      .filter(([, state]) => state.visible)
      .map(([ref]) => ref);
  }, [componentStates]);

  // Get locked components
  const getLockedComponents = useCallback((): string[] => {
    return Object.entries(componentStates)
      .filter(([, state]) => state.locked)
      .map(([ref]) => ref);
  }, [componentStates]);

  // Get component position
  const getComponentPosition = useCallback((componentRef: string): { x: number; y: number; rotation: number } | undefined => {
    const state = componentStates[componentRef];
    if (!state) return undefined;
    
    return {
      x: state.x,
      y: state.y,
      rotation: state.rotation
    };
  }, [componentStates]);

  // Check if component has moved from original position
  const hasComponentMoved = useCallback((componentRef: string, originalPosition: { x: number; y: number; rotation: number }): boolean => {
    const currentState = componentStates[componentRef];
    if (!currentState) return false;

    const tolerance = 0.001; // Small tolerance for floating point comparison
    return (
      Math.abs(currentState.x - originalPosition.x) > tolerance ||
      Math.abs(currentState.y - originalPosition.y) > tolerance ||
      Math.abs(currentState.rotation - originalPosition.rotation) > tolerance
    );
  }, [componentStates]);

  // Reset component to original position
  const resetComponentPosition = useCallback((componentRef: string, originalPosition: { x: number; y: number; rotation: number }) => {
    updateComponentState(componentRef, {
      x: originalPosition.x,
      y: originalPosition.y,
      rotation: originalPosition.rotation
    });
  }, [updateComponentState]);

  return {
    // State access
    getComponentState,
    getAllComponentStates,
    
    // State updates
    updateComponentState,
    setComponentPosition,
    setComponentSelection,
    setComponentHighlight,
    setComponentLocked,
    setComponentVisible,
    
    // Bulk operations
    initializeComponents,
    resetComponentStates,
    clearSelection,
    clearHighlights,
    
    // Utility functions
    getSelectedComponents,
    getHighlightedComponents,
    getVisibleComponents,
    getLockedComponents,
    
    // Position helpers
    getComponentPosition,
    hasComponentMoved,
    resetComponentPosition
  };
};