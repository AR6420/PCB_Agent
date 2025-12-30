/**
 * Natural Language Input - Plain English Connection Definition
 * 
 * Comprehensive interface for defining electrical connections using 
 * natural language with autocomplete, examples, and intelligent parsing.
 */

import React, { useState, useRef, useEffect, useCallback, useMemo } from 'react';
import { API_BASE_URL } from '../../config/api';
import {
  ParsedIntent,
} from './ConnectionWizard.types';
import { useWizard } from './WizardContext';
import styles from './ConnectionWizard.module.css';

interface NaturalLanguageInputProps {
  onSubmit: (intent: ParsedIntent) => void;
  onError: (error: string) => void;
  className?: string;
  placeholder?: string;
  disabled?: boolean;
}

interface ExampleCommand {
  id: string;
  category: string;
  text: string;
  description: string;
  icon: string;
}

interface AutocompleteItem {
  type: 'component' | 'pin' | 'pattern' | 'action';
  value: string;
  display: string;
  description?: string;
}

interface CollectedInput {
  id: string;
  text: string;
  timestamp: string;
}

interface ParsedIntentDisplayProps {
  intent: ParsedIntent;
  onEdit: (field: string, value: any) => void;
  onConfirm: () => void;
  onCancel: () => void;
}

// Example commands organized by category
const EXAMPLE_COMMANDS: ExampleCommand[] = [
  // Power Connections
  {
    id: 'power-vcc',
    category: 'Power',
    text: 'Connect all VCC pins together',
    description: 'Wire all power supply pins to a common VCC net',
    icon: '⚡'
  },
  {
    id: 'power-gnd',
    category: 'Power',
    text: 'Connect all GND pins to ground',
    description: 'Wire all ground pins to a common GND net',
    icon: '🔌'
  },
  {
    id: 'power-decoupling',
    category: 'Power',
    text: 'Add decoupling capacitor C1 between VCC and GND of U1',
    description: 'Connect power supply decoupling capacitor',
    icon: '🔋'
  },

  // LED Circuits
  {
    id: 'led-basic',
    category: 'LEDs',
    text: 'Connect LED D1 to pin 5 of U1 through resistor R1',
    description: 'Basic LED driver circuit with current limiting resistor',
    icon: '💡'
  },
  {
    id: 'led-multiple',
    category: 'LEDs',
    text: 'Connect LEDs D1, D2, D3 to pins 6, 7, 8 of U1 through resistors R1, R2, R3',
    description: 'Multiple LED outputs with individual current limiting',
    icon: '🎆'
  },
  {
    id: 'led-rgb',
    category: 'LEDs',
    text: 'Wire RGB LED D1 red to pin 9, green to pin 10, blue to pin 11 through R1, R2, R3',
    description: 'RGB LED with separate color control',
    icon: '🌈'
  },

  // Communication
  {
    id: 'i2c-basic',
    category: 'Communication',
    text: 'Connect I2C device U2 SDA to pin A4 and SCL to pin A5 of U1',
    description: 'Standard I2C bus connection',
    icon: '📡'
  },
  {
    id: 'spi-basic',
    category: 'Communication',
    text: 'Wire SPI device U3: MOSI to pin 11, MISO to pin 12, SCK to pin 13, CS to pin 10',
    description: 'Standard SPI bus connection',
    icon: '📶'
  },
  {
    id: 'uart-basic',
    category: 'Communication',
    text: 'Connect UART TX pin 1 to RX pin 0 and RX pin 0 to TX pin 1',
    description: 'Serial communication crossover',
    icon: '📞'
  },

  // Sensors
  {
    id: 'sensor-analog',
    category: 'Sensors',
    text: 'Connect temperature sensor U4 output to analog pin A0 of U1',
    description: 'Analog sensor input connection',
    icon: '🌡️'
  },
  {
    id: 'sensor-digital',
    category: 'Sensors',
    text: 'Wire motion sensor U5 output to digital pin 2 of U1 with pullup R4',
    description: 'Digital sensor with pullup resistor',
    icon: '👁️'
  },

  // Timing
  {
    id: 'crystal-basic',
    category: 'Timing',
    text: 'Connect crystal X1 to pins 9 and 10 of U1 with load capacitors C2 and C3',
    description: 'Crystal oscillator circuit with load capacitors',
    icon: '⏰'
  },

  // Switches and Buttons
  {
    id: 'button-basic',
    category: 'Input',
    text: 'Connect button SW1 between pin 2 of U1 and GND with pullup resistor R5',
    description: 'Basic button input with pullup',
    icon: '🔘'
  }
];

// ParsedIntent Display Component
const ParsedIntentDisplay: React.FC<ParsedIntentDisplayProps> = ({
  intent,
  onEdit,
  onConfirm,
  onCancel
}) => {
  const [editableIntent, setEditableIntent] = useState(intent);

  const handleFieldChange = (field: string, value: any) => {
    const updatedIntent = { ...editableIntent, [field]: value };
    setEditableIntent(updatedIntent);
    onEdit(field, value);
  };

  return (
    <div className={styles.parsedIntentDisplay}>
      <div className={styles.parsedIntentHeader}>
        <h4>📝 Parsed Intent</h4>
        <div className={styles.confidenceScore}>
          <span className={`${styles.confidence} ${
            intent.confidence > 0.8 ? styles.highConfidence :
            intent.confidence > 0.6 ? styles.mediumConfidence :
            styles.lowConfidence
          }`}>
            {(intent.confidence * 100).toFixed(0)}% confidence
          </span>
        </div>
      </div>

      <div className={styles.parsedIntentContent}>
        <div className={styles.intentAction}>
          <label>Action:</label>
          <select
            value={editableIntent.action}
            onChange={(e) => handleFieldChange('action', e.target.value)}
            className={styles.selectInput}
          >
            <option value="connect">Connect</option>
            <option value="disconnect">Disconnect</option>
            <option value="modify">Modify</option>
            <option value="create_net">Create Net</option>
          </select>
        </div>

        <div className={styles.intentComponents}>
          <div className={styles.componentSection}>
            <label>Source Component:</label>
            <div className={styles.componentInfo}>
              <input
                type="text"
                value={editableIntent.source_component}
                onChange={(e) => handleFieldChange('source_component', e.target.value)}
                className={styles.textInput}
                placeholder="Component reference (e.g., U1, R1)"
              />
              {editableIntent.source_pins && editableIntent.source_pins.length > 0 && (
                <div className={styles.pinsList}>
                  <span>Pins: {editableIntent.source_pins.join(', ')}</span>
                </div>
              )}
            </div>
          </div>

          <div className={styles.componentSection}>
            <label>Target Components:</label>
            <div className={styles.targetComponents}>
              {(editableIntent.target_components || []).map((target: string, index: number) => (
                <div key={index} className={styles.targetComponent}>
                  <input
                    type="text"
                    value={target}
                    onChange={(e) => {
                      const updated = [...(editableIntent.target_components || [])];
                      updated[index] = e.target.value;
                      handleFieldChange('target_components', updated);
                    }}
                    className={styles.textInput}
                    placeholder="Target component"
                  />
                  {editableIntent.target_pins && editableIntent.target_pins[index] && (
                    <div className={styles.pinsList}>
                      <span>Pins: {(() => {
                        const pins = editableIntent.target_pins[index];
                        if (Array.isArray(pins)) {
                          return pins.join(', ');
                        }
                        return pins;
                      })()}</span>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className={styles.intentNet}>
          <label>Net Name:</label>
          <input
            type="text"
            value={editableIntent.suggested_net_name || ''}
            onChange={(e) => handleFieldChange('suggested_net_name', e.target.value)}
            className={styles.textInput}
            placeholder="Net name (auto-generated if empty)"
          />
        </div>

        {editableIntent.circuit_pattern && (
          <div className={styles.intentPattern}>
            <label>Circuit Pattern:</label>
            <span className={styles.patternBadge}>
              📋 {editableIntent.circuit_pattern.replace(/_/g, ' ')}
            </span>
          </div>
        )}

        {editableIntent.ambiguities && editableIntent.ambiguities.length > 0 && (
          <div className={styles.ambiguities}>
            <h5>⚠️ Ambiguities Detected</h5>
            <ul>
              {editableIntent.ambiguities.map((ambiguity, index) => (
                <li key={index} className={styles.ambiguityItem}>
                  <strong>{ambiguity.component}:</strong> {ambiguity.issue}
                  {ambiguity.suggestions && (
                    <div className={styles.suggestions}>
                      Suggestions: {ambiguity.suggestions.join(', ')}
                    </div>
                  )}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className={styles.parsedIntentActions}>
        <button
          onClick={onCancel}
          className={styles.secondaryButton}
        >
          ❌ Cancel
        </button>
        <button
          onClick={onConfirm}
          className={styles.primaryButton}
        >
          ✅ Apply Intent
        </button>
      </div>
    </div>
  );
};

// Main Natural Language Input Component
interface DebugInfo {
  sessionId: string | null;
  sessionExists: boolean;
  sessionExpired: boolean;
  componentsCount: number;
  componentsAvailable: string[];
  lastRequestPayload: any;
  lastResponse: any;
  lastError: any;
  debugMode: boolean;
}

const NaturalLanguageInput: React.FC<NaturalLanguageInputProps> = ({
  onSubmit,
  onError,
  className,
  placeholder = "Describe your connections: 'Connect LED D1 to pin 5 of U1 through resistor R1'",
  disabled = false
}) => {
  const { components, parseNaturalLanguage, isLoading, session, sessionRecoveryData, baseSchematic, wizardSessionId } = useWizard();
  
  // Component state
  const [input, setInput] = useState('');
  const [isMultiline, setIsMultiline] = useState(false);
  const [showExamples, setShowExamples] = useState(false);
  const [activeCategory, setActiveCategory] = useState('All');
  const [parsedIntent, setParsedIntent] = useState<ParsedIntent | null>(null);
  const [showAutocomplete, setShowAutocomplete] = useState(false);
  const [autocompleteItems, setAutocompleteItems] = useState<AutocompleteItem[]>([]);
  const [autocompletePosition, setAutocompletePosition] = useState({ top: 0, left: 0 });
  const [selectedSuggestionIndex, setSelectedSuggestionIndex] = useState(-1);
  const [customExamples, setCustomExamples] = useState<ExampleCommand[]>([]);
  const [processing, setProcessing] = useState(false);
  const [lastResult, setLastResult] = useState<string | null>(null);
  const [userMessage, setUserMessage] = useState<string | null>(null);

  // NEW: Input collection state
  const [collectedInputs, setCollectedInputs] = useState<CollectedInput[]>([]);
  const [editingInputId, setEditingInputId] = useState<string | null>(null);
  const [editingText, setEditingText] = useState<string>('');
  
  // Debug state
  const [showDebug, setShowDebug] = useState(false);
  const [debugInfo, setDebugInfo] = useState<DebugInfo>({
    sessionId: null,
    sessionExists: false,
    sessionExpired: false,
    componentsCount: 0,
    componentsAvailable: [],
    lastRequestPayload: null,
    lastResponse: null,
    lastError: null,
    debugMode: false
  });

  // Refs
  const inputRef = useRef<HTMLInputElement | HTMLTextAreaElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  // Update debug info when session or components change
  useEffect(() => {
    const newDebugInfo: DebugInfo = {
      sessionId: session?.session_id || null,
      sessionExists: !!session,
      sessionExpired: session?.is_expired || false,
      componentsCount: components.length,
      componentsAvailable: components.slice(0, 10).map(c => `${c.reference} (${c.value})`),
      lastRequestPayload: debugInfo.lastRequestPayload,
      lastResponse: debugInfo.lastResponse,
      lastError: debugInfo.lastError,
      debugMode: debugInfo.debugMode
    };
    setDebugInfo(newDebugInfo);
  }, [session, components]);

  // Get available categories from examples
  const categories = useMemo(() => {
    const cats = new Set(['All']);
    EXAMPLE_COMMANDS.forEach(cmd => cats.add(cmd.category));
    customExamples.forEach(cmd => cats.add(cmd.category));
    return Array.from(cats);
  }, [customExamples]);

  // Filter examples by category
  const filteredExamples = useMemo(() => {
    const allExamples = [...EXAMPLE_COMMANDS, ...customExamples];
    return activeCategory === 'All' 
      ? allExamples 
      : allExamples.filter(cmd => cmd.category === activeCategory);
  }, [activeCategory, customExamples]);

  // Generate autocomplete suggestions
  const generateAutocompleteItems = useCallback((text: string, cursorPosition: number): AutocompleteItem[] => {
    const beforeCursor = text.substring(0, cursorPosition);
    const words = beforeCursor.split(/\s+/);
    const currentWord = words[words.length - 1];

    if (currentWord.length < 1) return [];

    const suggestions: AutocompleteItem[] = [];

    // Component references
    components.forEach(component => {
      if (component.reference.toLowerCase().includes(currentWord.toLowerCase())) {
        suggestions.push({
          type: 'component',
          value: component.reference,
          display: `${component.reference} - ${component.value}`,
          description: component.description
        });
      }
    });

    // Common actions
    const actions = ['connect', 'wire', 'link', 'disconnect', 'remove'];
    actions.forEach(action => {
      if (action.includes(currentWord.toLowerCase())) {
        suggestions.push({
          type: 'action',
          value: action,
          display: action,
          description: `${action.charAt(0).toUpperCase() + action.slice(1)} components`
        });
      }
    });

    // Common patterns
    const patterns = ['through', 'between', 'with pullup', 'with decoupling', 'to ground'];
    patterns.forEach(pattern => {
      if (pattern.includes(currentWord.toLowerCase())) {
        suggestions.push({
          type: 'pattern',
          value: pattern,
          display: pattern,
          description: `Common connection pattern`
        });
      }
    });

    return suggestions.slice(0, 8); // Limit to 8 suggestions
  }, [components]);

  // Handle input change with autocomplete
  const handleInputChange = useCallback((value: string) => {
    setInput(value);
    
    if (inputRef.current) {
      const cursorPosition = inputRef.current.selectionStart || 0;
      const suggestions = generateAutocompleteItems(value, cursorPosition);
      
      if (suggestions.length > 0 && value.length > 0) {
        setAutocompleteItems(suggestions);
        setShowAutocomplete(true);
        setSelectedSuggestionIndex(-1);
        
        // Calculate autocomplete position
        const rect = inputRef.current.getBoundingClientRect();
        setAutocompletePosition({
          top: rect.bottom + window.scrollY,
          left: rect.left + window.scrollX
        });
      } else {
        setShowAutocomplete(false);
      }
    }
  }, [generateAutocompleteItems]);

  // Handle example selection
  const handleExampleClick = useCallback((example: ExampleCommand) => {
    setInput(example.text);
    setShowExamples(false);
    inputRef.current?.focus();
  }, []);

  // Save custom example
  const saveCustomExample = useCallback(() => {
    if (input.trim() && !EXAMPLE_COMMANDS.some(cmd => cmd.text === input.trim())) {
      const newExample: ExampleCommand = {
        id: `custom-${Date.now()}`,
        category: 'Custom',
        text: input.trim(),
        description: 'User-defined example',
        icon: '💡'
      };
      setCustomExamples(prev => [...prev, newExample]);
    }
  }, [input]);

  // NEW: Handle adding input to collection (no processing)
  const handleAddInput = useCallback(() => {
    if (!input.trim()) return;

    const newInput: CollectedInput = {
      id: `input-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
      text: input.trim(),
      timestamp: new Date().toISOString()
    };

    setCollectedInputs(prev => [...prev, newInput]);
    setInput(''); // Clear input field after adding

    console.log('📝 Added input to collection:', newInput.text);
  }, [input]);

  // NEW: Handle editing an input
  const handleEditInput = useCallback((inputId: string) => {
    const inputToEdit = collectedInputs.find(item => item.id === inputId);
    if (inputToEdit) {
      setEditingInputId(inputId);
      setEditingText(inputToEdit.text);
    }
  }, [collectedInputs]);

  // NEW: Handle saving edited input
  const handleSaveEdit = useCallback(() => {
    if (editingInputId && editingText.trim()) {
      setCollectedInputs(prev =>
        prev.map(item =>
          item.id === editingInputId
            ? { ...item, text: editingText.trim() }
            : item
        )
      );
      setEditingInputId(null);
      setEditingText('');
    }
  }, [editingInputId, editingText]);

  // NEW: Handle canceling edit
  const handleCancelEdit = useCallback(() => {
    setEditingInputId(null);
    setEditingText('');
  }, []);

  // NEW: Handle deleting an input
  const handleDeleteInput = useCallback((inputId: string) => {
    setCollectedInputs(prev => prev.filter(item => item.id !== inputId));

    // If we're editing this input, cancel the edit
    if (editingInputId === inputId) {
      setEditingInputId(null);
      setEditingText('');
    }
  }, [editingInputId]);

  // NEW: Handle clearing all collected inputs
  const handleClearAllInputs = useCallback(() => {
    setCollectedInputs([]);
    setEditingInputId(null);
    setEditingText('');
  }, []);

  // Handle autocomplete selection
  const handleAutocompleteSelect = useCallback((item: AutocompleteItem) => {
    if (!inputRef.current) return;

    const cursorPosition = inputRef.current.selectionStart || 0;
    const beforeCursor = input.substring(0, cursorPosition);
    const afterCursor = input.substring(cursorPosition);
    const words = beforeCursor.split(/\s+/);
    const currentWord = words[words.length - 1];
    
    const beforeCurrentWord = beforeCursor.substring(0, beforeCursor.length - currentWord.length);
    const newValue = beforeCurrentWord + item.value + ' ' + afterCursor;
    
    setInput(newValue);
    setShowAutocomplete(false);
    
    // Focus and set cursor position
    setTimeout(() => {
      if (inputRef.current) {
        const newCursorPosition = beforeCurrentWord.length + item.value.length + 1;
        inputRef.current.focus();
        inputRef.current.setSelectionRange(newCursorPosition, newCursorPosition);
      }
    }, 0);
  }, [input]);

  // Handle keyboard navigation
  const handleKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (showAutocomplete && autocompleteItems.length > 0) {
      switch (e.key) {
        case 'ArrowDown':
          e.preventDefault();
          setSelectedSuggestionIndex(prev => 
            prev < autocompleteItems.length - 1 ? prev + 1 : 0
          );
          break;
        case 'ArrowUp':
          e.preventDefault();
          setSelectedSuggestionIndex(prev => 
            prev > 0 ? prev - 1 : autocompleteItems.length - 1
          );
          break;
        case 'Enter':
          if (selectedSuggestionIndex >= 0) {
            e.preventDefault();
            handleAutocompleteSelect(autocompleteItems[selectedSuggestionIndex]);
          } else {
            e.preventDefault();
            // Use Add functionality when Enter is pressed
            handleAddInput();
          }
          break;
        case 'Escape':
          e.preventDefault();
          setShowAutocomplete(false);
          break;
      }
    } else if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      // Use Add functionality when Enter is pressed
      handleAddInput();
    }
  }, [showAutocomplete, autocompleteItems, selectedSuggestionIndex, handleAutocompleteSelect]);

  // Handle test parse (no session required)
  const handleTestParse = useCallback(async () => {
    if (!input.trim() || isLoading || processing) return;

    // Clear previous messages and set processing state
    setUserMessage(null);
    setLastResult(null);
    setProcessing(true);

    console.group('🧪 Test Parse Request (No Session)');
    console.log('📝 Input Text:', input.trim());
    console.log('🚫 Session Required:', false);
    console.log('🔧 Using Fallback Parsing:', true);
    console.log('⏰ Request Time:', new Date().toLocaleTimeString());
    console.groupEnd();

    setUserMessage('🧪 Testing parse without session (using fallback parsing)...');

    // Update debug info with test request
    const testPayload = {
      text: input.trim(),
      sessionId: 'TEST_MODE',
      componentsCount: 0,
      timestamp: new Date().toISOString(),
      testMode: true
    };

    setDebugInfo(prev => ({ ...prev, lastRequestPayload: testPayload }));

    try {
      // Import the API configuration
      const { WIZARD_ENDPOINTS } = await import('../../config/api');
      
      // Make request to test parse endpoint
      const response = await fetch(WIZARD_ENDPOINTS.TEST_PARSE, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ text: input.trim() }),
      });

      const result = await response.json();

      console.group('📊 Test Parse Result');
      console.log('✅ Success:', result.success);
      console.log('🎯 Has Intent:', !!result.intent);
      console.log('🧪 Test Mode:', result.debug_info?.test_mode);
      console.log('⚡ Parsing Method:', result.debug_info?.parsing_method);
      console.log('📦 Components Used:', result.debug_info?.components_used);
      if (result.intent) {
        console.log('🔗 Action:', result.intent.action);
        console.log('📍 Source Component:', result.intent.source_component);
        console.log('🎯 Target Components:', result.intent.target_components);
      }
      console.log('💡 Suggestions:', result.suggestions);
      console.groupEnd();

      // Update debug info with test response
      setDebugInfo(prev => ({ 
        ...prev, 
        lastResponse: { 
          success: result.success,
          hasIntent: !!result.intent,
          error: result.error,
          timestamp: new Date().toISOString(),
          fullResponse: result,
          testMode: true
        } 
      }));

      if (result.success && result.intent) {
        console.log('🎉 Test parse successful, setting intent');
        setParsedIntent(result.intent);
        setUserMessage('🧪 ✅ Test parse successful! This demonstrates the fallback parsing works.');
        setLastResult(`Test parse success: "${input.trim()}" - Action: ${result.intent.action}, Components detected: ${result.intent.components?.join(', ') || 'None'}`);
      } else {
        let errorMessage = result.error || result.error_message || 'Test parse failed';
        
        if (result.suggestions && result.suggestions.length > 0) {
          errorMessage += '\n\nSuggestions:\n' + result.suggestions.join('\n');
        }

        console.log('❌ Test parse failed:', errorMessage);
        setUserMessage(`🧪 ❌ Test parse failed: ${errorMessage}`);
        setLastResult(`Test parse failed: "${input.trim()}" - ${errorMessage}`);
        onError(`Test Parse: ${errorMessage}`);
      }

    } catch (error) {
      const errorObj = error as Error;
      console.group('❌ Test Parse Exception');
      console.log('💥 Error Type:', errorObj?.constructor?.name);
      console.log('📄 Error Message:', errorObj?.message);
      console.log('📊 Full Error:', error);
      console.groupEnd();

      setDebugInfo(prev => ({ 
        ...prev, 
        lastError: { 
          type: 'TEST_PARSE_EXCEPTION', 
          message: errorObj?.message || 'Unknown test parse error',
          errorType: errorObj?.constructor?.name,
          timestamp: new Date().toISOString(),
          fullError: error,
          testMode: true
        } 
      }));

      let errorMessage = '';
      if (error instanceof Error) {
        errorMessage = `Test parse failed: ${error.message}`;
      } else {
        errorMessage = 'Test parse failed: Unknown error';
      }

      setUserMessage(`🧪 ❌ Test parse error: ${errorMessage}`);
      setLastResult(`Test parse exception: "${input.trim()}" - ${errorMessage}`);
      onError(errorMessage);
    } finally {
      setProcessing(false);
    }
  }, [input, isLoading, processing, onError]);

  // NEW: Handle batch processing of all collected inputs
  const handleSubmitAllInputs = useCallback(async () => {
    if (collectedInputs.length === 0 || processing) return;

    // Combine all collected inputs into a single text
    const combinedText = collectedInputs.map((input, index) =>
      `${index + 1}. ${input.text}`
    ).join('\n');

    console.log('🚀 Processing all collected inputs:', {
      totalInputs: collectedInputs.length,
      combinedText: combinedText
    });

    // Clear previous messages and set processing state
    setUserMessage(null);
    setLastResult(null);
    setProcessing(true);

    setUserMessage(`🚀 Processing ${collectedInputs.length} collected inputs with LangChain (NO PARSING)...`);

    try {
      // Use the direct LangChain call with combined text
      const result = await directLangChainCall(combinedText);

      if (result.success) {
        console.log('🎉 Batch processing successful!');

        // Create a rich intent object with batch processing results
        const batchIntent: ParsedIntent = {
          intent_id: result.session_id || `batch_${Date.now()}`,
          action: 'batch_langchain_processing',
          components: components.map(c => c.reference) || [],
          constraints: {
            langchain_response: result.response,
            ai_reasoning: result.ai_reasoning,
            enhanced_schematic: result.enhanced_schematic,
            validation_result: result.validation,
            processing_method: 'batch_direct_langchain',
            total_inputs_processed: collectedInputs.length,
            combined_text: combinedText
          },
          confidence: 1.0,
          original_text: `Batch processing of ${collectedInputs.length} inputs`
        };

        setParsedIntent(batchIntent);
        setUserMessage(`✅ LangChain Batch Processing Complete: ${result.response} (Processed ${collectedInputs.length} inputs)`);
        setLastResult(`Batch processed ${collectedInputs.length} inputs: ${result.response}${result.enhanced_schematic ? ' (Schematic enhanced)' : ''}`);

        // Clear collected inputs after successful processing
        setCollectedInputs([]);
        setEditingInputId(null);
        setEditingText('');
      } else {
        const errorMessage = result.response || 'Batch LangChain processing failed';
        console.log('❌ Batch processing failed:', errorMessage);
        setUserMessage(`❌ Batch LangChain failed: ${errorMessage}`);
        setLastResult(`Batch processing failed for ${collectedInputs.length} inputs: ${errorMessage}`);
        onError(errorMessage);
      }
    } catch (error) {
      const errorObj = error as Error;
      console.error('❌ Batch processing exception:', error);

      const errorMessage = errorObj?.message || 'Unknown batch processing error';
      setUserMessage(`❌ Batch processing error: ${errorMessage}`);
      setLastResult(`Batch processing exception for ${collectedInputs.length} inputs: ${errorMessage}`);
      onError(errorMessage);
    } finally {
      setProcessing(false);
    }
  }, [collectedInputs, processing, components, onError]);

  // Direct LangChain call bypassing all natural language parsing
  const directLangChainCall = useCallback(async (text: string) => {
    console.log('🚀 Making direct LangChain call with text:', text);

    // ✅ CRITICAL: Use wizardSessionId from BOM upload (where base schematic was stored)
    // NOT session.session_id (wizard initialization session)
    if (!wizardSessionId) {
      throw new Error('No base schematic session ID. Please upload a BOM file first to generate a base schematic.');
    }

    console.log('✅ Using BOM upload session for base schematic retrieval:', wizardSessionId);

    // Prepare components for LangChain
    const componentsData = components.map(comp => ({
      reference: comp.reference,
      value: comp.value,
      description: comp.description,
      footprint: comp.footprint,
      type: comp.type || 'unknown'
    }));

    // Create FormData for the LangChain endpoint
    const formData = new FormData();
    formData.append('session_id', wizardSessionId); // ✅ CRITICAL: Use wizardSessionId from BOM upload
    formData.append('user_connections', text); // Changed from user_instructions to user_connections for consistency
    formData.append('components', JSON.stringify(componentsData));
    formData.append('model', 'gpt-oss:120b');

    console.log('📤 Sending request to LangChain with BOM session_id:', wizardSessionId);

    // Call the correct LangChain endpoint for enhancement
    const response = await fetch(`${API_BASE_URL}/api/v1/langchain/enhance-base-schematic`, {
      method: 'POST',
      body: formData
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`LangChain service error: ${response.status} - ${errorText}`);
    }

    const result = await response.json();
    console.log('✅ Direct LangChain response:', result);

    return {
      success: result.success,
      response: result.ai_analysis?.summary || 'LangChain processing complete',
      ai_reasoning: result.modification_plan?.reasoning || 'Direct LangChain call',
      enhanced_schematic: result.enhanced_schematic,
      session_id: result.session_id,
      validation: result.validation
    };
  }, [components, wizardSessionId]);

  // Handle form submission
  const handleSubmit = useCallback(async () => {
    if (!input.trim() || isLoading || processing) return;

    // Clear previous messages and set processing state
    setUserMessage(null);
    setLastResult(null);
    setProcessing(true);

    // Prepare debug payload info
    const requestPayload = {
      text: input.trim(),
      sessionId: session?.session_id,
      componentsCount: components.length,
      timestamp: new Date().toISOString()
    };

    // Update debug info with request payload
    setDebugInfo(prev => ({ ...prev, lastRequestPayload: requestPayload }));

    // Enhanced console logging with more context
    console.group('🧠 Natural Language Parse Request');
    console.log('📝 Input Text:', input.trim());
    console.log('🆔 Session ID:', session?.session_id || 'NO SESSION');
    console.log('🔧 Components Available:', components.length);
    console.log('📦 Component References:', components.slice(0, 10).map(c => c.reference).join(', '));
    console.log('⏰ Request Time:', new Date().toLocaleTimeString());
    console.groupEnd();

    // Check session before attempting to parse
    if (!session) {
      const errorMsg = 'Wizard session not initialized. Please start the wizard from the Welcome tab first.';
      console.warn('❌ NaturalLanguageInput: No session available, cannot parse');
      
      setDebugInfo(prev => ({ 
        ...prev, 
        lastError: { type: 'NO_SESSION', message: errorMsg, timestamp: new Date().toISOString() } 
      }));
      
      setUserMessage(errorMsg);
      setProcessing(false);
      onError(errorMsg);
      return;
    }

    console.log('✅ Session validated, bypassing wizard parsing and going directly to LangChain...');
    setUserMessage('🚀 Processing your request directly with LangChain (bypassing all parsing)...');

    try {
      // Skip all wizard parsing and go directly to LangChain
      const result = await directLangChainCall(input.trim());

      // Detailed result logging for LangChain call
      console.group('📊 Direct LangChain Result Analysis');
      console.log('✅ Success:', result.success);
      console.log('🧠 AI Response:', result.response);
      console.log('💭 AI Reasoning:', result.ai_reasoning);
      console.log('📋 Session ID:', result.session_id);
      console.log('🔍 Enhanced Schematic:', result.enhanced_schematic ? 'Available' : 'None');
      console.log('✅ Validation:', result.validation);
      console.groupEnd();

      // Update debug info with response
      setDebugInfo(prev => ({
        ...prev,
        lastResponse: {
          success: result.success,
          response: result.response,
          timestamp: new Date().toISOString(),
          fullResponse: result
        }
      }));

      if (result.success) {
        console.log('🎉 Direct LangChain call successful!');

        // Create a rich intent object with LangChain results
        const langchainIntent: ParsedIntent = {
          intent_id: result.session_id || `langchain_${Date.now()}`,
          action: 'langchain_enhancement',
          components: components.map(c => c.reference) || [],
          constraints: {
            langchain_response: result.response,
            ai_reasoning: result.ai_reasoning,
            enhanced_schematic: result.enhanced_schematic,
            validation_result: result.validation,
            processing_method: 'direct_langchain'
          },
          confidence: 1.0,
          original_text: input.trim()
        };

        setParsedIntent(langchainIntent);
        setUserMessage(`✅ LangChain Enhanced: ${result.response}`);
        setLastResult(`LangChain processed: "${input.trim()}" - ${result.response}${result.enhanced_schematic ? ' (Schematic enhanced)' : ''}`);
        setInput(''); // Clear input on success
      } else {
        const errorMessage = result.response || 'LangChain processing failed';
        console.log('❌ Direct LangChain call failed:', errorMessage);
        setUserMessage(`❌ LangChain failed: ${errorMessage}`);
        setLastResult(`LangChain failed: "${input.trim()}" - ${errorMessage}`);
        onError(errorMessage);
      }
    } catch (error) {
      const errorObj = error as Error;
      // Enhanced exception logging
      console.group('❌ Enhancement Exception Details');
      console.log('🆔 Session ID:', session?.session_id?.substring(0, 8) + '...' || 'NO SESSION');
      console.log('📝 Input:', input.trim());
      console.log('💥 Error Type:', errorObj?.constructor?.name);
      console.log('📄 Error Message:', errorObj?.message);
      console.log('🔍 Session Expired:', session?.is_expired);
      console.log('✅ Session Exists:', !!session);
      console.log('📊 Full Error:', error);
      console.groupEnd();
      
      // Update debug info with error details
      setDebugInfo(prev => ({ 
        ...prev, 
        lastError: { 
          type: 'EXCEPTION', 
          message: errorObj?.message || 'Unknown error',
          errorType: errorObj?.constructor?.name,
          sessionId: session?.session_id,
          timestamp: new Date().toISOString(),
          fullError: error
        } 
      }));

      // Enhanced error message extraction with better component context
      let errorMessage = '';
      let errorDetails = null;
      
      // First check for HTTP status codes (axios error structure)
      if (error && typeof error === 'object' && (error as any).response) {
        const httpStatus = (error as any).response.status;
        const responseData = (error as any).response.data;
        
        // Handle session errors by HTTP status code (proper way)
        if (httpStatus === 404) {
          errorMessage = 'Wizard session not found. Please start the wizard from the Welcome tab first.';
        } else if (httpStatus === 410) {
          errorMessage = 'Session has expired. Please restart the wizard to continue.';
        } else if (responseData) {
          // Handle detailed validation errors
          if (responseData.error_type === 'validation_error' && responseData.field_errors) {
            const fieldErrors = responseData.field_errors.slice(0, 3);
            errorMessage = 'Input validation failed:\n' + fieldErrors.map((err: any) => 
              `• ${err.field}: ${err.message}${err.suggestion ? ` (Try: ${err.suggestion})` : ''}`
            ).join('\n');
            
            if (responseData.field_errors.length > 3) {
              errorMessage += `\n• And ${responseData.field_errors.length - 3} more issues...`;
            }
            
            if (responseData.suggestion) {
              errorMessage += `\n\nGeneral suggestion: ${responseData.suggestion}`;
            }
            
            errorDetails = responseData;
          } else if (typeof responseData.detail === 'string') {
            errorMessage = responseData.detail;
          } else if (responseData.message) {
            errorMessage = responseData.message;
          } else {
            errorMessage = JSON.stringify(responseData);
          }
        } else {
          errorMessage = `HTTP ${httpStatus}: ${(error as any).response.statusText || 'Unknown server error'}`;
        }
      } else if (error instanceof Error) {
        // Fallback to text-based checks for non-HTTP errors
        if (error.message.includes('session expired') || error.message.includes('session not found')) {
          errorMessage = 'Wizard session not initialized or expired. Please start the wizard from the Welcome tab first.';
        } else if (error.message.includes('session timeout') || error.message.includes('Session timeout')) {
          errorMessage = 'Session has expired. Please restart the wizard to continue.';
        } else {
          errorMessage = error.message;
        }
      } else if (error && typeof error === 'object') {
        // Handle other non-HTTP error objects
        if ((error as any).message) {
          errorMessage = typeof (error as any).message === 'string' ? (error as any).message : JSON.stringify((error as any).message);
        } else {
          errorMessage = JSON.stringify(error);
        }
      } else {
        errorMessage = String(error) || 'Unknown parsing error';
      }
      
      // Clean up [object Object] issues and provide helpful context
      if (errorMessage === '[object Object]' || errorMessage.includes('[object Object]')) {
        errorMessage = 'Failed to enhance schematic with AI. Please check your input and try again.';
        
        // Add component suggestions for better user experience
        if (components.length > 0) {
          const componentRefs = components.slice(0, 5).map(c => c.reference).join(', ');
          errorMessage += `\n\nTry using specific component references like: ${componentRefs}`;
          errorMessage += '\n\nExample: "Connect LED D1 to pin 5 of U1 through resistor R1"';
        }
      }
      
      // Add spelling check suggestion if input contains common typos
      const commonTypos = {
        'capcitor': 'capacitor',
        'resistor': 'resistor',
        'led': 'LED',
        'diod': 'diode',
        'diode': 'diode'
      };
      
      const inputLower = input.toLowerCase();
      for (const [typo, correction] of Object.entries(commonTypos)) {
        if (inputLower.includes(typo) && typo !== correction) {
          errorMessage += `\n\nDid you mean "${correction}" instead of "${typo}"?`;
          break;
        }
      }
      
      setUserMessage(`❌ Request failed: ${errorMessage}`);
      setLastResult(`Exception during enhancement: "${input.trim()}" - ${errorMessage}`);
      onError(errorMessage);
    } finally {
      setProcessing(false);
    }
  }, [input, isLoading, processing, onError, components, session, directLangChainCall]);

  // Handle parsed intent confirmation
  const handleIntentConfirm = useCallback(() => {
    if (parsedIntent) {
      onSubmit(parsedIntent);
      setParsedIntent(null);
      setInput('');
    }
  }, [parsedIntent, onSubmit]);

  // Handle parsed intent cancellation
  const handleIntentCancel = useCallback(() => {
    setParsedIntent(null);
  }, []);

  // Handle parsed intent editing
  const handleIntentEdit = useCallback((field: string, value: any) => {
    if (parsedIntent) {
      setParsedIntent({ ...parsedIntent, [field]: value });
    }
  }, [parsedIntent]);

  // Close autocomplete when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setShowAutocomplete(false);
        setShowExamples(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  return (
    <div ref={containerRef} className={`${styles.naturalLanguageInput} ${className || ''}`}>
      {/* Input Section */}
      <div className={styles.inputSection}>
        <div className={styles.inputHeader}>
          <h3>🔗 Direct LangChain Input</h3>
          <div className={styles.inputControls}>
            <button
              type="button"
              onClick={() => setIsMultiline(!isMultiline)}
              className={styles.toggleButton}
              title={isMultiline ? 'Switch to single line' : 'Switch to multi-line'}
            >
              {isMultiline ? '📄' : '📝'}
            </button>
            <button
              type="button"
              onClick={() => setShowExamples(!showExamples)}
              className={styles.examplesButton}
            >
              💡 Examples
            </button>
            <button
              type="button"
              onClick={saveCustomExample}
              className={styles.saveButton}
              disabled={!input.trim()}
              title="Save as custom example"
            >
              💾
            </button>
            <button
              type="button"
              onClick={() => setShowDebug(!showDebug)}
              className={styles.debugButton}
              title="Toggle debug mode"
            >
              🐛 Debug
            </button>
            <button
              type="button"
              onClick={handleTestParse}
              className={styles.testButton}
              disabled={!input.trim() || isLoading}
              title="Test LangChain processing without session validation"
            >
              🧪 Test LangChain
            </button>
          </div>
        </div>

        {/* Enhanced Session Status and Validation */}
        {!session ? (
          <div className={styles.sessionWarning}>
            <div className={styles.warningHeader}>
              <span className={styles.warningIcon}>⚠️</span>
              <strong>Session Not Initialized</strong>
            </div>
            <div className={styles.warningContent}>
              <p>To use LangChain connection processing, you need to initialize a wizard session first.</p>
              
              {sessionRecoveryData && (
                <div className={styles.recoverySection}>
                  <h4>🔄 Previous Session Found</h4>
                  <div className={styles.recoveryDetails}>
                    <div className={styles.recoveryInfo}>
                      <strong>Project:</strong> {sessionRecoveryData.projectName || 'Unnamed Project'}
                    </div>
                    <div className={styles.recoveryInfo}>
                      <strong>Components:</strong> {sessionRecoveryData.componentCount || 0}
                    </div>
                    <div className={styles.recoveryInfo}>
                      <strong>Connections:</strong> {sessionRecoveryData.connectionCount || 0}
                    </div>
                    <div className={styles.recoveryInfo}>
                      <strong>Last Saved:</strong> {sessionRecoveryData.lastSavedAt ? new Date(sessionRecoveryData.lastSavedAt).toLocaleString() : 'Unknown'}
                    </div>
                  </div>
                  <div className={styles.recoveryActions}>
                    <span className={styles.helpText}>💾 <strong>Recovery available:</strong> You can restore your previous session from the Welcome tab.</span>
                  </div>
                </div>
              )}
              
              <div className={styles.initializationSteps}>
                <h4>📋 How to get started:</h4>
                <ol>
                  <li>Go to the <strong>Welcome tab</strong> in the Connection Wizard</li>
                  {sessionRecoveryData ? (
                    <li>Choose to <strong>restore previous session</strong> or start fresh</li>
                  ) : (
                    <li>Upload your BOM file or select test data</li>
                  )}
                  <li>Choose a wizard mode (AI Assisted, Manual, or Skip)</li>
                  <li>Click <strong>"Start Wizard"</strong> to initialize the session</li>
                  <li>Return here to use direct LangChain processing</li>
                </ol>
              </div>
              <div className={styles.quickActions}>
                <span className={styles.helpText}>💡 <strong>Tip:</strong> Once initialized, you can type commands like "Connect LED D1 to pin 5 of U1 through resistor R1" for direct LangChain processing</span>
              </div>
            </div>
          </div>
        ) : session.is_expired ? (
          <div className={styles.sessionExpiredWarning}>
            <div className={styles.warningHeader}>
              <span className={styles.warningIcon}>⏰</span>
              <strong>Session Expired</strong>
            </div>
            <div className={styles.warningContent}>
              <p>Your wizard session has expired and needs to be restarted.</p>
              <div className={styles.sessionDetails}>
                <div className={styles.sessionInfo}>
                  <strong>Session ID:</strong> {session.session_id.substring(0, 8)}...
                </div>
                <div className={styles.sessionInfo}>
                  <strong>Expired:</strong> {new Date().toLocaleTimeString()}
                </div>
              </div>
              <div className={styles.quickActions}>
                <span className={styles.helpText}>🔄 Please restart the wizard from the Welcome tab to create a new session.</span>
              </div>
            </div>
          </div>
        ) : (
          <div className={styles.sessionActive}>
            <div className={styles.sessionHeader}>
              <span className={styles.sessionIcon}>✅</span>
              <strong>Session Active</strong>
            </div>
            <div className={styles.sessionDetails}>
              <div className={styles.sessionInfo}>
                <strong>Session ID:</strong> {session.session_id.substring(0, 8)}...
              </div>
              <div className={styles.sessionInfo}>
                <strong>Mode:</strong> {session.mode.replace('_', ' ')}
              </div>
              <div className={styles.sessionInfo}>
                <strong>Components:</strong> {components.length} available
              </div>
            </div>
            <div className={styles.sessionTips}>
              <span className={styles.helpText}>
                💬 <strong>Ready for LangChain processing!</strong> Try: "Connect {components.length > 0 ? components[0].reference : 'LED D1'} to pin 5" or use examples below.
              </span>
            </div>
          </div>
        )}

        <div className={styles.inputContainer}>
          {isMultiline ? (
            <textarea
              ref={inputRef as React.RefObject<HTMLTextAreaElement>}
              value={input}
              onChange={(e) => handleInputChange(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={placeholder}
              className={styles.multilineInput}
              disabled={disabled}
              rows={4}
            />
          ) : (
            <input
              ref={inputRef as React.RefObject<HTMLInputElement>}
              type="text"
              value={input}
              onChange={(e) => handleInputChange(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder={placeholder}
              className={styles.singleLineInput}
              disabled={disabled}
            />
          )}
          
          <div className={styles.buttonGroup}>
            <button
              type="button"
              onClick={handleAddInput}
              disabled={!input.trim() || disabled}
              className={styles.addButton}
              title={
                !input.trim()
                  ? "Enter text to add to collection"
                  : "Add this input to collection (no processing)"
              }
            >
              ➕ Add
            </button>

            <button
              type="button"
              onClick={handleSubmitAllInputs}
              disabled={collectedInputs.length === 0 || processing || !session || (session && session.is_expired)}
              className={styles.submitButton}
              title={
                !session
                  ? "Session not initialized - Please start the wizard from the Welcome tab first"
                  : session.is_expired
                  ? "Session expired - Please restart the wizard to create a new session"
                  : collectedInputs.length === 0
                  ? "No inputs collected - Add some inputs first"
                  : processing
                  ? `Processing ${collectedInputs.length} collected inputs with LangChain...`
                  : `Process all ${collectedInputs.length} collected inputs with LangChain (NO PARSING)`
              }
            >
              {processing ? '⏳' : !session ? '🚫' : session.is_expired ? '⏰' : '🚀'} Submit All ({collectedInputs.length})
            </button>
          </div>
        </div>

        {/* Autocomplete Dropdown */}
        {showAutocomplete && autocompleteItems.length > 0 && (
          <div 
            className={styles.autocompleteDropdown}
            style={{ 
              top: autocompletePosition.top + 5,
              left: autocompletePosition.left 
            }}
          >
            {autocompleteItems.map((item, index) => (
              <div
                key={`${item.type}-${item.value}`}
                className={`${styles.autocompleteItem} ${
                  index === selectedSuggestionIndex ? styles.selected : ''
                }`}
                onClick={() => handleAutocompleteSelect(item)}
                onMouseEnter={() => setSelectedSuggestionIndex(index)}
              >
                <div className={styles.autocompleteMain}>
                  <span className={styles.autocompleteType}>
                    {item.type === 'component' ? '🔧' : 
                     item.type === 'action' ? '⚡' : 
                     item.type === 'pin' ? '📌' : '🔗'}
                  </span>
                  <span className={styles.autocompleteDisplay}>{item.display}</span>
                </div>
                {item.description && (
                  <div className={styles.autocompleteDescription}>{item.description}</div>
                )}
              </div>
            ))}
          </div>
        )}

        {/* User Message Section */}
        {userMessage && (
          <div className={`${styles.userMessage} ${userMessage.includes('error') || userMessage.includes('failed') ? styles.errorMessage : styles.infoMessage}`}>
            <div className={styles.messageHeader}>
              <span>{userMessage.includes('error') || userMessage.includes('failed') ? '❌' : '✅'}</span>
              <button 
                onClick={() => setUserMessage(null)}
                className={styles.closeMessage}
                title="Dismiss message"
              >
                ×
              </button>
            </div>
            <div className={styles.messageContent}>
              {userMessage}
            </div>
          </div>
        )}

        {/* Processing Status */}
        {processing && (
          <div className={styles.processingStatus}>
            <div className={styles.processingSpinner}>⏳</div>
            <span>Processing your request...</span>
          </div>
        )}

        {/* Last Result Display */}
        {lastResult && !processing && (
          <div className={styles.lastResult}>
            <div className={styles.resultHeader}>
              <span>📋 Last Processing Result:</span>
              <button
                onClick={() => setLastResult(null)}
                className={styles.closeResult}
                title="Clear result"
              >
                ×
              </button>
            </div>
            <div className={styles.resultContent}>
              {lastResult}
            </div>
          </div>
        )}

        {/* NEW: Collected Inputs Display */}
        {collectedInputs.length > 0 && (
          <div className={styles.collectedInputsSection}>
            <div className={styles.collectedInputsHeader}>
              <h4>📋 Collected Inputs ({collectedInputs.length})</h4>
              <div className={styles.collectedInputsActions}>
                <button
                  type="button"
                  onClick={handleClearAllInputs}
                  className={styles.clearAllButton}
                  title="Clear all collected inputs"
                  disabled={processing}
                >
                  🗑️ Clear All
                </button>
              </div>
            </div>

            <div className={styles.collectedInputsList}>
              {collectedInputs.map((collectedInput, index) => (
                <div key={collectedInput.id} className={styles.collectedInputItem}>
                  <div className={styles.inputNumber}>
                    {index + 1}.
                  </div>

                  <div className={styles.inputContent}>
                    {editingInputId === collectedInput.id ? (
                      // Editing mode
                      <div className={styles.editingMode}>
                        <textarea
                          value={editingText}
                          onChange={(e) => setEditingText(e.target.value)}
                          className={styles.editInput}
                          rows={2}
                          placeholder="Edit your input..."
                        />
                        <div className={styles.editActions}>
                          <button
                            type="button"
                            onClick={handleSaveEdit}
                            className={styles.saveEditButton}
                            disabled={!editingText.trim()}
                            title="Save changes"
                          >
                            ✅ Save
                          </button>
                          <button
                            type="button"
                            onClick={handleCancelEdit}
                            className={styles.cancelEditButton}
                            title="Cancel editing"
                          >
                            ❌ Cancel
                          </button>
                        </div>
                      </div>
                    ) : (
                      // Display mode
                      <div className={styles.displayMode}>
                        <div className={styles.inputText}>
                          {collectedInput.text}
                        </div>
                        <div className={styles.inputActions}>
                          <button
                            type="button"
                            onClick={() => handleEditInput(collectedInput.id)}
                            className={styles.editButton}
                            title="Edit this input"
                            disabled={processing || editingInputId !== null}
                          >
                            ✏️ Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteInput(collectedInput.id)}
                            className={styles.deleteButton}
                            title="Delete this input"
                            disabled={processing}
                          >
                            🗑️ Delete
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>

            <div className={styles.collectedInputsFooter}>
              <span className={styles.helpText}>
                💡 <strong>Ready to process:</strong> Click "Submit All" to send all {collectedInputs.length} inputs to LangChain for processing (NO PARSING)
              </span>
            </div>
          </div>
        )}

        {/* Empty State for Collected Inputs */}
        {collectedInputs.length === 0 && (
          <div className={styles.emptyInputsState}>
            <div className={styles.emptyStateContent}>
              <span className={styles.emptyStateIcon}>📝</span>
              <p><strong>No inputs collected yet</strong></p>
              <p>Type your connection instructions above and click "Add" to build your list.</p>
              <p className={styles.exampleText}>
                Example: "Connect LED D1 to pin 5 of U1" → Add → "Add resistor R1 between them" → Add → Submit All
              </p>
            </div>
          </div>
        )}
      </div>

      {/* Examples Section */}
      {showExamples && (
        <div className={styles.examplesSection}>
          <div className={styles.examplesHeader}>
            <h4>💡 Example Commands</h4>
            <div className={styles.categoryTabs}>
              {categories.map(category => (
                <button
                  key={category}
                  onClick={() => setActiveCategory(category)}
                  className={`${styles.categoryTab} ${
                    activeCategory === category ? styles.active : ''
                  }`}
                >
                  {category}
                </button>
              ))}
            </div>
          </div>

          <div className={styles.examplesGrid}>
            {filteredExamples.map(example => (
              <div
                key={example.id}
                className={styles.exampleCard}
                onClick={() => handleExampleClick(example)}
              >
                <div className={styles.exampleHeader}>
                  <span className={styles.exampleIcon}>{example.icon}</span>
                  <span className={styles.exampleCategory}>{example.category}</span>
                </div>
                <div className={styles.exampleText}>{example.text}</div>
                <div className={styles.exampleDescription}>{example.description}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Debug Panel */}
      {showDebug && (
        <div className={styles.debugPanel}>
          <div className={styles.debugHeader}>
            <h4>🐛 Debug Information</h4>
            <button
              type="button"
              onClick={() => setShowDebug(false)}
              className={styles.closeDebugButton}
            >
              ❌
            </button>
          </div>

          <div className={styles.debugContent}>
            <div className={styles.debugSection}>
              <h5>📊 Session Status</h5>
              <div className={styles.debugData}>
                <div className={`${styles.debugItem} ${debugInfo.sessionExists ? styles.success : styles.error}`}>
                  <strong>Session ID:</strong> {debugInfo.sessionId || 'Not Available'}
                </div>
                <div className={`${styles.debugItem} ${debugInfo.sessionExists ? styles.success : styles.error}`}>
                  <strong>Session Exists:</strong> {debugInfo.sessionExists ? '✅ Yes' : '❌ No'}
                </div>
                <div className={`${styles.debugItem} ${debugInfo.sessionExpired ? styles.error : styles.success}`}>
                  <strong>Session Expired:</strong> {debugInfo.sessionExpired ? '❌ Yes' : '✅ No'}
                </div>
              </div>
            </div>

            <div className={styles.debugSection}>
              <h5>🔧 Components Context</h5>
              <div className={styles.debugData}>
                <div className={styles.debugItem}>
                  <strong>Components Available:</strong> {debugInfo.componentsCount}
                </div>
                <div className={styles.debugItem}>
                  <strong>Component References:</strong>
                  <div className={styles.componentsList}>
                    {debugInfo.componentsAvailable.length > 0 ? (
                      debugInfo.componentsAvailable.map((comp, index) => (
                        <span key={index} className={styles.componentChip}>{comp}</span>
                      ))
                    ) : (
                      <em>No components available</em>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {debugInfo.lastRequestPayload && (
              <div className={styles.debugSection}>
                <h5>📤 Last Request</h5>
                <div className={styles.debugData}>
                  <div className={styles.debugItem}>
                    <strong>Text:</strong> "{debugInfo.lastRequestPayload.text}"
                  </div>
                  <div className={styles.debugItem}>
                    <strong>Timestamp:</strong> {debugInfo.lastRequestPayload.timestamp}
                  </div>
                  <div className={styles.debugItem}>
                    <strong>Session ID:</strong> {debugInfo.lastRequestPayload.sessionId || 'None'}
                  </div>
                </div>
              </div>
            )}

            {debugInfo.lastResponse && (
              <div className={styles.debugSection}>
                <h5>📥 Last Response</h5>
                <div className={styles.debugData}>
                  <div className={`${styles.debugItem} ${debugInfo.lastResponse.success ? styles.success : styles.error}`}>
                    <strong>Success:</strong> {debugInfo.lastResponse.success ? '✅ Yes' : '❌ No'}
                  </div>
                  <div className={styles.debugItem}>
                    <strong>Has Intent:</strong> {debugInfo.lastResponse.hasIntent ? '✅ Yes' : '❌ No'}
                  </div>
                  <div className={styles.debugItem}>
                    <strong>Timestamp:</strong> {debugInfo.lastResponse.timestamp}
                  </div>
                  {debugInfo.lastResponse.error && (
                    <div className={`${styles.debugItem} ${styles.error}`}>
                      <strong>Error:</strong> {debugInfo.lastResponse.error}
                    </div>
                  )}
                  <details className={styles.debugDetails}>
                    <summary>Full Response (Click to expand)</summary>
                    <pre className={styles.debugJson}>
                      {JSON.stringify(debugInfo.lastResponse.fullResponse, null, 2)}
                    </pre>
                  </details>
                </div>
              </div>
            )}

            {debugInfo.lastError && (
              <div className={styles.debugSection}>
                <h5>💥 Last Error</h5>
                <div className={styles.debugData}>
                  <div className={`${styles.debugItem} ${styles.error}`}>
                    <strong>Error Type:</strong> {debugInfo.lastError.type}
                  </div>
                  <div className={`${styles.debugItem} ${styles.error}`}>
                    <strong>Message:</strong> {debugInfo.lastError.message}
                  </div>
                  <div className={styles.debugItem}>
                    <strong>Timestamp:</strong> {debugInfo.lastError.timestamp}
                  </div>
                  {debugInfo.lastError.errorType && (
                    <div className={styles.debugItem}>
                      <strong>Exception Type:</strong> {debugInfo.lastError.errorType}
                    </div>
                  )}
                  <details className={styles.debugDetails}>
                    <summary>Full Error (Click to expand)</summary>
                    <pre className={styles.debugJson}>
                      {JSON.stringify(debugInfo.lastError.fullError, null, 2)}
                    </pre>
                  </details>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Parsed Intent Display */}
      {parsedIntent && (
        <ParsedIntentDisplay
          intent={parsedIntent}
          onEdit={handleIntentEdit}
          onConfirm={handleIntentConfirm}
          onCancel={handleIntentCancel}
        />
      )}
    </div>
  );
};

export default NaturalLanguageInput;