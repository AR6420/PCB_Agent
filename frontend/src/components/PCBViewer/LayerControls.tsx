import React, { useState, useRef, useEffect } from 'react';
import { Layers, Eye, EyeOff, Settings, ChevronDown, Palette } from 'lucide-react';
import { Layer } from '../../types/netlist';
import './LayerControls.css';

interface LayerControlsProps {
  layers: Layer[];
  layerVisibility: Record<number, boolean>;
  selectedLayer: number;
  onLayerVisibilityChange: (layerId: number, visible: boolean) => void;
  onLayerSelect: (layerId: number) => void;
  onLayerSettingsChange?: (layerId: number, settings: LayerSettings) => void;
  className?: string;
}

interface LayerSettings {
  color?: string;
  opacity?: number;
  thickness?: number;
}

const DEFAULT_LAYER_COLORS: Record<string, string> = {
  signal: '#00FFFF',
  power: '#FF0000',
  ground: '#00FF00',
  mixed: '#FFFF00'
};

const LayerControls: React.FC<LayerControlsProps> = ({
  layers,
  layerVisibility,
  selectedLayer,
  onLayerVisibilityChange,
  onLayerSelect,
  onLayerSettingsChange,
  className = ''
}) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const [activeSettings, setActiveSettings] = useState<number | null>(null);
  const [layerSettings, setLayerSettings] = useState<Record<number, LayerSettings>>({});
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Initialize layer settings with defaults
  useEffect(() => {
    const initialSettings: Record<number, LayerSettings> = {};
    layers.forEach(layer => {
      initialSettings[layer.layer_id] = {
        color: layer.color || DEFAULT_LAYER_COLORS[layer.type] || '#FFFFFF',
        opacity: 1.0,
        thickness: layer.thickness
      };
    });
    setLayerSettings(initialSettings);
  }, [layers]);

  // Close dropdown when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsExpanded(false);
        setActiveSettings(null);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
    };
  }, []);

  const toggleLayerVisibility = (layerId: number, event: React.MouseEvent) => {
    event.stopPropagation();
    const newVisibility = !layerVisibility[layerId];
    onLayerVisibilityChange(layerId, newVisibility);
  };

  const handleLayerSelect = (layerId: number) => {
    onLayerSelect(layerId);
    setIsExpanded(false);
  };

  const toggleSettings = (layerId: number, event: React.MouseEvent) => {
    event.stopPropagation();
    setActiveSettings(activeSettings === layerId ? null : layerId);
  };

  const updateLayerSetting = (layerId: number, key: keyof LayerSettings, value: string | number) => {
    const newSettings = {
      ...layerSettings[layerId],
      [key]: value
    };
    
    setLayerSettings(prev => ({
      ...prev,
      [layerId]: newSettings
    }));

    if (onLayerSettingsChange) {
      onLayerSettingsChange(layerId, newSettings);
    }
  };

  const getVisibleLayerCount = () => {
    return Object.values(layerVisibility).filter(Boolean).length;
  };

  const toggleAllLayers = () => {
    const allVisible = getVisibleLayerCount() === layers.length;
    layers.forEach(layer => {
      onLayerVisibilityChange(layer.layer_id, !allVisible);
    });
  };

  const selectedLayerName = layers.find(l => l.layer_id === selectedLayer)?.name || 'Select Layer';

  return (
    <div className={`layer-controls ${className}`} ref={dropdownRef}>
      <div 
        className="layer-controls-header"
        onClick={() => setIsExpanded(!isExpanded)}
      >
        <div className="header-content">
          <Layers size={16} />
          <span className="current-layer">{selectedLayerName}</span>
          <span className="layer-count">
            {getVisibleLayerCount()}/{layers.length}
          </span>
        </div>
        <ChevronDown 
          size={14} 
          className={`chevron ${isExpanded ? 'expanded' : ''}`}
        />
      </div>

      {isExpanded && (
        <div className="layer-controls-dropdown">
          <div className="dropdown-header">
            <button 
              className="toggle-all-btn"
              onClick={toggleAllLayers}
              title={getVisibleLayerCount() === layers.length ? "Hide All Layers" : "Show All Layers"}
            >
              {getVisibleLayerCount() === layers.length ? "Hide All" : "Show All"}
            </button>
          </div>

          <div className="layers-list">
            {layers.map(layer => (
              <div key={layer.layer_id} className="layer-item">
                <div 
                  className={`layer-main ${selectedLayer === layer.layer_id ? 'selected' : ''}`}
                  onClick={() => handleLayerSelect(layer.layer_id)}
                >
                  <button
                    className={`visibility-toggle ${layerVisibility[layer.layer_id] ? 'visible' : 'hidden'}`}
                    onClick={(e) => toggleLayerVisibility(layer.layer_id, e)}
                    title={`${layerVisibility[layer.layer_id] ? 'Hide' : 'Show'} ${layer.name}`}
                  >
                    {layerVisibility[layer.layer_id] ? <Eye size={14} /> : <EyeOff size={14} />}
                  </button>

                  <div 
                    className="layer-color-indicator"
                    style={{ 
                      backgroundColor: layerSettings[layer.layer_id]?.color || DEFAULT_LAYER_COLORS[layer.type],
                      opacity: layerSettings[layer.layer_id]?.opacity || 1
                    }}
                  />

                  <div className="layer-info">
                    <span className="layer-name">{layer.name}</span>
                    <span className="layer-type">{layer.type}</span>
                  </div>

                  <span className="layer-id">L{layer.layer_id}</span>

                  <button
                    className="settings-toggle"
                    onClick={(e) => toggleSettings(layer.layer_id, e)}
                    title={`Layer Settings for ${layer.name}`}
                  >
                    <Settings size={12} />
                  </button>
                </div>

                {activeSettings === layer.layer_id && (
                  <div className="layer-settings">
                    <div className="setting-group">
                      <label>Color:</label>
                      <div className="color-input-group">
                        <input
                          type="color"
                          value={layerSettings[layer.layer_id]?.color || DEFAULT_LAYER_COLORS[layer.type]}
                          onChange={(e) => updateLayerSetting(layer.layer_id, 'color', e.target.value)}
                          className="color-picker"
                        />
                        <button
                          className="color-preset-btn"
                          onClick={() => updateLayerSetting(layer.layer_id, 'color', DEFAULT_LAYER_COLORS[layer.type])}
                          title="Reset to default color"
                        >
                          <Palette size={12} />
                        </button>
                      </div>
                    </div>

                    <div className="setting-group">
                      <label>Opacity:</label>
                      <div className="slider-group">
                        <input
                          type="range"
                          min="0.1"
                          max="1"
                          step="0.1"
                          value={layerSettings[layer.layer_id]?.opacity || 1}
                          onChange={(e) => updateLayerSetting(layer.layer_id, 'opacity', parseFloat(e.target.value))}
                          className="opacity-slider"
                        />
                        <span className="slider-value">
                          {Math.round((layerSettings[layer.layer_id]?.opacity || 1) * 100)}%
                        </span>
                      </div>
                    </div>

                    {layer.is_copper && (
                      <div className="setting-group">
                        <label>Thickness:</label>
                        <div className="input-group">
                          <input
                            type="number"
                            value={layerSettings[layer.layer_id]?.thickness || layer.thickness}
                            onChange={(e) => updateLayerSetting(layer.layer_id, 'thickness', parseFloat(e.target.value))}
                            className="thickness-input"
                            step="0.001"
                            min="0.001"
                          />
                          <span className="unit">mm</span>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>

          <div className="dropdown-footer">
            <div className="layer-stats">
              <span>Total: {layers.length} layers</span>
              <span>Visible: {getVisibleLayerCount()}</span>
              <span>Copper: {layers.filter(l => l.is_copper).length}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default LayerControls;