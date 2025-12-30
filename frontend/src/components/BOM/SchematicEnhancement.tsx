/**
 * SchematicEnhancement Component - Two-Stage Schematic Generation Interface
 * 
 * Provides complete user interface for the two-stage schematic workflow:
 * Stage 1: Base schematic generation from BOM components
 * Stage 2: Connection enhancement using Connection Wizard data
 * 
 * Features:
 * - Interactive workflow selection (components-only, traditional, two-stage)
 * - Real-time generation progress tracking
 * - Connection wizard integration for Stage 2 enhancement
 * - Comprehensive validation and error handling
 * - Performance metrics and quality indicators
 */

import React, { useState, useEffect, useCallback } from 'react';
import { AlertCircle, CheckCircle, Clock, Zap, Settings, Eye, Download, RefreshCw } from 'lucide-react';
import { useSchematicEnhancement } from '../../hooks/useSchematicEnhancement';
import ConnectionWizard from '../ConnectionWizard/ConnectionWizard';
import SExpressionPreview from './SExpressionPreview';
import ValidationStatus from '../ConnectionWizard/ValidationStatus';
import { BOMComponent, ConversionResult, BOMStatistics } from '../../types/bom';
import { Connection, ComponentData, ValidationResult, WizardMode, FinalizeResponse } from '../ConnectionWizard/ConnectionWizard.types';
import styles from './SchematicEnhancement.module.css';

export interface SchematicEnhancementProps {
  /** BOM components for schematic generation */
  components: BOMComponent[];
  
  /** Callback when schematic generation is complete */
  onComplete: (result: ConversionResult) => void;
  
  /** Callback for showing preview content */
  onShowPreview: (content: string, filename?: string) => void;
  
  /** Optional initial workflow mode */
  initialMode?: 'components_only' | 'traditional' | 'two_stage';
  
  /** Optional project configuration */
  config?: {
    title?: string;
    company?: string;
    revision?: string;
    use_llm?: boolean;
  };
  
  /** Component styling */
  className?: string;
  
  /** Error handling callback */
  onError?: (error: Error) => void;
}

export interface WorkflowMode {
  id: 'components_only' | 'traditional' | 'two_stage';
  name: string;
  description: string;
  features: string[];
  recommended?: boolean;
}

const WORKFLOW_MODES: WorkflowMode[] = [
  {
    id: 'components_only',
    name: 'Components Only',
    description: 'Generate schematic with components but no connections',
    features: [
      'Fast generation',
      'Component placement only',
      'No electrical connections',
      'Manual wiring required in KiCad'
    ]
  },
  {
    id: 'traditional',
    name: 'Traditional Workflow',
    description: 'Standard BOM processing with automatic connections',
    features: [
      'Automatic pattern detection',
      'Standard electrical connections',
      'Net label generation',
      'IEEE/IEC compliance'
    ]
  },
  {
    id: 'two_stage',
    name: 'Two-Stage Enhanced',
    description: 'AI-assisted connection definition with professional output',
    features: [
      'Base schematic generation',
      'AI-powered connection suggestions',
      'Natural language input',
      'Comprehensive validation',
      'Professional schematic output'
    ],
    recommended: true
  }
];

export const SchematicEnhancement: React.FC<SchematicEnhancementProps> = ({
  components,
  onComplete,
  onShowPreview,
  initialMode = 'two_stage',
  config = {},
  className = '',
  onError
}) => {
  // Enhancement service hook
  const {
    service: enhancementService,
    generateComplete,
    generateBase,
    enhance,
    validate,
    checkStatus
  } = useSchematicEnhancement();

  // Workflow state
  const [selectedMode, setSelectedMode] = useState<WorkflowMode['id']>(initialMode);
  const [currentStage, setCurrentStage] = useState<'selection' | 'base' | 'connections' | 'enhancement' | 'complete'>('selection');
  const [isProcessing, setIsProcessing] = useState(false);

  // Generation results
  const [baseSchematic, setBaseSchematic] = useState<string>('');
  const [enhancedSchematic, setEnhancedSchematic] = useState<string>('');
  const [connections, setConnections] = useState<Connection[]>([]);
  const [validationResult, setValidationResult] = useState<ValidationResult | null>(null);

  // Performance tracking
  const [performanceMetrics, setPerformanceMetrics] = useState<{
    baseGenerationTime?: number;
    connectionTime?: number;
    enhancementTime?: number;
    totalTime?: number;
    componentCount: number;
    connectionCount: number;
  }>({
    componentCount: components.length,
    connectionCount: 0
  });

  // Error state
  const [error, setError] = useState<string | null>(null);

  // Statistics for display
  const [statistics, setStatistics] = useState<BOMStatistics>({
    component_types: {},
    total_quantity: 0,
    unique_manufacturers: 0,
    manufacturers: [],
    components_with_datasheet: 0,
    components_with_part_number: 0,
    unique_footprints: 0,
    unique_values: 0
  });

  // Calculate statistics from components
  useEffect(() => {
    const componentTypes: Record<string, number> = {};
    const manufacturers = new Set<string>();
    let dataSheetCount = 0;
    let partNumberCount = 0;
    let totalQuantity = 0;
    const footprints = new Set<string>();
    const values = new Set<string>();

    components.forEach(component => {
      // Component types
      const type = component.type || 'unknown';
      componentTypes[type] = (componentTypes[type] || 0) + 1;

      // Manufacturers
      if (component.manufacturer) {
        manufacturers.add(component.manufacturer);
      }

      // Counts
      if (component.datasheet) dataSheetCount++;
      if (component.part_number) partNumberCount++;
      totalQuantity += component.quantity || 1;

      // Footprints and values
      if (component.footprint) footprints.add(component.footprint);
      if (component.value) values.add(component.value);
    });

    setStatistics({
      component_types: componentTypes,
      total_quantity: totalQuantity,
      unique_manufacturers: manufacturers.size,
      manufacturers: Array.from(manufacturers),
      components_with_datasheet: dataSheetCount,
      components_with_part_number: partNumberCount,
      unique_footprints: footprints.size,
      unique_values: values.size
    });
  }, [components]);

  // Handle workflow mode selection
  const handleModeSelect = useCallback((mode: WorkflowMode['id']) => {
    setSelectedMode(mode);
    setError(null);
    
    if (mode === 'components_only' || mode === 'traditional') {
      setCurrentStage('base');
    } else {
      setCurrentStage('base');
    }
  }, []);

  // Execute complete workflow based on selected mode
  const executeWorkflow = useCallback(async () => {
    setIsProcessing(true);
    setError(null);
    const startTime = Date.now();

    try {
      if (selectedMode === 'components_only') {
        // Components-only workflow
        const result = await generateComplete({
          components: components.map(comp => ({
            reference: comp.reference,
            value: comp.value,
            description: comp.description || '',
            footprint: comp.footprint
          })),
          config: {
            title: config.title || 'Generated Schematic',
            company: config.company || '',
            revision: config.revision || '1.0',
            use_llm: false,
            workflow_type: 'components_only'
          }
        });

        const conversionResult: ConversionResult = {
          job_id: `comp-only-${Date.now()}`,
          success: true,
          components,
          schematic_content: result.base_schematic,
          files_generated: {
            schematic: 'components_only.kicad_sch'
          },
          statistics,
          metadata: {
            total_components: components.length,
            unique_components: statistics.unique_values,
            generation_time: Date.now() - startTime,
            kicad_version: '7.0',
            generator: 'PCB Agent v2 - Components Only'
          }
        };

        setCurrentStage('complete');
        onComplete(conversionResult);

      } else if (selectedMode === 'traditional') {
        // Traditional workflow with automatic connections
        const result = await generateComplete({
          components: components.map(comp => ({
            reference: comp.reference,
            value: comp.value,
            description: comp.description || '',
            footprint: comp.footprint
          })),
          config: {
            title: config.title || 'Generated Schematic',
            company: config.company || '',
            revision: config.revision || '1.0',
            use_llm: config.use_llm || false,
            workflow_type: 'traditional'
          }
        });

        const conversionResult: ConversionResult = {
          job_id: `traditional-${Date.now()}`,
          success: true,
          components,
          schematic_content: result.enhanced_schematic || result.base_schematic,
          files_generated: {
            schematic: 'traditional.kicad_sch'
          },
          statistics,
          metadata: {
            total_components: components.length,
            unique_components: statistics.unique_values,
            generation_time: Date.now() - startTime,
            kicad_version: '7.0',
            generator: 'PCB Agent v2 - Traditional'
          }
        };

        setCurrentStage('complete');
        onComplete(conversionResult);

      } else if (selectedMode === 'two_stage') {
        // Two-stage workflow with Connection Wizard
        setCurrentStage('base');
        
        // Stage 1: Generate base schematic
        const baseStart = Date.now();
        const baseResult = await generateBase({
          components: components.map(comp => ({
            reference: comp.reference,
            value: comp.value,
            description: comp.description || '',
            footprint: comp.footprint
          })),
          config: {
            title: config.title || 'Generated Schematic',
            company: config.company || '',
            revision: config.revision || '1.0'
          }
        });

        setBaseSchematic(baseResult.schematic_content);
        setPerformanceMetrics(prev => ({
          ...prev,
          baseGenerationTime: Date.now() - baseStart
        }));

        setCurrentStage('connections');
      }

    } catch (error: any) {
      console.error('Workflow execution failed:', error);
      const errorMessage = error.message || 'Workflow execution failed';
      setError(errorMessage);
      if (onError) {
        onError(new Error(errorMessage));
      }
    } finally {
      setIsProcessing(false);
    }
  }, [selectedMode, components, config, statistics, generateComplete, generateBase, onComplete, onError]);

  // Handle Connection Wizard completion
  const handleConnectionWizardComplete = useCallback(async (result: FinalizeResponse) => {
    if (!baseSchematic) {
      setError('Base schematic not available for enhancement');
      return;
    }

    setIsProcessing(true);
    const enhancementStart = Date.now();

    try {
      // Stage 2: Enhance base schematic with connections
      // Convert Connection Wizard connections to Enhancement Service format
      const enhancementConnections = result.connections.map(conn => ({
        from_component: conn.from_pin.component_ref,
        from_pin: conn.from_pin.pin_id,
        to_component: conn.to_pins[0]?.component_ref || '',
        to_pin: conn.to_pins[0]?.pin_id || '',
        net_name: conn.net_name,
        connection_type: conn.category
      }));

      const enhancementResult = await enhance({
        base_schematic: baseSchematic,
        connections: enhancementConnections,
        config: {
          title: config.title || 'Enhanced Schematic',
          company: config.company || '',
          revision: config.revision || '1.0'
        }
      });

      setEnhancedSchematic(enhancementResult.enhanced_schematic);
      setValidationResult(result.validation_summary);
      
      const enhancementTime = Date.now() - enhancementStart;
      const totalTime = (performanceMetrics.baseGenerationTime || 0) + enhancementTime;
      
      setPerformanceMetrics(prev => ({
        ...prev,
        enhancementTime,
        totalTime,
        connectionCount: result.connection_count
      }));

      // Create final conversion result
      const conversionResult: ConversionResult = {
        job_id: `two-stage-${Date.now()}`,
        success: true,
        components,
        schematic_content: enhancementResult.enhanced_schematic,
        files_generated: {
          schematic: 'enhanced_schematic.kicad_sch'
        },
        statistics,
        validation_report: {
          total_issues: result.validation_summary.error_count + result.validation_summary.warning_count,
          errors: result.validation_summary.issues.filter(i => i.severity === 'error').map(i => ({
            row_number: 0,
            field_name: i.rule_id,
            error_message: i.message,
            severity: 'error' as const
          })),
          warnings: result.validation_summary.issues.filter(i => i.severity === 'warning').map(i => ({
            row_number: 0,
            field_name: i.rule_id,
            error_message: i.message,
            severity: 'warning' as const
          })),
          suggestions: result.validation_summary.issues.filter(i => i.severity === 'info').map(i => ({
            row_number: 0,
            field_name: i.rule_id,
            error_message: i.message,
            severity: 'info' as const
          })),
          components_validated: result.component_count,
          validation_time: result.generation_metadata.validation_time
        },
        metadata: {
          total_components: result.component_count,
          unique_components: statistics.unique_values,
          generation_time: totalTime,
          kicad_version: '7.0',
          generator: 'PCB Agent v2 - Two-Stage Enhanced'
        }
      };

      setCurrentStage('complete');
      onComplete(conversionResult);

    } catch (error: any) {
      console.error('Enhancement failed:', error);
      const errorMessage = error.message || 'Schematic enhancement failed';
      setError(errorMessage);
      if (onError) {
        onError(new Error(errorMessage));
      }
    } finally {
      setIsProcessing(false);
    }
  }, [baseSchematic, enhance, config, components, statistics, performanceMetrics, onComplete, onError]);

  // Handle Connection Wizard skip
  const handleConnectionWizardSkip = useCallback(() => {
    if (!baseSchematic) return;

    // Use base schematic as final result
    const conversionResult: ConversionResult = {
      job_id: `base-only-${Date.now()}`,
      success: true,
      components,
      schematic_content: baseSchematic,
      files_generated: {
        schematic: 'base_schematic.kicad_sch'
      },
      statistics,
      metadata: {
        total_components: components.length,
        unique_components: statistics.unique_values,
        generation_time: performanceMetrics.baseGenerationTime || 0,
        kicad_version: '7.0',
        generator: 'PCB Agent v2 - Base Only'
      }
    };

    setCurrentStage('complete');
    onComplete(conversionResult);
  }, [baseSchematic, components, statistics, performanceMetrics, onComplete]);

  // Preview handlers
  const handlePreviewBase = useCallback(() => {
    if (baseSchematic) {
      onShowPreview(baseSchematic, 'base_schematic.kicad_sch');
    }
  }, [baseSchematic, onShowPreview]);

  const handlePreviewEnhanced = useCallback(() => {
    if (enhancedSchematic) {
      onShowPreview(enhancedSchematic, 'enhanced_schematic.kicad_sch');
    }
  }, [enhancedSchematic, onShowPreview]);

  // Render workflow selection stage
  const renderWorkflowSelection = () => (
    <div className={styles['schematic-enhancement-selection']}>
      <div className={styles['selection-header']}>
        <h3>Choose Schematic Generation Workflow</h3>
        <p>Select the workflow that best fits your project requirements.</p>
      </div>

      <div className={styles['workflow-modes']}>
        {WORKFLOW_MODES.map((mode) => (
          <div
            key={mode.id}
            className={`${styles['workflow-mode']} ${selectedMode === mode.id ? styles.selected : ''} ${mode.recommended ? styles.recommended : ''}`}
            onClick={() => handleModeSelect(mode.id)}
          >
            {mode.recommended && <span className={styles['recommended-badge']}>Recommended</span>}
            <div className={styles['mode-header']}>
              <h4>{mode.name}</h4>
              <p>{mode.description}</p>
            </div>
            <ul className={styles['mode-features']}>
              {mode.features.map((feature, index) => (
                <li key={index}>
                  <CheckCircle size={14} />
                  {feature}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <div className={styles['selection-actions']}>
        <button
          className={`${styles.btn} ${styles['btn-primary']}`}
          onClick={executeWorkflow}
          disabled={!selectedMode}
        >
          <Zap size={16} />
          Start {WORKFLOW_MODES.find(m => m.id === selectedMode)?.name} Workflow
        </button>
      </div>
    </div>
  );

  // Render base generation stage
  const renderBaseGeneration = () => (
    <div className={styles['schematic-enhancement-base']}>
      <div className={styles['stage-header']}>
        <h3>
          {isProcessing ? (
            <>
              <RefreshCw size={20} className={styles.spinning} />
              Generating Base Schematic...
            </>
          ) : (
            <>
              <CheckCircle size={20} />
              Base Schematic Generated
            </>
          )}
        </h3>
      </div>

      {performanceMetrics.baseGenerationTime && (
        <div className={styles['performance-metrics']}>
          <div className={styles.metric}>
            <Clock size={16} />
            <span>Base Generation: {performanceMetrics.baseGenerationTime}ms</span>
          </div>
          <div className={styles.metric}>
            <Settings size={16} />
            <span>Components: {performanceMetrics.componentCount}</span>
          </div>
        </div>
      )}

      {baseSchematic && (
        <div className={styles['base-actions']}>
          <button className={`${styles.btn} ${styles['btn-secondary']}`} onClick={handlePreviewBase}>
            <Eye size={16} />
            Preview Base Schematic
          </button>
          {selectedMode !== 'two_stage' && (
            <button className={`${styles.btn} ${styles['btn-primary']}`} onClick={() => setCurrentStage('complete')}>
              <Download size={16} />
              Use Base Schematic
            </button>
          )}
        </div>
      )}
    </div>
  );

  // Render connections stage (Connection Wizard)
  const renderConnectionsStage = () => (
    <div className={styles['schematic-enhancement-connections']}>
      <div className={styles['stage-header']}>
        <h3>Define Electrical Connections</h3>
        <p>Use AI assistance to define connections between components.</p>
      </div>

      <ConnectionWizard
        bomData={components.map(comp => ({
          reference: comp.reference,
          value: comp.value,
          description: comp.description || '',
          footprint: comp.footprint,
          manufacturer: comp.manufacturer,
          part_number: comp.part_number,
          type: comp.type
        }))}
        onComplete={handleConnectionWizardComplete}
        onSkip={handleConnectionWizardSkip}
        mode={WizardMode.AI_ASSISTED}
        projectName={config.title || 'Enhanced Schematic'}
      />
    </div>
  );

  // Render completion stage
  const renderCompletion = () => (
    <div className={styles['schematic-enhancement-complete']}>
      <div className={styles['completion-header']}>
        <CheckCircle size={32} className={styles['success-icon']} />
        <h3>Schematic Generation Complete</h3>
        <p>Your professional schematic has been generated successfully.</p>
      </div>

      <div className={styles['completion-summary']}>
        <div className={styles['summary-metrics']}>
          <div className={styles['metric-group']}>
            <h4>Generation Summary</h4>
            <div className={styles.metrics}>
              <div className={styles.metric}>
                <span className={styles.label}>Workflow:</span>
                <span className={styles.value}>{WORKFLOW_MODES.find(m => m.id === selectedMode)?.name}</span>
              </div>
              <div className={styles.metric}>
                <span className={styles.label}>Components:</span>
                <span className={styles.value}>{performanceMetrics.componentCount}</span>
              </div>
              {performanceMetrics.connectionCount > 0 && (
                <div className={styles.metric}>
                  <span className={styles.label}>Connections:</span>
                  <span className={styles.value}>{performanceMetrics.connectionCount}</span>
                </div>
              )}
              {performanceMetrics.totalTime && (
                <div className={styles.metric}>
                  <span className={styles.label}>Total Time:</span>
                  <span className={styles.value}>{performanceMetrics.totalTime}ms</span>
                </div>
              )}
            </div>
          </div>

          {validationResult && (
            <div className={styles['validation-summary']}>
              <h4>Validation Results</h4>
              <ValidationStatus 
                connections={connections}
                components={components.map(comp => ({
                  reference: comp.reference,
                  value: comp.value,
                  description: comp.description || '',
                  footprint: comp.footprint,
                  manufacturer: comp.manufacturer,
                  part_number: comp.part_number,
                  type: comp.type
                }))}
                validationResults={validationResult.issues}
                onHighlightConnection={() => {}}
                onNavigateToConnection={() => {}}
                onApplyQuickFix={() => {}}
                onOverrideIssue={() => {}}
                onValidationRuleToggle={() => {}}
              />
            </div>
          )}
        </div>

        <div className={styles['completion-actions']}>
          {baseSchematic && (
            <button className={`${styles.btn} ${styles['btn-secondary']}`} onClick={handlePreviewBase}>
              <Eye size={16} />
              Preview Base
            </button>
          )}
          {enhancedSchematic && (
            <button className={`${styles.btn} ${styles['btn-secondary']}`} onClick={handlePreviewEnhanced}>
              <Eye size={16} />
              Preview Enhanced
            </button>
          )}
          <button 
            className={`${styles.btn} ${styles['btn-primary']}`}
            onClick={() => {
              setCurrentStage('selection');
              setBaseSchematic('');
              setEnhancedSchematic('');
              setError(null);
            }}
          >
            <RefreshCw size={16} />
            Generate Another
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className={`${styles['schematic-enhancement']} ${className}`}>
      {error && (
        <div className={styles['error-message']}>
          <AlertCircle size={20} />
          <span>{error}</span>
          <button 
            className={`${styles.btn} ${styles['btn-link']}`}
            onClick={() => setError(null)}
          >
            Dismiss
          </button>
        </div>
      )}

      <div className={styles['enhancement-content']}>
        {currentStage === 'selection' && renderWorkflowSelection()}
        {currentStage === 'base' && renderBaseGeneration()}
        {currentStage === 'connections' && renderConnectionsStage()}
        {currentStage === 'complete' && renderCompletion()}
      </div>
    </div>
  );
};

export default SchematicEnhancement;