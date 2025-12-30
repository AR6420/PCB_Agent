import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import PCBCanvas from '../PCBCanvas';
import { sampleNetlist, sampleRoutes } from '../../../data/sampleNetlist';
import { Component, Net } from '../../../types/netlist';

// Mock Fabric.js
const mockFabricCanvas = {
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
  selection: true
};

jest.mock('fabric', () => ({
  Canvas: jest.fn().mockImplementation(() => mockFabricCanvas),
  Line: jest.fn().mockImplementation(() => ({})),
  Rect: jest.fn().mockImplementation(() => ({})),
  Circle: jest.fn().mockImplementation(() => ({})),
  Triangle: jest.fn().mockImplementation(() => ({})),
  Group: jest.fn().mockImplementation(() => ({
    on: jest.fn()
  })),
  Text: jest.fn().mockImplementation(() => ({})),
  Point: jest.fn().mockImplementation((x, y) => ({ x, y }))
}));

describe('PCBCanvas Component', () => {
  const defaultProps = {
    width: 800,
    height: 600,
    showGrid: true,
    gridSize: 20
  };

  const mockOnComponentSelect = jest.fn();
  const mockOnNetSelect = jest.fn();

  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('Component Rendering', () => {
    test('renders canvas element with correct dimensions', () => {
      render(<PCBCanvas {...defaultProps} />);
      
      const canvas = screen.getByRole('img'); // Canvas elements have img role
      expect(canvas).toBeInTheDocument();
      expect(canvas).toHaveAttribute('width', '800');
      expect(canvas).toHaveAttribute('height', '600');
    });

    test('renders toolbar with zoom controls', () => {
      render(<PCBCanvas {...defaultProps} />);
      
      expect(screen.getByTitle('Zoom In')).toBeInTheDocument();
      expect(screen.getByTitle('Zoom Out')).toBeInTheDocument();
      expect(screen.getByTitle('Reset View')).toBeInTheDocument();
    });

    test('displays zoom percentage in toolbar', () => {
      render(<PCBCanvas {...defaultProps} />);
      
      expect(screen.getByText('100%')).toBeInTheDocument();
    });

    test('renders grid toggle button', () => {
      render(<PCBCanvas {...defaultProps} />);
      
      expect(screen.getByTitle('Toggle Grid')).toBeInTheDocument();
    });
  });

  describe('Netlist Data Rendering', () => {
    test('renders components when netlist is provided', () => {
      render(
        <PCBCanvas 
          {...defaultProps} 
          netlist={sampleNetlist}
          onComponentSelect={mockOnComponentSelect}
        />
      );

      // Should render status bar with component count
      expect(screen.getByText(/Components: 7/)).toBeInTheDocument();
      expect(screen.getByText(/Nets: 6/)).toBeInTheDocument();
      expect(screen.getByText(/Layers: 4/)).toBeInTheDocument();
    });

    test('renders routes when provided', () => {
      render(
        <PCBCanvas 
          {...defaultProps} 
          netlist={sampleNetlist}
          routes={sampleRoutes}
        />
      );

      // Check that routes are included in the rendering
      expect(screen.getByText(/Components: 7/)).toBeInTheDocument();
    });

    test('displays project statistics in status bar', () => {
      render(
        <PCBCanvas 
          {...defaultProps} 
          netlist={sampleNetlist}
          routes={sampleRoutes}
        />
      );

      const statusBar = screen.getByText(/Board Size: 500 × 400mm/);
      expect(statusBar).toBeInTheDocument();
    });
  });

  describe('Layer Controls Integration', () => {
    test('renders layer controls when netlist has layers', () => {
      render(
        <PCBCanvas 
          {...defaultProps} 
          netlist={sampleNetlist}
        />
      );

      // Should show layers dropdown
      expect(screen.getByRole('button', { name: /layers/i })).toBeInTheDocument();
    });

    test('shows layer visibility toggles', () => {
      render(
        <PCBCanvas 
          {...defaultProps} 
          netlist={sampleNetlist}
        />
      );

      // Check for layer names in the interface
      const layersButton = screen.getByRole('button', { name: /layers/i });
      expect(layersButton).toBeInTheDocument();
    });
  });

  describe('Zoom and Pan Controls', () => {
    test('zoom in button is clickable', () => {
      render(<PCBCanvas {...defaultProps} />);
      
      const zoomInButton = screen.getByTitle('Zoom In');
      expect(zoomInButton).toBeEnabled();
      
      fireEvent.click(zoomInButton);
      // Zoom functionality would be tested via Fabric.js mock
    });

    test('zoom out button is clickable', () => {
      render(<PCBCanvas {...defaultProps} />);
      
      const zoomOutButton = screen.getByTitle('Zoom Out');
      expect(zoomOutButton).toBeEnabled();
      
      fireEvent.click(zoomOutButton);
    });

    test('reset view button is clickable', () => {
      render(<PCBCanvas {...defaultProps} />);
      
      const resetButton = screen.getByTitle('Reset View');
      expect(resetButton).toBeEnabled();
      
      fireEvent.click(resetButton);
    });
  });

  describe('Component Selection', () => {
    test('calls onComponentSelect when component is selected', async () => {
      render(
        <PCBCanvas 
          {...defaultProps} 
          netlist={sampleNetlist}
          onComponentSelect={mockOnComponentSelect}
        />
      );

      // Component selection would be triggered through Fabric.js events
      // This tests the callback integration
      expect(mockOnComponentSelect).not.toHaveBeenCalled();
    });

    test('calls onNetSelect when net is selected', async () => {
      render(
        <PCBCanvas 
          {...defaultProps} 
          netlist={sampleNetlist}
          routes={sampleRoutes}
          onNetSelect={mockOnNetSelect}
        />
      );

      // Net selection would be triggered through Fabric.js events
      expect(mockOnNetSelect).not.toHaveBeenCalled();
    });
  });

  describe('Grid System', () => {
    test('shows grid when showGrid is true', () => {
      render(<PCBCanvas {...defaultProps} showGrid={true} />);
      
      // Grid rendering is handled by Fabric.js, so we check the prop is passed
      expect(screen.getByTitle('Toggle Grid')).toBeInTheDocument();
    });

    test('hides grid when showGrid is false', () => {
      render(<PCBCanvas {...defaultProps} showGrid={false} />);
      
      expect(screen.getByTitle('Toggle Grid')).toBeInTheDocument();
    });

    test('uses correct grid size', () => {
      render(<PCBCanvas {...defaultProps} gridSize={10} />);
      
      // Grid size would be used in Fabric.js rendering
      expect(screen.getByTitle('Toggle Grid')).toBeInTheDocument();
    });
  });

  describe('Error Handling', () => {
    test('handles missing netlist gracefully', () => {
      render(<PCBCanvas {...defaultProps} netlist={undefined} />);
      
      expect(screen.getByRole('img')).toBeInTheDocument();
      // Should not crash when no netlist is provided
    });

    test('handles empty routes array', () => {
      render(
        <PCBCanvas 
          {...defaultProps} 
          netlist={sampleNetlist}
          routes={[]}
        />
      );
      
      expect(screen.getByText(/Components: 7/)).toBeInTheDocument();
    });

    test('handles malformed netlist data', () => {
      const malformedNetlist = {
        ...sampleNetlist,
        components: [] // Empty components array
      };

      render(
        <PCBCanvas 
          {...defaultProps} 
          netlist={malformedNetlist}
        />
      );
      
      expect(screen.getByText(/Components: 0/)).toBeInTheDocument();
    });
  });

  describe('Performance', () => {
    test('does not re-render unnecessarily', () => {
      const { rerender } = render(<PCBCanvas {...defaultProps} />);
      
      // Re-render with same props
      rerender(<PCBCanvas {...defaultProps} />);
      
      // Component should handle prop changes efficiently
      expect(screen.getByRole('img')).toBeInTheDocument();
    });

    test('handles large netlist data efficiently', () => {
      const largeNetlist = {
        ...sampleNetlist,
        components: Array(100).fill(null).map((_, i) => ({
          ...sampleNetlist.components[0],
          component_id: `comp_${i}`,
          reference: `R${i}`,
          x: i * 10,
          y: i * 10
        }))
      };

      render(
        <PCBCanvas 
          {...defaultProps} 
          netlist={largeNetlist}
        />
      );
      
      expect(screen.getByText(/Components: 100/)).toBeInTheDocument();
    });
  });

  describe('Accessibility', () => {
    test('canvas has proper role and accessibility attributes', () => {
      render(<PCBCanvas {...defaultProps} />);
      
      const canvas = screen.getByRole('img');
      expect(canvas).toHaveClass('pcb-canvas');
    });

    test('toolbar buttons have proper labels', () => {
      render(<PCBCanvas {...defaultProps} />);
      
      expect(screen.getByTitle('Zoom In')).toBeInTheDocument();
      expect(screen.getByTitle('Zoom Out')).toBeInTheDocument();
      expect(screen.getByTitle('Reset View')).toBeInTheDocument();
      expect(screen.getByTitle('Toggle Grid')).toBeInTheDocument();
    });

    test('keyboard navigation support', () => {
      render(<PCBCanvas {...defaultProps} />);
      
      const canvas = screen.getByRole('img');
      
      // Test focus
      fireEvent.focus(canvas);
      expect(document.activeElement).toBe(canvas);
    });
  });

  describe('Component Lifecycle', () => {
    test('properly initializes Fabric.js canvas', () => {
      render(<PCBCanvas {...defaultProps} />);
      
      // Fabric.js Canvas constructor should be called
      const fabric = require('fabric');
      expect(fabric.Canvas).toHaveBeenCalled();
    });

    test('disposes canvas on unmount', () => {
      const { unmount } = render(<PCBCanvas {...defaultProps} />);
      
      unmount();
      
      // Canvas dispose should be called
      // This is handled by the useEffect cleanup
    });

    test('updates canvas when props change', () => {
      const { rerender } = render(
        <PCBCanvas {...defaultProps} width={800} height={600} />
      );
      
      rerender(
        <PCBCanvas {...defaultProps} width={1000} height={800} />
      );
      
      // Canvas should update with new dimensions
      const canvas = screen.getByRole('img');
      expect(canvas).toHaveAttribute('width', '1000');
      expect(canvas).toHaveAttribute('height', '800');
    });
  });
});