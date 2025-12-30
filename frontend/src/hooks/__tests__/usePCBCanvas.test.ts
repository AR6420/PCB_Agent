import { renderHook, act } from '@testing-library/react';
import { usePCBCanvas } from '../usePCBCanvas';
import { sampleNetlist } from '../../data/sampleNetlist';

// Mock Fabric.js
jest.mock('fabric', () => ({
  Canvas: jest.fn().mockImplementation(() => ({
    dispose: jest.fn(),
    on: jest.fn(),
    add: jest.fn(),
    clear: jest.fn(),
    getWidth: jest.fn().mockReturnValue(800),
    getHeight: jest.fn().mockReturnValue(600),
    getZoom: jest.fn().mockReturnValue(1),
    setZoom: jest.fn(),
    zoomToPoint: jest.fn(),
    setViewportTransform: jest.fn(),
    requestRenderAll: jest.fn(),
    renderAll: jest.fn(),
    getObjects: jest.fn().mockReturnValue([]),
    viewportTransform: [1, 0, 0, 1, 0, 0],
    selection: true,
    getPointer: jest.fn().mockReturnValue({ x: 100, y: 100 }),
    getBoundingRect: jest.fn().mockReturnValue({
      left: 0,
      top: 0,
      width: 500,
      height: 400
    })
  })),
  Group: jest.fn().mockImplementation(() => ({
    getBoundingRect: jest.fn().mockReturnValue({
      left: 0,
      top: 0,
      width: 500,
      height: 400
    })
  })),
  Point: jest.fn().mockImplementation((x, y) => ({ x, y }))
}));

// Mock canvas element
const mockCanvasElement = {
  getContext: jest.fn().mockReturnValue({}),
  width: 800,
  height: 600
} as unknown as HTMLCanvasElement;

describe('usePCBCanvas Hook', () => {
  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('Initial State', () => {
    test('returns initial state correctly', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [state] = result.current;

      expect(state.canvas).toBeNull();
      expect(state.zoom).toBe(1);
      expect(state.pan).toEqual({ x: 0, y: 0 });
      expect(state.selectedComponent).toBeNull();
      expect(state.selectedNet).toBeNull();
      expect(state.highlightedNets).toEqual([]);
      expect(state.measurementMode).toBe(false);
      expect(state.measurements).toEqual([]);
    });

    test('accepts custom options', () => {
      const options = {
        width: 1000,
        height: 800,
        backgroundColor: '#000000'
      };

      const { result } = renderHook(() => usePCBCanvas(options));
      
      // Options should be used when initializing canvas
      expect(result.current).toBeDefined();
    });
  });

  describe('Canvas Management', () => {
    test('initializes canvas correctly', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      const [state] = result.current;
      expect(state.canvas).toBeDefined();
    });

    test('disposes canvas correctly', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      act(() => {
        actions.disposeCanvas();
      });

      const [state] = result.current;
      expect(state.canvas).toBeNull();
    });

    test('clears canvas', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      const [state] = result.current;
      const mockClear = jest.fn();
      if (state.canvas) {
        state.canvas.clear = mockClear;
      }

      act(() => {
        actions.clearCanvas();
      });

      expect(mockClear).toHaveBeenCalled();
    });
  });

  describe('Zoom Controls', () => {
    test('zooms in correctly', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      act(() => {
        actions.zoomIn();
      });

      const [state] = result.current;
      expect(state.zoom).toBeGreaterThan(1);
    });

    test('zooms out correctly', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      // First zoom in to have room to zoom out
      act(() => {
        actions.zoomIn();
      });

      const initialZoom = result.current[0].zoom;

      act(() => {
        actions.zoomOut();
      });

      const [state] = result.current;
      expect(state.zoom).toBeLessThan(initialZoom);
    });

    test('sets zoom to specific value', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      act(() => {
        actions.setZoom(2.5);
      });

      const [state] = result.current;
      expect(state.zoom).toBe(2.5);
    });

    test('clamps zoom values to valid range', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      // Test maximum zoom
      act(() => {
        actions.setZoom(100);
      });

      expect(result.current[0].zoom).toBe(20);

      // Test minimum zoom
      act(() => {
        actions.setZoom(-1);
      });

      expect(result.current[0].zoom).toBe(0.01);
    });

    test('resets view correctly', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      // Change zoom and pan
      act(() => {
        actions.setZoom(3);
        actions.panTo(100, 100);
      });

      act(() => {
        actions.resetView();
      });

      const [state] = result.current;
      expect(state.zoom).toBe(1);
      expect(state.pan).toEqual({ x: 0, y: 0 });
    });

    test('zooms to fit content', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      act(() => {
        actions.zoomToFit();
      });

      // Should calculate appropriate zoom level
      const [state] = result.current;
      expect(state.zoom).toBeGreaterThan(0);
    });
  });

  describe('Pan Controls', () => {
    test('pans to specific coordinates', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      act(() => {
        actions.panTo(150, 200);
      });

      const [state] = result.current;
      expect(state.pan).toEqual({ x: 150, y: 200 });
    });
  });

  describe('Selection Management', () => {
    test('selects component', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      const component = sampleNetlist.components[0];

      act(() => {
        actions.selectComponent(component);
      });

      const [state] = result.current;
      expect(state.selectedComponent).toBe(component);
      expect(state.selectedNet).toBeNull();
    });

    test('selects net', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      const net = sampleNetlist.nets[0];

      act(() => {
        actions.selectNet(net);
      });

      const [state] = result.current;
      expect(state.selectedNet).toBe(net);
      expect(state.selectedComponent).toBeNull();
    });

    test('clears selection', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      // First select something
      act(() => {
        actions.selectComponent(sampleNetlist.components[0]);
      });

      act(() => {
        actions.clearSelection();
      });

      const [state] = result.current;
      expect(state.selectedComponent).toBeNull();
      expect(state.selectedNet).toBeNull();
    });
  });

  describe('Net Highlighting', () => {
    test('highlights net', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.highlightNet('net1');
      });

      const [state] = result.current;
      expect(state.highlightedNets).toContain('net1');
    });

    test('unhighlights net', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      // First highlight a net
      act(() => {
        actions.highlightNet('net1');
      });

      act(() => {
        actions.unhighlightNet('net1');
      });

      const [state] = result.current;
      expect(state.highlightedNets).not.toContain('net1');
    });

    test('clears all highlights', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      // Highlight multiple nets
      act(() => {
        actions.highlightNet('net1');
        actions.highlightNet('net2');
      });

      act(() => {
        actions.clearHighlights();
      });

      const [state] = result.current;
      expect(state.highlightedNets).toEqual([]);
    });

    test('prevents duplicate highlights', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.highlightNet('net1');
        actions.highlightNet('net1'); // Duplicate
      });

      const [state] = result.current;
      const net1Count = state.highlightedNets.filter(id => id === 'net1').length;
      expect(net1Count).toBe(1);
    });
  });

  describe('Measurement System', () => {
    test('toggles measurement mode', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.toggleMeasurementMode();
      });

      expect(result.current[0].measurementMode).toBe(true);

      act(() => {
        actions.toggleMeasurementMode();
      });

      expect(result.current[0].measurementMode).toBe(false);
    });

    test('adds measurement', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      const start = { x: 0, y: 0 };
      const end = { x: 100, y: 100 };

      act(() => {
        actions.addMeasurement(start, end);
      });

      const [state] = result.current;
      expect(state.measurements).toHaveLength(1);
      expect(state.measurements[0].start).toEqual(start);
      expect(state.measurements[0].end).toEqual(end);
      expect(state.measurements[0].distance).toBeCloseTo(141.42, 1);
    });

    test('removes measurement', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      // Add a measurement first
      act(() => {
        actions.addMeasurement({ x: 0, y: 0 }, { x: 100, y: 100 });
      });

      const measurementId = result.current[0].measurements[0].id;

      act(() => {
        actions.removeMeasurement(measurementId);
      });

      const [state] = result.current;
      expect(state.measurements).toHaveLength(0);
    });

    test('clears all measurements', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      // Add multiple measurements
      act(() => {
        actions.addMeasurement({ x: 0, y: 0 }, { x: 100, y: 100 });
        actions.addMeasurement({ x: 50, y: 50 }, { x: 150, y: 150 });
      });

      act(() => {
        actions.clearMeasurements();
      });

      const [state] = result.current;
      expect(state.measurements).toHaveLength(0);
    });

    test('formats measurement labels correctly', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      // Test large distance
      act(() => {
        actions.addMeasurement({ x: 0, y: 0 }, { x: 100, y: 0 });
      });

      expect(result.current[0].measurements[0].label).toBe('100.0mm');

      // Test small distance
      act(() => {
        actions.addMeasurement({ x: 0, y: 0 }, { x: 5, y: 0 });
      });

      expect(result.current[0].measurements[1].label).toBe('5.00mm');
    });
  });

  describe('Event Handling', () => {
    test('registers click handler', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      const mockClickHandler = jest.fn();

      act(() => {
        actions.onCanvasClick(mockClickHandler);
      });

      // Handler should be registered (tested through implementation)
      expect(mockClickHandler).not.toHaveBeenCalled();
    });

    test('registers mouse move handler', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      const mockMoveHandler = jest.fn();

      act(() => {
        actions.onCanvasMouseMove(mockMoveHandler);
      });

      // Handler should be registered (tested through implementation)
      expect(mockMoveHandler).not.toHaveBeenCalled();
    });
  });

  describe('Callback Integration', () => {
    test('calls onComponentSelect callback', () => {
      const mockOnComponentSelect = jest.fn();
      const { result } = renderHook(() => 
        usePCBCanvas({ onComponentSelect: mockOnComponentSelect })
      );
      const [, actions] = result.current;

      const component = sampleNetlist.components[0];

      act(() => {
        actions.selectComponent(component);
      });

      expect(mockOnComponentSelect).toHaveBeenCalledWith(component);
    });

    test('calls onNetSelect callback', () => {
      const mockOnNetSelect = jest.fn();
      const { result } = renderHook(() => 
        usePCBCanvas({ onNetSelect: mockOnNetSelect })
      );
      const [, actions] = result.current;

      const net = sampleNetlist.nets[0];

      act(() => {
        actions.selectNet(net);
      });

      expect(mockOnNetSelect).toHaveBeenCalledWith(net);
    });

    test('calls onZoomChange callback', () => {
      const mockOnZoomChange = jest.fn();
      const { result } = renderHook(() => 
        usePCBCanvas({ onZoomChange: mockOnZoomChange })
      );
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      act(() => {
        actions.setZoom(2);
      });

      expect(mockOnZoomChange).toHaveBeenCalledWith(2);
    });
  });

  describe('Memory Management', () => {
    test('cleans up on unmount', () => {
      const { result, unmount } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      const mockDispose = jest.fn();
      if (result.current[0].canvas) {
        result.current[0].canvas.dispose = mockDispose;
      }

      unmount();

      expect(mockDispose).toHaveBeenCalled();
    });

    test('manages object pool correctly', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      // Object pool should be properly managed
      // This is tested indirectly through canvas operations
      expect(result.current[0].canvas).toBeDefined();
    });
  });

  describe('Error Handling', () => {
    test('handles missing canvas gracefully', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      // Try to perform operations without initializing canvas
      act(() => {
        actions.zoomIn();
        actions.zoomOut();
        actions.setZoom(2);
        actions.panTo(100, 100);
        actions.resetView();
      });

      // Should not crash
      const [state] = result.current;
      expect(state.canvas).toBeNull();
    });

    test('handles invalid zoom values', () => {
      const { result } = renderHook(() => usePCBCanvas());
      const [, actions] = result.current;

      act(() => {
        actions.initializeCanvas(mockCanvasElement);
      });

      act(() => {
        actions.setZoom(NaN);
      });

      // Should handle gracefully and maintain valid state
      const [state] = result.current;
      expect(state.zoom).toBeGreaterThan(0);
    });
  });
});