/**
 * Connection Wizard API Hook - Complete backend communication management
 * 
 * Provides comprehensive API integration for the Connection Wizard including
 * session management, connection operations, AI suggestions, validation, and finalization.
 */

import { useState, useEffect, useCallback, useRef, useMemo } from 'react';
import axios, { AxiosError } from 'axios';
import type {
  ComponentData,
  Connection,
  ConnectionSuggestion,
  ValidationIssue,
  ValidationResult,
  ParsedIntent,
  NaturalLanguageResult,
  WizardSession,
  WizardInitResponse,
  SuggestionsResponse,
  AddConnectionResponse,
  FinalizeResponse,
  SessionRefreshResponse,
  WizardHistoryAction,
  ConnectionCategory,
  ValidationSeverity
} from '../components/ConnectionWizard/ConnectionWizard.types';

// API Configuration
const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:3010';
const WIZARD_API_BASE = `${API_BASE_URL}/api/v1/wizard`;

// API Endpoints
const WIZARD_ENDPOINTS = {
  // ✅ PRODUCTION READY: Enhanced two-step workflow endpoint
  ENHANCE: (sessionId: string) => `${WIZARD_API_BASE}/enhance/${sessionId}`,

  // Legacy endpoints (maintained for compatibility)
  INIT: `${WIZARD_API_BASE}/initialize`,
  SESSION: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}`,
  CONNECTIONS: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/connections`,
  CONNECTION: (sessionId: string, connectionId: string) =>
    `${WIZARD_API_BASE}/session/${sessionId}/connections/${connectionId}`,
  SUGGESTIONS: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/suggestions`,
  NATURAL_LANGUAGE: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/parse`,
  VALIDATE: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/validate`,
  QUICK_FIX: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/quickfix`,
  FINALIZE: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/finalize`,
  EXPORT: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/export`,
  IMPORT: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/import`,
  UNDO: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/undo`,
  REDO: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/redo`,
  STATISTICS: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/stats`,
  REFRESH: (sessionId: string) => `${WIZARD_API_BASE}/session/${sessionId}/refresh`
};

// Request configuration
const REQUEST_CONFIG = {
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json'
  }
};

// Hook configuration interfaces
interface WizardConfig {
  autoSave?: boolean;
  saveInterval?: number; // milliseconds
  maxRetries?: number;
  retryDelay?: number; // milliseconds
  enableCache?: boolean;
  debugMode?: boolean;
}

interface WizardState {
  sessionId: string | null;
  session: WizardSession | null;
  components: ComponentData[];
  connections: Connection[];
  suggestions: ConnectionSuggestion[];
  validationResults: ValidationIssue[];
  isInitializing: boolean;
  isLoading: boolean;
  isValidating: boolean;
  isFinalizing: boolean;
  error: string | null;
  lastError: Error | null;
  operationHistory: OperationHistoryEntry[];
  historyIndex: number;
  statistics: WizardStatistics | null;
  sessionExpirationWarning: {
    show: boolean;
    hoursUntilExpiry: number;
    message: string;
  };
}

interface OperationHistoryEntry {
  id: string;
  type: 'add' | 'modify' | 'delete' | 'bulk' | 'suggestion' | 'natural_language' | 'session_refresh';
  timestamp: Date;
  description: string;
  data: any;
  undoable: boolean;
}

interface WizardStatistics {
  totalConnections: number;
  validConnections: number;
  invalidConnections: number;
  suggestionsUsed: number;
  suggestionsRejected: number;
  naturalLanguageQueries: number;
  validationRuns: number;
  averageConfidence: number;
  timeSpent: number; // milliseconds
  lastActivity: Date;
}

interface RetryOptions {
  maxRetries?: number;
  retryDelay?: number;
  exponentialBackoff?: boolean;
}

// Default configuration
const DEFAULT_CONFIG: WizardConfig = {
  autoSave: true,
  saveInterval: 30000, // 30 seconds
  maxRetries: 3,
  retryDelay: 1000, // 1 second
  enableCache: true,
  debugMode: false
};

// Initial state
const INITIAL_STATE: WizardState = {
  sessionId: null,
  session: null,
  components: [],
  connections: [],
  suggestions: [],
  validationResults: [],
  isInitializing: false,
  isLoading: false,
  isValidating: false,
  isFinalizing: false,
  error: null,
  lastError: null,
  operationHistory: [],
  historyIndex: -1,
  statistics: null,
  sessionExpirationWarning: {
    show: false,
    hoursUntilExpiry: 6,
    message: ''
  }
};

// Utility functions
const generateId = () => Math.random().toString(36).substring(2) + Date.now().toString(36);

const createHistoryEntry = (
  type: OperationHistoryEntry['type'],
  description: string,
  data: any,
  undoable: boolean = true
): OperationHistoryEntry => ({
  id: generateId(),
  type,
  timestamp: new Date(),
  description,
  data,
  undoable
});

const getErrorMessage = (error: unknown): string => {
  if (error instanceof AxiosError) {
    return error.response?.data?.message || error.message || 'API request failed';
  }
  if (error instanceof Error) {
    return error.message;
  }
  return String(error);
};

// Main hook implementation
export const useConnectionWizard = (config: WizardConfig = {}) => {
  const mergedConfig = useMemo(() => ({ ...DEFAULT_CONFIG, ...config }), [config]);
  const [state, setState] = useState<WizardState>(INITIAL_STATE);
  
  // Refs for cleanup and persistence
  const autoSaveInterval = useRef<NodeJS.Timeout | null>(null);
  const abortController = useRef<AbortController | null>(null);
  const sessionStartTime = useRef<Date | null>(null);

  // Debug logging
  const log = useCallback((message: string, data?: any) => {
    if (mergedConfig.debugMode) {
      console.log(`[useConnectionWizard] ${message}`, data || '');
    }
  }, [mergedConfig.debugMode]);

  // Enhanced error handling with detailed validation error parsing
  const handleError = useCallback((error: unknown, context: string) => {
    let errorMessage = getErrorMessage(error);
    let errorDetails = null;
    
    // Enhanced error analysis
    if (error instanceof AxiosError) {
      log(`Detailed ${context} error analysis:`, {
        status: error.response?.status,
        statusText: error.response?.statusText,
        responseData: error.response?.data,
        requestConfig: {
          url: error.config?.url,
          method: error.config?.method,
          data: error.config?.data ? JSON.parse(error.config.data) : null
        }
      });
      
      // Enhanced handling for 422 Unprocessable Entity with detailed validation errors
      if (error.response?.status === 422) {
        const responseData = error.response?.data;
        
        // Check for our enhanced backend validation error format
        if (responseData && responseData.error_type === 'validation_error' && responseData.field_errors) {
          log('Enhanced 422 Validation Error Details:', responseData);
          
          // Format the detailed validation error message
          const fieldErrors = responseData.field_errors.slice(0, 3); // Show first 3 errors
          const fieldErrorMessages = fieldErrors.map((err: any) => 
            `${err.field}: ${err.message}${err.suggestion ? ` (${err.suggestion})` : ''}`
          );
          
          errorMessage = `Validation failed: ${fieldErrorMessages.join(', ')}`;
          if (responseData.field_errors.length > 3) {
            errorMessage += ` and ${responseData.field_errors.length - 3} more errors`;
          }
          
          if (responseData.suggestion) {
            errorMessage += `\n\nSuggestion: ${responseData.suggestion}`;
          }
          
          errorDetails = responseData;
        } else if (responseData?.detail && typeof responseData.detail === 'object') {
          // Handle nested validation error details
          const message = responseData.detail.message || 'Validation failed';
          const suggestion = responseData.detail.suggestion || 'Please check your data format';
          errorMessage = `${message}\n\nSuggestion: ${suggestion}`;
          errorDetails = responseData.detail;
          log('Nested 422 Validation Error Details:', responseData.detail);
        } else {
          // Fallback for standard validation errors
          const validationErrors = responseData?.detail || 'Unknown validation error';
          errorMessage = typeof validationErrors === 'string' ? validationErrors : JSON.stringify(validationErrors);
          log('Standard 422 Validation Error Details:', validationErrors);
        }
      } else if (error.response?.status === 404) {
        errorMessage = 'Session expired or not found. Please restart the wizard.';
      } else if (error.response?.status === 408) {
        errorMessage = 'Session timeout. Please restart the wizard.';
      } else if (error.response && error.response.status >= 500) {
        errorMessage = 'Server error occurred. Please try again or contact support.';
      }
    } else {
      log(`Error in ${context}:`, errorMessage);
    }
    
    setState(prev => ({
      ...prev,
      error: errorMessage,
      lastError: error instanceof Error ? error : new Error(errorMessage),
      isLoading: false,
      isInitializing: false,
      isValidating: false,
      isFinalizing: false
    }));
  }, [log]);

  // Retry logic with exponential backoff
  const retryOperation = useCallback(async <T>(
    operation: () => Promise<T>,
    options: RetryOptions = {}
  ): Promise<T> => {
    const { maxRetries = mergedConfig.maxRetries!, retryDelay = mergedConfig.retryDelay!, exponentialBackoff = true } = options;
    
    let lastError: Error;
    
    for (let attempt = 0; attempt <= maxRetries; attempt++) {
      try {
        return await operation();
      } catch (error) {
        lastError = error instanceof Error ? error : new Error(String(error));
        log(`Attempt ${attempt + 1} failed:`, lastError.message);
        
        if (attempt < maxRetries) {
          const delay = exponentialBackoff ? retryDelay * Math.pow(2, attempt) : retryDelay;
          await new Promise(resolve => setTimeout(resolve, delay));
        }
      }
    }
    
    throw lastError!;
  }, [mergedConfig.maxRetries, mergedConfig.retryDelay, log]);

  // Update operation history
  const addToHistory = useCallback((entry: OperationHistoryEntry) => {
    setState(prev => {
      const newHistory = prev.operationHistory.slice(0, prev.historyIndex + 1);
      newHistory.push(entry);
      
      // Keep only last 100 operations
      if (newHistory.length > 100) {
        newHistory.shift();
      }
      
      return {
        ...prev,
        operationHistory: newHistory,
        historyIndex: newHistory.length - 1
      };
    });
  }, []);

  // Clear error state
  const clearError = useCallback(() => {
    setState(prev => ({ ...prev, error: null, lastError: null }));
  }, []);

  // =============================================================================
  // SESSION MANAGEMENT
  // =============================================================================

  // Initialize wizard session
  const initializeWizard = useCallback(async (
    components: ComponentData[],
    mode: string = 'ai_assisted',
    sessionConfig?: Partial<WizardSession>
  ): Promise<WizardInitResponse> => {
    const requestPayload = {
      bom_data: components,
      mode,
      project_name: sessionConfig?.project_name,
      preferences: sessionConfig?.metadata,
      validation_rules: []
    };
    
    log('Initializing wizard session', { 
      componentCount: components.length, 
      mode, 
      endpoint: WIZARD_ENDPOINTS.INIT,
      payload: requestPayload 
    });
    
    setState(prev => ({ ...prev, isInitializing: true, error: null }));
    
    try {
      const response = await retryOperation(async () => {
        return axios.post<WizardInitResponse>(WIZARD_ENDPOINTS.INIT, requestPayload, REQUEST_CONFIG);
      });

      const initData = response.data;
      sessionStartTime.current = new Date();
      
      setState(prev => ({
        ...prev,
        sessionId: initData.session_id,
        session: initData.session || null,
        components: initData.components || components,
        connections: initData.initial_connections || [],
        suggestions: initData.suggestions || [],
        isInitializing: false,
        statistics: {
          totalConnections: 0,
          validConnections: 0,
          invalidConnections: 0,
          suggestionsUsed: 0,
          suggestionsRejected: 0,
          naturalLanguageQueries: 0,
          validationRuns: 0,
          averageConfidence: 0,
          timeSpent: 0,
          lastActivity: new Date()
        }
      }));

      addToHistory(createHistoryEntry(
        'add',
        `Wizard session initialized with ${components.length} components`,
        { components, mode, sessionId: initData.session_id },
        false
      ));

      log('Wizard initialized successfully', { sessionId: initData.session_id });
      return initData;
    } catch (error) {
      handleError(error, 'initializeWizard');
      throw error;
    }
  }, [retryOperation, handleError, addToHistory, log]);

  // Refresh session to extend its lifetime
  const refreshSession = useCallback(async (): Promise<SessionRefreshResponse | null> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    log('Refreshing session', { sessionId: state.sessionId });

    try {
      const response = await retryOperation(async () => {
        return axios.post<SessionRefreshResponse>(WIZARD_ENDPOINTS.REFRESH(state.sessionId!), {}, REQUEST_CONFIG);
      });

      const refreshResult = response.data;
      
      // Update session state with new expiration info
      setState(prev => ({
        ...prev,
        session: prev.session ? {
          ...prev.session,
          created_at: refreshResult.refresh_timestamp
        } : prev.session
      }));

      addToHistory({
        id: `session_refresh_${Date.now()}`,
        type: 'session_refresh',
        timestamp: new Date(),
        description: `Session refreshed - extended by ${refreshResult.extended_by_hours} hours`,
        data: refreshResult,
        undoable: false
      });

      log('Session refreshed successfully', refreshResult);
      return refreshResult;
    } catch (error) {
      handleError(error, 'refreshSession');
      return null;
    }
  }, [state.sessionId, retryOperation, handleError, addToHistory, log]);

  // Get session status
  const getSessionStatus = useCallback(async (): Promise<WizardSession | null> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    log('Getting session status', { sessionId: state.sessionId });

    try {
      const response = await retryOperation(async () => {
        return axios.get<WizardSession>(WIZARD_ENDPOINTS.SESSION(state.sessionId!), REQUEST_CONFIG);
      });

      const session = response.data;
      setState(prev => ({ ...prev, session }));
      
      return session;
    } catch (error) {
      handleError(error, 'getSessionStatus');
      return null;
    }
  }, [state.sessionId, retryOperation, handleError, log]);

  // Clean up session
  const cleanupSession = useCallback(async () => {
    if (!state.sessionId) return;

    log('Cleaning up session', { sessionId: state.sessionId });

    try {
      await axios.delete(WIZARD_ENDPOINTS.SESSION(state.sessionId), REQUEST_CONFIG);
      
      setState(INITIAL_STATE);
      sessionStartTime.current = null;
      
      // Clear auto-save interval
      if (autoSaveInterval.current) {
        clearInterval(autoSaveInterval.current);
        autoSaveInterval.current = null;
      }
    } catch (error) {
      log('Failed to cleanup session:', getErrorMessage(error));
    }
  }, [state.sessionId, log]);

  // =============================================================================
  // ENHANCED WORKFLOW (PRODUCTION READY)
  // =============================================================================

  /**
   * Enhanced two-step workflow: Enhance base schematic with user connections
   * This is the RECOMMENDED approach that preserves ALL components (verified 20/20)
   *
   * @param sessionId - Wizard session ID from Step 1 (BOM upload with enable_wizard=true)
   * @param userConnections - Natural language connection instructions
   * @param model - LLM model to use (default: gpt-oss:120b)
   * @returns Enhanced schematic with all components preserved + user connections
   */
  const enhanceBaseSchematic = useCallback(async (
    sessionId: string,
    userConnections: string,
    model: string = 'gpt-oss:120b'
  ): Promise<any> => {
    log('Enhancing base schematic with user connections', {
      sessionId,
      userConnectionsLength: userConnections.length,
      model
    });

    setState(prev => ({ ...prev, isLoading: true, error: null }));

    try {
      const response = await retryOperation(async () => {
        return axios.post(
          WIZARD_ENDPOINTS.ENHANCE(sessionId),
          {
            user_connections: userConnections,
            model: model
          },
          REQUEST_CONFIG
        );
      });

      const enhancedData = response.data;

      setState(prev => ({
        ...prev,
        isLoading: false
      }));

      addToHistory(createHistoryEntry(
        'add',
        `Enhanced base schematic with user connections using ${model}`,
        { sessionId, userConnections, model, result: enhancedData },
        false
      ));

      log('Base schematic enhanced successfully', {
        sessionId,
        componentCount: enhancedData.component_count,
        connectionCount: enhancedData.connection_count
      });

      return enhancedData;
    } catch (error) {
      handleError(error, 'enhanceBaseSchematic');
      throw error;
    }
  }, [retryOperation, handleError, addToHistory, log]);

  // =============================================================================
  // CONNECTION MANAGEMENT
  // =============================================================================

  // Add single connection
  const addConnection = useCallback(async (connection: Omit<Connection, 'id'>): Promise<Connection> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    log('Adding connection', connection);
    setState(prev => ({ ...prev, isLoading: true }));

    try {
      const response = await retryOperation(async () => {
        return axios.post<AddConnectionResponse>(
          WIZARD_ENDPOINTS.CONNECTIONS(state.sessionId!),
          connection,
          REQUEST_CONFIG
        );
      });

      const newConnection = response.data.connection;
      
      if (newConnection) {
        setState(prev => ({
          ...prev,
          connections: [...prev.connections, newConnection],
          isLoading: false,
          statistics: prev.statistics ? {
            ...prev.statistics,
            totalConnections: prev.statistics.totalConnections + 1,
            lastActivity: new Date()
          } : null
        }));

        addToHistory(createHistoryEntry(
          'add',
          `Added connection: ${newConnection.net_name}`,
          { connection: newConnection }
        ));

        log('Connection added successfully', { connectionId: newConnection.id });
        return newConnection;
      } else {
        setState(prev => ({ ...prev, isLoading: false }));
        throw new Error('No connection data received from server');
      }
    } catch (error) {
      handleError(error, 'addConnection');
      throw error;
    }
  }, [state.sessionId, retryOperation, handleError, addToHistory, log]);

  // Remove connection by ID
  const removeConnection = useCallback(async (connectionId: string): Promise<void> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    const connectionToRemove = state.connections.find(conn => conn.id === connectionId);
    if (!connectionToRemove) {
      throw new Error('Connection not found');
    }

    log('Removing connection', { connectionId });
    setState(prev => ({ ...prev, isLoading: true }));

    try {
      await retryOperation(async () => {
        return axios.delete(
          WIZARD_ENDPOINTS.CONNECTION(state.sessionId!, connectionId),
          REQUEST_CONFIG
        );
      });

      setState(prev => ({
        ...prev,
        connections: prev.connections.filter(conn => conn.id !== connectionId),
        isLoading: false,
        statistics: prev.statistics ? {
          ...prev.statistics,
          totalConnections: Math.max(0, prev.statistics.totalConnections - 1),
          lastActivity: new Date()
        } : null
      }));

      addToHistory(createHistoryEntry(
        'delete',
        `Removed connection: ${connectionToRemove.net_name}`,
        { connection: connectionToRemove }
      ));

      log('Connection removed successfully', { connectionId });
    } catch (error) {
      handleError(error, 'removeConnection');
      throw error;
    }
  }, [state.sessionId, state.connections, retryOperation, handleError, addToHistory, log]);

  // Modify existing connection
  const modifyConnection = useCallback(async (
    connectionId: string,
    updates: Partial<Connection>
  ): Promise<Connection> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    const existingConnection = state.connections.find(conn => conn.id === connectionId);
    if (!existingConnection) {
      throw new Error('Connection not found');
    }

    log('Modifying connection', { connectionId, updates });
    setState(prev => ({ ...prev, isLoading: true }));

    try {
      const response = await retryOperation(async () => {
        return axios.put<AddConnectionResponse>(
          WIZARD_ENDPOINTS.CONNECTION(state.sessionId!, connectionId),
          updates,
          REQUEST_CONFIG
        );
      });

      const updatedConnection = response.data.connection;
      
      if (updatedConnection) {
        setState(prev => ({
          ...prev,
          connections: prev.connections.map(conn =>
            conn.id === connectionId ? updatedConnection : conn
          ),
          isLoading: false,
          statistics: prev.statistics ? {
            ...prev.statistics,
            lastActivity: new Date()
          } : null
        }));

        addToHistory(createHistoryEntry(
          'modify',
          `Modified connection: ${updatedConnection.net_name}`,
          { before: existingConnection, after: updatedConnection }
        ));

        log('Connection modified successfully', { connectionId });
        return updatedConnection;
      } else {
        setState(prev => ({ ...prev, isLoading: false }));
        throw new Error('No updated connection data received from server');
      }
    } catch (error) {
      handleError(error, 'modifyConnection');
      throw error;
    }
  }, [state.sessionId, state.connections, retryOperation, handleError, addToHistory, log]);

  // Clear all connections
  const clearAllConnections = useCallback(async (): Promise<void> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    const connectionCount = state.connections.length;
    if (connectionCount === 0) return;

    log('Clearing all connections', { count: connectionCount });
    setState(prev => ({ ...prev, isLoading: true }));

    try {
      await retryOperation(async () => {
        return axios.delete(WIZARD_ENDPOINTS.CONNECTIONS(state.sessionId!), REQUEST_CONFIG);
      });

      const clearedConnections = [...state.connections];
      
      setState(prev => ({
        ...prev,
        connections: [],
        isLoading: false,
        statistics: prev.statistics ? {
          ...prev.statistics,
          totalConnections: 0,
          validConnections: 0,
          invalidConnections: 0,
          lastActivity: new Date()
        } : null
      }));

      addToHistory(createHistoryEntry(
        'bulk',
        `Cleared ${connectionCount} connections`,
        { connections: clearedConnections }
      ));

      log('All connections cleared successfully');
    } catch (error) {
      handleError(error, 'clearAllConnections');
      throw error;
    }
  }, [state.sessionId, state.connections, retryOperation, handleError, addToHistory, log]);

  // Bulk operations support
  const bulkAddConnections = useCallback(async (connections: Omit<Connection, 'id'>[]): Promise<Connection[]> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    log('Bulk adding connections', { count: connections.length });
    setState(prev => ({ ...prev, isLoading: true }));

    try {
      const response = await retryOperation(async () => {
        return axios.post<{ connections: Connection[] }>(
          `${WIZARD_ENDPOINTS.CONNECTIONS(state.sessionId!)}/bulk`,
          { connections },
          REQUEST_CONFIG
        );
      });

      const newConnections = response.data.connections;
      
      setState(prev => ({
        ...prev,
        connections: [...prev.connections, ...newConnections],
        isLoading: false,
        statistics: prev.statistics ? {
          ...prev.statistics,
          totalConnections: prev.statistics.totalConnections + newConnections.length,
          lastActivity: new Date()
        } : null
      }));

      addToHistory(createHistoryEntry(
        'bulk',
        `Added ${newConnections.length} connections via bulk operation`,
        { connections: newConnections }
      ));

      log('Bulk connections added successfully', { count: newConnections.length });
      return newConnections;
    } catch (error) {
      handleError(error, 'bulkAddConnections');
      throw error;
    }
  }, [state.sessionId, retryOperation, handleError, addToHistory, log]);

  // =============================================================================
  // AI SUGGESTION HANDLING
  // =============================================================================

  // Fetch AI suggestions
  const fetchSuggestions = useCallback(async (context?: string): Promise<ConnectionSuggestion[]> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    log('Fetching AI suggestions', { context });
    setState(prev => ({ ...prev, isLoading: true }));

    try {
      const response = await retryOperation(async () => {
        return axios.post<SuggestionsResponse>(
          WIZARD_ENDPOINTS.SUGGESTIONS(state.sessionId!),
          { context, current_connections: state.connections },
          REQUEST_CONFIG
        );
      });

      const suggestions = response.data.suggestions;
      
      setState(prev => ({
        ...prev,
        suggestions,
        isLoading: false
      }));

      log('AI suggestions fetched successfully', { count: suggestions.length });
      return suggestions;
    } catch (error) {
      handleError(error, 'fetchSuggestions');
      return [];
    }
  }, [state.sessionId, state.connections, retryOperation, handleError, log]);

  // Apply single suggestion
  const applySuggestion = useCallback(async (suggestionId: string): Promise<Connection | null> => {
    const suggestion = state.suggestions.find(s => s.id === suggestionId);
    if (!suggestion) {
      throw new Error('Suggestion not found');
    }

    log('Applying suggestion', { suggestionId, suggestion });

    try {
      const newConnection = await addConnection(suggestion.connection);
      
      setState(prev => ({
        ...prev,
        suggestions: prev.suggestions.filter(s => s.id !== suggestionId),
        statistics: prev.statistics ? {
          ...prev.statistics,
          suggestionsUsed: prev.statistics.suggestionsUsed + 1,
          averageConfidence: (prev.statistics.averageConfidence * prev.statistics.suggestionsUsed + suggestion.confidence) / (prev.statistics.suggestionsUsed + 1)
        } : null
      }));

      addToHistory(createHistoryEntry(
        'suggestion',
        `Applied AI suggestion: ${suggestion.connection.net_name}`,
        { suggestion, connection: newConnection }
      ));

      log('Suggestion applied successfully', { suggestionId, connectionId: newConnection.id });
      return newConnection;
    } catch (error) {
      handleError(error, 'applySuggestion');
      return null;
    }
  }, [state.suggestions, addConnection, addToHistory, log, handleError]);

  // Apply multiple suggestions
  const applyMultipleSuggestions = useCallback(async (suggestionIds: string[]): Promise<Connection[]> => {
    const suggestions = state.suggestions.filter(s => s.id && suggestionIds.includes(s.id));
    if (suggestions.length === 0) {
      return [];
    }

    log('Applying multiple suggestions', { count: suggestions.length });

    try {
      const connections = suggestions.map(s => s.connection);
      const newConnections = await bulkAddConnections(connections);
      
      setState(prev => ({
        ...prev,
        suggestions: prev.suggestions.filter(s => s.id && !suggestionIds.includes(s.id)),
        statistics: prev.statistics ? {
          ...prev.statistics,
          suggestionsUsed: prev.statistics.suggestionsUsed + suggestions.length
        } : null
      }));

      addToHistory(createHistoryEntry(
        'bulk',
        `Applied ${suggestions.length} AI suggestions`,
        { suggestions, connections: newConnections }
      ));

      log('Multiple suggestions applied successfully', { count: newConnections.length });
      return newConnections;
    } catch (error) {
      handleError(error, 'applyMultipleSuggestions');
      return [];
    }
  }, [state.suggestions, bulkAddConnections, addToHistory, log, handleError]);

  // Reject suggestions
  const rejectSuggestion = useCallback((suggestionId: string) => {
    const suggestion = state.suggestions.find(s => s.id === suggestionId);
    if (!suggestion) return;

    log('Rejecting suggestion', { suggestionId });

    setState(prev => ({
      ...prev,
      suggestions: prev.suggestions.filter(s => s.id !== suggestionId),
      statistics: prev.statistics ? {
        ...prev.statistics,
        suggestionsRejected: prev.statistics.suggestionsRejected + 1
      } : null
    }));

    addToHistory(createHistoryEntry(
      'suggestion',
      `Rejected AI suggestion: ${suggestion.connection.net_name}`,
      { suggestion },
      false
    ));

    log('Suggestion rejected', { suggestionId });
  }, [state.suggestions, addToHistory, log]);

  // =============================================================================
  // NATURAL LANGUAGE PROCESSING
  // =============================================================================

  // Parse natural language text to intent
  const parseNaturalLanguage = useCallback(async (text: string): Promise<NaturalLanguageResult> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    log('Parsing natural language', { text });
    setState(prev => ({ ...prev, isLoading: true }));

    try {
      const response = await retryOperation(async () => {
        return axios.post<NaturalLanguageResult>(
          WIZARD_ENDPOINTS.NATURAL_LANGUAGE(state.sessionId!),
          { text, current_connections: state.connections, components: state.components },
          REQUEST_CONFIG
        );
      });

      const result = response.data;
      
      setState(prev => ({
        ...prev,
        isLoading: false,
        statistics: prev.statistics ? {
          ...prev.statistics,
          naturalLanguageQueries: prev.statistics.naturalLanguageQueries + 1,
          lastActivity: new Date()
        } : null
      }));

      log('Natural language parsed successfully', { intent: result.intent });
      return result;
    } catch (error) {
      handleError(error, 'parseNaturalLanguage');
      throw error;
    }
  }, [state.sessionId, state.connections, state.components, retryOperation, handleError, log]);

  // Apply parsed connections
  const applyParsedConnections = useCallback(async (result: NaturalLanguageResult): Promise<Connection[]> => {
    if (!result.suggested_connections || result.suggested_connections.length === 0) {
      return [];
    }

    log('Applying parsed connections', { count: result.suggested_connections.length });

    try {
      const newConnections = await bulkAddConnections(
        result.suggested_connections?.map(s => s.connection) || []
      );

      addToHistory(createHistoryEntry(
        'natural_language',
        `Applied ${newConnections.length} connections from natural language: "${result.original_text}"`,
        { result, connections: newConnections }
      ));

      log('Parsed connections applied successfully', { count: newConnections.length });
      return newConnections;
    } catch (error) {
      handleError(error, 'applyParsedConnections');
      return [];
    }
  }, [bulkAddConnections, addToHistory, log, handleError]);

  // =============================================================================
  // VALIDATION FUNCTIONS
  // =============================================================================

  // Validate all connections
  const validateConnections = useCallback(async (strictness?: 'relaxed' | 'normal' | 'strict'): Promise<ValidationResult> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    log('Validating connections', { strictness, connectionCount: state.connections.length });
    setState(prev => ({ ...prev, isValidating: true }));

    try {
      const response = await retryOperation(async () => {
        return axios.post<ValidationResult>(
          WIZARD_ENDPOINTS.VALIDATE(state.sessionId!),
          { connections: state.connections, strictness },
          REQUEST_CONFIG
        );
      });

      const result = response.data;
      
      setState(prev => ({
        ...prev,
        validationResults: result.issues,
        isValidating: false,
        statistics: prev.statistics ? {
          ...prev.statistics,
          validationRuns: prev.statistics.validationRuns + 1,
          validConnections: result.valid_connections_count ?? 0,
          invalidConnections: result.invalid_connections_count ?? 0,
          lastActivity: new Date()
        } : null
      }));

      addToHistory(createHistoryEntry(
        'add',
        `Validation completed: ${result.issues.length} issues found`,
        { result },
        false
      ));

      log('Validation completed', { 
        issuesCount: result.issues.length,
        validConnections: result.valid_connections_count 
      });
      return result;
    } catch (error) {
      handleError(error, 'validateConnections');
      throw error;
    }
  }, [state.sessionId, state.connections, retryOperation, handleError, addToHistory, log]);

  // Apply quick fix
  const applyQuickFix = useCallback(async (issueId: string, fixType: string): Promise<void> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    log('Applying quick fix', { issueId, fixType });
    setState(prev => ({ ...prev, isLoading: true }));

    try {
      const response = await retryOperation(async () => {
        return axios.post(
          WIZARD_ENDPOINTS.QUICK_FIX(state.sessionId!),
          { issue_id: issueId, fix_type: fixType },
          REQUEST_CONFIG
        );
      });

      // Refresh connections after fix
      const updatedConnections = response.data.connections || state.connections;
      
      setState(prev => ({
        ...prev,
        connections: updatedConnections,
        validationResults: prev.validationResults.filter(issue => issue.id !== issueId),
        isLoading: false
      }));

      addToHistory(createHistoryEntry(
        'modify',
        `Applied quick fix for issue: ${issueId}`,
        { issueId, fixType }
      ));

      log('Quick fix applied successfully', { issueId });
    } catch (error) {
      handleError(error, 'applyQuickFix');
      throw error;
    }
  }, [state.sessionId, state.connections, retryOperation, handleError, addToHistory, log]);

  // Override warning
  const overrideWarning = useCallback((issueId: string, justification: string) => {
    const issue = state.validationResults.find(v => v.id === issueId);
    if (!issue) return;

    log('Overriding warning', { issueId, justification });

    setState(prev => ({
      ...prev,
      validationResults: prev.validationResults.filter(v => v.id !== issueId)
    }));

    addToHistory(createHistoryEntry(
      'modify',
      `Overrode warning: ${issue.message}`,
      { issue, justification },
      false
    ));

    log('Warning overridden', { issueId });
  }, [state.validationResults, addToHistory, log]);

  // =============================================================================
  // FINALIZATION PROCESS (DEPRECATED - Use enhanceBaseSchematic instead)
  // =============================================================================

  /**
   * ⚠️ DEPRECATED: Use enhanceBaseSchematic() instead for new workflow
   *
   * This function uses the legacy multi-step wizard workflow which has been
   * replaced by the two-step enhanced workflow:
   * 1. POST /api/v1/bom/convert-with-labels?enable_wizard=true (generates base + returns session_id)
   * 2. POST /api/v1/wizard/enhance/{session_id} (enhances with user connections)
   *
   * Legacy workflow issues:
   * - Can lose/duplicate components (8 → 5)
   * - Session management conflicts
   * - Deprecated backend endpoints (/finalize, /generate-schematic)
   *
   * @deprecated Use enhanceBaseSchematic() with wizard_session_id from Step 1
   */
  const finalizeWizard = useCallback(async (options?: {
    generateSchematic?: boolean;
    includeMetadata?: boolean;
    validationRequired?: boolean;
  }): Promise<FinalizeResponse> => {
    console.warn('⚠️ DEPRECATED: finalizeWizard() is deprecated. Use enhanceBaseSchematic() instead.');

    if (!state.sessionId) {
      throw new Error('No active session');
    }

    log('Finalizing wizard session (deprecated - no API call)', options);
    setState(prev => ({ ...prev, isFinalizing: true }));

    try {
      // Create mock response without calling deprecated endpoint
      const result: FinalizeResponse = {
        success: true,
        connection_count: state.connections.length,
        net_count: 0,
        component_count: state.components.length,
        validation_passed: state.validationResults.filter(v => v.severity === 'error').length === 0,
        connections: state.connections,
        validation_summary: {
          success: true,
          error_count: state.validationResults.filter(v => v.severity === 'error').length,
          warning_count: state.validationResults.filter(v => v.severity === 'warning').length,
          info_count: state.validationResults.filter(v => v.severity === 'info').length,
          issues: state.validationResults,
          validation_time: 0,
          passed_rules: [],
          failed_rules: []
        },
        generation_metadata: {
          total_time: state.statistics?.timeSpent || 0,
          validation_time: 0
        }
      };

      setState(prev => ({
        ...prev,
        isFinalizing: false,
        statistics: prev.statistics ? {
          ...prev.statistics,
          timeSpent: sessionStartTime.current ?
            Date.now() - sessionStartTime.current.getTime() : 0,
          lastActivity: new Date()
        } : null
      }));

      addToHistory(createHistoryEntry(
        'add',
        'Wizard session finalized (deprecated - local state only)',
        { result },
        false
      ));

      log('Wizard finalized (using local state, no API call)', {
        connectionCount: state.connections.length
      });
      return result;
    } catch (error) {
      handleError(error, 'finalizeWizard');
      throw error;
    }
  }, [state.sessionId, state.connections, state.validationResults, handleError, addToHistory, log]);

  // =============================================================================
  // UTILITY FUNCTIONS
  // =============================================================================

  // Undo last operation
  const undo = useCallback(async (): Promise<boolean> => {
    if (!state.sessionId || state.historyIndex < 0) {
      return false;
    }

    const entry = state.operationHistory[state.historyIndex];
    if (!entry.undoable) {
      return false;
    }

    log('Undoing operation', { operation: entry.description });

    try {
      await retryOperation(async () => {
        return axios.post(WIZARD_ENDPOINTS.UNDO(state.sessionId!), { operation_id: entry.id }, REQUEST_CONFIG);
      });

      // Move history index back
      setState(prev => ({
        ...prev,
        historyIndex: prev.historyIndex - 1
      }));

      // Refresh connections
      await getSessionStatus();
      
      log('Operation undone successfully', { operation: entry.description });
      return true;
    } catch (error) {
      handleError(error, 'undo');
      return false;
    }
  }, [state.sessionId, state.historyIndex, state.operationHistory, retryOperation, handleError, getSessionStatus, log]);

  // Redo operation
  const redo = useCallback(async (): Promise<boolean> => {
    if (!state.sessionId || state.historyIndex >= state.operationHistory.length - 1) {
      return false;
    }

    const nextEntry = state.operationHistory[state.historyIndex + 1];
    if (!nextEntry.undoable) {
      return false;
    }

    log('Redoing operation', { operation: nextEntry.description });

    try {
      await retryOperation(async () => {
        return axios.post(WIZARD_ENDPOINTS.REDO(state.sessionId!), { operation_id: nextEntry.id }, REQUEST_CONFIG);
      });

      // Move history index forward
      setState(prev => ({
        ...prev,
        historyIndex: prev.historyIndex + 1
      }));

      // Refresh connections
      await getSessionStatus();
      
      log('Operation redone successfully', { operation: nextEntry.description });
      return true;
    } catch (error) {
      handleError(error, 'redo');
      return false;
    }
  }, [state.sessionId, state.historyIndex, state.operationHistory, retryOperation, handleError, getSessionStatus, log]);

  // Export connections
  const exportConnections = useCallback(async (format: 'json' | 'csv' | 'kicad' = 'json'): Promise<string> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    log('Exporting connections', { format, count: state.connections.length });

    try {
      const response = await retryOperation(async () => {
        return axios.get(
          `${WIZARD_ENDPOINTS.EXPORT(state.sessionId!)}?format=${format}`,
          { ...REQUEST_CONFIG, responseType: 'text' }
        );
      });

      log('Connections exported successfully', { format });
      return response.data;
    } catch (error) {
      handleError(error, 'exportConnections');
      throw error;
    }
  }, [state.sessionId, state.connections.length, retryOperation, handleError, log]);

  // Import connections
  const importConnections = useCallback(async (data: string, format: 'json' | 'csv' = 'json'): Promise<Connection[]> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    log('Importing connections', { format });
    setState(prev => ({ ...prev, isLoading: true }));

    try {
      const response = await retryOperation(async () => {
        return axios.post<{ connections: Connection[] }>(
          WIZARD_ENDPOINTS.IMPORT(state.sessionId!),
          { data, format },
          REQUEST_CONFIG
        );
      });

      const importedConnections = response.data.connections;
      
      setState(prev => ({
        ...prev,
        connections: importedConnections,
        isLoading: false,
        statistics: prev.statistics ? {
          ...prev.statistics,
          totalConnections: importedConnections.length,
          lastActivity: new Date()
        } : null
      }));

      addToHistory(createHistoryEntry(
        'bulk',
        `Imported ${importedConnections.length} connections`,
        { connections: importedConnections }
      ));

      log('Connections imported successfully', { count: importedConnections.length });
      return importedConnections;
    } catch (error) {
      handleError(error, 'importConnections');
      throw error;
    }
  }, [state.sessionId, retryOperation, handleError, addToHistory, log]);

  // Get connection statistics
  const getStatistics = useCallback(async (): Promise<WizardStatistics> => {
    if (!state.sessionId) {
      throw new Error('No active session');
    }

    try {
      const response = await retryOperation(async () => {
        return axios.get<WizardStatistics>(
          WIZARD_ENDPOINTS.STATISTICS(state.sessionId!),
          REQUEST_CONFIG
        );
      });

      const statistics = response.data;
      setState(prev => ({ ...prev, statistics }));
      
      return statistics;
    } catch (error) {
      // Fall back to local statistics if API fails
      return state.statistics || {
        totalConnections: state.connections.length,
        validConnections: state.validationResults.filter(v => v.severity !== 'error').length,
        invalidConnections: state.validationResults.filter(v => v.severity === 'error').length,
        suggestionsUsed: 0,
        suggestionsRejected: 0,
        naturalLanguageQueries: 0,
        validationRuns: 0,
        averageConfidence: 0,
        timeSpent: sessionStartTime.current ? Date.now() - sessionStartTime.current.getTime() : 0,
        lastActivity: new Date()
      };
    }
  }, [state.sessionId, state.connections.length, state.validationResults, state.statistics, retryOperation]);

  // =============================================================================
  // AUTO-SAVE AND CLEANUP
  // =============================================================================

  // Auto-save functionality
  useEffect(() => {
    if (!mergedConfig.autoSave || !state.sessionId) {
      return;
    }

    const saveInterval = setInterval(async () => {
      try {
        log('Auto-saving session state');
        await axios.post(
          `${WIZARD_ENDPOINTS.SESSION(state.sessionId!)}/save`,
          { connections: state.connections },
          REQUEST_CONFIG
        );
      } catch (error) {
        log('Auto-save failed:', getErrorMessage(error));
      }
    }, mergedConfig.saveInterval);

    autoSaveInterval.current = saveInterval;

    return () => {
      if (autoSaveInterval.current) {
        clearInterval(autoSaveInterval.current);
        autoSaveInterval.current = null;
      }
    };
  }, [state.sessionId, state.connections, mergedConfig.autoSave, mergedConfig.saveInterval, log]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (abortController.current) {
        abortController.current.abort();
      }
      cleanupSession();
    };
  }, [cleanupSession]);

  // Session monitoring and auto-refresh effect
  useEffect(() => {
    if (!state.sessionId || !state.session) {
      return;
    }

    const sessionMonitorInterval = setInterval(async () => {
      try {
        // Calculate time until session expires
        const createdAt = new Date(state.session!.created_at);
        const now = new Date();
        const ageInHours = (now.getTime() - createdAt.getTime()) / (1000 * 60 * 60);
        const maxAgeHours = 6; // Match backend timeout
        const hoursUntilExpiry = maxAgeHours - ageInHours;

        // Log session age for debugging
        log('Session monitor check', { 
          ageInHours: ageInHours.toFixed(2), 
          hoursUntilExpiry: hoursUntilExpiry.toFixed(2),
          sessionId: state.sessionId 
        });

        // If session expires in less than 1 hour, show warning and auto-refresh
        if (hoursUntilExpiry < 1 && hoursUntilExpiry > 0) {
          log('Session approaching expiration, attempting auto-refresh', { hoursUntilExpiry });
          
          // Show warning in state
          setState(prev => ({
            ...prev,
            sessionExpirationWarning: {
              show: true,
              hoursUntilExpiry: Math.max(0, hoursUntilExpiry),
              message: `Session expires in ${Math.round(hoursUntilExpiry * 60)} minutes. Auto-refreshing...`
            }
          }));

          // Attempt auto-refresh
          const refreshResult = await refreshSession();
          if (refreshResult) {
            setState(prev => ({
              ...prev,
              sessionExpirationWarning: {
                show: false,
                hoursUntilExpiry: maxAgeHours,
                message: 'Session refreshed successfully'
              }
            }));
            log('Session auto-refreshed successfully', refreshResult);
          } else {
            setState(prev => ({
              ...prev,
              sessionExpirationWarning: {
                show: true,
                hoursUntilExpiry: Math.max(0, hoursUntilExpiry),
                message: 'Failed to refresh session. Please save your work.'
              }
            }));
          }
        } else if (hoursUntilExpiry <= 0) {
          // Session has expired
          setState(prev => ({
            ...prev,
            sessionExpirationWarning: {
              show: true,
              hoursUntilExpiry: 0,
              message: 'Session has expired. Please restart the wizard.'
            }
          }));
          log('Session has expired', { ageInHours });
        } else {
          // Session is healthy, clear any warnings
          setState(prev => ({
            ...prev,
            sessionExpirationWarning: {
              show: false,
              hoursUntilExpiry: hoursUntilExpiry,
              message: ''
            }
          }));
        }
      } catch (error) {
        log('Session monitor error', error);
      }
    }, 5 * 60 * 1000); // Check every 5 minutes

    return () => {
      clearInterval(sessionMonitorInterval);
    };
  }, [state.sessionId, state.session, refreshSession, log]);

  // =============================================================================
  // COMPUTED VALUES
  // =============================================================================

  const computed = useMemo(() => ({
    hasActiveSession: !!state.sessionId,
    connectionCount: state.connections.length,
    suggestionCount: state.suggestions.length,
    validationIssueCount: state.validationResults.length,
    errorCount: state.validationResults.filter(v => v.severity === 'error').length,
    warningCount: state.validationResults.filter(v => v.severity === 'warning').length,
    canUndo: state.historyIndex >= 0 && 
             state.historyIndex < state.operationHistory.length &&
             state.operationHistory[state.historyIndex]?.undoable,
    canRedo: state.historyIndex < state.operationHistory.length - 1 &&
             state.operationHistory[state.historyIndex + 1]?.undoable,
    isIdle: !state.isInitializing && !state.isLoading && !state.isValidating && !state.isFinalizing,
    sessionDuration: sessionStartTime.current ? Date.now() - sessionStartTime.current.getTime() : 0
  }), [state, sessionStartTime]);

  // =============================================================================
  // RETURN API
  // =============================================================================

  return {
    // State
    ...state,
    ...computed,

    // Session Management
    initializeWizard,
    getSessionStatus,
    refreshSession,
    cleanupSession,

    // Enhanced Workflow (PRODUCTION READY)
    enhanceBaseSchematic,

    // Connection Management
    addConnection,
    removeConnection,
    modifyConnection,
    clearAllConnections,
    bulkAddConnections,

    // AI Suggestions
    fetchSuggestions,
    applySuggestion,
    applyMultipleSuggestions,
    rejectSuggestion,

    // Natural Language Processing
    parseNaturalLanguage,
    applyParsedConnections,

    // Validation
    validateConnections,
    applyQuickFix,
    overrideWarning,

    // Finalization
    finalizeWizard,

    // Utilities
    undo,
    redo,
    exportConnections,
    importConnections,
    getStatistics,
    clearError
  };
};

export default useConnectionWizard;