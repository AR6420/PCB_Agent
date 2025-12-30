import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import CanvasTools, { ToolMode } from '../CanvasTools';
import { sampleNetlist } from '../../../data/sampleNetlist';

describe('CanvasTools Component', () => {
  const mockOnToolChange = jest.fn();
  const mockOnToggleMeasurement = jest.fn();
  const mockOnHighlightNet = jest.fn();
  const mockOnUnhighlightNet = jest.fn();
  const mockOnClearHighlights = jest.fn();
  const mockOnRemoveMeasurement = jest.fn();
  const mockOnClearMeasurements = jest.fn();
  const mockOnSearchComponent = jest.fn();
  const mockOnFocusComponent = jest.fn();

  const mockMeasurements = [
    {
      id: 'measure1',
      start: { x: 0, y: 0 },
      end: { x: 100, y: 100 },
      distance: 141.42,
      label: '141.4mm'
    },
    {
      id: 'measure2',
      start: { x: 50, y: 50 },
      end: { x: 150, y: 50 },
      distance: 100,
      label: '100.0mm'
    }
  ];

  const defaultProps = {
    currentTool: 'select' as ToolMode,
    onToolChange: mockOnToolChange,
    measurementMode: false,
    onToggleMeasurement: mockOnToggleMeasurement,
    highlightedNets: ['net1', 'net2'],
    onHighlightNet: mockOnHighlightNet,
    onUnhighlightNet: mockOnUnhighlightNet,
    onClearHighlights: mockOnClearHighlights,
    measurements: mockMeasurements,
    onRemoveMeasurement: mockOnRemoveMeasurement,
    onClearMeasurements: mockOnClearMeasurements,
    selectedComponent: sampleNetlist.components[0],
    selectedNet: sampleNetlist.nets[0],
    onSearchComponent: mockOnSearchComponent,
    onFocusComponent: mockOnFocusComponent
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('Component Rendering', () => {
    test('renders all tool buttons', () => {
      render(<CanvasTools {...defaultProps} />);
      
      expect(screen.getByText('Select')).toBeInTheDocument();
      expect(screen.getByText('Pan')).toBeInTheDocument();
      expect(screen.getByText('Measure')).toBeInTheDocument();
      expect(screen.getByText('Inspect')).toBeInTheDocument();
      expect(screen.getByText('Highlight')).toBeInTheDocument();
    });

    test('shows keyboard shortcuts on tool buttons', () => {
      render(<CanvasTools {...defaultProps} />);
      
      expect(screen.getByText('V')).toBeInTheDocument(); // Select shortcut
      expect(screen.getByText('H')).toBeInTheDocument(); // Pan shortcut
      expect(screen.getByText('M')).toBeInTheDocument(); // Measure shortcut
      expect(screen.getByText('I')).toBeInTheDocument(); // Inspect shortcut
      expect(screen.getByText('L')).toBeInTheDocument(); // Highlight shortcut
    });

    test('highlights currently selected tool', () => {
      render(<CanvasTools {...defaultProps} currentTool="measure" />);
      
      const measureButton = screen.getByText('Measure').closest('button');
      expect(measureButton).toHaveClass('active');
    });

    test('shows tool status in footer', () => {
      render(<CanvasTools {...defaultProps} currentTool="pan" />);
      
      expect(screen.getByText('Mode: Pan')).toBeInTheDocument();
    });
  });

  describe('Tool Selection', () => {
    test('calls onToolChange when tool button is clicked', () => {
      render(<CanvasTools {...defaultProps} />);
      
      const panButton = screen.getByText('Pan').closest('button');
      fireEvent.click(panButton!);
      
      expect(mockOnToolChange).toHaveBeenCalledWith('pan');
    });

    test('activates measurement mode when measure tool is selected', () => {
      render(<CanvasTools {...defaultProps} />);
      
      const measureButton = screen.getByText('Measure').closest('button');
      fireEvent.click(measureButton!);
      
      expect(mockOnToolChange).toHaveBeenCalledWith('measure');
      expect(mockOnToggleMeasurement).toHaveBeenCalled();
    });
  });

  describe('Keyboard Shortcuts', () => {
    test('responds to V key for select tool', () => {
      render(<CanvasTools {...defaultProps} />);
      
      fireEvent.keyDown(document, { key: 'v' });
      
      expect(mockOnToolChange).toHaveBeenCalledWith('select');
    });

    test('responds to H key for pan tool', () => {
      render(<CanvasTools {...defaultProps} />);
      
      fireEvent.keyDown(document, { key: 'h' });
      
      expect(mockOnToolChange).toHaveBeenCalledWith('pan');
    });

    test('responds to M key for measure tool', () => {
      render(<CanvasTools {...defaultProps} />);
      
      fireEvent.keyDown(document, { key: 'm' });
      
      expect(mockOnToolChange).toHaveBeenCalledWith('measure');
      expect(mockOnToggleMeasurement).toHaveBeenCalled();
    });

    test('responds to Escape key to reset to select tool', () => {
      render(<CanvasTools {...defaultProps} currentTool="measure" />);
      
      fireEvent.keyDown(document, { key: 'Escape' });
      
      expect(mockOnToolChange).toHaveBeenCalledWith('select');
    });

    test('ignores shortcuts when Ctrl is pressed', () => {
      render(<CanvasTools {...defaultProps} />);
      
      fireEvent.keyDown(document, { key: 'v', ctrlKey: true });
      
      expect(mockOnToolChange).not.toHaveBeenCalled();
    });
  });

  describe('Component Search Panel', () => {
    test('toggles search panel when section header is clicked', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const searchHeader = screen.getByText('Component Search').closest('button');
      fireEvent.click(searchHeader!);
      
      await waitFor(() => {
        expect(screen.getByPlaceholderText(/Search components/)).toBeInTheDocument();
      });
    });

    test('calls onSearchComponent when search form is submitted', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const searchHeader = screen.getByText('Component Search').closest('button');
      fireEvent.click(searchHeader!);
      
      await waitFor(() => {
        const searchInput = screen.getByPlaceholderText(/Search components/);
        const searchForm = searchInput.closest('form');
        
        fireEvent.change(searchInput, { target: { value: 'R1' } });
        fireEvent.submit(searchForm!);
      });
      
      expect(mockOnSearchComponent).toHaveBeenCalledWith('R1');
    });

    test('displays selected component information', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const searchHeader = screen.getByText('Component Search').closest('button');
      fireEvent.click(searchHeader!);
      
      await waitFor(() => {
        expect(screen.getByText(/Selected: R1/)).toBeInTheDocument();
        expect(screen.getByText(/Type: resistor/)).toBeInTheDocument();
        expect(screen.getByText(/Value: 10kΩ/)).toBeInTheDocument();
      });
    });

    test('shows focus button for selected component', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const searchHeader = screen.getByText('Component Search').closest('button');
      fireEvent.click(searchHeader!);
      
      await waitFor(() => {
        const focusButton = screen.getByText('Focus');
        fireEvent.click(focusButton);
      });
      
      expect(mockOnFocusComponent).toHaveBeenCalledWith(sampleNetlist.components[0].component_id);
    });
  });

  describe('Measurements Panel', () => {
    test('displays measurement count in header', () => {
      render(<CanvasTools {...defaultProps} />);
      
      expect(screen.getByText('Measurements (2)')).toBeInTheDocument();
    });

    test('toggles measurement panel when section header is clicked', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const measureHeader = screen.getByText(/Measurements/).closest('button');
      fireEvent.click(measureHeader!);
      
      await waitFor(() => {
        expect(screen.getByText('Clear All')).toBeInTheDocument();
      });
    });

    test('displays all measurements in list', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const measureHeader = screen.getByText(/Measurements/).closest('button');
      fireEvent.click(measureHeader!);
      
      await waitFor(() => {
        expect(screen.getByText('141.4mm')).toBeInTheDocument();
        expect(screen.getByText('100.0mm')).toBeInTheDocument();
        expect(screen.getByText('#1')).toBeInTheDocument();
        expect(screen.getByText('#2')).toBeInTheDocument();
      });
    });

    test('shows measurement coordinates', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const measureHeader = screen.getByText(/Measurements/).closest('button');
      fireEvent.click(measureHeader!);
      
      await waitFor(() => {
        expect(screen.getByText('(0.0, 0.0)')).toBeInTheDocument();
        expect(screen.getByText('(100.0, 100.0)')).toBeInTheDocument();
      });
    });

    test('calls onRemoveMeasurement when remove button is clicked', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const measureHeader = screen.getByText(/Measurements/).closest('button');
      fireEvent.click(measureHeader!);
      
      await waitFor(() => {
        const removeButtons = screen.getAllByTitle('Remove measurement');
        fireEvent.click(removeButtons[0]);
      });
      
      expect(mockOnRemoveMeasurement).toHaveBeenCalledWith('measure1');
    });

    test('calls onClearMeasurements when clear all is clicked', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const measureHeader = screen.getByText(/Measurements/).closest('button');
      fireEvent.click(measureHeader!);
      
      await waitFor(() => {
        const clearButton = screen.getByText('Clear All');
        fireEvent.click(clearButton);
      });
      
      expect(mockOnClearMeasurements).toHaveBeenCalled();
    });

    test('toggles measurement mode button', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const measureHeader = screen.getByText(/Measurements/).closest('button');
      fireEvent.click(measureHeader!);
      
      await waitFor(() => {
        const modeButton = screen.getByText('Enter Measure Mode');
        fireEvent.click(modeButton);
      });
      
      expect(mockOnToggleMeasurement).toHaveBeenCalled();
    });

    test('shows instructions when in measurement mode', async () => {
      render(<CanvasTools {...defaultProps} measurementMode={true} />);
      
      const measureHeader = screen.getByText(/Measurements/).closest('button');
      fireEvent.click(measureHeader!);
      
      await waitFor(() => {
        expect(screen.getByText('Click two points to measure distance')).toBeInTheDocument();
      });
    });

    test('shows empty state when no measurements', async () => {
      render(<CanvasTools {...defaultProps} measurements={[]} />);
      
      const measureHeader = screen.getByText(/Measurements \(0\)/).closest('button');
      fireEvent.click(measureHeader!);
      
      await waitFor(() => {
        expect(screen.getByText('No measurements yet')).toBeInTheDocument();
      });
    });
  });

  describe('Highlights Panel', () => {
    test('displays highlight count in header', () => {
      render(<CanvasTools {...defaultProps} />);
      
      expect(screen.getByText('Highlights (2)')).toBeInTheDocument();
    });

    test('toggles highlights panel when section header is clicked', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const highlightHeader = screen.getByText(/Highlights/).closest('button');
      fireEvent.click(highlightHeader!);
      
      await waitFor(() => {
        expect(screen.getByText('Clear All Highlights')).toBeInTheDocument();
      });
    });

    test('displays selected net information', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const highlightHeader = screen.getByText(/Highlights/).closest('button');
      fireEvent.click(highlightHeader!);
      
      await waitFor(() => {
        expect(screen.getByText(/Selected: VCC/)).toBeInTheDocument();
        expect(screen.getByText(/Class: power/)).toBeInTheDocument();
        expect(screen.getByText(/Width: 0.2mm/)).toBeInTheDocument();
      });
    });

    test('calls onHighlightNet when highlight button is clicked', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const highlightHeader = screen.getByText(/Highlights/).closest('button');
      fireEvent.click(highlightHeader!);
      
      await waitFor(() => {
        const highlightButton = screen.getByText('Highlight Net');
        fireEvent.click(highlightButton);
      });
      
      expect(mockOnHighlightNet).toHaveBeenCalledWith(sampleNetlist.nets[0].net_id);
    });

    test('displays highlighted nets with colors', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const highlightHeader = screen.getByText(/Highlights/).closest('button');
      fireEvent.click(highlightHeader!);
      
      await waitFor(() => {
        const colorIndicators = screen.getAllByClassName('highlight-color');
        expect(colorIndicators).toHaveLength(2);
      });
    });

    test('calls onUnhighlightNet when remove button is clicked', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const highlightHeader = screen.getByText(/Highlights/).closest('button');
      fireEvent.click(highlightHeader!);
      
      await waitFor(() => {
        const removeButtons = screen.getAllByTitle('Remove highlight');
        fireEvent.click(removeButtons[0]);
      });
      
      expect(mockOnUnhighlightNet).toHaveBeenCalledWith('net1');
    });

    test('calls onClearHighlights when clear all is clicked', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const highlightHeader = screen.getByText(/Highlights/).closest('button');
      fireEvent.click(highlightHeader!);
      
      await waitFor(() => {
        const clearButton = screen.getByText('Clear All Highlights');
        fireEvent.click(clearButton);
      });
      
      expect(mockOnClearHighlights).toHaveBeenCalled();
    });

    test('shows empty state when no highlights', async () => {
      render(<CanvasTools {...defaultProps} highlightedNets={[]} />);
      
      const highlightHeader = screen.getByText(/Highlights \(0\)/).closest('button');
      fireEvent.click(highlightHeader!);
      
      await waitFor(() => {
        expect(screen.getByText('No highlighted nets')).toBeInTheDocument();
      });
    });
  });

  describe('Visibility Toggles', () => {
    test('toggles measurement visibility', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const measureHeader = screen.getByText(/Measurements/).closest('button');
      const visibilityToggle = measureHeader?.querySelector('.visibility-toggle');
      
      expect(visibilityToggle).toBeInTheDocument();
      expect(visibilityToggle).toHaveAttribute('title', 'Hide measurements');
    });

    test('toggles highlight visibility', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const highlightHeader = screen.getByText(/Highlights/).closest('button');
      const visibilityToggle = highlightHeader?.querySelector('.visibility-toggle');
      
      expect(visibilityToggle).toBeInTheDocument();
      expect(visibilityToggle).toHaveAttribute('title', 'Hide highlights');
    });
  });

  describe('Tool Status Indicators', () => {
    test('shows measurement mode indicator when active', () => {
      render(<CanvasTools {...defaultProps} measurementMode={true} />);
      
      expect(screen.getByText('Measurement Mode')).toBeInTheDocument();
    });

    test('shows highlight mode indicator when active', () => {
      render(<CanvasTools {...defaultProps} currentTool="highlight" />);
      
      expect(screen.getByText('Highlight Mode')).toBeInTheDocument();
    });

    test('shows current tool mode', () => {
      render(<CanvasTools {...defaultProps} currentTool="inspect" />);
      
      expect(screen.getByText('Mode: Inspect')).toBeInTheDocument();
    });
  });

  describe('Error Handling', () => {
    test('handles missing selectedComponent gracefully', async () => {
      render(<CanvasTools {...defaultProps} selectedComponent={null} />);
      
      const searchHeader = screen.getByText('Component Search').closest('button');
      fireEvent.click(searchHeader!);
      
      await waitFor(() => {
        expect(screen.queryByText(/Selected:/)).not.toBeInTheDocument();
      });
    });

    test('handles missing selectedNet gracefully', async () => {
      render(<CanvasTools {...defaultProps} selectedNet={null} />);
      
      const highlightHeader = screen.getByText(/Highlights/).closest('button');
      fireEvent.click(highlightHeader!);
      
      await waitFor(() => {
        expect(screen.queryByText(/Selected:/)).not.toBeInTheDocument();
      });
    });

    test('handles empty search query', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const searchHeader = screen.getByText('Component Search').closest('button');
      fireEvent.click(searchHeader!);
      
      await waitFor(() => {
        const searchInput = screen.getByPlaceholderText(/Search components/);
        const searchForm = searchInput.closest('form');
        
        fireEvent.change(searchInput, { target: { value: '   ' } });
        fireEvent.submit(searchForm!);
      });
      
      expect(mockOnSearchComponent).not.toHaveBeenCalled();
    });
  });

  describe('Accessibility', () => {
    test('tool buttons have proper accessibility attributes', () => {
      render(<CanvasTools {...defaultProps} />);
      
      const selectButton = screen.getByText('Select').closest('button');
      expect(selectButton).toHaveAttribute('title');
    });

    test('panels can be navigated with keyboard', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const searchHeader = screen.getByText('Component Search').closest('button');
      
      // Focus and activate with keyboard
      searchHeader?.focus();
      fireEvent.keyDown(searchHeader!, { key: 'Enter' });
      
      await waitFor(() => {
        expect(screen.getByPlaceholderText(/Search components/)).toBeInTheDocument();
      });
    });

    test('remove buttons have descriptive titles', async () => {
      render(<CanvasTools {...defaultProps} />);
      
      const measureHeader = screen.getByText(/Measurements/).closest('button');
      fireEvent.click(measureHeader!);
      
      await waitFor(() => {
        expect(screen.getByTitle('Remove measurement')).toBeInTheDocument();
      });
    });
  });
});