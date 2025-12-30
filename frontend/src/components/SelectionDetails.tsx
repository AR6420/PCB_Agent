import React from 'react';
import { Component } from '../types/netlist';

interface SelectionDetailsProps {
  selectedComponent: Component | null;
  selectedComponentPosition: { x: number; y: number; rotation: number } | null;
}

const SelectionDetails: React.FC<SelectionDetailsProps> = ({
  selectedComponent,
  selectedComponentPosition
}) => {
  if (!selectedComponent || !selectedComponentPosition) {
    return (
      <div style={{
        minHeight: '80px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center'
      }}>
        <p style={{ color: '#888', fontStyle: 'italic', margin: 0 }}>
          Click on a component in the PCB to view details
        </p>
      </div>
    );
  }

  return (
    <div style={{ color: 'white', width: '100%', textAlign: 'left' }}>
      <div style={{ marginBottom: '8px' }}>
        <strong style={{ color: '#00FFFF' }}>{selectedComponent.reference}</strong>
        <span style={{ color: '#888', marginLeft: '8px' }}>{selectedComponent.type}</span>
      </div>
      <div style={{ fontSize: '12px', color: '#ccc' }}>
        <div>Position: X={selectedComponentPosition.x.toFixed(1)}mm, Y={selectedComponentPosition.y.toFixed(1)}mm</div>
        <div>Rotation: {selectedComponentPosition.rotation.toFixed(1)}°</div>
        {selectedComponent.value && <div>Value: {selectedComponent.value}</div>}
        <div>Footprint: {selectedComponent.footprint}</div>
        {selectedComponent.pins && <div>Pins: {selectedComponent.pins.length}</div>}
      </div>
    </div>
  );
};

export default SelectionDetails;