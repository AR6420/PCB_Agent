import React, { useState, useCallback, useMemo } from 'react';
import { 
  Package, 
  Search, 
  Filter, 
  Grid3X3, 
  List, 
  Plus,
  Zap,
  Cpu,
  Radio,
  Plug,
  Lightbulb,
  RotateCw,
  X,
  ChevronDown,
  ChevronRight
} from 'lucide-react';
import { ComponentType } from '../../types/netlist';
import './ComponentLibrary.css';

interface LibraryComponent {
  id: string;
  name: string;
  type: ComponentType;
  category: string;
  subcategory?: string;
  description: string;
  footprint: string;
  package: string;
  value?: string;
  pins: number;
  voltage?: string;
  current?: string;
  power?: string;
  tolerance?: string;
  thumbnail?: string;
  symbol: string;
  datasheet?: string;
  manufacturer?: string;
  partNumber?: string;
  tags: string[];
}

interface ComponentCategory {
  id: string;
  name: string;
  icon: React.ReactNode;
  color: string;
  components: LibraryComponent[];
  expanded?: boolean;
}

interface ComponentLibraryProps {
  isVisible: boolean;
  onClose: () => void;
  onComponentDragStart: (component: LibraryComponent, event: React.DragEvent) => void;
  onAddComponent: (component: LibraryComponent, position: { x: number; y: number }) => void;
}

type ViewMode = 'grid' | 'list';
type SortBy = 'name' | 'type' | 'pins' | 'recent';

const ComponentLibrary: React.FC<ComponentLibraryProps> = ({
  isVisible,
  onClose,
  onComponentDragStart,
  onAddComponent
}) => {
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string>('all');
  const [viewMode, setViewMode] = useState<ViewMode>('grid');
  const [sortBy, setSortBy] = useState<SortBy>('name');
  const [expandedCategories, setExpandedCategories] = useState<Set<string>>(new Set(['resistors', 'capacitors']));
  const [selectedComponent, setSelectedComponent] = useState<LibraryComponent | null>(null);

  // Sample component library data
  const componentLibrary: ComponentCategory[] = useMemo(() => [
    {
      id: 'resistors',
      name: 'Resistors',
      icon: <Zap size={16} />,
      color: '#8B4513',
      components: [
        {
          id: 'res_1k_0805',
          name: '1kΩ Resistor',
          type: ComponentType.RESISTOR,
          category: 'resistors',
          subcategory: 'fixed',
          description: '1kΩ ±1% 125mW Chip Resistor 0805',
          footprint: '0805',
          package: '0805',
          value: '1kΩ',
          pins: 2,
          power: '125mW',
          tolerance: '1%',
          symbol: 'R',
          manufacturer: 'Yageo',
          partNumber: 'RC0805FR-071KL',
          tags: ['resistor', 'fixed', 'smd', '0805', '1k']
        },
        {
          id: 'res_10k_0603',
          name: '10kΩ Resistor',
          type: ComponentType.RESISTOR,
          category: 'resistors',
          subcategory: 'fixed',
          description: '10kΩ ±5% 100mW Chip Resistor 0603',
          footprint: '0603',
          package: '0603',
          value: '10kΩ',
          pins: 2,
          power: '100mW',
          tolerance: '5%',
          symbol: 'R',
          manufacturer: 'Vishay',
          partNumber: 'CRCW060310K0FKEA',
          tags: ['resistor', 'fixed', 'smd', '0603', '10k']
        },
        {
          id: 'res_100_1206',
          name: '100Ω Resistor',
          type: ComponentType.RESISTOR,
          category: 'resistors',
          subcategory: 'fixed',
          description: '100Ω ±1% 250mW Chip Resistor 1206',
          footprint: '1206',
          package: '1206',
          value: '100Ω',
          pins: 2,
          power: '250mW',
          tolerance: '1%',
          symbol: 'R',
          manufacturer: 'Panasonic',
          partNumber: 'ERJ-8ENF1000V',
          tags: ['resistor', 'fixed', 'smd', '1206', '100R']
        }
      ]
    },
    {
      id: 'capacitors',
      name: 'Capacitors',
      icon: <Radio size={16} />,
      color: '#4169E1',
      components: [
        {
          id: 'cap_100nf_0805',
          name: '100nF Capacitor',
          type: ComponentType.CAPACITOR,
          category: 'capacitors',
          subcategory: 'ceramic',
          description: '100nF ±10% 50V X7R Ceramic Capacitor 0805',
          footprint: '0805',
          package: '0805',
          value: '100nF',
          pins: 2,
          voltage: '50V',
          tolerance: '10%',
          symbol: 'C',
          manufacturer: 'Samsung',
          partNumber: 'CL21B104KBCNNNC',
          tags: ['capacitor', 'ceramic', 'smd', '0805', '100nf', 'x7r']
        },
        {
          id: 'cap_10uf_1206',
          name: '10µF Capacitor',
          type: ComponentType.CAPACITOR,
          category: 'capacitors',
          subcategory: 'ceramic',
          description: '10µF ±20% 16V X5R Ceramic Capacitor 1206',
          footprint: '1206',
          package: '1206',
          value: '10µF',
          pins: 2,
          voltage: '16V',
          tolerance: '20%',
          symbol: 'C',
          manufacturer: 'Murata',
          partNumber: 'GRM31CR61C106KA12L',
          tags: ['capacitor', 'ceramic', 'smd', '1206', '10uf', 'x5r']
        },
        {
          id: 'cap_1uf_0603',
          name: '1µF Capacitor',
          type: ComponentType.CAPACITOR,
          category: 'capacitors',
          subcategory: 'ceramic',
          description: '1µF ±10% 25V X5R Ceramic Capacitor 0603',
          footprint: '0603',
          package: '0603',
          value: '1µF',
          pins: 2,
          voltage: '25V',
          tolerance: '10%',
          symbol: 'C',
          manufacturer: 'TDK',
          partNumber: 'C1608X5R1E105K080AB',
          tags: ['capacitor', 'ceramic', 'smd', '0603', '1uf', 'x5r']
        }
      ]
    },
    {
      id: 'inductors',
      name: 'Inductors',
      icon: <RotateCw size={16} />,
      color: '#228B22',
      components: [
        {
          id: 'ind_10uh_1008',
          name: '10µH Inductor',
          type: ComponentType.INDUCTOR,
          category: 'inductors',
          subcategory: 'power',
          description: '10µH ±20% 2.5A Power Inductor 1008',
          footprint: '1008',
          package: '1008',
          value: '10µH',
          pins: 2,
          current: '2.5A',
          tolerance: '20%',
          symbol: 'L',
          manufacturer: 'Coilcraft',
          partNumber: 'XAL1008-103MEB',
          tags: ['inductor', 'power', 'smd', '1008', '10uh']
        }
      ]
    },
    {
      id: 'ics',
      name: 'Integrated Circuits',
      icon: <Cpu size={16} />,
      color: '#2F2F2F',
      components: [
        {
          id: 'ic_lm358_soic8',
          name: 'LM358 Op-Amp',
          type: ComponentType.IC,
          category: 'ics',
          subcategory: 'analog',
          description: 'Dual Operational Amplifier SOIC-8',
          footprint: 'SOIC-8',
          package: 'SOIC-8',
          value: 'LM358',
          pins: 8,
          voltage: '3V-32V',
          symbol: 'U',
          manufacturer: 'Texas Instruments',
          partNumber: 'LM358DR',
          tags: ['ic', 'opamp', 'analog', 'soic8', 'dual']
        },
        {
          id: 'ic_atmega328p_tqfp32',
          name: 'ATmega328P MCU',
          type: ComponentType.IC,
          category: 'ics',
          subcategory: 'microcontroller',
          description: 'AVR 8-bit Microcontroller TQFP-32',
          footprint: 'TQFP-32',
          package: 'TQFP-32',
          value: 'ATmega328P',
          pins: 32,
          voltage: '1.8V-5.5V',
          symbol: 'U',
          manufacturer: 'Microchip',
          partNumber: 'ATMEGA328P-AU',
          tags: ['ic', 'mcu', 'avr', 'tqfp32', 'arduino']
        }
      ]
    },
    {
      id: 'connectors',
      name: 'Connectors',
      icon: <Plug size={16} />,
      color: '#FF6347',
      components: [
        {
          id: 'conn_header_2x5',
          name: '2x5 Pin Header',
          type: ComponentType.CONNECTOR,
          category: 'connectors',
          subcategory: 'headers',
          description: '2x5 Pin Through-Hole Header 2.54mm',
          footprint: 'Header_2x5_P2.54mm',
          package: 'TH',
          value: '2x5',
          pins: 10,
          symbol: 'J',
          manufacturer: 'Wurth',
          partNumber: '61201021621',
          tags: ['connector', 'header', 'through-hole', '2x5', '2.54mm']
        },
        {
          id: 'conn_usb_c',
          name: 'USB-C Connector',
          type: ComponentType.CONNECTOR,
          category: 'connectors',
          subcategory: 'usb',
          description: 'USB Type-C Receptacle SMD',
          footprint: 'USB_C_Receptacle',
          package: 'SMD',
          value: 'USB-C',
          pins: 24,
          symbol: 'J',
          manufacturer: 'Amphenol',
          partNumber: '12401610E4#2A',
          tags: ['connector', 'usb', 'usb-c', 'smd', 'receptacle']
        }
      ]
    },
    {
      id: 'leds',
      name: 'LEDs',
      icon: <Lightbulb size={16} />,
      color: '#FF0000',
      components: [
        {
          id: 'led_red_0805',
          name: 'Red LED',
          type: ComponentType.LED,
          category: 'leds',
          subcategory: 'standard',
          description: 'Red LED 2mA 2V 0805',
          footprint: '0805',
          package: '0805',
          value: 'Red',
          pins: 2,
          voltage: '2V',
          current: '2mA',
          symbol: 'D',
          manufacturer: 'Kingbright',
          partNumber: 'APT2012EC',
          tags: ['led', 'red', 'smd', '0805', 'indicator']
        },
        {
          id: 'led_blue_0603',
          name: 'Blue LED',
          type: ComponentType.LED,
          category: 'leds',
          subcategory: 'standard',
          description: 'Blue LED 2mA 3.2V 0603',
          footprint: '0603',
          package: '0603',
          value: 'Blue',
          pins: 2,
          voltage: '3.2V',
          current: '2mA',
          symbol: 'D',
          manufacturer: 'Osram',
          partNumber: 'LB Q39G-L2N2-35-1',
          tags: ['led', 'blue', 'smd', '0603', 'indicator']
        }
      ]
    }
  ], []);

  // Filter and sort components
  const filteredComponents = useMemo(() => {
    let allComponents: LibraryComponent[] = [];
    
    if (selectedCategory === 'all') {
      allComponents = componentLibrary.flatMap(cat => cat.components);
    } else {
      const category = componentLibrary.find(cat => cat.id === selectedCategory);
      allComponents = category ? category.components : [];
    }

    // Apply search filter
    if (searchTerm) {
      allComponents = allComponents.filter(comp =>
        comp.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        comp.description.toLowerCase().includes(searchTerm.toLowerCase()) ||
        comp.tags.some(tag => tag.toLowerCase().includes(searchTerm.toLowerCase())) ||
        comp.partNumber?.toLowerCase().includes(searchTerm.toLowerCase())
      );
    }

    // Apply sorting
    switch (sortBy) {
      case 'name':
        allComponents.sort((a, b) => a.name.localeCompare(b.name));
        break;
      case 'type':
        allComponents.sort((a, b) => a.type.localeCompare(b.type));
        break;
      case 'pins':
        allComponents.sort((a, b) => a.pins - b.pins);
        break;
      case 'recent':
        // Keep original order for recent
        break;
      default:
        break;
    }

    return allComponents;
  }, [componentLibrary, selectedCategory, searchTerm, sortBy]);

  // Handle category toggle
  const toggleCategory = useCallback((categoryId: string) => {
    setExpandedCategories(prev => {
      const newSet = new Set(prev);
      if (newSet.has(categoryId)) {
        newSet.delete(categoryId);
      } else {
        newSet.add(categoryId);
      }
      return newSet;
    });
  }, []);

  // Handle component drag start
  const handleDragStart = useCallback((component: LibraryComponent, event: React.DragEvent) => {
    event.dataTransfer.setData('application/json', JSON.stringify(component));
    event.dataTransfer.effectAllowed = 'copy';
    onComponentDragStart(component, event);
  }, [onComponentDragStart]);

  // Handle component click to add
  const handleComponentClick = useCallback((component: LibraryComponent) => {
    setSelectedComponent(component);
  }, []);

  // Handle add component
  const handleAddComponent = useCallback(() => {
    if (selectedComponent) {
      // Add at center of canvas
      onAddComponent(selectedComponent, { x: 100, y: 100 });
      setSelectedComponent(null);
    }
  }, [selectedComponent, onAddComponent]);

  // Get component icon
  const getComponentIcon = (type: ComponentType) => {
    const iconMap: Record<ComponentType, React.ReactNode> = {
      [ComponentType.RESISTOR]: <Zap size={14} />,
      [ComponentType.CAPACITOR]: <Radio size={14} />,
      [ComponentType.INDUCTOR]: <RotateCw size={14} />,
      [ComponentType.IC]: <Cpu size={14} />,
      [ComponentType.CONNECTOR]: <Plug size={14} />,
      [ComponentType.LED]: <Lightbulb size={14} />,
      [ComponentType.TRANSISTOR]: <Zap size={14} />,
      [ComponentType.DIODE]: <Zap size={14} />,
      [ComponentType.CRYSTAL]: <Radio size={14} />,
      [ComponentType.SWITCH]: <Grid3X3 size={14} />
    };
    return iconMap[type] || <Package size={14} />;
  };

  if (!isVisible) {
    return null;
  }

  return (
    <div className="component-library">
      <div className="library-header">
        <div className="library-title">
          <Package size={20} />
          <h2>Component Library</h2>
        </div>
        <button className="close-button" onClick={onClose} title="Close library">
          <X size={16} />
        </button>
      </div>

      <div className="library-controls">
        {/* Search */}
        <div className="search-box">
          <Search size={16} />
          <input
            type="text"
            placeholder="Search components..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
          />
        </div>

        {/* Filters and View Controls */}
        <div className="controls-row">
          <select
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value)}
            className="category-select"
          >
            <option value="all">All Categories</option>
            {componentLibrary.map(cat => (
              <option key={cat.id} value={cat.id}>{cat.name}</option>
            ))}
          </select>

          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as SortBy)}
            className="sort-select"
          >
            <option value="name">Sort by Name</option>
            <option value="type">Sort by Type</option>
            <option value="pins">Sort by Pins</option>
            <option value="recent">Recently Used</option>
          </select>

          <div className="view-toggle">
            <button
              className={`view-btn ${viewMode === 'grid' ? 'active' : ''}`}
              onClick={() => setViewMode('grid')}
              title="Grid view"
            >
              <Grid3X3 size={14} />
            </button>
            <button
              className={`view-btn ${viewMode === 'list' ? 'active' : ''}`}
              onClick={() => setViewMode('list')}
              title="List view"
            >
              <List size={14} />
            </button>
          </div>
        </div>
      </div>

      <div className="library-content">
        {/* Category Navigation */}
        <div className="categories-nav">
          {componentLibrary.map(category => (
            <div key={category.id} className="category-section">
              <button
                className={`category-header ${selectedCategory === category.id ? 'selected' : ''}`}
                onClick={() => {
                  setSelectedCategory(category.id);
                  toggleCategory(category.id);
                }}
              >
                <span className="category-icon" style={{ color: category.color }}>
                  {category.icon}
                </span>
                <span className="category-name">{category.name}</span>
                <span className="category-count">({category.components.length})</span>
                <span className="expand-icon">
                  {expandedCategories.has(category.id) ? 
                    <ChevronDown size={14} /> : 
                    <ChevronRight size={14} />
                  }
                </span>
              </button>

              {expandedCategories.has(category.id) && (
                <div className="category-components">
                  {category.components.slice(0, 3).map(component => (
                    <button
                      key={component.id}
                      className="quick-component"
                      onClick={() => handleComponentClick(component)}
                      draggable
                      onDragStart={(e) => handleDragStart(component, e)}
                      title={component.description}
                    >
                      <span className="component-icon">
                        {getComponentIcon(component.type)}
                      </span>
                      <span className="component-name">{component.value || component.name}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>

        {/* Components Grid/List */}
        <div className={`components-container ${viewMode}`}>
          {filteredComponents.map(component => (
            <div
              key={component.id}
              className={`component-item ${selectedComponent?.id === component.id ? 'selected' : ''}`}
              onClick={() => handleComponentClick(component)}
              draggable
              onDragStart={(e) => handleDragStart(component, e)}
            >
              <div className="component-preview">
                <div 
                  className="component-symbol"
                  style={{ backgroundColor: componentLibrary.find(c => c.id === component.category)?.color }}
                >
                  {getComponentIcon(component.type)}
                </div>
                <div className="component-info">
                  <h4 className="component-title">{component.name}</h4>
                  <p className="component-value">{component.value}</p>
                  <p className="component-package">{component.package}</p>
                </div>
              </div>
              
              <div className="component-details">
                <p className="component-description">{component.description}</p>
                <div className="component-specs">
                  <span className="spec">Pins: {component.pins}</span>
                  {component.voltage && <span className="spec">V: {component.voltage}</span>}
                  {component.current && <span className="spec">I: {component.current}</span>}
                  {component.power && <span className="spec">P: {component.power}</span>}
                </div>
                <div className="component-meta">
                  <span className="manufacturer">{component.manufacturer}</span>
                  <span className="part-number">{component.partNumber}</span>
                </div>
              </div>
            </div>
          ))}

          {filteredComponents.length === 0 && (
            <div className="no-components">
              <Package size={48} />
              <h3>No components found</h3>
              <p>Try adjusting your search or filters</p>
            </div>
          )}
        </div>
      </div>

      {/* Component Details Panel */}
      {selectedComponent && (
        <div className="component-details-panel">
          <div className="details-header">
            <h3>{selectedComponent.name}</h3>
            <button onClick={handleAddComponent} className="add-button" title="Add to PCB">
              <Plus size={16} />
              Add to PCB
            </button>
          </div>
          <div className="details-content">
            <p><strong>Description:</strong> {selectedComponent.description}</p>
            <p><strong>Package:</strong> {selectedComponent.package}</p>
            <p><strong>Pins:</strong> {selectedComponent.pins}</p>
            {selectedComponent.voltage && <p><strong>Voltage:</strong> {selectedComponent.voltage}</p>}
            {selectedComponent.current && <p><strong>Current:</strong> {selectedComponent.current}</p>}
            {selectedComponent.manufacturer && <p><strong>Manufacturer:</strong> {selectedComponent.manufacturer}</p>}
            {selectedComponent.partNumber && <p><strong>Part Number:</strong> {selectedComponent.partNumber}</p>}
          </div>
        </div>
      )}
    </div>
  );
};

export default ComponentLibrary;