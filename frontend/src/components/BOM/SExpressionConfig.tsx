import React, { useState, useEffect } from 'react';
import { 
  Settings, Save, RotateCcw, Copy, FileText, Grid, 
  Layers, MapPin, Package, Info, Zap, BookOpen 
} from 'lucide-react';

interface SchematicSettings {
  paper_size: string;
  grid_spacing: number;
  component_spacing: number;
  components_per_row: number;
  start_x: number;
  start_y: number;
  title: string;
  company: string;
  revision: string;
  include_datasheet: boolean;
  include_manufacturer: boolean;
  include_part_number: boolean;
  include_description: boolean;
  generate_lib_table: boolean;
  validate_references: boolean;
  auto_arrange: boolean;
}

interface ConfigPreset {
  name: string;
  description: string;
  icon: React.ReactNode;
  settings: Partial<SchematicSettings>;
}

interface SExpressionConfigProps {
  settings: SchematicSettings;
  onSettingsChange: (settings: SchematicSettings) => void;
  componentCount?: number;
}

const SExpressionConfig: React.FC<SExpressionConfigProps> = ({
  settings,
  onSettingsChange,
  componentCount = 0
}) => {
  const [activeTab, setActiveTab] = useState('layout');
  const [showPresets, setShowPresets] = useState(false);
  const [customPresets, setCustomPresets] = useState<ConfigPreset[]>([]);

  const paperSizes = [
    { value: 'A4', label: 'A4 (210 × 297 mm)', dimensions: '210 × 297 mm' },
    { value: 'A3', label: 'A3 (297 × 420 mm)', dimensions: '297 × 420 mm' },
    { value: 'A2', label: 'A2 (420 × 594 mm)', dimensions: '420 × 594 mm' },
    { value: 'A1', label: 'A1 (594 × 841 mm)', dimensions: '594 × 841 mm' },
    { value: 'A0', label: 'A0 (841 × 1189 mm)', dimensions: '841 × 1189 mm' },
    { value: 'Letter', label: 'Letter (8.5 × 11 in)', dimensions: '216 × 279 mm' },
    { value: 'Legal', label: 'Legal (8.5 × 14 in)', dimensions: '216 × 356 mm' },
    { value: 'Tabloid', label: 'Tabloid (11 × 17 in)', dimensions: '279 × 432 mm' }
  ];

  const defaultPresets: ConfigPreset[] = [
    {
      name: 'Compact Layout',
      description: 'Dense component placement for small schematics',
      icon: <Grid className="w-4 h-4" />,
      settings: {
        paper_size: 'A4',
        grid_spacing: 1.27,
        component_spacing: 10.16,
        components_per_row: 10,
        start_x: 15.24,
        start_y: 15.24
      }
    },
    {
      name: 'Standard Layout',
      description: 'Balanced spacing for most projects',
      icon: <Layers className="w-4 h-4" />,
      settings: {
        paper_size: 'A4',
        grid_spacing: 2.54,
        component_spacing: 12.7,
        components_per_row: 8,
        start_x: 25.4,
        start_y: 25.4
      }
    },
    {
      name: 'Spacious Layout',
      description: 'Large spacing for easy reading and annotation',
      icon: <Package className="w-4 h-4" />,
      settings: {
        paper_size: 'A3',
        grid_spacing: 2.54,
        component_spacing: 20.32,
        components_per_row: 6,
        start_x: 30.48,
        start_y: 30.48
      }
    },
    {
      name: 'Production Ready',
      description: 'Complete properties for manufacturing',
      icon: <Zap className="w-4 h-4" />,
      settings: {
        include_datasheet: true,
        include_manufacturer: true,
        include_part_number: true,
        include_description: true,
        generate_lib_table: true,
        validate_references: true
      }
    },
    {
      name: 'Quick Prototype',
      description: 'Minimal properties for rapid development',
      icon: <BookOpen className="w-4 h-4" />,
      settings: {
        include_datasheet: false,
        include_manufacturer: false,
        include_part_number: false,
        include_description: false,
        generate_lib_table: false,
        validate_references: false
      }
    }
  ];

  // Load custom presets from localStorage
  useEffect(() => {
    const saved = localStorage.getItem('sexp-config-presets');
    if (saved) {
      try {
        setCustomPresets(JSON.parse(saved));
      } catch (err) {
        console.error('Failed to load custom presets:', err);
      }
    }
  }, []);

  // Save custom presets to localStorage
  const saveCustomPresets = (presets: ConfigPreset[]) => {
    setCustomPresets(presets);
    localStorage.setItem('sexp-config-presets', JSON.stringify(presets));
  };

  const updateSetting = <K extends keyof SchematicSettings>(
    key: K,
    value: SchematicSettings[K]
  ) => {
    onSettingsChange({
      ...settings,
      [key]: value
    });
  };

  const applyPreset = (preset: ConfigPreset) => {
    onSettingsChange({
      ...settings,
      ...preset.settings
    });
    setShowPresets(false);
  };

  const saveAsPreset = () => {
    const name = prompt('Enter preset name:');
    if (!name) return;

    const description = prompt('Enter preset description (optional):') || '';
    
    const newPreset: ConfigPreset = {
      name,
      description,
      icon: <Settings className="w-4 h-4" />,
      settings: { ...settings }
    };

    saveCustomPresets([...customPresets, newPreset]);
  };

  const resetToDefaults = () => {
    if (confirm('Reset all settings to defaults?')) {
      const defaultSettings: SchematicSettings = {
        paper_size: 'A4',
        grid_spacing: 2.54,
        component_spacing: 12.7,
        components_per_row: 8,
        start_x: 25.4,
        start_y: 25.4,
        title: 'Generated Schematic',
        company: '',
        revision: '1',
        include_datasheet: true,
        include_manufacturer: true,
        include_part_number: true,
        include_description: true,
        generate_lib_table: true,
        validate_references: true,
        auto_arrange: true
      };
      onSettingsChange(defaultSettings);
    }
  };

  const calculateEstimatedSize = () => {
    const rows = Math.ceil(componentCount / settings.components_per_row);
    const width = settings.start_x * 2 + (settings.components_per_row - 1) * settings.component_spacing;
    const height = settings.start_y * 2 + (rows - 1) * settings.component_spacing;
    return { width: width.toFixed(1), height: height.toFixed(1) };
  };

  const estimatedSize = calculateEstimatedSize();

  const tabs = [
    { id: 'layout', label: 'Layout & Grid', icon: <Grid className="w-4 h-4" /> },
    { id: 'properties', label: 'Properties', icon: <FileText className="w-4 h-4" /> },
    { id: 'document', label: 'Document Info', icon: <Info className="w-4 h-4" /> },
    { id: 'advanced', label: 'Advanced', icon: <Settings className="w-4 h-4" /> }
  ];

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200">
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-gray-200">
        <h3 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
          <Settings className="w-5 h-5" />
          S-Expression Configuration
        </h3>
        
        <div className="flex items-center gap-2">
          <button
            onClick={() => setShowPresets(!showPresets)}
            className="flex items-center gap-2 px-3 py-1 text-sm bg-blue-100 text-blue-700 rounded hover:bg-blue-200"
          >
            <Copy className="w-4 h-4" />
            Presets
          </button>
          
          <button
            onClick={saveAsPreset}
            className="flex items-center gap-2 px-3 py-1 text-sm bg-green-100 text-green-700 rounded hover:bg-green-200"
          >
            <Save className="w-4 h-4" />
            Save
          </button>
          
          <button
            onClick={resetToDefaults}
            className="flex items-center gap-2 px-3 py-1 text-sm bg-gray-100 text-gray-700 rounded hover:bg-gray-200"
          >
            <RotateCcw className="w-4 h-4" />
            Reset
          </button>
        </div>
      </div>

      {/* Presets Panel */}
      {showPresets && (
        <div className="p-4 border-b border-gray-200 bg-gray-50">
          <h4 className="font-medium text-gray-900 mb-3">Configuration Presets</h4>
          
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {[...defaultPresets, ...customPresets].map((preset, index) => (
              <button
                key={index}
                onClick={() => applyPreset(preset)}
                className="text-left p-3 border border-gray-200 rounded-lg hover:border-blue-300 hover:bg-blue-50 transition-colors"
              >
                <div className="flex items-center gap-2 mb-1">
                  {preset.icon}
                  <span className="font-medium text-sm">{preset.name}</span>
                </div>
                <p className="text-xs text-gray-600">{preset.description}</p>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="border-b border-gray-200">
        <div className="flex">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
                activeTab === tab.id
                  ? 'border-blue-500 text-blue-600 bg-blue-50'
                  : 'border-transparent text-gray-600 hover:text-gray-800 hover:border-gray-300'
              }`}
            >
              {tab.icon}
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Tab Content */}
      <div className="p-6">
        {/* Layout & Grid Tab */}
        {activeTab === 'layout' && (
          <div className="space-y-6">
            <div>
              <h4 className="font-medium text-gray-900 mb-4">Paper and Layout</h4>
              
              <div className="grid md:grid-cols-2 gap-6">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Paper Size
                  </label>
                  <select
                    value={settings.paper_size}
                    onChange={(e) => updateSetting('paper_size', e.target.value)}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                  >
                    {paperSizes.map((size) => (
                      <option key={size.value} value={size.value}>
                        {size.label}
                      </option>
                    ))}
                  </select>
                  <p className="text-xs text-gray-500 mt-1">
                    {paperSizes.find(s => s.value === settings.paper_size)?.dimensions}
                  </p>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Components per Row
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="20"
                    value={settings.components_per_row}
                    onChange={(e) => updateSetting('components_per_row', parseInt(e.target.value) || 8)}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                  />
                  <p className="text-xs text-gray-500 mt-1">
                    {componentCount > 0 && `${Math.ceil(componentCount / settings.components_per_row)} rows needed`}
                  </p>
                </div>
              </div>
            </div>

            <div>
              <h4 className="font-medium text-gray-900 mb-4">Spacing and Grid</h4>
              
              <div className="grid md:grid-cols-3 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Grid Spacing (mm)
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    min="0.1"
                    value={settings.grid_spacing}
                    onChange={(e) => updateSetting('grid_spacing', parseFloat(e.target.value) || 2.54)}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                  />
                  <p className="text-xs text-gray-500 mt-1">Standard: 2.54mm (0.1")</p>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Component Spacing (mm)
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    min="1"
                    value={settings.component_spacing}
                    onChange={(e) => updateSetting('component_spacing', parseFloat(e.target.value) || 12.7)}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                  />
                  <p className="text-xs text-gray-500 mt-1">Distance between components</p>
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Start Position (mm)
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      value={settings.start_x}
                      onChange={(e) => updateSetting('start_x', parseFloat(e.target.value) || 25.4)}
                      className="border border-gray-300 rounded px-2 py-1 text-sm"
                      placeholder="X"
                    />
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      value={settings.start_y}
                      onChange={(e) => updateSetting('start_y', parseFloat(e.target.value) || 25.4)}
                      className="border border-gray-300 rounded px-2 py-1 text-sm"
                      placeholder="Y"
                    />
                  </div>
                  <p className="text-xs text-gray-500 mt-1">Top-left margin</p>
                </div>
              </div>
            </div>

            {/* Size Estimation */}
            {componentCount > 0 && (
              <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                <h5 className="font-medium text-blue-900 mb-2">Layout Estimation</h5>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                  <div>
                    <span className="font-medium text-blue-800">Components:</span>
                    <span className="ml-1 text-blue-700">{componentCount}</span>
                  </div>
                  <div>
                    <span className="font-medium text-blue-800">Rows:</span>
                    <span className="ml-1 text-blue-700">{Math.ceil(componentCount / settings.components_per_row)}</span>
                  </div>
                  <div>
                    <span className="font-medium text-blue-800">Est. Width:</span>
                    <span className="ml-1 text-blue-700">{estimatedSize.width}mm</span>
                  </div>
                  <div>
                    <span className="font-medium text-blue-800">Est. Height:</span>
                    <span className="ml-1 text-blue-700">{estimatedSize.height}mm</span>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Properties Tab */}
        {activeTab === 'properties' && (
          <div className="space-y-6">
            <div>
              <h4 className="font-medium text-gray-900 mb-4">Component Properties</h4>
              <p className="text-sm text-gray-600 mb-4">
                Select which component properties to include in the generated schematic.
              </p>
              
              <div className="space-y-3">
                {[
                  {
                    key: 'include_manufacturer' as const,
                    label: 'Manufacturer Information',
                    description: 'Include manufacturer name in component properties'
                  },
                  {
                    key: 'include_part_number' as const,
                    label: 'Manufacturer Part Number (MPN)',
                    description: 'Include specific part numbers for procurement'
                  },
                  {
                    key: 'include_datasheet' as const,
                    label: 'Datasheet URLs',
                    description: 'Include links to component datasheets'
                  },
                  {
                    key: 'include_description' as const,
                    label: 'Component Descriptions',
                    description: 'Include detailed component descriptions'
                  }
                ].map((property) => (
                  <label key={property.key} className="flex items-start gap-3 p-3 border border-gray-200 rounded-lg hover:bg-gray-50">
                    <input
                      type="checkbox"
                      checked={settings[property.key]}
                      onChange={(e) => updateSetting(property.key, e.target.checked)}
                      className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500 mt-0.5"
                    />
                    <div>
                      <span className="font-medium text-gray-900">{property.label}</span>
                      <p className="text-sm text-gray-600">{property.description}</p>
                    </div>
                  </label>
                ))}
              </div>
            </div>

            <div>
              <h4 className="font-medium text-gray-900 mb-4">Symbol Library</h4>
              
              <label className="flex items-start gap-3 p-3 border border-gray-200 rounded-lg hover:bg-gray-50">
                <input
                  type="checkbox"
                  checked={settings.generate_lib_table}
                  onChange={(e) => updateSetting('generate_lib_table', e.target.checked)}
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500 mt-0.5"
                />
                <div>
                  <span className="font-medium text-gray-900">Generate Symbol Library Table</span>
                  <p className="text-sm text-gray-600">
                    Create sym-lib-table file for KiCad symbol library references
                  </p>
                </div>
              </label>
            </div>
          </div>
        )}

        {/* Document Info Tab */}
        {activeTab === 'document' && (
          <div className="space-y-6">
            <div>
              <h4 className="font-medium text-gray-900 mb-4">Title Block Information</h4>
              
              <div className="grid md:grid-cols-2 gap-6">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Schematic Title
                  </label>
                  <input
                    type="text"
                    value={settings.title}
                    onChange={(e) => updateSetting('title', e.target.value)}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    placeholder="Generated Schematic"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Company Name
                  </label>
                  <input
                    type="text"
                    value={settings.company}
                    onChange={(e) => updateSetting('company', e.target.value)}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    placeholder="Your Company Name"
                  />
                </div>

                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-2">
                    Revision
                  </label>
                  <input
                    type="text"
                    value={settings.revision}
                    onChange={(e) => updateSetting('revision', e.target.value)}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
                    placeholder="1"
                  />
                </div>
              </div>
            </div>

            <div className="bg-gray-50 border border-gray-200 rounded-lg p-4">
              <h5 className="font-medium text-gray-900 mb-2">Title Block Preview</h5>
              <div className="text-sm text-gray-700 space-y-1">
                <div><strong>Title:</strong> {settings.title || 'Generated Schematic'}</div>
                <div><strong>Company:</strong> {settings.company || 'Not specified'}</div>
                <div><strong>Revision:</strong> {settings.revision || '1'}</div>
                <div><strong>Date:</strong> {new Date().toLocaleDateString()}</div>
              </div>
            </div>
          </div>
        )}

        {/* Advanced Tab */}
        {activeTab === 'advanced' && (
          <div className="space-y-6">
            <div>
              <h4 className="font-medium text-gray-900 mb-4">Validation and Processing</h4>
              
              <div className="space-y-3">
                <label className="flex items-start gap-3 p-3 border border-gray-200 rounded-lg hover:bg-gray-50">
                  <input
                    type="checkbox"
                    checked={settings.validate_references}
                    onChange={(e) => updateSetting('validate_references', e.target.checked)}
                    className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500 mt-0.5"
                  />
                  <div>
                    <span className="font-medium text-gray-900">Validate Reference Designators</span>
                    <p className="text-sm text-gray-600">
                      Check for valid reference designator format (e.g., R1, C2, U3)
                    </p>
                  </div>
                </label>

                <label className="flex items-start gap-3 p-3 border border-gray-200 rounded-lg hover:bg-gray-50">
                  <input
                    type="checkbox"
                    checked={settings.auto_arrange}
                    onChange={(e) => updateSetting('auto_arrange', e.target.checked)}
                    className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500 mt-0.5"
                  />
                  <div>
                    <span className="font-medium text-gray-900">Auto-arrange Components</span>
                    <p className="text-sm text-gray-600">
                      Automatically arrange components in an optimal grid layout
                    </p>
                  </div>
                </label>
              </div>
            </div>

            <div>
              <h4 className="font-medium text-gray-900 mb-4">Export Configuration Summary</h4>
              
              <div className="bg-gray-50 border border-gray-200 rounded-lg p-4">
                <div className="grid md:grid-cols-2 gap-4 text-sm">
                  <div>
                    <h5 className="font-medium text-gray-900 mb-2">Layout Settings</h5>
                    <ul className="space-y-1 text-gray-700">
                      <li>Paper: {settings.paper_size}</li>
                      <li>Grid: {settings.grid_spacing}mm</li>
                      <li>Spacing: {settings.component_spacing}mm</li>
                      <li>Per Row: {settings.components_per_row}</li>
                    </ul>
                  </div>
                  
                  <div>
                    <h5 className="font-medium text-gray-900 mb-2">Properties Included</h5>
                    <ul className="space-y-1 text-gray-700">
                      <li>Manufacturer: {settings.include_manufacturer ? '✓' : '✗'}</li>
                      <li>Part Number: {settings.include_part_number ? '✓' : '✗'}</li>
                      <li>Datasheet: {settings.include_datasheet ? '✓' : '✗'}</li>
                      <li>Description: {settings.include_description ? '✓' : '✗'}</li>
                    </ul>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default SExpressionConfig;