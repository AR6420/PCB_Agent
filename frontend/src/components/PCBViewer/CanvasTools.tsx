import React, { useState, useEffect, useCallback } from 'react';
import {
  MousePointer,
  Move,
  RotateCw,
  Trash2,
  Ruler,
  Pencil,
  Copy,
  Scissors,
  Undo,
  Redo,
  Square,
  Circle,
  Minus,
  Grid3X3,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  Hand,
  Crosshair,
  Edit,
  Lock,
  Unlock,
  Eye,
  EyeOff,
  X,
  Info,
  Settings,
  Search,
  Target,
  Zap
} from 'lucide-react';
import { Component, Net } from '../../types/netlist';
import './CanvasTools.css';

export type ToolMode = 'select' | 'move' | 'rotate' | 'delete' | 'measure' | 'trace' | 'copy' | 'cut' | 'rectangle' | 'circle' | 'line' | 'pan' | 'zoom' | 'edit' | 'inspect' | 'highlight';

export interface CanvasToolsProps {
  currentTool: ToolMode;
  onToolChange: (tool: ToolMode) => void;
  onUndo: () => void;
  onRedo: () => void;
  onCopy: () => void;
  onCut: () => void;
  onPaste: () => void;
  onDelete: () => void;
  onSelectAll: () => void;
  onClearSelection: () => void;
  onZoomIn: () => void;
  onZoomOut: () => void;
  onZoomFit: () => void;
  onResetView: () => void;
  onToggleGrid: () => void;
  onToggleLock: () => void;
  onToggleVisibility: () => void;
  measurementMode: boolean;
  onToggleMeasurement: () => void;
  highlightedNets: string[];
  onHighlightNet: (netId: string) => void;
  onUnhighlightNet: (netId: string) => void;
  onClearHighlights: () => void;
  measurements: Array<{
    id: string;
    start: { x: number; y: number };
    end: { x: number; y: number };
    distance: number;
    label: string;
  }>;
  onRemoveMeasurement: (id: string) => void;
  onClearMeasurements: () => void;
  selectedComponent?: Component | null;
  selectedNet?: Net | null;
  onSearchComponent?: (query: string) => void;
  onFocusComponent?: (componentId: string) => void;
  canUndo?: boolean;
  canRedo?: boolean;
  hasSelection?: boolean;
  clipboardData?: any;
  showGrid?: boolean;
  isLocked?: boolean;
  isVisible?: boolean;
  className?: string;
}

const CanvasTools: React.FC<CanvasToolsProps> = ({
  currentTool,
  onToolChange,
  onUndo,
  onRedo,
  onCopy,
  onCut,
  onPaste,
  onDelete,
  onSelectAll,
  onClearSelection,
  onZoomIn,
  onZoomOut,
  onZoomFit,
  onResetView,
  onToggleGrid,
  onToggleLock,
  onToggleVisibility,
  measurementMode,
  onToggleMeasurement,
  highlightedNets,
  onHighlightNet,
  onUnhighlightNet,
  onClearHighlights,
  measurements,
  onRemoveMeasurement,
  onClearMeasurements,
  selectedComponent,
  selectedNet,
  onSearchComponent,
  onFocusComponent,
  canUndo = false,
  canRedo = false,
  hasSelection = false,
  clipboardData = null,
  showGrid = true,
  isLocked = false,
  isVisible = true,
  className = ''
}) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [showMeasurements, setShowMeasurements] = useState(true);
  const [showHighlights, setShowHighlights] = useState(true);
  const [expandedPanel, setExpandedPanel] = useState<string | null>(null);

  // Tool configurations by category
  const toolCategories = {
    selection: [
      {
        id: 'select' as ToolMode,
        name: 'Select',
        icon: MousePointer,
        description: 'Select and move components',
        shortcut: 'S'
      },
      {
        id: 'move' as ToolMode,
        name: 'Move',
        icon: Move,
        description: 'Move selected components',
        shortcut: 'M'
      },
      {
        id: 'rotate' as ToolMode,
        name: 'Rotate',
        icon: RotateCw,
        description: 'Rotate selected components',
        shortcut: 'R'
      }
    ],
    editing: [
      {
        id: 'copy' as ToolMode,
        name: 'Copy',
        icon: Copy,
        description: 'Copy selected components',
        shortcut: 'Ctrl+C'
      },
      {
        id: 'cut' as ToolMode,
        name: 'Cut',
        icon: Scissors,
        description: 'Cut selected components',
        shortcut: 'Ctrl+X'
      },
      {
        id: 'delete' as ToolMode,
        name: 'Delete',
        icon: Trash2,
        description: 'Delete selected components',
        shortcut: 'Del'
      },
      {
        id: 'edit' as ToolMode,
        name: 'Edit',
        icon: Edit,
        description: 'Edit component properties',
        shortcut: 'E'
      }
    ],
    drawing: [
      {
        id: 'trace' as ToolMode,
        name: 'Trace',
        icon: Pencil,
        description: 'Draw traces between pins',
        shortcut: 'T'
      },
      {
        id: 'line' as ToolMode,
        name: 'Line',
        icon: Minus,
        description: 'Draw straight lines',
        shortcut: 'L'
      },
      {
        id: 'rectangle' as ToolMode,
        name: 'Rectangle',
        icon: Square,
        description: 'Draw rectangles',
        shortcut: 'Shift+R'
      },
      {
        id: 'circle' as ToolMode,
        name: 'Circle',
        icon: Circle,
        description: 'Draw circles',
        shortcut: 'Shift+C'
      }
    ],
    view: [
      {
        id: 'pan' as ToolMode,
        name: 'Pan',
        icon: Hand,
        description: 'Pan around the canvas',
        shortcut: 'Space'
      },
      {
        id: 'zoom' as ToolMode,
        name: 'Zoom',
        icon: ZoomIn,
        description: 'Zoom in/out on canvas',
        shortcut: 'Z'
      },
      {
        id: 'inspect' as ToolMode,
        name: 'Inspect',
        icon: Search,
        description: 'Inspect component and net details',
        shortcut: 'I'
      }
    ],
    utility: [
      {
        id: 'measure' as ToolMode,
        name: 'Measure',
        icon: Ruler,
        description: 'Measure distances between points',
        shortcut: 'Shift+M'
      },
      {
        id: 'highlight' as ToolMode,
        name: 'Highlight',
        icon: Zap,
        description: 'Highlight nets and traces',
        shortcut: 'Shift+L'
      }
    ]
  };

  // Keyboard shortcuts
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      // Don't handle shortcuts when typing in inputs
      if (event.target instanceof HTMLInputElement || event.target instanceof HTMLTextAreaElement) {
        return;
      }

      const key = event.key;
      const ctrl = event.ctrlKey || event.metaKey;
      const shift = event.shiftKey;
      const alt = event.altKey;

      // Prevent default for handled shortcuts
      const preventDefault = () => {
        event.preventDefault();
        event.stopPropagation();
      };

      // Tool shortcuts
      switch (key.toLowerCase()) {
        case 's':
        case 'escape':
          preventDefault();
          onToolChange('select');
          setExpandedPanel(null);
          break;
        case 'm':
          if (!shift && !ctrl && !alt) {
            preventDefault();
            onToolChange('move');
          } else if (shift) {
            preventDefault();
            onToolChange('measure');
            onToggleMeasurement();
          }
          break;
        case 'r':
          if (!shift && !ctrl && !alt) {
            preventDefault();
            onToolChange('rotate');
          } else if (shift) {
            preventDefault();
            onToolChange('rectangle');
          }
          break;
        case 't':
          preventDefault();
          onToolChange('trace');
          break;
        case 'l':
          if (!shift) {
            preventDefault();
            onToolChange('line');
          } else {
            preventDefault();
            onToolChange('highlight');
          }
          break;
        case 'c':
          if (ctrl) {
            preventDefault();
            onCopy();
          } else if (shift) {
            preventDefault();
            onToolChange('circle');
          }
          break;
        case 'x':
          if (ctrl) {
            preventDefault();
            onCut();
          }
          break;
        case 'v':
          if (ctrl) {
            preventDefault();
            onPaste();
          }
          break;
        case 'z':
          if (ctrl && shift) {
            preventDefault();
            onRedo();
          } else if (ctrl) {
            preventDefault();
            onUndo();
          } else if (!ctrl && !shift && !alt) {
            preventDefault();
            onToolChange('zoom');
          }
          break;
        case 'y':
          if (ctrl) {
            preventDefault();
            onRedo();
          }
          break;
        case 'a':
          if (ctrl) {
            preventDefault();
            onSelectAll();
          }
          break;
        case 'd':
          if (ctrl) {
            preventDefault();
            onClearSelection();
          }
          break;
        case 'delete':
        case 'backspace':
          if (hasSelection) {
            preventDefault();
            onDelete();
          }
          break;
        case 'e':
          preventDefault();
          onToolChange('edit');
          break;
        case ' ':
          preventDefault();
          onToolChange('pan');
          break;
        case 'i':
          preventDefault();
          onToolChange('inspect');
          break;
        case '+':
        case '=':
          preventDefault();
          onZoomIn();
          break;
        case '-':
          preventDefault();
          onZoomOut();
          break;
        case '0':
          if (ctrl) {
            preventDefault();
            onZoomFit();
          }
          break;
        case 'home':
          preventDefault();
          onResetView();
          break;
        case 'g':
          preventDefault();
          onToggleGrid();
          break;
        default:
          break;
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [
    onToolChange, onUndo, onRedo, onCopy, onCut, onPaste, onDelete,
    onSelectAll, onClearSelection, onZoomIn, onZoomOut, onZoomFit,
    onResetView, onToggleGrid, onToggleMeasurement, hasSelection
  ]);

  const handleToolSelect = useCallback((toolId: ToolMode) => {
    if (toolId === 'copy') {
      onCopy();
    } else if (toolId === 'cut') {
      onCut();
    } else if (toolId === 'delete') {
      onDelete();
    } else {
      onToolChange(toolId);
      if (toolId === 'measure') {
        onToggleMeasurement();
      }
    }
  }, [onToolChange, onCopy, onCut, onDelete, onToggleMeasurement]);

  // Get all tools in a flat array
  const allTools = Object.values(toolCategories).flat();

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (onSearchComponent && searchQuery.trim()) {
      onSearchComponent(searchQuery.trim());
    }
  };

  const togglePanel = (panelId: string) => {
    setExpandedPanel(expandedPanel === panelId ? null : panelId);
  };

  return (
    <div className={`canvas-tools ${className}`}>
      {/* Tools Header */}
      <div className="tools-header">
        <h3>Tools</h3>
        <div className="current-tool">
          <span className="tool-indicator">
            {allTools.find(t => t.id === currentTool)?.icon && 
              React.createElement(allTools.find(t => t.id === currentTool)!.icon, { size: 16 })
            }
          </span>
          <span className="tool-name">
            {allTools.find(t => t.id === currentTool)?.name || 'Select'}
          </span>
        </div>
      </div>

      {/* Quick Actions */}
      <div className="quick-actions">
        <div className="action-group">
          <button
            className={`action-btn ${!canUndo ? 'disabled' : ''}`}
            onClick={onUndo}
            disabled={!canUndo}
            title="Undo (Ctrl+Z)"
          >
            <Undo size={16} />
          </button>
          <button
            className={`action-btn ${!canRedo ? 'disabled' : ''}`}
            onClick={onRedo}
            disabled={!canRedo}
            title="Redo (Ctrl+Y)"
          >
            <Redo size={16} />
          </button>
        </div>

        <div className="action-group">
          <button
            className={`action-btn ${!hasSelection ? 'disabled' : ''}`}
            onClick={onCopy}
            disabled={!hasSelection}
            title="Copy (Ctrl+C)"
          >
            <Copy size={16} />
          </button>
          <button
            className={`action-btn ${!hasSelection ? 'disabled' : ''}`}
            onClick={onCut}
            disabled={!hasSelection}
            title="Cut (Ctrl+X)"
          >
            <Scissors size={16} />
          </button>
          <button
            className={`action-btn ${!clipboardData ? 'disabled' : ''}`}
            onClick={onPaste}
            disabled={!clipboardData}
            title="Paste (Ctrl+V)"
          >
            <Crosshair size={16} />
          </button>
        </div>

        <div className="action-group">
          <button
            className={`action-btn ${showGrid ? 'active' : ''}`}
            onClick={onToggleGrid}
            title="Toggle Grid (G)"
          >
            <Grid3X3 size={16} />
          </button>
          <button
            className={`action-btn ${isLocked ? 'active' : ''}`}
            onClick={onToggleLock}
            title={isLocked ? 'Unlock' : 'Lock'}
          >
            {isLocked ? <Lock size={16} /> : <Unlock size={16} />}
          </button>
          <button
            className={`action-btn ${!isVisible ? 'active' : ''}`}
            onClick={onToggleVisibility}
            title={isVisible ? 'Hide' : 'Show'}
          >
            {isVisible ? <Eye size={16} /> : <EyeOff size={16} />}
          </button>
        </div>
      </div>

      {/* Tool Categories */}
      <div className="tool-categories">
        {Object.entries(toolCategories).map(([category, tools]) => {
          const isExpanded = expandedPanel === category;
          
          return (
            <div key={category} className="tool-category">
              <button
                className="category-header"
                onClick={() => togglePanel(category)}
              >
                <span className="category-name">{category.charAt(0).toUpperCase() + category.slice(1)}</span>
                <span className={`expand-icon ${isExpanded ? 'expanded' : ''}`}>▼</span>
              </button>

              {isExpanded && (
                <div className="tool-grid">
                  {tools.map(tool => {
                    const isActive = currentTool === tool.id;
                    const isDisabled = 
                      (tool.id === 'copy' && !hasSelection) ||
                      (tool.id === 'cut' && !hasSelection) ||
                      (tool.id === 'delete' && !hasSelection);

                    return (
                      <button
                        key={tool.id}
                        className={`tool-btn ${isActive ? 'active' : ''} ${isDisabled ? 'disabled' : ''}`}
                        onClick={() => !isDisabled && handleToolSelect(tool.id)}
                        disabled={isDisabled}
                        title={`${tool.name} (${tool.shortcut})`}
                      >
                        <span className="tool-icon">
                          <tool.icon size={16} />
                        </span>
                        <span className="tool-label">{tool.name}</span>
                        <span className="tool-shortcut">{tool.shortcut}</span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* View Controls */}
      <div className="view-controls">
        <div className="control-group">
          <h4>Zoom</h4>
          <div className="zoom-buttons">
            <button className="control-btn" onClick={onZoomIn} title="Zoom In (+)">
              <ZoomIn size={14} />
            </button>
            <button className="control-btn" onClick={onZoomOut} title="Zoom Out (-)">
              <ZoomOut size={14} />
            </button>
            <button className="control-btn" onClick={onZoomFit} title="Zoom to Fit (Ctrl+0)">
              <Grid3X3 size={14} />
            </button>
            <button className="control-btn" onClick={onResetView} title="Reset View (Home)">
              <RotateCcw size={14} />
            </button>
          </div>
        </div>
      </div>

      {/* Component Search */}
      <div className="tools-section">
        <button
          className="section-header"
          onClick={() => togglePanel('search')}
        >
          <Search size={14} />
          <span>Component Search</span>
          <span className={`expand-icon ${expandedPanel === 'search' ? 'expanded' : ''}`}>▼</span>
        </button>
        
        {expandedPanel === 'search' && (
          <div className="panel-content">
            <form onSubmit={handleSearchSubmit} className="search-form">
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search components (e.g., R1, U1)"
                className="search-input"
              />
              <button type="submit" className="search-button">
                <Target size={14} />
              </button>
            </form>
            
            {selectedComponent && (
              <div className="selected-item">
                <div className="item-header">
                  <Info size={12} />
                  <span>Selected: {selectedComponent.reference}</span>
                </div>
                <div className="item-details">
                  <span>Type: {selectedComponent.type}</span>
                  <span>Value: {selectedComponent.value || 'N/A'}</span>
                  {onFocusComponent && (
                    <button 
                      className="focus-button"
                      onClick={() => onFocusComponent(selectedComponent.component_id)}
                    >
                      Focus
                    </button>
                  )}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Measurements */}
      <div className="tools-section">
        <button
          className="section-header"
          onClick={() => togglePanel('measurements')}
        >
          <Ruler size={14} />
          <span>Measurements ({measurements.length})</span>
          <button
            className="visibility-toggle"
            onClick={(e) => {
              e.stopPropagation();
              setShowMeasurements(!showMeasurements);
            }}
            title={showMeasurements ? 'Hide measurements' : 'Show measurements'}
          >
            {showMeasurements ? <Eye size={12} /> : <EyeOff size={12} />}
          </button>
          <span className={`expand-icon ${expandedPanel === 'measurements' ? 'expanded' : ''}`}>▼</span>
        </button>

        {expandedPanel === 'measurements' && (
          <div className="panel-content">
            <div className="panel-actions">
              <button
                className={`mode-button ${measurementMode ? 'active' : ''}`}
                onClick={onToggleMeasurement}
              >
                {measurementMode ? 'Exit Measure Mode' : 'Enter Measure Mode'}
              </button>
              {measurements.length > 0 && (
                <button className="clear-button" onClick={onClearMeasurements}>
                  Clear All
                </button>
              )}
            </div>

            {measurementMode && (
              <div className="measurement-instructions">
                <p>Click two points to measure distance</p>
              </div>
            )}

            <div className="measurements-list">
              {measurements.map((measurement, index) => (
                <div key={measurement.id} className="measurement-item">
                  <div className="measurement-info">
                    <span className="measurement-label">#{index + 1}</span>
                    <span className="measurement-distance">{measurement.label}</span>
                  </div>
                  <div className="measurement-coords">
                    <span>({measurement.start.x.toFixed(1)}, {measurement.start.y.toFixed(1)})</span>
                    <span>→</span>
                    <span>({measurement.end.x.toFixed(1)}, {measurement.end.y.toFixed(1)})</span>
                  </div>
                  <button
                    className="remove-button"
                    onClick={() => onRemoveMeasurement(measurement.id)}
                    title="Remove measurement"
                  >
                    <X size={12} />
                  </button>
                </div>
              ))}
              
              {measurements.length === 0 && (
                <div className="empty-state">
                  No measurements yet
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Net Highlights */}
      <div className="tools-section">
        <button
          className="section-header"
          onClick={() => togglePanel('highlights')}
        >
          <Zap size={14} />
          <span>Highlights ({highlightedNets.length})</span>
          <button
            className="visibility-toggle"
            onClick={(e) => {
              e.stopPropagation();
              setShowHighlights(!showHighlights);
            }}
            title={showHighlights ? 'Hide highlights' : 'Show highlights'}
          >
            {showHighlights ? <Eye size={12} /> : <EyeOff size={12} />}
          </button>
          <span className={`expand-icon ${expandedPanel === 'highlights' ? 'expanded' : ''}`}>▼</span>
        </button>

        {expandedPanel === 'highlights' && (
          <div className="panel-content">
            <div className="panel-actions">
              {highlightedNets.length > 0 && (
                <button className="clear-button" onClick={onClearHighlights}>
                  Clear All Highlights
                </button>
              )}
            </div>

            {selectedNet && (
              <div className="selected-item">
                <div className="item-header">
                  <Zap size={12} />
                  <span>Selected: {selectedNet.name}</span>
                </div>
                <div className="item-details">
                  <span>Class: {selectedNet.net_class}</span>
                  <span>Width: {selectedNet.width}mm</span>
                  <span>Pins: {selectedNet.pins.length}</span>
                  <button 
                    className="highlight-button"
                    onClick={() => onHighlightNet(selectedNet.net_id)}
                  >
                    Highlight Net
                  </button>
                </div>
              </div>
            )}

            <div className="highlights-list">
              {highlightedNets.map((netId, index) => (
                <div key={netId} className="highlight-item">
                  <div className="highlight-info">
                    <div className="highlight-color" style={{ backgroundColor: `hsl(${index * 60}, 70%, 50%)` }} />
                    <span className="highlight-label">Net {netId.slice(-4)}</span>
                  </div>
                  <button
                    className="remove-button"
                    onClick={() => onUnhighlightNet(netId)}
                    title="Remove highlight"
                  >
                    <X size={12} />
                  </button>
                </div>
              ))}
              
              {highlightedNets.length === 0 && (
                <div className="empty-state">
                  No highlighted nets
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Tool Status */}
      <div className="tools-status">
        <div className="current-tool">
          <Settings size={12} />
          <span>Mode: {allTools.find(t => t.id === currentTool)?.name}</span>
        </div>
        
        {measurementMode && (
          <div className="tool-status-indicator measurement-active">
            <Ruler size={12} />
            <span>Measurement Mode</span>
          </div>
        )}
        
        {currentTool === 'highlight' && (
          <div className="tool-status-indicator highlight-active">
            <Zap size={12} />
            <span>Highlight Mode</span>
          </div>
        )}
      </div>
    </div>
  );
};

export default CanvasTools;