import React from 'react';
import { Component, Net } from '../../types/netlist';
import { Info, MapPin, Rotate3D, Package, Zap, Hash } from 'lucide-react';
import './ComponentDescriptionBox.css';

interface ComponentDescriptionBoxProps {
  selectedComponent?: Component | null;
  selectedNet?: Net | null;
  position?: { x: number; y: number; rotation: number } | null;
  className?: string;
}

const ComponentDescriptionBox: React.FC<ComponentDescriptionBoxProps> = ({
  selectedComponent,
  selectedNet,
  position,
  className = ''
}) => {
  if (!selectedComponent && !selectedNet) {
    return (
      <div className={`component-description-box empty ${className}`}>
        <div className="description-header">
          <Info size={16} />
          <span>Selection Details</span>
        </div>
        <div className="description-content">
          <p className="empty-message">
            Select a component or net to view details
          </p>
        </div>
      </div>
    );
  }

  if (selectedComponent) {
    const currentPosition = position || {
      x: selectedComponent.x,
      y: selectedComponent.y,
      rotation: selectedComponent.rotation
    };

    return (
      <div className={`component-description-box ${className}`}>
        <div className="description-header">
          <Package size={16} />
          <span>Component Details</span>
        </div>
        
        <div className="description-content">
          <div className="description-section">
            <h4>Basic Information</h4>
            <div className="info-grid">
              <div className="info-item">
                <span className="info-label">Reference:</span>
                <span className="info-value">{selectedComponent.reference}</span>
              </div>
              <div className="info-item">
                <span className="info-label">Name:</span>
                <span className="info-value">{selectedComponent.name}</span>
              </div>
              <div className="info-item">
                <span className="info-label">Type:</span>
                <span className="info-value type-badge">{selectedComponent.type}</span>
              </div>
              {selectedComponent.value && (
                <div className="info-item">
                  <span className="info-label">Value:</span>
                  <span className="info-value">{selectedComponent.value}</span>
                </div>
              )}
              <div className="info-item">
                <span className="info-label">Footprint:</span>
                <span className="info-value">{selectedComponent.footprint}</span>
              </div>
              {selectedComponent.package && (
                <div className="info-item">
                  <span className="info-label">Package:</span>
                  <span className="info-value">{selectedComponent.package}</span>
                </div>
              )}
            </div>
          </div>

          <div className="description-section">
            <h4>
              <MapPin size={14} />
              Position & Orientation
            </h4>
            <div className="info-grid">
              <div className="info-item">
                <span className="info-label">X Position:</span>
                <span className="info-value coordinate">{currentPosition.x.toFixed(2)} mm</span>
              </div>
              <div className="info-item">
                <span className="info-label">Y Position:</span>
                <span className="info-value coordinate">{currentPosition.y.toFixed(2)} mm</span>
              </div>
              <div className="info-item">
                <span className="info-label">Rotation:</span>
                <span className="info-value rotation">
                  <Rotate3D size={12} />
                  {currentPosition.rotation}°
                </span>
              </div>
              <div className="info-item">
                <span className="info-label">Layer:</span>
                <span className="info-value layer-badge">Layer {selectedComponent.layer}</span>
              </div>
            </div>
          </div>

          {selectedComponent.pins && selectedComponent.pins.length > 0 && (
            <div className="description-section">
              <h4>
                <Zap size={14} />
                Pins ({selectedComponent.pins.length})
              </h4>
              <div className="pins-container">
                {selectedComponent.pins.slice(0, 6).map((pin, index) => (
                  <div key={pin.pin_id} className="pin-item">
                    <span className="pin-number">{pin.pin_number}</span>
                    <span className="pin-details">
                      ({pin.x.toFixed(1)}, {pin.y.toFixed(1)})
                      {pin.net_name && <span className="pin-net">{pin.net_name}</span>}
                    </span>
                  </div>
                ))}
                {selectedComponent.pins.length > 6 && (
                  <div className="pin-item more-pins">
                    +{selectedComponent.pins.length - 6} more pins
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    );
  }

  if (selectedNet) {
    return (
      <div className={`component-description-box ${className}`}>
        <div className="description-header">
          <Hash size={16} />
          <span>Net Details</span>
        </div>
        
        <div className="description-content">
          <div className="description-section">
            <h4>Basic Information</h4>
            <div className="info-grid">
              <div className="info-item">
                <span className="info-label">Name:</span>
                <span className="info-value">{selectedNet.name}</span>
              </div>
              <div className="info-item">
                <span className="info-label">Net ID:</span>
                <span className="info-value">{selectedNet.net_id}</span>
              </div>
              <div className="info-item">
                <span className="info-label">Net Class:</span>
                <span className="info-value">{selectedNet.net_class}</span>
              </div>
              <div className="info-item">
                <span className="info-label">Priority:</span>
                <span className="info-value priority-badge">{selectedNet.priority}</span>
              </div>
            </div>
          </div>

          <div className="description-section">
            <h4>Electrical Parameters</h4>
            <div className="info-grid">
              <div className="info-item">
                <span className="info-label">Width:</span>
                <span className="info-value">{selectedNet.width} mm</span>
              </div>
              <div className="info-item">
                <span className="info-label">Min Width:</span>
                <span className="info-value">{selectedNet.min_width} mm</span>
              </div>
              <div className="info-item">
                <span className="info-label">Max Width:</span>
                <span className="info-value">{selectedNet.max_width} mm</span>
              </div>
              <div className="info-item">
                <span className="info-label">Clearance:</span>
                <span className="info-value">{selectedNet.clearance} mm</span>
              </div>
              <div className="info-item">
                <span className="info-label">Via Size:</span>
                <span className="info-value">{selectedNet.via_size} mm</span>
              </div>
            </div>
          </div>

          {selectedNet.pins && selectedNet.pins.length > 0 && (
            <div className="description-section">
              <h4>Connected Pins ({selectedNet.pins.length})</h4>
              <div className="pins-container">
                {selectedNet.pins.slice(0, 8).map((pinId, index) => (
                  <div key={pinId} className="pin-item">
                    <span className="pin-id">{pinId}</span>
                  </div>
                ))}
                {selectedNet.pins.length > 8 && (
                  <div className="pin-item more-pins">
                    +{selectedNet.pins.length - 8} more pins
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    );
  }

  return null;
};

export default ComponentDescriptionBox;