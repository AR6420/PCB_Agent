/**
 * Connection Wizard - Component Index
 * 
 * Exports all Connection Wizard components, types, and utilities
 * for easy importing throughout the application.
 */

// Main Components
export { default as ConnectionWizard } from './ConnectionWizard';
export { default as WizardSteps } from './WizardSteps';
export { WizardProvider, useWizard } from './WizardContext';
export { default as NaturalLanguageInput } from './NaturalLanguageInput';
export { default as ConnectionVisualizer } from './ConnectionVisualizer';
export { default as SuggestionsList } from './SuggestionsList';
export { default as ConnectionTable } from './ConnectionTable';
export { default as ValidationStatus } from './ValidationStatus';
export { default as WizardConfig } from './WizardConfig';

// Enhanced Components with Session Visualization and Debugging
export { EnhancedConnectionWizard } from './EnhancedConnectionWizard';
export { EnhancedWizardProvider, useEnhancedWizard } from './EnhancedWizardContext';
export { SessionStatusDisplay } from './SessionStatusDisplay';
export { DeveloperToolsPanel } from './DeveloperToolsPanel';
export { SessionRecoveryModal } from './SessionRecoveryModal';
export { SessionFeedback } from './SessionFeedback';
export { WizardDemo } from './WizardDemo';

// Services
export { sessionPersistence } from '../../services/sessionPersistence';

// Types
export type {
  // Enums
  WizardMode,
  WizardStep,
  ConnectionCategory,
  CircuitPattern,
  ValidationSeverity,
  
  // Core Interfaces
  ComponentPin,
  ComponentData,
  Connection,
  ConnectionSuggestion,
  ParsedIntent,
  NaturalLanguageResult,
  ValidationIssue,
  ValidationResult,
  WizardSession,
  
  // API Response Interfaces
  WizardInitResponse,
  SuggestionsResponse,
  AddConnectionResponse,
  FinalizeResponse,
  
  // Component Props
  ConnectionWizardProps,
  WizardStepsProps,
  WizardContextValue,
  WizardApiClient,
  WizardUIState,
  
  // Error Types
  WizardError,
  SessionExpiredError,
  ValidationError,
  
  // Session Visualization and Debug Types
  SessionStatus,
  APICall,
  SessionOperation,
  SessionRecoveryData,
  SessionListResponse,
  SessionInfo,
  SessionDebugStatus,
  SessionCleanupResponse
} from './ConnectionWizard.types';

// Session Persistence Types
export type { SessionPersistenceData } from '../../services/sessionPersistence';

// Re-export specific enums for easier access (avoiding duplicate type exports)
// Note: These are already exported as types above