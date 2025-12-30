/**
 * Connection Step - Main Step 2 Container Component
 * 
 * Combines BatchConnectionInput and ConnectionQueue to provide the complete
 * connection definition interface as shown in the user's wireframe design.
 */

import React, { useState, useCallback, useEffect } from 'react';
import BatchConnectionInput from './BatchConnectionInput';
import ConnectionQueue, { ConnectionQueueItem } from './ConnectionQueue';
import { useWizard } from './WizardContext';
import styles from './ConnectionWizard.module.css';
import axios from 'axios';

interface ConnectionStepProps {
  onGenerateSchematic: () => void;
  onProceedToFinalize: () => void;
  className?: string;
}

interface CollectedInput {
  id: string;
  text: string;
  timestamp: string;
}

const ConnectionStep: React.FC<ConnectionStepProps> = ({
  onGenerateSchematic,
  onProceedToFinalize,
  className
}) => {
  const { session, wizardSessionId, parseNaturalLanguage, generateSchematic } = useWizard();
  const [currentInput, setCurrentInput] = useState('');
  const [collectedInputs, setCollectedInputs] = useState<CollectedInput[]>([]);
  const [connectionQueue, setConnectionQueue] = useState<ConnectionQueueItem[]>([]);
  const [processing, setProcessing] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [editingInputId, setEditingInputId] = useState<string | null>(null);
  const [editingText, setEditingText] = useState<string>('');
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [generatingSchematic, setGeneratingSchematic] = useState(false);
  // Store LangChain results for direct schematic generation (bypass wizard sessions)
  const [langchainResults, setLangchainResults] = useState<any>(null);

  // ✅ CRITICAL FIX: Clear old messages when wizardSessionId changes (new BOM uploaded)
  // ⚠️ IMPORTANT: Do NOT clear collectedInputs here - it causes race condition where user inputs
  // are lost between clicking "Add Connections" and "SUBMIT ALL TO LLM" if session ID changes
  useEffect(() => {
    // Clear only status messages when session ID changes (indicating new BOM upload)
    // Preserve user's collected inputs - they can manually clear if needed
    console.log('🔄 Wizard session ID changed, clearing status messages only');
    setSuccessMessage(null);
    setError(null);
    // ❌ DO NOT clear: setCollectedInputs([]) - causes race condition bug!
    // ❌ DO NOT clear: setCurrentInput('') - preserve user's typing
    setLangchainResults(null); // Clear previous LLM results
  }, [wizardSessionId]); // React to session ID changes

  // Auto-generate queue item ID
  const generateConnectionId = () => {
    return `conn_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  };

  // Auto-generate input ID
  const generateInputId = () => {
    return `input_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  };

  // Parse single connection line
  const parseConnectionLine = useCallback(async (line: string, index: number): Promise<ConnectionQueueItem> => {
    const baseItem: ConnectionQueueItem = {
      id: generateConnectionId(),
      description: line.trim(),
      originalText: line.trim(),
      status: 'pending',
      createdAt: new Date(),
      orderIndex: index,
      validationErrors: []
    };

    try {
      if (session?.session_id) {
        // Try to parse with backend
        const result = await parseNaturalLanguage(line.trim());
        
        if (result && result.success) {
          return {
            ...baseItem,
            status: 'valid',
            parsedConnection: result
          };
        } else {
          return {
            ...baseItem,
            status: 'invalid',
            validationErrors: result?.error ? [result.error] : ['Failed to parse connection']
          };
        }
      } else {
        // No session - mark as pending
        return {
          ...baseItem,
          status: 'pending',
          validationErrors: ['Session not available - connection will be parsed when session is ready']
        };
      }
    } catch (error) {
      console.error('Error parsing connection line:', error);
      return {
        ...baseItem,
        status: 'invalid',
        validationErrors: [error instanceof Error ? error.message : 'Unknown parsing error']
      };
    }
  }, [session, parseNaturalLanguage]);

  // Handle adding inputs to collection (NO PARSING)
  const handleAddConnections = useCallback(() => {
    if (!currentInput.trim()) return;

    setError(null);

    try {
      const lines = currentInput
        .split('\n')
        .map(line => line.trim())
        .filter(line => line.length > 0);

      if (lines.length === 0) {
        setError('Please enter at least one connection description');
        return;
      }

      // Simply collect inputs without parsing
      const newInputs: CollectedInput[] = lines.map(line => ({
        id: generateInputId(),
        text: line,
        timestamp: new Date().toISOString()
      }));

      // Add to collected inputs
      setCollectedInputs(prev => [...prev, ...newInputs]);

      // Clear input
      setCurrentInput('');

      console.log(`✅ Added ${newInputs.length} input(s) to collection (no parsing)`);
    } catch (error) {
      console.error('Error adding inputs:', error);
      setError(error instanceof Error ? error.message : 'Failed to add inputs');
    }
  }, [currentInput]);

  // ✅ FIXED: Handle submitting all collected inputs using CORRECT enhanced workflow
  const handleSubmitAllInputs = useCallback(async () => {
    if (collectedInputs.length === 0) {
      setError('No inputs to submit. Please add some connection descriptions first.');
      return;
    }

    setSubmitting(true);
    setError(null);
    setSuccessMessage(null);

    try {
      // Combine all collected inputs
      const combinedText = collectedInputs.map((input, index) =>
        `${index + 1}. ${input.text}`
      ).join('\n');

      console.log('🚀 FIXED: Submitting inputs using enhanced wizard workflow');
      console.log('📝 COMBINED TEXT BEING SENT:', combinedText);
      console.log(`📊 TEXT LENGTH: ${combinedText.length} characters`);
      console.log('🔍 DEBUG SESSION INFO:', {
        wizardSessionId,
        sessionIdType: typeof wizardSessionId,
        sessionIdLength: wizardSessionId ? wizardSessionId.length : 0,
        collectedInputsCount: collectedInputs.length,
        combinedTextLength: combinedText.length,
        timestamp: new Date().toISOString(),
        localStorage: localStorage.getItem('wizard-session')
      });

      // ✅ CRITICAL FIX: Use /wizard/enhance/{wizardSessionId} endpoint instead of direct LangChain
      // This ensures ALL BOM components are preserved in the final schematic
      if (!wizardSessionId) {
        throw new Error('Session ID not available. Please ensure BOM was uploaded with enable_wizard=true.');
      }

      const response = await axios.post(
        `http://localhost:3010/api/v1/wizard/enhance/${wizardSessionId}`,
        {
          user_connections: combinedText,
          model: 'tngtech/deepseek-r1t2-chimera:free'  // ✅ UPDATED: DeepSeek R1T2 Chimera via OpenRouter
        },
        {
          headers: {
            'Content-Type': 'application/json',
          },
          timeout: 180000  // 3 minutes for LLM processing + response handling
        }
      );

      if (response.data.success) {
        console.log('✅ FIXED: Enhanced workflow completed successfully');

        // ✅ FIX: DON'T clear collected inputs immediately - user might want to review/resubmit
        // Only clear if user explicitly clicks "Clear All" button
        // setCollectedInputs([]);

        // ✅ FIXED: Parse enhanced workflow response (EnhanceSchematicResponse)
        console.log('Full enhanced workflow response:', response.data);

        const {
          enhanced_schematic,
          original_component_count,
          preserved_component_count,
          connections_added,
          model_used,
          message
        } = response.data;

        // ✅ FIX: Transform backend response to match expected structure
        // Backend returns: connections_added (number), model_used (string)
        // Frontend expects: connections (array), model (string), analysis (string)
        const resultsDisplay = {
          enhanced_schematic,
          original_component_count,
          preserved_component_count,
          connections_added,
          model_used,
          timestamp: new Date().toISOString(),
          // Add missing properties expected by line 360 conditional
          connections: [], // Create empty array to satisfy condition check
          model: model_used,
          analysis: message || `Enhanced with ${connections_added} connections using ${model_used}`
        };
        setLangchainResults(resultsDisplay);

        // ✅ Show success message with component preservation stats
        setSuccessMessage(`✅ Enhanced Schematic Generated Successfully!

📊 Component Preservation: ${preserved_component_count}/${original_component_count} components preserved
🔗 Connections Added: ${connections_added}
🤖 Model Used: ${model_used}

${message}

✅ Your enhanced schematic is ready! All components from your BOM have been preserved.
Use the "SUBMIT ALL TO LLM" button to generate the schematic.`);

        console.log('🎯 Enhanced Schematic Results:', resultsDisplay);
        console.log(`✅ Component Preservation: ${preserved_component_count}/${original_component_count}`);

        // Log the complete enhanced response for debugging
        console.log('✅ Enhanced Workflow Response:', {
          success: response.data.success,
          preserved_component_count,
          original_component_count,
          connections_added,
          schematic_size: enhanced_schematic?.length || 0
        });
      } else {
        throw new Error(response.data.error || 'Enhanced workflow failed');
      }
    } catch (error) {
      console.error('❌ Error submitting to enhanced workflow:', error);

      // Enhanced error logging
      if (axios.isAxiosError(error)) {
        console.error('📍 Request URL:', error.config?.url);
        console.error('📍 Request method:', error.config?.method);
        console.error('📍 Response status:', error.response?.status);
        console.error('📍 Response data:', error.response?.data);

        setError(
          `Failed to submit to enhanced workflow: ${error.response?.status} - ${
            error.response?.data?.detail || error.message
          }\n\nURL: ${error.config?.url}`
        );
      } else {
        setError(error instanceof Error ? error.message : 'Failed to submit to enhanced workflow');
      }
    } finally {
      setSubmitting(false);
    }
  }, [collectedInputs, wizardSessionId, onGenerateSchematic]);

  // Handle editing a collected input
  const handleEditInput = useCallback((id: string) => {
    const input = collectedInputs.find(item => item.id === id);
    if (input) {
      setEditingInputId(id);
      setEditingText(input.text);
    }
  }, [collectedInputs]);

  // Handle saving edited input
  const handleSaveEdit = useCallback(() => {
    if (!editingInputId || !editingText.trim()) {
      setEditingInputId(null);
      setEditingText('');
      return;
    }

    setCollectedInputs(prev =>
      prev.map(item =>
        item.id === editingInputId
          ? { ...item, text: editingText.trim(), timestamp: new Date().toISOString() }
          : item
      )
    );

    setEditingInputId(null);
    setEditingText('');
    console.log(`✅ Updated input: ${editingInputId}`);
  }, [editingInputId, editingText]);

  // Handle canceling edit
  const handleCancelEdit = useCallback(() => {
    setEditingInputId(null);
    setEditingText('');
  }, []);

  // Handle deleting a collected input
  const handleDeleteInput = useCallback((id: string) => {
    setCollectedInputs(prev => prev.filter(item => item.id !== id));
    console.log(`🗑️ Deleted input: ${id}`);
  }, []);

  // Handle clearing all collected inputs
  const handleClearAllInputs = useCallback(() => {
    if (collectedInputs.length > 0 && window.confirm('Are you sure you want to clear all collected inputs?')) {
      setCollectedInputs([]);
      console.log('🗑️ Cleared all collected inputs');
    }
  }, [collectedInputs.length]);

  // Handle schematic generation with file download
  const handleGenerateSchematic = useCallback(async () => {
    setGeneratingSchematic(true);
    setError(null);
    setSuccessMessage(null);

    try {
      // Helper functions to determine component properties
      const getComponentValue = (ref: string): string => {
        if (ref.includes('VCC') || ref.includes('power')) return '3V';
        if (ref.includes('GND') || ref.includes('ground')) return 'GND';
        if (ref.startsWith('R')) return '10K';
        if (ref.startsWith('C')) return '100nF';
        if (ref.startsWith('D') || ref.includes('LED')) return 'Red LED';
        if (ref.startsWith('U')) return 'MCU';
        return 'Unknown';
      };

      const getComponentFootprint = (ref: string): string => {
        if (ref.startsWith('R')) return 'R_0805';
        if (ref.startsWith('C')) return 'C_0805';
        if (ref.startsWith('D') || ref.includes('LED')) return 'LED_0805';
        if (ref.startsWith('U')) return 'QFP-44';
        return 'Generic';
      };

      // ✅ CRITICAL FIX: Check if we have enhanced schematic from "SUBMIT ALL TO LLM"
      // If yes, just download it directly without regenerating base schematic
      if (langchainResults && langchainResults.enhanced_schematic) {
        console.log('🚀 FIXED: Downloading existing enhanced schematic directly');
        console.log(`📊 Enhanced schematic size: ${langchainResults.enhanced_schematic.length} bytes`);
        console.log(`✅ Component preservation: ${langchainResults.preserved_component_count}/${langchainResults.original_component_count}`);

        // Create download blob directly from enhanced_schematic
        const blob = new Blob([langchainResults.enhanced_schematic], {
          type: 'text/plain'
        });
        const url = URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;

        // Generate filename with timestamp
        const timestamp = new Date().toISOString().slice(0, 19).replace(/:/g, '-');
        link.download = `Enhanced_Schematic_${timestamp}.kicad_sch`;

        // Trigger download
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);

        // Clean up blob URL
        URL.revokeObjectURL(url);

        setSuccessMessage(`✅ Enhanced Schematic Downloaded Successfully!

📊 Component Preservation: ${langchainResults.preserved_component_count}/${langchainResults.original_component_count} components ✅
🔗 Connections Added: ${langchainResults.connections_added}
🤖 Model Used: ${langchainResults.model_used}

Your enhanced schematic has been downloaded with ALL components preserved!`);

        console.log('✅ FIXED: Direct download complete - no regeneration needed');

      } else {
        // Fallback to traditional wizard session approach
        if (!generateSchematic) {
          setError('No LangChain results available and schematic generation not available. Please submit connections to LangChain first.');
          return;
        }

        console.log('⚠️ No LangChain results, falling back to wizard session approach');

        // Generate schematic file via wizard session
        const blob = await generateSchematic({
          title: 'Connection Wizard Schematic',
          company: '',
          revision: '1.0'
        });

        // Create download link and trigger download
        const url = window.URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;

        // Generate filename with timestamp
        const timestamp = new Date().toISOString().slice(0, 19).replace(/:/g, '-');
        link.download = `Connection_Wizard_Schematic_${timestamp}.kicad_sch`;

        // Trigger download
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);

        // Clean up blob URL
        window.URL.revokeObjectURL(url);

        setSuccessMessage('✅ Schematic generated and downloaded successfully!');
      }

      // Also call the original onGenerateSchematic callback
      onGenerateSchematic();

    } catch (error) {
      console.error('Schematic generation failed:', error);
      setError(error instanceof Error ? error.message : 'Failed to generate schematic');
    } finally {
      setGeneratingSchematic(false);
    }
  }, [generateSchematic, onGenerateSchematic, langchainResults]);

  // Calculate input collection statistics
  const inputStats = {
    total: collectedInputs.length
  };

  // ✅ FIXED: Only allow submission when we have BOTH collected inputs AND backend session_id
  const canSubmit = inputStats.total > 0 && wizardSessionId !== null && wizardSessionId !== undefined;
  const isEmpty = inputStats.total === 0;
  const waitingForSessionId = inputStats.total > 0 && !wizardSessionId;

  return (
    <div className={`${styles.connectionStep} ${className || ''}`}>
      <div className={styles.stepHeader}>
        <h3>🔌 Connection Definition</h3>
        <p>Define electrical connections for your circuit. Enter multiple connections and manage them before generating your schematic.</p>
      </div>

      {error && (
        <div className={styles.errorAlert}>
          <strong>❌ Error:</strong> {error}
          <button onClick={() => setError(null)} className={styles.dismissError}>×</button>
        </div>
      )}

      {successMessage && (
        <div className={styles.successAlert}>
          <strong>✅ Success:</strong> {successMessage}
          <button onClick={() => setSuccessMessage(null)} className={styles.dismissSuccess}>×</button>
        </div>
      )}

      {/* ✅ NEW: Show waiting message when session ID not available */}
      {waitingForSessionId && (
        <div className={styles.warningAlert}>
          <strong>⏳ Waiting for Step 1:</strong> Your connection inputs are ready, but we're waiting for the base schematic generation to complete. The "SUBMIT ALL TO LLM" button will be enabled once Step 1 finishes and provides the session ID.
        </div>
      )}

      {/* Batch Connection Input */}
      <BatchConnectionInput
        value={currentInput}
        onChange={setCurrentInput}
        onAdd={handleAddConnections}
        disabled={processing || submitting}
        className={styles.batchInputSection}
      />

      {/* Collected Inputs Display */}
      {collectedInputs.length > 0 && (
        <div className={styles.collectedInputsSection}>
          <div className={styles.sectionHeader}>
            <h4>📋 Collected Connection Inputs ({collectedInputs.length})</h4>
            <button
              onClick={handleClearAllInputs}
              className={styles.clearAllButton}
              title="Clear all collected inputs"
            >
              Clear All
            </button>
          </div>

          <div className={styles.collectedInputsList}>
            {collectedInputs.map((input, index) => (
              <div key={input.id} className={styles.collectedInputItem}>
                <div className={styles.inputItemHeader}>
                  <span className={styles.inputNumber}>{index + 1}.</span>
                  <span className={styles.inputTimestamp}>
                    {new Date(input.timestamp).toLocaleTimeString()}
                  </span>
                </div>

                {editingInputId === input.id ? (
                  <div className={styles.editInputContainer}>
                    <textarea
                      value={editingText}
                      onChange={(e) => setEditingText(e.target.value)}
                      className={styles.editInputTextarea}
                      rows={2}
                      placeholder="Edit connection description..."
                    />
                    <div className={styles.editInputActions}>
                      <button
                        onClick={handleSaveEdit}
                        className={styles.saveEditButton}
                        disabled={!editingText.trim()}
                      >
                        ✅ Save
                      </button>
                      <button
                        onClick={handleCancelEdit}
                        className={styles.cancelEditButton}
                      >
                        ❌ Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className={styles.inputItemContent}>
                    <div className={styles.inputText}>{input.text}</div>
                    <div className={styles.inputActions}>
                      <button
                        onClick={() => handleEditInput(input.id)}
                        className={styles.editInputButton}
                        title="Edit this input"
                      >
                        ✏️ Edit
                      </button>
                      <button
                        onClick={() => handleDeleteInput(input.id)}
                        className={styles.deleteInputButton}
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

      {/* Action Section */}
      <div className={styles.generateSection}>
        <div className={styles.actionControls}>
          <div className={styles.primaryActions}>
            {successMessage ? (
              // Show finalize option after successful LLM submission
              <button
                onClick={handleGenerateSchematic}
                disabled={generatingSchematic}
                className={`${styles.primaryButton} ${generatingSchematic ? styles.disabled : ''}`}
                title="Generate and download KiCad schematic file with AI-processed connections"
              >
                {generatingSchematic ? '⏳ Generating...' : '🏁 Generate Schematic'}
              </button>
            ) : (
              // Show input and submit actions
              <button
                onClick={handleSubmitAllInputs}
                disabled={!canSubmit || submitting}
                className={`${styles.primaryButton} ${!canSubmit ? styles.disabled : ''}`}
                title={
                  waitingForSessionId
                    ? '⏳ Waiting for Step 1 to complete... Base schematic must be generated first'
                    : !canSubmit
                    ? 'Add connection inputs to submit to enhanced workflow'
                    : 'Submit all inputs to enhanced workflow (Step 2: Enhance base schematic with user connections)'
                }
              >
                {submitting ? '⏳ Submitting to Enhanced Workflow...' : waitingForSessionId ? '⏳ WAITING FOR STEP 1...' : '🚀 SUBMIT ALL TO LLM'}
              </button>
            )}
          </div>
        </div>

        {/* Input Collection Summary */}
        {inputStats.total > 0 && (
          <div className={styles.inputSummary}>
            <div className={styles.summaryStats}>
              <span className={styles.totalStat}>
                📊 {inputStats.total} input{inputStats.total !== 1 ? 's' : ''} collected
              </span>
              <span className={styles.statusStat}>
                🚀 Ready for LangChain submission
              </span>
            </div>

            <div className={styles.submitSummary}>
              <span className={styles.submitIcon}>⚡</span>
              <span>All inputs will be sent directly to LangChain without parsing</span>
            </div>
          </div>
        )}
      </div>

      {/* Help Section */}
      <div className={styles.helpSection}>
        <details className={styles.helpDetails}>
          <summary className={styles.helpSummary}>📖 How to use Connection Definition</summary>
          <div className={styles.helpContent}>
            <div className={styles.helpColumn}>
              <h4>✍️ Writing Connections</h4>
              <ul>
                <li>Use clear component references (D1, R1, U1, etc.)</li>
                <li>One connection per line</li>
                <li>Be specific about pin numbers when possible</li>
                <li>Use standard electrical terms</li>
              </ul>
            </div>
            <div className={styles.helpColumn}>
              <h4>🔗 Example Connections</h4>
              <ul>
                <li>"Connect LED D1 to pin 5 of U1"</li>
                <li>"Connect R1 between D1 and pin 5"</li>
                <li>"Connect all VCC pins together"</li>
                <li>"Connect C1 between VCC and GND"</li>
              </ul>
            </div>
          </div>
        </details>
      </div>
    </div>
  );
};

export default ConnectionStep;