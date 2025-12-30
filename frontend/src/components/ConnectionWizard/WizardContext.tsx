/**
 * Wizard Context - Connection Wizard State Management
 * 
 * Provides comprehensive state management for the Connection Wizard
 * including session management, API communication, and state updates.
 */

import React, { createContext, useContext, useReducer, useCallback, useEffect, useRef } from 'react';
import {
  WizardContextValue,
  WizardSession,
  WizardStep,
  WizardMode,
  ComponentData,
  Connection,
  ConnectionSuggestion,
  ValidationResult,
  NaturalLanguageResult,
  FinalizeResponse,
  WizardError,
  SessionExpiredError,
  ValidationError,
  SessionRecoveryData
} from './ConnectionWizard.types';
import { WIZARD_ENDPOINTS, REQUEST_CONFIG } from '../../config/api';

// Using SessionRecoveryData from ConnectionWizard.types

// Wizard State Interface
interface WizardState {
  session: WizardSession | null;
  isLoading: boolean;
  error: string | null;
  currentStep: WizardStep;
  mode: WizardMode;
  components: ComponentData[];
  connections: Connection[];
  suggestions: ConnectionSuggestion[];
  validationResult: ValidationResult | null;
  sessionCheckInterval: number | null;
  sessionHeartbeatActive: boolean;
  sessionRecoveryData: SessionRecoveryData | null;
  lastSessionCheck: string | null;
  baseSchematic: string | null;  // Store complete base schematic for LLM enhancement
  wizardSessionId: string | null;  // NEW: Session ID from BOM upload for enhanced workflow
}

// Action Types
type WizardAction =
  | { type: 'SET_LOADING'; payload: boolean }
  | { type: 'SET_ERROR'; payload: string | null }
  | { type: 'SET_SESSION'; payload: WizardSession | null }
  | { type: 'SET_STEP'; payload: WizardStep }
  | { type: 'SET_MODE'; payload: WizardMode }
  | { type: 'SET_COMPONENTS'; payload: ComponentData[] }
  | { type: 'SET_CONNECTIONS'; payload: Connection[] }
  | { type: 'ADD_CONNECTION'; payload: Connection }
  | { type: 'REMOVE_CONNECTION'; payload: string }
  | { type: 'SET_SUGGESTIONS'; payload: ConnectionSuggestion[] }
  | { type: 'SET_VALIDATION_RESULT'; payload: ValidationResult | null }
  | { type: 'UPDATE_SESSION_PROGRESS'; payload: { connection_count: number; progress: number } }
  | { type: 'SET_HEARTBEAT_STATUS'; payload: boolean }
  | { type: 'SET_RECOVERY_DATA'; payload: SessionRecoveryData | null }
  | { type: 'SET_LAST_SESSION_CHECK'; payload: string | null }
  | { type: 'SET_BASE_SCHEMATIC'; payload: string | null }
  | { type: 'SET_WIZARD_SESSION_ID'; payload: string | null }  // NEW: Session ID from BOM upload
  | { type: 'RESET_WIZARD' };

// Initial State
const initialState: WizardState = {
  session: null,
  isLoading: false,
  error: null,
  currentStep: WizardStep.WELCOME,
  mode: WizardMode.AI_ASSISTED,
  components: [],
  connections: [],
  suggestions: [],
  validationResult: null,
  sessionCheckInterval: null,
  sessionHeartbeatActive: false,
  sessionRecoveryData: null,
  lastSessionCheck: null,
  baseSchematic: null,
  wizardSessionId: null,  // NEW: Session ID from BOM upload
};

// Reducer
function wizardReducer(state: WizardState, action: WizardAction): WizardState {
  switch (action.type) {
    case 'SET_LOADING':
      return { ...state, isLoading: action.payload };
    
    case 'SET_ERROR':
      return { ...state, error: action.payload, isLoading: false };
    
    case 'SET_SESSION':
      return { ...state, session: action.payload };
    
    case 'SET_STEP':
      return { ...state, currentStep: action.payload };
    
    case 'SET_MODE':
      return { ...state, mode: action.payload };
    
    case 'SET_COMPONENTS':
      return { ...state, components: action.payload };
    
    case 'SET_CONNECTIONS':
      return { ...state, connections: action.payload };
    
    case 'ADD_CONNECTION':
      return { 
        ...state, 
        connections: [...state.connections, action.payload],
        session: state.session ? {
          ...state.session,
          connection_count: state.session.connection_count + 1,
          progress: Math.min(1.0, state.session.progress + 0.1)
        } : null
      };
    
    case 'REMOVE_CONNECTION':
      return { 
        ...state, 
        connections: state.connections.filter((_, index) => index.toString() !== action.payload),
        session: state.session ? {
          ...state.session,
          connection_count: Math.max(0, state.session.connection_count - 1),
          progress: Math.max(0.0, state.session.progress - 0.1)
        } : null
      };
    
    case 'SET_SUGGESTIONS':
      return { ...state, suggestions: action.payload };
    
    case 'SET_VALIDATION_RESULT':
      return { ...state, validationResult: action.payload };
    
    case 'UPDATE_SESSION_PROGRESS':
      return {
        ...state,
        session: state.session ? {
          ...state.session,
          connection_count: action.payload.connection_count,
          progress: action.payload.progress,
          last_activity: new Date().toISOString()
        } : null
      };
    
    case 'SET_HEARTBEAT_STATUS':
      return { ...state, sessionHeartbeatActive: action.payload };
    
    case 'SET_RECOVERY_DATA':
      return { ...state, sessionRecoveryData: action.payload };
    
    case 'SET_LAST_SESSION_CHECK':
      return { ...state, lastSessionCheck: action.payload };

    case 'SET_BASE_SCHEMATIC':
      return { ...state, baseSchematic: action.payload };

    case 'SET_WIZARD_SESSION_ID':
      return { ...state, wizardSessionId: action.payload };

    case 'RESET_WIZARD':
      return { ...initialState };

    default:
      return state;
  }
}

// Session recovery utilities
const RECOVERY_KEY = 'wizard_session_recovery';

const saveSessionRecoveryData = (data: SessionRecoveryData) => {
  try {
    localStorage.setItem(RECOVERY_KEY, JSON.stringify(data));
    console.log('🔄 Session recovery data saved:', data.sessionId.substring(0, 8) + '...');
  } catch (error) {
    console.warn('Failed to save session recovery data:', error);
  }
};

const loadSessionRecoveryData = (): SessionRecoveryData | null => {
  try {
    const data = localStorage.getItem(RECOVERY_KEY);
    if (data) {
      const recoveryData = JSON.parse(data);
      console.log('🔄 Session recovery data found:', recoveryData.sessionId.substring(0, 8) + '...');
      return recoveryData;
    }
  } catch (error) {
    console.warn('Failed to load session recovery data:', error);
  }
  return null;
};

const clearSessionRecoveryData = () => {
  try {
    localStorage.removeItem(RECOVERY_KEY);
    console.log('🗑️ Session recovery data cleared');
  } catch (error) {
    console.warn('Failed to clear session recovery data:', error);
  }
};

// Enhanced error handling for API responses
interface ValidationErrorDetail {
  field: string;
  error_type: string;
  message: string;
  input_value?: any;
  suggestion: string;
  example: string;
}

interface DetailedValidationError {
  error_type: string;
  message: string;
  field_errors: ValidationErrorDetail[];
  total_errors: number;
  suggestion: string;
}

function isDetailedValidationError(error: any): error is DetailedValidationError {
  return error && typeof error === 'object' && 
         error.error_type === 'validation_error' && 
         Array.isArray(error.field_errors);
}

function formatValidationError(errorDetail: DetailedValidationError): string {
  const fieldErrors = errorDetail.field_errors.slice(0, 3); // Show first 3 errors
  const errorMessages = fieldErrors.map(err => 
    `${err.field}: ${err.message}${err.suggestion ? ` (${err.suggestion})` : ''}`
  );
  
  let message = `Validation failed: ${errorMessages.join(', ')}`;
  if (errorDetail.field_errors.length > 3) {
    message += ` and ${errorDetail.field_errors.length - 3} more errors`;
  }
  
  if (errorDetail.suggestion) {
    message += `\n\nSuggestion: ${errorDetail.suggestion}`;
  }
  
  return message;
}

async function handleAPIResponse(response: Response) {
  if (response.ok) {
    return await response.json();
  }
  
  // Handle different error types
  let errorData: any = null;
  try {
    errorData = await response.json();
  } catch (parseError) {
    // If we can't parse the error, use the status text
    throw new WizardError(`Request failed: ${response.statusText}`, 'API_ERROR');
  }
  
  if (response.status === 422 && errorData) {
    // Check if it's a detailed validation error from our enhanced backend
    if (isDetailedValidationError(errorData)) {
      const formattedMessage = formatValidationError(errorData);
      const error = new WizardError(formattedMessage, 'VALIDATION_ERROR');
      error.details = errorData;
      throw error;
    } else if (errorData.detail && typeof errorData.detail === 'object') {
      // Handle nested validation error details
      const message = errorData.detail.message || 'Validation failed';
      const suggestion = errorData.detail.suggestion || 'Please check your data format';
      const error = new WizardError(`${message}\n\nSuggestion: ${suggestion}`, 'VALIDATION_ERROR');
      error.details = errorData.detail;
      throw error;
    } else {
      // Generic validation error
      const message = errorData.detail || 'Request validation failed';
      throw new WizardError(message, 'VALIDATION_ERROR');
    }
  }
  
  // Handle other HTTP errors
  const message = errorData?.detail || errorData?.message || response.statusText;
  const errorCode = `HTTP_${response.status}`;
  
  if (response.status === 404) {
    throw new SessionExpiredError();
  } else if (response.status === 408) {
    throw new SessionExpiredError();
  }
  
  throw new WizardError(message, errorCode);
}

// Create AbortController for request cancellation
const createRequestConfig = (timeoutMs: number = REQUEST_CONFIG.LLM_TIMEOUT) => {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeoutMs);
  
  return {
    signal: controller.signal,
    timeoutId,
    cleanup: () => clearTimeout(timeoutId)
  };
};

// API Helper Functions
const wizardAPI = {
  async initialize(bomData: ComponentData[], mode: WizardMode, projectName?: string) {
    const { signal, cleanup } = createRequestConfig(REQUEST_CONFIG.LLM_TIMEOUT);
    
    try {
      console.log('🚀 Initializing wizard session with', bomData.length, 'components, mode:', mode);
      const response = await fetch(WIZARD_ENDPOINTS.INITIALIZE, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal,
        body: JSON.stringify({
          bom_data: bomData,
          mode: mode,
          project_name: projectName
        })
      });
      
      const result = await handleAPIResponse(response);
      if (result.success) {
        console.log('✅ Session initialized successfully, ID:', result.session_id?.substring(0, 8) + '...');
      }
      return result;
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new WizardError('Request timeout. AI processing is taking longer than expected. Please try again or use manual mode.', 'TIMEOUT_ERROR');
      }
      throw error;
    } finally {
      cleanup();
    }
  },

  async initializeWithTestData(mode: WizardMode = WizardMode.AI_ASSISTED) {
    const { signal, cleanup } = createRequestConfig(REQUEST_CONFIG.LLM_TIMEOUT);
    
    try {
      const response = await fetch(WIZARD_ENDPOINTS.TEST_INIT, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal,
        body: JSON.stringify({
          mode: mode,
          project_name: 'MCU-LED Test Project'
        })
      });
      
      return await handleAPIResponse(response);
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new WizardError('Request timeout. AI processing is taking longer than expected. Please try again or use manual mode.', 'TIMEOUT_ERROR');
      }
      throw error;
    } finally {
      cleanup();
    }
  },

  async parseNaturalLanguage(sessionId: string, text: string): Promise<NaturalLanguageResult> {
    const { signal, cleanup } = createRequestConfig(REQUEST_CONFIG.LLM_TIMEOUT);
    
    try {
      const response = await fetch(WIZARD_ENDPOINTS.PARSE(sessionId), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal,
        body: JSON.stringify({
          text: text
        })
      });
      
      return await handleAPIResponse(response);
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new WizardError('Request timeout. Natural language processing is taking too long. Please try simpler instructions.', 'TIMEOUT_ERROR');
      }
      throw error;
    } finally {
      cleanup();
    }
  },

  async enhanceDirect(sessionId: string, text: string, baseSchematic?: string): Promise<any> {
    const { signal, cleanup } = createRequestConfig(REQUEST_CONFIG.LLM_TIMEOUT);

    try {
      const response = await fetch(WIZARD_ENDPOINTS.ENHANCE_DIRECT(sessionId), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal,
        body: JSON.stringify({
          text: text,
          base_schematic: baseSchematic,
          enhancement_mode: 'contextual'
        })
      });

      return await handleAPIResponse(response);
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new WizardError('Request timeout. AI enhancement is taking too long. Please try simpler instructions.', 'TIMEOUT_ERROR');
      }
      throw error;
    } finally {
      cleanup();
    }
  },

  async getSuggestions(sessionId: string, intentId?: string, limit: number = 10) {
    const { signal, cleanup } = createRequestConfig(REQUEST_CONFIG.LLM_TIMEOUT);
    
    try {
      const response = await fetch(WIZARD_ENDPOINTS.SUGGESTIONS(sessionId), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal,
        body: JSON.stringify({
          user_intent_id: intentId,
          limit: limit
        })
      });
      
      return await handleAPIResponse(response);
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new WizardError('Request timeout. AI suggestion generation is taking too long. Please try again.', 'TIMEOUT_ERROR');
      }
      throw error;
    } finally {
      cleanup();
    }
  },

  async addConnection(sessionId: string, connection: Connection, validate: boolean = true) {
    const { signal, cleanup } = createRequestConfig(REQUEST_CONFIG.TIMEOUT);
    
    try {
      console.log('➕ Adding connection for session:', sessionId.substring(0, 8) + '...');
      const response = await fetch(WIZARD_ENDPOINTS.CONNECTIONS(sessionId), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal,
        body: JSON.stringify({
          connection: connection,
          validate_immediately: validate
        })
      });
      
      const result = await handleAPIResponse(response);
      console.log('✅ Connection added successfully');
      return result;
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new WizardError('Request timeout. Connection validation is taking too long.', 'TIMEOUT_ERROR');
      }
      throw error;
    } finally {
      cleanup();
    }
  },

  async removeConnection(sessionId: string, connectionId: string) {
    const { signal, cleanup } = createRequestConfig(REQUEST_CONFIG.TIMEOUT);
    
    try {
      const response = await fetch(WIZARD_ENDPOINTS.CONNECTIONS(sessionId), {
        method: 'DELETE',
        headers: { 'Content-Type': 'application/json' },
        signal,
        body: JSON.stringify({
          connection_id: connectionId
        })
      });
      
      return await handleAPIResponse(response);
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new WizardError('Request timeout. Connection removal is taking too long.', 'TIMEOUT_ERROR');
      }
      throw error;
    } finally {
      cleanup();
    }
  },

  async validateConnections(sessionId: string) {
    const { signal, cleanup } = createRequestConfig(REQUEST_CONFIG.LLM_TIMEOUT);
    
    try {
      console.log('🔍 Validating connections for session:', sessionId.substring(0, 8) + '...');
      const response = await fetch(WIZARD_ENDPOINTS.VALIDATE(sessionId), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        signal
      });
      
      const result = await handleAPIResponse(response);
      console.log('✅ Validation completed, errors:', result.error_count || 0);
      return result;
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new WizardError('Request timeout. Connection validation is taking too long.', 'TIMEOUT_ERROR');
      }
      throw error;
    } finally {
      cleanup();
    }
  },

  // ⚠️ DEPRECATED: This endpoint no longer exists. Use enhanced workflow instead.
  // The enhanced workflow (/wizard/enhance/{session_id}) returns a complete enhanced schematic,
  // eliminating the need for a separate finalize step.
  async finalize(sessionId: string): Promise<FinalizeResponse> {
    console.warn('⚠️ DEPRECATED: finalize() is deprecated. Enhanced workflow already returns complete schematic.');

    // Return a mock successful response to maintain backward compatibility
    return {
      success: true,
      connection_count: 0,
      net_count: 0,
      component_count: 0,
      validation_passed: true,
      connections: [],
      validation_summary: {
        success: true,
        error_count: 0,
        warning_count: 0,
        info_count: 0,
        issues: [],
        validation_time: 0,
        passed_rules: [],
        failed_rules: []
      },
      generation_metadata: {
        total_time: 0,
        validation_time: 0
      }
    };
  },

  async skip(bomData: ComponentData[], projectName?: string) {
    // Skip doesn't need session, just return components directly for frontend
    return {
      success: true,
      components: bomData
    };
  },

  async getSessionStatus(sessionId: string) {
    const { signal, cleanup } = createRequestConfig(REQUEST_CONFIG.TIMEOUT);
    
    try {
      console.log('📡 Checking session status for:', sessionId.substring(0, 8) + '...');
      const response = await fetch(WIZARD_ENDPOINTS.SESSION(sessionId), {
        method: 'GET',
        signal
      });
      
      const result = await handleAPIResponse(response);
      console.log('✅ Session status received:', result.is_expired ? 'EXPIRED' : 'ACTIVE');
      return result;
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new WizardError('Request timeout. Session status check is taking too long.', 'TIMEOUT_ERROR');
      }
      console.error('❌ Session status check failed:', error);
      throw error;
    } finally {
      cleanup();
    }
  },

  async refreshSession(sessionId: string) {
    const { signal, cleanup } = createRequestConfig(REQUEST_CONFIG.TIMEOUT);
    
    try {
      console.log('🔄 Refreshing session:', sessionId.substring(0, 8) + '...');
      const response = await fetch(WIZARD_ENDPOINTS.SESSION(sessionId), {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        signal,
        body: JSON.stringify({ action: 'refresh' })
      });
      
      const result = await handleAPIResponse(response);
      console.log('✅ Session refreshed successfully');
      return result;
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        throw new WizardError('Request timeout. Session refresh is taking too long.', 'TIMEOUT_ERROR');
      }
      console.error('❌ Session refresh failed:', error);
      throw error;
    } finally {
      cleanup();
    }
  }
};

// Context Creation
const WizardContext = createContext<WizardContextValue | null>(null);

// Provider Component
interface WizardProviderProps {
  children: React.ReactNode;
}

export const WizardProvider: React.FC<WizardProviderProps> = ({ children }) => {
  const [state, dispatch] = useReducer(wizardReducer, initialState);
  const sessionCheckRef = useRef<NodeJS.Timeout | null>(null);

  // Enhanced session monitoring with heartbeat
  const startSessionMonitoring = useCallback((sessionId: string) => {
    console.log('💓 Starting session heartbeat for:', sessionId.substring(0, 8) + '...');
    
    if (sessionCheckRef.current) {
      clearInterval(sessionCheckRef.current);
    }
    
    dispatch({ type: 'SET_HEARTBEAT_STATUS', payload: true });
    dispatch({ type: 'SET_LAST_SESSION_CHECK', payload: new Date().toISOString() });
    
    sessionCheckRef.current = setInterval(async () => {
      try {
        console.log('💓 Session heartbeat check at:', new Date().toLocaleTimeString());
        
        // First try to refresh the session (heartbeat)
        const refreshResult = await wizardAPI.refreshSession(sessionId);
        
        // Then get updated session status
        const sessionStatus = await wizardAPI.getSessionStatus(sessionId);
        dispatch({ type: 'SET_LAST_SESSION_CHECK', payload: new Date().toISOString() });
        
        if (sessionStatus.is_expired) {
          console.warn('⚠️ Session expired during heartbeat check');
          
          // Enhanced error message with recovery suggestion
          const hasRecoveryData = state.sessionRecoveryData !== null;
          const errorMessage = hasRecoveryData 
            ? 'Session has expired. Recovery data is available - you can restore your progress from the Welcome tab.'
            : 'Session has expired. Please start a new wizard session.';
          
          dispatch({ type: 'SET_ERROR', payload: errorMessage });
          dispatch({ type: 'SET_SESSION', payload: null });
          dispatch({ type: 'SET_HEARTBEAT_STATUS', payload: false });
          if (sessionCheckRef.current) {
            clearInterval(sessionCheckRef.current);
          }
        } else {
          console.log('✅ Session heartbeat successful - session active');
          dispatch({ type: 'SET_SESSION', payload: sessionStatus });
          
          // Update recovery data with latest session state
          if (state.components.length > 0) {
            const recoveryData: SessionRecoveryData = {
              sessionId: sessionStatus.session_id,
              mode: sessionStatus.mode,
              components: state.components,
              connections: state.connections,
              timestamp: new Date().toISOString(),
              projectName: sessionStatus.project_name,
              bomData: state.components,
              lastSavedAt: new Date(),
              componentCount: state.components.length,
              connectionCount: state.connections.length
            };
            saveSessionRecoveryData(recoveryData);
            dispatch({ type: 'SET_RECOVERY_DATA', payload: recoveryData });
          }
        }
      } catch (error) {
        console.error('❌ Session heartbeat failed:', error);
        
        if (error instanceof SessionExpiredError) {
          dispatch({ type: 'SET_ERROR', payload: 'Session has expired. Please start a new wizard session or recover from backup.' });
          dispatch({ type: 'SET_SESSION', payload: null });
          dispatch({ type: 'SET_HEARTBEAT_STATUS', payload: false });
          if (sessionCheckRef.current) {
            clearInterval(sessionCheckRef.current);
          }
        } else {
          // Network or other errors - don't immediately kill the session
          const errorMessage = error instanceof Error ? error.message : 'Unknown error';
          console.warn('⚠️ Session heartbeat error, will retry:', errorMessage);
          dispatch({ type: 'SET_LAST_SESSION_CHECK', payload: new Date().toISOString() });
        }
      }
    }, 30000); // Check every 30 seconds
  }, [state.components, state.connections]);

  const stopSessionMonitoring = useCallback(() => {
    console.log('🛑 Stopping session monitoring');
    if (sessionCheckRef.current) {
      clearInterval(sessionCheckRef.current);
      sessionCheckRef.current = null;
    }
    dispatch({ type: 'SET_HEARTBEAT_STATUS', payload: false });
  }, []);

  // Load recovery data on mount
  useEffect(() => {
    const recoveryData = loadSessionRecoveryData();
    if (recoveryData) {
      dispatch({ type: 'SET_RECOVERY_DATA', payload: recoveryData });
      console.log('📋 Recovery data loaded on mount');
    }
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopSessionMonitoring();
    };
  }, [stopSessionMonitoring]);

  // Action Handlers
  const initializeWizard = useCallback(async (bomData: ComponentData[], mode: WizardMode, projectName?: string) => {
    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      dispatch({ type: 'SET_ERROR', payload: null });
      
      const result = await wizardAPI.initialize(bomData, mode, projectName);
      
      if (result.success) {
        console.log('🎉 Wizard initialized successfully, session ID:', result.session_id.substring(0, 8) + '...');
        
        const session: WizardSession = {
          session_id: result.session_id,
          mode: mode,
          created_at: new Date().toISOString(),
          expires_at: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(), // 24 hours
          is_expired: false,
          is_complete: false,
          project_name: projectName,
          component_count: result.component_count,
          connection_count: 0,
          progress: 0.0,
          current_step: mode === WizardMode.SKIP ? WizardStep.FINALIZE : WizardStep.CONNECTION_DEFINITION,
          last_activity: new Date().toISOString()
        };
        
        dispatch({ type: 'SET_SESSION', payload: session });
        dispatch({ type: 'SET_MODE', payload: mode });
        dispatch({ type: 'SET_COMPONENTS', payload: bomData });
        
        // Save initial recovery data
        const recoveryData: SessionRecoveryData = {
          sessionId: result.session_id,
          mode: mode,
          components: bomData,
          connections: [],
          timestamp: new Date().toISOString(),
          projectName: projectName,
          bomData: bomData,
          lastSavedAt: new Date(),
          componentCount: bomData.length,
          connectionCount: 0
        };
        saveSessionRecoveryData(recoveryData);
        dispatch({ type: 'SET_RECOVERY_DATA', payload: recoveryData });
        
        if (result.initial_suggestions && result.initial_suggestions.length > 0) {
          dispatch({ type: 'SET_SUGGESTIONS', payload: result.initial_suggestions });
        }
        
        if (mode !== WizardMode.SKIP) {
          dispatch({ type: 'SET_STEP', payload: WizardStep.CONNECTION_DEFINITION });
          startSessionMonitoring(result.session_id);
        } else {
          dispatch({ type: 'SET_STEP', payload: WizardStep.FINALIZE });
        }
      } else {
        throw new WizardError('Wizard initialization failed', 'INIT_FAILED');
      }
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to initialize wizard';
      dispatch({ type: 'SET_ERROR', payload: errorMessage });
      throw error;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [startSessionMonitoring]);

  const initializeWizardWithTestData = useCallback(async (mode: WizardMode = WizardMode.AI_ASSISTED) => {
    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      dispatch({ type: 'SET_ERROR', payload: null });
      
      const result = await wizardAPI.initializeWithTestData(mode);
      
      if (result.success) {
        const session: WizardSession = {
          session_id: result.session_id,
          mode: mode,
          created_at: new Date().toISOString(),
          expires_at: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(), // 24 hours
          is_expired: false,
          is_complete: false,
          project_name: 'MCU-LED Test Project',
          component_count: result.component_count || 8, // Default MCU-LED component count
          connection_count: 0,
          progress: 0.0,
          current_step: mode === WizardMode.SKIP ? WizardStep.FINALIZE : WizardStep.CONNECTION_DEFINITION,
          last_activity: new Date().toISOString()
        };
        
        // Set test components if provided
        const testComponents = result.components || [
          { reference: 'U1', value: 'ATtiny85', description: 'Microcontroller', type: 'microcontroller' },
          { reference: 'D1', value: 'Red LED', description: 'Status LED', type: 'led' },
          { reference: 'R1', value: '220Ω', description: 'Current limiting resistor', type: 'resistor' },
          { reference: 'C1', value: '100nF', description: 'Decoupling capacitor', type: 'capacitor' },
          { reference: 'U2', value: 'LM7805', description: 'Voltage regulator', type: 'ic' },
          { reference: 'J1', value: 'Power Jack', description: 'DC Power connector', type: 'connector' },
          { reference: 'J2', value: 'Header 2x5', description: 'Programming header', type: 'connector' },
          { reference: 'C2', value: '470μF', description: 'Filter capacitor', type: 'capacitor' }
        ];
        
        dispatch({ type: 'SET_SESSION', payload: session });
        dispatch({ type: 'SET_MODE', payload: mode });
        dispatch({ type: 'SET_COMPONENTS', payload: testComponents });
        
        if (result.initial_suggestions && result.initial_suggestions.length > 0) {
          dispatch({ type: 'SET_SUGGESTIONS', payload: result.initial_suggestions });
        }
        
        if (mode !== WizardMode.SKIP) {
          dispatch({ type: 'SET_STEP', payload: WizardStep.CONNECTION_DEFINITION });
          startSessionMonitoring(result.session_id);
        } else {
          dispatch({ type: 'SET_STEP', payload: WizardStep.FINALIZE });
        }
      } else {
        throw new WizardError('Test wizard initialization failed', 'TEST_INIT_FAILED');
      }
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to initialize test wizard';
      dispatch({ type: 'SET_ERROR', payload: errorMessage });
      throw error;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [startSessionMonitoring]);

  const parseNaturalLanguage = useCallback(async (text: string): Promise<NaturalLanguageResult> => {
    if (!state.session) {
      throw new SessionExpiredError();
    }

    // Validate session is not expired before attempting to parse
    if (state.session.is_expired) {
      dispatch({ type: 'SET_ERROR', payload: 'Session has expired. Please restart the wizard to continue.' });
      throw new SessionExpiredError();
    }

    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      dispatch({ type: 'SET_ERROR', payload: null }); // Clear previous errors
      
      console.log('🗣️ Parsing natural language for session:', state.session.session_id.substring(0, 8) + '...');
      const result = await wizardAPI.parseNaturalLanguage(state.session.session_id, text);
      
      if (result.success) {
        console.log('✅ Natural language parsed successfully');
        
        // Update last activity timestamp on successful operations
        dispatch({ type: 'UPDATE_SESSION_PROGRESS', payload: { 
          connection_count: state.connections.length, 
          progress: state.session.progress || 0 
        }});
        
        return result;
      } else {
        throw new WizardError('Natural language parsing failed', 'PARSE_FAILED');
      }
    } catch (error) {
      // Enhanced error handling with recovery suggestions
      console.error('❌ Natural language parsing failed:', error);
      
      if (error instanceof SessionExpiredError) {
        dispatch({ type: 'SET_ERROR', payload: 'Session has expired. Please restart the wizard to continue.' });
        dispatch({ type: 'SET_SESSION', payload: null });
        dispatch({ type: 'SET_HEARTBEAT_STATUS', payload: false });
        stopSessionMonitoring();
      } else if (error instanceof WizardError && error.code === 'VALIDATION_ERROR') {
        // Handle validation errors separately with detailed feedback
        dispatch({ type: 'SET_ERROR', payload: `Parsing validation error: ${error.message}` });
      } else if (error instanceof Error && error.name === 'AbortError') {
        dispatch({ type: 'SET_ERROR', payload: 'Request timed out. Please try again with a shorter or simpler input.' });
      } else {
        const errorMessage = error instanceof Error ? error.message : 'Failed to parse natural language';
        dispatch({ type: 'SET_ERROR', payload: `Parsing failed: ${errorMessage}` });
      }
      throw error;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [state.session, state.connections.length, stopSessionMonitoring]);

  const enhanceDirect = useCallback(async (text: string, baseSchematic?: string): Promise<any> => {
    if (!state.session) {
      throw new SessionExpiredError();
    }

    // Validate session is not expired before attempting enhancement
    if (state.session.is_expired) {
      dispatch({ type: 'SET_ERROR', payload: 'Session has expired. Please restart the wizard to continue.' });
      throw new SessionExpiredError();
    }

    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      dispatch({ type: 'SET_ERROR', payload: null }); // Clear previous errors

      console.log('🚀 Direct LLM enhancement for session:', state.session.session_id.substring(0, 8) + '...');
      console.log('📝 Enhancement instructions:', text);

      const result = await wizardAPI.enhanceDirect(state.session.session_id, text, baseSchematic);

      if (result.success) {
        console.log('✅ Direct LLM enhancement completed successfully');
        console.log('🎨 Enhanced schematic generated:', result.enhanced_schematic ? 'Yes' : 'No');
        console.log('🧠 AI reasoning:', result.ai_reasoning);

        // Update last activity timestamp on successful operations
        dispatch({ type: 'UPDATE_SESSION_PROGRESS', payload: {
          connection_count: state.connections.length,
          progress: state.session.progress || 0
        }});

        return result;
      } else {
        throw new WizardError('Direct LLM enhancement failed', 'ENHANCEMENT_FAILED');
      }
    } catch (error) {
      // Enhanced error handling for direct enhancement
      console.error('❌ Direct LLM enhancement failed:', error);

      if (error instanceof SessionExpiredError) {
        dispatch({ type: 'SET_ERROR', payload: 'Session has expired. Please restart the wizard to continue.' });
        dispatch({ type: 'SET_SESSION', payload: null });
        dispatch({ type: 'SET_HEARTBEAT_STATUS', payload: false });
        stopSessionMonitoring();
      } else if (error instanceof WizardError && error.code === 'TIMEOUT_ERROR') {
        dispatch({ type: 'SET_ERROR', payload: 'AI enhancement timed out. Please try again with simpler instructions.' });
      } else if (error instanceof Error && error.name === 'AbortError') {
        dispatch({ type: 'SET_ERROR', payload: 'Request timed out. Please try again with a shorter or simpler input.' });
      } else {
        const errorMessage = error instanceof Error ? error.message : 'Failed to enhance schematic with AI';
        dispatch({ type: 'SET_ERROR', payload: `Enhancement failed: ${errorMessage}` });
      }
      throw error;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [state.session, state.connections.length, stopSessionMonitoring]);

  const getSuggestions = useCallback(async (intentId?: string, limit: number = 10) => {
    if (!state.session) {
      throw new SessionExpiredError();
    }

    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      const result = await wizardAPI.getSuggestions(state.session.session_id, intentId, limit);
      
      if (result.success) {
        dispatch({ type: 'SET_SUGGESTIONS', payload: result.suggestions });
      } else {
        throw new WizardError('Failed to get suggestions', 'SUGGESTIONS_FAILED');
      }
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to get suggestions';
      dispatch({ type: 'SET_ERROR', payload: errorMessage });
      throw error;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [state.session]);

  const addConnection = useCallback(async (connection: Connection, validate: boolean = true) => {
    if (!state.session) {
      throw new SessionExpiredError();
    }

    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      const result = await wizardAPI.addConnection(state.session.session_id, connection, validate);
      
      if (result.success) {
        dispatch({ type: 'ADD_CONNECTION', payload: connection });
        
        // Update recovery data after successful connection addition
        if (state.sessionRecoveryData) {
          const updatedRecoveryData: SessionRecoveryData = {
            ...state.sessionRecoveryData,
            connections: [...state.connections, connection],
            timestamp: new Date().toISOString()
          };
          saveSessionRecoveryData(updatedRecoveryData);
          dispatch({ type: 'SET_RECOVERY_DATA', payload: updatedRecoveryData });
        }
        
        if (result.validation_result) {
          dispatch({ type: 'SET_VALIDATION_RESULT', payload: result.validation_result });
          
          if (result.validation_result.error_count > 0) {
            const errorMessage = `Connection added with ${result.validation_result.error_count} validation errors`;
            console.warn(errorMessage, result.validation_result.issues);
          }
        }
      } else {
        throw new WizardError('Failed to add connection', 'ADD_CONNECTION_FAILED');
      }
    } catch (error) {
      if (error instanceof SessionExpiredError) {
        dispatch({ type: 'SET_ERROR', payload: 'Session has expired. Please start a new wizard session or recover from backup.' });
        dispatch({ type: 'SET_SESSION', payload: null });
        dispatch({ type: 'SET_HEARTBEAT_STATUS', payload: false });
        stopSessionMonitoring();
      } else {
        const errorMessage = error instanceof Error ? error.message : 'Failed to add connection';
        dispatch({ type: 'SET_ERROR', payload: errorMessage });
      }
      throw error;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [state.session, state.sessionRecoveryData, state.connections, stopSessionMonitoring]);

  const applySuggestion = useCallback(async (suggestion: ConnectionSuggestion) => {
    await addConnection(suggestion.connection, true);
  }, [addConnection]);

  const removeConnection = useCallback(async (connectionId: string) => {
    if (!state.session) {
      throw new SessionExpiredError();
    }

    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      const result = await wizardAPI.removeConnection(state.session.session_id, connectionId);
      
      if (result.success) {
        dispatch({ type: 'REMOVE_CONNECTION', payload: connectionId });
      } else {
        throw new WizardError('Failed to remove connection', 'REMOVE_CONNECTION_FAILED');
      }
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to remove connection';
      dispatch({ type: 'SET_ERROR', payload: errorMessage });
      throw error;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [state.session]);

  const validateConnections = useCallback(async () => {
    if (!state.session) {
      throw new SessionExpiredError();
    }

    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      const result = await wizardAPI.validateConnections(state.session.session_id);
      
      if (result.success) {
        dispatch({ type: 'SET_VALIDATION_RESULT', payload: result });
        
        if (result.error_count > 0) {
          throw new ValidationError(`Validation failed with ${result.error_count} errors`, result);
        }
      } else {
        throw new WizardError('Validation failed', 'VALIDATION_FAILED');
      }
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Validation failed';
      dispatch({ type: 'SET_ERROR', payload: errorMessage });
      throw error;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [state.session]);

  // Enhanced session recovery mechanism
  const recoverSession = useCallback(async (recoveryData?: SessionRecoveryData): Promise<boolean> => {
    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      dispatch({ type: 'SET_ERROR', payload: null });
      
      const dataToRecover = recoveryData || state.sessionRecoveryData;
      if (!dataToRecover) {
        dispatch({ type: 'SET_ERROR', payload: 'No recovery data available. Please start a new wizard session.' });
        return false;
      }
      
      console.log('🔄 Attempting session recovery from:', dataToRecover.timestamp);
      
      // Try to initialize a new session with the recovered data
      const result = await wizardAPI.initialize(
        dataToRecover.bomData, 
        dataToRecover.mode, 
        dataToRecover.projectName
      );
      
      if (result.success) {
        const recoveredSession: WizardSession = {
          session_id: result.session_id,
          mode: dataToRecover.mode,
          created_at: new Date().toISOString(),
          expires_at: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
          is_expired: false,
          is_complete: false,
          project_name: dataToRecover.projectName,
          component_count: dataToRecover.componentCount,
          connection_count: dataToRecover.connectionCount,
          progress: 0.0,
          current_step: WizardStep.CONNECTION_DEFINITION,
          last_activity: new Date().toISOString()
        };
        
        dispatch({ type: 'SET_SESSION', payload: recoveredSession });
        dispatch({ type: 'SET_MODE', payload: dataToRecover.mode });
        dispatch({ type: 'SET_COMPONENTS', payload: dataToRecover.components });
        dispatch({ type: 'SET_CONNECTIONS', payload: dataToRecover.connections || [] });
        dispatch({ type: 'SET_STEP', payload: WizardStep.CONNECTION_DEFINITION });
        
        // Start session monitoring for the new recovered session
        startSessionMonitoring(result.session_id);
        
        console.log('✅ Session recovery successful - new session ID:', result.session_id.substring(0, 8) + '...');
        return true;
      } else {
        dispatch({ type: 'SET_ERROR', payload: 'Session recovery failed. Please start a new wizard session.' });
        return false;
      }
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Session recovery failed';
      console.error('❌ Session recovery failed:', error);
      dispatch({ type: 'SET_ERROR', payload: `Recovery failed: ${errorMessage}` });
      return false;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [state.sessionRecoveryData, startSessionMonitoring]);

  // ⚠️ DEPRECATED: Finalization is no longer needed with enhanced workflow
  // The enhanced workflow (/wizard/enhance/{session_id}) returns a complete enhanced schematic,
  // so this function now just updates local state without making the deprecated API call
  const finalizeWizard = useCallback(async (): Promise<FinalizeResponse> => {
    console.warn('⚠️ DEPRECATED: finalizeWizard() is deprecated. Enhanced workflow already returns complete schematic.');

    try {
      dispatch({ type: 'SET_LOADING', payload: true });

      // Check if we have a valid session
      if (!state.session) {
        throw new SessionExpiredError();
      }

      // Create a successful finalization response without calling the deprecated endpoint
      const result: FinalizeResponse = {
        success: true,
        connection_count: state.connections.length,
        net_count: 0,
        component_count: state.components.length,
        validation_passed: state.validationResult ? state.validationResult.error_count === 0 : true,
        connections: state.connections,
        validation_summary: state.validationResult || {
          success: true,
          error_count: 0,
          warning_count: 0,
          info_count: 0,
          issues: [],
          validation_time: 0,
          passed_rules: [],
          failed_rules: []
        },
        generation_metadata: {
          total_time: 0,
          validation_time: 0
        }
      };

      // Update state to indicate finalization is complete
      dispatch({ type: 'SET_STEP', payload: WizardStep.FINALIZE });
      stopSessionMonitoring();

      // Clear recovery data
      clearSessionRecoveryData();
      dispatch({ type: 'SET_RECOVERY_DATA', payload: null });

      console.log('✅ Wizard finalized (using local state, no API call needed)');
      return result;

    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to finalize wizard';
      dispatch({ type: 'SET_ERROR', payload: errorMessage });
      throw error;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [state.session, state.connections, stopSessionMonitoring]);

  // ⚠️ DEPRECATED: Schematic generation is no longer needed with enhanced workflow
  // The enhanced workflow (/wizard/enhance/{session_id}) already returns a complete enhanced schematic,
  // so this function now just converts the stored schematic to a Blob for download
  const generateSchematic = useCallback(async (config?: { title?: string; company?: string; revision?: string }): Promise<Blob> => {
    console.warn('⚠️ DEPRECATED: generateSchematic() is deprecated. Enhanced workflow already returns complete schematic.');

    try {
      dispatch({ type: 'SET_LOADING', payload: true });

      // Check if we have a base schematic stored
      if (!state.baseSchematic) {
        throw new WizardError('No schematic available. Please use enhanced workflow to generate schematic.', 'NO_SCHEMATIC');
      }

      // Convert the stored schematic string to a Blob for download
      const schematicContent = state.baseSchematic;
      const blob = new Blob([schematicContent], { type: 'text/plain' });

      console.log('✅ Schematic blob created from stored content (no API call needed)');
      return blob;

    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to generate schematic blob';
      dispatch({ type: 'SET_ERROR', payload: errorMessage });
      throw error;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [state.baseSchematic]);

  const skipWizard = useCallback(async (): Promise<ComponentData[]> => {
    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      const result = await wizardAPI.skip(state.components);
      
      if (result.success) {
        stopSessionMonitoring();
        return result.components;
      } else {
        throw new WizardError('Skip wizard failed', 'SKIP_FAILED');
      }
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Failed to skip wizard';
      dispatch({ type: 'SET_ERROR', payload: errorMessage });
      throw error;
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [state.components, stopSessionMonitoring]);

  // Navigation
  const nextStep = useCallback(() => {
    const steps = Object.values(WizardStep);
    const currentIndex = steps.indexOf(state.currentStep);
    if (currentIndex < steps.length - 1) {
      dispatch({ type: 'SET_STEP', payload: steps[currentIndex + 1] });
    }
  }, [state.currentStep]);

  const previousStep = useCallback(() => {
    const steps = Object.values(WizardStep);
    const currentIndex = steps.indexOf(state.currentStep);
    if (currentIndex > 0) {
      dispatch({ type: 'SET_STEP', payload: steps[currentIndex - 1] });
    }
  }, [state.currentStep]);

  const goToStep = useCallback((step: WizardStep) => {
    dispatch({ type: 'SET_STEP', payload: step });
  }, []);

  // Base schematic management
  const setBaseSchematic = useCallback((schematic: string | null) => {
    dispatch({ type: 'SET_BASE_SCHEMATIC', payload: schematic });
  }, []);

  // Wizard session ID management (NEW - for enhanced workflow)
  const setWizardSessionId = useCallback((sessionId: string | null) => {
    dispatch({ type: 'SET_WIZARD_SESSION_ID', payload: sessionId });
  }, []);

  // Initialize from existing session ID (NEW - for enhanced workflow)
  const initializeFromExistingSession = useCallback((sessionId: string, bomComponents: ComponentData[], mode: WizardMode, projectName?: string) => {
    console.log('✅ Initializing wizard from existing BOM upload session:', sessionId);

    const enhancedSession: WizardSession = {
      session_id: sessionId,
      mode: mode,
      created_at: new Date().toISOString(),
      expires_at: new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
      is_expired: false,
      is_complete: false,
      project_name: projectName,
      component_count: bomComponents.length,
      connection_count: 0,
      progress: 0.0,
      current_step: WizardStep.CONNECTION_DEFINITION,
      last_activity: new Date().toISOString()
    };

    // Set all necessary state for enhanced workflow
    dispatch({ type: 'SET_SESSION', payload: enhancedSession });
    dispatch({ type: 'SET_MODE', payload: mode });
    dispatch({ type: 'SET_COMPONENTS', payload: bomComponents });
    dispatch({ type: 'SET_WIZARD_SESSION_ID', payload: sessionId });
    dispatch({ type: 'SET_STEP', payload: WizardStep.CONNECTION_DEFINITION });

    console.log('✅ Enhanced workflow session initialized with', bomComponents.length, 'components');
  }, []);

  // Utilities
  const clearError = useCallback(() => {
    dispatch({ type: 'SET_ERROR', payload: null });
  }, []);

  const refreshSession = useCallback(async () => {
    if (!state.session) {
      throw new SessionExpiredError();
    }

    try {
      console.log('🔄 Manual session refresh requested');
      
      // First refresh the session (heartbeat)
      await wizardAPI.refreshSession(state.session.session_id);
      
      // Then get updated status
      const sessionStatus = await wizardAPI.getSessionStatus(state.session.session_id);
      dispatch({ type: 'SET_SESSION', payload: sessionStatus });
      dispatch({ type: 'SET_LAST_SESSION_CHECK', payload: new Date().toISOString() });
      
      console.log('✅ Manual session refresh completed');
    } catch (error) {
      console.error('❌ Manual session refresh failed:', error);
      if (error instanceof SessionExpiredError) {
        dispatch({ type: 'SET_ERROR', payload: 'Session has expired. Please start a new wizard session or recover from backup.' });
        dispatch({ type: 'SET_SESSION', payload: null });
        dispatch({ type: 'SET_HEARTBEAT_STATUS', payload: false });
        stopSessionMonitoring();
      }
      throw error;
    }
  }, [state.session, stopSessionMonitoring]);

  // Context Value
  const contextValue: WizardContextValue = {
    // Session State
    session: state.session,
    isLoading: state.isLoading,
    error: state.error,
    sessionHeartbeatActive: state.sessionHeartbeatActive,
    sessionRecoveryData: state.sessionRecoveryData,
    lastSessionCheck: state.lastSessionCheck,
    wizardSessionId: state.wizardSessionId,  // NEW: Session ID from BOM upload

    // Wizard State
    currentStep: state.currentStep,
    mode: state.mode,

    // Data State
    components: state.components,
    connections: state.connections,
    suggestions: state.suggestions,
    validationResult: state.validationResult,
    baseSchematic: state.baseSchematic,
    
    // Actions
    initializeWizard,
    initializeWizardWithTestData,
    parseNaturalLanguage,
    enhanceDirect,
    getSuggestions,
    addConnection,
    applySuggestion,
    removeConnection,
    validateConnections,
    finalizeWizard,
    generateSchematic,
    skipWizard,
    
    // Navigation
    nextStep,
    previousStep,
    goToStep,

    // Utilities
    clearError,
    refreshSession,
    recoverSession,
    setBaseSchematic,
    setWizardSessionId,  // NEW: Set session ID from BOM upload
    initializeFromExistingSession,  // NEW: Initialize from existing session ID
  };

  return (
    <WizardContext.Provider value={contextValue}>
      {children}
    </WizardContext.Provider>
  );
};

// Hook for using the wizard context
export const useWizard = (): WizardContextValue => {
  const context = useContext(WizardContext);
  if (!context) {
    throw new Error('useWizard must be used within a WizardProvider');
  }
  return context;
};

export default WizardContext;