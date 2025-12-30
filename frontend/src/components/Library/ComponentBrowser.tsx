import React, { useState, useEffect, useCallback } from 'react';
import { Search, Filter, Grid, List, Eye, Download, Info, Package, Zap, ArrowRight, RefreshCw, X } from 'lucide-react';

interface Symbol {
  name: string;
  library_name: string;
  category: string;
  description?: string;
  reference?: string;
  value?: string;
  footprint?: string;
  keywords?: string[];
  pins: Pin[];
  graphics?: any[];
  properties?: Property[];
}

interface Footprint {
  name: string;
  library_name: string;
  category: string;
  description?: string;
  keywords?: string[];
  tags?: string[];
  pads: Pad[];
  graphics?: any[];
  dimensions?: {
    width: number;
    height: number;
  };
}

interface Pin {
  number: string;
  name: string;
  type: string;
  shape: string;
  length: number;
  angle: number;
  position: {
    x: number;
    y: number;
  };
}

interface Pad {
  number: string;
  type: string;
  shape: string;
  size: {
    width: number;
    height: number;
  };
  position: {
    x: number;
    y: number;
  };
}

interface Property {
  name: string;
  value: string;
  position: {
    x: number;
    y: number;
  };
  size: number;
  visible: boolean;
}

interface SearchResult {
  symbols: Symbol[];
  footprints: Footprint[];
  total_count: number;
  query: string;
  suggestions: string[];
}

interface ComponentBrowserProps {
  onSymbolSelect?: (symbol: Symbol) => void;
  onFootprintSelect?: (footprint: Footprint) => void;
  onComponentAssign?: (symbol: Symbol, footprint: Footprint) => void;
  selectedSymbol?: Symbol | null;
  selectedFootprint?: Footprint | null;
  className?: string;
}

const ComponentBrowser: React.FC<ComponentBrowserProps> = ({
  onSymbolSelect,
  onFootprintSelect,
  onComponentAssign,
  selectedSymbol,
  selectedFootprint,
  className = ''
}) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'symbols' | 'footprints' | 'both'>('both');
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid');
  const [selectedCategories, setSelectedCategories] = useState<string[]>([]);
  const [showFilters, setShowFilters] = useState(false);
  const [previewComponent, setPreviewComponent] = useState<Symbol | Footprint | null>(null);
  const [sortBy, setSortBy] = useState<'relevance' | 'name' | 'category'>('relevance');
  const [autoComplete, setAutoComplete] = useState<string[]>([]);

  const categories = [
    'resistor', 'capacitor', 'inductor', 'diode', 'transistor', 'ic', 
    'connector', 'switch', 'led', 'crystal', 'fuse', 'relay', 'transformer'
  ];

  const debounce = (func: Function, delay: number) => {
    let timeoutId: NodeJS.Timeout;
    return (...args: any[]) => {
      clearTimeout(timeoutId);
      timeoutId = setTimeout(() => func(...args), delay);
    };
  };

  const searchComponents = useCallback(async (query: string, categories: string[] = []) => {
    if (!query.trim()) {
      setSearchResults(null);
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const searchType = activeTab === 'both' ? 'both' : activeTab;
      const response = await fetch(`/api/v1/library/symbols/search`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          query,
          search_type: searchType,
          categories,
          max_results: 50,
          sort_by: sortBy,
          fuzzy_match: true,
        }),
      });

      if (!response.ok) {
        throw new Error(`Search failed: ${response.statusText}`);
      }

      const data = await response.json();
      setSearchResults(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Search failed');
    } finally {
      setLoading(false);
    }
  }, [activeTab, sortBy]);

  const debouncedSearch = useCallback(debounce(searchComponents, 300), [searchComponents]);

  const getAutoComplete = useCallback(async (query: string) => {
    if (query.length < 2) {
      setAutoComplete([]);
      return;
    }

    try {
      const response = await fetch(`/api/v1/library/autocomplete?q=${encodeURIComponent(query)}`);
      if (response.ok) {
        const data = await response.json();
        setAutoComplete(data.suggestions || []);
      }
    } catch (err) {
      console.error('Autocomplete failed:', err);
    }
  }, []);

  const debouncedAutoComplete = useCallback(debounce(getAutoComplete, 200), [getAutoComplete]);

  useEffect(() => {
    if (searchQuery) {
      debouncedSearch(searchQuery, selectedCategories);
      debouncedAutoComplete(searchQuery);
    } else {
      setAutoComplete([]);
    }
  }, [searchQuery, selectedCategories, debouncedSearch, debouncedAutoComplete]);

  const handleCategoryToggle = (category: string) => {
    setSelectedCategories(prev => 
      prev.includes(category) 
        ? prev.filter(c => c !== category)
        : [...prev, category]
    );
  };

  const handleSymbolSelect = (symbol: Symbol) => {
    onSymbolSelect?.(symbol);
  };

  const handleFootprintSelect = (footprint: Footprint) => {
    onFootprintSelect?.(footprint);
  };

  const handleComponentAssign = () => {
    if (selectedSymbol && selectedFootprint) {
      onComponentAssign?.(selectedSymbol, selectedFootprint);
    }
  };

  const renderSymbolPreview = (symbol: Symbol) => (
    <div className="bg-gray-50 p-4 rounded-lg">
      <div className="flex items-center gap-2 mb-2">
        <Zap className="w-4 h-4 text-blue-600" />
        <span className="font-medium">{symbol.name}</span>
      </div>
      <div className="space-y-1 text-sm text-gray-600">
        <div>Library: {symbol.library_name}</div>
        <div>Category: {symbol.category}</div>
        {symbol.description && <div>Description: {symbol.description}</div>}
        {symbol.reference && <div>Reference: {symbol.reference}</div>}
        {symbol.value && <div>Value: {symbol.value}</div>}
        {symbol.footprint && <div>Footprint: {symbol.footprint}</div>}
        <div>Pins: {symbol.pins.length}</div>
        {symbol.keywords && (
          <div className="flex flex-wrap gap-1 mt-2">
            {symbol.keywords.map((keyword, idx) => (
              <span key={idx} className="bg-blue-100 text-blue-800 px-2 py-1 rounded text-xs">
                {keyword}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );

  const renderFootprintPreview = (footprint: Footprint) => (
    <div className="bg-gray-50 p-4 rounded-lg">
      <div className="flex items-center gap-2 mb-2">
        <Package className="w-4 h-4 text-green-600" />
        <span className="font-medium">{footprint.name}</span>
      </div>
      <div className="space-y-1 text-sm text-gray-600">
        <div>Library: {footprint.library_name}</div>
        <div>Category: {footprint.category}</div>
        {footprint.description && <div>Description: {footprint.description}</div>}
        <div>Pads: {footprint.pads.length}</div>
        {footprint.dimensions && (
          <div>
            Size: {footprint.dimensions.width.toFixed(2)} × {footprint.dimensions.height.toFixed(2)} mm
          </div>
        )}
        {footprint.keywords && (
          <div className="flex flex-wrap gap-1 mt-2">
            {footprint.keywords.map((keyword, idx) => (
              <span key={idx} className="bg-green-100 text-green-800 px-2 py-1 rounded text-xs">
                {keyword}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );

  const renderComponentGrid = () => {
    if (!searchResults) return null;

    const allComponents = [
      ...searchResults.symbols.map(s => ({ ...s, type: 'symbol' })),
      ...searchResults.footprints.map(f => ({ ...f, type: 'footprint' }))
    ];

    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {allComponents.map((component, idx) => (
          <div
            key={`${component.type}-${idx}`}
            className={`border rounded-lg p-4 cursor-pointer transition-all hover:shadow-md ${
              (component.type === 'symbol' && selectedSymbol?.name === component.name) ||
              (component.type === 'footprint' && selectedFootprint?.name === component.name)
                ? 'border-blue-500 bg-blue-50'
                : 'border-gray-200 hover:border-gray-300'
            }`}
            onClick={() => {
              if (component.type === 'symbol') {
                handleSymbolSelect(component as Symbol);
              } else {
                handleFootprintSelect(component as Footprint);
              }
            }}
          >
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                {component.type === 'symbol' ? (
                  <Zap className="w-4 h-4 text-blue-600" />
                ) : (
                  <Package className="w-4 h-4 text-green-600" />
                )}
                <span className="font-medium truncate">{component.name}</span>
              </div>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setPreviewComponent(component);
                }}
                className="text-gray-400 hover:text-gray-600"
              >
                <Eye className="w-4 h-4" />
              </button>
            </div>
            <div className="text-sm text-gray-600 space-y-1">
              <div>Library: {component.library_name}</div>
              <div>Category: {component.category}</div>
              {component.description && (
                <div className="truncate">Description: {component.description}</div>
              )}
              {component.type === 'symbol' && (
                <div>Pins: {(component as Symbol).pins.length}</div>
              )}
              {component.type === 'footprint' && (
                <div>Pads: {(component as Footprint).pads.length}</div>
              )}
            </div>
          </div>
        ))}
      </div>
    );
  };

  const renderComponentList = () => {
    if (!searchResults) return null;

    const allComponents = [
      ...searchResults.symbols.map(s => ({ ...s, type: 'symbol' })),
      ...searchResults.footprints.map(f => ({ ...f, type: 'footprint' }))
    ];

    return (
      <div className="space-y-2">
        {allComponents.map((component, idx) => (
          <div
            key={`${component.type}-${idx}`}
            className={`flex items-center justify-between p-3 border rounded-lg cursor-pointer transition-all hover:shadow-sm ${
              (component.type === 'symbol' && selectedSymbol?.name === component.name) ||
              (component.type === 'footprint' && selectedFootprint?.name === component.name)
                ? 'border-blue-500 bg-blue-50'
                : 'border-gray-200 hover:border-gray-300'
            }`}
            onClick={() => {
              if (component.type === 'symbol') {
                handleSymbolSelect(component as Symbol);
              } else {
                handleFootprintSelect(component as Footprint);
              }
            }}
          >
            <div className="flex items-center gap-3">
              {component.type === 'symbol' ? (
                <Zap className="w-5 h-5 text-blue-600" />
              ) : (
                <Package className="w-5 h-5 text-green-600" />
              )}
              <div>
                <div className="font-medium">{component.name}</div>
                <div className="text-sm text-gray-600">
                  {component.library_name} • {component.category}
                </div>
                {component.description && (
                  <div className="text-sm text-gray-500 mt-1">{component.description}</div>
                )}
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="text-sm text-gray-500">
                {component.type === 'symbol' 
                  ? `${(component as Symbol).pins.length} pins`
                  : `${(component as Footprint).pads.length} pads`
                }
              </span>
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  setPreviewComponent(component);
                }}
                className="text-gray-400 hover:text-gray-600"
              >
                <Eye className="w-4 h-4" />
              </button>
            </div>
          </div>
        ))}
      </div>
    );
  };

  return (
    <div className={`bg-white rounded-lg shadow-lg ${className}`}>
      {/* Header */}
      <div className="border-b p-4">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-semibold">Component Library Browser</h2>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setViewMode(viewMode === 'grid' ? 'list' : 'grid')}
              className="p-2 text-gray-500 hover:text-gray-700 rounded"
            >
              {viewMode === 'grid' ? <List className="w-4 h-4" /> : <Grid className="w-4 h-4" />}
            </button>
            <button
              onClick={() => setShowFilters(!showFilters)}
              className="p-2 text-gray-500 hover:text-gray-700 rounded"
            >
              <Filter className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Search */}
        <div className="relative mb-4">
          <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 w-4 h-4 text-gray-400" />
          <input
            type="text"
            placeholder="Search symbols and footprints..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-10 pr-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
          />
          {autoComplete.length > 0 && (
            <div className="absolute top-full left-0 right-0 bg-white border border-gray-300 rounded-lg mt-1 shadow-lg z-10">
              {autoComplete.map((suggestion, idx) => (
                <button
                  key={idx}
                  onClick={() => setSearchQuery(suggestion)}
                  className="w-full text-left px-4 py-2 hover:bg-gray-100 first:rounded-t-lg last:rounded-b-lg"
                >
                  {suggestion}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Tabs */}
        <div className="flex space-x-1 mb-4">
          {(['both', 'symbols', 'footprints'] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                activeTab === tab
                  ? 'bg-blue-100 text-blue-700'
                  : 'text-gray-600 hover:text-gray-800'
              }`}
            >
              {tab.charAt(0).toUpperCase() + tab.slice(1)}
            </button>
          ))}
        </div>

        {/* Filters */}
        {showFilters && (
          <div className="border-t pt-4">
            <div className="mb-4">
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Sort By
              </label>
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as any)}
                className="border border-gray-300 rounded px-3 py-2"
              >
                <option value="relevance">Relevance</option>
                <option value="name">Name</option>
                <option value="category">Category</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-2">
                Categories
              </label>
              <div className="flex flex-wrap gap-2">
                {categories.map((category) => (
                  <button
                    key={category}
                    onClick={() => handleCategoryToggle(category)}
                    className={`px-3 py-1 rounded-full text-sm font-medium transition-colors ${
                      selectedCategories.includes(category)
                        ? 'bg-blue-100 text-blue-700'
                        : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                    }`}
                  >
                    {category}
                  </button>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Results */}
      <div className="p-4">
        {loading && (
          <div className="flex items-center justify-center py-8">
            <RefreshCw className="w-6 h-6 animate-spin text-blue-600" />
            <span className="ml-2 text-gray-600">Searching...</span>
          </div>
        )}

        {error && (
          <div className="text-red-600 bg-red-50 p-4 rounded-lg">
            {error}
          </div>
        )}

        {searchResults && (
          <div>
            <div className="flex items-center justify-between mb-4">
              <span className="text-sm text-gray-600">
                Found {searchResults.total_count} components
              </span>
              {selectedSymbol && selectedFootprint && (
                <button
                  onClick={handleComponentAssign}
                  className="flex items-center gap-2 bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 transition-colors"
                >
                  <ArrowRight className="w-4 h-4" />
                  Assign Components
                </button>
              )}
            </div>

            {viewMode === 'grid' ? renderComponentGrid() : renderComponentList()}

            {searchResults.suggestions.length > 0 && (
              <div className="mt-6 p-4 bg-gray-50 rounded-lg">
                <h4 className="font-medium mb-2">Suggestions:</h4>
                <div className="flex flex-wrap gap-2">
                  {searchResults.suggestions.map((suggestion, idx) => (
                    <button
                      key={idx}
                      onClick={() => setSearchQuery(suggestion)}
                      className="text-blue-600 hover:text-blue-800 text-sm"
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Preview Modal */}
      {previewComponent && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl max-w-2xl w-full m-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between p-4 border-b">
              <h3 className="text-lg font-semibold">Component Preview</h3>
              <button
                onClick={() => setPreviewComponent(null)}
                className="text-gray-400 hover:text-gray-600"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <div className="p-4">
              {'pins' in previewComponent 
                ? renderSymbolPreview(previewComponent as Symbol)
                : renderFootprintPreview(previewComponent as Footprint)
              }
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default ComponentBrowser;