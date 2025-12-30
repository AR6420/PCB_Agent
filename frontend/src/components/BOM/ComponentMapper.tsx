import React, { useState, useEffect, useMemo } from 'react';
import { 
  AlertTriangle, CheckCircle, Search, Filter, Edit3, Copy, 
  Package, MapPin, BookOpen, ExternalLink, Zap, RefreshCw,
  ChevronDown, ChevronUp, Layers, Grid, Settings
} from 'lucide-react';

import { BOMComponent, ComponentMapping as ImportedComponentMapping } from '../../types/bom';

// Extended BOM component for local validation
interface ExtendedBOMComponent extends BOMComponent {
  validation_status?: 'valid' | 'warning' | 'error';
  validation_issues?: string[];
}

interface FootprintLibrary {
  name: string;
  description: string;
  footprints: string[];
}

// Local component mapping interface for this mapper
interface LocalComponentMapping {
  original_reference: string;
  mapped_footprint: string;
  symbol_library: string;
  symbol_name: string;
  properties: Record<string, string>;
  confidence: number;
}

interface ComponentMapperProps {
  components: ExtendedBOMComponent[];
  onComponentsUpdated: (components: ExtendedBOMComponent[]) => void;
  onMappingComplete: (mappings: LocalComponentMapping[]) => void;
}

const ComponentMapper: React.FC<ComponentMapperProps> = ({
  components,
  onComponentsUpdated,
  onMappingComplete
}) => {
  const [editingComponent, setEditingComponent] = useState<ExtendedBOMComponent | null>(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [filterStatus, setFilterStatus] = useState<'all' | 'valid' | 'warning' | 'error'>('all');
  const [showBulkEdit, setShowBulkEdit] = useState(false);
  const [selectedComponents, setSelectedComponents] = useState<Set<string>>(new Set());
  const [expandedRows, setExpandedRows] = useState<Set<string>>(new Set());
  const [footprintSearch, setFootprintSearch] = useState('');
  const [mappings, setMappings] = useState<LocalComponentMapping[]>([]);

  // Mock footprint libraries (in real app, these would come from API or static data)
  const footprintLibraries: FootprintLibrary[] = [
    {
      name: 'Resistor_SMD',
      description: 'Surface Mount Resistors',
      footprints: [
        'R_0402_1005Metric',
        'R_0603_1608Metric', 
        'R_0805_2012Metric',
        'R_1206_3216Metric',
        'R_1210_3225Metric',
        'R_2010_5025Metric',
        'R_2512_6332Metric'
      ]
    },
    {
      name: 'Capacitor_SMD',
      description: 'Surface Mount Capacitors',
      footprints: [
        'C_0402_1005Metric',
        'C_0603_1608Metric',
        'C_0805_2012Metric',
        'C_1206_3216Metric',
        'C_1210_3225Metric',
        'C_1812_4532Metric'
      ]
    },
    {
      name: 'Package_QFP',
      description: 'Quad Flat Package ICs',
      footprints: [
        'LQFP-32_7x7mm_P0.8mm',
        'LQFP-48_7x7mm_P0.5mm',
        'LQFP-64_10x10mm_P0.5mm',
        'LQFP-100_14x14mm_P0.5mm',
        'TQFP-32_7x7mm_P0.8mm',
        'TQFP-44_10x10mm_P0.8mm'
      ]
    },
    {
      name: 'Package_DIP',
      description: 'Through-hole Dual Inline Package',
      footprints: [
        'DIP-8_W7.62mm',
        'DIP-14_W7.62mm',
        'DIP-16_W7.62mm',
        'DIP-18_W7.62mm',
        'DIP-20_W7.62mm',
        'DIP-28_W15.24mm'
      ]
    },
    {
      name: 'Connector_PinHeader',
      description: 'Pin Headers and Connectors',
      footprints: [
        'PinHeader_1x02_P2.54mm_Vertical',
        'PinHeader_1x03_P2.54mm_Vertical',
        'PinHeader_1x04_P2.54mm_Vertical',
        'PinHeader_2x03_P2.54mm_Vertical',
        'PinHeader_2x04_P2.54mm_Vertical',
        'PinHeader_2x05_P2.54mm_Vertical'
      ]
    }
  ];

  // Get all available footprints
  const allFootprints = useMemo(() => {
    return footprintLibraries.flatMap(lib => 
      lib.footprints.map(fp => ({
        name: fp,
        library: lib.name,
        full_name: `${lib.name}:${fp}`
      }))
    );
  }, []);

  // Filter footprints based on search
  const filteredFootprints = useMemo(() => {
    if (!footprintSearch) return allFootprints;
    const term = footprintSearch.toLowerCase();
    return allFootprints.filter(fp => 
      fp.name.toLowerCase().includes(term) ||
      fp.library.toLowerCase().includes(term)
    );
  }, [allFootprints, footprintSearch]);

  // Auto-validate components
  useEffect(() => {
    const validatedComponents = components.map(comp => {
      const issues: string[] = [];
      let status: 'valid' | 'warning' | 'error' = 'valid';

      // Check reference format
      if (!/^[A-Z]+\d+$/.test(comp.reference)) {
        issues.push('Invalid reference format');
        status = 'error';
      }

      // Check required fields
      if (!comp.value) {
        issues.push('Missing component value');
        status = 'error';
      }

      if (!comp.footprint) {
        issues.push('Missing footprint');
        status = 'error';
      } else {
        // Check if footprint exists in libraries
        const footprintExists = allFootprints.some(fp => 
          fp.full_name === comp.footprint || fp.name === comp.footprint
        );
        if (!footprintExists) {
          issues.push('Unknown footprint - may need mapping');
          status = status === 'error' ? 'error' : 'warning';
        }
      }

      // Check for missing optional but important fields
      if (!comp.manufacturer && status === 'valid') {
        issues.push('Missing manufacturer information');
        status = 'warning';
      }

      return {
        ...comp,
        validation_status: status,
        validation_issues: issues
      };
    });

    if (JSON.stringify(validatedComponents) !== JSON.stringify(components)) {
      onComponentsUpdated(validatedComponents);
    }
  }, [components, allFootprints, onComponentsUpdated]);

  // Filter components
  const filteredComponents = useMemo(() => {
    let filtered = components;

    // Filter by search term
    if (searchTerm) {
      const term = searchTerm.toLowerCase();
      filtered = filtered.filter(comp =>
        comp.reference.toLowerCase().includes(term) ||
        comp.value.toLowerCase().includes(term) ||
        comp.footprint.toLowerCase().includes(term) ||
        (comp.manufacturer || '').toLowerCase().includes(term)
      );
    }

    // Filter by validation status
    if (filterStatus !== 'all') {
      filtered = filtered.filter(comp => comp.validation_status === filterStatus);
    }

    return filtered;
  }, [components, searchTerm, filterStatus]);

  // Component statistics
  const stats = useMemo(() => {
    const total = components.length;
    const valid = components.filter(c => c.validation_status === 'valid').length;
    const warnings = components.filter(c => c.validation_status === 'warning').length;
    const errors = components.filter(c => c.validation_status === 'error').length;

    return { total, valid, warnings, errors };
  }, [components]);

  const getStatusIcon = (status?: string) => {
    switch (status) {
      case 'valid':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'warning':
        return <AlertTriangle className="w-4 h-4 text-yellow-500" />;
      case 'error':
        return <AlertTriangle className="w-4 h-4 text-red-500" />;
      default:
        return <AlertTriangle className="w-4 h-4 text-gray-400" />;
    }
  };

  const getStatusColor = (status?: string) => {
    switch (status) {
      case 'valid':
        return 'bg-green-50 border-green-200';
      case 'warning':
        return 'bg-yellow-50 border-yellow-200';
      case 'error':
        return 'bg-red-50 border-red-200';
      default:
        return 'bg-gray-50 border-gray-200';
    }
  };

  const toggleRowExpansion = (reference: string) => {
    const newExpanded = new Set(expandedRows);
    if (newExpanded.has(reference)) {
      newExpanded.delete(reference);
    } else {
      newExpanded.add(reference);
    }
    setExpandedRows(newExpanded);
  };

  const updateComponent = (reference: string, updates: Partial<ExtendedBOMComponent>) => {
    const updatedComponents = components.map(comp =>
      comp.reference === reference ? { ...comp, ...updates } : comp
    );
    onComponentsUpdated(updatedComponents);
  };

  const suggestFootprint = (component: ExtendedBOMComponent): string[] => {
    const refType = component.reference.replace(/\d+$/, '');
    const value = component.value.toLowerCase();
    
    const suggestions: string[] = [];

    switch (refType) {
      case 'R':
        if (value.includes('smd') || value.includes('chip')) {
          suggestions.push('Resistor_SMD:R_0805_2012Metric', 'Resistor_SMD:R_0603_1608Metric');
        } else {
          suggestions.push('Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal');
        }
        break;
      case 'C':
        if (value.includes('smd') || value.includes('chip')) {
          suggestions.push('Capacitor_SMD:C_0805_2012Metric', 'Capacitor_SMD:C_0603_1608Metric');
        } else {
          suggestions.push('Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm');
        }
        break;
      case 'U':
      case 'IC':
        if (value.includes('qfp')) {
          suggestions.push('Package_QFP:LQFP-32_7x7mm_P0.8mm', 'Package_QFP:TQFP-32_7x7mm_P0.8mm');
        } else {
          suggestions.push('Package_DIP:DIP-8_W7.62mm', 'Package_DIP:DIP-14_W7.62mm');
        }
        break;
      case 'J':
        suggestions.push('Connector_PinHeader:PinHeader_1x02_P2.54mm_Vertical');
        break;
    }

    return suggestions;
  };

  const applyBulkEdit = (field: keyof ExtendedBOMComponent, value: string) => {
    const updatedComponents = components.map(comp => 
      selectedComponents.has(comp.reference) 
        ? { ...comp, [field]: value }
        : comp
    );
    onComponentsUpdated(updatedComponents);
    setSelectedComponents(new Set());
    setShowBulkEdit(false);
  };

  const autoMapFootprints = () => {
    const newMappings: LocalComponentMapping[] = [];
    
    components.forEach(comp => {
      const suggestions = suggestFootprint(comp);
      if (suggestions.length > 0) {
        newMappings.push({
          original_reference: comp.reference,
          mapped_footprint: suggestions[0],
          symbol_library: 'Device',
          symbol_name: comp.reference.replace(/\d+$/, ''),
          properties: {
            Reference: comp.reference,
            Value: comp.value,
            Footprint: suggestions[0],
            Manufacturer: comp.manufacturer || '',
            MPN: comp.part_number || ''
          },
          confidence: 0.8
        });
      }
    });

    setMappings(newMappings);
    onMappingComplete(newMappings);
  };

  return (
    <div className="space-y-6">
      {/* Header and Statistics */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
            <MapPin className="w-5 h-5" />
            Component Mapping & Validation
          </h3>
          
          <button
            onClick={autoMapFootprints}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
          >
            <Zap className="w-4 h-4" />
            Auto-Map Footprints
          </button>
        </div>

        {/* Statistics */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <div className="text-center p-3 bg-gray-50 rounded-lg">
            <div className="text-2xl font-bold text-gray-900">{stats.total}</div>
            <div className="text-sm text-gray-600">Total Components</div>
          </div>
          <div className="text-center p-3 bg-green-50 rounded-lg">
            <div className="text-2xl font-bold text-green-600">{stats.valid}</div>
            <div className="text-sm text-green-600">Valid</div>
          </div>
          <div className="text-center p-3 bg-yellow-50 rounded-lg">
            <div className="text-2xl font-bold text-yellow-600">{stats.warnings}</div>
            <div className="text-sm text-yellow-600">Warnings</div>
          </div>
          <div className="text-center p-3 bg-red-50 rounded-lg">
            <div className="text-2xl font-bold text-red-600">{stats.errors}</div>
            <div className="text-sm text-red-600">Errors</div>
          </div>
        </div>

        {/* Filters */}
        <div className="flex flex-wrap items-center gap-4">
          <div className="relative flex-1 min-w-64">
            <Search className="w-4 h-4 absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search components..."
              className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            />
          </div>

          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value as any)}
            className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          >
            <option value="all">All Status</option>
            <option value="valid">Valid Only</option>
            <option value="warning">Warnings</option>
            <option value="error">Errors</option>
          </select>

          {selectedComponents.size > 0 && (
            <button
              onClick={() => setShowBulkEdit(true)}
              className="flex items-center gap-2 px-3 py-2 bg-purple-100 text-purple-700 rounded-lg hover:bg-purple-200"
            >
              <Edit3 className="w-4 h-4" />
              Bulk Edit ({selectedComponents.size})
            </button>
          )}
        </div>
      </div>

      {/* Component List */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="w-8 px-3 py-3">
                  <input
                    type="checkbox"
                    onChange={(e) => {
                      if (e.target.checked) {
                        setSelectedComponents(new Set(filteredComponents.map(c => c.reference)));
                      } else {
                        setSelectedComponents(new Set());
                      }
                    }}
                    className="w-4 h-4 text-blue-600 border-gray-300 rounded"
                  />
                </th>
                <th className="px-3 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Status</th>
                <th className="px-3 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Reference</th>
                <th className="px-3 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Value</th>
                <th className="px-3 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Footprint</th>
                <th className="px-3 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Manufacturer</th>
                <th className="px-3 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">Actions</th>
              </tr>
            </thead>
            <tbody className="bg-white divide-y divide-gray-200">
              {filteredComponents.map((component) => (
                <React.Fragment key={component.reference}>
                  <tr className={`hover:bg-gray-50 ${getStatusColor(component.validation_status)}`}>
                    <td className="px-3 py-4">
                      <input
                        type="checkbox"
                        checked={selectedComponents.has(component.reference)}
                        onChange={(e) => {
                          const newSelected = new Set(selectedComponents);
                          if (e.target.checked) {
                            newSelected.add(component.reference);
                          } else {
                            newSelected.delete(component.reference);
                          }
                          setSelectedComponents(newSelected);
                        }}
                        className="w-4 h-4 text-blue-600 border-gray-300 rounded"
                      />
                    </td>
                    <td className="px-3 py-4">
                      <div className="flex items-center gap-2">
                        {getStatusIcon(component.validation_status)}
                        <button
                          onClick={() => toggleRowExpansion(component.reference)}
                          className="text-gray-400 hover:text-gray-600"
                        >
                          {expandedRows.has(component.reference) ? 
                            <ChevronUp className="w-4 h-4" /> : 
                            <ChevronDown className="w-4 h-4" />
                          }
                        </button>
                      </div>
                    </td>
                    <td className="px-3 py-4 text-sm font-medium text-gray-900">{component.reference}</td>
                    <td className="px-3 py-4 text-sm text-gray-600">{component.value}</td>
                    <td className="px-3 py-4 text-sm text-gray-600 max-w-xs truncate">{component.footprint}</td>
                    <td className="px-3 py-4 text-sm text-gray-600">{component.manufacturer || '-'}</td>
                    <td className="px-3 py-4">
                      <button
                        onClick={() => setEditingComponent(component)}
                        className="flex items-center gap-1 px-2 py-1 text-xs bg-blue-100 text-blue-700 rounded hover:bg-blue-200"
                      >
                        <Edit3 className="w-3 h-3" />
                        Edit
                      </button>
                    </td>
                  </tr>
                  
                  {/* Expanded Row Details */}
                  {expandedRows.has(component.reference) && (
                    <tr className="bg-gray-50">
                      <td colSpan={7} className="px-6 py-4">
                        <div className="space-y-3">
                          {/* Validation Issues */}
                          {component.validation_issues && component.validation_issues.length > 0 && (
                            <div>
                              <h5 className="font-medium text-red-900 mb-1">Issues:</h5>
                              <ul className="list-disc list-inside text-sm text-red-800 space-y-1">
                                {component.validation_issues.map((issue, index) => (
                                  <li key={index}>{issue}</li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {/* Suggested Footprints */}
                          {component.validation_status !== 'valid' && (
                            <div>
                              <h5 className="font-medium text-gray-900 mb-2">Suggested Footprints:</h5>
                              <div className="flex flex-wrap gap-2">
                                {suggestFootprint(component).map((suggestion, index) => (
                                  <button
                                    key={index}
                                    onClick={() => updateComponent(component.reference, { footprint: suggestion })}
                                    className="px-3 py-1 text-xs bg-green-100 text-green-700 rounded hover:bg-green-200"
                                  >
                                    {suggestion}
                                  </button>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* Component Details */}
                          <div className="grid md:grid-cols-2 gap-4 text-sm">
                            <div>
                              <strong>Part Number:</strong> {component.part_number || 'Not specified'}
                            </div>
                            <div>
                              <strong>Quantity:</strong> {component.quantity}
                            </div>
                            <div className="md:col-span-2">
                              <strong>Description:</strong> {component.description || 'Not specified'}
                            </div>
                            {component.datasheet && (
                              <div className="md:col-span-2">
                                <strong>Datasheet:</strong>{' '}
                                <a 
                                  href={component.datasheet} 
                                  target="_blank" 
                                  rel="noopener noreferrer"
                                  className="text-blue-600 hover:text-blue-700 inline-flex items-center gap-1"
                                >
                                  View <ExternalLink className="w-3 h-3" />
                                </a>
                              </div>
                            )}
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Component Editor Modal */}
      {editingComponent && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg shadow-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto">
            <div className="p-6">
              <div className="flex items-center justify-between mb-6">
                <h3 className="text-lg font-semibold text-gray-900">
                  Edit Component: {editingComponent.reference}
                </h3>
                <button
                  onClick={() => setEditingComponent(null)}
                  className="text-gray-400 hover:text-gray-600"
                >
                  ×
                </button>
              </div>

              <div className="space-y-4">
                {/* Basic Properties */}
                <div className="grid md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Reference</label>
                    <input
                      type="text"
                      value={editingComponent.reference}
                      onChange={(e) => setEditingComponent({...editingComponent, reference: e.target.value})}
                      className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Value</label>
                    <input
                      type="text"
                      value={editingComponent.value}
                      onChange={(e) => setEditingComponent({...editingComponent, value: e.target.value})}
                      className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                    />
                  </div>
                </div>

                {/* Footprint Selection */}
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Footprint</label>
                  <div className="space-y-2">
                    <div className="relative">
                      <Search className="w-4 h-4 absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" />
                      <input
                        type="text"
                        value={footprintSearch}
                        onChange={(e) => setFootprintSearch(e.target.value)}
                        placeholder="Search footprints..."
                        className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg text-sm"
                      />
                    </div>
                    
                    <div className="max-h-32 overflow-y-auto border border-gray-200 rounded-lg">
                      {filteredFootprints.slice(0, 10).map((fp, index) => (
                        <button
                          key={index}
                          onClick={() => {
                            setEditingComponent({...editingComponent, footprint: fp.full_name});
                            setFootprintSearch('');
                          }}
                          className="w-full text-left px-3 py-2 hover:bg-gray-50 border-b border-gray-100 last:border-b-0"
                        >
                          <div className="font-medium text-sm">{fp.name}</div>
                          <div className="text-xs text-gray-500">{fp.library}</div>
                        </button>
                      ))}
                    </div>
                    
                    <input
                      type="text"
                      value={editingComponent.footprint}
                      onChange={(e) => setEditingComponent({...editingComponent, footprint: e.target.value})}
                      className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                      placeholder="Or enter footprint manually"
                    />
                  </div>
                </div>

                {/* Additional Properties */}
                <div className="grid md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Manufacturer</label>
                    <input
                      type="text"
                      value={editingComponent.manufacturer}
                      onChange={(e) => setEditingComponent({...editingComponent, manufacturer: e.target.value})}
                      className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-gray-700 mb-1">Part Number</label>
                    <input
                      type="text"
                      value={editingComponent.part_number}
                      onChange={(e) => setEditingComponent({...editingComponent, part_number: e.target.value})}
                      className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
                  <textarea
                    value={editingComponent.description}
                    onChange={(e) => setEditingComponent({...editingComponent, description: e.target.value})}
                    rows={2}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">Datasheet URL</label>
                  <input
                    type="url"
                    value={editingComponent.datasheet}
                    onChange={(e) => setEditingComponent({...editingComponent, datasheet: e.target.value})}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-3 mt-6">
                <button
                  onClick={() => setEditingComponent(null)}
                  className="px-4 py-2 text-sm text-gray-600 border border-gray-300 rounded-lg hover:bg-gray-50"
                >
                  Cancel
                </button>
                <button
                  onClick={() => {
                    updateComponent(editingComponent.reference, editingComponent);
                    setEditingComponent(null);
                  }}
                  className="px-4 py-2 text-sm bg-blue-600 text-white rounded-lg hover:bg-blue-700"
                >
                  Save Changes
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Bulk Edit Modal */}
      {showBulkEdit && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className="bg-white rounded-lg shadow-2xl w-full max-w-lg">
            <div className="p-6">
              <h3 className="text-lg font-semibold text-gray-900 mb-4">
                Bulk Edit {selectedComponents.size} Components
              </h3>
              
              <div className="space-y-4">
                <button
                  onClick={() => {
                    const manufacturer = prompt('Enter manufacturer name:');
                    if (manufacturer) applyBulkEdit('manufacturer', manufacturer);
                  }}
                  className="w-full text-left p-3 border border-gray-200 rounded-lg hover:bg-gray-50"
                >
                  Set Manufacturer
                </button>
                
                <button
                  onClick={() => {
                    const footprint = prompt('Enter footprint:');
                    if (footprint) applyBulkEdit('footprint', footprint);
                  }}
                  className="w-full text-left p-3 border border-gray-200 rounded-lg hover:bg-gray-50"
                >
                  Set Footprint
                </button>
              </div>

              <div className="flex justify-end gap-3 mt-6">
                <button
                  onClick={() => setShowBulkEdit(false)}
                  className="px-4 py-2 text-sm text-gray-600 border border-gray-300 rounded-lg hover:bg-gray-50"
                >
                  Cancel
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ComponentMapper;