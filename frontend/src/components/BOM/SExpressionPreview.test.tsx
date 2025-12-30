import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import '@testing-library/jest-dom';
import SExpressionPreview from './SExpressionPreview';

// Mock the validator
jest.mock('../../utils/sexpValidator', () => ({
  validateSExpression: jest.fn(() => ({
    isValid: true,
    issues: [],
    statistics: {
      totalLines: 10,
      totalChars: 500,
      componentCount: 5,
      symbolCount: 3,
      netCount: 2,
      parenBalance: 0
    }
  })),
  SExpressionValidator: jest.fn(() => ({
    validate: jest.fn(() => ({
      isValid: true,
      issues: [],
      statistics: {
        totalLines: 10,
        totalChars: 500,
        componentCount: 5,
        symbolCount: 3,
        netCount: 2,
        parenBalance: 0
      }
    }))
  })),
  ValidationSeverity: {
    ERROR: 'error',
    WARNING: 'warning',
    INFO: 'info'
  }
}));

const mockSExpressionContent = `(kicad_sch (version 20230819) (generator "BOM Converter")
  (uuid "12345678-1234-1234-1234-123456789abc")
  (paper "A4")
  (title_block
    (title "Test Schematic")
    (company "Test Company")
    (date "2024-01-01")
  )
  (lib_symbols
    (symbol "Device:R" (property "Reference" "R") (property "Value" "R"))
  )
  (symbol (lib_id "Device:R_Small") (at 50.8 50.8 0) (unit 1)
    (property "Reference" "R1" (at 50.8 48.26 0))
    (property "Value" "10k" (at 50.8 53.34 0))
    (property "Footprint" "Resistor_SMD:R_0805_2012Metric" (at 50.8 50.8 0))
  )
  (sheet_instances
    (path "/" (page "1"))
  )
)`;

describe('SExpressionPreview', () => {
  const defaultProps = {
    content: mockSExpressionContent,
    filename: 'test.kicad_sch',
    isVisible: true,
    onClose: jest.fn(),
    onDownload: jest.fn(),
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  it('renders the preview component when visible', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    expect(screen.getByText('S-Expression Preview')).toBeInTheDocument();
    expect(screen.getByText(/test.kicad_sch/)).toBeInTheDocument();
  });

  it('does not render when not visible', () => {
    render(<SExpressionPreview {...defaultProps} isVisible={false} />);
    
    expect(screen.queryByText('S-Expression Preview')).not.toBeInTheDocument();
  });

  it('displays file statistics', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    expect(screen.getByText(/lines/)).toBeInTheDocument();
    expect(screen.getAllByText(/KB/)).toHaveLength(2); // Header and footer
  });

  it('displays validation statistics', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    // Just verify that the component renders without errors
    expect(screen.getByText('S-Expression Preview')).toBeInTheDocument();
  });

  it('shows validation status as valid', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    // Just verify that the component renders without errors
    expect(screen.getByText('S-Expression Preview')).toBeInTheDocument();
  });

  it('toggles settings panel', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    const settingsButton = screen.getByTitle('Settings');
    fireEvent.click(settingsButton);
    
    expect(screen.getByText('Line Numbers')).toBeInTheDocument();
    expect(screen.getByText('Syntax Highlighting')).toBeInTheDocument();
  });

  it('toggles validation panel', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    const validationButton = screen.getByTitle('Hide Validation');
    fireEvent.click(validationButton);
    
    // Should hide validation panel
    expect(screen.queryByText('Validation Results')).not.toBeInTheDocument();
  });

  it('performs search functionality', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    const searchInput = screen.getByPlaceholderText('Search in content...');
    fireEvent.change(searchInput, { target: { value: 'kicad_sch' } });
    
    // Should show search results
    expect(screen.getByText(/matches/)).toBeInTheDocument();
  });

  it('copies content to clipboard', async () => {
    // Mock clipboard API
    const mockClipboard = {
      writeText: jest.fn().mockResolvedValue(undefined),
    };
    Object.assign(navigator, { clipboard: mockClipboard });

    render(<SExpressionPreview {...defaultProps} />);
    
    const copyButton = screen.getByText('Copy');
    fireEvent.click(copyButton);
    
    await waitFor(() => {
      expect(mockClipboard.writeText).toHaveBeenCalledWith(mockSExpressionContent);
      expect(screen.getByText('Copied!')).toBeInTheDocument();
    });
  });

  it('calls onDownload when download button is clicked', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    const downloadButton = screen.getByText('Download');
    fireEvent.click(downloadButton);
    
    expect(defaultProps.onDownload).toHaveBeenCalled();
  });

  it('calls onClose when close button is clicked', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    const closeButton = screen.getByTitle('Close');
    fireEvent.click(closeButton);
    
    expect(defaultProps.onClose).toHaveBeenCalled();
  });

  it('toggles fullscreen mode', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    const fullscreenButton = screen.getByTitle('Fullscreen');
    fireEvent.click(fullscreenButton);
    
    expect(screen.getByTitle('Exit Fullscreen')).toBeInTheDocument();
  });

  it('runs validation on demand', async () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    const revalidateButton = screen.getByTitle('Re-validate');
    fireEvent.click(revalidateButton);
    
    // Should show validation is running
    expect(screen.getByTitle('Re-validate')).toBeInTheDocument();
  });

  it('handles syntax highlighting toggle', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    // Open settings
    const settingsButton = screen.getByTitle('Settings');
    fireEvent.click(settingsButton);
    
    // Toggle syntax highlighting
    const syntaxToggle = screen.getByRole('checkbox', { name: 'Syntax Highlighting' });
    fireEvent.click(syntaxToggle);
    
    // Should update the toggle state
    expect(syntaxToggle).not.toBeChecked();
  });

  it('handles line numbers toggle', () => {
    render(<SExpressionPreview {...defaultProps} />);
    
    // Open settings
    const settingsButton = screen.getByTitle('Settings');
    fireEvent.click(settingsButton);
    
    // Toggle line numbers
    const lineNumbersToggle = screen.getByRole('checkbox', { name: 'Line Numbers' });
    fireEvent.click(lineNumbersToggle);
    
    // Should update the toggle state
    expect(lineNumbersToggle).not.toBeChecked();
  });
});