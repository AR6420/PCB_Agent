/**
 * Connection Form - Manual Connection Creation
 * 
 * Form component for manually creating electrical connections
 * with component pin selection and validation.
 */

import React, { useState, useMemo } from 'react';
import {
  Connection,
  ComponentData,
  ComponentPin,
  ConnectionCategory,
  CircuitPattern
} from './ConnectionWizard.types';
import { useWizard } from './WizardContext';
import styles from './ConnectionWizard.module.css';

interface ConnectionFormProps {
  onSubmit: (connection: Connection) => void;
  onCancel: () => void;
  initialConnection?: Partial<Connection>;
  className?: string;
}

const ConnectionForm: React.FC<ConnectionFormProps> = ({
  onSubmit,
  onCancel,
  initialConnection,
  className
}) => {
  const { components } = useWizard();

  // Form state
  const [formData, setFormData] = useState<Partial<Connection>>({
    net_name: '',
    category: ConnectionCategory.SIGNAL,
    voltage_level: 3.3,
    current_rating: 0.1,
    description: '',
    circuit_pattern: CircuitPattern.OTHER,
    ...initialConnection
  });

  const [fromComponent, setFromComponent] = useState('');
  const [fromPin, setFromPin] = useState('');
  const [toConnections, setToConnections] = useState<Array<{component: string, pin: string}>>([{component: '', pin: ''}]);

  // Validation
  const isValid = useMemo(() => {
    return !!(
      formData.net_name?.trim() &&
      fromComponent &&
      fromPin &&
      toConnections.every(conn => conn.component && conn.pin) &&
      toConnections.length > 0
    );
  }, [formData.net_name, fromComponent, fromPin, toConnections]);

  // Component options for selection
  const componentOptions = useMemo(() => {
    return components.map(comp => ({
      value: comp.reference,
      label: `${comp.reference} - ${comp.value} (${comp.description})`
    }));
  }, [components]);

  // Pin options for selected component
  const getPinOptions = (componentRef: string) => {
    const component = components.find(c => c.reference === componentRef);
    if (!component || !component.pins) {
      // Generate default pins based on component type
      const defaultPins = generateDefaultPins(component);
      return defaultPins.map(pin => ({
        value: pin.pin_id,
        label: `${pin.pin_id}${pin.pin_name ? ` (${pin.pin_name})` : ''}`
      }));
    }
    
    return component.pins.map(pin => ({
      value: pin.pin_id,
      label: `${pin.pin_id}${pin.pin_name ? ` (${pin.pin_name})` : ''}`
    }));
  };

  // Generate default pins for components without explicit pin definitions
  const generateDefaultPins = (component?: ComponentData): ComponentPin[] => {
    if (!component) return [];
    
    const ref = component.reference.toLowerCase();
    const type = component.type?.toLowerCase() || component.description.toLowerCase();
    
    // Common pin patterns based on component type
    if (ref.startsWith('r')) {
      // Resistor
      return [
        { component_ref: component.reference, pin_id: '1', pin_name: 'Pin 1' },
        { component_ref: component.reference, pin_id: '2', pin_name: 'Pin 2' }
      ];
    } else if (ref.startsWith('c')) {
      // Capacitor
      return [
        { component_ref: component.reference, pin_id: 'positive', pin_name: '+' },
        { component_ref: component.reference, pin_id: 'negative', pin_name: '-' }
      ];
    } else if (ref.startsWith('d') || type.includes('led')) {
      // Diode/LED
      return [
        { component_ref: component.reference, pin_id: 'anode', pin_name: 'Anode' },
        { component_ref: component.reference, pin_id: 'cathode', pin_name: 'Cathode' }
      ];
    } else if (ref.startsWith('u') || type.includes('ic') || type.includes('microcontroller')) {
      // IC/Microcontroller - generate common pins
      const pins: ComponentPin[] = [
        { component_ref: component.reference, pin_id: 'VCC', pin_name: 'VCC' },
        { component_ref: component.reference, pin_id: 'GND', pin_name: 'GND' }
      ];
      
      // Add numbered pins
      for (let i = 1; i <= 28; i++) {
        pins.push({
          component_ref: component.reference,
          pin_id: i.toString(),
          pin_name: `Pin ${i}`
        });
      }
      
      return pins;
    }
    
    // Default pins
    return [
      { component_ref: component.reference, pin_id: '1', pin_name: 'Pin 1' },
      { component_ref: component.reference, pin_id: '2', pin_name: 'Pin 2' }
    ];
  };

  // Handle form submission
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!isValid) return;

    const connection: Connection = {
      net_name: formData.net_name!.trim(),
      from_pin: {
        component_ref: fromComponent,
        pin_id: fromPin,
        pin_name: fromPin
      },
      to_pins: toConnections
        .filter(conn => conn.component && conn.pin)
        .map(conn => ({
          component_ref: conn.component,
          pin_id: conn.pin,
          pin_name: conn.pin
        })),
      category: formData.category!,
      voltage_level: formData.voltage_level,
      current_rating: formData.current_rating,
      description: formData.description?.trim(),
      circuit_pattern: formData.circuit_pattern
    };

    onSubmit(connection);
  };

  // Add/remove to-connections
  const addToConnection = () => {
    setToConnections([...toConnections, {component: '', pin: ''}]);
  };

  const removeToConnection = (index: number) => {
    if (toConnections.length > 1) {
      setToConnections(toConnections.filter((_, i) => i !== index));
    }
  };

  const updateToConnection = (index: number, field: 'component' | 'pin', value: string) => {
    const updated = [...toConnections];
    updated[index] = { ...updated[index], [field]: value };
    setToConnections(updated);
  };

  return (
    <div className={`${styles.connectionForm} ${className || ''}`}>
      <form onSubmit={handleSubmit}>
        <div className={styles.formHeader}>
          <h3>Create Connection</h3>
          <p>Define a new electrical connection between components.</p>
        </div>

        {/* Net Name */}
        <div className={styles.formGroup}>
          <label htmlFor="netName">Net Name *</label>
          <input
            id="netName"
            type="text"
            value={formData.net_name || ''}
            onChange={(e) => setFormData({...formData, net_name: e.target.value})}
            placeholder="Enter net name (e.g., VCC, GND, LED_DRIVE_1)"
            className={styles.textInput}
            required
          />
        </div>

        {/* From Pin */}
        <div className={styles.formSection}>
          <h4>From Pin</h4>
          <div className={styles.formRow}>
            <div className={styles.formGroup}>
              <label htmlFor="fromComponent">Component *</label>
              <select
                id="fromComponent"
                value={fromComponent}
                onChange={(e) => {
                  setFromComponent(e.target.value);
                  setFromPin(''); // Reset pin when component changes
                }}
                className={styles.selectInput}
                required
              >
                <option value="">Select component...</option>
                {componentOptions.map(option => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>

            <div className={styles.formGroup}>
              <label htmlFor="fromPin">Pin *</label>
              <select
                id="fromPin"
                value={fromPin}
                onChange={(e) => setFromPin(e.target.value)}
                className={styles.selectInput}
                disabled={!fromComponent}
                required
              >
                <option value="">Select pin...</option>
                {fromComponent && getPinOptions(fromComponent).map(option => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        {/* To Pins */}
        <div className={styles.formSection}>
          <div className={styles.sectionHeader}>
            <h4>To Pins</h4>
            <button
              type="button"
              onClick={addToConnection}
              className={styles.addButton}
            >
              ➕ Add Pin
            </button>
          </div>

          {toConnections.map((conn, index) => (
            <div key={index} className={styles.formRow}>
              <div className={styles.formGroup}>
                <label htmlFor={`toComponent${index}`}>Component *</label>
                <select
                  id={`toComponent${index}`}
                  value={conn.component}
                  onChange={(e) => {
                    updateToConnection(index, 'component', e.target.value);
                    updateToConnection(index, 'pin', ''); // Reset pin
                  }}
                  className={styles.selectInput}
                  required
                >
                  <option value="">Select component...</option>
                  {componentOptions.map(option => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className={styles.formGroup}>
                <label htmlFor={`toPin${index}`}>Pin *</label>
                <select
                  id={`toPin${index}`}
                  value={conn.pin}
                  onChange={(e) => updateToConnection(index, 'pin', e.target.value)}
                  className={styles.selectInput}
                  disabled={!conn.component}
                  required
                >
                  <option value="">Select pin...</option>
                  {conn.component && getPinOptions(conn.component).map(option => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>

              {toConnections.length > 1 && (
                <button
                  type="button"
                  onClick={() => removeToConnection(index)}
                  className={styles.removeButton}
                >
                  🗑️
                </button>
              )}
            </div>
          ))}
        </div>

        {/* Connection Properties */}
        <div className={styles.formSection}>
          <h4>Connection Properties</h4>
          
          <div className={styles.formRow}>
            <div className={styles.formGroup}>
              <label htmlFor="category">Category</label>
              <select
                id="category"
                value={formData.category}
                onChange={(e) => setFormData({...formData, category: e.target.value as ConnectionCategory})}
                className={styles.selectInput}
              >
                {Object.values(ConnectionCategory).map(category => (
                  <option key={category} value={category}>
                    {category.charAt(0).toUpperCase() + category.slice(1)}
                  </option>
                ))}
              </select>
            </div>

            <div className={styles.formGroup}>
              <label htmlFor="pattern">Circuit Pattern</label>
              <select
                id="pattern"
                value={formData.circuit_pattern}
                onChange={(e) => setFormData({...formData, circuit_pattern: e.target.value as CircuitPattern})}
                className={styles.selectInput}
              >
                {Object.values(CircuitPattern).map(pattern => (
                  <option key={pattern} value={pattern}>
                    {pattern.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className={styles.formRow}>
            <div className={styles.formGroup}>
              <label htmlFor="voltage">Voltage Level (V)</label>
              <input
                id="voltage"
                type="number"
                step="0.1"
                min="0"
                value={formData.voltage_level || ''}
                onChange={(e) => setFormData({...formData, voltage_level: parseFloat(e.target.value)})}
                className={styles.numberInput}
              />
            </div>

            <div className={styles.formGroup}>
              <label htmlFor="current">Current Rating (A)</label>
              <input
                id="current"
                type="number"
                step="0.01"
                min="0"
                value={formData.current_rating || ''}
                onChange={(e) => setFormData({...formData, current_rating: parseFloat(e.target.value)})}
                className={styles.numberInput}
              />
            </div>
          </div>

          <div className={styles.formGroup}>
            <label htmlFor="description">Description</label>
            <textarea
              id="description"
              value={formData.description || ''}
              onChange={(e) => setFormData({...formData, description: e.target.value})}
              placeholder="Optional description of this connection..."
              className={styles.textareaInput}
              rows={3}
            />
          </div>
        </div>

        {/* Form Actions */}
        <div className={styles.formActions}>
          <button
            type="button"
            onClick={onCancel}
            className={styles.secondaryButton}
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={!isValid}
            className={styles.primaryButton}
          >
            Create Connection
          </button>
        </div>
      </form>
    </div>
  );
};

export default ConnectionForm;