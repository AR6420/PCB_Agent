/**
 * Wizard Configuration - Settings and Preferences Panel
 * 
 * Comprehensive configuration interface for Connection Wizard settings,
 * AI options, validation rules, UI preferences, and preset management.
 */

import React, { useState, useEffect, useCallback, useMemo } from 'react';
import {
  Settings,
  ChevronDown,
  ChevronRight,
  Save,
  RotateCcw,
  Download,
  Upload,
  Zap,
  Shield,
  Palette,
  Cog,
  BookOpen,
  HelpCircle,
  AlertTriangle,
  CheckCircle,
  Brain,
  Eye,
  Sliders,
  FileText,
  Share2,
  Copy,
  Play,
  Pause,
  Info,
  ExternalLink,
  Moon,
  Sun,
  Monitor,
  Plus
} from 'lucide-react';
import styles from './ConnectionWizard.module.css';

// Configuration interfaces
interface AIConfiguration {
  enabled: boolean;
  confidenceThreshold: number;
  autoApplySuggestions: boolean;
  selectedModel: string;
  availableModels: string[];
  responseTimeout: number;
  maxSuggestions: number;
  learningMode: boolean;
  contextWindow: number;
}

interface ValidationConfiguration {
  strictnessLevel: 'strict' | 'normal' | 'relaxed';
  enabledRules: Record<string, boolean>;
  customRules: CustomValidationRule[];
  allowOverrides: boolean;
  requiredValidations: string[];
  warningThreshold: number;
  errorThreshold: number;
}

interface CustomValidationRule {
  id: string;
  name: string;
  description: string;
  pattern: string;
  severity: 'error' | 'warning' | 'info';
  enabled: boolean;
  category: string;
}

interface ConnectionDefaults {
  netNamingConvention: string;
  preferredPatterns: string[];
  autoConnectPower: boolean;
  componentGrouping: 'none' | 'functional' | 'physical' | 'electrical';
  colorScheme: 'default' | 'functional' | 'voltage' | 'custom';
  defaultWireStyle: 'straight' | 'orthogonal' | 'curved';
  junctionStyle: 'dot' | 'cross' | 'none';
}

interface UIPreferences {
  theme: 'light' | 'dark' | 'auto';
  layout: 'table' | 'visual' | 'hybrid';
  componentDisplayStyle: 'compact' | 'detailed' | 'minimal';
  connectionLineStyle: 'thin' | 'medium' | 'thick';
  animationSpeed: number;
  showTooltips: boolean;
  compactMode: boolean;
  accessibility: {
    highContrast: boolean;
    largeText: boolean;
    reducedMotion: boolean;
    screenReader: boolean;
  };
}

interface AdvancedOptions {
  debugMode: boolean;
  loggingVerbosity: 'minimal' | 'normal' | 'verbose' | 'debug';
  performanceOptimizations: boolean;
  cacheEnabled: boolean;
  cacheSize: number;
  apiTimeout: number;
  maxConcurrentRequests: number;
  autoSave: boolean;
  autoSaveInterval: number;
}

interface ConfigurationPreset {
  id: string;
  name: string;
  description: string;
  category: 'beginner' | 'intermediate' | 'advanced' | 'custom';
  isDefault: boolean;
  isReadonly: boolean;
  aiConfig: AIConfiguration;
  validationConfig: ValidationConfiguration;
  connectionDefaults: ConnectionDefaults;
  uiPreferences: UIPreferences;
  advancedOptions: AdvancedOptions;
  createdAt: Date;
  updatedAt: Date;
  version: string;
}

interface WizardConfigProps {
  isOpen: boolean;
  onClose: () => void;
  currentConfig: {
    ai: AIConfiguration;
    validation: ValidationConfiguration;
    connections: ConnectionDefaults;
    ui: UIPreferences;
    advanced: AdvancedOptions;
  };
  onConfigChange: (config: WizardConfigProps['currentConfig']) => void;
  onSave: (config: WizardConfigProps['currentConfig']) => void;
  onReset: () => void;
  className?: string;
}

// Default configurations
const DEFAULT_AI_CONFIG: AIConfiguration = {
  enabled: true,
  confidenceThreshold: 75,
  autoApplySuggestions: false,
  selectedModel: 'gpt-oss:120b',
  availableModels: ['gpt-oss:120b', 'codellama:7b', 'llama3.1:latest'],
  responseTimeout: 30000,
  maxSuggestions: 5,
  learningMode: true,
  contextWindow: 4096
};

const DEFAULT_VALIDATION_CONFIG: ValidationConfiguration = {
  strictnessLevel: 'normal',
  enabledRules: {
    'floating_pins': true,
    'power_connections': true,
    'led_current_limiting': true,
    'crystal_load_capacitors': true,
    'pull_up_resistors': true,
    'net_naming': true,
    'duplicate_connections': true,
    'short_circuits': true,
    'open_circuits': false,
    'impedance_matching': false
  },
  customRules: [],
  allowOverrides: true,
  requiredValidations: ['power_connections', 'short_circuits'],
  warningThreshold: 5,
  errorThreshold: 1
};

const DEFAULT_CONNECTION_DEFAULTS: ConnectionDefaults = {
  netNamingConvention: 'UPPERCASE_UNDERSCORE',
  preferredPatterns: ['power_rail', 'signal_bus', 'differential_pair'],
  autoConnectPower: true,
  componentGrouping: 'functional',
  colorScheme: 'functional',
  defaultWireStyle: 'orthogonal',
  junctionStyle: 'dot'
};

const DEFAULT_UI_PREFERENCES: UIPreferences = {
  theme: 'auto',
  layout: 'hybrid',
  componentDisplayStyle: 'detailed',
  connectionLineStyle: 'medium',
  animationSpeed: 1.0,
  showTooltips: true,
  compactMode: false,
  accessibility: {
    highContrast: false,
    largeText: false,
    reducedMotion: false,
    screenReader: false
  }
};

const DEFAULT_ADVANCED_OPTIONS: AdvancedOptions = {
  debugMode: false,
  loggingVerbosity: 'normal',
  performanceOptimizations: true,
  cacheEnabled: true,
  cacheSize: 100,
  apiTimeout: 30000,
  maxConcurrentRequests: 3,
  autoSave: true,
  autoSaveInterval: 30
};

// Built-in presets
const BUILT_IN_PRESETS: ConfigurationPreset[] = [
  {
    id: 'beginner',
    name: 'Beginner Friendly',
    description: 'Safe settings with maximum assistance and validation',
    category: 'beginner',
    isDefault: true,
    isReadonly: true,
    aiConfig: { ...DEFAULT_AI_CONFIG, confidenceThreshold: 60, autoApplySuggestions: true },
    validationConfig: { ...DEFAULT_VALIDATION_CONFIG, strictnessLevel: 'strict' },
    connectionDefaults: DEFAULT_CONNECTION_DEFAULTS,
    uiPreferences: { ...DEFAULT_UI_PREFERENCES, showTooltips: true },
    advancedOptions: { ...DEFAULT_ADVANCED_OPTIONS, debugMode: false },
    createdAt: new Date(),
    updatedAt: new Date(),
    version: '1.0'
  },
  {
    id: 'professional',
    name: 'Professional',
    description: 'Balanced settings for experienced users',
    category: 'intermediate',
    isDefault: false,
    isReadonly: true,
    aiConfig: { ...DEFAULT_AI_CONFIG, confidenceThreshold: 80, autoApplySuggestions: false },
    validationConfig: { ...DEFAULT_VALIDATION_CONFIG, strictnessLevel: 'normal' },
    connectionDefaults: DEFAULT_CONNECTION_DEFAULTS,
    uiPreferences: { ...DEFAULT_UI_PREFERENCES, compactMode: true },
    advancedOptions: DEFAULT_ADVANCED_OPTIONS,
    createdAt: new Date(),
    updatedAt: new Date(),
    version: '1.0'
  },
  {
    id: 'expert',
    name: 'Expert Mode',
    description: 'Minimal assistance, maximum control',
    category: 'advanced',
    isDefault: false,
    isReadonly: true,
    aiConfig: { ...DEFAULT_AI_CONFIG, confidenceThreshold: 90, autoApplySuggestions: false, enabled: false },
    validationConfig: { ...DEFAULT_VALIDATION_CONFIG, strictnessLevel: 'relaxed', allowOverrides: true },
    connectionDefaults: { ...DEFAULT_CONNECTION_DEFAULTS, autoConnectPower: false },
    uiPreferences: { ...DEFAULT_UI_PREFERENCES, layout: 'table', showTooltips: false },
    advancedOptions: { ...DEFAULT_ADVANCED_OPTIONS, debugMode: true },
    createdAt: new Date(),
    updatedAt: new Date(),
    version: '1.0'
  }
];

// Settings Section Component
const SettingsSection: React.FC<{
  title: string;
  icon: React.ReactNode;
  isExpanded: boolean;
  onToggle: () => void;
  hasWarnings?: boolean;
  children: React.ReactNode;
}> = ({ title, icon, isExpanded, onToggle, hasWarnings, children }) => (
  <div className={styles.configSection}>
    <button
      onClick={onToggle}
      className={`${styles.sectionHeader} ${hasWarnings ? styles.hasWarnings : ''}`}
    >
      <div className={styles.sectionTitle}>
        <span className={styles.sectionIcon}>{icon}</span>
        <span>{title}</span>
        {hasWarnings && <AlertTriangle className="w-4 h-4 text-yellow-500 ml-2" />}
      </div>
      {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
    </button>
    {isExpanded && <div className={styles.sectionContent}>{children}</div>}
  </div>
);

// Tooltip Component
const ConfigTooltip: React.FC<{
  content: string;
  children: React.ReactNode;
  position?: 'top' | 'bottom' | 'left' | 'right';
}> = ({ content, children, position = 'top' }) => {
  const [isVisible, setIsVisible] = useState(false);

  return (
    <div className={styles.tooltipContainer}>
      <div
        onMouseEnter={() => setIsVisible(true)}
        onMouseLeave={() => setIsVisible(false)}
      >
        {children}
      </div>
      {isVisible && (
        <div className={`${styles.tooltip} ${styles[`tooltip-${position}`]}`}>
          {content}
        </div>
      )}
    </div>
  );
};

// AI Configuration Section
const AIConfigSection: React.FC<{
  config: AIConfiguration;
  onChange: (config: AIConfiguration) => void;
}> = ({ config, onChange }) => {
  const handleChange = (updates: Partial<AIConfiguration>) => {
    onChange({ ...config, ...updates });
  };

  return (
    <div className={styles.configGrid}>
      <div className={styles.configRow}>
        <ConfigTooltip content="Enable or disable AI assistance throughout the wizard">
          <label className={styles.toggleLabel}>
            <input
              type="checkbox"
              checked={config.enabled}
              onChange={(e) => handleChange({ enabled: e.target.checked })}
              className={styles.toggle}
            />
            <span>Enable AI Assistance</span>
          </label>
        </ConfigTooltip>
      </div>

      {config.enabled && (
        <>
          <div className={styles.configRow}>
            <ConfigTooltip content="Minimum confidence level for AI suggestions to be shown">
              <label className={styles.sliderLabel}>
                <span>Confidence Threshold: {config.confidenceThreshold}%</span>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={config.confidenceThreshold}
                  onChange={(e) => handleChange({ confidenceThreshold: parseInt(e.target.value) })}
                  className={styles.slider}
                />
              </label>
            </ConfigTooltip>
          </div>

          <div className={styles.configRow}>
            <ConfigTooltip content="Automatically apply AI suggestions above confidence threshold">
              <label className={styles.toggleLabel}>
                <input
                  type="checkbox"
                  checked={config.autoApplySuggestions}
                  onChange={(e) => handleChange({ autoApplySuggestions: e.target.checked })}
                  className={styles.toggle}
                />
                <span>Auto-apply High Confidence Suggestions</span>
              </label>
            </ConfigTooltip>
          </div>

          <div className={styles.configRow}>
            <ConfigTooltip content="Select the AI model to use for suggestions">
              <label className={styles.selectLabel}>
                <span>AI Model</span>
                <select
                  value={config.selectedModel}
                  onChange={(e) => handleChange({ selectedModel: e.target.value })}
                  className={styles.select}
                >
                  {config.availableModels.map(model => (
                    <option key={model} value={model}>
                      {model} {model === 'gpt-oss:120b' ? '(Recommended)' : ''}
                    </option>
                  ))}
                </select>
              </label>
            </ConfigTooltip>
          </div>

          <div className={styles.configRow}>
            <ConfigTooltip content="Maximum time to wait for AI responses (seconds)">
              <label className={styles.inputLabel}>
                <span>Response Timeout (seconds)</span>
                <input
                  type="number"
                  min="5"
                  max="120"
                  value={config.responseTimeout / 1000}
                  onChange={(e) => handleChange({ responseTimeout: parseInt(e.target.value) * 1000 })}
                  className={styles.input}
                />
              </label>
            </ConfigTooltip>
          </div>

          <div className={styles.configRow}>
            <ConfigTooltip content="Maximum number of suggestions to show at once">
              <label className={styles.inputLabel}>
                <span>Max Suggestions</span>
                <input
                  type="number"
                  min="1"
                  max="10"
                  value={config.maxSuggestions}
                  onChange={(e) => handleChange({ maxSuggestions: parseInt(e.target.value) })}
                  className={styles.input}
                />
              </label>
            </ConfigTooltip>
          </div>

          <div className={styles.configRow}>
            <ConfigTooltip content="Allow AI to learn from your choices to improve suggestions">
              <label className={styles.toggleLabel}>
                <input
                  type="checkbox"
                  checked={config.learningMode}
                  onChange={(e) => handleChange({ learningMode: e.target.checked })}
                  className={styles.toggle}
                />
                <span>Enable Learning Mode</span>
              </label>
            </ConfigTooltip>
          </div>
        </>
      )}
    </div>
  );
};

// Validation Configuration Section
const ValidationConfigSection: React.FC<{
  config: ValidationConfiguration;
  onChange: (config: ValidationConfiguration) => void;
}> = ({ config, onChange }) => {
  const [showCustomRuleDialog, setShowCustomRuleDialog] = useState(false);
  const [newRule, setNewRule] = useState<Partial<CustomValidationRule>>({
    name: '',
    description: '',
    pattern: '',
    severity: 'warning',
    category: 'custom'
  });

  const handleChange = (updates: Partial<ValidationConfiguration>) => {
    onChange({ ...config, ...updates });
  };

  const handleRuleToggle = (ruleId: string, enabled: boolean) => {
    handleChange({
      enabledRules: { ...config.enabledRules, [ruleId]: enabled }
    });
  };

  const addCustomRule = () => {
    if (!newRule.name || !newRule.pattern) return;

    const rule: CustomValidationRule = {
      id: `custom_${Date.now()}`,
      name: newRule.name,
      description: newRule.description || '',
      pattern: newRule.pattern,
      severity: newRule.severity || 'warning',
      enabled: true,
      category: newRule.category || 'custom'
    };

    handleChange({
      customRules: [...config.customRules, rule],
      enabledRules: { ...config.enabledRules, [rule.id]: true }
    });

    setNewRule({ name: '', description: '', pattern: '', severity: 'warning', category: 'custom' });
    setShowCustomRuleDialog(false);
  };

  const removeCustomRule = (ruleId: string) => {
    handleChange({
      customRules: config.customRules.filter(rule => rule.id !== ruleId),
      enabledRules: Object.fromEntries(
        Object.entries(config.enabledRules).filter(([id]) => id !== ruleId)
      )
    });
  };

  const validationRules = [
    { id: 'floating_pins', name: 'Floating Pins', description: 'Detect unconnected pins' },
    { id: 'power_connections', name: 'Power Connections', description: 'Validate power supply connections' },
    { id: 'led_current_limiting', name: 'LED Current Limiting', description: 'Check for current limiting resistors' },
    { id: 'crystal_load_capacitors', name: 'Crystal Load Capacitors', description: 'Verify crystal oscillator caps' },
    { id: 'pull_up_resistors', name: 'Pull-up Resistors', description: 'Check for missing pull-ups' },
    { id: 'net_naming', name: 'Net Naming Convention', description: 'Validate net naming standards' },
    { id: 'duplicate_connections', name: 'Duplicate Connections', description: 'Find duplicate connections' },
    { id: 'short_circuits', name: 'Short Circuits', description: 'Detect potential short circuits' },
    { id: 'open_circuits', name: 'Open Circuits', description: 'Find open circuit conditions' },
    { id: 'impedance_matching', name: 'Impedance Matching', description: 'Check signal impedance matching' }
  ];

  return (
    <div className={styles.configGrid}>
      <div className={styles.configRow}>
        <ConfigTooltip content="Overall validation strictness level">
          <label className={styles.selectLabel}>
            <span>Validation Strictness</span>
            <select
              value={config.strictnessLevel}
              onChange={(e) => handleChange({ strictnessLevel: e.target.value as ValidationConfiguration['strictnessLevel'] })}
              className={styles.select}
            >
              <option value="relaxed">Relaxed - Minimal validation</option>
              <option value="normal">Normal - Standard validation</option>
              <option value="strict">Strict - Comprehensive validation</option>
            </select>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Allow users to override validation warnings">
          <label className={styles.toggleLabel}>
            <input
              type="checkbox"
              checked={config.allowOverrides}
              onChange={(e) => handleChange({ allowOverrides: e.target.checked })}
              className={styles.toggle}
            />
            <span>Allow Warning Overrides</span>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.rulesSection}>
        <h4>Validation Rules</h4>
        <div className={styles.rulesGrid}>
          {validationRules.map(rule => (
            <div key={rule.id} className={styles.ruleItem}>
              <label className={styles.ruleLabel}>
                <input
                  type="checkbox"
                  checked={config.enabledRules[rule.id] || false}
                  onChange={(e) => handleRuleToggle(rule.id, e.target.checked)}
                  className={styles.ruleCheckbox}
                />
                <div className={styles.ruleInfo}>
                  <span className={styles.ruleName}>{rule.name}</span>
                  <span className={styles.ruleDescription}>{rule.description}</span>
                </div>
              </label>
            </div>
          ))}
        </div>
      </div>

      {config.customRules.length > 0 && (
        <div className={styles.customRulesSection}>
          <h4>Custom Rules</h4>
          <div className={styles.customRulesList}>
            {config.customRules.map(rule => (
              <div key={rule.id} className={styles.customRuleItem}>
                <div className={styles.customRuleHeader}>
                  <label className={styles.ruleLabel}>
                    <input
                      type="checkbox"
                      checked={config.enabledRules[rule.id] || false}
                      onChange={(e) => handleRuleToggle(rule.id, e.target.checked)}
                      className={styles.ruleCheckbox}
                    />
                    <span className={styles.ruleName}>{rule.name}</span>
                  </label>
                  <button
                    onClick={() => removeCustomRule(rule.id)}
                    className={styles.removeRuleButton}
                    title="Remove custom rule"
                  >
                    ✕
                  </button>
                </div>
                <div className={styles.customRuleDetails}>
                  <span className={styles.rulePattern}>Pattern: {rule.pattern}</span>
                  <span className={`${styles.ruleSeverity} ${styles[rule.severity]}`}>
                    {rule.severity}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className={styles.configRow}>
        <button
          onClick={() => setShowCustomRuleDialog(true)}
          className={styles.addRuleButton}
        >
          <Plus className="w-4 h-4" />
          Add Custom Rule
        </button>
      </div>

      {showCustomRuleDialog && (
        <div className={styles.customRuleDialog}>
          <div className={styles.dialogContent}>
            <h3>Add Custom Validation Rule</h3>
            <div className={styles.dialogForm}>
              <input
                type="text"
                value={newRule.name || ''}
                onChange={(e) => setNewRule(prev => ({ ...prev, name: e.target.value }))}
                placeholder="Rule name..."
                className={styles.input}
              />
              <input
                type="text"
                value={newRule.description || ''}
                onChange={(e) => setNewRule(prev => ({ ...prev, description: e.target.value }))}
                placeholder="Rule description..."
                className={styles.input}
              />
              <input
                type="text"
                value={newRule.pattern || ''}
                onChange={(e) => setNewRule(prev => ({ ...prev, pattern: e.target.value }))}
                placeholder="Validation pattern (regex)..."
                className={styles.input}
              />
              <select
                value={newRule.severity || 'warning'}
                onChange={(e) => setNewRule(prev => ({ ...prev, severity: e.target.value as CustomValidationRule['severity'] }))}
                className={styles.select}
              >
                <option value="info">Info</option>
                <option value="warning">Warning</option>
                <option value="error">Error</option>
              </select>
            </div>
            <div className={styles.dialogActions}>
              <button
                onClick={() => setShowCustomRuleDialog(false)}
                className={styles.cancelButton}
              >
                Cancel
              </button>
              <button
                onClick={addCustomRule}
                disabled={!newRule.name || !newRule.pattern}
                className={styles.saveButton}
              >
                Add Rule
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

// Connection Defaults Section
const ConnectionDefaultsSection: React.FC<{
  config: ConnectionDefaults;
  onChange: (config: ConnectionDefaults) => void;
}> = ({ config, onChange }) => {
  const handleChange = (updates: Partial<ConnectionDefaults>) => {
    onChange({ ...config, ...updates });
  };

  return (
    <div className={styles.configGrid}>
      <div className={styles.configRow}>
        <ConfigTooltip content="Convention for naming electrical nets">
          <label className={styles.selectLabel}>
            <span>Net Naming Convention</span>
            <select
              value={config.netNamingConvention}
              onChange={(e) => handleChange({ netNamingConvention: e.target.value })}
              className={styles.select}
            >
              <option value="UPPERCASE_UNDERSCORE">UPPERCASE_UNDERSCORE</option>
              <option value="lowercase_underscore">lowercase_underscore</option>
              <option value="CamelCase">CamelCase</option>
              <option value="kebab-case">kebab-case</option>
              <option value="custom">Custom Pattern</option>
            </select>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Automatically connect power and ground pins">
          <label className={styles.toggleLabel}>
            <input
              type="checkbox"
              checked={config.autoConnectPower}
              onChange={(e) => handleChange({ autoConnectPower: e.target.checked })}
              className={styles.toggle}
            />
            <span>Auto-connect Power Rails</span>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="How components should be grouped in the schematic">
          <label className={styles.selectLabel}>
            <span>Component Grouping</span>
            <select
              value={config.componentGrouping}
              onChange={(e) => handleChange({ componentGrouping: e.target.value as ConnectionDefaults['componentGrouping'] })}
              className={styles.select}
            >
              <option value="none">No Grouping</option>
              <option value="functional">Functional Groups</option>
              <option value="physical">Physical Location</option>
              <option value="electrical">Electrical Domain</option>
            </select>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Color scheme for connection visualization">
          <label className={styles.selectLabel}>
            <span>Connection Color Scheme</span>
            <select
              value={config.colorScheme}
              onChange={(e) => handleChange({ colorScheme: e.target.value as ConnectionDefaults['colorScheme'] })}
              className={styles.select}
            >
              <option value="default">Default Colors</option>
              <option value="functional">Functional Colors</option>
              <option value="voltage">Voltage Level Colors</option>
              <option value="custom">Custom Scheme</option>
            </select>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Default style for drawing wires">
          <label className={styles.selectLabel}>
            <span>Wire Style</span>
            <select
              value={config.defaultWireStyle}
              onChange={(e) => handleChange({ defaultWireStyle: e.target.value as ConnectionDefaults['defaultWireStyle'] })}
              className={styles.select}
            >
              <option value="straight">Straight Lines</option>
              <option value="orthogonal">Orthogonal (90° angles)</option>
              <option value="curved">Curved Lines</option>
            </select>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Style for wire junction points">
          <label className={styles.selectLabel}>
            <span>Junction Style</span>
            <select
              value={config.junctionStyle}
              onChange={(e) => handleChange({ junctionStyle: e.target.value as ConnectionDefaults['junctionStyle'] })}
              className={styles.select}
            >
              <option value="dot">Dot</option>
              <option value="cross">Cross</option>
              <option value="none">None</option>
            </select>
          </label>
        </ConfigTooltip>
      </div>
    </div>
  );
};

// UI Preferences Section
const UIPreferencesSection: React.FC<{
  config: UIPreferences;
  onChange: (config: UIPreferences) => void;
}> = ({ config, onChange }) => {
  const handleChange = (updates: Partial<UIPreferences>) => {
    onChange({ ...config, ...updates });
  };

  const handleAccessibilityChange = (updates: Partial<UIPreferences['accessibility']>) => {
    handleChange({
      accessibility: { ...config.accessibility, ...updates }
    });
  };

  return (
    <div className={styles.configGrid}>
      <div className={styles.configRow}>
        <ConfigTooltip content="Interface theme preference">
          <label className={styles.selectLabel}>
            <span>Theme</span>
            <select
              value={config.theme}
              onChange={(e) => handleChange({ theme: e.target.value as UIPreferences['theme'] })}
              className={styles.select}
            >
              <option value="light">Light Theme</option>
              <option value="dark">Dark Theme</option>
              <option value="auto">System Default</option>
            </select>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Primary layout style for the wizard">
          <label className={styles.selectLabel}>
            <span>Layout Style</span>
            <select
              value={config.layout}
              onChange={(e) => handleChange({ layout: e.target.value as UIPreferences['layout'] })}
              className={styles.select}
            >
              <option value="table">Table View</option>
              <option value="visual">Visual Editor</option>
              <option value="hybrid">Hybrid View</option>
            </select>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Level of detail shown for components">
          <label className={styles.selectLabel}>
            <span>Component Display</span>
            <select
              value={config.componentDisplayStyle}
              onChange={(e) => handleChange({ componentDisplayStyle: e.target.value as UIPreferences['componentDisplayStyle'] })}
              className={styles.select}
            >
              <option value="minimal">Minimal Info</option>
              <option value="compact">Compact View</option>
              <option value="detailed">Detailed View</option>
            </select>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Thickness of connection lines">
          <label className={styles.selectLabel}>
            <span>Connection Line Style</span>
            <select
              value={config.connectionLineStyle}
              onChange={(e) => handleChange({ connectionLineStyle: e.target.value as UIPreferences['connectionLineStyle'] })}
              className={styles.select}
            >
              <option value="thin">Thin Lines</option>
              <option value="medium">Medium Lines</option>
              <option value="thick">Thick Lines</option>
            </select>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Speed of UI animations and transitions">
          <label className={styles.sliderLabel}>
            <span>Animation Speed: {config.animationSpeed.toFixed(1)}x</span>
            <input
              type="range"
              min="0.1"
              max="2.0"
              step="0.1"
              value={config.animationSpeed}
              onChange={(e) => handleChange({ animationSpeed: parseFloat(e.target.value) })}
              className={styles.slider}
            />
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Show helpful tooltips throughout the interface">
          <label className={styles.toggleLabel}>
            <input
              type="checkbox"
              checked={config.showTooltips}
              onChange={(e) => handleChange({ showTooltips: e.target.checked })}
              className={styles.toggle}
            />
            <span>Show Tooltips</span>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Use compact layout to save screen space">
          <label className={styles.toggleLabel}>
            <input
              type="checkbox"
              checked={config.compactMode}
              onChange={(e) => handleChange({ compactMode: e.target.checked })}
              className={styles.toggle}
            />
            <span>Compact Mode</span>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.accessibilitySection}>
        <h4>Accessibility Options</h4>
        <div className={styles.accessibilityGrid}>
          <ConfigTooltip content="Increase contrast for better visibility">
            <label className={styles.toggleLabel}>
              <input
                type="checkbox"
                checked={config.accessibility.highContrast}
                onChange={(e) => handleAccessibilityChange({ highContrast: e.target.checked })}
                className={styles.toggle}
              />
              <span>High Contrast</span>
            </label>
          </ConfigTooltip>

          <ConfigTooltip content="Use larger text throughout the interface">
            <label className={styles.toggleLabel}>
              <input
                type="checkbox"
                checked={config.accessibility.largeText}
                onChange={(e) => handleAccessibilityChange({ largeText: e.target.checked })}
                className={styles.toggle}
              />
              <span>Large Text</span>
            </label>
          </ConfigTooltip>

          <ConfigTooltip content="Reduce animations for motion sensitivity">
            <label className={styles.toggleLabel}>
              <input
                type="checkbox"
                checked={config.accessibility.reducedMotion}
                onChange={(e) => handleAccessibilityChange({ reducedMotion: e.target.checked })}
                className={styles.toggle}
              />
              <span>Reduced Motion</span>
            </label>
          </ConfigTooltip>

          <ConfigTooltip content="Optimize interface for screen readers">
            <label className={styles.toggleLabel}>
              <input
                type="checkbox"
                checked={config.accessibility.screenReader}
                onChange={(e) => handleAccessibilityChange({ screenReader: e.target.checked })}
                className={styles.toggle}
              />
              <span>Screen Reader Support</span>
            </label>
          </ConfigTooltip>
        </div>
      </div>
    </div>
  );
};

// Advanced Options Section
const AdvancedOptionsSection: React.FC<{
  config: AdvancedOptions;
  onChange: (config: AdvancedOptions) => void;
}> = ({ config, onChange }) => {
  const handleChange = (updates: Partial<AdvancedOptions>) => {
    onChange({ ...config, ...updates });
  };

  return (
    <div className={styles.configGrid}>
      <div className={styles.configRow}>
        <ConfigTooltip content="Enable debug mode for troubleshooting">
          <label className={styles.toggleLabel}>
            <input
              type="checkbox"
              checked={config.debugMode}
              onChange={(e) => handleChange({ debugMode: e.target.checked })}
              className={styles.toggle}
            />
            <span>Debug Mode</span>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Level of detail in console logging">
          <label className={styles.selectLabel}>
            <span>Logging Verbosity</span>
            <select
              value={config.loggingVerbosity}
              onChange={(e) => handleChange({ loggingVerbosity: e.target.value as AdvancedOptions['loggingVerbosity'] })}
              className={styles.select}
            >
              <option value="minimal">Minimal - Errors only</option>
              <option value="normal">Normal - Standard logging</option>
              <option value="verbose">Verbose - Detailed logging</option>
              <option value="debug">Debug - All logging</option>
            </select>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Enable performance optimizations">
          <label className={styles.toggleLabel}>
            <input
              type="checkbox"
              checked={config.performanceOptimizations}
              onChange={(e) => handleChange({ performanceOptimizations: e.target.checked })}
              className={styles.toggle}
            />
            <span>Performance Optimizations</span>
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Cache data to improve performance">
          <label className={styles.toggleLabel}>
            <input
              type="checkbox"
              checked={config.cacheEnabled}
              onChange={(e) => handleChange({ cacheEnabled: e.target.checked })}
              className={styles.toggle}
            />
            <span>Enable Caching</span>
          </label>
        </ConfigTooltip>
      </div>

      {config.cacheEnabled && (
        <div className={styles.configRow}>
          <ConfigTooltip content="Maximum number of items to cache">
            <label className={styles.inputLabel}>
              <span>Cache Size</span>
              <input
                type="number"
                min="10"
                max="1000"
                value={config.cacheSize}
                onChange={(e) => handleChange({ cacheSize: parseInt(e.target.value) })}
                className={styles.input}
              />
            </label>
          </ConfigTooltip>
        </div>
      )}

      <div className={styles.configRow}>
        <ConfigTooltip content="Timeout for API requests (milliseconds)">
          <label className={styles.inputLabel}>
            <span>API Timeout (ms)</span>
            <input
              type="number"
              min="5000"
              max="120000"
              step="1000"
              value={config.apiTimeout}
              onChange={(e) => handleChange({ apiTimeout: parseInt(e.target.value) })}
              className={styles.input}
            />
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Maximum simultaneous API requests">
          <label className={styles.inputLabel}>
            <span>Max Concurrent Requests</span>
            <input
              type="number"
              min="1"
              max="10"
              value={config.maxConcurrentRequests}
              onChange={(e) => handleChange({ maxConcurrentRequests: parseInt(e.target.value) })}
              className={styles.input}
            />
          </label>
        </ConfigTooltip>
      </div>

      <div className={styles.configRow}>
        <ConfigTooltip content="Automatically save progress">
          <label className={styles.toggleLabel}>
            <input
              type="checkbox"
              checked={config.autoSave}
              onChange={(e) => handleChange({ autoSave: e.target.checked })}
              className={styles.toggle}
            />
            <span>Auto-save Progress</span>
          </label>
        </ConfigTooltip>
      </div>

      {config.autoSave && (
        <div className={styles.configRow}>
          <ConfigTooltip content="How often to auto-save (seconds)">
            <label className={styles.inputLabel}>
              <span>Auto-save Interval (seconds)</span>
              <input
                type="number"
                min="10"
                max="300"
                step="10"
                value={config.autoSaveInterval}
                onChange={(e) => handleChange({ autoSaveInterval: parseInt(e.target.value) })}
                className={styles.input}
              />
            </label>
          </ConfigTooltip>
        </div>
      )}
    </div>
  );
};

// Help Integration Section
const HelpSection: React.FC = () => {
  return (
    <div className={styles.helpSection}>
      <div className={styles.helpContent}>
        <div className={styles.helpItem}>
          <BookOpen className="w-5 h-5" />
          <div>
            <h4>Documentation</h4>
            <p>Complete wizard documentation and tutorials</p>
            <a href="/docs/wizard" target="_blank" className={styles.helpLink}>
              View Documentation <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </div>

        <div className={styles.helpItem}>
          <Play className="w-5 h-5" />
          <div>
            <h4>Video Tutorials</h4>
            <p>Step-by-step video guides for complex features</p>
            <a href="/tutorials/wizard" target="_blank" className={styles.helpLink}>
              Watch Tutorials <ExternalLink className="w-3 h-3" />
            </a>
          </div>
        </div>

        <div className={styles.helpItem}>
          <HelpCircle className="w-5 h-5" />
          <div>
            <h4>Interactive Help</h4>
            <p>Contextual help and feature explanations</p>
            <button className={styles.helpButton}>
              Start Interactive Tour
            </button>
          </div>
        </div>

        <div className={styles.helpItem}>
          <Info className="w-5 h-5" />
          <div>
            <h4>Keyboard Shortcuts</h4>
            <p>Learn keyboard shortcuts for faster workflow</p>
            <button className={styles.helpButton}>
              Show Shortcuts
            </button>
          </div>
        </div>
      </div>

      <div className={styles.settingsInfo}>
        <h4>Configuration Tips</h4>
        <ul>
          <li>• Start with a built-in preset for your experience level</li>
          <li>• Enable AI assistance for intelligent suggestions</li>
          <li>• Adjust validation strictness based on your project needs</li>
          <li>• Save custom presets for different project types</li>
          <li>• Export settings to share with your team</li>
        </ul>
      </div>
    </div>
  );
};

// Main WizardConfig Component
const WizardConfig: React.FC<WizardConfigProps> = ({
  isOpen,
  onClose,
  currentConfig,
  onConfigChange,
  onSave,
  onReset,
  className
}) => {
  // State for expanded sections
  const [expandedSections, setExpandedSections] = useState<Record<string, boolean>>({
    ai: true,
    validation: false,
    connections: false,
    ui: false,
    advanced: false,
    presets: false,
    help: false
  });

  // State for current working config
  const [workingConfig, setWorkingConfig] = useState(currentConfig);
  
  // State for presets
  const [customPresets, setCustomPresets] = useState<ConfigurationPreset[]>([]);
  const [selectedPreset, setSelectedPreset] = useState<string>('');
  
  // State for warnings and validation
  const [configWarnings, setConfigWarnings] = useState<Record<string, string[]>>({});
  
  // State for UI
  const [showPresetDialog, setShowPresetDialog] = useState(false);
  const [newPresetName, setNewPresetName] = useState('');
  const [importExportMode, setImportExportMode] = useState<'import' | 'export' | null>(null);

  // Update working config when props change
  useEffect(() => {
    setWorkingConfig(currentConfig);
  }, [currentConfig]);

  // Load custom presets from localStorage
  useEffect(() => {
    const savedPresets = localStorage.getItem('wizard-custom-presets');
    if (savedPresets) {
      try {
        const presets = JSON.parse(savedPresets);
        setCustomPresets(presets);
      } catch (error) {
        console.error('Failed to load custom presets:', error);
      }
    }
  }, []);

  // Validate configuration and generate warnings
  const validateConfig = useCallback(() => {
    const warnings: Record<string, string[]> = {};

    // AI validation
    if (workingConfig.ai.enabled) {
      if (workingConfig.ai.confidenceThreshold < 50) {
        warnings.ai = warnings.ai || [];
        warnings.ai.push('Low confidence threshold may result in poor AI suggestions');
      }
      if (workingConfig.ai.autoApplySuggestions && workingConfig.ai.confidenceThreshold < 80) {
        warnings.ai = warnings.ai || [];
        warnings.ai.push('Auto-apply enabled with low confidence threshold is risky');
      }
    }

    // Validation warnings
    if (workingConfig.validation.strictnessLevel === 'relaxed' && !workingConfig.validation.allowOverrides) {
      warnings.validation = warnings.validation || [];
      warnings.validation.push('Relaxed validation without override capability may miss issues');
    }

    // Performance warnings
    if (workingConfig.advanced.maxConcurrentRequests > 5) {
      warnings.advanced = warnings.advanced || [];
      warnings.advanced.push('High concurrent requests may impact performance');
    }

    setConfigWarnings(warnings);
  }, [workingConfig]);

  useEffect(() => {
    validateConfig();
  }, [validateConfig]);

  // Toggle section expansion
  const toggleSection = (section: string) => {
    setExpandedSections(prev => ({
      ...prev,
      [section]: !prev[section]
    }));
  };

  // Handle config changes
  const handleConfigChange = (section: keyof typeof workingConfig, updates: any) => {
    const newConfig = {
      ...workingConfig,
      [section]: { ...workingConfig[section], ...updates }
    };
    setWorkingConfig(newConfig);
    onConfigChange(newConfig);
  };

  // Handle save
  const handleSave = () => {
    onSave(workingConfig);
    onClose();
  };

  // Handle reset
  const handleReset = () => {
    const defaultConfig = {
      ai: DEFAULT_AI_CONFIG,
      validation: DEFAULT_VALIDATION_CONFIG,
      connections: DEFAULT_CONNECTION_DEFAULTS,
      ui: DEFAULT_UI_PREFERENCES,
      advanced: DEFAULT_ADVANCED_OPTIONS
    };
    setWorkingConfig(defaultConfig);
    onConfigChange(defaultConfig);
    onReset();
  };

  // Save preset
  const savePreset = () => {
    if (!newPresetName.trim()) return;

    const newPreset: ConfigurationPreset = {
      id: `custom_${Date.now()}`,
      name: newPresetName.trim(),
      description: `Custom preset created on ${new Date().toLocaleDateString()}`,
      category: 'custom',
      isDefault: false,
      isReadonly: false,
      aiConfig: workingConfig.ai,
      validationConfig: workingConfig.validation,
      connectionDefaults: workingConfig.connections,
      uiPreferences: workingConfig.ui,
      advancedOptions: workingConfig.advanced,
      createdAt: new Date(),
      updatedAt: new Date(),
      version: '1.0'
    };

    const updatedPresets = [...customPresets, newPreset];
    setCustomPresets(updatedPresets);
    localStorage.setItem('wizard-custom-presets', JSON.stringify(updatedPresets));
    setNewPresetName('');
    setShowPresetDialog(false);
  };

  // Load preset
  const loadPreset = (presetId: string) => {
    const allPresets = [...BUILT_IN_PRESETS, ...customPresets];
    const preset = allPresets.find(p => p.id === presetId);
    if (preset) {
      const newConfig = {
        ai: preset.aiConfig,
        validation: preset.validationConfig,
        connections: preset.connectionDefaults,
        ui: preset.uiPreferences,
        advanced: preset.advancedOptions
      };
      setWorkingConfig(newConfig);
      onConfigChange(newConfig);
      setSelectedPreset(presetId);
    }
  };

  // Export settings
  const exportSettings = () => {
    const exportData = {
      version: '1.0',
      exportedAt: new Date().toISOString(),
      config: workingConfig,
      customPresets
    };
    
    const blob = new Blob([JSON.stringify(exportData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `wizard-config-${new Date().toISOString().split('T')[0]}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  // Import settings
  const importSettings = (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (e) => {
      try {
        const importData = JSON.parse(e.target?.result as string);
        if (importData.config) {
          setWorkingConfig(importData.config);
          onConfigChange(importData.config);
        }
        if (importData.customPresets) {
          const mergedPresets = [...customPresets, ...importData.customPresets];
          setCustomPresets(mergedPresets);
          localStorage.setItem('wizard-custom-presets', JSON.stringify(mergedPresets));
        }
        setImportExportMode(null);
      } catch (error) {
        console.error('Failed to import settings:', error);
        alert('Failed to import settings. Please check the file format.');
      }
    };
    reader.readAsText(file);
  };

  if (!isOpen) return null;

  return (
    <div className={styles.configOverlay}>
      <div className={`${styles.configModal} ${className || ''}`}>
        {/* Header */}
        <div className={styles.configHeader}>
          <div className={styles.headerLeft}>
            <Settings className="w-6 h-6" />
            <h2>Wizard Configuration</h2>
          </div>
          <div className={styles.headerActions}>
            <button
              onClick={exportSettings}
              className={styles.iconButton}
              title="Export Settings"
            >
              <Download className="w-4 h-4" />
            </button>
            <label className={styles.iconButton} title="Import Settings">
              <Upload className="w-4 h-4" />
              <input
                type="file"
                accept=".json"
                onChange={importSettings}
                style={{ display: 'none' }}
              />
            </label>
            <button
              onClick={handleReset}
              className={styles.iconButton}
              title="Reset to Defaults"
            >
              <RotateCcw className="w-4 h-4" />
            </button>
            <button
              onClick={onClose}
              className={styles.closeButton}
            >
              ✕
            </button>
          </div>
        </div>

        {/* Content */}
        <div className={styles.configContent}>
          {/* Presets Section */}
          <SettingsSection
            title="Presets"
            icon={<FileText className="w-5 h-5" />}
            isExpanded={expandedSections.presets}
            onToggle={() => toggleSection('presets')}
          >
            <div className={styles.presetsGrid}>
              <div className={styles.presetSelector}>
                <label className={styles.selectLabel}>
                  <span>Load Preset</span>
                  <select
                    value={selectedPreset}
                    onChange={(e) => loadPreset(e.target.value)}
                    className={styles.select}
                  >
                    <option value="">Select a preset...</option>
                    <optgroup label="Built-in Presets">
                      {BUILT_IN_PRESETS.map(preset => (
                        <option key={preset.id} value={preset.id}>
                          {preset.name} - {preset.description}
                        </option>
                      ))}
                    </optgroup>
                    {customPresets.length > 0 && (
                      <optgroup label="Custom Presets">
                        {customPresets.map(preset => (
                          <option key={preset.id} value={preset.id}>
                            {preset.name} - {preset.description}
                          </option>
                        ))}
                      </optgroup>
                    )}
                  </select>
                </label>
              </div>
              
              <div className={styles.presetActions}>
                <button
                  onClick={() => setShowPresetDialog(true)}
                  className={styles.presetButton}
                >
                  <Save className="w-4 h-4" />
                  Save as Preset
                </button>
              </div>
            </div>
          </SettingsSection>

          {/* AI Configuration */}
          <SettingsSection
            title="AI Configuration"
            icon={<Brain className="w-5 h-5" />}
            isExpanded={expandedSections.ai}
            onToggle={() => toggleSection('ai')}
            hasWarnings={!!configWarnings.ai}
          >
            <AIConfigSection
              config={workingConfig.ai}
              onChange={(config) => handleConfigChange('ai', config)}
            />
            {configWarnings.ai && (
              <div className={styles.warningBox}>
                <AlertTriangle className="w-4 h-4" />
                <ul>
                  {configWarnings.ai.map((warning, index) => (
                    <li key={index}>{warning}</li>
                  ))}
                </ul>
              </div>
            )}
          </SettingsSection>

          {/* Validation Configuration */}
          <SettingsSection
            title="Validation Settings"
            icon={<Shield className="w-5 h-5" />}
            isExpanded={expandedSections.validation}
            onToggle={() => toggleSection('validation')}
            hasWarnings={!!configWarnings.validation}
          >
            <ValidationConfigSection
              config={workingConfig.validation}
              onChange={(config) => handleConfigChange('validation', config)}
            />
            {configWarnings.validation && (
              <div className={styles.warningBox}>
                <AlertTriangle className="w-4 h-4" />
                <ul>
                  {configWarnings.validation.map((warning, index) => (
                    <li key={index}>{warning}</li>
                  ))}
                </ul>
              </div>
            )}
          </SettingsSection>

          {/* Connection Defaults */}
          <SettingsSection
            title="Connection Defaults"
            icon={<Zap className="w-5 h-5" />}
            isExpanded={expandedSections.connections}
            onToggle={() => toggleSection('connections')}
          >
            <ConnectionDefaultsSection
              config={workingConfig.connections}
              onChange={(config) => handleConfigChange('connections', config)}
            />
          </SettingsSection>

          {/* UI Preferences */}
          <SettingsSection
            title="UI Preferences"
            icon={<Palette className="w-5 h-5" />}
            isExpanded={expandedSections.ui}
            onToggle={() => toggleSection('ui')}
          >
            <UIPreferencesSection
              config={workingConfig.ui}
              onChange={(config) => handleConfigChange('ui', config)}
            />
          </SettingsSection>

          {/* Advanced Options */}
          <SettingsSection
            title="Advanced Options"
            icon={<Cog className="w-5 h-5" />}
            isExpanded={expandedSections.advanced}
            onToggle={() => toggleSection('advanced')}
            hasWarnings={!!configWarnings.advanced}
          >
            <AdvancedOptionsSection
              config={workingConfig.advanced}
              onChange={(config) => handleConfigChange('advanced', config)}
            />
            {configWarnings.advanced && (
              <div className={styles.warningBox}>
                <AlertTriangle className="w-4 h-4" />
                <ul>
                  {configWarnings.advanced.map((warning, index) => (
                    <li key={index}>{warning}</li>
                  ))}
                </ul>
              </div>
            )}
          </SettingsSection>

          {/* Help Integration */}
          <SettingsSection
            title="Help & Support"
            icon={<HelpCircle className="w-5 h-5" />}
            isExpanded={expandedSections.help}
            onToggle={() => toggleSection('help')}
          >
            <HelpSection />
          </SettingsSection>
        </div>

        {/* Footer */}
        <div className={styles.configFooter}>
          <div className={styles.footerLeft}>
            {Object.keys(configWarnings).length > 0 && (
              <div className={styles.warningIndicator}>
                <AlertTriangle className="w-4 h-4 text-yellow-500" />
                <span>{Object.values(configWarnings).flat().length} warnings</span>
              </div>
            )}
          </div>
          <div className={styles.footerActions}>
            <button onClick={onClose} className={styles.cancelButton}>
              Cancel
            </button>
            <button onClick={handleSave} className={styles.saveButton}>
              <Save className="w-4 h-4" />
              Save Configuration
            </button>
          </div>
        </div>

        {/* Preset Save Dialog */}
        {showPresetDialog && (
          <div className={styles.presetDialog}>
            <div className={styles.dialogContent}>
              <h3>Save Current Settings as Preset</h3>
              <input
                type="text"
                value={newPresetName}
                onChange={(e) => setNewPresetName(e.target.value)}
                placeholder="Enter preset name..."
                className={styles.input}
                autoFocus
              />
              <div className={styles.dialogActions}>
                <button
                  onClick={() => setShowPresetDialog(false)}
                  className={styles.cancelButton}
                >
                  Cancel
                </button>
                <button
                  onClick={savePreset}
                  disabled={!newPresetName.trim()}
                  className={styles.saveButton}
                >
                  Save Preset
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default WizardConfig;