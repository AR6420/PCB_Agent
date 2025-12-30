/**
 * Connection Wizard TypeScript Interfaces
 * 
 * Comprehensive type definitions for the Connection Wizard system
 * matching backend API models and frontend requirements.
 */

// Core Enums
export enum WizardMode {
  AI_ASSISTED = 'ai_assisted',
  SKIP = 'skip'
}

export enum WizardStep {
  WELCOME = 'welcome',
  CONNECTION_DEFINITION = 'connection_definition',
  FINALIZE = 'finalize'
}

export enum ConnectionCategory {
  POWER = 'power',
  SIGNAL = 'signal',
  GROUND = 'ground',
  CLOCK = 'clock',
  DATA = 'data',
  CONTROL = 'control',
  ANALOG = 'analog',
  COMMUNICATION = 'communication'
}

export enum CircuitPattern {
  LED_DRIVER = 'led_driver',
  I2C_BUS = 'i2c_bus',
  SPI_BUS = 'spi_bus',
  POWER_RAIL = 'power_rail',
  GROUND_PLANE = 'ground_plane',
  CRYSTAL_OSC = 'crystal_osc',
  RC_FILTER = 'rc_filter',
  VOLTAGE_DIVIDER = 'voltage_divider',
  PULL_UP = 'pull_up',
  PULL_DOWN = 'pull_down',
  DECOUPLING = 'decoupling',
  OTHER = 'other'
}

export enum ValidationSeverity {
  ERROR = 'error',
  WARNING = 'warning',
  INFO = 'info'
}

// Component and Pin Interfaces
export interface ComponentPin {
  component_ref: string;
  pin_id: string;
  pin_name?: string;
  pin_type?: 'input' | 'output' | 'bidirectional' | 'power' | 'ground';
  electrical_type?: 'digital' | 'analog' | 'power' | 'ground';
}

export interface ComponentData {
  reference: string;
  value: string;
  description: string;
  footprint?: string;
  manufacturer?: string;
  part_number?: string;
  type?: string;
  category?: string;
  pins?: ComponentPin[];
  // Additional BOM-related properties for compatibility
  designator?: string;
  part_name?: string;
  package?: string;
}

// Connection Interfaces
export interface Connection {
  id?: string;
  net_name: string;
  from_pin: ComponentPin;
  to_pins: ComponentPin[];
  category: ConnectionCategory;
  voltage_level?: number;
  current_rating?: number;
  impedance?: number;
  differential_pair?: boolean;
  description?: string;
  circuit_pattern?: CircuitPattern;
  metadata?: Record<string, any>;
}

// Connection Queue Item for Batch Input System
export interface ConnectionQueueItem {
  id: string;
  description: string;
  originalText: string;
  status: 'pending' | 'valid' | 'invalid';
  parsedConnection?: NaturalLanguageResult;
  createdAt: Date;
  orderIndex: number;
  validationErrors?: string[];
}

export interface ConnectionSuggestion {
  id?: string;
  connection: Connection;
  confidence: number;
  reasoning: string;
  circuit_pattern: CircuitPattern;
  ai_generated: boolean;
  suggested_by?: string;
  explanation?: string;
  metadata?: {
    analysis_time?: number;
    model_used?: string;
    pattern_confidence?: number;
  };
}

// Natural Language Processing
export interface ParsedIntent {
  intent_id: string;
  action: string;
  components: string[];
  nets?: string[];
  patterns?: CircuitPattern[];
  constraints?: Record<string, any>;
  confidence: number;
  original_text: string;
  // Additional properties based on usage
  source_component?: string;
  target_components?: string[];
  source_pins?: string[];
  target_pins?: string[];
  suggested_net_name?: string;
  circuit_pattern?: CircuitPattern;
  ambiguities?: any[];
}

export interface NaturalLanguageResult {
  success: boolean;
  confidence: number;
  intent?: ParsedIntent;
  suggestions?: string[];
  suggested_connections?: ConnectionSuggestion[];
  original_text?: string;
  error_message?: string;
  error?: string;
}

// Validation Interfaces
export interface ValidationIssue {
  id?: string;
  issue_id: string;
  rule_id: string;
  severity: ValidationSeverity;
  message: string;
  description?: string;
  affected_nets?: string[];
  affected_components?: string[];
  suggestions?: string[];
  fix_suggestion?: string;
  net_name?: string;
  component_ref?: string;
  metadata?: Record<string, any>;
}

export interface ValidationResult {
  success: boolean;
  error_count: number;
  warning_count: number;
  info_count: number;
  valid_connections_count?: number;
  invalid_connections_count?: number;
  issues: ValidationIssue[];
  validation_time: number;
  suggestions?: string[];
  overall_score?: number;
  passed_rules: string[];
  failed_rules: string[];
}

// Session Management
export interface WizardSession {
  session_id: string;
  mode: WizardMode;
  created_at: string;
  expires_at: string;
  is_expired: boolean;
  is_complete: boolean;
  project_name?: string;
  component_count: number;
  connection_count: number;
  progress: number; // 0.0 to 1.0
  current_step?: WizardStep;
  last_activity: string;
  components?: ComponentData[]; // Original BOM components for schematic generation
  metadata?: Record<string, any>;
}

// API Response Interfaces
export interface WizardInitResponse {
  success: boolean;
  session_id: string;
  mode: WizardMode;
  component_count: number;
  message: string;
  initial_suggestions?: ConnectionSuggestion[];
  estimated_connections?: number;
  ai_available: boolean;
  // Additional properties used by hook
  session?: WizardSession;
  components?: ComponentData[];
  initial_connections?: Connection[];
  suggestions?: ConnectionSuggestion[];
}

export interface SuggestionsResponse {
  success: boolean;
  suggestions: ConnectionSuggestion[];
  suggestion_count: number;
  ai_available: boolean;
  categories: Record<CircuitPattern, number>;
  confidence_stats: {
    average: number;
    high_confidence_count: number;
    medium_confidence_count: number;
    low_confidence_count: number;
  };
  generation_time: number;
}

export interface AddConnectionResponse {
  success: boolean;
  connection_id: string;
  connection?: Connection;
  message: string;
  validation_result?: ValidationResult;
  updated_count: number;
}

export interface SessionRefreshResponse {
  session_id: string;
  refreshed: boolean;
  new_expiration: string;
  extended_by_hours: number;
  refresh_timestamp: string;
}

export interface FinalizeResponse {
  success: boolean;
  connection_count: number;
  net_count: number;
  component_count: number;
  validation_passed: boolean;
  connections: Connection[];
  validation_summary: ValidationResult;
  schematic?: string;
  message?: string; // Optional message for enhanced workflow completion
  generation_metadata: {
    total_time: number;
    ai_usage_time?: number;
    validation_time: number;
  };
}

// History and Action Types
export interface WizardHistoryAction {
  type: 'suggestion' | 'add' | 'modify' | 'delete' | 'bulk' | 'natural_language' | 'session_refresh';
  timestamp: Date;
  data?: any;
  description?: string;
}

// Component Props Interfaces
export interface ConnectionWizardProps {
  bomData: ComponentData[];
  onComplete: (result: FinalizeResponse) => void;
  onSkip: (components: ComponentData[]) => void;
  mode?: WizardMode;
  projectName?: string;
  initialStep?: WizardStep;
  className?: string;
  onError?: (error: Error) => void;
  onStepChange?: (step: WizardStep) => void;
  baseSchematic?: string; // Complete base schematic content for LLM enhancement
  sessionId?: string; // Wizard session ID from BOM processing (NEW - for enhanced workflow)
}

export interface WizardStepsProps {
  currentStep: WizardStep;
  onStepChange: (step: WizardStep) => void;
  canProceed: boolean;
  isLoading?: boolean;
  steps?: Array<{
    step: WizardStep;
    title: string;
    description: string;
    optional?: boolean;
    skipInModes?: WizardMode[];
    icon?: string;
  }>;
}

// Session Recovery Data interface
export interface SessionRecoveryData {
  sessionId: string;
  mode: WizardMode;
  components: ComponentData[];
  connections: Connection[];
  timestamp: string;
  projectName?: string;
  bomData: ComponentData[];
  lastSavedAt: Date;
  componentCount: number;
  connectionCount: number;
}

export interface WizardContextValue {
  // Session State
  session: WizardSession | null;
  isLoading: boolean;
  error: string | null;
  sessionHeartbeatActive: boolean;
  sessionRecoveryData: SessionRecoveryData | null;
  lastSessionCheck: string | null;
  wizardSessionId: string | null;  // NEW: Session ID from BOM upload for enhanced workflow

  // Wizard State
  currentStep: WizardStep;
  mode: WizardMode;

  // Data State
  components: ComponentData[];
  connections: Connection[];
  suggestions: ConnectionSuggestion[];
  validationResult: ValidationResult | null;
  baseSchematic: string | null;
  
  // Actions
  initializeWizard: (bomData: ComponentData[], mode: WizardMode, projectName?: string) => Promise<void>;
  initializeWizardWithTestData: (mode?: WizardMode) => Promise<void>;
  parseNaturalLanguage: (text: string) => Promise<NaturalLanguageResult>;
  enhanceDirect: (text: string, baseSchematic?: string) => Promise<any>;
  getSuggestions: (intentId?: string, limit?: number) => Promise<void>;
  addConnection: (connection: Connection, validate?: boolean) => Promise<void>;
  applySuggestion: (suggestion: ConnectionSuggestion) => Promise<void>;
  removeConnection: (connectionId: string) => Promise<void>;
  validateConnections: () => Promise<void>;
  finalizeWizard: () => Promise<FinalizeResponse>;
  generateSchematic: (config?: { title?: string; company?: string; revision?: string }) => Promise<Blob>;
  skipWizard: () => Promise<ComponentData[]>;
  
  // Navigation
  nextStep: () => void;
  previousStep: () => void;
  goToStep: (step: WizardStep) => void;
  
  // Utilities
  clearError: () => void;
  refreshSession: () => Promise<void>;
  recoverSession: (recoveryData?: SessionRecoveryData) => Promise<boolean>;
  setBaseSchematic: (schematic: string | null) => void;
  setWizardSessionId: (sessionId: string | null) => void;  // NEW: Set session ID from BOM upload
  initializeFromExistingSession: (sessionId: string, bomComponents: ComponentData[], mode: WizardMode, projectName?: string) => void;  // NEW: Initialize from existing session ID
}

// Utility Types
export interface WizardApiClient {
  initialize: (bomData: ComponentData[], mode: WizardMode, projectName?: string) => Promise<WizardInitResponse>;
  parseNaturalLanguage: (sessionId: string, text: string) => Promise<NaturalLanguageResult>;
  enhanceDirect: (sessionId: string, text: string, baseSchematic?: string) => Promise<any>;
  getSuggestions: (sessionId: string, intentId?: string, limit?: number) => Promise<SuggestionsResponse>;
  addConnection: (sessionId: string, connection: Connection, validate?: boolean) => Promise<AddConnectionResponse>;
  removeConnection: (sessionId: string, connectionId: string) => Promise<{success: boolean; message: string}>;
  validateConnections: (sessionId: string) => Promise<ValidationResult>;
  finalize: (sessionId: string) => Promise<FinalizeResponse>;
  skip: (bomData: ComponentData[], projectName?: string) => Promise<{success: boolean; component_count: number; components: ComponentData[]}>;
  getSessionStatus: (sessionId: string) => Promise<WizardSession>;
  refreshSession: (sessionId: string) => Promise<{success: boolean; message: string}>;
}

// UI State Interfaces
export interface WizardUIState {
  showAdvanced: boolean;
  filterSuggestionsByConfidence: boolean;
  minimumConfidence: number;
  selectedSuggestions: Set<string>;
  naturalLanguageInput: string;
  showValidationDetails: boolean;
  autoApplyHighConfidence: boolean;
  enableRealTimeValidation: boolean;
}

// Error Types
export class WizardError extends Error {
  public code: string;
  public details?: any;
  
  constructor(message: string, code: string, details?: any) {
    super(message);
    this.name = 'WizardError';
    this.code = code;
    this.details = details;
  }
}

export class SessionExpiredError extends WizardError {
  constructor() {
    super('Wizard session has expired', 'SESSION_EXPIRED');
  }
}

export class ValidationError extends WizardError {
  constructor(message: string, validationResult?: ValidationResult) {
    super(message, 'VALIDATION_ERROR', validationResult);
  }
}

// Note: Types are already exported above with their declarations

// Session Visualization and Debug Types

export interface SessionStatus {
  sessionId: string;
  mode: string;
  isExpired: boolean;
  componentCount: number;
  connectionCount: number;
  createdAt: string;
  lastActivity: string;
  projectName: string;
  debugMode: boolean;
}

export interface APICall {
  id: string;
  timestamp: Date;
  method: string;
  url: string;
  sessionId?: string;
  status: 'pending' | 'success' | 'error';
  responseTime?: number;
  requestData?: any;
  responseData?: any;
  error?: string;
}

export interface SessionOperation {
  id: string;
  type: 'refresh' | 'save' | 'create' | 'restore' | 'api_call';
  status: 'pending' | 'success' | 'error';
  message: string;
  timestamp: Date;
  details?: string;
}

// Duplicate interface removed - unified above

// Debug API response types
export interface SessionListResponse {
  total_sessions: number;
  debug_mode: boolean;
  timeout_hours: number;
  sessions: SessionInfo[];
}

export interface SessionInfo {
  session_id: string;
  session_id_short: string;
  mode: string;
  component_count: number;
  connection_count: number;
  created_at: string;
  last_activity: string;
  is_complete: boolean;
  project_name: string;
  is_expired: boolean;
}

export interface SessionDebugStatus {
  session_id: string;
  mode: string;
  is_expired: boolean;
  component_count: number;
  connection_count: number;
  is_complete: boolean;
  created_at: string;
  last_activity: string;
  project_name: string;
  debug_mode: boolean;
}

export interface SessionCleanupResponse {
  debug_mode: boolean;
  expired_sessions_removed?: number;
  removed_session_ids?: string[];
  remaining_sessions?: number;
  message: string;
  total_sessions: number;
}