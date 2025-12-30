import React, { useState, useEffect, useRef } from 'react';
import {
  Search, Filter, ArrowRight, Save, RotateCcw, Upload, Download, 
  Zap, Package, GripVertical, Check, X, AlertTriangle, Info,
  ChevronDown, ChevronRight, Eye, Settings, RefreshCw
} from 'lucide-react';
import ComponentBrowser from './ComponentBrowser';

// Component interfaces
interface BOMComponent {
  reference: string;
  value: string;
  footprint?: string;
  description?: string;
  manufacturer?: string;
  partNumber?: string;
  quantity: number;
}

interface Symbol {
  name: string;
  library_name: string;
  category: string;
  description?: string;
  reference?: string;
  value?: string;
  footprint?: string;
  keywords?: string[];
  pins: any[];
  graphics?: any[];
  properties?: any[];
}

interface Footprint {
  name: string;
  library_name: string;
  category: string;
  description?: string;
  keywords?: string[];
  tags?: string[];
  pads: any[];
  graphics?: any[];
  dimensions?: {
    width: number;
    height: number;
  };
}

interface ComponentMapping {
  id: string;
  bomComponent: BOMComponent;
  symbol?: Symbol;
  footprint?: Footprint;
  confidence: number;
  status: 'unmapped' | 'partial' | 'complete' | 'validated';
  notes?: string;
  locked?: boolean;
}

interface ComponentMapperProps {
  bomComponents: BOMComponent[];
  onMappingsChange?: (mappings: ComponentMapping[]) => void;
  onSave?: (mappings: ComponentMapping[]) => void;
  existingMappings?: ComponentMapping[];
  className?: string;
}

const ComponentMapper: React.FC<ComponentMapperProps> = ({
  bomComponents,
  onMappingsChange,
  onSave,
  existingMappings = [],
  className = ''
}) => {
  const [mappings, setMappings] = useState<ComponentMapping[]>([]);
  const [selectedMapping, setSelectedMapping] = useState<ComponentMapping | null>(null);
  const [showBrowser, setShowBrowser] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [filterStatus, setFilterStatus] = useState<string>('all');
  const [draggedMapping, setDraggedMapping] = useState<ComponentMapping | null>(null);
  const [dropZone, setDropZone] = useState<'symbol' | 'footprint' | null>(null);
  const [bulkMode, setBulkMode] = useState(false);
  const [selectedMappings, setSelectedMappings] = useState<Set<string>>(new Set());
  const [autoSearch, setAutoSearch] = useState(true);
  const [showSettings, setShowSettings] = useState(false);
  const [saveStatus, setSaveStatus] = useState<'idle' | 'saving' | 'saved' | 'error'>('idle');

  const dropRef = useRef<HTMLDivElement>(null);

  // Initialize mappings from BOM components
  useEffect(() => {
    const initialMappings: ComponentMapping[] = bomComponents.map((component, index) => {
      const existingMapping = existingMappings.find(m => m.bomComponent.reference === component.reference);
      
      return existingMapping || {
        id: `mapping-${index}`,
        bomComponent: component,
        confidence: 0,
        status: 'unmapped'
      };
    });

    setMappings(initialMappings);
  }, [bomComponents, existingMappings]);

  // Auto-search for components when enabled
  useEffect(() => {
    if (autoSearch && mappings.length > 0) {
      performBulkSearch();
    }
  }, [autoSearch, mappings.length]);

  // Notify parent of mapping changes
  useEffect(() => {
    onMappingsChange?.(mappings);
  }, [mappings, onMappingsChange]);

  const performBulkSearch = async () => {
    try {
      const response = await fetch('/api/v1/library/bom/match', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          components: bomComponents
        }),
      });

      if (response.ok) {
        const data = await response.json();
        
        setMappings(prev => prev.map(mapping => {
          const apiMapping = data.mappings?.find((m: any) => 
            m.bom_component.reference === mapping.bomComponent.reference
          );
          
          if (apiMapping) {
            return {
              ...mapping,
              symbol: apiMapping.symbol,
              footprint: apiMapping.footprint,
              confidence: apiMapping.confidence.overall,
              status: apiMapping.symbol && apiMapping.footprint ? 'complete' : 
                      apiMapping.symbol || apiMapping.footprint ? 'partial' : 'unmapped'
            };
          }
          
          return mapping;
        }));
      }
    } catch (error) {
      console.error('Bulk search failed:', error);
    }
  };

  const updateMapping = (mappingId: string, updates: Partial<ComponentMapping>) => {
    setMappings(prev => prev.map(mapping => 
      mapping.id === mappingId 
        ? { ...mapping, ...updates }
        : mapping
    ));
  };

  const assignSymbol = (mappingId: string, symbol: Symbol) => {
    updateMapping(mappingId, {
      symbol,
      confidence: Math.max(0.7, mappings.find(m => m.id === mappingId)?.confidence || 0),
      status: mappings.find(m => m.id === mappingId)?.footprint ? 'complete' : 'partial'
    });
  };

  const assignFootprint = (mappingId: string, footprint: Footprint) => {
    updateMapping(mappingId, {
      footprint,
      confidence: Math.max(0.7, mappings.find(m => m.id === mappingId)?.confidence || 0),
      status: mappings.find(m => m.id === mappingId)?.symbol ? 'complete' : 'partial'
    });
  };

  const clearMapping = (mappingId: string, type: 'symbol' | 'footprint' | 'both') => {
    const mapping = mappings.find(m => m.id === mappingId);
    if (!mapping) return;

    const updates: Partial<ComponentMapping> = {};
    
    if (type === 'symbol' || type === 'both') {
      updates.symbol = undefined;
    }
    if (type === 'footprint' || type === 'both') {
      updates.footprint = undefined;
    }

    if (type === 'both') {
      updates.status = 'unmapped';
      updates.confidence = 0;
    } else {
      updates.status = (type === 'symbol' && mapping.footprint) || (type === 'footprint' && mapping.symbol) 
        ? 'partial' : 'unmapped';
    }

    updateMapping(mappingId, updates);
  };

  const toggleMappingSelection = (mappingId: string) => {
    setSelectedMappings(prev => {
      const newSet = new Set(prev);
      if (newSet.has(mappingId)) {
        newSet.delete(mappingId);
      } else {
        newSet.add(mappingId);
      }
      return newSet;
    });
  };

  const handleBulkOperation = (operation: 'clear' | 'search' | 'validate') => {
    const selectedIds = Array.from(selectedMappings);
    
    switch (operation) {
      case 'clear':
        selectedIds.forEach(id => clearMapping(id, 'both'));
        break;
      case 'search':
        // Re-search selected components
        performBulkSearch();
        break;
      case 'validate':
        selectedIds.forEach(id => {
          const mapping = mappings.find(m => m.id === id);
          if (mapping && mapping.symbol && mapping.footprint) {
            updateMapping(id, { status: 'validated' });
          }
        });
        break;
    }
    
    setSelectedMappings(new Set());
  };

  const handleSave = async () => {
    setSaveStatus('saving');
    try {
      await onSave?.(mappings);
      setSaveStatus('saved');
      setTimeout(() => setSaveStatus('idle'), 2000);
    } catch (error) {
      setSaveStatus('error');
      setTimeout(() => setSaveStatus('idle'), 3000);
    }
  };

  const handleDragStart = (mapping: ComponentMapping) => {
    setDraggedMapping(mapping);
  };

  const handleDragOver = (e: React.DragEvent, zone: 'symbol' | 'footprint') => {
    e.preventDefault();
    setDropZone(zone);
  };

  const handleDragLeave = () => {
    setDropZone(null);
  };

  const handleDrop = (e: React.DragEvent, zone: 'symbol' | 'footprint') => {
    e.preventDefault();
    setDropZone(null);
    
    // This would be used for drag-and-drop from external sources
    // For now, we'll use the component browser for assignment
  };

  const filteredMappings = mappings.filter(mapping => {
    const matchesSearch = !searchQuery || 
      mapping.bomComponent.reference.toLowerCase().includes(searchQuery.toLowerCase()) ||
      mapping.bomComponent.value.toLowerCase().includes(searchQuery.toLowerCase()) ||
      mapping.bomComponent.description?.toLowerCase().includes(searchQuery.toLowerCase());

    const matchesFilter = filterStatus === 'all' || mapping.status === filterStatus;

    return matchesSearch && matchesFilter;
  });

  const getStatusIcon = (status: ComponentMapping['status']) => {
    switch (status) {
      case 'complete':
        return <Check className="w-4 h-4 text-green-600" />;
      case 'partial':
        return <AlertTriangle className="w-4 h-4 text-yellow-600" />;
      case 'validated':
        return <Check className="w-4 h-4 text-blue-600" />;
      default:
        return <X className="w-4 h-4 text-red-600" />;
    }
  };

  const getStatusColor = (status: ComponentMapping['status']) => {
    switch (status) {
      case 'complete':
        return 'bg-green-50 border-green-200';
      case 'partial':
        return 'bg-yellow-50 border-yellow-200';
      case 'validated':
        return 'bg-blue-50 border-blue-200';
      default:
        return 'bg-red-50 border-red-200';
    }
  };

  const getConfidenceColor = (confidence: number) => {
    if (confidence >= 0.8) return 'text-green-600 bg-green-100';
    if (confidence >= 0.6) return 'text-yellow-600 bg-yellow-100';
    if (confidence >= 0.4) return 'text-orange-600 bg-orange-100';
    return 'text-red-600 bg-red-100';
  };

  return (
    <div className={`bg-white rounded-lg shadow-lg ${className}`}>
      {/* Header */}
      <div className="border-b p-4">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-semibold">Component Mapping</h2>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setShowSettings(!showSettings)}
              className="p-2 text-gray-500 hover:text-gray-700 rounded"
            >
              <Settings className="w-4 h-4" />
            </button>
            <button
              onClick={() => setBulkMode(!bulkMode)}
              className={`px-3 py-1 rounded text-sm font-medium transition-colors ${
                bulkMode ? 'bg-blue-100 text-blue-700' : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
              }`}
            >
              Bulk Mode
            </button>
            <button
              onClick={handleSave}
              disabled={saveStatus === 'saving'}
              className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
            >
              {saveStatus === 'saving' ? (
                <RefreshCw className="w-4 h-4 animate-spin" />
              ) : (
                <Save className="w-4 h-4" />
              )}
              {saveStatus === 'saving' ? 'Saving...' : saveStatus === 'saved' ? 'Saved' : 'Save'}
            </button>
          </div>
        </div>

        {/* Search and Filters */}
        <div className="flex items-center gap-4 mb-4">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              type="text"
              placeholder="Search components..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            />
          </div>
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            className="border border-gray-300 rounded-lg px-3 py-2"
          >
            <option value="all">All Status</option>
            <option value="unmapped">Unmapped</option>
            <option value="partial">Partial</option>
            <option value="complete">Complete</option>
            <option value="validated">Validated</option>
          </select>
        </div>

        {/* Settings Panel */}
        {showSettings && (
          <div className="border border-gray-200 rounded-lg p-4 mb-4 bg-gray-50">
            <h3 className="font-medium mb-3">Mapping Settings</h3>
            <div className="flex items-center gap-6">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={autoSearch}
                  onChange={(e) => setAutoSearch(e.target.checked)}
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                />
                <span className="text-sm">Auto-search on load</span>
              </label>
              <button
                onClick={performBulkSearch}
                className="flex items-center gap-2 px-3 py-1 bg-blue-600 text-white rounded text-sm hover:bg-blue-700 transition-colors"
              >
                <RefreshCw className="w-4 h-4" />
                Re-search All
              </button>
            </div>
          </div>
        )}

        {/* Bulk Operations */}
        {bulkMode && selectedMappings.size > 0 && (
          <div className="flex items-center gap-2 p-3 bg-blue-50 border border-blue-200 rounded-lg">
            <span className="text-sm text-blue-700">
              {selectedMappings.size} component{selectedMappings.size !== 1 ? 's' : ''} selected
            </span>
            <div className="flex items-center gap-2 ml-auto">
              <button
                onClick={() => handleBulkOperation('search')}
                className="px-3 py-1 bg-blue-600 text-white rounded text-sm hover:bg-blue-700 transition-colors"
              >
                Search
              </button>
              <button
                onClick={() => handleBulkOperation('validate')}
                className="px-3 py-1 bg-green-600 text-white rounded text-sm hover:bg-green-700 transition-colors"
              >
                Validate
              </button>
              <button
                onClick={() => handleBulkOperation('clear')}
                className="px-3 py-1 bg-red-600 text-white rounded text-sm hover:bg-red-700 transition-colors"
              >
                Clear
              </button>
            </div>
          </div>
        )}

        {/* Statistics */}
        <div className="flex items-center gap-6 text-sm text-gray-600">
          <span>Total: {mappings.length}</span>
          <span>Complete: {mappings.filter(m => m.status === 'complete').length}</span>
          <span>Partial: {mappings.filter(m => m.status === 'partial').length}</span>
          <span>Unmapped: {mappings.filter(m => m.status === 'unmapped').length}</span>
          <span>Progress: {((mappings.filter(m => m.status === 'complete').length / mappings.length) * 100).toFixed(1)}%</span>
        </div>
      </div>

      {/* Mapping List */}
      <div className="flex-1 overflow-hidden">
        <div className="h-full overflow-y-auto">
          <div className="space-y-2 p-4">
            {filteredMappings.map((mapping) => (
              <div
                key={mapping.id}
                className={`border rounded-lg p-4 transition-all ${getStatusColor(mapping.status)} ${
                  selectedMapping?.id === mapping.id ? 'ring-2 ring-blue-500' : ''
                }`}
                draggable={bulkMode}
                onDragStart={() => handleDragStart(mapping)}
              >
                <div className="flex items-center gap-4">
                  {/* Selection Checkbox (Bulk Mode) */}
                  {bulkMode && (
                    <input
                      type="checkbox"
                      checked={selectedMappings.has(mapping.id)}
                      onChange={() => toggleMappingSelection(mapping.id)}
                      className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                    />
                  )}

                  {/* Drag Handle */}
                  {bulkMode && (
                    <GripVertical className="w-4 h-4 text-gray-400 cursor-move" />
                  )}

                  {/* Status Icon */}
                  <div className="flex items-center gap-2">
                    {getStatusIcon(mapping.status)}
                    <span className={`px-2 py-1 rounded text-xs font-medium ${getConfidenceColor(mapping.confidence)}`}>
                      {(mapping.confidence * 100).toFixed(0)}%
                    </span>
                  </div>

                  {/* BOM Component Info */}
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="font-medium">{mapping.bomComponent.reference}</span>
                      <span className="text-gray-600">{mapping.bomComponent.value}</span>
                      {mapping.bomComponent.quantity > 1 && (
                        <span className="bg-gray-200 text-gray-700 px-2 py-1 rounded text-xs">
                          Qty: {mapping.bomComponent.quantity}
                        </span>
                      )}
                    </div>
                    {mapping.bomComponent.description && (
                      <div className="text-sm text-gray-600">{mapping.bomComponent.description}</div>
                    )}
                  </div>

                  <ArrowRight className="w-4 h-4 text-gray-400" />

                  {/* Symbol Assignment */}
                  <div
                    className={`flex items-center gap-2 p-2 border rounded transition-all ${
                      dropZone === 'symbol' ? 'border-blue-500 bg-blue-50' : 'border-gray-200'
                    }`}
                    onDragOver={(e) => handleDragOver(e, 'symbol')}
                    onDragLeave={handleDragLeave}
                    onDrop={(e) => handleDrop(e, 'symbol')}
                  >
                    <Zap className="w-4 h-4 text-blue-600" />
                    {mapping.symbol ? (
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium">{mapping.symbol.name}</span>
                        <button
                          onClick={() => clearMapping(mapping.id, 'symbol')}
                          className="text-red-500 hover:text-red-700"
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </div>
                    ) : (
                      <span className="text-gray-500 text-sm">No symbol</span>
                    )}
                  </div>

                  {/* Footprint Assignment */}
                  <div
                    className={`flex items-center gap-2 p-2 border rounded transition-all ${
                      dropZone === 'footprint' ? 'border-green-500 bg-green-50' : 'border-gray-200'
                    }`}
                    onDragOver={(e) => handleDragOver(e, 'footprint')}
                    onDragLeave={handleDragLeave}
                    onDrop={(e) => handleDrop(e, 'footprint')}
                  >
                    <Package className="w-4 h-4 text-green-600" />
                    {mapping.footprint ? (
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-medium">{mapping.footprint.name}</span>
                        <button
                          onClick={() => clearMapping(mapping.id, 'footprint')}
                          className="text-red-500 hover:text-red-700"
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </div>
                    ) : (
                      <span className="text-gray-500 text-sm">No footprint</span>
                    )}
                  </div>

                  {/* Actions */}
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => {
                        setSelectedMapping(mapping);
                        setShowBrowser(true);
                      }}
                      className="p-2 text-gray-500 hover:text-gray-700 rounded"
                      title="Search components"
                    >
                      <Search className="w-4 h-4" />
                    </button>
                    <button
                      onClick={() => {
                        setSelectedMapping(mapping);
                        // Show component details
                      }}
                      className="p-2 text-gray-500 hover:text-gray-700 rounded"
                      title="View details"
                    >
                      <Eye className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {/* Notes */}
                {mapping.notes && (
                  <div className="mt-2 p-2 bg-gray-100 rounded text-sm text-gray-700">
                    <Info className="w-4 h-4 inline mr-1" />
                    {mapping.notes}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Component Browser Modal */}
      {showBrowser && selectedMapping && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl w-full max-w-6xl m-4 h-5/6 flex flex-col">
            <div className="flex items-center justify-between p-4 border-b">
              <h3 className="text-lg font-semibold">
                Search Components for {selectedMapping.bomComponent.reference}
              </h3>
              <button
                onClick={() => setShowBrowser(false)}
                className="text-gray-400 hover:text-gray-600"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="flex-1 overflow-hidden">
              <ComponentBrowser
                onSymbolSelect={(symbol) => {
                  assignSymbol(selectedMapping.id, symbol);
                }}
                onFootprintSelect={(footprint) => {
                  assignFootprint(selectedMapping.id, footprint);
                }}
                onComponentAssign={(symbol, footprint) => {
                  assignSymbol(selectedMapping.id, symbol);
                  assignFootprint(selectedMapping.id, footprint);
                }}
                selectedSymbol={selectedMapping.symbol}
                selectedFootprint={selectedMapping.footprint}
                className="h-full"
              />
            </div>
            <div className="p-4 border-t">
              <button
                onClick={() => setShowBrowser(false)}
                className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 transition-colors"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ComponentMapper;