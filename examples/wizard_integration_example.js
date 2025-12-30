/**
 * Connection Wizard Integration Example
 * 
 * This example demonstrates complete integration with the Connection Wizard API
 * for frontend applications using vanilla JavaScript.
 */

class ConnectionWizardClient {
  constructor(baseUrl = 'http://localhost:3010/wizard') {
    this.baseUrl = baseUrl;
    this.sessionId = null;
    this.currentSuggestions = [];
    this.connections = [];
  }

  /**
   * Initialize a new wizard session
   * @param {Array} bomData - Array of component objects
   * @param {string} mode - Wizard mode: AI_ASSISTED, MANUAL, or SKIP
   * @param {string} projectName - Optional project name
   * @returns {Promise} Session initialization result
   */
  async initialize(bomData, mode = 'AI_ASSISTED', projectName = null) {
    console.log(`🚀 Initializing wizard with ${bomData.length} components in ${mode} mode`);
    
    try {
      const response = await fetch(`${this.baseUrl}/initialize`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          bom_data: bomData,
          mode: mode,
          project_name: projectName
        })
      });

      if (!response.ok) {
        throw new Error(`Initialization failed: ${response.statusText}`);
      }

      const data = await response.json();
      
      if (data.success) {
        this.sessionId = data.session_id;
        console.log(`✅ Session created: ${this.sessionId}`);
        
        // Store initial suggestions if provided
        if (data.initial_suggestions && data.initial_suggestions.length > 0) {
          this.currentSuggestions = data.initial_suggestions;
          console.log(`💡 Received ${data.initial_suggestions.length} initial suggestions`);
        }
        
        return data;
      } else {
        throw new Error(`Initialization failed: ${data.message}`);
      }
    } catch (error) {
      console.error('❌ Wizard initialization failed:', error);
      throw error;
    }
  }

  /**
   * Parse natural language input into connection intent
   * @param {string} text - Natural language description
   * @returns {Promise} Parsed intent result
   */
  async parseNaturalLanguage(text) {
    if (!this.sessionId) {
      throw new Error('No active session. Initialize wizard first.');
    }

    console.log(`🧠 Parsing: "${text}"`);
    
    try {
      const response = await fetch(`${this.baseUrl}/parse-nl`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: this.sessionId,
          text: text
        })
      });

      const data = await response.json();
      
      if (data.success && data.confidence > 0.7) {
        console.log(`✅ Parsed with high confidence (${data.confidence.toFixed(2)}): ${data.intent.action}`);
        return data;
      } else if (data.success && data.confidence > 0.4) {
        console.log(`⚠️ Parsed with medium confidence (${data.confidence.toFixed(2)}), may need clarification`);
        return data;
      } else {
        console.log(`❌ Low confidence parsing (${data.confidence.toFixed(2)}), suggestions:`, data.suggestions);
        return data;
      }
    } catch (error) {
      console.error('❌ Natural language parsing failed:', error);
      throw error;
    }
  }

  /**
   * Get AI-generated connection suggestions
   * @param {string} intentId - Optional intent ID from natural language parsing
   * @param {number} limit - Maximum number of suggestions to return
   * @returns {Promise} AI suggestions result
   */
  async getSuggestions(intentId = null, limit = 10) {
    if (!this.sessionId) {
      throw new Error('No active session. Initialize wizard first.');
    }

    console.log(`🤖 Getting AI suggestions (limit: ${limit})`);
    
    try {
      const response = await fetch(`${this.baseUrl}/suggest`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: this.sessionId,
          user_intent_id: intentId,
          limit: limit
        })
      });

      const data = await response.json();
      
      if (data.success) {
        this.currentSuggestions = data.suggestions;
        console.log(`✅ Received ${data.suggestion_count} suggestions (AI available: ${data.ai_available})`);
        
        // Log suggestion categories
        const categories = Object.keys(data.categories);
        if (categories.length > 0) {
          console.log(`📊 Categories: ${categories.join(', ')}`);
        }
        
        return data;
      } else {
        throw new Error(`Suggestions failed: ${data.message}`);
      }
    } catch (error) {
      console.error('❌ Failed to get suggestions:', error);
      throw error;
    }
  }

  /**
   * Add a connection to the session
   * @param {Object} connection - Connection object
   * @param {boolean} validate - Whether to validate immediately
   * @returns {Promise} Add connection result
   */
  async addConnection(connection, validate = true) {
    if (!this.sessionId) {
      throw new Error('No active session. Initialize wizard first.');
    }

    console.log(`➕ Adding connection: ${connection.net_name}`);
    
    try {
      const response = await fetch(`${this.baseUrl}/add-connection`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: this.sessionId,
          connection: connection,
          validate_immediately: validate
        })
      });

      const data = await response.json();
      
      if (data.success) {
        this.connections.push({ ...connection, id: data.connection_id });
        console.log(`✅ Connection added: ${data.connection_id}`);
        
        // Handle validation results
        if (validate && data.validation_result) {
          this.handleValidationResult(data.validation_result);
        }
        
        return data;
      } else {
        throw new Error(`Add connection failed: ${data.message}`);
      }
    } catch (error) {
      console.error('❌ Failed to add connection:', error);
      throw error;
    }
  }

  /**
   * Apply a suggestion as a connection
   * @param {Object} suggestion - Suggestion object from AI
   * @returns {Promise} Add connection result
   */
  async applySuggestion(suggestion) {
    console.log(`⚡ Applying suggestion: ${suggestion.net_name} (confidence: ${suggestion.confidence.toFixed(2)})`);
    
    return await this.addConnection(suggestion.connection, true);
  }

  /**
   * Validate all connections in the session
   * @returns {Promise} Validation result
   */
  async validateConnections() {
    if (!this.sessionId) {
      throw new Error('No active session. Initialize wizard first.');
    }

    console.log('🔍 Validating all connections...');
    
    try {
      const response = await fetch(`${this.baseUrl}/validate?session_id=${this.sessionId}`, {
        method: 'POST'
      });

      const data = await response.json();
      
      if (data.success) {
        console.log(`✅ Validation complete: ${data.error_count} errors, ${data.warning_count} warnings`);
        this.handleValidationResult(data);
        return data;
      } else {
        throw new Error(`Validation failed: ${data.message}`);
      }
    } catch (error) {
      console.error('❌ Validation failed:', error);
      throw error;
    }
  }

  /**
   * Finalize connections and complete the wizard
   * @returns {Promise} Finalization result with all connections
   */
  async finalize() {
    if (!this.sessionId) {
      throw new Error('No active session. Initialize wizard first.');
    }

    console.log('🏁 Finalizing wizard session...');
    
    try {
      // Validate first
      const validation = await this.validateConnections();
      
      if (validation.error_count > 0) {
        console.warn('⚠️ Validation errors present, finalization may fail');
      }

      const response = await fetch(`${this.baseUrl}/finalize?session_id=${this.sessionId}`, {
        method: 'POST'
      });

      const data = await response.json();
      
      if (data.success) {
        console.log(`🎉 Wizard finalized: ${data.connection_count} connections, ${data.net_count} nets`);
        console.log(`📊 Components: ${data.component_count}, Validation passed: ${data.validation_passed}`);
        
        this.connections = data.connections;
        return data;
      } else {
        throw new Error(`Finalization failed: ${data.message}`);
      }
    } catch (error) {
      console.error('❌ Finalization failed:', error);
      throw error;
    }
  }

  /**
   * Skip the wizard and return components only
   * @param {Array} bomData - Component data
   * @param {string} projectName - Optional project name
   * @returns {Promise} Skip result
   */
  async skip(bomData, projectName = null) {
    console.log(`⏭️ Skipping wizard for ${bomData.length} components`);
    
    try {
      const response = await fetch(`${this.baseUrl}/skip`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          bom_data: bomData,
          project_name: projectName
        })
      });

      const data = await response.json();
      
      if (data.success) {
        console.log(`✅ Wizard skipped: ${data.component_count} components processed`);
        return data;
      } else {
        throw new Error(`Skip failed: ${data.message}`);
      }
    } catch (error) {
      console.error('❌ Skip wizard failed:', error);
      throw error;
    }
  }

  /**
   * Get current session status
   * @returns {Promise} Session status
   */
  async getSessionStatus() {
    if (!this.sessionId) {
      throw new Error('No active session. Initialize wizard first.');
    }

    try {
      const response = await fetch(`${this.baseUrl}/session/${this.sessionId}`);
      const data = await response.json();
      
      if (data.exists && !data.is_expired) {
        console.log(`📊 Session status: ${(data.progress * 100).toFixed(1)}% complete, ${data.connection_count} connections`);
      } else {
        console.warn('⚠️ Session expired or not found');
      }
      
      return data;
    } catch (error) {
      console.error('❌ Failed to get session status:', error);
      throw error;
    }
  }

  /**
   * Handle validation results and display issues
   * @param {Object} validationResult - Validation result object
   */
  handleValidationResult(validationResult) {
    if (validationResult.error_count > 0) {
      console.error(`❌ ${validationResult.error_count} validation errors:`);
      validationResult.issues
        .filter(issue => issue.status === 'error')
        .forEach(error => console.error(`  • ${error.message} (${error.rule_id})`));
    }

    if (validationResult.warning_count > 0) {
      console.warn(`⚠️ ${validationResult.warning_count} validation warnings:`);
      validationResult.issues
        .filter(issue => issue.status === 'warning')
        .forEach(warning => console.warn(`  • ${warning.message} (${warning.rule_id})`));
    }

    if (validationResult.suggestions && validationResult.suggestions.length > 0) {
      console.log('💡 Validation suggestions:');
      validationResult.suggestions.forEach(suggestion => console.log(`  • ${suggestion}`));
    }
  }

  /**
   * Display current suggestions in a readable format
   */
  displaySuggestions() {
    if (this.currentSuggestions.length === 0) {
      console.log('No suggestions available');
      return;
    }

    console.log(`📋 Current Suggestions (${this.currentSuggestions.length}):`);
    this.currentSuggestions.forEach((suggestion, index) => {
      console.log(`\n${index + 1}. ${suggestion.net_name} (confidence: ${suggestion.confidence.toFixed(2)})`);
      console.log(`   Pattern: ${suggestion.circuit_pattern}`);
      console.log(`   Reasoning: ${suggestion.reasoning}`);
      console.log(`   From: ${suggestion.connection.from_pin.component_ref}:${suggestion.connection.from_pin.pin_id}`);
      console.log(`   To: ${suggestion.connection.to_pins.map(pin => `${pin.component_ref}:${pin.pin_id}`).join(', ')}`);
    });
  }
}

// Example usage
async function runWizardExample() {
  // Sample BOM data
  const bomData = [
    { reference: 'U1', value: 'ATmega328P', description: 'Microcontroller', footprint: 'QFP-32' },
    { reference: 'R1', value: '220R', description: 'Resistor', footprint: 'R_0805' },
    { reference: 'D1', value: 'Red LED', description: 'LED', footprint: 'LED_0805' },
    { reference: 'C1', value: '100nF', description: 'Capacitor', footprint: 'C_0805' },
    { reference: 'R2', value: '4.7k', description: 'Pull-up Resistor', footprint: 'R_0805' },
    { reference: 'U2', value: 'MPU6050', description: 'IMU Sensor', footprint: 'QFN-24' }
  ];

  try {
    const wizard = new ConnectionWizardClient();

    // 1. Initialize wizard
    console.log('\n=== 1. INITIALIZATION ===');
    const session = await wizard.initialize(bomData, 'AI_ASSISTED', 'Arduino LED & Sensor Project');

    // 2. Parse natural language requests
    console.log('\n=== 2. NATURAL LANGUAGE PARSING ===');
    const nlResult1 = await wizard.parseNaturalLanguage(
      'Connect LED D1 to pin 5 of microcontroller U1 through current limiting resistor R1'
    );

    const nlResult2 = await wizard.parseNaturalLanguage(
      'Set up I2C communication between U1 and sensor U2 with pull-up resistor R2'
    );

    // 3. Get AI suggestions
    console.log('\n=== 3. AI SUGGESTIONS ===');
    const suggestions1 = await wizard.getSuggestions(nlResult1.intent?.intent_id, 5);
    const suggestions2 = await wizard.getSuggestions(nlResult2.intent?.intent_id, 5);

    wizard.displaySuggestions();

    // 4. Apply high-confidence suggestions automatically
    console.log('\n=== 4. APPLYING SUGGESTIONS ===');
    for (const suggestion of wizard.currentSuggestions) {
      if (suggestion.confidence > 0.8) {
        await wizard.applySuggestion(suggestion);
      }
    }

    // 5. Add a manual connection
    console.log('\n=== 5. MANUAL CONNECTION ===');
    const manualConnection = {
      net_name: 'VCC_3V3',
      from_pin: { component_ref: 'U1', pin_id: 'VCC', pin_name: 'VCC' },
      to_pins: [
        { component_ref: 'U2', pin_id: 'VCC', pin_name: 'VCC' },
        { component_ref: 'C1', pin_id: 'positive', pin_name: '+' }
      ],
      category: 'power',
      voltage_level: 3.3,
      current_rating: 0.5,
      description: '3.3V power distribution'
    };

    await wizard.addConnection(manualConnection);

    // 6. Validate all connections
    console.log('\n=== 6. VALIDATION ===');
    const validation = await wizard.validateConnections();

    // 7. Check session status
    console.log('\n=== 7. SESSION STATUS ===');
    const status = await wizard.getSessionStatus();

    // 8. Finalize wizard
    console.log('\n=== 8. FINALIZATION ===');
    const finalResult = await wizard.finalize();

    console.log('\n🎉 Wizard workflow completed successfully!');
    console.log(`Final result: ${finalResult.connection_count} connections in ${finalResult.net_count} nets`);

    return finalResult;

  } catch (error) {
    console.error('\n💥 Wizard workflow failed:', error.message);
    
    // Demonstrate skip workflow as fallback
    console.log('\n🔄 Falling back to skip workflow...');
    try {
      const wizard = new ConnectionWizardClient();
      const skipResult = await wizard.skip(bomData, 'Fallback Project');
      console.log('✅ Skip workflow completed');
      return skipResult;
    } catch (skipError) {
      console.error('💥 Skip workflow also failed:', skipError.message);
      throw skipError;
    }
  }
}

// Demonstration of error handling patterns
async function demonstrateErrorHandling() {
  console.log('\n=== ERROR HANDLING DEMONSTRATION ===');
  
  const wizard = new ConnectionWizardClient();
  
  try {
    // This will fail - no session initialized
    await wizard.getSuggestions();
  } catch (error) {
    console.log('✅ Caught expected error:', error.message);
  }
  
  try {
    // This will fail - invalid session ID
    wizard.sessionId = 'invalid_session_123';
    await wizard.getSuggestions();
  } catch (error) {
    console.log('✅ Caught session error:', error.message);
  }
  
  try {
    // This will succeed - valid session
    wizard.sessionId = null;
    await wizard.initialize([
      { reference: 'R1', value: '100R', description: 'Test resistor' }
    ], 'MANUAL');
    
    const suggestions = await wizard.getSuggestions();
    console.log('✅ Valid session worked correctly');
  } catch (error) {
    console.log('❌ Unexpected error:', error.message);
  }
}

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
  module.exports = {
    ConnectionWizardClient,
    runWizardExample,
    demonstrateErrorHandling
  };
}

// Auto-run example if this file is executed directly
if (typeof window === 'undefined' && require.main === module) {
  runWizardExample()
    .then(() => demonstrateErrorHandling())
    .then(() => {
      console.log('\n✅ All examples completed successfully!');
      process.exit(0);
    })
    .catch(error => {
      console.error('\n💥 Example failed:', error);
      process.exit(1);
    });
}