import React, { useState, useCallback, useEffect, useRef } from 'react';
import {
  Download,
  FileText,
  Image,
  Settings,
  Eye,
  EyeOff,
  Layers,
  Palette,
  ZoomIn,
  ZoomOut,
  RotateCw,
  FlipHorizontal,
  FlipVertical,
  Grid,
  Square,
  Circle,
  Minus,
  Plus,
  Check,
  X,
  AlertTriangle,
  Info,
  Clock,
  FileImage,
  FileCode,
  File
} from 'lucide-react';
import './ExportDialog.css';

export interface ExportLayer {
  layer_id: number;
  name: string;
  type: 'copper' | 'soldermask' | 'silkscreen' | 'paste' | 'drill' | 'mechanical' | 'assembly';
  enabled: boolean;
  color: string;
  line_width: number;
  fill_enabled: boolean;
}

export interface ExportOptions {
  format: 'gerber' | 'excellon' | 'dxf' | 'svg' | 'pdf' | 'png' | 'kicad' | 'eagle' | 'json' | 'csv';
  layers: ExportLayer[];
  scale: number;
  dpi: number;
  units: 'mm' | 'inch' | 'mil';
  board_outline: boolean;
  mirror_x: boolean;
  mirror_y: boolean;
  rotate: number;
  
  // Format-specific options
  gerber_precision: number;
  gerber_trailing_zeros: boolean;
  drill_units: string;
  drill_format: string;
  pdf_page_size: string;
  pdf_title: string;
  pdf_author: string;
  svg_stroke_width: number;
  svg_fill_enabled: boolean;
  dxf_version: string;
  dxf_units: string;
  
  // Preview options
  generate_preview: boolean;
  preview_width: number;
  preview_height: number;
}

export interface ExportResult {
  success: boolean;
  format: string;
  file_path?: string;
  file_data?: string; // Base64 encoded
  preview_data?: string; // Base64 encoded image
  metadata?: Record<string, any>;
  errors?: string[];
  warnings?: string[];
  file_size: number;
  processing_time: number;
}

export interface ExportDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onExport: (options: ExportOptions) => Promise<ExportResult>;
  netlist: any;
  availableLayers: any[];
  projectName: string;
  className?: string;
}

const ExportDialog: React.FC<ExportDialogProps> = ({
  isOpen,
  onClose,
  onExport,
  netlist,
  availableLayers,
  projectName,
  className = ''
}) => {
  // State management
  const [selectedFormat, setSelectedFormat] = useState<ExportOptions['format']>('gerber');
  const [exportLayers, setExportLayers] = useState<ExportLayer[]>([]);
  const [scale, setScale] = useState(1.0);
  const [dpi, setDpi] = useState(300);
  const [units, setUnits] = useState<'mm' | 'inch' | 'mil'>('mm');
  const [boardOutline, setBoardOutline] = useState(true);
  const [mirrorX, setMirrorX] = useState(false);
  const [mirrorY, setMirrorY] = useState(false);
  const [rotation, setRotation] = useState(0);
  
  // Format-specific options
  const [gerberPrecision, setGerberPrecision] = useState(6);
  const [gerberTrailingZeros, setGerberTrailingZeros] = useState(false);
  const [pdfPageSize, setPdfPageSize] = useState('A4');
  const [pdfTitle, setPdfTitle] = useState(projectName);
  const [pdfAuthor, setPdfAuthor] = useState('PCB Routing AI Agent');
  const [svgStrokeWidth, setSvgStrokeWidth] = useState(0.1);
  const [svgFillEnabled, setSvgFillEnabled] = useState(true);
  const [dxfVersion, setDxfVersion] = useState('R2010');
  
  // Export state
  const [isExporting, setIsExporting] = useState(false);
  const [exportProgress, setExportProgress] = useState(0);
  const [exportResult, setExportResult] = useState<ExportResult | null>(null);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [previewData, setPreviewData] = useState<string | null>(null);
  const [selectedTab, setSelectedTab] = useState<'format' | 'layers' | 'options' | 'preview'>('format');
  
  const previewRef = useRef<HTMLDivElement>(null);

  // Format definitions
  const exportFormats = [
    {
      id: 'gerber',
      name: 'Gerber Files',
      description: 'Industry standard manufacturing files (RS-274X)',
      icon: <FileCode size={24} />,
      extensions: ['.gbr', '.gtl', '.gbl', '.gts', '.gbs'],
      category: 'Manufacturing'
    },
    {
      id: 'excellon',
      name: 'Excellon Drill',
      description: 'Drill files for PCB manufacturing',
      icon: <Circle size={24} />,
      extensions: ['.drl', '.xln'],
      category: 'Manufacturing'
    },
    {
      id: 'svg',
      name: 'SVG Vector',
      description: 'Scalable vector graphics for documentation',
      icon: <Image size={24} />,
      extensions: ['.svg'],
      category: 'Documentation'
    },
    {
      id: 'pdf',
      name: 'PDF Document',
      description: 'High-quality PDF for documentation and review',
      icon: <FileText size={24} />,
      extensions: ['.pdf'],
      category: 'Documentation'
    },
    {
      id: 'dxf',
      name: 'AutoCAD DXF',
      description: 'CAD exchange format for mechanical design',
      icon: <Square size={24} />,
      extensions: ['.dxf'],
      category: 'CAD'
    },
    {
      id: 'png',
      name: 'PNG Image',
      description: 'Raster image for presentations and web',
      icon: <FileImage size={24} />,
      extensions: ['.png'],
      category: 'Documentation'
    },
    {
      id: 'kicad',
      name: 'KiCad PCB',
      description: 'KiCad native format',
      icon: <File size={24} />,
      extensions: ['.kicad_pcb'],
      category: 'CAD'
    },
    {
      id: 'json',
      name: 'JSON Data',
      description: 'Machine-readable data format',
      icon: <FileCode size={24} />,
      extensions: ['.json'],
      category: 'Data'
    }
  ];

  // Initialize layers when dialog opens
  useEffect(() => {
    if (isOpen && availableLayers.length > 0) {
      const initialLayers: ExportLayer[] = availableLayers.map(layer => ({
        layer_id: layer.layer_id,
        name: layer.name,
        type: getLayerType(layer.name),
        enabled: layer.visible !== false,
        color: getLayerColor(layer.name),
        line_width: 0.1,
        fill_enabled: true
      }));
      setExportLayers(initialLayers);
      setPdfTitle(projectName);
    }
  }, [isOpen, availableLayers, projectName]);

  // Helper functions
  const getLayerType = useCallback((layerName: string): ExportLayer['type'] => {
    const name = layerName.toLowerCase();
    if (name.includes('copper') || name.includes('cu')) return 'copper';
    if (name.includes('mask')) return 'soldermask';
    if (name.includes('silk')) return 'silkscreen';
    if (name.includes('paste')) return 'paste';
    if (name.includes('drill')) return 'drill';
    if (name.includes('mech')) return 'mechanical';
    return 'copper';
  }, []);

  const getLayerColor = useCallback((layerName: string): string => {
    const name = layerName.toLowerCase();
    if (name.includes('copper') || name.includes('cu')) return '#B87333';
    if (name.includes('mask')) return '#2E8B57';
    if (name.includes('silk')) return '#FFFFFF';
    if (name.includes('paste')) return '#FFD700';
    if (name.includes('drill')) return '#000000';
    return '#00FFFF';
  }, []);

  const getFormatIcon = useCallback((format: string) => {
    const formatData = exportFormats.find(f => f.id === format);
    return formatData?.icon || <File size={16} />;
  }, []);

  // Layer management
  const toggleLayer = useCallback((layerId: number) => {
    setExportLayers(prev => prev.map(layer =>
      layer.layer_id === layerId ? { ...layer, enabled: !layer.enabled } : layer
    ));
  }, []);

  const updateLayerColor = useCallback((layerId: number, color: string) => {
    setExportLayers(prev => prev.map(layer =>
      layer.layer_id === layerId ? { ...layer, color } : layer
    ));
  }, []);

  const updateLayerLineWidth = useCallback((layerId: number, width: number) => {
    setExportLayers(prev => prev.map(layer =>
      layer.layer_id === layerId ? { ...layer, line_width: width } : layer
    ));
  }, []);

  const selectAllLayers = useCallback(() => {
    setExportLayers(prev => prev.map(layer => ({ ...layer, enabled: true })));
  }, []);

  const selectNoLayers = useCallback(() => {
    setExportLayers(prev => prev.map(layer => ({ ...layer, enabled: false })));
  }, []);

  const selectLayersByType = useCallback((type: ExportLayer['type']) => {
    setExportLayers(prev => prev.map(layer => ({
      ...layer,
      enabled: layer.type === type
    })));
  }, []);

  // Export functions
  const generatePreview = useCallback(async () => {
    const options: ExportOptions = {
      format: selectedFormat,
      layers: exportLayers,
      scale,
      dpi,
      units,
      board_outline: boardOutline,
      mirror_x: mirrorX,
      mirror_y: mirrorY,
      rotate: rotation,
      gerber_precision: gerberPrecision,
      gerber_trailing_zeros: gerberTrailingZeros,
      drill_units: units,
      drill_format: 'excellon',
      pdf_page_size: pdfPageSize,
      pdf_title: pdfTitle,
      pdf_author: pdfAuthor,
      svg_stroke_width: svgStrokeWidth,
      svg_fill_enabled: svgFillEnabled,
      dxf_version: dxfVersion,
      dxf_units: units,
      generate_preview: true,
      preview_width: 400,
      preview_height: 300
    };

    try {
      const result = await onExport(options);
      if (result.success && result.preview_data) {
        setPreviewData(result.preview_data);
      }
    } catch (error) {
      console.error('Preview generation failed:', error);
    }
  }, [
    selectedFormat, exportLayers, scale, dpi, units, boardOutline, mirrorX, mirrorY, rotation,
    gerberPrecision, gerberTrailingZeros, pdfPageSize, pdfTitle, pdfAuthor,
    svgStrokeWidth, svgFillEnabled, dxfVersion, onExport
  ]);

  const handleExport = useCallback(async () => {
    setIsExporting(true);
    setExportProgress(0);
    setExportResult(null);

    const options: ExportOptions = {
      format: selectedFormat,
      layers: exportLayers.filter(layer => layer.enabled),
      scale,
      dpi,
      units,
      board_outline: boardOutline,
      mirror_x: mirrorX,
      mirror_y: mirrorY,
      rotate: rotation,
      gerber_precision: gerberPrecision,
      gerber_trailing_zeros: gerberTrailingZeros,
      drill_units: units,
      drill_format: 'excellon',
      pdf_page_size: pdfPageSize,
      pdf_title: pdfTitle,
      pdf_author: pdfAuthor,
      svg_stroke_width: svgStrokeWidth,
      svg_fill_enabled: svgFillEnabled,
      dxf_version: dxfVersion,
      dxf_units: units,
      generate_preview: true,
      preview_width: 800,
      preview_height: 600
    };

    // Simulate progress
    const progressInterval = setInterval(() => {
      setExportProgress(prev => Math.min(prev + 10, 90));
    }, 200);

    try {
      const result = await onExport(options);
      clearInterval(progressInterval);
      setExportProgress(100);
      setExportResult(result);

      if (result.success) {
        // Trigger download if file_data is available
        if (result.file_data) {
          downloadFile(result.file_data, selectedFormat);
        }
      }
    } catch (error) {
      clearInterval(progressInterval);
      setExportResult({
        success: false,
        format: selectedFormat,
        errors: [error instanceof Error ? error.message : 'Export failed'],
        file_size: 0,
        processing_time: 0
      });
    } finally {
      setIsExporting(false);
    }
  }, [
    selectedFormat, exportLayers, scale, dpi, units, boardOutline, mirrorX, mirrorY, rotation,
    gerberPrecision, gerberTrailingZeros, pdfPageSize, pdfTitle, pdfAuthor,
    svgStrokeWidth, svgFillEnabled, dxfVersion, onExport
  ]);

  const downloadFile = useCallback((fileData: string, format: string) => {
    try {
      const binaryString = atob(fileData);
      const bytes = new Uint8Array(binaryString.length);
      for (let i = 0; i < binaryString.length; i++) {
        bytes[i] = binaryString.charCodeAt(i);
      }
      
      const blob = new Blob([bytes], { type: 'application/octet-stream' });
      const url = URL.createObjectURL(blob);
      
      const formatData = exportFormats.find(f => f.id === format);
      const extension = formatData?.extensions[0] || '.out';
      const filename = `${projectName}_export${extension}`;
      
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
    } catch (error) {
      console.error('Download failed:', error);
    }
  }, [projectName]);

  // Auto-generate preview when settings change
  useEffect(() => {
    if (selectedTab === 'preview' && selectedFormat !== 'gerber') {
      const timeoutId = setTimeout(generatePreview, 500);
      return () => clearTimeout(timeoutId);
    }
  }, [selectedTab, selectedFormat, generatePreview]);

  if (!isOpen) return null;

  return (
    <div className={`export-dialog-overlay ${className}`}>
      <div className="export-dialog">
        {/* Header */}
        <div className="dialog-header">
          <div className="header-title">
            <Download size={20} />
            <h2>Export PCB Design</h2>
          </div>
          <button onClick={onClose} className="close-btn">
            <X size={20} />
          </button>
        </div>

        {/* Tabs */}
        <div className="dialog-tabs">
          <button
            className={`tab-btn ${selectedTab === 'format' ? 'active' : ''}`}
            onClick={() => setSelectedTab('format')}
          >
            <FileText size={16} />
            Format
          </button>
          <button
            className={`tab-btn ${selectedTab === 'layers' ? 'active' : ''}`}
            onClick={() => setSelectedTab('layers')}
          >
            <Layers size={16} />
            Layers ({exportLayers.filter(l => l.enabled).length})
          </button>
          <button
            className={`tab-btn ${selectedTab === 'options' ? 'active' : ''}`}
            onClick={() => setSelectedTab('options')}
          >
            <Settings size={16} />
            Options
          </button>
          <button
            className={`tab-btn ${selectedTab === 'preview' ? 'active' : ''}`}
            onClick={() => setSelectedTab('preview')}
          >
            <Eye size={16} />
            Preview
          </button>
        </div>

        {/* Content */}
        <div className="dialog-content">
          {/* Format Selection Tab */}
          {selectedTab === 'format' && (
            <div className="format-selection">
              <h3>Choose Export Format</h3>
              <div className="format-grid">
                {exportFormats.map(format => (
                  <div
                    key={format.id}
                    className={`format-card ${selectedFormat === format.id ? 'selected' : ''}`}
                    onClick={() => setSelectedFormat(format.id as ExportOptions['format'])}
                  >
                    <div className="format-icon">
                      {format.icon}
                    </div>
                    <div className="format-info">
                      <h4>{format.name}</h4>
                      <p>{format.description}</p>
                      <div className="format-extensions">
                        {format.extensions.map(ext => (
                          <span key={ext} className="extension">{ext}</span>
                        ))}
                      </div>
                      <div className="format-category">{format.category}</div>
                    </div>
                    {selectedFormat === format.id && (
                      <div className="selection-indicator">
                        <Check size={16} />
                      </div>
                    )}
                  </div>
                ))}
              </div>

              {/* Format-specific settings */}
              {selectedFormat === 'gerber' && (
                <div className="format-settings">
                  <h4>Gerber Settings</h4>
                  <div className="setting-row">
                    <label>Precision (decimal places)</label>
                    <select
                      value={gerberPrecision}
                      onChange={(e) => setGerberPrecision(Number(e.target.value))}
                    >
                      <option value={4}>4</option>
                      <option value={5}>5</option>
                      <option value={6}>6</option>
                    </select>
                  </div>
                  <div className="setting-row">
                    <label>
                      <input
                        type="checkbox"
                        checked={gerberTrailingZeros}
                        onChange={(e) => setGerberTrailingZeros(e.target.checked)}
                      />
                      Include trailing zeros
                    </label>
                  </div>
                </div>
              )}

              {selectedFormat === 'pdf' && (
                <div className="format-settings">
                  <h4>PDF Settings</h4>
                  <div className="setting-row">
                    <label>Page Size</label>
                    <select
                      value={pdfPageSize}
                      onChange={(e) => setPdfPageSize(e.target.value)}
                    >
                      <option value="A4">A4</option>
                      <option value="A3">A3</option>
                      <option value="Letter">Letter</option>
                      <option value="Legal">Legal</option>
                    </select>
                  </div>
                  <div className="setting-row">
                    <label>Title</label>
                    <input
                      type="text"
                      value={pdfTitle}
                      onChange={(e) => setPdfTitle(e.target.value)}
                    />
                  </div>
                  <div className="setting-row">
                    <label>Author</label>
                    <input
                      type="text"
                      value={pdfAuthor}
                      onChange={(e) => setPdfAuthor(e.target.value)}
                    />
                  </div>
                </div>
              )}

              {selectedFormat === 'svg' && (
                <div className="format-settings">
                  <h4>SVG Settings</h4>
                  <div className="setting-row">
                    <label>Stroke Width (mm)</label>
                    <input
                      type="number"
                      min="0.01"
                      max="1.0"
                      step="0.01"
                      value={svgStrokeWidth}
                      onChange={(e) => setSvgStrokeWidth(Number(e.target.value))}
                    />
                  </div>
                  <div className="setting-row">
                    <label>
                      <input
                        type="checkbox"
                        checked={svgFillEnabled}
                        onChange={(e) => setSvgFillEnabled(e.target.checked)}
                      />
                      Enable fill
                    </label>
                  </div>
                </div>
              )}

              {selectedFormat === 'dxf' && (
                <div className="format-settings">
                  <h4>DXF Settings</h4>
                  <div className="setting-row">
                    <label>Version</label>
                    <select
                      value={dxfVersion}
                      onChange={(e) => setDxfVersion(e.target.value)}
                    >
                      <option value="R12">R12</option>
                      <option value="R2000">R2000</option>
                      <option value="R2004">R2004</option>
                      <option value="R2010">R2010</option>
                      <option value="R2013">R2013</option>
                    </select>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Layer Selection Tab */}
          {selectedTab === 'layers' && (
            <div className="layer-selection">
              <div className="layer-controls">
                <h3>Select Layers to Export</h3>
                <div className="layer-actions">
                  <button onClick={selectAllLayers} className="action-btn">
                    <Check size={14} />
                    All
                  </button>
                  <button onClick={selectNoLayers} className="action-btn">
                    <Minus size={14} />
                    None
                  </button>
                  <button onClick={() => selectLayersByType('copper')} className="action-btn">
                    Copper
                  </button>
                  <button onClick={() => selectLayersByType('soldermask')} className="action-btn">
                    Mask
                  </button>
                  <button onClick={() => selectLayersByType('silkscreen')} className="action-btn">
                    Silk
                  </button>
                </div>
              </div>

              <div className="layer-list">
                {exportLayers.map(layer => (
                  <div
                    key={layer.layer_id}
                    className={`layer-item ${layer.enabled ? 'enabled' : 'disabled'}`}
                  >
                    <div className="layer-main">
                      <input
                        type="checkbox"
                        checked={layer.enabled}
                        onChange={() => toggleLayer(layer.layer_id)}
                      />
                      <div className="layer-info">
                        <div className="layer-name">{layer.name}</div>
                        <div className="layer-type">{layer.type}</div>
                      </div>
                      <div
                        className="layer-color-preview"
                        style={{ backgroundColor: layer.color }}
                      />
                    </div>

                    {layer.enabled && (
                      <div className="layer-settings">
                        <div className="setting-group">
                          <label>Color</label>
                          <input
                            type="color"
                            value={layer.color}
                            onChange={(e) => updateLayerColor(layer.layer_id, e.target.value)}
                          />
                        </div>
                        <div className="setting-group">
                          <label>Line Width (mm)</label>
                          <input
                            type="number"
                            min="0.01"
                            max="1.0"
                            step="0.01"
                            value={layer.line_width}
                            onChange={(e) => updateLayerLineWidth(layer.layer_id, Number(e.target.value))}
                          />
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Options Tab */}
          {selectedTab === 'options' && (
            <div className="export-options">
              <div className="options-grid">
                {/* General Options */}
                <div className="option-section">
                  <h4>General</h4>
                  <div className="setting-row">
                    <label>Units</label>
                    <select
                      value={units}
                      onChange={(e) => setUnits(e.target.value as 'mm' | 'inch' | 'mil')}
                    >
                      <option value="mm">Millimeters</option>
                      <option value="inch">Inches</option>
                      <option value="mil">Mils</option>
                    </select>
                  </div>
                  <div className="setting-row">
                    <label>Scale</label>
                    <div className="scale-control">
                      <input
                        type="range"
                        min="0.1"
                        max="5.0"
                        step="0.1"
                        value={scale}
                        onChange={(e) => setScale(Number(e.target.value))}
                      />
                      <span>{scale.toFixed(1)}x</span>
                    </div>
                  </div>
                  <div className="setting-row">
                    <label>DPI (for raster formats)</label>
                    <select
                      value={dpi}
                      onChange={(e) => setDpi(Number(e.target.value))}
                    >
                      <option value={150}>150 DPI</option>
                      <option value={300}>300 DPI</option>
                      <option value={600}>600 DPI</option>
                      <option value={1200}>1200 DPI</option>
                    </select>
                  </div>
                </div>

                {/* Transform Options */}
                <div className="option-section">
                  <h4>Transform</h4>
                  <div className="setting-row">
                    <label>Rotation (degrees)</label>
                    <div className="rotation-control">
                      <input
                        type="number"
                        min="0"
                        max="360"
                        step="90"
                        value={rotation}
                        onChange={(e) => setRotation(Number(e.target.value))}
                      />
                      <div className="rotation-buttons">
                        <button onClick={() => setRotation((rotation + 90) % 360)}>
                          <RotateCw size={14} />
                        </button>
                      </div>
                    </div>
                  </div>
                  <div className="setting-row">
                    <label>
                      <input
                        type="checkbox"
                        checked={mirrorX}
                        onChange={(e) => setMirrorX(e.target.checked)}
                      />
                      <FlipHorizontal size={14} />
                      Mirror X-axis
                    </label>
                  </div>
                  <div className="setting-row">
                    <label>
                      <input
                        type="checkbox"
                        checked={mirrorY}
                        onChange={(e) => setMirrorY(e.target.checked)}
                      />
                      <FlipVertical size={14} />
                      Mirror Y-axis
                    </label>
                  </div>
                </div>

                {/* Output Options */}
                <div className="option-section">
                  <h4>Output</h4>
                  <div className="setting-row">
                    <label>
                      <input
                        type="checkbox"
                        checked={boardOutline}
                        onChange={(e) => setBoardOutline(e.target.checked)}
                      />
                      <Square size={14} />
                      Include board outline
                    </label>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Preview Tab */}
          {selectedTab === 'preview' && (
            <div className="export-preview">
              <div className="preview-controls">
                <h3>Export Preview</h3>
                <div className="preview-actions">
                  <button onClick={generatePreview} className="action-btn">
                    <Eye size={14} />
                    Generate Preview
                  </button>
                  <div className="preview-info">
                    <span>Format: {selectedFormat.toUpperCase()}</span>
                    <span>Layers: {exportLayers.filter(l => l.enabled).length}</span>
                    <span>Scale: {scale}x</span>
                  </div>
                </div>
              </div>

              <div className="preview-container" ref={previewRef}>
                {previewData ? (
                  <img
                    src={`data:image/svg+xml;base64,${previewData}`}
                    alt="Export Preview"
                    className="preview-image"
                  />
                ) : (
                  <div className="preview-placeholder">
                    <Eye size={48} />
                    <p>Click "Generate Preview" to see how your export will look</p>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Export Progress */}
        {isExporting && (
          <div className="export-progress">
            <div className="progress-info">
              <Clock size={16} />
              <span>Exporting {selectedFormat.toUpperCase()}...</span>
            </div>
            <div className="progress-bar">
              <div
                className="progress-fill"
                style={{ width: `${exportProgress}%` }}
              />
            </div>
            <span className="progress-text">{exportProgress}%</span>
          </div>
        )}

        {/* Export Result */}
        {exportResult && (
          <div className={`export-result ${exportResult.success ? 'success' : 'error'}`}>
            {exportResult.success ? (
              <div className="result-success">
                <Check size={16} />
                <div className="result-info">
                  <h4>Export Successful!</h4>
                  <p>
                    Generated {exportResult.format.toUpperCase()} file
                    ({(exportResult.file_size / 1024).toFixed(1)} KB)
                    in {exportResult.processing_time.toFixed(2)}s
                  </p>
                  {exportResult.metadata && (
                    <div className="export-metadata">
                      {Object.entries(exportResult.metadata).map(([key, value]) => (
                        <span key={key} className="metadata-item">
                          {key}: {JSON.stringify(value)}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ) : (
              <div className="result-error">
                <AlertTriangle size={16} />
                <div className="result-info">
                  <h4>Export Failed</h4>
                  {exportResult.errors?.map((error, index) => (
                    <p key={index} className="error-message">{error}</p>
                  ))}
                </div>
              </div>
            )}

            {exportResult.warnings && exportResult.warnings.length > 0 && (
              <div className="result-warnings">
                <Info size={16} />
                <div className="warnings-list">
                  {exportResult.warnings.map((warning, index) => (
                    <p key={index} className="warning-message">{warning}</p>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Footer */}
        <div className="dialog-footer">
          <div className="export-summary">
            <span>{getFormatIcon(selectedFormat)}</span>
            <span>{selectedFormat.toUpperCase()}</span>
            <span>•</span>
            <span>{exportLayers.filter(l => l.enabled).length} layers</span>
            <span>•</span>
            <span>{scale}x scale</span>
          </div>

          <div className="footer-actions">
            <button onClick={onClose} className="btn-secondary">
              Cancel
            </button>
            <button
              onClick={handleExport}
              disabled={isExporting || exportLayers.filter(l => l.enabled).length === 0}
              className="btn-primary"
            >
              {isExporting ? (
                <>
                  <Clock size={16} />
                  Exporting...
                </>
              ) : (
                <>
                  <Download size={16} />
                  Export
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ExportDialog;