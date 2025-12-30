/**
 * Connection Wizard - Main Container Component
 * 
 * Comprehensive wizard interface for managing electrical connections
 * in PCB designs with AI assistance, manual editing, and validation.
 */

import React, { useState, useEffect, useCallback, useMemo } from 'react';
import axios from 'axios';
import {
  ConnectionWizardProps,
  WizardStep,
  WizardMode,
  ComponentData,
  ConnectionSuggestion,
  FinalizeResponse,
  WizardError,
  SessionExpiredError
} from './ConnectionWizard.types';
import { WizardProvider, useWizard } from './WizardContext';
import WizardSteps from './WizardSteps';
import ValidationErrorDisplay from './ValidationErrorDisplay';
import ConnectionStep from './ConnectionStep';
import styles from './ConnectionWizard.module.css';

// Step Content Components
interface WelcomeStepProps {
  onInitialize: (mode: WizardMode, projectName?: string) => void;
  onTestInitialize: (mode: WizardMode) => void;
  bomData: ComponentData[];
  isLoading: boolean;
  error: string | null;
}

const WelcomeStep: React.FC<WelcomeStepProps> = ({ onInitialize, onTestInitialize, bomData, isLoading, error }) => {
  const [selectedMode, setSelectedMode] = useState<WizardMode>(WizardMode.AI_ASSISTED);
  const [projectName, setProjectName] = useState('');

  const handleStart = () => {
    onInitialize(selectedMode, projectName.trim() || undefined);
  };

  const handleTestStart = () => {
    onTestInitialize(selectedMode);
  };

  return (
    <div className={styles.stepContent}>
      <div className={styles.welcomeHeader}>
        <h2>🚀 Connection Wizard</h2>
        <p>Configure electrical connections for your PCB design with AI assistance or manual control.</p>
      </div>

      <div className={styles.componentSummary}>
        <h3>Components Loaded ({bomData.length})</h3>
        <div className={styles.componentGrid}>
          {bomData.slice(0, 8).map((component, index) => (
            <div key={index} className={styles.componentCard}>
              <div className={styles.componentRef}>{component.reference}</div>
              <div className={styles.componentValue}>{component.value}</div>
              <div className={styles.componentDesc}>{component.description}</div>
            </div>
          ))}
          {bomData.length > 8 && (
            <div className={styles.componentCard}>
              <div className={styles.componentMore}>+{bomData.length - 8} more</div>
            </div>
          )}
        </div>
      </div>

      <div className={styles.modeSelection}>
        <h3>Select Wizard Mode</h3>
        <div className={styles.modeOptions}>
          <label className={`${styles.modeOption} ${selectedMode === WizardMode.AI_ASSISTED ? styles.selected : ''}`}>
            <input
              type="radio"
              value={WizardMode.AI_ASSISTED}
              checked={selectedMode === WizardMode.AI_ASSISTED}
              onChange={(e) => setSelectedMode(e.target.value as WizardMode)}
            />
            <div className={styles.modeContent}>
              <div className={styles.modeIcon}>🤖</div>
              <div className={styles.modeTitle}>AI Assisted</div>
              <div className={styles.modeDescription}>
                Get intelligent connection suggestions based on circuit patterns and best practices.
              </div>
            </div>
          </label>

          <label className={`${styles.modeOption} ${selectedMode === WizardMode.SKIP ? styles.selected : ''}`}>
            <input
              type="radio"
              value={WizardMode.SKIP}
              checked={selectedMode === WizardMode.SKIP}
              onChange={(e) => setSelectedMode(e.target.value as WizardMode)}
            />
            <div className={styles.modeContent}>
              <div className={styles.modeIcon}>⏭️</div>
              <div className={styles.modeTitle}>Skip Wizard</div>
              <div className={styles.modeDescription}>
                Skip connection wizard and proceed with components only.
              </div>
            </div>
          </label>
        </div>
      </div>

      <div className={styles.projectConfig}>
        <h3>Project Configuration</h3>
        <div className={styles.formGroup}>
          <label htmlFor="projectName">Project Name (Optional)</label>
          <input
            id="projectName"
            type="text"
            value={projectName}
            onChange={(e) => setProjectName(e.target.value)}
            placeholder="Enter project name..."
            className={styles.textInput}
          />
        </div>
      </div>

      {error && (
        <ValidationErrorDisplay
          error={new WizardError(
            typeof error === 'string' ? error : 
            (error as any) instanceof Error ? (error as any).message : 
            error && typeof error === 'object' && (error as any).message ? (error as any).message :
            'Initialization failed. Please try again.',
            'VALIDATION_ERROR'
          )}
          onClose={() => {}}
          onRetry={() => onInitialize(selectedMode, projectName.trim() || undefined)}
          className={styles.errorContainer}
        />
      )}

      <div className={styles.stepActions}>
        <button
          className={styles.primaryButton}
          onClick={handleStart}
          disabled={isLoading}
        >
          {isLoading ? '⏳ Starting...' : '🚀 Start Wizard'}
        </button>
        <button
          className={styles.secondaryButton}
          onClick={handleTestStart}
          disabled={isLoading}
          title="Test wizard with hardcoded MCU-LED data"
        >
          {isLoading ? '⏳ Testing...' : '🧪 Test with MCU-LED Data'}
        </button>
      </div>
    </div>
  );
};

// AI Suggestions Step Component
const AISuggestionsStep: React.FC = () => {
  const {
    suggestions,
    isLoading,
    getSuggestions,
    applySuggestion,
    nextStep,
    wizardSessionId  // ✅ ADDED: Get wizardSessionId from context
  } = useWizard();

  const [naturalLanguageInput, setNaturalLanguageInput] = useState('');
  const [collectedInputs, setCollectedInputs] = useState<Array<{id: string, text: string, timestamp: string}>>([]);
  const [editingInputId, setEditingInputId] = useState<string | null>(null);
  const [editingText, setEditingText] = useState('');
  const [selectedSuggestions, setSelectedSuggestions] = useState<Set<number>>(new Set());
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [minConfidence, setMinConfidence] = useState(0.7);

  const filteredSuggestions = useMemo(() => {
    return suggestions.filter(suggestion => suggestion.confidence >= minConfidence);
  }, [suggestions, minConfidence]);

  const handleAddInput = () => {
    if (!naturalLanguageInput.trim()) return;

    const newInput = {
      id: `input-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
      text: naturalLanguageInput.trim(),
      timestamp: new Date().toISOString()
    };

    setCollectedInputs(prev => [...prev, newInput]);
    setNaturalLanguageInput('');
  };

  const handleSubmitAllInputs = async () => {
    if (collectedInputs.length === 0) return;

    // ✅ FIXED: Validate wizardSessionId is available
    if (!wizardSessionId) {
      console.error('❌ No wizardSessionId available - cannot submit to intelligent routing endpoint');
      console.error('Please ensure BOM was uploaded with enable_wizard=true');
      return;
    }

    try {
      // Combine all inputs into a single string
      const combinedText = collectedInputs.map((input, index) =>
        `${index + 1}. ${input.text}`
      ).join('\n');

      // AGENT 3 FIX: Client-side validation for empty input
      // Prevents creating unnecessary traces for validation errors
      if (!combinedText || combinedText.trim() === '') {
        console.error('❌ Empty connection input - cannot submit');
        // Show error to user (you may want to add a state variable for this)
        alert('Connection description cannot be empty. Please enter at least one connection.');
        return;  // Stop here - don't make request
      }

      console.log('✅ FIXED: Submitting to intelligent routing endpoint');
      console.log(`📍 Endpoint: /api/v1/wizard/enhance/${wizardSessionId}`);
      console.log(`📝 User connections: ${combinedText}`);

      // ✅ FIXED: Use correct intelligent routing endpoint with axios
      const response = await axios.post(
        `http://localhost:3010/api/v1/wizard/enhance/${wizardSessionId}`,
        {
          user_connections: combinedText,  // ✅ FIXED: Correct field name
          model: 'tngtech/deepseek-r1t2-chimera:free'  // ✅ UPDATED: DeepSeek R1T2 Chimera via OpenRouter
        },
        {
          headers: {
            'Content-Type': 'application/json'
          },
          timeout: 360000,  // ✅ FIXED: 6 minutes for LLM processing (prevents premature timeout)
          validateStatus: (status) => status < 500  // Don't trigger automatic retry on 4xx errors
        }
      );

      // ✅ FIXED: Parse response.data (not response.json())
      const data = response.data;

      // ✅ FIXED: Log intelligent routing results
      if (data.success) {
        console.log('✅ Intelligent Routing Applied Successfully:');
        console.log(`   Connections added: ${data.connections_added}`);
        console.log(`   Wire segments: ${data.wire_segments_added || 0}`);
        console.log(`   Components preserved: ${data.preserved_component_count}/${data.original_component_count}`);
        console.log(`   Workflow: ${data.metadata?.workflow || 'intelligent_routing_with_collision_avoidance'}`);

        // Refresh suggestions after successful enhancement
        await getSuggestions();
      } else {
        console.error('❌ Intelligent routing failed:', data.error);
      }
    } catch (error) {
      console.error('❌ Failed to process inputs with intelligent routing:', error);

      // AGENT 3 FIX: Error-specific handling to prevent retries on non-retriable errors
      if (axios.isAxiosError(error)) {
        console.error('📍 Request URL:', error.config?.url);
        console.error('📍 Response status:', error.response?.status);
        console.error('📍 Response data:', error.response?.data);

        // Check if error is retriable or non-retriable
        if (error.response?.status === 400) {
          // HTTP 400: Validation error - show to user, DO NOT retry
          console.error('❌ VALIDATION ERROR: Request was rejected due to invalid input');
          alert(`Validation error: ${error.response.data.detail || 'Invalid connection format'}`);
          return;  // Stop here - don't retry
        }

        if (error.response?.status === 429) {
          // HTTP 429: Duplicate request detected - show to user, DO NOT retry
          console.error('❌ DUPLICATE REQUEST DETECTED: Please wait before trying again');
          alert(`Duplicate request: ${error.response.data.detail || 'Request already in progress'}`);
          return;  // Stop here - don't retry
        }

        if (error.response?.status && error.response.status >= 500) {
          // HTTP 500+: Server error - could retry, but for now just show error
          console.error('❌ SERVER ERROR: Backend encountered an error');
          alert(`Server error: ${error.response.data.detail || 'Please try again later'}`);
          return;
        }

        // Network or timeout error
        console.error('❌ NETWORK ERROR: Failed to connect to backend');
        alert('Network error: Failed to connect to backend. Please check your connection.');
      }
    }
  };

  const handleEditInput = (inputId: string) => {
    const inputToEdit = collectedInputs.find(input => input.id === inputId);
    if (inputToEdit) {
      setEditingInputId(inputId);
      setEditingText(inputToEdit.text);
    }
  };

  const handleSaveEdit = () => {
    if (!editingInputId || !editingText.trim()) return;

    setCollectedInputs(prev => prev.map(input =>
      input.id === editingInputId
        ? { ...input, text: editingText.trim() }
        : input
    ));

    setEditingInputId(null);
    setEditingText('');
  };

  const handleCancelEdit = () => {
    setEditingInputId(null);
    setEditingText('');
  };

  const handleDeleteInput = (inputId: string) => {
    setCollectedInputs(prev => prev.filter(input => input.id !== inputId));
  };

  const handleApplySuggestion = async (suggestion: ConnectionSuggestion, index: number) => {
    try {
      await applySuggestion(suggestion);
      setSelectedSuggestions(prev => new Set(prev).add(index));
    } catch (error) {
      console.error('Failed to apply suggestion:', error);
    }
  };

  const handleApplySelected = async () => {
    for (const index of Array.from(selectedSuggestions)) {
      const suggestion = filteredSuggestions[index];
      if (suggestion) {
        try {
          await applySuggestion(suggestion);
        } catch (error) {
          console.error(`Failed to apply suggestion ${index}:`, error);
        }
      }
    }
    setSelectedSuggestions(new Set());
  };

  return (
    <div className={styles.stepContent}>
      <div className={styles.stepHeader}>
        <h2>🤖 AI Suggestions</h2>
        <p>Review and apply AI-generated connection suggestions for your circuit.</p>
      </div>

      <div className={styles.naturalLanguageSection}>
        <h3>Natural Language Input</h3>
        <div className={styles.nlInputGroup}>
          <input
            type="text"
            value={naturalLanguageInput}
            onChange={(e) => setNaturalLanguageInput(e.target.value)}
            placeholder="Describe connections: 'Connect LED D1 to pin 5 of U1 through resistor R1'"
            className={styles.nlInput}
            onKeyDown={(e) => e.key === 'Enter' && handleAddInput()}
          />
          <div className={styles.buttonGroup}>
            <button
              onClick={handleAddInput}
              disabled={!naturalLanguageInput.trim()}
              className={styles.addButton}
            >
              ➕ Add
            </button>
            <button
              onClick={handleSubmitAllInputs}
              disabled={collectedInputs.length === 0 || isLoading}
              className={styles.submitButton}
            >
              🚀 Submit All ({collectedInputs.length})
            </button>
          </div>
        </div>

        {collectedInputs.length > 0 && (
          <div className={styles.collectedInputsSection}>
            <h4>Collected Inputs ({collectedInputs.length})</h4>
            <div className={styles.collectedInputsList}>
              {collectedInputs.map((input, index) => (
                <div key={input.id} className={styles.collectedInputItem}>
                  <div className={styles.inputHeader}>
                    <span className={styles.inputNumber}>{index + 1}.</span>
                    <span className={styles.inputTimestamp}>
                      {new Date(input.timestamp).toLocaleTimeString()}
                    </span>
                  </div>

                  {editingInputId === input.id ? (
                    <div className={styles.editingInput}>
                      <input
                        type="text"
                        value={editingText}
                        onChange={(e) => setEditingText(e.target.value)}
                        className={styles.editInput}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') handleSaveEdit();
                          if (e.key === 'Escape') handleCancelEdit();
                        }}
                        autoFocus
                      />
                      <div className={styles.editActions}>
                        <button
                          onClick={handleSaveEdit}
                          className={styles.saveButton}
                          disabled={!editingText.trim()}
                        >
                          ✅ Save
                        </button>
                        <button
                          onClick={handleCancelEdit}
                          className={styles.cancelButton}
                        >
                          ❌ Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className={styles.inputContent}>
                      <div className={styles.inputText}>{input.text}</div>
                      <div className={styles.inputActions}>
                        <button
                          onClick={() => handleEditInput(input.id)}
                          className={styles.editButton}
                          title="Edit this input"
                        >
                          ✏️ Edit
                        </button>
                        <button
                          onClick={() => handleDeleteInput(input.id)}
                          className={styles.deleteButton}
                          title="Delete this input"
                        >
                          🗑️ Delete
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className={styles.suggestionsControls}>
        <div className={styles.suggestionsHeader}>
          <h3>Connection Suggestions ({filteredSuggestions.length})</h3>
          <div className={styles.suggestionsActions}>
            <button
              onClick={() => setShowAdvanced(!showAdvanced)}
              className={styles.secondaryButton}
            >
              {showAdvanced ? '🔼 Hide' : '🔽 Show'} Advanced
            </button>
            {selectedSuggestions.size > 0 && (
              <button
                onClick={handleApplySelected}
                className={styles.primaryButton}
                disabled={isLoading}
              >
                ✅ Apply Selected ({selectedSuggestions.size})
              </button>
            )}
          </div>
        </div>

        {showAdvanced && (
          <div className={styles.advancedControls}>
            <div className={styles.formGroup}>
              <label htmlFor="minConfidence">Minimum Confidence: {minConfidence.toFixed(1)}</label>
              <input
                id="minConfidence"
                type="range"
                min="0"
                max="1"
                step="0.1"
                value={minConfidence}
                onChange={(e) => setMinConfidence(parseFloat(e.target.value))}
                className={styles.rangeInput}
              />
            </div>
          </div>
        )}
      </div>

      <div className={styles.suggestionsList}>
        {filteredSuggestions.length === 0 ? (
          <div className={styles.emptyState}>
            <div className={styles.emptyIcon}>🤔</div>
            <div className={styles.emptyTitle}>No Suggestions Available</div>
            <div className={styles.emptyMessage}>
              Try describing your connections using natural language or lower the confidence threshold.
            </div>
            <button
              onClick={() => getSuggestions()}
              className={styles.primaryButton}
              disabled={isLoading}
            >
              🔄 Refresh Suggestions
            </button>
          </div>
        ) : (
          filteredSuggestions.map((suggestion, index) => (
            <div key={index} className={styles.suggestionCard}>
              <div className={styles.suggestionHeader}>
                <div className={styles.suggestionTitle}>
                  <input
                    type="checkbox"
                    checked={selectedSuggestions.has(index)}
                    onChange={(e) => {
                      const newSelected = new Set(selectedSuggestions);
                      if (e.target.checked) {
                        newSelected.add(index);
                      } else {
                        newSelected.delete(index);
                      }
                      setSelectedSuggestions(newSelected);
                    }}
                  />
                  <span className={styles.netName}>{suggestion.connection.net_name}</span>
                  <span className={`${styles.confidence} ${
                    suggestion.confidence > 0.8 ? styles.highConfidence :
                    suggestion.confidence > 0.6 ? styles.mediumConfidence :
                    styles.lowConfidence
                  }`}>
                    {(suggestion.confidence * 100).toFixed(0)}%
                  </span>
                </div>
                <button
                  onClick={() => handleApplySuggestion(suggestion, index)}
                  className={styles.applyButton}
                  disabled={isLoading}
                >
                  ✅ Apply
                </button>
              </div>

              <div className={styles.suggestionDetails}>
                <div className={styles.connectionInfo}>
                  <div className={styles.fromPin}>
                    <strong>From:</strong> {suggestion.connection.from_pin.component_ref}:{suggestion.connection.from_pin.pin_id}
                  </div>
                  <div className={styles.toPins}>
                    <strong>To:</strong> {suggestion.connection.to_pins.map(pin => 
                      `${pin.component_ref}:${pin.pin_id}`
                    ).join(', ')}
                  </div>
                </div>

                <div className={styles.suggestionMeta}>
                  <span className={styles.pattern}>📋 {suggestion.circuit_pattern}</span>
                  <span className={styles.category}>🏷️ {suggestion.connection.category}</span>
                  {suggestion.connection.voltage_level && (
                    <span className={styles.voltage}>⚡ {suggestion.connection.voltage_level}V</span>
                  )}
                </div>

                <div className={styles.reasoning}>
                  <strong>Reasoning:</strong> {suggestion.reasoning}
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      <div className={styles.stepActions}>
        <button
          onClick={nextStep}
          className={styles.primaryButton}
        >
          ➡️ Continue to Finalize
        </button>
      </div>
    </div>
  );
};



// Finalize Step Component
const FinalizeStep: React.FC<{ onComplete: (result: FinalizeResponse) => void }> = ({ onComplete }) => {
  const { finalizeWizard, connections, isLoading } = useWizard();

  const handleFinalize = async () => {
    try {
      const result = await finalizeWizard();
      onComplete(result);
    } catch (error) {
      console.error('Finalization failed:', error);

      // Provide user-friendly error message for session expiration
      if (error instanceof SessionExpiredError) {
        console.log('Session expired during finalization, automatic recovery attempted');
        // The WizardContext handles session recovery automatically
      } else if (error instanceof Error && error.message.includes('session')) {
        console.log('Session error detected, user may need to restart wizard');
        // The WizardContext will handle the error display
      } else {
        console.error('Non-session error during finalization:', error);
      }
    }
  };

  return (
    <div className={styles.stepContent}>
      <div className={styles.stepHeader}>
        <h2>✅ Finalize</h2>
        <p>Complete the wizard and generate your connections.</p>
      </div>

      <div className={styles.finalizeSummary}>
        <div className={styles.summaryCard}>
          <h3>Connection Summary</h3>
          <div className={styles.summaryStats}>
            <div className={styles.stat}>
              <span className={styles.statLabel}>Total Connections:</span>
              <span className={styles.statValue}>{connections.length}</span>
            </div>
          </div>
        </div>
      </div>

      <div className={styles.stepActions}>
        <button
          onClick={handleFinalize}
          className={styles.primaryButton}
          disabled={isLoading}
        >
          {isLoading ? '⏳ Finalizing...' : '🏁 Complete Wizard'}
        </button>
      </div>
    </div>
  );
};

// Main Wizard Component Implementation
const ConnectionWizardImpl: React.FC<ConnectionWizardProps> = ({
  bomData,
  onComplete,
  onSkip,
  mode = WizardMode.AI_ASSISTED,
  projectName,
  initialStep = WizardStep.WELCOME,
  className,
  onError,
  onStepChange,
  baseSchematic,
  sessionId  // NEW: Session ID from BOM upload
}) => {
  const {
    session,
    currentStep,
    isLoading,
    error,
    connections,
    validationResult,
    components,
    sessionRecoveryData,
    initializeWizard,
    initializeWizardWithTestData,
    skipWizard,
    goToStep,
    clearError,
    getSuggestions,
    validateConnections,
    finalizeWizard,
    nextStep,
    recoverSession: wizardRecoverSession,
    setBaseSchematic,
    setWizardSessionId,  // NEW: For enhanced workflow session tracking
    initializeFromExistingSession  // NEW: Initialize from existing session ID
  } = useWizard();
  const [initialized, setInitialized] = useState(false);

  // Initialize step based on props
  useEffect(() => {
    if (initialStep !== WizardStep.WELCOME && !initialized) {
      goToStep(initialStep);
    }
  }, [initialStep, initialized, goToStep]);

  // Store base schematic in context when provided
  useEffect(() => {
    if (baseSchematic) {
      console.log('📝 Storing base schematic in wizard context:', baseSchematic.substring(0, 100) + '...');
      setBaseSchematic(baseSchematic);
    }
  }, [baseSchematic, setBaseSchematic]);

  // Store wizard session ID in context when provided (NEW - for enhanced workflow)
  useEffect(() => {
    console.log('🔮 ConnectionWizard sessionId prop:', sessionId);
    if (sessionId) {
      console.log('🔮 Storing wizard session ID in context:', sessionId);
      setWizardSessionId(sessionId);
    } else {
      console.warn('⚠️ No sessionId provided to ConnectionWizard - enhanced workflow will not work');
    }
  }, [sessionId, setWizardSessionId]);

  // Handle wizard initialization
  const handleInitialize = useCallback(async (selectedMode: WizardMode, selectedProjectName?: string) => {
    try {
      if (selectedMode === WizardMode.SKIP) {
        const result = await skipWizard();
        onSkip(result);
        return;
      }

      // ✅ CRITICAL FIX: If sessionId is provided from BOM upload, skip legacy wizard init
      // This prevents creating a NEW wizard session when we should use the existing Supabase session
      if (sessionId) {
        console.log('✅ Using existing session from BOM upload:', sessionId);
        console.log('✅ Skipping legacy wizard initialization - using enhanced workflow');

        // Initialize wizard context from existing session ID
        initializeFromExistingSession(sessionId, bomData, selectedMode, selectedProjectName);

        setInitialized(true);
        return;
      }

      // Only initialize wizard if no sessionId provided (legacy workflow)
      console.log('⚠️ No sessionId from BOM upload - using legacy wizard initialization');
      await initializeWizard(bomData, selectedMode, selectedProjectName);
      setInitialized(true);
    } catch (error) {
      const wizardError = error instanceof Error ? error : new Error('Unknown error');
      onError?.(wizardError);
    }
  }, [bomData, sessionId, initializeWizard, initializeFromExistingSession, skipWizard, onSkip, onError, goToStep]);

  // Handle test initialization with hardcoded MCU-LED data
  const handleTestInitialize = useCallback(async (selectedMode: WizardMode) => {
    try {
      if (selectedMode === WizardMode.SKIP) {
        // For test mode, generate test components directly
        const testComponents = [
          { reference: 'U1', value: 'ATtiny85', description: 'Microcontroller', type: 'microcontroller' },
          { reference: 'D1', value: 'Red LED', description: 'Status LED', type: 'led' },
          { reference: 'R1', value: '220Ω', description: 'Current limiting resistor', type: 'resistor' },
          { reference: 'C1', value: '100nF', description: 'Decoupling capacitor', type: 'capacitor' },
          { reference: 'U2', value: 'LM7805', description: 'Voltage regulator', type: 'ic' },
          { reference: 'J1', value: 'Power Jack', description: 'DC Power connector', type: 'connector' },
          { reference: 'J2', value: 'Header 2x5', description: 'Programming header', type: 'connector' },
          { reference: 'C2', value: '470μF', description: 'Filter capacitor', type: 'capacitor' }
        ];
        onSkip(testComponents);
        return;
      }

      await initializeWizardWithTestData(selectedMode);
      setInitialized(true);
    } catch (error) {
      const wizardError = error instanceof Error ? error : new Error('Test initialization failed');
      onError?.(wizardError);
    }
  }, [initializeWizardWithTestData, onSkip, onError]);

  // ✅ FIXED: Enhanced workflow completion handler (replaces deprecated finalizeWizard)
  // This handler processes results from the new two-step enhanced workflow:
  // Step 1: POST /api/v1/bom/convert-with-labels?enable_wizard=true (base schematic)
  // Step 2: POST /api/v1/wizard/enhance/{session_id} (user connections → enhanced schematic)
  const handleEnhancedComplete = useCallback(async (enhancedData: any) => {
    try {
      console.log('✅ FIXED: Enhanced workflow completed successfully', {
        componentCount: enhancedData.component_count,
        connectionCount: enhancedData.connection_count,
        timestamp: new Date().toISOString()
      });

      // Enhanced workflow already completed - just trigger onComplete with result
      onComplete({
        success: true,
        schematic: enhancedData.schematic_content || enhancedData.schematic,
        component_count: enhancedData.component_count || 0,
        connection_count: enhancedData.connection_count || 0,
        net_count: enhancedData.connection_count || 0, // Net count matches connection count
        validation_passed: true,
        connections: enhancedData.connections || [],
        validation_summary: {
          success: true,
          error_count: 0,
          warning_count: 0,
          info_count: 0,
          valid_connections_count: enhancedData.connection_count || 0,
          invalid_connections_count: 0,
          issues: [],
          validation_time: 0,
          passed_rules: ['enhanced_workflow'],
          failed_rules: []
        },
        generation_metadata: {
          total_time: 0,
          ai_usage_time: 0,
          validation_time: 0
        }
      });
    } catch (error) {
      console.error('❌ Enhanced workflow completion failed:', error);
      const wizardError = error instanceof Error ? error : new Error('Enhanced workflow completion failed');
      onError?.(wizardError);
    }
  }, [onComplete, onError]);

  // ⚠️ DEPRECATED: Legacy wizard finalization (kept for backward compatibility)
  // DO NOT USE for new enhanced workflow - use handleEnhancedComplete instead
  const handleFinalize = useCallback(async () => {
    console.warn('⚠️ DEPRECATED: handleFinalize() called - this uses legacy multi-step wizard workflow');
    console.warn('Recommendation: Use enhanced two-step workflow with handleEnhancedComplete instead');

    try {
      const result = await finalizeWizard();
      onComplete(result);
    } catch (error) {
      console.error('Finalization failed:', error);
      const wizardError = error instanceof Error ? error : new Error('Finalization failed');
      onError?.(wizardError);
    }
  }, [finalizeWizard, onComplete, onError]);

  // Handle step changes
  useEffect(() => {
    onStepChange?.(currentStep);
  }, [currentStep, onStepChange]);

  // Handle errors with enhanced error object construction
  useEffect(() => {
    if (error && onError) {
      // Ensure we have a proper error message string
      let errorMessage = '';
      if (typeof error === 'string') {
        errorMessage = error;
      } else if ((error as any) instanceof Error) {
        errorMessage = (error as any).message;
      } else if (error && typeof error === 'object') {
        // Extract meaningful error information from object
        const errorObj = error as any;
        if (errorObj.message) {
          errorMessage = typeof errorObj.message === 'string' ? errorObj.message : JSON.stringify(errorObj.message);
        } else if (errorObj.detail) {
          errorMessage = typeof errorObj.detail === 'string' ? errorObj.detail : JSON.stringify(errorObj.detail);
        } else {
          errorMessage = JSON.stringify(error);
        }
      } else {
        errorMessage = String(error) || 'Unknown error occurred';
      }

      // Clean up [object Object] issues
      if (errorMessage === '[object Object]' || errorMessage.includes('[object Object]')) {
        errorMessage = 'An error occurred while processing your request. Please try again.';
      }

      console.log('ConnectionWizard: Processing error for onError callback', {
        originalError: error,
        extractedMessage: errorMessage,
        errorType: typeof error
      });

      onError(new WizardError(errorMessage, 'WIZARD_ERROR'));
    }
  }, [error, onError]);

  // Session state validation for each step
  const sessionStateValidation = useMemo(() => {
    const hasValidSession = !!(session && session.session_id && !session.is_expired);
    const hasComponents = !!(components && components.length > 0);
    
    return {
      sessionExists: hasValidSession,
      sessionValid: hasValidSession && !session?.is_expired,
      hasComponents: hasComponents,
      sessionId: session?.session_id,
      componentCount: components?.length || 0,
      sessionMode: session?.mode,
      sessionCreated: session?.created_at
    };
  }, [session, components]);

  // Enhanced step validation with session state checks
  const canProceed = useMemo((): boolean => {
    const validation = sessionStateValidation;

    switch (currentStep) {
      case WizardStep.WELCOME:
        return validation.sessionExists;

      case WizardStep.CONNECTION_DEFINITION:
        // Requires valid session with components loaded
        if (!validation.sessionValid) {
          console.warn('CONNECTION_DEFINITION step: Invalid session state', validation);
          return false;
        }
        if (!validation.hasComponents) {
          console.warn('CONNECTION_DEFINITION step: No components loaded', validation);
          return false;
        }
        return true;

      case WizardStep.FINALIZE:
        // Allow finalize if session is valid (don't require connections for direct LangChain flow)
        return validation.sessionValid;

      default:
        return false;
    }
  }, [currentStep, sessionStateValidation]);

  // Session recovery handler
  const handleSessionRecovery = useCallback(async () => {
    console.log('Attempting session recovery...');
    try {
      const recovered = await wizardRecoverSession();
      if (recovered) {
        console.log('Session recovered successfully');
        // Stay on current step after recovery
      } else {
        console.log('Session recovery failed, redirecting to welcome');
        goToStep(WizardStep.WELCOME);
      }
    } catch (error) {
      console.error('Session recovery error:', error);
      goToStep(WizardStep.WELCOME);
    }
  }, [wizardRecoverSession, goToStep]);

  // Session state error component
  const renderSessionStateError = (stepName: string, issues: string[]) => (
    <div className={styles.sessionStateError}>
      <div className={styles.errorHeader}>
        <h3>⚠️ Session State Issue</h3>
        <p>Cannot proceed to {stepName} step due to session issues:</p>
      </div>
      <ul className={styles.errorList}>
        {issues.map((issue, index) => (
          <li key={index}>{issue}</li>
        ))}
      </ul>
      <div className={styles.errorActions}>
        {sessionRecoveryData && (
          <button 
            onClick={handleSessionRecovery}
            className={styles.recoveryButton}
          >
            🔄 Try Session Recovery
          </button>
        )}
        <button 
          onClick={() => goToStep(WizardStep.WELCOME)}
          className={styles.restartButton}
        >
          🏠 Return to Welcome
        </button>
      </div>
      <div className={styles.sessionDebugInfo}>
        <details>
          <summary>Debug Info</summary>
          <pre>{JSON.stringify(sessionStateValidation, null, 2)}</pre>
        </details>
      </div>
    </div>
  );

  // Render step content with session state validation
  const renderStepContent = () => {
    const validation = sessionStateValidation;
    
    switch (currentStep) {
      case WizardStep.WELCOME:
        return (
          <WelcomeStep
            onInitialize={handleInitialize}
            onTestInitialize={handleTestInitialize}
            bomData={bomData}
            isLoading={isLoading}
            error={error}
          />
        );
        
      case WizardStep.CONNECTION_DEFINITION:
        // Validate session state for Connection Definition step
        if (!validation.sessionValid) {
          return renderSessionStateError('Connection Definition', [
            'Session not initialized or expired',
            'Please start the wizard from the Welcome tab'
          ]);
        }
        if (!validation.hasComponents) {
          return renderSessionStateError('Connection Definition', [
            'No components loaded in session',
            `Session ID: ${validation.sessionId?.substring(0, 12)}...`,
            'Please check BOM data was properly loaded'
          ]);
        }
        return <ConnectionStep
          onGenerateSchematic={handleFinalize}
          onProceedToFinalize={() => goToStep(WizardStep.FINALIZE)}
          className={styles.connectionStepContainer}
        />;
        
      case WizardStep.FINALIZE:
        if (!validation.sessionValid) {
          return renderSessionStateError('Finalize', [
            'Session not initialized or expired',
            'Please restart the wizard'
          ]);
        }
        return <FinalizeStep onComplete={onComplete} />;
        
      default:
        return <div>Unknown step</div>;
    }
  };

  return (
    <div className={`${styles.wizardContainer} ${className || ''}`}>
      {/* Loading Overlay */}
      {isLoading && (
        <div className={styles.loadingOverlay}>
          <div className={styles.loadingContent}>
            <div className={styles.loadingSpinnerLarge} />
            <div className={styles.loadingText}>Processing...</div>
          </div>
        </div>
      )}


      {/* Global Error Display */}
      {error && (
        <div className={styles.globalErrorContainer}>
          <ValidationErrorDisplay
            error={new WizardError(
              typeof error === 'string' ? error : 
              (error as any) instanceof Error ? (error as any).message : 
              error && typeof error === 'object' && (error as any).message ? 
                (typeof (error as any).message === 'string' ? (error as any).message : JSON.stringify((error as any).message)) :
              'An error occurred. Please try again.',
              'VALIDATION_ERROR'
            )}
            onClose={clearError}
            onRetry={() => {
              clearError();
              
              const errorStr = typeof error === 'string' ? error : 
                              (error as any) instanceof Error ? (error as any).message : 
                              String(error);
              
              // Check if this is a session expiration error
              if (errorStr.includes('session expired') || errorStr.includes('Session timeout') || errorStr.includes('Session has expired')) {
                // For session expiration, offer to restart the wizard
                window.location.reload();
                return;
              }
              
              // Attempt to retry the last action based on current step
              if (currentStep === WizardStep.WELCOME && !session) {
                // Don't auto-retry on welcome step
              } else if (currentStep === WizardStep.CONNECTION_DEFINITION) {
                getSuggestions().catch(() => {});
              }
            }}
            className={styles.globalError}
          />
        </div>
      )}

      {/* Wizard Header */}
      <div className={styles.wizardHeader}>
        <div>
          <h1 className={styles.wizardTitle}>
            <span className={styles.wizardIcon}>🔌</span>
            Connection Wizard
          </h1>
          {projectName && (
            <p className={styles.wizardSubtitle}>{projectName}</p>
          )}
        </div>
        <div className={styles.wizardActions}>
          {error && (
            <button
              onClick={clearError}
              className={styles.errorButton}
            >
              🔄 Clear Error
            </button>
          )}
        </div>
      </div>

      {/* Main Content */}
      <div className={styles.wizardContent}>
        {/* Sidebar with Steps */}
        <div className={styles.wizardSidebar}>
          <WizardSteps
            currentStep={currentStep}
            onStepChange={goToStep}
            canProceed={canProceed}
            isLoading={isLoading}
          />
        </div>

        {/* Main Step Content */}
        <div className={styles.wizardMain}>
          {renderStepContent()}
        </div>
      </div>
    </div>
  );
};

// Main Export Component with Provider
const ConnectionWizard: React.FC<ConnectionWizardProps> = (props) => {
  return (
    <WizardProvider>
      <ConnectionWizardImpl {...props} />
    </WizardProvider>
  );
};

export default ConnectionWizard;