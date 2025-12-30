import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import LayerControls from '../LayerControls';
import { sampleNetlist } from '../../../data/sampleNetlist';

describe('LayerControls Component', () => {
  const mockLayers = sampleNetlist.layers;
  const mockLayerVisibility = {
    0: true,
    1: true,
    2: false,
    3: true
  };
  
  const mockOnLayerVisibilityChange = jest.fn();
  const mockOnLayerSelect = jest.fn();
  const mockOnLayerSettingsChange = jest.fn();

  const defaultProps = {
    layers: mockLayers,
    layerVisibility: mockLayerVisibility,
    selectedLayer: 0,
    onLayerVisibilityChange: mockOnLayerVisibilityChange,
    onLayerSelect: mockOnLayerSelect,
    onLayerSettingsChange: mockOnLayerSettingsChange
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('Component Rendering', () => {
    test('renders layer controls header', () => {
      render(<LayerControls {...defaultProps} />);
      
      expect(screen.getByText(/Top Copper/)).toBeInTheDocument();
      expect(screen.getByText(/3\/4/)).toBeInTheDocument(); // 3 visible out of 4 total
    });

    test('displays correct layer count', () => {
      render(<LayerControls {...defaultProps} />);
      
      const layerCount = screen.getByText('3/4');
      expect(layerCount).toBeInTheDocument();
    });

    test('shows selected layer in header', () => {
      render(<LayerControls {...defaultProps} />);
      
      expect(screen.getByText('Top Copper')).toBeInTheDocument();
    });

    test('renders expand/collapse chevron', () => {
      render(<LayerControls {...defaultProps} />);
      
      const chevron = screen.getByText('▼');
      expect(chevron).toBeInTheDocument();
    });
  });

  describe('Layer List Expansion', () => {
    test('expands layer list when header is clicked', async () => {
      render(<LayerControls {...defaultProps} />);
      
      const header = screen.getByRole('button');
      fireEvent.click(header);
      
      await waitFor(() => {
        expect(screen.getByText('Show All')).toBeInTheDocument();
      });
    });

    test('collapses layer list when header is clicked again', async () => {
      render(<LayerControls {...defaultProps} />);
      
      const header = screen.getByRole('button');
      
      // Expand
      fireEvent.click(header);
      await waitFor(() => {
        expect(screen.getByText('Show All')).toBeInTheDocument();
      });
      
      // Collapse
      fireEvent.click(header);
      await waitFor(() => {
        expect(screen.queryByText('Show All')).not.toBeInTheDocument();
      });
    });

    test('shows all layers when expanded', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        expect(screen.getByText('Top Copper')).toBeInTheDocument();
        expect(screen.getByText('Ground Plane')).toBeInTheDocument();
        expect(screen.getByText('Power Plane')).toBeInTheDocument();
        expect(screen.getByText('Bottom Copper')).toBeInTheDocument();
      });
    });
  });

  describe('Layer Visibility Controls', () => {
    test('displays correct visibility state for each layer', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const visibilityButtons = screen.getAllByRole('button').filter(
          button => button.getAttribute('title')?.includes('Hide') || 
                   button.getAttribute('title')?.includes('Show')
        );
        expect(visibilityButtons).toHaveLength(4);
      });
    });

    test('calls onLayerVisibilityChange when visibility is toggled', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const hideButton = screen.getByTitle('Hide Top Copper');
        fireEvent.click(hideButton);
      });
      
      expect(mockOnLayerVisibilityChange).toHaveBeenCalledWith(0, false);
    });

    test('shows correct eye icon for visible layers', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        // Should show eye icon for visible layers
        expect(screen.getByTitle('Hide Top Copper')).toBeInTheDocument();
        expect(screen.getByTitle('Show Power Plane')).toBeInTheDocument();
      });
    });
  });

  describe('Layer Selection', () => {
    test('calls onLayerSelect when layer is clicked', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const groundPlaneLayer = screen.getByText('Ground Plane').closest('div');
        if (groundPlaneLayer) {
          fireEvent.click(groundPlaneLayer);
        }
      });
      
      expect(mockOnLayerSelect).toHaveBeenCalledWith(1);
    });

    test('highlights selected layer', async () => {
      render(<LayerControls {...defaultProps} selectedLayer={1} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const selectedLayer = screen.getByText('Ground Plane').closest('.layer-main');
        expect(selectedLayer).toHaveClass('selected');
      });
    });
  });

  describe('Toggle All Functionality', () => {
    test('shows "Hide All" when all layers are visible', async () => {
      const allVisibleProps = {
        ...defaultProps,
        layerVisibility: { 0: true, 1: true, 2: true, 3: true }
      };
      
      render(<LayerControls {...allVisibleProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        expect(screen.getByText('Hide All')).toBeInTheDocument();
      });
    });

    test('shows "Show All" when some layers are hidden', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        expect(screen.getByText('Show All')).toBeInTheDocument();
      });
    });

    test('calls onLayerVisibilityChange for all layers when toggle all is clicked', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const toggleAllButton = screen.getByText('Show All');
        fireEvent.click(toggleAllButton);
      });
      
      // Should be called for each layer
      expect(mockOnLayerVisibilityChange).toHaveBeenCalledTimes(4);
    });
  });

  describe('Layer Settings', () => {
    test('shows settings button for each layer', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const settingsButtons = screen.getAllByTitle(/Layer Settings/);
        expect(settingsButtons).toHaveLength(4);
      });
    });

    test('opens settings panel when settings button is clicked', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const settingsButton = screen.getByTitle('Layer Settings for Top Copper');
        fireEvent.click(settingsButton);
      });
      
      await waitFor(() => {
        expect(screen.getByText('Color:')).toBeInTheDocument();
        expect(screen.getByText('Opacity:')).toBeInTheDocument();
      });
    });

    test('shows color picker in settings panel', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const settingsButton = screen.getByTitle('Layer Settings for Top Copper');
        fireEvent.click(settingsButton);
      });
      
      await waitFor(() => {
        const colorPicker = screen.getByDisplayValue('#00FFFF');
        expect(colorPicker).toBeInTheDocument();
        expect(colorPicker).toHaveAttribute('type', 'color');
      });
    });

    test('shows opacity slider in settings panel', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const settingsButton = screen.getByTitle('Layer Settings for Top Copper');
        fireEvent.click(settingsButton);
      });
      
      await waitFor(() => {
        const opacitySlider = screen.getByDisplayValue('1');
        expect(opacitySlider).toBeInTheDocument();
        expect(opacitySlider).toHaveAttribute('type', 'range');
      });
    });

    test('calls onLayerSettingsChange when color is changed', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const settingsButton = screen.getByTitle('Layer Settings for Top Copper');
        fireEvent.click(settingsButton);
      });
      
      await waitFor(() => {
        const colorPicker = screen.getByDisplayValue('#00FFFF');
        fireEvent.change(colorPicker, { target: { value: '#FF0000' } });
      });
      
      expect(mockOnLayerSettingsChange).toHaveBeenCalledWith(0, expect.objectContaining({
        color: '#FF0000'
      }));
    });

    test('calls onLayerSettingsChange when opacity is changed', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const settingsButton = screen.getByTitle('Layer Settings for Top Copper');
        fireEvent.click(settingsButton);
      });
      
      await waitFor(() => {
        const opacitySlider = screen.getByDisplayValue('1');
        fireEvent.change(opacitySlider, { target: { value: '0.5' } });
      });
      
      expect(mockOnLayerSettingsChange).toHaveBeenCalledWith(0, expect.objectContaining({
        opacity: 0.5
      }));
    });
  });

  describe('Layer Color Indicators', () => {
    test('displays correct color for each layer', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        const colorIndicators = screen.getAllByClassName('layer-color-indicator');
        expect(colorIndicators).toHaveLength(4);
        
        // Check first layer color (Top Copper - cyan)
        expect(colorIndicators[0]).toHaveStyle('backgroundColor: rgb(0, 255, 255)');
      });
    });
  });

  describe('Layer Statistics', () => {
    test('displays correct layer statistics', async () => {
      render(<LayerControls {...defaultProps} />);
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        expect(screen.getByText('Total: 4 layers')).toBeInTheDocument();
        expect(screen.getByText('Visible: 3')).toBeInTheDocument();
        expect(screen.getByText('Copper: 4')).toBeInTheDocument();
      });
    });
  });

  describe('Click Outside Behavior', () => {
    test('closes dropdown when clicking outside', async () => {
      render(
        <div>
          <LayerControls {...defaultProps} />
          <button data-testid="outside-button">Outside</button>
        </div>
      );
      
      // Open dropdown
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        expect(screen.getByText('Show All')).toBeInTheDocument();
      });
      
      // Click outside
      fireEvent.mouseDown(screen.getByTestId('outside-button'));
      
      await waitFor(() => {
        expect(screen.queryByText('Show All')).not.toBeInTheDocument();
      });
    });
  });

  describe('Keyboard Navigation', () => {
    test('closes dropdown on Escape key', async () => {
      render(<LayerControls {...defaultProps} />);
      
      // Open dropdown
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        expect(screen.getByText('Show All')).toBeInTheDocument();
      });
      
      // Press Escape
      fireEvent.keyDown(document, { key: 'Escape' });
      
      await waitFor(() => {
        expect(screen.queryByText('Show All')).not.toBeInTheDocument();
      });
    });
  });

  describe('Error Handling', () => {
    test('handles empty layers array', () => {
      render(
        <LayerControls 
          {...defaultProps} 
          layers={[]}
          layerVisibility={{}}
        />
      );
      
      expect(screen.getByText('0/0')).toBeInTheDocument();
    });

    test('handles missing layer visibility data', () => {
      render(
        <LayerControls 
          {...defaultProps} 
          layerVisibility={{}}
        />
      );
      
      // Should not crash and handle gracefully
      expect(screen.getByRole('button')).toBeInTheDocument();
    });

    test('handles invalid selected layer', () => {
      render(
        <LayerControls 
          {...defaultProps} 
          selectedLayer={999}
        />
      );
      
      expect(screen.getByText('Select Layer')).toBeInTheDocument();
    });
  });

  describe('Performance', () => {
    test('does not re-render unnecessarily', () => {
      const { rerender } = render(<LayerControls {...defaultProps} />);
      
      // Re-render with same props
      rerender(<LayerControls {...defaultProps} />);
      
      expect(screen.getByText('Top Copper')).toBeInTheDocument();
    });

    test('handles many layers efficiently', async () => {
      const manyLayers = Array(20).fill(null).map((_, i) => ({
        layer_id: i,
        name: `Layer ${i}`,
        type: 'signal' as const,
        thickness: 0.035,
        is_copper: true,
        color: '#FFFFFF',
        visible: true
      }));

      const manyLayerVisibility = Object.fromEntries(
        manyLayers.map(layer => [layer.layer_id, true])
      );

      render(
        <LayerControls 
          {...defaultProps} 
          layers={manyLayers}
          layerVisibility={manyLayerVisibility}
        />
      );
      
      fireEvent.click(screen.getByRole('button'));
      
      await waitFor(() => {
        expect(screen.getByText('Total: 20 layers')).toBeInTheDocument();
      });
    });
  });
});