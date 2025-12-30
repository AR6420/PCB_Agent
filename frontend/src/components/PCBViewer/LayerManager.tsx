import React, { useState, useCallback, useRef, useEffect } from 'react';
import {
  Eye,
  EyeOff,
  Lock,
  Unlock,
  Settings,
  Palette,
  Plus,
  Minus,
  ChevronUp,
  ChevronDown,
  GripVertical,
  Copy,
  Trash2,
  MoreHorizontal,
  Layers,
  Target,
  Zap,
  Circle,
  Square,
  Filter,
  RotateCw,
  Sun,
  Moon,
  Sparkles
} from 'lucide-react';
import { Layer } from '../../types/netlist';
import './LayerManager.css';

export interface LayerGroup {
  id: string;
  name: string;
  layers: string[];
  visible: boolean;
  locked: boolean;
  opacity: number;
  color: string;
  collapsed: boolean;
}

export interface LayerStyle {
  opacity: number;
  color: string;
  blendMode: 'normal' | 'multiply' | 'screen' | 'overlay' | 'soft-light' | 'hard-light';
  glowEnabled: boolean;
  glowColor: string;
  glowIntensity: number;
  outlineEnabled: boolean;
  outlineColor: string;
  outlineWidth: number;
  copperAppearance: boolean;
  reflectivity: number;
  roughness: number;
}

export interface LayerManagerProps {
  layers: Layer[];
  layerVisibility: Record<number, boolean>;
  layerStyles: Record<number, LayerStyle>;
  layerGroups: LayerGroup[];
  selectedLayers: number[];
  onLayerVisibilityChange: (layerId: number, visible: boolean) => void;
  onLayerStyleChange: (layerId: number, style: Partial<LayerStyle>) => void;
  onLayerSelect: (layerId: number, multiSelect?: boolean) => void;
  onLayerReorder: (draggedId: number, targetId: number, position: 'before' | 'after') => void;
  onGroupCreate: (name: string, layerIds: number[]) => void;
  onGroupUpdate: (groupId: string, updates: Partial<LayerGroup>) => void;
  onGroupDelete: (groupId: string) => void;
  className?: string;
}

const LayerManager: React.FC<LayerManagerProps> = ({
  layers,
  layerVisibility,
  layerStyles,
  layerGroups,
  selectedLayers,
  onLayerVisibilityChange,
  onLayerStyleChange,
  onLayerSelect,
  onLayerReorder,
  onGroupCreate,
  onGroupUpdate,
  onGroupDelete,
  className = ''
}) => {
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set());
  const [showColorPicker, setShowColorPicker] = useState<string | null>(null);
  const [showEffectsPanel, setShowEffectsPanel] = useState<string | null>(null);
  const [draggedLayer, setDraggedLayer] = useState<number | null>(null);
  const [dragOver, setDragOver] = useState<{ id: number; position: 'before' | 'after' } | null>(null);
  const [showGroupDialog, setShowGroupDialog] = useState(false);
  const [newGroupName, setNewGroupName] = useState('');
  const dragRef = useRef<HTMLDivElement>(null);

  // Color presets for layers
  const colorPresets = [
    '#FF6B6B', '#4ECDC4', '#45B7D1', '#96CEB4', 
    '#FECA57', '#FF9FF3', '#54A0FF', '#5F27CD',
    '#00D2D3', '#FF9F43', '#EE5A24', '#0984E3',
    '#6C5CE7', '#A29BFE', '#FD79A8', '#E17055',
    '#00B894', '#FDCB6E', '#E84393', '#74B9FF'
  ];

  // Blend modes for layer effects
  const blendModes: Array<{ value: LayerStyle['blendMode']; label: string }> = [
    { value: 'normal', label: 'Normal' },
    { value: 'multiply', label: 'Multiply' },
    { value: 'screen', label: 'Screen' },
    { value: 'overlay', label: 'Overlay' },
    { value: 'soft-light', label: 'Soft Light' },
    { value: 'hard-light', label: 'Hard Light' }
  ];

  // Get default layer style
  const getDefaultLayerStyle = useCallback((): LayerStyle => ({
    opacity: 1.0,
    color: '#00FFFF',
    blendMode: 'normal',
    glowEnabled: false,
    glowColor: '#00FFFF',
    glowIntensity: 0.5,
    outlineEnabled: false,
    outlineColor: '#FFFFFF',
    outlineWidth: 1,
    copperAppearance: false,
    reflectivity: 0.3,
    roughness: 0.7
  }), []);

  // Get layer style with fallback to defaults
  const getLayerStyle = useCallback((layerId: number): LayerStyle => {
    return { ...getDefaultLayerStyle(), ...layerStyles[layerId] };
  }, [layerStyles, getDefaultLayerStyle]);

  // Toggle group expansion
  const toggleGroup = useCallback((groupId: string) => {
    setExpandedGroups(prev => {
      const newSet = new Set(prev);
      if (newSet.has(groupId)) {
        newSet.delete(groupId);
      } else {
        newSet.add(groupId);
      }
      return newSet;
    });
  }, []);

  // Handle layer drag start
  const handleDragStart = useCallback((e: React.DragEvent, layerId: number) => {
    setDraggedLayer(layerId);
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', layerId.toString());
  }, []);

  // Handle drag over
  const handleDragOver = useCallback((e: React.DragEvent, targetId: number) => {
    if (draggedLayer === null || draggedLayer === targetId) return;
    
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    
    const rect = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const midY = rect.top + rect.height / 2;
    const position = e.clientY < midY ? 'before' : 'after';
    
    setDragOver({ id: targetId, position });
  }, [draggedLayer]);

  // Handle drop
  const handleDrop = useCallback((e: React.DragEvent, targetId: number) => {
    e.preventDefault();
    
    if (draggedLayer === null || draggedLayer === targetId) return;
    
    const rect = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const midY = rect.top + rect.height / 2;
    const position = e.clientY < midY ? 'before' : 'after';
    
    onLayerReorder(draggedLayer, targetId, position);
    
    setDraggedLayer(null);
    setDragOver(null);
  }, [draggedLayer, onLayerReorder]);

  // Handle creating new group
  const handleCreateGroup = useCallback(() => {
    if (newGroupName.trim() && selectedLayers.length > 0) {
      onGroupCreate(newGroupName.trim(), selectedLayers);
      setNewGroupName('');
      setShowGroupDialog(false);
    }
  }, [newGroupName, selectedLayers, onGroupCreate]);

  // Apply copper appearance to layer
  const applyCopperAppearance = useCallback((layerId: number) => {
    const copperStyle: Partial<LayerStyle> = {
      color: '#B87333',
      copperAppearance: true,
      reflectivity: 0.8,
      roughness: 0.3,
      glowEnabled: true,
      glowColor: '#FFD700',
      glowIntensity: 0.2
    };
    onLayerStyleChange(layerId, copperStyle);
  }, [onLayerStyleChange]);

  // Apply solder mask appearance
  const applySolderMask = useCallback((layerId: number) => {
    const solderMaskStyle: Partial<LayerStyle> = {
      color: '#2E8B57',
      opacity: 0.8,
      blendMode: 'multiply',
      roughness: 0.9,
      reflectivity: 0.1
    };
    onLayerStyleChange(layerId, solderMaskStyle);
  }, [onLayerStyleChange]);

  // Apply silkscreen appearance
  const applySilkscreen = useCallback((layerId: number) => {
    const silkscreenStyle: Partial<LayerStyle> = {
      color: '#FFFFFF',
      opacity: 0.9,
      blendMode: 'screen',
      outlineEnabled: true,
      outlineColor: '#000000',
      outlineWidth: 0.5
    };
    onLayerStyleChange(layerId, silkscreenStyle);
  }, [onLayerStyleChange]);

  // Get layer type icon
  const getLayerIcon = useCallback((layer: Layer) => {
    const layerName = layer.name.toLowerCase();
    if (layerName.includes('copper') || layerName.includes('signal')) {
      return <Zap size={14} className="layer-icon copper" />;
    } else if (layerName.includes('solder') || layerName.includes('mask')) {
      return <Circle size={14} className="layer-icon soldermask" />;
    } else if (layerName.includes('silk') || layerName.includes('screen')) {
      return <Square size={14} className="layer-icon silkscreen" />;
    } else if (layerName.includes('drill') || layerName.includes('via')) {
      return <Target size={14} className="layer-icon drill" />;
    }
    return <Layers size={14} className="layer-icon generic" />;
  }, []);

  // Render layer effects panel
  const renderEffectsPanel = useCallback((layerId: number) => {
    const style = getLayerStyle(layerId);
    
    return (
      <div className="effects-panel">
        <div className="effects-header">
          <h4>Layer Effects</h4>
          <button 
            onClick={() => setShowEffectsPanel(null)}
            className="close-btn"
          >
            ×
          </button>
        </div>
        
        <div className="effects-content">
          {/* Opacity Control */}
          <div className="control-group">
            <label>Opacity</label>
            <div className="opacity-control">
              <input
                type="range"
                min="0"
                max="1"
                step="0.1"
                value={style.opacity}
                onChange={(e) => onLayerStyleChange(layerId, { opacity: parseFloat(e.target.value) })}
              />
              <span>{Math.round(style.opacity * 100)}%</span>
            </div>
          </div>

          {/* Blend Mode */}
          <div className="control-group">
            <label>Blend Mode</label>
            <select
              value={style.blendMode}
              onChange={(e) => onLayerStyleChange(layerId, { blendMode: e.target.value as LayerStyle['blendMode'] })}
            >
              {blendModes.map(mode => (
                <option key={mode.value} value={mode.value}>
                  {mode.label}
                </option>
              ))}
            </select>
          </div>

          {/* Glow Effect */}
          <div className="control-group">
            <div className="checkbox-control">
              <input
                type="checkbox"
                checked={style.glowEnabled}
                onChange={(e) => onLayerStyleChange(layerId, { glowEnabled: e.target.checked })}
              />
              <label>Glow Effect</label>
            </div>
            {style.glowEnabled && (
              <div className="sub-controls">
                <div className="color-control">
                  <label>Glow Color</label>
                  <input
                    type="color"
                    value={style.glowColor}
                    onChange={(e) => onLayerStyleChange(layerId, { glowColor: e.target.value })}
                  />
                </div>
                <div className="range-control">
                  <label>Intensity</label>
                  <input
                    type="range"
                    min="0"
                    max="1"
                    step="0.1"
                    value={style.glowIntensity}
                    onChange={(e) => onLayerStyleChange(layerId, { glowIntensity: parseFloat(e.target.value) })}
                  />
                  <span>{Math.round(style.glowIntensity * 100)}%</span>
                </div>
              </div>
            )}
          </div>

          {/* Outline Effect */}
          <div className="control-group">
            <div className="checkbox-control">
              <input
                type="checkbox"
                checked={style.outlineEnabled}
                onChange={(e) => onLayerStyleChange(layerId, { outlineEnabled: e.target.checked })}
              />
              <label>Outline</label>
            </div>
            {style.outlineEnabled && (
              <div className="sub-controls">
                <div className="color-control">
                  <label>Outline Color</label>
                  <input
                    type="color"
                    value={style.outlineColor}
                    onChange={(e) => onLayerStyleChange(layerId, { outlineColor: e.target.value })}
                  />
                </div>
                <div className="range-control">
                  <label>Width</label>
                  <input
                    type="range"
                    min="0.5"
                    max="5"
                    step="0.5"
                    value={style.outlineWidth}
                    onChange={(e) => onLayerStyleChange(layerId, { outlineWidth: parseFloat(e.target.value) })}
                  />
                  <span>{style.outlineWidth}px</span>
                </div>
              </div>
            )}
          </div>

          {/* Copper Appearance */}
          <div className="control-group">
            <div className="checkbox-control">
              <input
                type="checkbox"
                checked={style.copperAppearance}
                onChange={(e) => onLayerStyleChange(layerId, { copperAppearance: e.target.checked })}
              />
              <label>Realistic Copper</label>
            </div>
            {style.copperAppearance && (
              <div className="sub-controls">
                <div className="range-control">
                  <label>Reflectivity</label>
                  <input
                    type="range"
                    min="0"
                    max="1"
                    step="0.1"
                    value={style.reflectivity}
                    onChange={(e) => onLayerStyleChange(layerId, { reflectivity: parseFloat(e.target.value) })}
                  />
                  <span>{Math.round(style.reflectivity * 100)}%</span>
                </div>
                <div className="range-control">
                  <label>Roughness</label>
                  <input
                    type="range"
                    min="0"
                    max="1"
                    step="0.1"
                    value={style.roughness}
                    onChange={(e) => onLayerStyleChange(layerId, { roughness: parseFloat(e.target.value) })}
                  />
                  <span>{Math.round(style.roughness * 100)}%</span>
                </div>
              </div>
            )}
          </div>

          {/* Quick Presets */}
          <div className="control-group">
            <label>Quick Presets</label>
            <div className="preset-buttons">
              <button 
                onClick={() => applyCopperAppearance(layerId)}
                className="preset-btn copper"
                title="Apply Copper Appearance"
              >
                <Zap size={14} />
                Copper
              </button>
              <button 
                onClick={() => applySolderMask(layerId)}
                className="preset-btn solder"
                title="Apply Solder Mask"
              >
                <Circle size={14} />
                Solder
              </button>
              <button 
                onClick={() => applySilkscreen(layerId)}
                className="preset-btn silk"
                title="Apply Silkscreen"
              >
                <Square size={14} />
                Silk
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }, [getLayerStyle, onLayerStyleChange, applyCopperAppearance, applySolderMask, applySilkscreen, blendModes]);

  // Render individual layer
  const renderLayer = useCallback((layer: Layer, isInGroup = false) => {
    const isVisible = layerVisibility[layer.layer_id] ?? true;
    const isSelected = selectedLayers.includes(layer.layer_id);
    const style = getLayerStyle(layer.layer_id);
    const isDragging = draggedLayer === layer.layer_id;
    const isDropTarget = dragOver?.id === layer.layer_id;
    
    return (
      <div
        key={layer.layer_id}
        className={`layer-item ${
          isSelected ? 'selected' : ''
        } ${
          isDragging ? 'dragging' : ''
        } ${
          isDropTarget ? `drop-target drop-${dragOver?.position}` : ''
        } ${
          isInGroup ? 'in-group' : ''
        }`}
        draggable={!isInGroup}
        onDragStart={(e) => !isInGroup && handleDragStart(e, layer.layer_id)}
        onDragOver={(e) => !isInGroup && handleDragOver(e, layer.layer_id)}
        onDrop={(e) => !isInGroup && handleDrop(e, layer.layer_id)}
        onDragLeave={() => setDragOver(null)}
        onClick={(e) => onLayerSelect(layer.layer_id, e.ctrlKey || e.metaKey)}
      >
        <div className="layer-main">
          {!isInGroup && (
            <div className="drag-handle">
              <GripVertical size={12} />
            </div>
          )}
          
          <div className="layer-info">
            <div className="layer-header">
              {getLayerIcon(layer)}
              <span className="layer-name">{layer.name}</span>
              <span className="layer-id">#{layer.layer_id}</span>
            </div>
            
            <div className="layer-preview" style={{
              backgroundColor: style.color,
              opacity: style.opacity,
              boxShadow: style.glowEnabled ? `0 0 8px ${style.glowColor}` : 'none',
              border: style.outlineEnabled ? `${style.outlineWidth}px solid ${style.outlineColor}` : 'none'
            }} />
          </div>
          
          <div className="layer-controls">
            <button
              onClick={(e) => {
                e.stopPropagation();
                onLayerVisibilityChange(layer.layer_id, !isVisible);
              }}
              className={`control-btn visibility ${isVisible ? 'visible' : 'hidden'}`}
              title={isVisible ? 'Hide Layer' : 'Show Layer'}
            >
              {isVisible ? <Eye size={14} /> : <EyeOff size={14} />}
            </button>
            
            <div className="opacity-control">
              <input
                type="range"
                min="0"
                max="1"
                step="0.1"
                value={style.opacity}
                onChange={(e) => {
                  e.stopPropagation();
                  onLayerStyleChange(layer.layer_id, { opacity: parseFloat(e.target.value) });
                }}
                className="opacity-slider"
                title="Layer Opacity"
              />
            </div>
            
            <div className="color-picker-container">
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setShowColorPicker(showColorPicker === `${layer.layer_id}` ? null : `${layer.layer_id}`);
                }}
                className="control-btn color"
                style={{ backgroundColor: style.color }}
                title="Change Color"
              >
                <Palette size={14} />
              </button>
              
              {showColorPicker === `${layer.layer_id}` && (
                <div className="color-picker-popup">
                  <div className="color-picker-header">
                    <span>Layer Color</span>
                    <button onClick={() => setShowColorPicker(null)}>×</button>
                  </div>
                  <input
                    type="color"
                    value={style.color}
                    onChange={(e) => onLayerStyleChange(layer.layer_id, { color: e.target.value })}
                  />
                  <div className="color-presets">
                    {colorPresets.map(color => (
                      <button
                        key={color}
                        onClick={() => onLayerStyleChange(layer.layer_id, { color })}
                        className="color-preset"
                        style={{ backgroundColor: color }}
                        title={color}
                      />
                    ))}
                  </div>
                </div>
              )}
            </div>
            
            <button
              onClick={(e) => {
                e.stopPropagation();
                setShowEffectsPanel(showEffectsPanel === `${layer.layer_id}` ? null : `${layer.layer_id}`);
              }}
              className={`control-btn effects ${showEffectsPanel === `${layer.layer_id}` ? 'active' : ''}`}
              title="Layer Effects"
            >
              <Sparkles size={14} />
            </button>
          </div>
        </div>
        
        {showEffectsPanel === `${layer.layer_id}` && renderEffectsPanel(layer.layer_id)}
      </div>
    );
  }, [
    layerVisibility,
    selectedLayers,
    getLayerStyle,
    draggedLayer,
    dragOver,
    showColorPicker,
    showEffectsPanel,
    onLayerSelect,
    onLayerVisibilityChange,
    onLayerStyleChange,
    handleDragStart,
    handleDragOver,
    handleDrop,
    getLayerIcon,
    renderEffectsPanel,
    colorPresets
  ]);

  // Render layer group
  const renderGroup = useCallback((group: LayerGroup) => {
    const isExpanded = expandedGroups.has(group.id);
    const groupLayers = layers.filter(layer => group.layers.includes(layer.layer_id.toString()));
    
    return (
      <div key={group.id} className={`layer-group ${group.visible ? 'visible' : 'hidden'}`}>
        <div className="group-header" onClick={() => toggleGroup(group.id)}>
          <div className="group-info">
            <button className="expand-btn">
              {isExpanded ? <ChevronDown size={14} /> : <ChevronUp size={14} />}
            </button>
            <Layers size={14} className="group-icon" />
            <span className="group-name">{group.name}</span>
            <span className="group-count">({groupLayers.length})</span>
          </div>
          
          <div className="group-controls">
            <button
              onClick={(e) => {
                e.stopPropagation();
                onGroupUpdate(group.id, { visible: !group.visible });
              }}
              className={`control-btn visibility ${group.visible ? 'visible' : 'hidden'}`}
              title={group.visible ? 'Hide Group' : 'Show Group'}
            >
              {group.visible ? <Eye size={14} /> : <EyeOff size={14} />}
            </button>
            
            <button
              onClick={(e) => {
                e.stopPropagation();
                onGroupUpdate(group.id, { locked: !group.locked });
              }}
              className={`control-btn lock ${group.locked ? 'locked' : 'unlocked'}`}
              title={group.locked ? 'Unlock Group' : 'Lock Group'}
            >
              {group.locked ? <Lock size={14} /> : <Unlock size={14} />}
            </button>
            
            <button
              onClick={(e) => {
                e.stopPropagation();
                if (window.confirm(`Delete group "${group.name}"?`)) {
                  onGroupDelete(group.id);
                }
              }}
              className="control-btn delete"
              title="Delete Group"
            >
              <Trash2 size={14} />
            </button>
          </div>
        </div>
        
        {isExpanded && (
          <div className="group-content">
            {groupLayers.map(layer => renderLayer(layer, true))}
          </div>
        )}
      </div>
    );
  }, [expandedGroups, layers, toggleGroup, onGroupUpdate, onGroupDelete, renderLayer]);

  return (
    <div className={`layer-manager ${className}`}>
      <div className="layer-manager-header">
        <div className="header-title">
          <Layers size={16} />
          <h3>Layer Manager</h3>
        </div>
        
        <div className="header-actions">
          <button
            onClick={() => setShowGroupDialog(true)}
            disabled={selectedLayers.length < 2}
            className="action-btn"
            title="Create Group from Selected Layers"
          >
            <Plus size={14} />
          </button>
          
          <button
            onClick={() => {
              // Apply effects to all visible layers
              layers.forEach(layer => {
                if (layerVisibility[layer.layer_id]) {
                  onLayerStyleChange(layer.layer_id, {
                    glowEnabled: true,
                    glowIntensity: 0.3
                  });
                }
              });
            }}
            className="action-btn"
            title="Apply Glow to All Visible Layers"
          >
            <Sun size={14} />
          </button>
          
          <button
            onClick={() => {
              // Reset all layer styles
              layers.forEach(layer => {
                onLayerStyleChange(layer.layer_id, getDefaultLayerStyle());
              });
            }}
            className="action-btn"
            title="Reset All Layer Styles"
          >
            <RotateCw size={14} />
          </button>
        </div>
      </div>
      
      <div className="layer-manager-content">
        {/* Render groups first */}
        {layerGroups.map(group => renderGroup(group))}
        
        {/* Render ungrouped layers */}
        {layers
          .filter(layer => !layerGroups.some(group => group.layers.includes(layer.layer_id.toString())))
          .map(layer => renderLayer(layer, false))
        }
        
        {layers.length === 0 && (
          <div className="empty-state">
            <Layers size={48} />
            <h4>No Layers</h4>
            <p>No layers available to display</p>
          </div>
        )}
      </div>
      
      {/* Group Creation Dialog */}
      {showGroupDialog && (
        <div className="group-dialog-overlay">
          <div className="group-dialog">
            <div className="dialog-header">
              <h4>Create Layer Group</h4>
              <button onClick={() => setShowGroupDialog(false)}>×</button>
            </div>
            
            <div className="dialog-content">
              <div className="form-group">
                <label>Group Name</label>
                <input
                  type="text"
                  value={newGroupName}
                  onChange={(e) => setNewGroupName(e.target.value)}
                  placeholder="Enter group name..."
                  autoFocus
                />
              </div>
              
              <div className="form-group">
                <label>Selected Layers ({selectedLayers.length})</label>
                <div className="selected-layers">
                  {selectedLayers.map(layerId => {
                    const layer = layers.find(l => l.layer_id === layerId);
                    return layer ? (
                      <div key={layerId} className="selected-layer">
                        {getLayerIcon(layer)}
                        <span>{layer.name}</span>
                      </div>
                    ) : null;
                  })}
                </div>
              </div>
            </div>
            
            <div className="dialog-actions">
              <button 
                onClick={() => setShowGroupDialog(false)}
                className="btn-secondary"
              >
                Cancel
              </button>
              <button 
                onClick={handleCreateGroup}
                disabled={!newGroupName.trim()}
                className="btn-primary"
              >
                Create Group
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default LayerManager;