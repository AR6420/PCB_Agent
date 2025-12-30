/**
 * Validation Status - Real-Time Connection Validation Feedback
 * 
 * Comprehensive validation component that provides real-time feedback for electrical
 * connections with severity categorization, quick fixes, navigation, and override management.
 */

import React, { useState, useMemo, useCallback, useEffect, useRef } from 'react';
import {
  ValidationIssue,
  ValidationSeverity,
  Connection,
  ComponentData,
  ConnectionCategory
} from './ConnectionWizard.types';
import { useWizard } from './WizardContext';
import styles from './ConnectionWizard.module.css';

interface ValidationStatusProps {
  connections: Connection[];
  components: ComponentData[];
  validationResults: ValidationIssue[];
  onHighlightConnection: (connectionIndex: number) => void;
  onNavigateToConnection: (connectionIndex: number) => void;
  onApplyQuickFix: (issueId: string, fixAction: QuickFixAction) => void;
  onOverrideIssue: (issueId: string, justification: string) => void;
  onValidationRuleToggle: (ruleId: string, enabled: boolean) => void;
  isValidating?: boolean;
  className?: string;
}

interface QuickFixAction {
  id: string;
  type: 'add_component' | 'modify_connection' | 'set_property' | 'connect_pin';
  description: string;
  parameters: Record<string, any>;
  confidence: number;
}

interface ValidationRule {
  id: string;
  name: string;
  description: string;
  category: 'electrical' | 'mechanical' | 'thermal' | 'design';
  severity: ValidationSeverity;
  enabled: boolean;
  configurable: boolean;
  parameters?: Record<string, any>;
}

interface ValidationSummary {
  total: number;
  errors: number;
  warnings: number;
  info: number;
  completeness: number;
  overrides: number;
}

interface ValidationHistoryEntry {
  timestamp: Date;
  summary: ValidationSummary;
  issues: ValidationIssue[];
  connectionCount: number;
  action: 'add' | 'modify' | 'delete' | 'validate';
}

interface IssueGroup {
  type: string;
  severity: ValidationSeverity;
  count: number;
  issues: ValidationIssue[];
  quickFixes: QuickFixAction[];
}

interface OverrideRecord {
  issueId: string;
  timestamp: Date;
  user: string;
  justification: string;
  reviewed: boolean;
}

// Default validation rules
const DEFAULT_VALIDATION_RULES: ValidationRule[] = [
  {
    id: 'floating_pins',
    name: 'Floating Pins',
    description: 'Detect pins that are not connected to any net',
    category: 'electrical',
    severity: ValidationSeverity.WARNING,
    enabled: true,
    configurable: false
  },
  {
    id: 'power_connections',
    name: 'Power Connection Validation',
    description: 'Validate power supply connections and decoupling',
    category: 'electrical',
    severity: ValidationSeverity.ERROR,
    enabled: true,
    configurable: true,
    parameters: { 'min_decoupling_capacitors': 1, 'max_voltage_difference': 0.5 }
  },
  {
    id: 'led_current_limiting',
    name: 'LED Current Limiting',
    description: 'Ensure LEDs have appropriate current limiting resistors',
    category: 'electrical',
    severity: ValidationSeverity.ERROR,
    enabled: true,
    configurable: true,
    parameters: { 'min_resistance': 220, 'max_current': 0.02 }
  },
  {
    id: 'crystal_load_capacitors',
    name: 'Crystal Load Capacitors',
    description: 'Verify crystal oscillators have proper load capacitors',
    category: 'electrical',
    severity: ValidationSeverity.WARNING,
    enabled: true,
    configurable: true,
    parameters: { 'typical_load_capacitance': 22e-12 }
  },
  {
    id: 'pull_up_resistors',
    name: 'Pull-up Resistors',
    description: 'Check for missing pull-up resistors on open-drain signals',
    category: 'electrical',
    severity: ValidationSeverity.WARNING,
    enabled: true,
    configurable: true,
    parameters: { 'typical_pull_up': 10000 }
  },
  {
    id: 'net_naming',
    name: 'Net Naming Convention',
    description: 'Validate net names follow project conventions',
    category: 'design',
    severity: ValidationSeverity.INFO,
    enabled: true,
    configurable: true,
    parameters: { 'pattern': '^[A-Z][A-Z0-9_]*$' }
  }
];

// Quick fix templates
const QUICK_FIX_TEMPLATES: Record<string, QuickFixAction[]> = {
  'floating_pins': [
    {
      id: 'connect_to_ground',
      type: 'connect_pin',
      description: 'Connect unused pin to ground',
      parameters: { target_net: 'GND' },
      confidence: 0.8
    },
    {
      id: 'add_pull_up',
      type: 'add_component',
      description: 'Add pull-up resistor',
      parameters: { component_type: 'resistor', value: '10k', connect_to: 'VCC' },
      confidence: 0.7
    }
  ],
  'led_current_limiting': [
    {
      id: 'add_current_resistor',
      type: 'add_component',
      description: 'Add 330Ω current limiting resistor',
      parameters: { component_type: 'resistor', value: '330', position: 'series' },
      confidence: 0.9
    }
  ],
  'crystal_load_capacitors': [
    {
      id: 'add_load_caps',
      type: 'add_component',
      description: 'Add 22pF load capacitors',
      parameters: { component_type: 'capacitor', value: '22pF', count: 2 },
      confidence: 0.85
    }
  ]
};

// Validation Summary Component
const ValidationSummaryPanel: React.FC<{
  summary: ValidationSummary;
  isValidating: boolean;
  onExpandToggle: () => void;
  isExpanded: boolean;
}> = ({ summary, isValidating, onExpandToggle, isExpanded }) => {
  const overallStatus = summary.errors > 0 ? 'error' : summary.warnings > 0 ? 'warning' : 'valid';
  
  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'valid': return '✅';
      case 'warning': return '⚠️';
      case 'error': return '❌';
      default: return '🔍';
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'valid': return '#10b981';
      case 'warning': return '#f59e0b';
      case 'error': return '#ef4444';
      default: return '#6b7280';
    }
  };

  return (
    <div className={styles.validationSummary}>
      <div className={styles.summaryHeader} onClick={onExpandToggle}>
        <div className={styles.statusIndicator}>
          {isValidating ? (
            <div className={styles.validatingSpinner} />
          ) : (
            <span className={styles.statusIcon} style={{ color: getStatusColor(overallStatus) }}>
              {getStatusIcon(overallStatus)}
            </span>
          )}
          <div className={styles.statusText}>
            <h3>Validation Status</h3>
            <p>{isValidating ? 'Validating...' : `${summary.total} issues found`}</p>
          </div>
        </div>
        
        <div className={styles.issueCounts}>
          {summary.errors > 0 && (
            <span className={`${styles.issueCount} ${styles.errorCount}`}>
              ❌ {summary.errors}
            </span>
          )}
          {summary.warnings > 0 && (
            <span className={`${styles.issueCount} ${styles.warningCount}`}>
              ⚠️ {summary.warnings}
            </span>
          )}
          {summary.info > 0 && (
            <span className={`${styles.issueCount} ${styles.infoCount}`}>
              ℹ️ {summary.info}
            </span>
          )}
          {summary.overrides > 0 && (
            <span className={`${styles.issueCount} ${styles.overrideCount}`}>
              🔒 {summary.overrides}
            </span>
          )}
        </div>
        
        <span className={styles.expandIcon}>
          {isExpanded ? '▼' : '▶'}
        </span>
      </div>

      {!isValidating && (
        <div className={styles.progressContainer}>
          <div className={styles.progressBar}>
            <div 
              className={styles.progressFill}
              style={{ width: `${summary.completeness}%` }}
            />
          </div>
          <span className={styles.progressText}>{summary.completeness.toFixed(0)}% validated</span>
        </div>
      )}
    </div>
  );
};

// Issue Group Component
const IssueGroupComponent: React.FC<{
  group: IssueGroup;
  onIssueClick: (issue: ValidationIssue) => void;
  onQuickFix: (issue: ValidationIssue, fix: QuickFixAction) => void;
  onOverride: (issue: ValidationIssue) => void;
  selectedIssueId?: string;
}> = ({ group, onIssueClick, onQuickFix, onOverride, selectedIssueId }) => {
  const [expanded, setExpanded] = useState(false);

  const getSeverityIcon = (severity: ValidationSeverity) => {
    switch (severity) {
      case 'error': return '❌';
      case 'warning': return '⚠️';
      case 'info': return 'ℹ️';
      default: return '🔍';
    }
  };

  const getSeverityColor = (severity: ValidationSeverity) => {
    switch (severity) {
      case 'error': return '#ef4444';
      case 'warning': return '#f59e0b';
      case 'info': return '#3b82f6';
      default: return '#6b7280';
    }
  };

  return (
    <div className={styles.issueGroup}>
      <div 
        className={styles.groupHeader}
        onClick={() => setExpanded(!expanded)}
      >
        <div className={styles.groupInfo}>
          <span 
            className={styles.severityIcon}
            style={{ color: getSeverityColor(group.severity) }}
          >
            {getSeverityIcon(group.severity)}
          </span>
          <span className={styles.groupTitle}>{group.type}</span>
          <span className={styles.groupCount}>({group.count})</span>
        </div>
        
        <div className={styles.groupActions}>
          {group.quickFixes.length > 0 && (
            <span className={styles.fixAvailable}>⚡ Fix available</span>
          )}
          <span className={styles.expandIcon}>
            {expanded ? '▼' : '▶'}
          </span>
        </div>
      </div>

      {expanded && (
        <div className={styles.groupContent}>
          {group.issues.map((issue, index) => (
            <div 
              key={issue.id || index}
              className={`${styles.issueItem} ${
                selectedIssueId === (issue.id || index.toString()) ? styles.selected : ''
              }`}
            >
              <div 
                className={styles.issueContent}
                onClick={() => onIssueClick(issue)}
              >
                <div className={styles.issueMessage}>{issue.message}</div>
                {issue.component_ref && (
                  <div className={styles.affectedComponent}>
                    📦 {issue.component_ref}
                  </div>
                )}
                {issue.net_name && (
                  <div className={styles.affectedNet}>
                    🔗 {issue.net_name}
                  </div>
                )}
                {issue.fix_suggestion && (
                  <div className={styles.fixSuggestion}>
                    💡 {issue.fix_suggestion}
                  </div>
                )}
              </div>

              <div className={styles.issueActions}>
                {group.quickFixes.map((fix, fixIndex) => (
                  <button
                    key={fixIndex}
                    onClick={() => onQuickFix(issue, fix)}
                    className={styles.quickFixButton}
                    title={fix.description}
                  >
                    ⚡ Fix
                  </button>
                ))}
                
                <button
                  onClick={() => onOverride(issue)}
                  className={styles.overrideButton}
                  title="Override this issue"
                >
                  🔒 Override
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

// Validation Rules Panel Component
const ValidationRulesPanel: React.FC<{
  rules: ValidationRule[];
  onRuleToggle: (ruleId: string, enabled: boolean) => void;
  onRuleConfig: (ruleId: string, parameters: Record<string, any>) => void;
}> = ({ rules, onRuleToggle, onRuleConfig }) => {
  const [selectedRule, setSelectedRule] = useState<string | null>(null);

  const getCategoryIcon = (category: string) => {
    switch (category) {
      case 'electrical': return '⚡';
      case 'mechanical': return '🔧';
      case 'thermal': return '🌡️';
      case 'design': return '🎨';
      default: return '📋';
    }
  };

  return (
    <div className={styles.validationRules}>
      <h4>📋 Validation Rules</h4>
      
      <div className={styles.rulesGrid}>
        {rules.map(rule => (
          <div key={rule.id} className={styles.ruleItem}>
            <div className={styles.ruleHeader}>
              <label className={styles.ruleToggle}>
                <input
                  type="checkbox"
                  checked={rule.enabled}
                  onChange={(e) => onRuleToggle(rule.id, e.target.checked)}
                />
                <span className={styles.categoryIcon}>
                  {getCategoryIcon(rule.category)}
                </span>
                <span className={styles.ruleName}>{rule.name}</span>
              </label>
              
              <span className={`${styles.ruleSeverity} ${styles[rule.severity]}`}>
                {rule.severity}
              </span>
            </div>
            
            <div className={styles.ruleDescription}>
              {rule.description}
            </div>
            
            {rule.configurable && (
              <button
                onClick={() => setSelectedRule(selectedRule === rule.id ? null : rule.id)}
                className={styles.configButton}
              >
                ⚙️ Configure
              </button>
            )}
            
            {selectedRule === rule.id && rule.parameters && (
              <div className={styles.ruleConfig}>
                {Object.entries(rule.parameters).map(([key, value]) => (
                  <div key={key} className={styles.configParam}>
                    <label>{key.replace(/_/g, ' ')}:</label>
                    <input
                      type={typeof value === 'number' ? 'number' : 'text'}
                      value={value}
                      onChange={(e) => {
                        const newValue = typeof value === 'number' 
                          ? parseFloat(e.target.value) || 0
                          : e.target.value;
                        onRuleConfig(rule.id, { ...rule.parameters, [key]: newValue });
                      }}
                      className={styles.configInput}
                    />
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

// Validation History Component
const ValidationHistoryPanel: React.FC<{
  history: ValidationHistoryEntry[];
  onRevertToEntry: (entry: ValidationHistoryEntry) => void;
  onExportReport: () => void;
}> = ({ history, onRevertToEntry, onExportReport }) => {
  const [selectedEntry, setSelectedEntry] = useState<ValidationHistoryEntry | null>(null);

  const formatTimestamp = (timestamp: Date) => {
    return timestamp.toLocaleString();
  };

  const getActionIcon = (action: string) => {
    switch (action) {
      case 'add': return '➕';
      case 'modify': return '✏️';
      case 'delete': return '❌';
      case 'validate': return '🔍';
      default: return '📝';
    }
  };

  return (
    <div className={styles.validationHistory}>
      <div className={styles.historyHeader}>
        <h4>📈 Validation History</h4>
        <button onClick={onExportReport} className={styles.exportButton}>
          📄 Export Report
        </button>
      </div>
      
      <div className={styles.historyTimeline}>
        {history.slice(0, 10).map((entry, index) => (
          <div 
            key={index}
            className={`${styles.historyEntry} ${
              selectedEntry === entry ? styles.selected : ''
            }`}
            onClick={() => setSelectedEntry(selectedEntry === entry ? null : entry)}
          >
            <div className={styles.entryTimestamp}>
              <span className={styles.actionIcon}>
                {getActionIcon(entry.action)}
              </span>
              {formatTimestamp(entry.timestamp)}
            </div>
            
            <div className={styles.entrySummary}>
              <span className={styles.connectionCount}>
                {entry.connectionCount} connections
              </span>
              <span className={styles.issuesSummary}>
                {entry.summary.errors}E {entry.summary.warnings}W {entry.summary.info}I
              </span>
            </div>
            
            {selectedEntry === entry && (
              <div className={styles.entryDetails}>
                <div className={styles.entryStats}>
                  <div>Total Issues: {entry.summary.total}</div>
                  <div>Completeness: {entry.summary.completeness.toFixed(0)}%</div>
                  <div>Overrides: {entry.summary.overrides}</div>
                </div>
                
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    onRevertToEntry(entry);
                  }}
                  className={styles.revertButton}
                >
                  ↶ Revert to this state
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

// Override Dialog Component
const OverrideDialog: React.FC<{
  issue: ValidationIssue;
  onSubmit: (justification: string) => void;
  onCancel: () => void;
}> = ({ issue, onSubmit, onCancel }) => {
  const [justification, setJustification] = useState('');

  const handleSubmit = () => {
    if (justification.trim()) {
      onSubmit(justification.trim());
    }
  };

  return (
    <div className={styles.overrideDialog}>
      <div className={styles.dialogContent}>
        <h4>Override Validation Issue</h4>
        
        <div className={styles.issueDetails}>
          <div className={styles.issueMessage}>{issue.message}</div>
          {issue.component_ref && (
            <div className={styles.affectedComponent}>
              Component: {issue.component_ref}
            </div>
          )}
          {issue.net_name && (
            <div className={styles.affectedNet}>
              Net: {issue.net_name}
            </div>
          )}
        </div>
        
        <div className={styles.justificationSection}>
          <label htmlFor="justification">Justification (required):</label>
          <textarea
            id="justification"
            value={justification}
            onChange={(e) => setJustification(e.target.value)}
            placeholder="Explain why this issue should be overridden..."
            className={styles.justificationInput}
            rows={4}
            required
          />
        </div>
        
        <div className={styles.dialogActions}>
          <button onClick={onCancel} className={styles.cancelButton}>
            Cancel
          </button>
          <button 
            onClick={handleSubmit}
            disabled={!justification.trim()}
            className={styles.submitButton}
          >
            Override Issue
          </button>
        </div>
      </div>
    </div>
  );
};

// Main Validation Status Component
const ValidationStatus: React.FC<ValidationStatusProps> = ({
  connections,
  components,
  validationResults,
  onHighlightConnection,
  onNavigateToConnection,
  onApplyQuickFix,
  onOverrideIssue,
  onValidationRuleToggle,
  isValidating = false,
  className
}) => {
  // Component state
  const [isExpanded, setIsExpanded] = useState(true);
  const [activeTab, setActiveTab] = useState<'issues' | 'rules' | 'history'>('issues');
  const [selectedIssueId, setSelectedIssueId] = useState<string | null>(null);
  const [overridingIssue, setOverridingIssue] = useState<ValidationIssue | null>(null);
  const [validationRules, setValidationRules] = useState<ValidationRule[]>(DEFAULT_VALIDATION_RULES);
  const [validationHistory, setValidationHistory] = useState<ValidationHistoryEntry[]>([]);
  const [overrideRecords, setOverrideRecords] = useState<OverrideRecord[]>([]);

  // Refs
  const validationRef = useRef<HTMLDivElement>(null);
  const issueNavigationIndex = useRef(0);

  // Calculate validation summary
  const validationSummary = useMemo((): ValidationSummary => {
    const summary = validationResults.reduce(
      (acc, issue) => {
        acc.total++;
        switch (issue.severity) {
          case 'error':
            acc.errors++;
            break;
          case 'warning':
            acc.warnings++;
            break;
          case 'info':
            acc.info++;
            break;
        }
        return acc;
      },
      { total: 0, errors: 0, warnings: 0, info: 0, completeness: 0, overrides: 0 }
    );

    // Calculate completeness based on enabled rules and total connections
    const enabledRules = validationRules.filter(rule => rule.enabled).length;
    const maxPossibleIssues = connections.length * enabledRules;
    summary.completeness = maxPossibleIssues > 0 
      ? Math.max(0, Math.min(100, 100 - (summary.total / maxPossibleIssues) * 100))
      : 100;

    summary.overrides = overrideRecords.length;

    return summary;
  }, [validationResults, validationRules, connections.length, overrideRecords.length]);

  // Group issues by type and severity
  const issueGroups = useMemo((): IssueGroup[] => {
    const groups = new Map<string, IssueGroup>();

    validationResults.forEach(issue => {
      const groupKey = `${issue.severity}-${issue.rule_id || 'unknown'}`;
      
      if (!groups.has(groupKey)) {
        const quickFixes = QUICK_FIX_TEMPLATES[issue.rule_id || ''] || [];
        
        groups.set(groupKey, {
          type: issue.rule_id?.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase()) || 'Unknown Issue',
          severity: issue.severity,
          count: 0,
          issues: [],
          quickFixes
        });
      }

      const group = groups.get(groupKey)!;
      group.count++;
      group.issues.push(issue);
    });

    return Array.from(groups.values()).sort((a, b) => {
      // Sort by severity first, then by count
      const severityOrder = { error: 0, warning: 1, info: 2 };
      const severityDiff = severityOrder[a.severity] - severityOrder[b.severity];
      return severityDiff !== 0 ? severityDiff : b.count - a.count;
    });
  }, [validationResults]);

  // Handle issue click
  const handleIssueClick = useCallback((issue: ValidationIssue) => {
    const issueId = issue.id || `${issue.component_ref}-${issue.net_name}`;
    setSelectedIssueId(issueId);

    // Find connection index for navigation
    const connectionIndex = connections.findIndex(conn => 
      (issue.net_name && conn.net_name === issue.net_name) ||
      (issue.component_ref && (
        conn.from_pin.component_ref === issue.component_ref ||
        conn.to_pins.some(pin => pin.component_ref === issue.component_ref)
      ))
    );

    if (connectionIndex >= 0) {
      onHighlightConnection(connectionIndex);
    }
  }, [connections, onHighlightConnection]);

  // Handle navigation between issues
  const handleIssueNavigation = useCallback((direction: 'prev' | 'next') => {
    if (validationResults.length === 0) return;

    if (direction === 'next') {
      issueNavigationIndex.current = (issueNavigationIndex.current + 1) % validationResults.length;
    } else {
      issueNavigationIndex.current = issueNavigationIndex.current === 0 
        ? validationResults.length - 1 
        : issueNavigationIndex.current - 1;
    }

    const issue = validationResults[issueNavigationIndex.current];
    handleIssueClick(issue);
  }, [validationResults, handleIssueClick]);

  // Handle quick fix application
  const handleQuickFix = useCallback((issue: ValidationIssue, fix: QuickFixAction) => {
    onApplyQuickFix(issue.id || `${issue.component_ref}-${issue.net_name}`, fix);
  }, [onApplyQuickFix]);

  // Handle issue override
  const handleOverrideSubmit = useCallback((justification: string) => {
    if (!overridingIssue) return;

    const issueId = overridingIssue.id || `${overridingIssue.component_ref}-${overridingIssue.net_name}`;
    
    const overrideRecord: OverrideRecord = {
      issueId,
      timestamp: new Date(),
      user: 'current_user', // Would come from auth context
      justification,
      reviewed: false
    };

    setOverrideRecords(prev => [...prev, overrideRecord]);
    onOverrideIssue(issueId, justification);
    setOverridingIssue(null);
  }, [overridingIssue, onOverrideIssue]);

  // Handle validation rule configuration
  const handleRuleConfig = useCallback((ruleId: string, parameters: Record<string, any>) => {
    setValidationRules(prev => prev.map(rule => 
      rule.id === ruleId ? { ...rule, parameters } : rule
    ));
  }, []);

  // Update validation history when validation results change
  useEffect(() => {
    if (validationResults.length > 0 || connections.length > 0) {
      const historyEntry: ValidationHistoryEntry = {
        timestamp: new Date(),
        summary: validationSummary,
        issues: validationResults,
        connectionCount: connections.length,
        action: 'validate'
      };

      setValidationHistory(prev => [historyEntry, ...prev.slice(0, 49)]); // Keep last 50 entries
    }
  }, [validationResults, connections.length, validationSummary]);

  // Keyboard shortcuts
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) {
        return;
      }

      switch (e.key) {
        case 'ArrowDown':
          if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            handleIssueNavigation('next');
          }
          break;
        case 'ArrowUp':
          if (e.ctrlKey || e.metaKey) {
            e.preventDefault();
            handleIssueNavigation('prev');
          }
          break;
        case 'Enter':
          if (selectedIssueId && (e.ctrlKey || e.metaKey)) {
            e.preventDefault();
            const connectionIndex = connections.findIndex(conn => 
              conn.net_name === selectedIssueId || 
              conn.from_pin.component_ref === selectedIssueId
            );
            if (connectionIndex >= 0) {
              onNavigateToConnection(connectionIndex);
            }
          }
          break;
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [selectedIssueId, connections, onNavigateToConnection, handleIssueNavigation]);

  // Export validation report
  const handleExportReport = useCallback(() => {
    const report = {
      timestamp: new Date().toISOString(),
      summary: validationSummary,
      issues: validationResults,
      rules: validationRules.filter(rule => rule.enabled),
      overrides: overrideRecords,
      connections_count: connections.length,
      components_count: components.length
    };

    const blob = new Blob([JSON.stringify(report, null, 2)], { 
      type: 'application/json' 
    });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `validation-report-${new Date().toISOString().split('T')[0]}.json`;
    link.click();
    URL.revokeObjectURL(url);
  }, [validationSummary, validationResults, validationRules, overrideRecords, connections.length, components.length]);

  return (
    <div ref={validationRef} className={`${styles.validationStatus} ${className || ''}`}>
      {/* Validation Summary */}
      <ValidationSummaryPanel
        summary={validationSummary}
        isValidating={isValidating}
        onExpandToggle={() => setIsExpanded(!isExpanded)}
        isExpanded={isExpanded}
      />

      {isExpanded && (
        <>
          {/* Navigation Controls */}
          <div className={styles.validationControls}>
            <div className={styles.tabControls}>
              <button
                onClick={() => setActiveTab('issues')}
                className={`${styles.tabButton} ${activeTab === 'issues' ? styles.active : ''}`}
              >
                🐛 Issues ({validationSummary.total})
              </button>
              <button
                onClick={() => setActiveTab('rules')}
                className={`${styles.tabButton} ${activeTab === 'rules' ? styles.active : ''}`}
              >
                📋 Rules ({validationRules.filter(r => r.enabled).length})
              </button>
              <button
                onClick={() => setActiveTab('history')}
                className={`${styles.tabButton} ${activeTab === 'history' ? styles.active : ''}`}
              >
                📈 History ({validationHistory.length})
              </button>
            </div>

            {activeTab === 'issues' && validationResults.length > 0 && (
              <div className={styles.navigationControls}>
                <button
                  onClick={() => handleIssueNavigation('prev')}
                  className={styles.navButton}
                  title="Previous issue (Ctrl+↑)"
                >
                  ⬆️
                </button>
                <span className={styles.navInfo}>
                  {issueNavigationIndex.current + 1} of {validationResults.length}
                </span>
                <button
                  onClick={() => handleIssueNavigation('next')}
                  className={styles.navButton}
                  title="Next issue (Ctrl+↓)"
                >
                  ⬇️
                </button>
              </div>
            )}
          </div>

          {/* Tab Content */}
          <div className={styles.validationContent}>
            {activeTab === 'issues' && (
              <div className={styles.issuesTab}>
                {issueGroups.length > 0 ? (
                  issueGroups.map((group, index) => (
                    <IssueGroupComponent
                      key={index}
                      group={group}
                      onIssueClick={handleIssueClick}
                      onQuickFix={handleQuickFix}
                      onOverride={(issue) => setOverridingIssue(issue)}
                      selectedIssueId={selectedIssueId || undefined}
                    />
                  ))
                ) : (
                  <div className={styles.noIssues}>
                    <div className={styles.noIssuesIcon}>✅</div>
                    <div className={styles.noIssuesTitle}>All Clear!</div>
                    <div className={styles.noIssuesMessage}>
                      No validation issues found. Your circuit looks good!
                    </div>
                  </div>
                )}
              </div>
            )}

            {activeTab === 'rules' && (
              <ValidationRulesPanel
                rules={validationRules}
                onRuleToggle={(ruleId, enabled) => {
                  setValidationRules(prev => prev.map(rule => 
                    rule.id === ruleId ? { ...rule, enabled } : rule
                  ));
                  onValidationRuleToggle(ruleId, enabled);
                }}
                onRuleConfig={handleRuleConfig}
              />
            )}

            {activeTab === 'history' && (
              <ValidationHistoryPanel
                history={validationHistory}
                onRevertToEntry={(entry) => {
                  console.log('Reverting to validation state:', entry);
                }}
                onExportReport={handleExportReport}
              />
            )}
          </div>

          {/* Keyboard Shortcuts Help */}
          <div className={styles.shortcutsHelp}>
            <small>
              💡 Shortcuts: Ctrl+↑/↓ navigate issues • Ctrl+Enter go to connection • Click issue to highlight
            </small>
          </div>
        </>
      )}

      {/* Override Dialog */}
      {overridingIssue && (
        <div className={styles.dialogOverlay}>
          <OverrideDialog
            issue={overridingIssue}
            onSubmit={handleOverrideSubmit}
            onCancel={() => setOverridingIssue(null)}
          />
        </div>
      )}
    </div>
  );
};

export default ValidationStatus;