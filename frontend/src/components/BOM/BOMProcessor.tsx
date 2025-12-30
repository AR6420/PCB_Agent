import React, { useState, useEffect } from 'react';
import { 
  Play, RefreshCw, Settings, AlertTriangle, Info, AlertCircle, Search, Eye, Package, Zap, ChevronRight, Check, Brain, Cpu, ToggleLeft, ToggleRight, Wand2, FileText
} from 'lucide-react';
import axios from 'axios';
import { 
  ConversionConfig, 
  BOMProcessorProps, 
  ValidationError, 
  BOMComponent,
  ComponentMapping as ImportedComponentMapping,
  ComponentLibraryEntry
} from '../../types/bom';
import ComponentBrowser from '../Library/ComponentBrowser';
import {
  BOM_ENDPOINTS,
  LIBRARY_ENDPOINTS,
  WIZARD_ENDPOINTS,
  API_URL,
  REQUEST_CONFIG,
  getErrorMessage,
  logApiCall
} from '../../config/api';
import { ConnectionWizard, WizardProvider } from '../ConnectionWizard';
import type { ComponentData, Connection, ValidationIssue, FinalizeResponse } from '../ConnectionWizard/ConnectionWizard.types';
import { useConnectionWizard } from '../../hooks/useConnectionWizard';
import { ActionableErrorDisplay } from '../common/ActionableErrorDisplay';
import { errorHandlingService, ActionableError } from '../../services/ErrorHandlingService';
import ProgressiveInitializationMode from '../ConnectionWizard/ProgressiveInitializationMode';
import { useSchematicEnhancement, TwoStageResponse, Component as EnhancementComponent } from '../../services/SchematicEnhancementService';

// Enhanced component mapping interface for processor
interface ComponentMapping extends ImportedComponentMapping {
  validation: {
    isValid: boolean;
    errors: string[];
    warnings: string[];
  };
  compatibilityNotes: string[];
}

interface ComponentSearchResult {
  mappings: ComponentMapping[];
  summary: {
    totalComponents: number;
    completeMatchRate: number;
    averageConfidence: number;
  };
}

const BOMProcessor: React.FC<BOMProcessorProps> = ({ 
  file, 
  onJobComplete, 
  onShowPreview,
  onProcessingComplete,
  components,
  sExpressionResult,
  config: providedConfig,
  enableRealTimeUpdates = true
}) => {
  const [isProcessing, setIsProcessing] = useState(false);
  const [showConfig, setShowConfig] = useState(false);
  const [config, setConfig] = useState<ConversionConfig>(providedConfig || {
    schematic_settings: {
      paper_size: 'A4',
      grid_spacing: 2.54,
      component_spacing: 12.7,
      components_per_row: 8,
      title: 'Generated Schematic',
      company: '',
      include_datasheet: true,
      include_manufacturer: true,
      include_part_number: true,
      include_description: true,
      include_cost: false,
      component_arrangement: 'grid',
      auto_wire_power: true,
      generate_power_symbols: true,
    },
    symbol_library: {
      library_name: 'generated_symbols',
      library_path: './symbols/',
      auto_generate_symbols: true,
      symbol_style: 'rectangular',
      pin_spacing: 2.54,
      text_size: 1.27,
    },
    export_options: {
      formats: ['kicad_sch', 'lib_table'],
      include_3d_models: false,
      include_simulation_models: false,
      generate_bom_table: true,
    }
  });
  const [error, setError] = useState<string | null>(null);
  const [actionableError, setActionableError] = useState<ActionableError | null>(null);
  const [validationErrors, setValidationErrors] = useState<ValidationError[]>([]);

  // Helper function to transform errors into actionable errors
  const handleError = async (error: Error | string, context?: Record<string, any>) => {
    try {
      const actionableError = await errorHandlingService.transformError(error, context, {
        component_count: parsedComponents?.length || 0,
        file_size: file?.size,
        operation: 'bom_processing'
      });
      setActionableError(actionableError);
      setError(null); // Clear simple error when we have actionable error
    } catch (transformError) {
      // Fallback to simple error display
      setError(typeof error === 'string' ? error : error.message);
    }
  };
  const [processingStatus, setProcessingStatus] = useState<{
    phase: string;
    progress: number;
    message: string;
  } | null>(null);
  
  // Library integration state
  const [enableLibrarySearch, setEnableLibrarySearch] = useState(true);
  const [componentMappings, setComponentMappings] = useState<ComponentMapping[]>([]);
  const [searchingComponents, setSearchingComponents] = useState(false);
  const [librarySearchResults, setLibrarySearchResults] = useState<ComponentSearchResult | null>(null);
  const [showMappingInterface, setShowMappingInterface] = useState(false);
  const [selectedBomComponent, setSelectedBomComponent] = useState<BOMComponent | null>(null);
  const [mappingMode, setMappingMode] = useState<'automatic' | 'manual'>('automatic');
  const [parsedComponents, setParsedComponents] = useState<BOMComponent[]>([]);
  
  // Connection Wizard Integration State
  const [processingMode, setProcessingMode] = useState<'auto' | 'wizard'>(() => {
    const saved = localStorage.getItem('bom-processing-mode');
    return (saved as 'auto' | 'wizard') || 'auto';
  });
  const [wizardSessionId, setWizardSessionId] = useState<string | null>(null);
  const [wizardActive, setWizardActive] = useState(false);
  const [showProgressiveInit, setShowProgressiveInit] = useState(false);
  const [wizardComponents, setWizardComponents] = useState<ComponentData[]>([]);
  const [wizardConnections, setWizardConnections] = useState<Connection[]>([]);
  const [wizardValidationResults, setWizardValidationResults] = useState<ValidationIssue[]>([]);
  const [wizardProgress, setWizardProgress] = useState<{
    currentStep: number;
    totalSteps: number;
    completedSteps: string[];
    startTime?: number;
  }>({ currentStep: 1, totalSteps: 5, completedSteps: [] });
  const [showStartWizardButton, setShowStartWizardButton] = useState(false);
  const [wizardSettings, setWizardSettings] = useState({
    aiAssistanceLevel: 'medium' as 'low' | 'medium' | 'high',
    autoApplyThreshold: 0.8,
    validationStrictness: 'standard' as 'relaxed' | 'standard' | 'strict',
    defaultConnectionMode: 'guided' as 'auto' | 'guided' | 'manual'
  });
  const [showModeSwitch, setShowModeSwitch] = useState(false);
  
  // LLM generation state with fallback support
  // useLLMGeneration removed - AI only used in Connection Wizard mode, not traditional generation
  const [llmStatus, setLLMStatus] = useState<{
    available: boolean;
    model: string;
    processing: boolean;
    generationTime?: number;
    qualityScore?: number;
    error?: string | null;
    connectionStatus?: {
      ollama_available: boolean;
      model_available: boolean;
      connection_url: string;
      models_count: number;
    };
    fallbackInfo?: {
      selected_model: string;
      is_preferred_model: boolean;
      model_rank: number;
      fallback_reason: string;
      model_quality: {
        excellent: boolean;
        good: boolean;
        acceptable: boolean;
        fallback: boolean;
      };
      unavailable_preferred_models: string[];
      available_models_count: number;
    };
  } | null>(null);
  const [llmOptions, setLLMOptions] = useState({
    temperature: 0.3,
    maxTokens: 4000
  });

  // Two-Stage Workflow Integration State
  const { service: enhancementService, generateComplete, generateBase, enhance, validate, checkStatus } = useSchematicEnhancement();

  // Connection Wizard Hook (Enhanced two-step workflow)
  const { enhanceBaseSchematic: wizardEnhanceSchematic } = useConnectionWizard({ debugMode: false });

  const [twoStageMode, setTwoStageMode] = useState<'disabled' | 'base_only' | 'full_workflow'>('disabled');
  const [baseSchematic, setBaseSchematic] = useState<string>('');
  const [enhancedSchematic, setEnhancedSchematic] = useState<string>('');
  const [twoStageStatus, setTwoStageStatus] = useState<{
    baseGenerated: boolean;
    enhanced: boolean;
    validationResults?: any;
    workflowUsed?: 'components_only' | 'traditional' | 'two_stage';
    performanceMetrics?: Record<string, number>;
  }>({ baseGenerated: false, enhanced: false });
  const [enhancementProgress, setEnhancementProgress] = useState<{
    stage: 'base' | 'enhancement' | 'validation';
    progress: number;
    message: string;
  } | null>(null);
  const [showTwoStageOptions, setShowTwoStageOptions] = useState(false);

  // Save processing mode preference
  useEffect(() => {
    localStorage.setItem('bom-processing-mode', processingMode);
  }, [processingMode]);

  // Save wizard settings
  useEffect(() => {
    localStorage.setItem('wizard-settings', JSON.stringify(wizardSettings));
  }, [wizardSettings]);

  // Load wizard settings on mount
  useEffect(() => {
    const savedSettings = localStorage.getItem('wizard-settings');
    if (savedSettings) {
      try {
        setWizardSettings(JSON.parse(savedSettings));
      } catch {
        // Ignore invalid settings
      }
    }
  }, []);

  // ✅ CRITICAL FIX: Reset wizard session when a NEW BOM file is uploaded
  useEffect(() => {
    if (file) {
      // Clear old session ID when new file is uploaded
      console.log('🔄 New BOM file detected - clearing old wizard session');
      setWizardSessionId(null);
      localStorage.removeItem('wizard-session');

      // Also reset wizard state
      setWizardActive(false);
      setWizardConnections([]);
      setWizardValidationResults([]);
      setParsedComponents([]); // Clear old components
    }
  }, [file]); // React to file changes

  // ✅ ADDITIONAL FIX: Clear stale session on component mount
  useEffect(() => {
    // Check for stale session in localStorage
    const storedSession = localStorage.getItem('wizard-session');
    if (storedSession) {
      try {
        const session = JSON.parse(storedSession);
        const sessionAge = Date.now() - (session.timestamp || 0);
        const MAX_SESSION_AGE = 6 * 60 * 60 * 1000; // 6 hours

        if (sessionAge > MAX_SESSION_AGE) {
          console.log('🧹 Clearing stale wizard session (age: ' + Math.round(sessionAge / 1000 / 60) + ' minutes)');
          localStorage.removeItem('wizard-session');
          setWizardSessionId(null);
        }
      } catch (e) {
        console.log('🧹 Clearing invalid wizard session from localStorage');
        localStorage.removeItem('wizard-session');
      }
    }
  }, []); // Run once on mount

  // Auto-parse BOM file when uploaded to prepare components for wizard
  useEffect(() => {
    const parseUploadedFile = async () => {
      if (file && !isProcessing && parsedComponents.length === 0) {
        try {
          console.log('Auto-parsing uploaded BOM file for wizard compatibility...');

          const formData = new FormData();
          formData.append('file', file);

          const response = await axios.post(BOM_ENDPOINTS.PARSE, formData, {
            headers: { 'Content-Type': 'multipart/form-data' },
            ...REQUEST_CONFIG
          });

          if (response.data.success && response.data.components?.length > 0) {
            setParsedComponents(response.data.components);
            console.log(`Auto-parsed ${response.data.components.length} components for wizard mode`);
          }
        } catch (error) {
          console.warn('Auto-parsing failed, wizard will require manual parsing:', error);
          // Don't show error to user for auto-parsing failure
        }
      }
    };

    parseUploadedFile();
  }, [file, isProcessing]);

  // Check LLM status with fallback support
  useEffect(() => {
    const checkLLMStatus = async () => {
      try {
        // Use consistent BOM LLM status endpoint for all components
        const response = await axios.get(BOM_ENDPOINTS.LLM_STATUS);
        
        const data = response.data;
        
        // Handle current BOM LLM status format (simple structure)
        if (data.llm_available !== undefined && data.connection) {
          const isGptOss120bAvailable = data.llm_available && data.model === 'gpt-oss:120b';
          const currentModel = data.model || 'gpt-oss:120b';
          
          setLLMStatus({
            available: data.success && data.connection?.available && data.llm_available,
            model: currentModel,
            processing: false,
            error: !data.success ? data.message : null,
            connectionStatus: {
              ollama_available: data.connection?.available || false,
              model_available: isGptOss120bAvailable,
              connection_url: `http://${data.connection?.host || 'localhost'}:${data.connection?.port || 11434}`,
              models_count: data.models_available || 0
            },
            fallbackInfo: {
              selected_model: currentModel,
              is_preferred_model: isGptOss120bAvailable,
              model_rank: 1,
              fallback_reason: isGptOss120bAvailable ? 'optimal' : 'fallback',
              model_quality: {
                excellent: isGptOss120bAvailable,
                good: isGptOss120bAvailable,
                acceptable: data.llm_available,
                fallback: !isGptOss120bAvailable
              },
              unavailable_preferred_models: isGptOss120bAvailable ? [] : ['gpt-oss:120b'],
              available_models_count: data.models_available || 0
            }
          });
        } else if (data.models && data.models.gpt_oss_120b) {
          const currentModel = data.models.gpt_oss_120b.available ? 'gpt-oss:120b' : 
                              (data.models.codellama_7b?.available ? 'codellama:7b' : 'unknown');
          
          setLLMStatus({
            available: data.success && data.connection?.available && data.models.gpt_oss_120b.available,
            model: currentModel,
            processing: false,
            error: !data.success ? data.message : null,
            connectionStatus: {
              ollama_available: data.connection?.available || false,
              model_available: data.models.gpt_oss_120b.available || false,
              connection_url: data.connection?.url || 'http://localhost:11434',
              models_count: data.total_models || 0
            },
            fallbackInfo: {
              selected_model: currentModel,
              is_preferred_model: data.models.gpt_oss_120b.available,
              model_rank: 1,
              fallback_reason: 'optimal',
              model_quality: {
                excellent: data.models.gpt_oss_120b.available,
                good: data.models.gpt_oss_120b.available,
                acceptable: data.models.codellama_7b?.available || false,
                fallback: !data.models.gpt_oss_120b.available
              },
              unavailable_preferred_models: data.models.gpt_oss_120b.available ? [] : ['gpt-oss:120b'],
              available_models_count: data.total_models || 0
            }
          });
        } else {
          // Handle old format for backward compatibility
          setLLMStatus({
            available: data.success && data.status === 'available' && data.ollama_service?.gpt_oss_120b_available,
            model: data.model_info?.model_name || 'gpt-oss:120b',
            processing: false,
            error: data.error || (!data.success ? 'LLM service error' : null),
            connectionStatus: {
              ollama_available: data.ollama_service?.service_available || false,
              model_available: data.ollama_service?.gpt_oss_120b_available || false,
              connection_url: data.ollama_service?.base_url || 'http://localhost:11434',
              models_count: data.ollama_service?.models?.length || 0
            }
          });
        }
      } catch (err: any) {
        console.error('LLM status check failed:', err);
        setLLMStatus({
          available: false,
          model: 'gpt-oss:120b',
          processing: false,
          error: err.response?.data?.message || err.message || 'Failed to connect to LLM service',
          connectionStatus: {
            ollama_available: false,
            model_available: false,
            connection_url: 'http://localhost:11434',
            models_count: 0
          }
        });
      }
    };
    
    checkLLMStatus();
    
    // Set up periodic status checking every 30 seconds
    const statusInterval = setInterval(checkLLMStatus, 30000);
    
    return () => clearInterval(statusInterval);
  }, []);

  // Library search and component matching functions
  const searchComponentsInLibrary = async (components: BOMComponent[]) => {
    if (!enableLibrarySearch || components.length === 0) return;

    setSearchingComponents(true);
    try {
      logApiCall('POST', LIBRARY_ENDPOINTS.SEARCH, { componentsCount: components.length });
      const response = await axios.post(LIBRARY_ENDPOINTS.SEARCH, {
        components: components
      }, {
        timeout: 15000, // 15 second timeout for library search
        headers: {
          'Content-Type': 'application/json',
        }
      });

      if (response.data) {
        setLibrarySearchResults(response.data);
        setComponentMappings(response.data.mappings || []);
        logApiCall('SUCCESS', LIBRARY_ENDPOINTS.SEARCH, { 
          mappingsCount: response.data.mappings?.length || 0,
          matchRate: response.data.summary?.completeMatchRate || 0
        });
      }
    } catch (err: any) {
      // Enhanced error handling for library search failures
      console.warn('🔍 [LIBRARY SEARCH WARNING] Library search failed, continuing without library mapping:', {
        error: err.message,
        code: err.code,
        status: err.response?.status,
        componentsCount: components.length,
        endpoint: LIBRARY_ENDPOINTS.SEARCH
      });
      
      logApiCall('WARNING', LIBRARY_ENDPOINTS.SEARCH, { 
        error: err.message,
        fallback: 'continuing without library mapping',
        componentsCount: components.length
      });
      
      // Don't throw error - just continue without library mapping
      // Set empty results to prevent retries
      setLibrarySearchResults({
        mappings: [],
        summary: {
          totalComponents: components.length,
          completeMatchRate: 0,
          averageConfidence: 0
        }
      });
      setComponentMappings([]);
    } finally {
      setSearchingComponents(false);
    }
  };

  const updateComponentMapping = (bomComponent: BOMComponent, symbol: ComponentLibraryEntry | null, footprint: ComponentLibraryEntry | null) => {
    setComponentMappings(prev => 
      prev.map(mapping => 
        mapping.bom_reference === bomComponent.reference 
          ? { 
              ...mapping, 
              kicad_symbol: symbol?.symbol_reference || '',
              kicad_footprint: footprint?.footprint_reference || '',
              confidence_score: symbol && footprint ? 0.95 : 0.7 
            }
          : mapping
      )
    );
  };

  const validateComponentMapping = (mapping: ComponentMapping) => {
    const errors: string[] = [];
    const warnings: string[] = [];

    // Check if component has required properties
    if (!mapping.kicad_symbol) {
      errors.push('No symbol assigned');
    }
    if (!mapping.kicad_footprint) {
      errors.push('No footprint assigned');
    }

    // Check confidence score
    if (mapping.confidence_score < 0.5) {
      warnings.push('Low confidence mapping - manual review recommended');
    }

    return { errors, warnings };
  };

  // Wizard Integration Functions
  const convertBOMToWizardComponents = (bomComponents: BOMComponent[]): ComponentData[] => {
    return bomComponents.map(comp => ({
      reference: comp.reference,
      value: comp.value || '',
      description: comp.description || '',
      type: comp.type || inferComponentType(comp.reference, comp.description || ''),
      pins: generateDefaultPins(comp.reference, comp.type || inferComponentType(comp.reference, comp.description || ''))
    }));
  };

  const inferComponentType = (reference: string, description: string): string => {
    const ref = reference.toLowerCase();
    const desc = description.toLowerCase();
    
    if (ref.startsWith('r')) return 'resistor';
    if (ref.startsWith('c')) return 'capacitor';
    if (ref.startsWith('l')) return 'inductor';
    if (ref.startsWith('d') && (desc.includes('led') || desc.includes('light'))) return 'led';
    if (ref.startsWith('d')) return 'diode';
    if (ref.startsWith('q') || ref.startsWith('t')) return 'transistor';
    if (ref.startsWith('u') && (desc.includes('mcu') || desc.includes('microcontroller'))) return 'microcontroller';
    if (ref.startsWith('u')) return 'ic';
    if (ref.startsWith('j') || ref.startsWith('p')) return 'connector';
    if (ref.startsWith('sw') || ref.startsWith('s')) return 'switch';
    if (ref.startsWith('x') || ref.startsWith('y')) return 'crystal';
    
    return 'generic';
  };

  const generateDefaultPins = (reference: string, type: string) => {
    const basePin = { component_ref: reference };
    
    switch (type) {
      case 'resistor':
      case 'capacitor':
      case 'inductor':
        return [
          { ...basePin, pin_id: '1', pin_name: 'Pin 1' },
          { ...basePin, pin_id: '2', pin_name: 'Pin 2' }
        ];
      case 'led':
        return [
          { ...basePin, pin_id: 'anode', pin_name: 'Anode' },
          { ...basePin, pin_id: 'cathode', pin_name: 'Cathode' }
        ];
      case 'transistor':
        return [
          { ...basePin, pin_id: 'base', pin_name: 'Base' },
          { ...basePin, pin_id: 'collector', pin_name: 'Collector' },
          { ...basePin, pin_id: 'emitter', pin_name: 'Emitter' }
        ];
      case 'microcontroller':
      case 'ic':
        const pins = [
          { ...basePin, pin_id: 'VCC', pin_name: 'VCC' },
          { ...basePin, pin_id: 'GND', pin_name: 'GND' }
        ];
        for (let i = 1; i <= 20; i++) {
          pins.push({ ...basePin, pin_id: i.toString(), pin_name: `Pin ${i}` });
        }
        return pins;
      default:
        return [
          { ...basePin, pin_id: '1', pin_name: 'Pin 1' },
          { ...basePin, pin_id: '2', pin_name: 'Pin 2' }
        ];
    }
  };

  const handleWizardComplete = (result: FinalizeResponse) => {
    try {
      setWizardConnections(result.connections);
      setWizardValidationResults(result.validation_summary.issues);
      
      // Start conversion with wizard data
      startWizardConversion(result.connections);
    } catch (error) {
      console.error('Error completing wizard:', error);
      setError('Failed to complete wizard conversion');
    }
  };

  const handleWizardCancel = () => {
    if (window.confirm('Are you sure you want to cancel the wizard? Your progress will be lost.')) {
      setWizardActive(false);
      setWizardSessionId(null);
      setWizardConnections([]);
      setWizardValidationResults([]);
      setWizardProgress({ currentStep: 1, totalSteps: 5, completedSteps: [] });
      setShowStartWizardButton(false);
    }
  };

  const handleModeSwitch = (newMode: 'auto' | 'wizard') => {
    console.log(`🔧 handleModeSwitch called: ${processingMode} -> ${newMode}`);
    
    if (processingMode !== newMode) {
      if (isProcessing || wizardActive) {
        if (window.confirm('Switching modes will cancel the current process. Are you sure?')) {
          console.log('✅ User confirmed mode switch, canceling current process');
          setIsProcessing(false);
          setWizardActive(false);
          setWizardSessionId(null);
          setShowStartWizardButton(false);
          setProcessingMode(newMode);
          console.log(`✅ Mode switched to: ${newMode}`);
        } else {
          console.log('❌ User canceled mode switch');
        }
      } else {
        console.log('✅ Switching mode (no active process)');
        setProcessingMode(newMode);
        console.log(`✅ Mode switched to: ${newMode}`);
      }
    } else {
      console.log(`ℹ️  Mode already set to: ${newMode}`);
    }
  };

  const handleStartWizardClick = async () => {
    console.log('🧙 Start Wizard button clicked');
    setShowStartWizardButton(false);
    await startWizardMode();
  };

  const startWizardMode = async () => {
    if (!parsedComponents.length) {
      setError('No components parsed. Please upload and parse a BOM file first.');
      return;
    }

    try {
      // Convert BOM components to wizard format
      const wizardComps = convertBOMToWizardComponents(parsedComponents);
      setWizardComponents(wizardComps);

      // ✅ FIXED: Don't generate local session ID - wait for backend to return actual session_id
      // The session_id will be set after Step 1 (BOM conversion with enable_wizard=true)
      // This prevents the user from clicking "SUBMIT ALL TO LLM" with a local ID that doesn't exist in Supabase

      // Activate wizard (but session_id will be null until Step 1 completes)
      setWizardActive(true);
      setWizardProgress({ currentStep: 1, totalSteps: 5, completedSteps: [] });

      // Note: localStorage session will be saved after Step 1 completes with backend session_id

    } catch (error) {
      console.error('Error starting wizard:', error);
      await handleError(error instanceof Error ? error : 'Failed to start Connection Wizard', {
        operation: 'wizard_initialization',
        component_count: parsedComponents.length,
        wizard_mode: 'ai_assisted'
      });
    }
  };

  /**
   * Helper function to convert connections array to natural language format for LLM
   */
  const convertConnectionsToNaturalLanguage = (connections: Connection[]): string => {
    if (!connections || connections.length === 0) {
      return '';
    }

    const lines = connections.map((conn, index) => {
      const parts: string[] = [];

      // Add connection description
      if (conn.description) {
        parts.push(conn.description);
      } else {
        // Generate description from connection data
        const fromComp = conn.from_pin?.component_ref || 'component';
        const fromPin = conn.from_pin?.pin_name || conn.from_pin?.pin_id || 'pin';
        const toComps = conn.to_pins?.map(p => p.component_ref).filter(Boolean).join(', ') || 'component';
        const toPins = conn.to_pins?.map(p => p.pin_name || p.pin_id).filter(Boolean).join(', ') || 'pins';
        const netName = conn.net_name || 'signal';

        parts.push(`Connect ${fromComp} pin ${fromPin} to ${toComps} pins ${toPins} via ${netName}`);
      }

      return `${index + 1}. ${parts.join(' ')}`;
    });

    return lines.join('\n');
  };

  /**
   * Enhanced two-step wizard conversion workflow (PRODUCTION READY)
   * This function uses the CORRECT workflow that preserves ALL components
   */
  const startWizardConversion = async (connections: Connection[]) => {
    if (!file || !wizardSessionId) {
      await handleError(new Error('Missing file or wizard session ID'), {
        operation: 'wizard_conversion',
        has_file: !!file,
        has_session: !!wizardSessionId
      });
      return;
    }

    setIsProcessing(true);
    setError(null);
    setActionableError(null);
    setProcessingStatus({
      phase: 'Enhancing Schematic with User Connections',
      progress: 10,
      message: 'Preparing connections for AI enhancement...'
    });

    try {
      // Convert connections to natural language format for LLM
      const userConnections = convertConnectionsToNaturalLanguage(connections);

      logApiCall('INFO', WIZARD_ENDPOINTS.ENHANCE(wizardSessionId), {
        message: 'Starting enhanced workflow',
        connections_count: connections.length,
        user_connections_length: userConnections.length
      });

      setProcessingStatus({
        phase: 'Enhancing Schematic with User Connections',
        progress: 30,
        message: `Enhancing base schematic with ${connections.length} connections via gpt-oss:120b...`
      });

      // Call the CORRECT enhanced workflow endpoint
      const result = await wizardEnhanceSchematic(
        wizardSessionId,
        userConnections,
        'gpt-oss:120b'
      );

      setProcessingStatus({
        phase: 'Processing Results',
        progress: 80,
        message: 'Processing enhanced schematic...'
      });
      
      if (result.success) {
        // Clear wizard session on success
        localStorage.removeItem('wizard-session');
        setWizardSessionId(null);
        
        // Create downloadable blob from the S-expression content (same as auto generation mode)
        const blob = new Blob([result.schematic_content], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);

        // Create download link
        const a = document.createElement('a');
        a.href = url;
        a.download = result.output_filename || `${file.name.replace(/\.[^/.]+$/, '')}_schematic.kicad_sch`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);

        logApiCall('INFO', WIZARD_ENDPOINTS.ENHANCE(wizardSessionId), { message: 'Downloaded enhanced wizard schematic', filename: a.download });

        // Also download the library table if available
        if (result.lib_table_content) {
          const libBlob = new Blob([result.lib_table_content], { type: 'text/plain' });
          const libUrl = URL.createObjectURL(libBlob);
          const libLink = document.createElement('a');
          libLink.href = libUrl;
          libLink.download = 'sym-lib-table';
          document.body.appendChild(libLink);
          libLink.click();
          document.body.removeChild(libLink);
          URL.revokeObjectURL(libUrl);
        }

        // Add wizard-specific metadata to result
        const enhancedResult = {
          ...result,
          wizard_metadata: {
            connections_count: connections.length,
            validation_issues: wizardValidationResults.length,
            ai_suggested_connections: connections.filter(c => c.metadata?.confidence && c.metadata.confidence > wizardSettings.autoApplyThreshold).length,
            manual_connections: connections.filter(c => !c.metadata?.confidence || c.metadata.confidence <= wizardSettings.autoApplyThreshold).length,
            processing_time: Date.now() - (wizardProgress.startTime || Date.now())
          }
        };

        onJobComplete?.('wizard_job', enhancedResult);
      } else {
        throw new Error(result.error || 'Wizard conversion failed');
      }
    } catch (error) {
      console.error('Wizard conversion error:', error);
      await handleError(error instanceof Error ? error : 'Wizard conversion failed', {
        operation: 'wizard_conversion',
        connections_count: connections.length,
        file_size: file?.size
      });
    } finally {
      setIsProcessing(false);
      setWizardActive(false);
      setProcessingStatus(null);
    }
  };

  const startConversion = async (retryCount = 0) => {
    if (!file) return;

    // Check processing mode
    console.log(`🚀 startConversion called, processingMode: ${processingMode}`);
    const isWizardMode = processingMode === 'wizard';

    if (isWizardMode) {
      console.log('✅ Wizard mode detected - will generate base schematic first');
    } else {
      console.log('✅ Starting auto mode');
    }

    const maxRetries = 2;

    setIsProcessing(true);
    setError(null);
    setValidationErrors([]);
    setProcessingStatus({
      phase: 'Starting',
      progress: 0,
      message: 'Initializing conversion...'
    });

    // DEBUG: Log processing attempt with comprehensive details
    console.log('🚀 [BOM CONVERSION DEBUG] Starting conversion attempt:', {
      fileName: file.name,
      fileSize: file.size,
      fileType: file.type,
      attempt: retryCount + 1,
      maxRetries: maxRetries + 1,
      config,
      endpoint: BOM_ENDPOINTS.CONVERT_WITH_LABELS,
      parseEndpoint: BOM_ENDPOINTS.PARSE,
      timestamp: new Date().toISOString()
    });
    
    logApiCall('POST', BOM_ENDPOINTS.PARSE, { 
      fileName: file.name, 
      fileSize: file.size, 
      attempt: retryCount + 1, 
      maxRetries: maxRetries + 1,
      config 
    });

    try {
      // Step 1: Enhanced BOM parsing with component detection
      setProcessingStatus({
        phase: 'Enhanced Parsing',
        progress: 0.2,
        message: 'Parsing BOM file with intelligent component detection...'
      });

      const parseFormData = new FormData();
      parseFormData.append('file', file);
      parseFormData.append('enable_enhancement', 'true');
      parseFormData.append('enable_type_detection', 'true');
      parseFormData.append('enable_symbol_mapping', 'true');

      // DEBUG: Log parse request details
      console.log('📋 [PARSE REQUEST DEBUG] Sending parse request:', {
        endpoint: BOM_ENDPOINTS.PARSE,
        method: 'POST',
        contentType: 'multipart/form-data',
        formDataEntries: {
          file: file.name,
          enable_enhancement: 'true',
          enable_type_detection: 'true',
          enable_symbol_mapping: 'true'
        },
        url: `${window.location.origin}${BOM_ENDPOINTS.PARSE}`,
        fullUrl: `${process.env.REACT_APP_API_BASE_URL || 'http://localhost:3010'}${BOM_ENDPOINTS.PARSE}`,
        headers: {
          'Content-Type': 'multipart/form-data'
        },
        timeout: 30000
      });
      
      logApiCall('POST', BOM_ENDPOINTS.PARSE, parseFormData);

      const parseResponse = await axios.post(
        BOM_ENDPOINTS.PARSE,
        parseFormData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
          timeout: 30000, // 30 seconds for BOM parsing
        }
      );

      // DEBUG: Log successful parse response
      console.log('✅ [PARSE RESPONSE DEBUG] Parse successful:', {
        status: parseResponse.status,
        statusText: parseResponse.statusText,
        headers: parseResponse.headers,
        data: parseResponse.data,
        componentsCount: parseResponse.data.components?.length || 0,
        success: parseResponse.data.success,
        message: parseResponse.data.message
      });
      
      logApiCall('SUCCESS', BOM_ENDPOINTS.PARSE, parseResponse.data);

      if (!parseResponse.data.success || !parseResponse.data.components) {
        throw new Error(`Failed to parse BOM file: ${parseResponse.data.message || 'No components found'}`);
      }

      // Store enhanced components for library search
      setParsedComponents(parseResponse.data.components);

      // Step 2: Search for components in library if enabled
      if (enableLibrarySearch && parseResponse.data.components.length > 0) {
        setProcessingStatus({
          phase: 'Library Mapping',
          progress: 0.4,
          message: 'Mapping components to KiCad symbols and footprints...'
        });

        logApiCall('INFO', LIBRARY_ENDPOINTS.SEARCH, { 
          message: 'Searching library for enhanced components',
          componentsCount: parseResponse.data.components.length 
        });
        
        try {
          await searchComponentsInLibrary(parseResponse.data.components);
        } catch (libraryErr: any) {
          // Library search failed - log warning but continue processing
          console.warn('📚 [LIBRARY MAPPING WARNING] Library search failed, continuing with S-expression generation:', libraryErr);
          logApiCall('WARNING', LIBRARY_ENDPOINTS.SEARCH, { 
            error: libraryErr.message,
            fallback: 'continuing to S-expression generation'
          });
          
          // Update status to show library mapping was skipped
          setProcessingStatus({
            phase: 'Library Mapping Skipped',
            progress: 0.4,
            message: 'Library mapping unavailable - using built-in component types...'
          });
          
          // Brief delay to show the status
          await new Promise(resolve => setTimeout(resolve, 1000));
        }
      }

      // Step 3: S-expression generation (traditional only - AI removed from this workflow)
      const generationMethod = 'Traditional';
      const generationStartTime = Date.now();

      const timeoutConfig = {
        timeout: 60000, // 1 minute for traditional generation
        showExtendedLoader: false,
        timeoutWarningAt: undefined, // No warning for traditional generation
      };

      setProcessingStatus({
        phase: `${generationMethod} Generation`,
        progress: 0.6,
        message: 'Generating S-expression with professional circuit symbols...'
      });

      if (llmStatus) {
        setLLMStatus({ ...llmStatus, processing: true });
      }

      const formData = new FormData();
      formData.append('file', file);
      formData.append('title', config.schematic_settings.title || 'Generated Schematic');
      formData.append('company', config.schematic_settings.company || 'PCB Agent v2');
      formData.append('revision', '1.0');

      // ✅ CRITICAL FIX: Enable wizard workflow to store base schematic when in wizard mode
      if (isWizardMode) {
        formData.append('enable_wizard', 'true');
        console.log('🔮 WIZARD MODE: enable_wizard=true parameter added to BOM conversion');
      }

      // Traditional generation parameters (AI removed from this workflow)
      formData.append('enable_enhancement', 'true');
      formData.append('enable_circuit_symbols', 'true');
      formData.append('validate_output', 'true');

      // DEBUG: Log conversion request
      console.log('⚙️ [CONVERT DEBUG] Sending conversion request:', {
        endpoint: BOM_ENDPOINTS.CONVERT_WITH_LABELS,
        method: 'POST',
        contentType: 'multipart/form-data',
        formDataEntries: {
          file: file.name,
          title: config.schematic_settings.title,
          company: config.schematic_settings.company,
          revision: '1.0',
          enable_wizard: isWizardMode ? 'true' : 'false',
          enable_enhancement: 'true',
          enable_circuit_symbols: 'true',
          validate_output: 'true'
        },
        url: `${window.location.origin}${BOM_ENDPOINTS.CONVERT_WITH_LABELS}`,
        fullUrl: `${process.env.REACT_APP_API_BASE_URL || 'http://localhost:3010'}${BOM_ENDPOINTS.CONVERT_WITH_LABELS}`,
        timeout: timeoutConfig.timeout
      });

      logApiCall('POST', BOM_ENDPOINTS.CONVERT_WITH_LABELS, formData);

      try {
        const response = await axios.post(
          BOM_ENDPOINTS.CONVERT_WITH_LABELS,
          formData,
          {
            headers: {
              'Content-Type': 'multipart/form-data',
            },
            timeout: timeoutConfig.timeout,
          }
        );

        const generationTime = (Date.now() - generationStartTime) / 1000;

        // DEBUG: Log successful conversion response
        const convertEndpoint = BOM_ENDPOINTS.CONVERT_WITH_LABELS;
        console.log('🎉 [CONVERT RESPONSE DEBUG] Conversion successful:', {
          endpoint: convertEndpoint,
          status: response.status,
          statusText: response.statusText,
          headers: response.headers,
          data: response.data,
          success: response.data.success,
          componentsProcessed: response.data.components_processed,
          schematicSize: response.data.schematic_size,
          generationTime: generationTime,
          method: 'Traditional'
        });

        logApiCall('SUCCESS', convertEndpoint, response.data);

        // Update LLM status
        if (llmStatus) {
          setLLMStatus({
            ...llmStatus,
            processing: false,
            generationTime,
            qualityScore: response.data.quality_score || 75
          });
        }

        // Handle backend response (JSON format)
        if (response.data && response.data.success) {
          const result = response.data;

        // ✅ CRITICAL: Extract wizard_session_id and baseSchematic for enhanced workflow
        if (result.wizard_session_id) {
          console.log('🔮 WIZARD SESSION ID RECEIVED:', result.wizard_session_id);
          setWizardSessionId(result.wizard_session_id);
          logApiCall('INFO', BOM_ENDPOINTS.CONVERT_WITH_LABELS, {
            message: '🔮 Enhanced workflow enabled',
            wizardSessionId: result.wizard_session_id
          });

          // ✅ FIXED: Save session to localStorage with backend session_id
          if (wizardComponents.length > 0) {
            localStorage.setItem('wizard-session', JSON.stringify({
              sessionId: result.wizard_session_id,
              components: wizardComponents,
              timestamp: Date.now()
            }));
            console.log('💾 Saved wizard session to localStorage with backend session_id');
          }
        } else if (isWizardMode) {
          // ✅ FALLBACK: Backend didn't return wizard_session_id, generate one on frontend
          const tempSessionId = `temp-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
          console.warn('⚠️ Backend did not return wizard_session_id, generating temporary session:', tempSessionId);
          setWizardSessionId(tempSessionId);

          // Save to localStorage with temporary session
          if (wizardComponents.length > 0) {
            localStorage.setItem('wizard-session', JSON.stringify({
              sessionId: tempSessionId,
              components: wizardComponents,
              timestamp: Date.now()
            }));
            console.log('💾 Saved wizard session to localStorage with temporary session_id');
          }
        }

        // ✅ FIXED: Show wizard button whenever in wizard mode, regardless of session_id
        if (isWizardMode) {
          console.log('🧙 WIZARD MODE: Base schematic generated, showing wizard button');
          console.log('🧙 Current state:', {
            processingMode,
            wizardSessionId: wizardSessionId,
            parsedComponentsCount: parsedComponents.length,
            showStartWizardButton: true
          });
          setShowStartWizardButton(true);
        }

        if (result.schematic_content) {
          setBaseSchematic(result.schematic_content);
          logApiCall('INFO', BOM_ENDPOINTS.CONVERT_WITH_LABELS, {
            message: '📄 Base schematic stored for enhancement',
            schematicSize: result.schematic_content.length
          });
        }

        logApiCall('SUCCESS', BOM_ENDPOINTS.CONVERT_WITH_LABELS, {
          message: 'Processing successful',
          componentsProcessed: result.components_processed,
          schematicSize: result.schematic_size
        });

        // Create downloadable blob from the S-expression content
        const blob = new Blob([result.schematic_content], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        
        // Create download link
        const a = document.createElement('a');
        a.href = url;
        a.download = result.output_filename || `${file.name.replace(/\.[^/.]+$/, '')}_schematic.kicad_sch`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
        
        logApiCall('INFO', BOM_ENDPOINTS.CONVERT_WITH_LABELS, { message: 'Downloaded schematic', filename: a.download });
        
        // Also download the library table if available
        if (result.lib_table_content) {
          const libBlob = new Blob([result.lib_table_content], { type: 'text/plain' });
          const libUrl = URL.createObjectURL(libBlob);
          const libLink = document.createElement('a');
          libLink.href = libUrl;
          libLink.download = 'sym-lib-table';
          document.body.appendChild(libLink);
          libLink.click();
          document.body.removeChild(libLink);
          URL.revokeObjectURL(libUrl);
          
          logApiCall('INFO', BOM_ENDPOINTS.CONVERT_WITH_LABELS, { message: 'Downloaded library table', filename: 'sym-lib-table' });
        }
        
        // Update completion status
        const completionMessage = `Generated S-expression with ${result.components_processed || parseResponse.data.components.length || 0} components (${generationTime.toFixed(1)}s)`;

        setProcessingStatus({
          phase: 'Completed',
          progress: 1.0,
          message: completionMessage
        });
        
        // Call completion callback with content
        if (onProcessingComplete) {
          onProcessingComplete(parseResponse.data.components || [], result.schematic_content, {
            job_id: result.job_id,
            lib_table_content: result.lib_table_content,
            output_filename: result.output_filename,
          });
          }
        } else {
          const errorMsg = response.data?.message || 'Invalid response from conversion service';
          logApiCall('ERROR', BOM_ENDPOINTS.CONVERT_WITH_LABELS, response.data);
          throw new Error(errorMsg);
        }

        // Clear processing state after short delay
        setTimeout(() => {
          setProcessingStatus(null);
          setIsProcessing(false);
        }, 2000);

      } catch (err: any) {
        logApiCall('ERROR', BOM_ENDPOINTS.CONVERT_WITH_LABELS, { attempt: retryCount + 1, error: err });

        // Enhanced error handling with detailed logging
        let errorMessage = 'S-expression generation failed';
        let shouldRetry = false;
        let detailedError = '';

        if (err.response) {
          // Server responded with error status
          const status = err.response.status;
          const data = err.response.data;

          // DEBUG: Log detailed error response
          console.error('❌ [ERROR RESPONSE DEBUG] Server error response:', {
            status,
            statusText: err.response.statusText,
            headers: err.response.headers,
            data,
            url: err.response.config?.url,
            method: err.response.config?.method,
            baseURL: err.response.config?.baseURL,
            timeout: err.response.config?.timeout,
            requestHeaders: err.response.config?.headers,
            fullError: err
          });

          logApiCall('ERROR', BOM_ENDPOINTS.CONVERT_WITH_LABELS, { status, data });

          switch (status) {
            case 400:
              errorMessage = data?.detail || data?.message || getErrorMessage(400);
              detailedError = `Bad Request: ${JSON.stringify(data)}`;
              break;
            case 404:
              errorMessage = getErrorMessage(404);
              detailedError = `Not Found: ${BOM_ENDPOINTS.CONVERT_WITH_LABELS} - Service may be down`;
              shouldRetry = retryCount < maxRetries;
              break;
            case 413:
              errorMessage = getErrorMessage(413);
              detailedError = `Payload Too Large: File size ${file.size} bytes exceeds server limit`;
              break;
            case 500:
              errorMessage = getErrorMessage(500);
              detailedError = `Internal Server Error: ${data?.detail || data?.message || 'Unknown server error'}`;
              shouldRetry = retryCount < maxRetries;
              break;
            case 502:
            case 503:
              errorMessage = getErrorMessage(status);
              detailedError = `${status === 502 ? 'Bad Gateway' : 'Service Unavailable'}: ${data?.detail || 'Server overloaded'}`;
              shouldRetry = retryCount < maxRetries;
              break;
            default:
              errorMessage = data?.detail || data?.message || getErrorMessage(status);
              detailedError = `HTTP ${status}: ${JSON.stringify(data)}`;
              shouldRetry = retryCount < maxRetries && status >= 500;
          }

          // Check for validation errors in the response
          if (data?.validation_errors) {
            setValidationErrors(data.validation_errors);
            logApiCall('WARNING', BOM_ENDPOINTS.CONVERT_WITH_LABELS, {
              message: 'Found validation errors',
              errorsCount: data.validation_errors.length
            });
          }

        } else if (err.request) {
          // Network error (no response received)
          // DEBUG: Log detailed network error
          console.error('🌐 [NETWORK ERROR DEBUG] Network error details:', {
            type: 'network',
            request: err.request,
            message: err.message,
            code: err.code,
            config: err.config,
            url: err.config?.url,
            baseURL: err.config?.baseURL,
            method: err.config?.method,
            timeout: err.config?.timeout,
            headers: err.config?.headers,
            fullError: err
          });

          logApiCall('ERROR', BOM_ENDPOINTS.CONVERT_WITH_LABELS, { type: 'network', request: err.request });
          errorMessage = `Network error. Cannot connect to conversion service. Please check your connection and ensure the backend is running.`;
          detailedError = `Network Error: No response from ${BOM_ENDPOINTS.CONVERT_WITH_LABELS} - ${err.message}`;
          shouldRetry = retryCount < maxRetries;
        } else if (err.code === 'ECONNABORTED') {
          // Timeout error
          // DEBUG: Log timeout error details
          console.error('⏰ [TIMEOUT ERROR DEBUG] Request timeout details:', {
            type: 'timeout',
            code: err.code,
            message: err.message,
            config: err.config,
            timeout: err.config?.timeout,
            url: err.config?.url,
            method: err.config?.method,
            fullError: err
          });

          logApiCall('ERROR', BOM_ENDPOINTS.CONVERT_WITH_LABELS, { type: 'timeout', error: err });
          errorMessage = 'Request timeout. The conversion is taking too long to complete.';
          detailedError = `Timeout Error: ${err.message}`;
          shouldRetry = retryCount < maxRetries;
        } else {
          // Other error
          // DEBUG: Log unexpected error details
          console.error('❓ [UNEXPECTED ERROR DEBUG] Unexpected error details:', {
            type: 'unexpected',
            message: err.message,
            name: err.name,
            stack: err.stack,
            code: err.code,
            config: err.config,
            fullError: err
          });

          logApiCall('ERROR', BOM_ENDPOINTS.CONVERT_WITH_LABELS, { type: 'unexpected', error: err });
          errorMessage = err.message || 'An unexpected error occurred during S-expression generation';
          detailedError = `Unexpected Error: ${err.message || 'Unknown error'}`;
        }

        // Retry logic
        if (shouldRetry) {
          const retryDelay = Math.pow(2, retryCount) * 1500; // Exponential backoff with longer delays
          logApiCall('INFO', BOM_ENDPOINTS.CONVERT_WITH_LABELS, {
            message: `Retrying in ${retryDelay}ms`,
            attempt: retryCount + 2,
            maxRetries: maxRetries + 1
          });

          setProcessingStatus({
            phase: 'Retrying',
            progress: 0.1,
            message: `Retrying conversion in ${retryDelay / 1000} seconds... (Attempt ${retryCount + 2}/${maxRetries + 1})`
          });

          setTimeout(() => {
            startConversion(retryCount + 1);
          }, retryDelay);
        } else {
          // Final error - no more retries
          logApiCall('ERROR', BOM_ENDPOINTS.CONVERT_WITH_LABELS, {
            type: 'final',
            attempts: retryCount + 1,
            error: detailedError
          });
          // Use actionable error handling
          await handleError(`${errorMessage}${retryCount > 0 ? ` (After ${retryCount + 1} attempts)` : ''}`, {
            retry_count: retryCount + 1,
            detailed_error: detailedError,
            file_size: file?.size,
            file_name: file?.name,
            operation: 'conversion'
          });
          setIsProcessing(false);
          setProcessingStatus(null);
        }
      }
    } catch (outerErr: any) {
      // Outer try-catch for entire processing workflow
      console.error('❌ [OUTER ERROR] Unexpected error in startConversion:', outerErr);
      await handleError('An unexpected error occurred during BOM processing', {
        error: outerErr.message,
        file_name: file?.name,
        operation: 'bom_processing'
      });
      setIsProcessing(false);
      setProcessingStatus(null);
    }
  };

  // Two-Stage Workflow Processing Methods
  const startTwoStageGeneration = async () => {
    if (!file) return;

    setIsProcessing(true);
    setError(null);
    setTwoStageStatus({ baseGenerated: false, enhanced: false });
    setEnhancementProgress({
      stage: 'base',
      progress: 0,
      message: 'Starting two-stage schematic generation...'
    });

    try {
      // Step 1: Generate base schematic (components only)
      setEnhancementProgress({
        stage: 'base',
        progress: 20,
        message: 'Generating base schematic with components...'
      });

      const components: EnhancementComponent[] = parsedComponents.map(comp => ({
        reference: comp.reference,
        value: comp.value,
        description: comp.description || '',
        footprint: comp.footprint || '',
        lib_id: comp.kicad_symbol || '',
        component_type: comp.type || 'generic'
      }));

      const baseResult = await generateBase(components, config.schematic_settings);
      
      if (baseResult.success) {
        setBaseSchematic(baseResult.schematic_content);
        setTwoStageStatus(prev => ({ ...prev, baseGenerated: true }));
        
        setEnhancementProgress({
          stage: 'base',
          progress: 50,
          message: 'Base schematic generated successfully!'
        });

        // If in full workflow mode and we have connections, proceed to enhancement
        if (twoStageMode === 'full_workflow' && wizardConnections.length > 0) {
          await enhanceSchematic(baseResult.schematic_content, wizardConnections);
        } else {
          // Base-only mode or no connections - complete
          setEnhancementProgress({
            stage: 'base',
            progress: 100,
            message: 'Two-stage generation complete (base schematic only)'
          });
          
          const finalResult = {
            success: true,
            schematic_content: baseResult.schematic_content,
            job_id: `two_stage_${Date.now()}`,
            components: parsedComponents,
            files_generated: { schematic: baseResult.schematic_content },
            statistics: {
              component_types: parsedComponents.reduce((types, comp) => {
                const type = comp.type || 'unknown';
                types[type] = (types[type] || 0) + comp.quantity;
                return types;
              }, {} as Record<string, number>),
              total_quantity: parsedComponents.reduce((sum, comp) => sum + comp.quantity, 0),
              unique_manufacturers: new Set(parsedComponents.map(c => c.manufacturer).filter(Boolean)).size,
              manufacturers: Array.from(new Set(parsedComponents.map(c => c.manufacturer).filter(Boolean))) as string[],
              components_with_datasheet: parsedComponents.filter(c => c.datasheet).length,
              components_with_part_number: parsedComponents.filter(c => c.part_number).length,
              unique_footprints: new Set(parsedComponents.map(c => c.footprint)).size,
              unique_values: new Set(parsedComponents.map(c => c.value)).size,
              workflow_used: 'components_only' as const,
              component_count: baseResult.component_count,
              generation_time_ms: baseResult.generation_time_ms
            },
            metadata: {
              total_components: baseResult.component_count,
              unique_components: components.length,
              generation_time: baseResult.generation_time_ms / 1000,
              kicad_version: '7.0',
              generator: 'PCB Agent Two-Stage',
              two_stage_mode: true,
              stage_completed: 'base_only'
            }
          };
          
          onJobComplete?.('two_stage_base', finalResult);
        }
      } else {
        throw new Error(baseResult.error_message || 'Base schematic generation failed');
      }

    } catch (error) {
      console.error('Two-stage generation error:', error);
      await handleError(error instanceof Error ? error : 'Two-stage generation failed', {
        operation: 'two_stage_generation',
        stage: 'base',
        component_count: parsedComponents.length
      });
    } finally {
      if (twoStageMode === 'base_only' || wizardConnections.length === 0) {
        setIsProcessing(false);
        setEnhancementProgress(null);
      }
    }
  };

  const enhanceSchematic = async (baseSchematicContent: string, connections: Connection[]) => {
    try {
      setEnhancementProgress({
        stage: 'enhancement',
        progress: 60,
        message: 'Enhancing schematic with connections...'
      });

      const enhancementConnections = connections.map(conn => ({
        from_component: conn.from_pin?.component_ref || '',
        from_pin: conn.from_pin?.pin_name || conn.from_pin?.pin_id || '',
        to_component: conn.to_pins?.[0]?.component_ref || '',
        to_pin: conn.to_pins?.[0]?.pin_name || conn.to_pins?.[0]?.pin_id || '',
        net_name: conn.net_name,
        connection_type: 'direct'
      }));

      const enhanceResult = await enhance(
        baseSchematicContent,
        enhancementConnections,
        config.schematic_settings
      );

      if (enhanceResult.success) {
        setEnhancedSchematic(enhanceResult.enhanced_schematic);
        setTwoStageStatus(prev => ({ 
          ...prev, 
          enhanced: true,
          validationResults: enhanceResult.validation_results,
          workflowUsed: 'two_stage',
          performanceMetrics: enhanceResult.performance_metrics
        }));

        setEnhancementProgress({
          stage: 'validation',
          progress: 80,
          message: 'Validating enhanced schematic...'
        });

        // Optional: Run validation (check if validation is requested)
        const shouldValidate = true; // Default to validation for two-stage workflow
        if (shouldValidate) {
          const validationResult = await validate(enhanceResult.enhanced_schematic, enhancementConnections);
          setTwoStageStatus(prev => ({ 
            ...prev, 
            validationResults: validationResult
          }));
        }

        setEnhancementProgress({
          stage: 'validation',
          progress: 100,
          message: 'Two-stage schematic generation complete!'
        });

        const finalResult = {
          success: true,
          schematic_content: enhanceResult.enhanced_schematic,
          job_id: `two_stage_enhanced_${Date.now()}`,
          components: parsedComponents,
          files_generated: { schematic: enhanceResult.enhanced_schematic },
          statistics: {
            component_types: parsedComponents.reduce((types, comp) => {
              const type = comp.type || 'unknown';
              types[type] = (types[type] || 0) + comp.quantity;
              return types;
            }, {} as Record<string, number>),
            total_quantity: parsedComponents.reduce((sum, comp) => sum + comp.quantity, 0),
            unique_manufacturers: new Set(parsedComponents.map(c => c.manufacturer).filter(Boolean)).size,
            manufacturers: Array.from(new Set(parsedComponents.map(c => c.manufacturer).filter(Boolean))) as string[],
            components_with_datasheet: parsedComponents.filter(c => c.datasheet).length,
            components_with_part_number: parsedComponents.filter(c => c.part_number).length,
            unique_footprints: new Set(parsedComponents.map(c => c.footprint)).size,
            unique_values: new Set(parsedComponents.map(c => c.value)).size,
            workflow_used: 'two_stage' as const,
            connections_added: enhanceResult.connections_added,
            labels_added: enhanceResult.labels_added,
            wires_added: enhanceResult.wires_added,
            validation_results: enhanceResult.validation_results,
            performance_metrics: enhanceResult.performance_metrics
          },
          metadata: {
            total_components: parsedComponents.length,
            unique_components: parsedComponents.length,
            generation_time: (enhanceResult.performance_metrics?.total_time || 0) / 1000,
            kicad_version: '7.0',
            generator: 'PCB Agent Two-Stage Enhanced',
            two_stage_mode: true,
            stages_completed: ['base', 'enhancement'],
            base_schematic_length: baseSchematicContent.length,
            enhanced_schematic_length: enhanceResult.enhanced_schematic.length
          }
        };

        onJobComplete?.('two_stage_enhanced', finalResult);
      } else {
        throw new Error(enhanceResult.error_message || 'Schematic enhancement failed');
      }

    } catch (error) {
      console.error('Schematic enhancement error:', error);
      await handleError(error instanceof Error ? error : 'Schematic enhancement failed', {
        operation: 'schematic_enhancement',
        stage: 'enhancement',
        connections_count: connections.length
      });
    } finally {
      setIsProcessing(false);
      setEnhancementProgress(null);
    }
  };

  const handleTwoStageModeChange = (mode: 'disabled' | 'base_only' | 'full_workflow') => {
    setTwoStageMode(mode);
    
    // Save preference
    localStorage.setItem('two-stage-mode', mode);
    
    // Reset state when mode changes
    setBaseSchematic('');
    setEnhancedSchematic('');
    setTwoStageStatus({ baseGenerated: false, enhanced: false });
  };

  const startTwoStageProcessing = async () => {
    if (twoStageMode === 'disabled') {
      // Fall back to traditional processing
      await startConversion();
    } else {
      await startTwoStageGeneration();
    }
  };

  // Removed retry and delete job functions

  // Removed download and preview functions since using direct file response

  // Removed unused utility functions

  const getValidationIcon = (severity: string) => {
    switch (severity) {
      case 'error':
        return <AlertCircle className="w-4 h-4 text-red-500" />;
      case 'warning':
        return <AlertTriangle className="w-4 h-4 text-yellow-500" />;
      case 'info':
        return <Info className="w-4 h-4 text-blue-500" />;
      default:
        return <AlertCircle className="w-4 h-4 text-gray-500" />;
    }
  };

  const getValidationColorClass = (severity: string) => {
    switch (severity) {
      case 'error':
        return 'border-red-200 bg-red-50 text-red-700';
      case 'warning':
        return 'border-yellow-200 bg-yellow-50 text-yellow-700';
      case 'info':
        return 'border-blue-200 bg-blue-50 text-blue-700';
      default:
        return 'border-gray-200 bg-gray-50 text-gray-700';
    }
  };

  // If progressive initialization is requested, render the progressive mode
  if (showProgressiveInit) {
    return (
      <div className="space-y-6">
        <div className="bg-white rounded-lg border p-6">
          <div className="mb-4">
            <h2 className="text-xl font-semibold text-gray-900 mb-2">
              🔄 Progressive Initialization
            </h2>
            <p className="text-gray-600">
              Using comprehensive fallback system to ensure the Connection Wizard works with your data.
            </p>
          </div>
          
          <ProgressiveInitializationMode
            bomData={parsedComponents}
            mode="ai_assisted"
            projectName={config.schematic_settings?.title || 'PCB Project'}
            onSuccess={(result) => {
              console.log('Progressive initialization successful:', result);
              setShowProgressiveInit(false);
              setWizardActive(true);
              // Continue with standard wizard flow
            }}
            onSkip={() => {
              setShowProgressiveInit(false);
              setWizardActive(false);
              // Continue with normal BOM processing
            }}
          />
          
          <div className="mt-4 flex gap-2">
            <button
              onClick={() => {
                setShowProgressiveInit(false);
                setWizardActive(false);
              }}
              className="px-4 py-2 text-gray-600 hover:text-gray-800 transition-colors"
            >
              ← Back to Normal Processing
            </button>
          </div>
        </div>
      </div>
    );
  }

  // If wizard is active, render the wizard component
  if (wizardActive) {
    return (
      <div className="space-y-6">
        {/* Wizard Header */}
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-3">
              <Wand2 className="w-6 h-6 text-purple-600" />
              <div>
                <h2 className="text-xl font-semibold text-gray-900">Connection Wizard</h2>
                <p className="text-sm text-gray-600">
                  Step {wizardProgress.currentStep} of {wizardProgress.totalSteps} • Session: {wizardSessionId?.split('_')[1]}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <div className="text-sm text-gray-500">
                {wizardComponents.length} components • {wizardConnections.length} connections
              </div>
              <button
                onClick={handleWizardCancel}
                className="px-3 py-1 text-sm text-gray-600 hover:text-gray-800 border border-gray-300 rounded hover:bg-gray-50"
              >
                Cancel Wizard
              </button>
            </div>
          </div>
          
          {/* Progress Bar */}
          <div className="w-full bg-gray-200 rounded-full h-2 mb-4">
            <div 
              className="bg-purple-600 h-2 rounded-full transition-all duration-300"
              style={{ width: `${(wizardProgress.currentStep / wizardProgress.totalSteps) * 100}%` }}
            />
          </div>
        </div>

        {/* Connection Wizard Component */}
        <WizardProvider>
          <ConnectionWizard
            bomData={wizardComponents}
            onComplete={handleWizardComplete}
            onSkip={handleWizardCancel}
            baseSchematic={baseSchematic}
            sessionId={wizardSessionId || undefined}
          />
        </WizardProvider>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Processing Mode Selection */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-2">
              {processingMode === 'auto' ? (
                <Play className="w-5 h-5 text-blue-600" />
              ) : (
                <Wand2 className="w-5 h-5 text-purple-600" />
              )}
              <h3 className="text-lg font-semibold text-gray-900">Processing Mode</h3>
            </div>
            <div className="flex items-center gap-2">
              <div className="px-3 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-700">
                {processingMode === 'auto' ? 'Auto Generation' : 'Connection Wizard'}
              </div>
              {/* Components Status Indicator */}
              {file && (
                <div className={`px-2 py-1 rounded-full text-xs font-medium ${
                  parsedComponents.length > 0 
                    ? 'bg-green-100 text-green-700' 
                    : 'bg-yellow-100 text-yellow-700'
                }`}>
                  {parsedComponents.length > 0 
                    ? `${parsedComponents.length} components ready` 
                    : 'Parsing components...'}
                </div>
              )}
            </div>
          </div>
          
          <button
            onClick={() => setShowModeSwitch(!showModeSwitch)}
            className="text-sm text-blue-600 hover:text-blue-800 underline"
          >
            Switch Mode
          </button>
        </div>

        {/* Mode Benefits Display */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
          <div className={`p-4 rounded-lg border-2 transition-all ${
            processingMode === 'auto' 
              ? 'border-blue-200 bg-blue-50' 
              : 'border-gray-200 bg-gray-50'
          }`}>
            <div className="flex items-center gap-2 mb-2">
              <Play className={`w-5 h-5 ${
                processingMode === 'auto' ? 'text-blue-600' : 'text-gray-400'
              }`} />
              <h4 className={`font-medium ${
                processingMode === 'auto' ? 'text-blue-900' : 'text-gray-700'
              }`}>Auto Generation</h4>
            </div>
            <ul className={`text-sm space-y-1 ${
              processingMode === 'auto' ? 'text-blue-700' : 'text-gray-600'
            }`}>
              <li>• Fast, automated schematic generation</li>
              <li>• AI-powered component analysis</li>
              <li>• Intelligent net label creation</li>
              <li>• Best for standard circuits</li>
            </ul>
          </div>
          
          <div className={`p-4 rounded-lg border-2 transition-all ${
            processingMode === 'wizard' 
              ? 'border-purple-200 bg-purple-50' 
              : 'border-gray-200 bg-gray-50'
          }`}>
            <div className="flex items-center gap-2 mb-2">
              <Wand2 className={`w-5 h-5 ${
                processingMode === 'wizard' ? 'text-purple-600' : 'text-gray-400'
              }`} />
              <h4 className={`font-medium ${
                processingMode === 'wizard' ? 'text-purple-900' : 'text-gray-700'
              }`}>Connection Wizard</h4>
            </div>
            <ul className={`text-sm space-y-1 ${
              processingMode === 'wizard' ? 'text-purple-700' : 'text-gray-600'
            }`}>
              <li>• Interactive connection creation</li>
              <li>• Real-time validation feedback</li>
              <li>• Visual circuit editor</li>
              <li>• Perfect for complex circuits</li>
            </ul>
          </div>
        </div>

        {/* Debug: Direct Wizard Mode Button */}
        <div className="mt-4 p-3 bg-purple-50 border border-purple-200 rounded-lg">
          <div className="flex items-center justify-between">
            <div>
              <h4 className="font-medium text-purple-900">Quick Access</h4>
              <p className="text-sm text-purple-700">Force enable Connection Wizard mode</p>
            </div>
            <button
              onClick={() => {
                console.log('🧙 Direct wizard activation');
                localStorage.setItem('bom-processing-mode', 'wizard');
                setProcessingMode('wizard');
                setTimeout(() => window.location.reload(), 500);
              }}
              className="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors"
            >
              🧙 Enable Wizard
            </button>
          </div>
        </div>

        {/* Mode Switch Panel */}
        {showModeSwitch && (
          <div className="border-t pt-4">
            <div className="flex items-center justify-between mb-3">
              <h4 className="font-medium text-gray-900">Select Processing Mode</h4>
              <button
                onClick={() => setShowModeSwitch(false)}
                className="text-gray-400 hover:text-gray-600"
              >
                ✕
              </button>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <button
                onClick={() => {
                  console.log('🔘 Auto mode button clicked');
                  handleModeSwitch('auto');
                  setTimeout(() => setShowModeSwitch(false), 100);
                }}
                className={`p-4 text-left border rounded-lg transition-all ${
                  processingMode === 'auto'
                    ? 'border-blue-300 bg-blue-50 ring-2 ring-blue-200'
                    : 'border-gray-200 hover:border-blue-200 hover:bg-blue-50'
                }`}
              >
                <div className="flex items-center gap-2 mb-2">
                  <Play className="w-5 h-5 text-blue-600" />
                  <span className="font-medium text-gray-900">Auto Generation</span>
                  {processingMode === 'auto' && <Check className="w-4 h-4 text-blue-600 ml-auto" />}
                </div>
                <p className="text-sm text-gray-600">
                  Let AI handle everything automatically with intelligent defaults.
                </p>
              </button>
              
              <button
                onClick={() => {
                  console.log('🔘 Wizard mode button clicked');
                  handleModeSwitch('wizard');
                  setTimeout(() => setShowModeSwitch(false), 100);
                }}
                className={`p-4 text-left border rounded-lg transition-all ${
                  processingMode === 'wizard'
                    ? 'border-purple-300 bg-purple-50 ring-2 ring-purple-200'
                    : 'border-gray-200 hover:border-purple-200 hover:bg-purple-50'
                }`}
              >
                <div className="flex items-center gap-2 mb-2">
                  <Wand2 className="w-5 h-5 text-purple-600" />
                  <span className="font-medium text-gray-900">Connection Wizard</span>
                  {processingMode === 'wizard' && <Check className="w-4 h-4 text-purple-600 ml-auto" />}
                </div>
                <p className="text-sm text-gray-600">
                  Step-by-step guided process with visual editing and validation.
                </p>
              </button>
            </div>
            
            {(isProcessing || wizardActive) && (
              <div className="mt-3 p-3 bg-yellow-50 border border-yellow-200 rounded-lg">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-yellow-600" />
                  <span className="text-sm font-medium text-yellow-800">
                    Switching modes will cancel the current process
                  </span>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Wizard Settings (when wizard mode is selected) */}
        {processingMode === 'wizard' && (
          <div className="border-t pt-4">
            <h4 className="font-medium text-gray-900 mb-3">Wizard Settings</h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  AI Assistance Level
                </label>
                <select
                  value={wizardSettings.aiAssistanceLevel}
                  onChange={(e) => setWizardSettings(prev => ({
                    ...prev,
                    aiAssistanceLevel: e.target.value as 'low' | 'medium' | 'high'
                  }))}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm focus:ring-purple-500 focus:border-purple-500"
                >
                  <option value="low">Low - Minimal suggestions</option>
                  <option value="medium">Medium - Balanced assistance</option>
                  <option value="high">High - Maximum automation</option>
                </select>
              </div>
              
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Auto-Apply Threshold ({(wizardSettings.autoApplyThreshold * 100).toFixed(0)}%)
                </label>
                <input
                  type="range"
                  min="0.5"
                  max="1"
                  step="0.05"
                  value={wizardSettings.autoApplyThreshold}
                  onChange={(e) => setWizardSettings(prev => ({
                    ...prev,
                    autoApplyThreshold: parseFloat(e.target.value)
                  }))}
                  className="w-full"
                />
              </div>
              
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Validation Strictness
                </label>
                <select
                  value={wizardSettings.validationStrictness}
                  onChange={(e) => setWizardSettings(prev => ({
                    ...prev,
                    validationStrictness: e.target.value as 'relaxed' | 'standard' | 'strict'
                  }))}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm focus:ring-purple-500 focus:border-purple-500"
                >
                  <option value="relaxed">Relaxed - Fewer checks</option>
                  <option value="standard">Standard - Balanced validation</option>
                  <option value="strict">Strict - Comprehensive checks</option>
                </select>
              </div>
              
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Default Connection Mode
                </label>
                <select
                  value={wizardSettings.defaultConnectionMode}
                  onChange={(e) => setWizardSettings(prev => ({
                    ...prev,
                    defaultConnectionMode: e.target.value as 'auto' | 'guided' | 'manual'
                  }))}
                  className="w-full px-3 py-2 border border-gray-300 rounded-md text-sm focus:ring-purple-500 focus:border-purple-500"
                >
                  <option value="auto">Auto - AI decides connections</option>
                  <option value="guided">Guided - AI suggests, you confirm</option>
                  <option value="manual">Manual - Full manual control</option>
                </select>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Library Integration Controls */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900">Component Library Integration</h3>
          <div className="flex items-center gap-4">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={enableLibrarySearch}
                onChange={(e) => setEnableLibrarySearch(e.target.checked)}
                className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
              />
              <span className="text-sm text-gray-700">Enable Library Search</span>
            </label>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setMappingMode('automatic')}
                className={`px-3 py-1 rounded text-sm font-medium transition-colors ${
                  mappingMode === 'automatic' 
                    ? 'bg-blue-100 text-blue-700' 
                    : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                }`}
              >
                Automatic
              </button>
              <button
                onClick={() => setMappingMode('manual')}
                className={`px-3 py-1 rounded text-sm font-medium transition-colors ${
                  mappingMode === 'manual' 
                    ? 'bg-blue-100 text-blue-700' 
                    : 'bg-gray-100 text-gray-700 hover:bg-gray-200'
                }`}
              >
                Manual
              </button>
            </div>
          </div>
        </div>

        {enableLibrarySearch && (
          <div className="space-y-4">
            {/* Library Search Results */}
            {librarySearchResults && (
              <div className="border border-gray-200 rounded-lg p-4">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="font-medium text-gray-900">Library Search Results</h4>
                  <div className="flex items-center gap-4 text-sm text-gray-600">
                    <span>Match Rate: {(librarySearchResults.summary.completeMatchRate * 100).toFixed(1)}%</span>
                    <span>Avg Confidence: {(librarySearchResults.summary.averageConfidence * 100).toFixed(1)}%</span>
                  </div>
                </div>
                
                <div className="space-y-2 max-h-60 overflow-y-auto">
                  {componentMappings.map((mapping, idx) => {
                    const confidenceLevel = mapping.confidence_score >= 0.9 ? 'exact' :
                                          mapping.confidence_score >= 0.7 ? 'high' :
                                          mapping.confidence_score >= 0.5 ? 'medium' : 'low';
                    
                    return (
                      <div key={idx} className="flex items-center justify-between p-3 bg-gray-50 rounded border">
                        <div className="flex items-center gap-3">
                          <div className="flex items-center gap-2">
                            <span className="font-medium text-sm">{mapping.bom_reference}</span>
                            <span className="text-xs text-gray-500">
                              Component Mapping
                            </span>
                          </div>
                          <ChevronRight className="w-4 h-4 text-gray-400" />
                          <div className="flex items-center gap-2">
                            {mapping.kicad_symbol && (
                              <div className="flex items-center gap-1 text-blue-600">
                                <Zap className="w-4 h-4" />
                                <span className="text-xs">{mapping.kicad_symbol}</span>
                              </div>
                            )}
                            {mapping.kicad_footprint && (
                              <div className="flex items-center gap-1 text-green-600">
                                <Package className="w-4 h-4" />
                                <span className="text-xs">{mapping.kicad_footprint}</span>
                              </div>
                            )}
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <div className={`px-2 py-1 rounded text-xs font-medium ${
                            confidenceLevel === 'exact' ? 'bg-green-100 text-green-700' :
                            confidenceLevel === 'high' ? 'bg-blue-100 text-blue-700' :
                            confidenceLevel === 'medium' ? 'bg-yellow-100 text-yellow-700' :
                            'bg-red-100 text-red-700'
                          }`}>
                            {confidenceLevel}
                          </div>
                          <button
                            onClick={() => {
                              // Find the corresponding BOM component
                              const bomComponent = parsedComponents.find(comp => comp.reference === mapping.bom_reference);
                              if (bomComponent) {
                                setSelectedBomComponent(bomComponent);
                                setShowMappingInterface(true);
                              }
                            }}
                            className="p-1 text-gray-400 hover:text-gray-600"
                          >
                            <Eye className="w-4 h-4" />
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Manual Mapping Button */}
            {mappingMode === 'manual' && parsedComponents.length > 0 && (
              <div className="flex justify-center">
                <button
                  onClick={() => setShowMappingInterface(true)}
                  className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
                >
                  <Search className="w-4 h-4" />
                  Open Component Mapping Interface
                </button>
              </div>
            )}

            {/* Search Status */}
            {searchingComponents && (
              <div className="flex items-center gap-2 p-3 bg-blue-50 border border-blue-200 rounded-lg">
                <RefreshCw className="w-4 h-4 text-blue-600 animate-spin" />
                <span className="text-sm text-blue-700">Searching KiCad library for components...</span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* LLM Generation Panel */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3">
            <Brain className="w-5 h-5 text-purple-600" />
            <h3 className="text-lg font-semibold text-gray-900">
              AI Generation ({llmStatus?.fallbackInfo?.selected_model || 'gpt-oss:120b'})
            </h3>
            {llmStatus && (
              <div className={`px-2 py-1 rounded text-xs font-medium ${
                llmStatus.available 
                  ? llmStatus.fallbackInfo?.is_preferred_model
                    ? 'bg-green-100 text-green-700'
                    : 'bg-yellow-100 text-yellow-700'
                  : 'bg-red-100 text-red-700'
              }`}>
                {llmStatus.available 
                  ? llmStatus.fallbackInfo?.is_preferred_model 
                    ? 'Optimal' 
                    : 'Fallback'
                  : 'Ready'}
              </div>
            )}
            {llmStatus?.fallbackInfo && !llmStatus.fallbackInfo.is_preferred_model && (
              <div className="px-2 py-1 rounded text-xs font-medium bg-blue-100 text-blue-700">
                Rank #{llmStatus.fallbackInfo.model_rank}
              </div>
            )}
          </div>

          {/* AI Generation checkbox removed - AI only used in Connection Wizard mode */}
        </div>

        {llmStatus?.available ? (
          <div className="space-y-4">
            {/* LLM Status Info with Fallback Details */}
            <div className={`p-3 border rounded-lg ${
              llmStatus.fallbackInfo?.is_preferred_model
                ? 'bg-green-50 border-green-200'
                : 'bg-yellow-50 border-yellow-200'
            }`}>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <Cpu className={`w-4 h-4 ${
                    llmStatus.fallbackInfo?.is_preferred_model ? 'text-green-600' : 'text-yellow-600'
                  }`} />
                  <div>
                    <p className={`text-sm font-medium ${
                      llmStatus.fallbackInfo?.is_preferred_model ? 'text-green-900' : 'text-yellow-900'
                    }`}>
                      {llmStatus.fallbackInfo?.selected_model || llmStatus.model} Model Ready
                      {llmStatus.fallbackInfo && !llmStatus.fallbackInfo.is_preferred_model && (
                        <span className="ml-2 text-xs bg-yellow-200 text-yellow-800 px-1.5 py-0.5 rounded">
                          Fallback Model
                        </span>
                      )}
                    </p>
                    <p className={`text-xs ${
                      llmStatus.fallbackInfo?.is_preferred_model ? 'text-green-700' : 'text-yellow-700'
                    }`}>
                      {llmStatus.fallbackInfo?.is_preferred_model 
                        ? 'Optimal model - best quality generation expected'
                        : `Using fallback model (${llmStatus.fallbackInfo?.available_models_count || 0} models available)`
                      }
                    </p>
                    {llmStatus.fallbackInfo?.unavailable_preferred_models && 
                     llmStatus.fallbackInfo.unavailable_preferred_models.length > 0 && (
                      <p className="text-xs text-gray-600 mt-1">
                        Preferred unavailable: {llmStatus.fallbackInfo.unavailable_preferred_models.join(', ')}
                      </p>
                    )}
                  </div>
                </div>
                
                {llmStatus.generationTime && (
                  <div className="text-right">
                    <p className={`text-sm font-medium ${
                      llmStatus.fallbackInfo?.is_preferred_model ? 'text-green-900' : 'text-yellow-900'
                    }`}>
                      Last Generation: {llmStatus.generationTime.toFixed(1)}s
                    </p>
                    {llmStatus.qualityScore && (
                      <p className="text-xs text-purple-700">
                        Quality Score: {llmStatus.qualityScore}%
                      </p>
                    )}
                </div>
              )}
            </div>
            </div>

            {/* LLM Options removed - AI only used in Connection Wizard mode */}
          </div>
        ) : (
          <div className="p-4 bg-gray-50 border border-gray-200 rounded-lg">
            <div className="flex items-center gap-2 text-gray-600 mb-2">
              <AlertCircle className="w-4 h-4" />
              <span className="text-sm font-medium">AI Enhancement Ready</span>
            </div>
            
            {llmStatus?.error && (
              <div className="mb-3 p-2 bg-red-50 border border-red-200 rounded text-sm text-red-700">
                <strong>Error:</strong> {llmStatus.error}
              </div>
            )}
            
            {llmStatus?.connectionStatus && (
              <div className="mb-3 space-y-1 text-xs text-gray-600">
                <div className="flex items-center justify-between">
                  <span>Ollama Service:</span>
                  <span className={`px-2 py-1 rounded text-xs font-medium ${
                    llmStatus.connectionStatus.ollama_available 
                      ? 'bg-green-100 text-green-700' 
                      : 'bg-red-100 text-red-700'
                  }`}>
                    {llmStatus.connectionStatus.ollama_available ? 'Connected' : 'Disconnected'}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span>gpt-oss:120b Model (120B):</span>
                  <span className={`px-2 py-1 rounded text-xs font-medium ${
                    llmStatus.connectionStatus.model_available 
                      ? 'bg-green-100 text-green-700' 
                      : 'bg-red-100 text-red-700'
                  }`}>
                    {llmStatus.connectionStatus.model_available ? 'Available' : 'Missing'}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Connection URL:</span>
                  <span className="text-gray-500 font-mono text-xs">
                    {llmStatus.connectionStatus.connection_url}
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <span>Total Models:</span>
                  <span className="text-gray-700">{llmStatus.connectionStatus.models_count}</span>
                </div>
              </div>
            )}
            
            <p className="text-xs text-gray-500">
              Using traditional generation with professional circuit symbols.
            </p>
            
            {!llmStatus?.connectionStatus?.ollama_available && (
              <div className="mt-2 p-2 bg-blue-50 border border-blue-200 rounded text-xs text-blue-700">
                <strong>To enable AI generation:</strong><br />
                1. Start Ollama: <code className="bg-blue-100 px-1 rounded">ollama serve</code><br />
                2. Install model: <code className="bg-blue-100 px-1 rounded">ollama pull gpt-oss:120b</code>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Configuration Panel */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-semibold text-gray-900">S-Expression Configuration</h3>
          <button
            onClick={() => setShowConfig(!showConfig)}
            className="flex items-center gap-2 text-sm text-blue-600 hover:text-blue-700"
          >
            <Settings className="w-4 h-4" />
            {showConfig ? 'Hide' : 'Show'} Settings
          </button>
        </div>

        {showConfig && (
          <div className="grid md:grid-cols-2 gap-6">
            <div className="space-y-4">
              <h4 className="font-medium text-gray-900">Schematic Settings</h4>
              
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Paper Size
                </label>
                <select
                  value={config.schematic_settings.paper_size}
                  onChange={(e) => setConfig(prev => ({
                    ...prev,
                    schematic_settings: {
                      ...prev.schematic_settings,
                      paper_size: e.target.value as 'A4' | 'A3' | 'A2' | 'A1' | 'Letter' | 'Legal'
                    }
                  }))}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                >
                  <option value="A4">A4</option>
                  <option value="A3">A3</option>
                  <option value="Letter">Letter</option>
                  <option value="Legal">Legal</option>
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Grid Spacing (mm)
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    value={config.schematic_settings.grid_spacing}
                    onChange={(e) => setConfig(prev => ({
                      ...prev,
                      schematic_settings: {
                        ...prev.schematic_settings,
                        grid_spacing: parseFloat(e.target.value) || 2.54
                      }
                    }))}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-700 mb-1">
                    Components/Row
                  </label>
                  <input
                    type="number"
                    min="1"
                    value={config.schematic_settings.components_per_row}
                    onChange={(e) => setConfig(prev => ({
                      ...prev,
                      schematic_settings: {
                        ...prev.schematic_settings,
                        components_per_row: parseInt(e.target.value) || 8
                      }
                    }))}
                    className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Title
                </label>
                <input
                  type="text"
                  value={config.schematic_settings.title}
                  onChange={(e) => setConfig(prev => ({
                    ...prev,
                    schematic_settings: {
                      ...prev.schematic_settings,
                      title: e.target.value
                    }
                  }))}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                  placeholder="Generated Schematic"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Company
                </label>
                <input
                  type="text"
                  value={config.schematic_settings.company}
                  onChange={(e) => setConfig(prev => ({
                    ...prev,
                    schematic_settings: {
                      ...prev.schematic_settings,
                      company: e.target.value
                    }
                  }))}
                  className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
                  placeholder="Your Company Name"
                />
              </div>
            </div>

            <div className="space-y-4">
              <h4 className="font-medium text-gray-900">Property Inclusion</h4>
              
              {[
                { key: 'include_datasheet', label: 'Include Datasheet URLs' },
                { key: 'include_manufacturer', label: 'Include Manufacturer Info' },
                { key: 'include_part_number', label: 'Include Part Numbers' },
                { key: 'include_description', label: 'Include Descriptions' }
              ].map(({ key, label }) => (
                <label key={key} className="flex items-center gap-3">
                  <input
                    type="checkbox"
                    checked={config.schematic_settings[key as keyof typeof config.schematic_settings] as boolean}
                    onChange={(e) => setConfig(prev => ({
                      ...prev,
                      schematic_settings: {
                        ...prev.schematic_settings,
                        [key]: e.target.checked
                      }
                    }))}
                    className="w-4 h-4 text-blue-600 border-gray-300 rounded focus:ring-blue-500"
                  />
                  <span className="text-sm text-gray-700">{label}</span>
                </label>
              ))}
            </div>
          </div>
        )}

        {/* Two-Stage Workflow Configuration */}
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-3">
              <Zap className="w-5 h-5 text-indigo-600" />
              <h3 className="text-lg font-semibold text-gray-900">Two-Stage Schematic Generation</h3>
            </div>
            <button
              onClick={() => setShowTwoStageOptions(!showTwoStageOptions)}
              className="text-sm text-indigo-600 hover:text-indigo-800 underline"
            >
              {showTwoStageOptions ? 'Hide Options' : 'Show Options'}
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-4">
            <div className={`p-4 rounded-lg border-2 transition-all cursor-pointer ${
              twoStageMode === 'disabled'
                ? 'border-gray-300 bg-gray-50'
                : 'border-gray-200 bg-gray-50 hover:border-gray-300'
            }`}
              onClick={() => handleTwoStageModeChange('disabled')}
            >
              <div className="flex items-center gap-2 mb-2">
                <Play className="w-5 h-5 text-gray-600" />
                <h4 className="font-medium text-gray-900">Traditional Mode</h4>
                {twoStageMode === 'disabled' && <Check className="w-4 h-4 text-gray-600 ml-auto" />}
              </div>
              <p className="text-sm text-gray-600">
                Standard single-stage generation with all connections included.
              </p>
            </div>

            <div className={`p-4 rounded-lg border-2 transition-all cursor-pointer ${
              twoStageMode === 'base_only'
                ? 'border-indigo-300 bg-indigo-50'
                : 'border-gray-200 bg-gray-50 hover:border-indigo-200'
            }`}
              onClick={() => handleTwoStageModeChange('base_only')}
            >
              <div className="flex items-center gap-2 mb-2">
                <Package className="w-5 h-5 text-indigo-600" />
                <h4 className="font-medium text-gray-900">Base Only</h4>
                {twoStageMode === 'base_only' && <Check className="w-4 h-4 text-indigo-600 ml-auto" />}
              </div>
              <p className="text-sm text-gray-600">
                Generate clean component layout first, add connections separately.
              </p>
            </div>

            <div className={`p-4 rounded-lg border-2 transition-all cursor-pointer ${
              twoStageMode === 'full_workflow'
                ? 'border-purple-300 bg-purple-50'
                : 'border-gray-200 bg-gray-50 hover:border-purple-200'
            }`}
              onClick={() => handleTwoStageModeChange('full_workflow')}
            >
              <div className="flex items-center gap-2 mb-2">
                <Brain className="w-5 h-5 text-purple-600" />
                <h4 className="font-medium text-gray-900">Full Workflow</h4>
                {twoStageMode === 'full_workflow' && <Check className="w-4 h-4 text-purple-600 ml-auto" />}
              </div>
              <p className="text-sm text-gray-600">
                Complete two-stage process with intelligent connection enhancement.
              </p>
            </div>
          </div>

          {/* Two-Stage Status Display */}
          {(twoStageStatus.baseGenerated || twoStageStatus.enhanced) && (
            <div className="mb-4 p-4 bg-indigo-50 border border-indigo-200 rounded-lg">
              <h4 className="font-medium text-indigo-900 mb-2">Generation Status</h4>
              <div className="space-y-2">
                <div className={`flex items-center gap-2 text-sm ${
                  twoStageStatus.baseGenerated ? 'text-green-700' : 'text-gray-500'
                }`}>
                  {twoStageStatus.baseGenerated ? (
                    <Check className="w-4 h-4 text-green-600" />
                  ) : (
                    <div className="w-4 h-4 rounded-full border-2 border-gray-300" />
                  )}
                  Base schematic generated
                </div>
                <div className={`flex items-center gap-2 text-sm ${
                  twoStageStatus.enhanced ? 'text-green-700' : 'text-gray-500'
                }`}>
                  {twoStageStatus.enhanced ? (
                    <Check className="w-4 h-4 text-green-600" />
                  ) : (
                    <div className="w-4 h-4 rounded-full border-2 border-gray-300" />
                  )}
                  Connection enhancement applied
                </div>
                {twoStageStatus.workflowUsed && (
                  <div className="text-xs text-indigo-600 mt-2">
                    Workflow: {twoStageStatus.workflowUsed.replace('_', ' ').toUpperCase()}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Two-Stage Progress */}
          {enhancementProgress && (
            <div className="mb-4 p-4 bg-blue-50 border border-blue-200 rounded-lg">
              <div className="flex items-center justify-between mb-2">
                <span className="text-sm font-medium text-blue-900">
                  {enhancementProgress.stage.charAt(0).toUpperCase() + enhancementProgress.stage.slice(1)} Stage
                </span>
                <span className="text-sm text-blue-700">
                  {enhancementProgress.progress}%
                </span>
              </div>
              <div className="w-full bg-blue-200 rounded-full h-2">
                <div
                  className="bg-blue-600 h-2 rounded-full transition-all duration-300"
                  style={{ width: `${enhancementProgress.progress}%` }}
                />
              </div>
              <p className="text-sm text-blue-700 mt-2">
                {enhancementProgress.message}
              </p>
            </div>
          )}

          {/* Two-Stage Options */}
          {showTwoStageOptions && twoStageMode !== 'disabled' && (
            <div className="border-t pt-4">
              <h4 className="font-medium text-gray-900 mb-3">Enhancement Options</h4>
              <div className="space-y-3">
                <label className="flex items-center gap-3">
                  <input
                    type="checkbox"
                    checked={true} // Default to validation enabled
                    onChange={(e) => setConfig(prev => ({
                      ...prev,
                      schematic_settings: {
                        ...prev.schematic_settings
                      }
                    }))}
                    className="w-4 h-4 text-indigo-600 border-gray-300 rounded focus:ring-indigo-500"
                  />
                  <span className="text-sm text-gray-700">Enable validation after enhancement</span>
                </label>
                <div className="text-xs text-gray-500 ml-7">
                  Validates electrical connections and detects potential issues
                </div>
              </div>
            </div>
          )}

          {/* Action Buttons for Two-Stage */}
          {twoStageMode !== 'disabled' && (
            <div className="mt-4 flex gap-2">
              <button
                onClick={startTwoStageProcessing}
                disabled={!file || isProcessing}
                className="flex items-center gap-2 px-4 py-2 bg-indigo-600 text-white rounded-lg hover:bg-indigo-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition-colors"
              >
                {isProcessing ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Zap className="w-4 h-4" />}
                Start Two-Stage Generation
              </button>
              
              {twoStageStatus.baseGenerated && !twoStageStatus.enhanced && twoStageMode === 'full_workflow' && (
                <button
                  onClick={() => enhanceSchematic(baseSchematic, wizardConnections)}
                  disabled={isProcessing || !wizardConnections.length}
                  className="flex items-center gap-2 px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition-colors"
                >
                  <Brain className="w-4 h-4" />
                  Enhance with Connections ({wizardConnections.length})
                </button>
              )}
            </div>
          )}
        </div>

        {/* Traditional Processing Button - Only shown when two-stage mode is disabled */}
        {twoStageMode === 'disabled' && (
          <div className="mt-6 flex justify-center">
            <button
              onClick={() => startConversion()}
              disabled={!file || isProcessing}
              className="flex items-center gap-2 px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition-colors"
            >
              {isProcessing ? <RefreshCw className="w-5 h-5 animate-spin" /> : <Play className="w-5 h-5" />}
              {isProcessing ? 'Processing...' : (processingMode === 'wizard' ? 'Generate Base Schematic' : 'Start Traditional Generation')}
            </button>
          </div>
        )}

        {/* Start Wizard Button - appears after S-Expression Generation in wizard mode */}
        {showStartWizardButton && processingMode === 'wizard' && (
          <div className="mt-4 p-4 bg-purple-50 border border-purple-200 rounded-lg">
            <div className="text-center">
              <div className="mb-3">
                <h4 className="font-medium text-purple-900">Connection Wizard Ready</h4>
                <p className="text-sm text-purple-700 mt-1">
                  {parsedComponents.length} components parsed and ready for AI-assisted connection definition
                </p>
              </div>
              <button
                onClick={handleStartWizardClick}
                disabled={!parsedComponents.length}
                className="flex items-center gap-2 px-6 py-3 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:bg-gray-300 disabled:cursor-not-allowed transition-colors mx-auto"
              >
                <Wand2 className="w-5 h-5" />
                Start Wizard
              </button>
            </div>
          </div>
        )}

        {/* Processing Status */}
        {processingStatus && (
          <div className="mt-4 p-4 bg-blue-50 border border-blue-200 rounded-lg">
            <div className="flex items-center gap-3 mb-2">
              <RefreshCw className="w-5 h-5 text-blue-600 animate-spin" />
              <div>
                <p className="font-medium text-blue-900">
                  {processingStatus.phase}
                </p>
                <p className="text-sm text-blue-700">{processingStatus.message}</p>
              </div>
            </div>
            
            <div className="w-full bg-blue-200 rounded-full h-2">
              <div
                className="h-2 bg-blue-600 rounded-full transition-all duration-300"
                style={{ width: `${processingStatus.progress * 100}%` }}
              />
            </div>
          </div>
        )}
      </div>

      {/* Current Job Status removed - using direct file response */}

      {/* Validation Errors */}
      {validationErrors.length > 0 && (
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">S-Expression Validation Issues</h3>
          
          <div className="space-y-3">
            {validationErrors.map((error, index) => (
              <div key={index} className={`border rounded-lg p-3 ${getValidationColorClass(error.severity)}`}>
                <div className="flex items-start gap-3">
                  {getValidationIcon(error.severity)}
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="text-sm font-medium uppercase">
                        {error.severity}
                      </span>
                      {error.row_number && (
                        <span className="text-xs bg-gray-200 px-2 py-1 rounded">
                          Row {error.row_number}
                        </span>
                      )}
                      {error.field_name && (
                        <span className="text-xs bg-gray-200 px-2 py-1 rounded">
                          Field: {error.field_name}
                        </span>
                      )}
                    </div>
                    
                    <p className="text-sm mb-1">{error.error_message}</p>
                    
                    {error.invalid_value && (
                      <p className="text-xs opacity-75">
                        Invalid value: <code className="bg-gray-200 px-1 rounded">{error.invalid_value}</code>
                      </p>
                    )}
                    
                    {error.suggested_fix && (
                      <p className="text-xs mt-2 p-2 bg-gray-100 rounded">
                        💡 Suggestion: {error.suggested_fix}
                      </p>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
          
          <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-lg">
            <p className="text-sm text-blue-800">
              <strong>Note:</strong> These validation issues were detected during S-expression generation. 
              Some issues may not prevent the file from working in KiCad, but fixing them will improve compatibility.
            </p>
          </div>
        </div>
      )}

      {/* Jobs History removed - using direct file response */}

      {/* Enhanced Error Display */}
      {actionableError && (
        <ActionableErrorDisplay
          error={actionableError}
          onClose={() => {
            setActionableError(null);
            setError(null);
          }}
          onRecoveryAction={async (action) => {
            switch (action) {
              case 'repair_data':
                if (file) {
                  // Trigger data repair and retry
                  await handleError('Data repair requested', { action: 'repair_data' });
                }
                break;
              case 'manual_mode':
                // Switch to manual mode
                console.log('Switching to manual mode');
                break;
              case 'skip_validation':
                // Skip validation and proceed
                console.log('Skipping validation');
                break;
              case 'refresh':
                window.location.reload();
                break;
              case 'retry':
                if (file) {
                  startConversion();
                }
                break;
              case 'progressive_init':
                // Enable progressive initialization mode
                if (parsedComponents.length > 0) {
                  setWizardActive(true);
                  setShowProgressiveInit(true);
                }
                break;
              case 'partial_init':
                // Use partial initialization
                if (parsedComponents.length > 0) {
                  startWizardMode();
                }
                break;
              case 'emergency_mode':
                // Generate schematic with minimal data
                if (file) {
                  const minimalConfig = {
                    ...config,
                    use_llm: false,
                    generate_power_rails: false
                  };
                  setConfig(minimalConfig);
                  startConversion();
                }
                break;
              default:
                console.warn(`Unknown recovery action: ${action}`);
            }
          }}
          className="mb-6"
        />
      )}

      {/* Fallback Simple Error Display */}
      {error && !actionableError && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-6">
          <div className="flex items-center gap-2 text-red-800">
            <AlertCircle className="w-5 h-5" />
            <span className="font-medium">Processing Error</span>
          </div>
          <p className="mt-1 text-sm text-red-700">{error}</p>
          <div className="mt-3 flex gap-2">
            <button
              onClick={() => setError(null)}
              className="text-sm bg-red-100 hover:bg-red-200 text-red-800 px-3 py-1 rounded transition-colors"
            >
              Dismiss
            </button>
            {file && (
              <button
                onClick={() => startConversion()}
                className="text-sm bg-blue-600 hover:bg-blue-700 text-white px-3 py-1 rounded transition-colors"
              >
                Try Again
              </button>
            )}
          </div>
        </div>
      )}

      {/* Component Mapping Interface Modal */}
      {showMappingInterface && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl w-full max-w-6xl m-4 h-5/6 flex flex-col">
            <div className="flex items-center justify-between p-4 border-b">
              <h3 className="text-lg font-semibold">Component Mapping Interface</h3>
              <button
                onClick={() => setShowMappingInterface(false)}
                className="text-gray-400 hover:text-gray-600"
              >
                ✕
              </button>
            </div>
            <div className="flex-1 overflow-hidden">
              <ComponentBrowser
                onSymbolSelect={(symbol: any) => {
                  if (selectedBomComponent) {
                    const libraryEntry: ComponentLibraryEntry = {
                      id: symbol.id || '',
                      name: symbol.name || '',
                      category: symbol.category || '',
                      symbol_reference: symbol.name || '',
                      footprint_reference: '',
                      description: symbol.description || '',
                      keywords: [],
                      parameters: {},
                      aliases: []
                    };
                    updateComponentMapping(selectedBomComponent, libraryEntry, null);
                  }
                }}
                onFootprintSelect={(footprint: any) => {
                  if (selectedBomComponent) {
                    const libraryEntry: ComponentLibraryEntry = {
                      id: footprint.id || '',
                      name: footprint.name || '',
                      category: footprint.category || '',
                      symbol_reference: '',
                      footprint_reference: footprint.name || '',
                      description: footprint.description || '',
                      keywords: [],
                      parameters: {},
                      aliases: []
                    };
                    updateComponentMapping(selectedBomComponent, null, libraryEntry);
                  }
                }}
                onComponentAssign={(symbol: any, footprint: any) => {
                  if (selectedBomComponent) {
                    const symbolEntry: ComponentLibraryEntry = {
                      id: symbol.id || '',
                      name: symbol.name || '',
                      category: symbol.category || '',
                      symbol_reference: symbol.name || '',
                      footprint_reference: '',
                      description: symbol.description || '',
                      keywords: [],
                      parameters: {},
                      aliases: []
                    };
                    const footprintEntry: ComponentLibraryEntry = {
                      id: footprint.id || '',
                      name: footprint.name || '',
                      category: footprint.category || '',
                      symbol_reference: '',
                      footprint_reference: footprint.name || '',
                      description: footprint.description || '',
                      keywords: [],
                      parameters: {},
                      aliases: []
                    };
                    updateComponentMapping(selectedBomComponent, symbolEntry, footprintEntry);
                  }
                }}
                className="h-full"
              />
            </div>
            <div className="p-4 border-t">
              <button
                onClick={() => setShowMappingInterface(false)}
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

export default BOMProcessor;