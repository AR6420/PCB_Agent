import React, { useState, useEffect, useCallback } from 'react';
import { 
  Settings, 
  Move, 
  RotateCw, 
  Eye, 
  EyeOff, 
  Lock, 
  Unlock, 
  RefreshCcw, 
  Save, 
  X,
  Edit3,
  Package,
  Zap,
  Hash
} from 'lucide-react';
import { Component, ComponentType } from '../../types/netlist';
import './ComponentEditor.css';

interface ComponentEditorProps {
  selectedComponent: Component | null;
  isVisible: boolean;
  onClose: () => void;
  onComponentUpdate: (componentRef: string, updates: Partial<Component>) => void;
  onPositionChange: (componentRef: string, position: { x: number; y: number; rotation: number }) => void;
  onLockToggle: (componentRef: string, locked: boolean) => void;
  onVisibilityToggle: (componentRef: string, visible: boolean) => void;
  onResetPosition: (componentRef: string) => void;
  isLocked?: boolean;
  isHidden?: boolean;
}

interface ComponentProperty {
  label: string;
  value: string | number;
  type: 'text' | 'number' | 'select' | 'readonly';
  options?: string[];
  unit?: string;
  min?: number;
  max?: number;
  step?: number;
}

const ComponentEditor: React.FC<ComponentEditorProps> = ({
  selectedComponent,
  isVisible,
  onClose,
  onComponentUpdate,
  onPositionChange,
  onLockToggle,
  onVisibilityToggle,
  onResetPosition,
  isLocked = false,
  isHidden = false
}) => {
  const [editableValues, setEditableValues] = useState<Record<string, any>>({});
  const [hasChanges, setHasChanges] = useState(false);
  const [isEditing, setIsEditing] = useState(false);

  // Reset state when component changes
  useEffect(() => {
    if (selectedComponent) {
      setEditableValues({
        x: selectedComponent.x,
        y: selectedComponent.y,
        rotation: selectedComponent.rotation,
        value: selectedComponent.value || '',
        footprint: selectedComponent.footprint,
        package: selectedComponent.package || '',
        reference: selectedComponent.reference,
        name: selectedComponent.name
      });
      setHasChanges(false);
      setIsEditing(false);
    }
  }, [selectedComponent]);

  // Track changes
  const handleValueChange = useCallback((property: string, value: any) => {
    setEditableValues(prev => ({ ...prev, [property]: value }));
    setHasChanges(true);
  }, []);

  // Apply changes
  const handleSave = useCallback(() => {
    if (!selectedComponent || !hasChanges) return;

    const updates: Partial<Component> = {};
    
    // Position changes
    if (editableValues.x !== selectedComponent.x || 
        editableValues.y !== selectedComponent.y || 
        editableValues.rotation !== selectedComponent.rotation) {
      onPositionChange(selectedComponent.reference, {
        x: parseFloat(editableValues.x),
        y: parseFloat(editableValues.y),
        rotation: parseFloat(editableValues.rotation)
      });
    }

    // Property changes
    if (editableValues.value !== selectedComponent.value) {
      updates.value = editableValues.value;
    }
    if (editableValues.footprint !== selectedComponent.footprint) {
      updates.footprint = editableValues.footprint;
    }
    if (editableValues.package !== selectedComponent.package) {
      updates.package = editableValues.package;
    }
    if (editableValues.name !== selectedComponent.name) {
      updates.name = editableValues.name;
    }

    // Apply non-position updates
    if (Object.keys(updates).length > 0) {
      onComponentUpdate(selectedComponent.reference, updates);
    }

    setHasChanges(false);
    setIsEditing(false);
  }, [selectedComponent, editableValues, hasChanges, onComponentUpdate, onPositionChange]);

  // Reset changes
  const handleReset = useCallback(() => {
    if (selectedComponent) {
      setEditableValues({
        x: selectedComponent.x,
        y: selectedComponent.y,
        rotation: selectedComponent.rotation,
        value: selectedComponent.value || '',
        footprint: selectedComponent.footprint,
        package: selectedComponent.package || '',
        reference: selectedComponent.reference,
        name: selectedComponent.name
      });
      setHasChanges(false);
      setIsEditing(false);
    }
  }, [selectedComponent]);

  // Get component type color
  const getComponentTypeColor = (type: ComponentType | string): string => {
    const colors: Record<ComponentType, string> = {
      [ComponentType.RESISTOR]: '#8B4513',
      [ComponentType.CAPACITOR]: '#4169E1',
      [ComponentType.INDUCTOR]: '#228B22',
      [ComponentType.IC]: '#2F2F2F',
      [ComponentType.CONNECTOR]: '#FF6347',
      [ComponentType.TRANSISTOR]: '#9932CC',
      [ComponentType.DIODE]: '#DC143C',
      [ComponentType.LED]: '#FF0000',
      [ComponentType.CRYSTAL]: '#FFD700',
      [ComponentType.SWITCH]: '#708090'
    };
    // Handle both enum and string types
    if (typeof type === 'string') {
      return colors[type as ComponentType] || '#808080';
    }
    return colors[type] || '#808080';
  };

  // Get component properties
  const getComponentProperties = (): ComponentProperty[] => {
    if (!selectedComponent) return [];

    const baseProperties: ComponentProperty[] = [
      {
        label: 'Reference',
        value: editableValues.reference || '',
        type: 'readonly'
      },
      {
        label: 'Name',
        value: editableValues.name || '',
        type: 'text'
      },
      {
        label: 'Type',
        value: selectedComponent.type,
        type: 'readonly'
      },
      {
        label: 'Value',
        value: editableValues.value || '',
        type: 'text'
      },
      {
        label: 'Footprint',
        value: editableValues.footprint || '',
        type: 'text'
      },
      {
        label: 'Package',
        value: editableValues.package || '',
        type: 'text'
      },
      {
        label: 'X Position',
        value: editableValues.x || 0,
        type: 'number',
        unit: 'mm',
        step: 0.1
      },
      {
        label: 'Y Position',
        value: editableValues.y || 0,
        type: 'number',
        unit: 'mm',
        step: 0.1
      },
      {
        label: 'Rotation',
        value: editableValues.rotation || 0,
        type: 'number',
        unit: '°',
        min: 0,
        max: 359,
        step: 15
      },
      {
        label: 'Layer',
        value: selectedComponent.layer,
        type: 'readonly'
      },
      {
        label: 'Pin Count',
        value: selectedComponent.pins.length,
        type: 'readonly'
      }
    ];

    return baseProperties;
  };

  if (!isVisible || !selectedComponent) {
    return null;
  }

  const properties = getComponentProperties();
  const componentColor = getComponentTypeColor(selectedComponent.type);

  return (
    <div className="component-editor">
      <div className="component-editor-header">
        <div className="component-info">
          <div 
            className="component-type-indicator"
            style={{ backgroundColor: componentColor }}
          />
          <div className="component-title">
            <h3>{selectedComponent.reference}</h3>
            <span className="component-type">{selectedComponent.type}</span>
          </div>
        </div>
        <button 
          className="close-button"
          onClick={onClose}
          title="Close editor"
        >
          <X size={16} />
        </button>
      </div>

      <div className="component-editor-content">
        {/* Quick Actions */}
        <div className="quick-actions">
          <div className="action-group">
            <button
              className={`action-button ${isLocked ? 'active' : ''}`}
              onClick={() => onLockToggle(selectedComponent.reference, !isLocked)}
              title={isLocked ? 'Unlock component' : 'Lock component'}
            >
              {isLocked ? <Lock size={16} /> : <Unlock size={16} />}
            </button>
            
            <button
              className={`action-button ${isHidden ? 'active' : ''}`}
              onClick={() => onVisibilityToggle(selectedComponent.reference, isHidden)}
              title={isHidden ? 'Show component' : 'Hide component'}
            >
              {isHidden ? <EyeOff size={16} /> : <Eye size={16} />}
            </button>
            
            <button
              className="action-button"
              onClick={() => onResetPosition(selectedComponent.reference)}
              title="Reset to original position"
            >
              <RefreshCcw size={16} />
            </button>
          </div>

          <div className="edit-mode-toggle">
            <button
              className={`action-button ${isEditing ? 'active' : ''}`}
              onClick={() => setIsEditing(!isEditing)}
              title="Toggle edit mode"
            >
              <Edit3 size={16} />
              {isEditing ? 'View' : 'Edit'}
            </button>
          </div>
        </div>

        {/* Properties */}
        <div className="properties-section">
          <div className="section-header">
            <Settings size={16} />
            <span>Properties</span>
          </div>

          <div className="properties-list">
            {properties.map((property, index) => (
              <div key={index} className="property-item">
                <label className="property-label">
                  {property.label}
                  {property.unit && <span className="unit">({property.unit})</span>}
                </label>
                
                <div className="property-value">
                  {property.type === 'readonly' || !isEditing ? (
                    <span className="readonly-value">
                      {property.value}
                      {property.unit && ` ${property.unit}`}
                    </span>
                  ) : property.type === 'number' ? (
                    <input
                      type="number"
                      value={property.value}
                      min={property.min}
                      max={property.max}
                      step={property.step}
                      onChange={(e) => handleValueChange(
                        property.label.toLowerCase().replace(' ', '_').replace(' position', ''),
                        parseFloat(e.target.value) || 0
                      )}
                      className="property-input"
                    />
                  ) : property.type === 'select' ? (
                    <select
                      value={property.value}
                      onChange={(e) => handleValueChange(
                        property.label.toLowerCase().replace(' ', '_'),
                        e.target.value
                      )}
                      className="property-select"
                    >
                      {property.options?.map(option => (
                        <option key={option} value={option}>{option}</option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type="text"
                      value={property.value}
                      onChange={(e) => handleValueChange(
                        property.label.toLowerCase().replace(' ', '_'),
                        e.target.value
                      )}
                      className="property-input"
                    />
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Position Controls */}
        <div className="position-section">
          <div className="section-header">
            <Move size={16} />
            <span>Position & Rotation</span>
          </div>

          <div className="position-controls">
            <div className="position-grid">
              <button 
                className="position-btn"
                onClick={() => handleValueChange('y', editableValues.y - 1)}
                disabled={!isEditing}
                title="Move up"
              >
                ↑
              </button>
              <button 
                className="position-btn"
                onClick={() => handleValueChange('x', editableValues.x - 1)}
                disabled={!isEditing}
                title="Move left"
              >
                ←
              </button>
              <button 
                className="position-btn center"
                onClick={() => {
                  handleValueChange('x', 0);
                  handleValueChange('y', 0);
                }}
                disabled={!isEditing}
                title="Center"
              >
                ●
              </button>
              <button 
                className="position-btn"
                onClick={() => handleValueChange('x', editableValues.x + 1)}
                disabled={!isEditing}
                title="Move right"
              >
                →
              </button>
              <button 
                className="position-btn"
                onClick={() => handleValueChange('y', editableValues.y + 1)}
                disabled={!isEditing}
                title="Move down"
              >
                ↓
              </button>
            </div>

            <div className="rotation-controls">
              <button
                className="rotation-btn"
                onClick={() => handleValueChange('rotation', (editableValues.rotation - 90 + 360) % 360)}
                disabled={!isEditing}
                title="Rotate -90°"
              >
                <RotateCw size={16} style={{ transform: 'scaleX(-1)' }} />
                -90°
              </button>
              <button
                className="rotation-btn"
                onClick={() => handleValueChange('rotation', (editableValues.rotation + 90) % 360)}
                disabled={!isEditing}
                title="Rotate +90°"
              >
                <RotateCw size={16} />
                +90°
              </button>
            </div>
          </div>
        </div>

        {/* Pin Information */}
        <div className="pins-section">
          <div className="section-header">
            <Zap size={16} />
            <span>Pins ({selectedComponent.pins.length})</span>
          </div>

          <div className="pins-list">
            {selectedComponent.pins.slice(0, 6).map((pin, index) => (
              <div key={pin.pin_id} className="pin-item">
                <span className="pin-number">{pin.pin_number}</span>
                <span className="pin-net">{pin.net_name || 'Unconnected'}</span>
                <span className={`pin-type ${pin.type}`}>{pin.type}</span>
              </div>
            ))}
            {selectedComponent.pins.length > 6 && (
              <div className="pin-item more-pins">
                <span>... and {selectedComponent.pins.length - 6} more pins</span>
              </div>
            )}
          </div>
        </div>

        {/* Save/Cancel Actions */}
        {isEditing && hasChanges && (
          <div className="editor-actions">
            <button
              className="save-button"
              onClick={handleSave}
              title="Save changes"
            >
              <Save size={16} />
              Save Changes
            </button>
            <button
              className="cancel-button"
              onClick={handleReset}
              title="Cancel changes"
            >
              <X size={16} />
              Cancel
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

export default ComponentEditor;