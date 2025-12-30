import React, { createContext, useContext, useReducer, useCallback, useEffect, useRef, useState } from 'react';
import { 
  WizardMode, 
  WizardStep, 
  Connection, 
  ValidationResult,
  ComponentData,
  ConnectionSuggestion,
  SessionStatus,
  APICall,
  SessionOperation,
  SessionRecoveryData,
  SessionListResponse,
  SessionDebugStatus,
  SessionCleanupResponse
} from './ConnectionWizard.types';
import { sessionPersistence, SessionPersistenceData } from '../../services/sessionPersistence';
import axios from 'axios';
import { API_BASE_URL } from '../../config/api';

// Enhanced Wizard State with debugging and visualization
interface EnhancedWizardState {
  // Core wizard state
  sessionId: string | null;
  mode: WizardMode | null;
  currentStep: WizardStep;
  components: ComponentData[];
  connections: Connection[];
  suggestions: ConnectionSuggestion[];
  validationResult: ValidationResult | null;
  isLoading: boolean;
  error: string | null;
  
  // Session visualization
  sessionStatus: SessionStatus | null;
  connectionStatus: 'connected' | 'connecting' | 'disconnected';
  lastRefreshTime: Date | null;
  
  // Developer tools
  apiCalls: APICall[];
  operations: SessionOperation[];
  developerToolsVisible: boolean;
  sessionDebugData: any;
  
  // Session recovery
  hasRecoverableSession: boolean;
  recoveryModalVisible: boolean;
  recoveryData: SessionRecoveryData | null;
  
  // UI state
  showSessionDebugInfo: boolean;
  isRefreshingSession: boolean;
}

const initialState: EnhancedWizardState = {
  // Core state
  sessionId: null,
  mode: null,
  currentStep: WizardStep.WELCOME,
  components: [],
  connections: [],
  suggestions: [],
  validationResult: null,
  isLoading: false,
  error: null,
  
  // Session visualization
  sessionStatus: null,
  connectionStatus: 'disconnected',
  lastRefreshTime: null,
  
  // Developer tools
  apiCalls: [],
  operations: [],
  developerToolsVisible: false,
  sessionDebugData: null,
  
  // Session recovery
  hasRecoverableSession: false,
  recoveryModalVisible: false,
  recoveryData: null,
  
  // UI state
  showSessionDebugInfo: false,
  isRefreshingSession: false,
};

// Enhanced action types
type WizardAction = 
  | { type: 'SET_LOADING'; payload: boolean }
  | { type: 'SET_ERROR'; payload: string | null }
  | { type: 'SET_SESSION_ID'; payload: string }
  | { type: 'SET_MODE'; payload: WizardMode }
  | { type: 'SET_STEP'; payload: WizardStep }
  | { type: 'SET_COMPONENTS'; payload: ComponentData[] }
  | { type: 'SET_CONNECTIONS'; payload: Connection[] }
  | { type: 'ADD_CONNECTION'; payload: Connection }
  | { type: 'REMOVE_CONNECTION'; payload: string }
  | { type: 'SET_SUGGESTIONS'; payload: ConnectionSuggestion[] }
  | { type: 'SET_VALIDATION_RESULT'; payload: ValidationResult }
  | { type: 'SET_SESSION_STATUS'; payload: SessionStatus }
  | { type: 'SET_CONNECTION_STATUS'; payload: 'connected' | 'connecting' | 'disconnected' }
  | { type: 'SET_LAST_REFRESH_TIME'; payload: Date }
  | { type: 'ADD_API_CALL'; payload: APICall }
  | { type: 'UPDATE_API_CALL'; payload: { id: string; updates: Partial<APICall> } }
  | { type: 'ADD_OPERATION'; payload: SessionOperation }
  | { type: 'REMOVE_OPERATION'; payload: string }
  | { type: 'TOGGLE_DEVELOPER_TOOLS'; payload?: boolean }
  | { type: 'SET_SESSION_DEBUG_DATA'; payload: any }
  | { type: 'SET_RECOVERABLE_SESSION'; payload: boolean }
  | { type: 'SET_RECOVERY_MODAL_VISIBLE'; payload: boolean }
  | { type: 'SET_RECOVERY_DATA'; payload: SessionRecoveryData | null }
  | { type: 'TOGGLE_SESSION_DEBUG_INFO'; payload?: boolean }
  | { type: 'SET_REFRESHING_SESSION'; payload: boolean }
  | { type: 'CLEAR_API_CALLS' }
  | { type: 'RESET_STATE' };

const wizardReducer = (state: EnhancedWizardState, action: WizardAction): EnhancedWizardState => {
  switch (action.type) {
    case 'SET_LOADING':
      return { ...state, isLoading: action.payload };
      
    case 'SET_ERROR':
      return { ...state, error: action.payload, isLoading: false };
      
    case 'SET_SESSION_ID':
      return { ...state, sessionId: action.payload };
      
    case 'SET_MODE':
      return { ...state, mode: action.payload };
      
    case 'SET_STEP':
      return { ...state, currentStep: action.payload };
      
    case 'SET_COMPONENTS':
      return { ...state, components: action.payload };
      
    case 'SET_CONNECTIONS':
      return { ...state, connections: action.payload };
      
    case 'ADD_CONNECTION':
      return { 
        ...state, 
        connections: [...state.connections, action.payload] 
      };
      
    case 'REMOVE_CONNECTION':
      return { 
        ...state, 
        connections: state.connections.filter(conn => conn.id !== action.payload) 
      };
      
    case 'SET_SUGGESTIONS':
      return { ...state, suggestions: action.payload };
      
    case 'SET_VALIDATION_RESULT':
      return { ...state, validationResult: action.payload };
      
    case 'SET_SESSION_STATUS':
      return { ...state, sessionStatus: action.payload };
      
    case 'SET_CONNECTION_STATUS':
      return { ...state, connectionStatus: action.payload };
      
    case 'SET_LAST_REFRESH_TIME':
      return { ...state, lastRefreshTime: action.payload };
      
    case 'ADD_API_CALL':
      return { 
        ...state, 
        apiCalls: [action.payload, ...state.apiCalls].slice(0, 50) // Keep last 50 calls
      };
      
    case 'UPDATE_API_CALL':
      return {
        ...state,
        apiCalls: state.apiCalls.map(call => 
          call.id === action.payload.id 
            ? { ...call, ...action.payload.updates }
            : call
        )
      };
      
    case 'ADD_OPERATION':
      return {
        ...state,
        operations: [action.payload, ...state.operations].slice(0, 20) // Keep last 20 operations
      };
      
    case 'REMOVE_OPERATION':
      return {
        ...state,
        operations: state.operations.filter(op => op.id !== action.payload)
      };
      
    case 'TOGGLE_DEVELOPER_TOOLS':
      return { 
        ...state, 
        developerToolsVisible: action.payload ?? !state.developerToolsVisible 
      };
      
    case 'SET_SESSION_DEBUG_DATA':
      return { ...state, sessionDebugData: action.payload };
      
    case 'SET_RECOVERABLE_SESSION':
      return { ...state, hasRecoverableSession: action.payload };
      
    case 'SET_RECOVERY_MODAL_VISIBLE':
      return { ...state, recoveryModalVisible: action.payload };
      
    case 'SET_RECOVERY_DATA':
      return { ...state, recoveryData: action.payload };
      
    case 'TOGGLE_SESSION_DEBUG_INFO':
      return { 
        ...state, 
        showSessionDebugInfo: action.payload ?? !state.showSessionDebugInfo 
      };
      
    case 'SET_REFRESHING_SESSION':
      return { ...state, isRefreshingSession: action.payload };
      
    case 'CLEAR_API_CALLS':
      return { ...state, apiCalls: [] };
      
    case 'RESET_STATE':
      return initialState;
      
    default:
      return state;
  }
};

// Enhanced Context Interface
interface EnhancedWizardContextValue extends EnhancedWizardState {
  // Core wizard actions
  initializeWizard: (bomData: ComponentData[], mode: WizardMode, projectName?: string) => Promise<void>;
  addConnection: (connection: Connection) => Promise<void>;
  removeConnection: (connectionId: string) => Promise<void>;
  validateConnections: () => Promise<ValidationResult>;
  finalizeWizard: () => Promise<void>;
  
  // Session management
  refreshSession: () => Promise<void>;
  getSessionStatus: () => Promise<SessionStatus | null>;
  checkRecoverableSession: () => void;
  
  // Session recovery
  restoreSession: (recoveryData: SessionRecoveryData) => Promise<void>;
  createNewSession: () => Promise<void>;
  dismissRecoveryModal: () => void;
  
  // Developer tools
  toggleDeveloperTools: (visible?: boolean) => void;
  clearApiLogs: () => void;
  exportLogs: () => void;
  dismissOperation: (operationId: string) => void;
  
  // Debug API calls
  listAllSessions: () => Promise<SessionListResponse>;
  getDebugSessionStatus: (sessionId: string) => Promise<SessionDebugStatus>;
  cleanupExpiredSessions: () => Promise<SessionCleanupResponse>;
  
  // UI actions
  toggleSessionDebugInfo: (show?: boolean) => void;
  setConnectionStatus: (status: 'connected' | 'connecting' | 'disconnected') => void;
}

const EnhancedWizardContext = createContext<EnhancedWizardContextValue | null>(null);

// Enhanced API client with simplified backend integration
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

export const EnhancedWizardProvider: React.FC<{ children: React.ReactNode }> = ({ children }): React.JSX.Element => {
  const [state, dispatch] = useReducer(wizardReducer, initialState);
  const operationIdRef = useRef(0);
  const apiCallIdRef = useRef(0);
  
  // Generate unique IDs
  const generateOperationId = () => `op_${++operationIdRef.current}`;
  const generateApiCallId = () => `api_${++apiCallIdRef.current}`;
  
  // Enhanced API call wrapper with tracking
  const trackApiCall = useCallback(async function<T>(
    method: string,
    url: string,
    data?: any,
    sessionId?: string
  ): Promise<T> {
    const callId = generateApiCallId();
    const startTime = Date.now();
    
    // Add API call to tracking
    const apiCall: APICall = {
      id: callId,
      timestamp: new Date(),
      method,
      url: `${API_BASE_URL}${url}`,
      sessionId,
      status: 'pending',
      requestData: data
    };
    
    dispatch({ type: 'ADD_API_CALL', payload: apiCall });
    dispatch({ type: 'SET_CONNECTION_STATUS', payload: 'connecting' });
    
    try {
      let response;
      
      switch (method.toUpperCase()) {
        case 'GET':
          response = await apiClient.get(url);
          break;
        case 'POST':
          response = await apiClient.post(url, data);
          break;
        case 'PUT':
          response = await apiClient.put(url, data);
          break;
        case 'DELETE':
          response = await apiClient.delete(url);
          break;
        default:
          throw new Error(`Unsupported method: ${method}`);
      }
      
      const responseTime = Date.now() - startTime;
      
      // Update API call with success
      dispatch({ 
        type: 'UPDATE_API_CALL', 
        payload: { 
          id: callId, 
          updates: { 
            status: 'success', 
            responseTime, 
            responseData: (response as any).data 
          } 
        } 
      });
      
      dispatch({ type: 'SET_CONNECTION_STATUS', payload: 'connected' });
      
      return (response as any).data;
      
    } catch (error: any) {
      const responseTime = Date.now() - startTime;
      const errorMessage = error.response?.data?.error || error.message || 'Unknown error';
      
      // Check if this is a session expiration error
      const isSessionExpired = (
        error.response?.status === 404 || 
        error.response?.status === 410 ||
        errorMessage.toLowerCase().includes('session') && 
        (errorMessage.toLowerCase().includes('expired') || 
         errorMessage.toLowerCase().includes('not found') ||
         errorMessage.toLowerCase().includes('timeout'))
      );
      
      if (isSessionExpired && sessionId) {
        console.log('Session expiration detected, attempting automatic recovery...');
        
        // Try to recover session automatically
        try {
          const recoveryData = sessionPersistence.getRecoveryData();
          
          if (recoveryData && recoveryData.bomData && recoveryData.bomData.length > 0) {
            console.log('Found recovery data, attempting session recovery...');
            
            const recoveryResponse = await apiClient.post('/api/v1/wizard/recover-session', {
              session_id: sessionId,
              bom_data: recoveryData.bomData,
              project_name: recoveryData.projectName || 'Recovered Project',
              mode: recoveryData.mode || 'AI_ASSISTED'
            });
            
            if ((recoveryResponse as any).data.success) {
              const newSessionId = (recoveryResponse as any).data.data.new_session_id;
              console.log(`Session recovered successfully. New session ID: ${newSessionId}`);
              
              // Update session ID throughout the application
              dispatch({ type: 'SET_SESSION_ID', payload: newSessionId });
              
              // Update recovery data with new session ID
              const updatedRecoveryData = {
                sessionId: newSessionId,
                bomData: recoveryData.bomData,
                connections: recoveryData.connections,
                projectName: recoveryData.projectName || 'PCB Project',
                mode: typeof recoveryData.mode === 'string' ? recoveryData.mode : 'AI_ASSISTED',
                userInteractions: [],
                metadata: {}
              };
              sessionPersistence.saveSession(updatedRecoveryData);
              
              // Retry the original API call with the new session ID
              console.log('Retrying original API call with new session ID...');
              
              const retryUrl = url.replace(sessionId, newSessionId);
              const retryData = data ? { ...data, session_id: newSessionId } : undefined;
              
              const retryResponse = await trackApiCall<T>(method, retryUrl, retryData, newSessionId);
              return retryResponse;
              
            } else {
              console.error('Session recovery failed:', (recoveryResponse as any).data.message);
            }
          } else {
            console.log('No recovery data found, cannot auto-recover session');
          }
        } catch (recoveryError: any) {
          console.error('Automatic session recovery failed:', recoveryError);
          
          // If recovery fails, show recovery modal for user intervention
          const recoveryData = sessionPersistence.getRecoveryData();
          if (recoveryData) {
            // Convert SessionPersistenceData to SessionRecoveryData
            const fullRecoveryData: SessionRecoveryData = {
              sessionId: recoveryData.sessionId,
              mode: recoveryData.mode as WizardMode,
              components: recoveryData.bomData,
              connections: recoveryData.connections,
              timestamp: new Date(recoveryData.savedAt || Date.now()).toISOString(),
              projectName: recoveryData.projectName,
              bomData: recoveryData.bomData,
              lastSavedAt: new Date(recoveryData.savedAt || Date.now()),
              componentCount: recoveryData.bomData?.length || 0,
              connectionCount: recoveryData.connections?.length || 0
            };
            dispatch({ type: 'SET_RECOVERY_DATA', payload: fullRecoveryData });
            dispatch({ type: 'SET_RECOVERY_MODAL_VISIBLE', payload: true });
          }
        }
      }
      
      // Update API call with error
      dispatch({ 
        type: 'UPDATE_API_CALL', 
        payload: { 
          id: callId, 
          updates: { 
            status: 'error', 
            responseTime,
            error: errorMessage,
            responseData: error.response?.data
          } 
        } 
      });
      
      dispatch({ type: 'SET_CONNECTION_STATUS', payload: 'disconnected' });
      throw error;
    }
  }, []);
  
  // Add operation tracking
  const addOperation = useCallback((
    type: SessionOperation['type'], 
    message: string, 
    details?: string
  ) => {
    const operation: SessionOperation = {
      id: generateOperationId(),
      type,
      status: 'pending',
      message,
      timestamp: new Date(),
      details
    };
    
    dispatch({ type: 'ADD_OPERATION', payload: operation });
    return operation.id;
  }, []);
  
  const updateOperationStatus = useCallback((
    operationId: string, 
    status: 'success' | 'error', 
    details?: string
  ) => {
    dispatch({ 
      type: 'ADD_OPERATION', 
      payload: {
        id: operationId,
        type: 'api_call',
        status,
        message: status === 'success' ? 'Operation completed' : 'Operation failed',
        timestamp: new Date(),
        details
      }
    });
  }, []);
  
  // Initialize wizard with simplified backend
  const initializeWizard = useCallback(async (
    bomData: ComponentData[], 
    mode: WizardMode, 
    projectName?: string
  ) => {
    const operationId = addOperation('create', `Initializing ${mode} session`);
    
    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      
      const response = await trackApiCall('POST', '/api/v1/wizard/init', {
        bom_data: bomData,
        mode,
        project_name: projectName || 'PCB Project'
      });
      
      if ((response as any).success) {
        dispatch({ type: 'SET_SESSION_ID', payload: (response as any).data.session_id });
        dispatch({ type: 'SET_MODE', payload: mode });
        dispatch({ type: 'SET_COMPONENTS', payload: bomData });
        dispatch({ type: 'SET_STEP', payload: WizardStep.CONNECTION_DEFINITION });
        
        // Save session to localStorage
        sessionPersistence.autoSaveSession({
          sessionId: (response as any).data.session_id,
          bomData,
          connections: [],
          projectName: projectName || 'PCB Project',
          mode,
          userInteractions: [],
          metadata: (response as any).data
        });
        
        updateOperationStatus(operationId, 'success', `Session ${(response as any).data.session_id.substring(0, 8)}... created`);
        await getSessionStatus();
      }
      
    } catch (error: any) {
      const errorMessage = error.response?.data?.error || error.message;
      dispatch({ type: 'SET_ERROR', payload: errorMessage });
      updateOperationStatus(operationId, 'error', errorMessage);
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [addOperation, trackApiCall, updateOperationStatus]);
  
  // Get session status with simplified backend
  const getSessionStatus = useCallback(async (): Promise<SessionStatus | null> => {
    if (!state.sessionId) return null;
    
    try {
      const response = await trackApiCall(
        'GET', 
        `/api/v1/wizard/debug/session/${state.sessionId}/status`, 
        undefined, 
        state.sessionId
      );
      
      if ((response as any).success) {
        const status: SessionStatus = {
          sessionId: (response as any).data.session_id,
          mode: (response as any).data.mode,
          isExpired: (response as any).data.is_expired,
          componentCount: (response as any).data.component_count,
          connectionCount: (response as any).data.connection_count,
          createdAt: (response as any).data.created_at,
          lastActivity: (response as any).data.last_activity,
          projectName: (response as any).data.project_name,
          debugMode: (response as any).data.debug_mode
        };
        
        dispatch({ type: 'SET_SESSION_STATUS', payload: status });
        return status;
      }
      
    } catch (error: any) {
      console.error('Failed to get session status:', error);
    }
    
    return null;
  }, [state.sessionId, trackApiCall]);
  
  // Refresh session with simplified backend
  const refreshSession = useCallback(async () => {
    if (!state.sessionId) return;
    
    const operationId = addOperation('refresh', 'Refreshing session');
    
    try {
      dispatch({ type: 'SET_REFRESHING_SESSION', payload: true });
      
      const response = await trackApiCall(
        'POST', 
        `/api/v1/wizard/debug/session/${state.sessionId}/refresh`, 
        {}, 
        state.sessionId
      );
      
      if ((response as any).success) {
        dispatch({ type: 'SET_LAST_REFRESH_TIME', payload: new Date() });
        updateOperationStatus(operationId, 'success', 'Session refreshed successfully');
        await getSessionStatus();
      }
      
    } catch (error: any) {
      const errorMessage = error.response?.data?.error || error.message;
      updateOperationStatus(operationId, 'error', errorMessage);
    } finally {
      dispatch({ type: 'SET_REFRESHING_SESSION', payload: false });
    }
  }, [state.sessionId, addOperation, trackApiCall, updateOperationStatus, getSessionStatus]);
  
  // Session recovery implementation
  const checkRecoverableSession = useCallback(() => {
    const recoveryData = sessionPersistence.getRecoveryData();
    
    if (recoveryData) {
      const sessionRecoveryData: SessionRecoveryData = {
        sessionId: recoveryData.sessionId,
        mode: recoveryData.mode as WizardMode,
        components: recoveryData.bomData,
        connections: recoveryData.connections,
        timestamp: recoveryData.savedAt.toString(),
        projectName: recoveryData.projectName,
        bomData: recoveryData.bomData,
        lastSavedAt: new Date(recoveryData.savedAt),
        componentCount: recoveryData.componentCount,
        connectionCount: recoveryData.connectionCount
      };
      
      dispatch({ type: 'SET_RECOVERY_DATA', payload: sessionRecoveryData });
      dispatch({ type: 'SET_RECOVERABLE_SESSION', payload: true });
      dispatch({ type: 'SET_RECOVERY_MODAL_VISIBLE', payload: true });
    }
  }, []);
  
  // Restore session from recovery data using the new recovery endpoint
  const restoreSession = useCallback(async (recoveryData: SessionRecoveryData) => {
    const operationId = addOperation('restore', `Restoring session: ${recoveryData.projectName}`);
    
    try {
      dispatch({ type: 'SET_LOADING', payload: true });
      
      // Try to use the session recovery endpoint first
      try {
        const recoveryResponse = await trackApiCall('POST', '/api/v1/wizard/recover-session', {
          session_id: recoveryData.sessionId,
          bom_data: recoveryData.bomData,
          project_name: recoveryData.projectName,
          mode: recoveryData.mode || 'AI_ASSISTED'
        });
        
        if ((recoveryResponse as any).success) {
          const newSessionId = (recoveryResponse as any).data.new_session_id;
          console.log(`Session recovered via API. New session ID: ${newSessionId}`);
          
          // Update session state with recovered session
          dispatch({ type: 'SET_SESSION_ID', payload: newSessionId });
          dispatch({ type: 'SET_MODE', payload: recoveryData.mode as WizardMode });
          dispatch({ type: 'SET_COMPONENTS', payload: recoveryData.bomData });
          dispatch({ type: 'SET_STEP', payload: WizardStep.CONNECTION_DEFINITION });
          
          // Restore connections if any
          if (recoveryData.connections.length > 0) {
            dispatch({ type: 'SET_CONNECTIONS', payload: recoveryData.connections });
          }
          
          // Update localStorage with new session ID
          const updatedRecoveryData = {
            sessionId: newSessionId,
            bomData: recoveryData.bomData,
            connections: recoveryData.connections,
            projectName: recoveryData.projectName || 'PCB Project',
            mode: typeof recoveryData.mode === 'string' ? recoveryData.mode : 'AI_ASSISTED',
            userInteractions: [],
            metadata: {}
          };
          sessionPersistence.saveSession(updatedRecoveryData);
          
          updateOperationStatus(operationId, 'success', 'Session recovered successfully via API');
          dispatch({ type: 'SET_RECOVERY_MODAL_VISIBLE', payload: false });
          return;
        }
      } catch (apiError: any) {
        console.warn('API session recovery failed, falling back to manual initialization:', apiError);
      }
      
      // Fallback to manual session initialization if API recovery fails
      console.log('Using fallback session initialization...');
      
      // Initialize new session with recovered data
      await initializeWizard(recoveryData.bomData, recoveryData.mode as WizardMode, recoveryData.projectName);
      
      // Restore connections if any
      if (recoveryData.connections.length > 0) {
        dispatch({ type: 'SET_CONNECTIONS', payload: recoveryData.connections });
      }
      
      updateOperationStatus(operationId, 'success', 'Session restored successfully (manual initialization)');
      dispatch({ type: 'SET_RECOVERY_MODAL_VISIBLE', payload: false });
      
    } catch (error: any) {
      const errorMessage = error.response?.data?.error || error.message;
      updateOperationStatus(operationId, 'error', errorMessage);
    } finally {
      dispatch({ type: 'SET_LOADING', payload: false });
    }
  }, [addOperation, initializeWizard, updateOperationStatus, trackApiCall]);
  
  // Create new session (discard recovery data)
  const createNewSession = useCallback(async () => {
    if (state.recoveryData) {
      await initializeWizard(
        state.recoveryData.bomData, 
        state.recoveryData.mode as WizardMode, 
        state.recoveryData.projectName
      );
    }
    dispatch({ type: 'SET_RECOVERY_MODAL_VISIBLE', payload: false });
  }, [state.recoveryData, initializeWizard]);
  
  // Dismiss recovery modal
  const dismissRecoveryModal = useCallback(() => {
    dispatch({ type: 'SET_RECOVERY_MODAL_VISIBLE', payload: false });
    sessionPersistence.clearCurrentSession();
  }, []);
  
  // Debug API implementations
  const listAllSessions = useCallback(async (): Promise<SessionListResponse> => {
    const response = await trackApiCall('GET', '/api/v1/wizard/debug/sessions');
    return (response as any).data;
  }, [trackApiCall]);
  
  const getDebugSessionStatus = useCallback(async (sessionId: string): Promise<SessionDebugStatus> => {
    const response = await trackApiCall('GET', `/api/v1/wizard/debug/session/${sessionId}/status`, undefined, sessionId);
    return (response as any).data;
  }, [trackApiCall]);
  
  const cleanupExpiredSessions = useCallback(async (): Promise<SessionCleanupResponse> => {
    const response = await trackApiCall('POST', '/api/v1/wizard/debug/cleanup-sessions');
    return (response as any).data;
  }, [trackApiCall]);
  
  // Developer tools functions
  const toggleDeveloperTools = useCallback((visible?: boolean) => {
    dispatch({ type: 'TOGGLE_DEVELOPER_TOOLS', payload: visible });
  }, []);
  
  const clearApiLogs = useCallback(() => {
    dispatch({ type: 'CLEAR_API_CALLS' });
  }, []);
  
  const exportLogs = useCallback(() => {
    const logData = {
      apiCalls: state.apiCalls,
      operations: state.operations,
      sessionStatus: state.sessionStatus,
      timestamp: new Date().toISOString()
    };
    
    const blob = new Blob([JSON.stringify(logData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `wizard_debug_${new Date().toISOString().slice(0, 19)}.json`;
    link.click();
    URL.revokeObjectURL(url);
  }, [state.apiCalls, state.operations, state.sessionStatus]);
  
  const dismissOperation = useCallback((operationId: string) => {
    dispatch({ type: 'REMOVE_OPERATION', payload: operationId });
  }, []);
  
  // UI state functions
  const toggleSessionDebugInfo = useCallback((show?: boolean) => {
    dispatch({ type: 'TOGGLE_SESSION_DEBUG_INFO', payload: show });
  }, []);
  
  const setConnectionStatus = useCallback((status: 'connected' | 'connecting' | 'disconnected') => {
    dispatch({ type: 'SET_CONNECTION_STATUS', payload: status });
  }, []);
  
  // Check for recoverable session on mount
  useEffect(() => {
    checkRecoverableSession();
  }, [checkRecoverableSession]);
  
  // Auto-save session state
  useEffect(() => {
    if (state.sessionId && state.components.length > 0) {
      sessionPersistence.autoSaveSession({
        sessionId: state.sessionId,
        bomData: state.components,
        connections: state.connections,
        projectName: state.sessionStatus?.projectName || 'PCB Project',
        mode: state.mode || WizardMode.AI_ASSISTED,
        userInteractions: [],
        metadata: {
          sessionStatus: state.sessionStatus,
          lastRefresh: state.lastRefreshTime
        }
      });
    }
  }, [state.sessionId, state.components, state.connections, state.sessionStatus, state.lastRefreshTime, state.mode]);
  
  // Placeholder implementations for missing core functions
  const addConnection = useCallback(async (connection: Connection) => {
    // Implementation would call trackApiCall to add connection
    dispatch({ type: 'ADD_CONNECTION', payload: connection });
  }, []);
  
  const removeConnection = useCallback(async (connectionId: string) => {
    // Implementation would call trackApiCall to remove connection
    dispatch({ type: 'REMOVE_CONNECTION', payload: connectionId });
  }, []);
  
  const validateConnections = useCallback(async (): Promise<ValidationResult> => {
    // Implementation would call trackApiCall to validate connections
    const mockResult: ValidationResult = {
      success: true,
      error_count: 0,
      warning_count: 0,
      info_count: 0,
      issues: [],
      validation_time: 0,
      passed_rules: [],
      failed_rules: []
    };
    dispatch({ type: 'SET_VALIDATION_RESULT', payload: mockResult });
    return mockResult;
  }, []);
  
  const finalizeWizard = useCallback(async () => {
    // Implementation would call trackApiCall to finalize wizard
    console.log('Finalizing wizard...');
  }, []);
  
  const contextValue: EnhancedWizardContextValue = {
    ...state,
    
    // Core wizard actions
    initializeWizard,
    addConnection,
    removeConnection,
    validateConnections,
    finalizeWizard,
    
    // Session management
    refreshSession,
    getSessionStatus,
    checkRecoverableSession,
    
    // Session recovery
    restoreSession,
    createNewSession,
    dismissRecoveryModal,
    
    // Developer tools
    toggleDeveloperTools,
    clearApiLogs,
    exportLogs,
    dismissOperation,
    
    // Debug API calls
    listAllSessions,
    getDebugSessionStatus,
    cleanupExpiredSessions,
    
    // UI actions
    toggleSessionDebugInfo,
    setConnectionStatus,
  };
  
  return (
    <EnhancedWizardContext.Provider value={contextValue}>
      {children}
    </EnhancedWizardContext.Provider>
  );
};

export const useEnhancedWizard = () => {
  const context = useContext(EnhancedWizardContext);
  if (!context) {
    throw new Error('useEnhancedWizard must be used within an EnhancedWizardProvider');
  }
  return context;
};

export default EnhancedWizardContext;