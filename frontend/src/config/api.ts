/**
 * Centralized API Configuration
 * 
 * This file contains all API-related constants and configurations
 * to ensure consistency across the application.
 */

// Base API URL configuration
export const API_BASE_URL = process.env.REACT_APP_API_URL || 'http://localhost:3010';
export const WS_BASE_URL = process.env.REACT_APP_WS_URL || 'ws://localhost:3010';

// API version
export const API_VERSION = 'v1';

// Complete base URL with version
export const API_URL = `${API_BASE_URL}/api/${API_VERSION}`;

// BOM (Bill of Materials) Endpoints
export const BOM_ENDPOINTS = {
  // Enhanced BOM parsing with intelligent component detection
  PARSE: `${API_URL}/bom/parse`,
  
  // BOM to S-expression conversion with circuit symbols (legacy)
  CONVERT: `${API_URL}/bom/convert`,
  
  // BOM to S-expression conversion with net labels (NEW - professional connectivity)
  CONVERT_WITH_LABELS: `${API_URL}/bom/convert-with-labels`,
  
  // BOM upload (legacy endpoint, if needed)
  UPLOAD: `${API_URL}/bom/upload`,
  
  // BOM validation
  VALIDATE: `${API_URL}/bom/validate`,
  
  // Component type detection
  DETECT_TYPES: `${API_URL}/bom/detect-types`,
  
  // Enhanced processing pipeline
  PROCESS: `${API_URL}/bom/process`,
  
  // LLM status endpoint
  LLM_STATUS: `${API_URL}/bom/llm-status`,
} as const;

// Library Management Endpoints  
export const LIBRARY_ENDPOINTS = {
  // Search component libraries
  SEARCH: `${API_URL}/library/bom/match`,
  
  // Get component details
  COMPONENT: `${API_URL}/library/component`,
  
  // Get footprint libraries
  FOOTPRINTS: `${API_URL}/library/footprints`,
  
  // Get symbol libraries
  SYMBOLS: `${API_URL}/library/symbols`,
  
  // Library initialization
  INIT: `${API_URL}/library/init`,
  
  // Library status
  STATUS: `${API_URL}/library/status`,
} as const;

// Routing Endpoints
export const ROUTING_ENDPOINTS = {
  // Start routing job
  START: `${API_URL}/routing/start`,
  
  // Get routing progress
  PROGRESS: `${API_URL}/routing/progress`,
  
  // Get routing results
  RESULTS: `${API_URL}/routing/results`,
  
  // Cancel routing job
  CANCEL: `${API_URL}/routing/cancel`,
  
  // Routing configuration
  CONFIG: `${API_URL}/routing/config`,
  
  // WebSocket for real-time updates
  WS: `${WS_BASE_URL}/ws/routing`,
} as const;

// Netlist Endpoints
export const NETLIST_ENDPOINTS = {
  // Upload netlist
  UPLOAD: `${API_URL}/netlist/upload`,
  
  // Parse netlist
  PARSE: `${API_URL}/netlist/parse`,
  
  // Validate netlist
  VALIDATE: `${API_URL}/netlist/validate`,
  
  // Convert netlist formats
  CONVERT: `${API_URL}/netlist/convert`,
} as const;

// Health Check and System Endpoints
export const SYSTEM_ENDPOINTS = {
  // Health check
  HEALTH: `${API_BASE_URL}/health`,
  
  // System status
  STATUS: `${API_URL}/system/status`,
  
  // System information
  INFO: `${API_URL}/system/info`,
  
  // Version information
  VERSION: `${API_URL}/system/version`,
} as const;

// Export Endpoints
export const EXPORT_ENDPOINTS = {
  // Export KiCad files
  KICAD: `${API_URL}/export/kicad`,
  
  // Export Gerber files
  GERBER: `${API_URL}/export/gerber`,
  
  // Export PDF
  PDF: `${API_URL}/export/pdf`,
  
  // Export BOM
  BOM: `${API_URL}/export/bom`,
} as const;

// S-Expression Endpoints
export const SEXPRESSION_ENDPOINTS = {
  // Generate S-expression
  GENERATE: `${API_URL}/sexp/generate`,
  
  // Validate S-expression
  VALIDATE: `${API_URL}/sexp/validate`,
  
  // Parse S-expression
  PARSE: `${API_URL}/sexp/parse`,
  
  // Convert S-expression
  CONVERT: `${API_URL}/sexp/convert`,
} as const;

// LLM Service Endpoints
export const LLM_ENDPOINTS = {
  // LLM service status
  STATUS: `${API_URL}/llm/status`,
  
  // Available models
  MODELS: `${API_URL}/llm/models`,
  
  // Test LLM connectivity
  TEST: `${API_URL}/llm/test`,
} as const;

// Connection Wizard Endpoints (Enhanced Workflow - January 2025)
export const WIZARD_ENDPOINTS = {
  // ============================================================================
  // ✅ PRODUCTION READY: Enhanced Two-Step Workflow (USE THIS)
  // ============================================================================

  /**
   * Step 2: Enhance base schematic with user connections
   *
   * ✅ VERIFIED: Preserves ALL components (20/20 tested)
   * ✅ Uses FIXED LangChain service with hybrid approach:
   *    - LLM generates connections
   *    - Programmatic component preservation
   *
   * Migration from legacy workflow:
   * - OLD: POST /wizard/init → POST /wizard/session/{id}/finalize → POST /wizard/session/{id}/generate-schematic
   * - NEW: POST /bom/convert-with-labels?enable_wizard=true → POST /wizard/enhance/{session_id}
   *
   * @example
   * // Step 1: Generate base schematic
   * const step1 = await axios.post(`${BOM_ENDPOINTS.CONVERT_WITH_LABELS}?enable_wizard=true`, formData);
   * const { wizard_session_id } = step1.data;
   *
   * // Step 2: Enhance with user connections
   * const step2 = await axios.post(WIZARD_ENDPOINTS.ENHANCE(wizard_session_id), {
   *   user_connections: "Connect LED D1 to MCU U1 pin 5 through resistor R2",
   *   model: "gpt-oss:120b"
   * });
   */
  ENHANCE: (sessionId: string) => `${API_URL}/wizard/enhance/${sessionId}`,

  // ============================================================================
  // ❌ DEPRECATED: Legacy Multi-Step Wizard Endpoints (DO NOT USE)
  // Deprecated: January 2025 - Replaced by enhanced two-step workflow
  // ============================================================================

  /**
   * ❌ DEPRECATED: Initialize wizard session
   *
   * CRITICAL ISSUES:
   * - Returns 404 (endpoint removed from backend)
   * - Can lose/duplicate components (8 → 5 in testing)
   * - Session management conflicts
   *
   * Migration: Use enable_wizard=true with BOM upload instead
   * @deprecated Use POST /bom/convert-with-labels?enable_wizard=true
   */
  INITIALIZE: `${API_URL}/wizard/initialize`,

  /**
   * ❌ DEPRECATED: Session management endpoint
   *
   * CRITICAL ISSUES:
   * - Returns 404 (endpoint removed from backend)
   * - Session state managed automatically in new workflow
   *
   * Migration: Sessions created automatically with enable_wizard=true
   * @deprecated Sessions managed automatically by enhanced workflow
   */
  SESSION: (sessionId: string) => `${API_URL}/wizard/session/${sessionId}`,

  /**
   * ❌ DEPRECATED: Natural language parsing
   *
   * CRITICAL ISSUES:
   * - Returns 404 (endpoint removed from backend)
   * - Parsing now integrated into ENHANCE endpoint
   *
   * Migration: Pass user_connections string to ENHANCE endpoint
   * @deprecated Use WIZARD_ENDPOINTS.ENHANCE() with user_connections parameter
   */
  PARSE: (sessionId: string) => `${API_URL}/wizard/session/${sessionId}/parse`,

  /**
   * ❌ DEPRECATED: Direct LLM enhancement
   *
   * CRITICAL ISSUES:
   * - Returns 404 (endpoint removed from backend)
   * - Component preservation not guaranteed
   *
   * Migration: Use ENHANCE endpoint with verified component preservation
   * @deprecated Use WIZARD_ENDPOINTS.ENHANCE() instead
   */
  ENHANCE_DIRECT: (sessionId: string) => `${API_URL}/wizard/session/${sessionId}/enhance-direct`,

  /**
   * ❌ DEPRECATED: AI connection suggestions
   *
   * CRITICAL ISSUES:
   * - Returns 404 (endpoint removed from backend)
   * - Suggestions now generated by ENHANCE endpoint
   *
   * Migration: ENHANCE endpoint handles suggestions internally
   * @deprecated Use WIZARD_ENDPOINTS.ENHANCE() for AI-powered connections
   */
  SUGGESTIONS: (sessionId: string) => `${API_URL}/wizard/session/${sessionId}/suggestions`,

  /**
   * ❌ DEPRECATED: Connection management
   *
   * CRITICAL ISSUES:
   * - Returns 404 (endpoint removed from backend)
   * - Connection state managed by ENHANCE endpoint
   *
   * Migration: Pass all connections to ENHANCE endpoint at once
   * @deprecated Use WIZARD_ENDPOINTS.ENHANCE() with user_connections parameter
   */
  CONNECTIONS: (sessionId: string) => `${API_URL}/wizard/session/${sessionId}/connections`,

  /**
   * ❌ DEPRECATED: Connection validation
   *
   * CRITICAL ISSUES:
   * - Returns 404 (endpoint removed from backend)
   * - Validation automatic in ENHANCE workflow
   *
   * Migration: ENHANCE endpoint validates automatically
   * @deprecated Validation handled automatically by WIZARD_ENDPOINTS.ENHANCE()
   */
  VALIDATE: (sessionId: string) => `${API_URL}/wizard/session/${sessionId}/validate`,

  /**
   * ❌ DEPRECATED: Finalize wizard session
   *
   * CRITICAL ISSUES:
   * - Returns 404 (endpoint removed from backend)
   * - Causes "Wizard session has expired" errors in frontend
   * - Session finalization automatic in new workflow
   *
   * Migration: ENHANCE endpoint returns complete enhanced schematic
   * @deprecated Use WIZARD_ENDPOINTS.ENHANCE() - returns complete result
   */
  FINALIZE: (sessionId: string) => `${API_URL}/wizard/session/${sessionId}/finalize`,

  /**
   * ❌ DEPRECATED: Generate schematic from wizard
   *
   * CRITICAL ISSUES:
   * - Returns 404 (endpoint removed from backend)
   * - Causes "Wizard session has expired" errors in frontend
   * - Can lose/duplicate components (8 → 5 in testing)
   * - Creates NEW schematic from scratch instead of enhancing existing
   *
   * Migration: ENHANCE endpoint returns complete enhanced schematic
   * @deprecated Use WIZARD_ENDPOINTS.ENHANCE() - preserves ALL components
   */
  GENERATE_SCHEMATIC: (sessionId: string) => `${API_URL}/wizard/session/${sessionId}/generate-schematic`,

  /**
   * ❌ DEPRECATED: Base schematic storage endpoints
   *
   * CRITICAL ISSUES:
   * - Returns 404 (endpoints removed from backend)
   * - Storage handled automatically by Supabase
   *
   * Migration: Base schematic stored automatically with enable_wizard=true
   * @deprecated Storage handled automatically by enhanced workflow
   */
  STORE_BASE_SCHEMATIC: `${API_URL}/wizard/store-base-schematic`,
  RETRIEVE_BASE_SCHEMATIC: (sessionId: string) => `${API_URL}/wizard/retrieve-base-schematic/${sessionId}`,

  /**
   * ❌ DEPRECATED: Test endpoints
   *
   * CRITICAL ISSUES:
   * - Returns 404 (endpoints removed from backend)
   * - No longer maintained
   *
   * Migration: Use standard workflow for testing
   * @deprecated Use production workflow for testing
   */
  TEST_INIT: `${API_URL}/wizard/test-init`,
  TEST_PARSE: `${API_URL}/wizard/test-parse`,
} as const;

// HTTP Request Configuration
export const REQUEST_CONFIG = {
  // Default timeout (60 seconds for BOM processing and routing)
  TIMEOUT: 60000,

  // ✅ PERFORMANCE FIX: Increased from 120s to 300s to match backend LLM timeout
  // Extended timeout for LLM generation (5 minutes)
  LLM_TIMEOUT: 300000,  // ✅ CHANGED: 300 seconds (was 120 seconds)

  // ✅ WIZARD-SPECIFIC: Enhanced workflow timeout for AI processing
  // Wizard enhancement timeout (5 minutes for LLM schematic enhancement)
  WIZARD_TIMEOUT: 300000,  // ✅ NEW: Match backend direct_langchain_service.py timeout

  // Parsing timeout (30 seconds)
  PARSE_TIMEOUT: 30000,
  
  // Default headers
  HEADERS: {
    'Content-Type': 'application/json',
  },
  
  // Multipart form headers (for file uploads)
  MULTIPART_HEADERS: {
    'Content-Type': 'multipart/form-data',
  },
} as const;

// Error Messages
export const API_ERRORS = {
  NETWORK_ERROR: 'Network error. Cannot connect to backend server. Please check your connection and ensure the backend is running.',
  TIMEOUT_ERROR: 'Request timeout. The server is taking too long to respond.',
  SERVER_ERROR: 'Server error during processing. The service may be temporarily unavailable.',
  NOT_FOUND: 'Service not available. Please check if the backend server is running.',
  BAD_REQUEST: 'Invalid request. Please check your input data.',
  FILE_TOO_LARGE: 'File too large. Please use a smaller file.',
  UNSUPPORTED_FORMAT: 'Unsupported file format.',
} as const;

// WebSocket Configuration
export const WS_CONFIG = {
  // Reconnection attempts
  MAX_RECONNECT_ATTEMPTS: 5,
  
  // Reconnection delay (milliseconds)
  RECONNECT_DELAY: 1000,
  
  // Ping interval (milliseconds)
  PING_INTERVAL: 30000,
} as const;

// File Upload Configuration
export const UPLOAD_CONFIG = {
  // Maximum file size (10MB)
  MAX_FILE_SIZE: 10 * 1024 * 1024,
  
  // Supported BOM formats
  SUPPORTED_BOM_FORMATS: ['.csv', '.xlsx', '.xls', '.json'] as const,
  
  // Supported netlist formats
  SUPPORTED_NETLIST_FORMATS: ['.net', '.kicad_pcb', '.json'] as const,
} as const;

// Development and debugging
export const isDevelopment = process.env.NODE_ENV === 'development';
export const isProduction = process.env.NODE_ENV === 'production';

// Logging configuration
export const LOGGING = {
  ENABLED: isDevelopment,
  LEVEL: isDevelopment ? 'debug' : 'error',
} as const;

// Export all endpoints as a combined object for convenience
export const API_ENDPOINTS = {
  BOM: BOM_ENDPOINTS,
  LIBRARY: LIBRARY_ENDPOINTS,
  ROUTING: ROUTING_ENDPOINTS,
  NETLIST: NETLIST_ENDPOINTS,
  SYSTEM: SYSTEM_ENDPOINTS,
  EXPORT: EXPORT_ENDPOINTS,
  SEXPRESSION: SEXPRESSION_ENDPOINTS,
  LLM: LLM_ENDPOINTS,
  WIZARD: WIZARD_ENDPOINTS,
} as const;

// Helper function to build API URLs with query parameters
export const buildApiUrl = (endpoint: string, params?: Record<string, string | number | boolean>): string => {
  if (!params) return endpoint;
  
  const queryString = Object.entries(params)
    .filter(([, value]) => value !== undefined && value !== null)
    .map(([key, value]) => `${encodeURIComponent(key)}=${encodeURIComponent(String(value))}`)
    .join('&');
  
  return queryString ? `${endpoint}?${queryString}` : endpoint;
};

// Helper function to get error message by status code
export const getErrorMessage = (status: number, defaultMessage?: string): string => {
  switch (status) {
    case 400:
      return API_ERRORS.BAD_REQUEST;
    case 404:
      return API_ERRORS.NOT_FOUND;
    case 413:
      return API_ERRORS.FILE_TOO_LARGE;
    case 500:
      return API_ERRORS.SERVER_ERROR;
    case 502:
    case 503:
      return API_ERRORS.SERVER_ERROR;
    default:
      return defaultMessage || API_ERRORS.SERVER_ERROR;
  }
};

// Helper function to log API calls in development
export const logApiCall = (method: string, url: string, data?: any): void => {
  if (LOGGING.ENABLED) {
    console.log(`[API ${method.toUpperCase()}] ${url}`, data ? { data } : '');
  }
};

export default {
  API_BASE_URL,
  WS_BASE_URL,
  API_URL,
  API_ENDPOINTS,
  REQUEST_CONFIG,
  UPLOAD_CONFIG,
  buildApiUrl,
  getErrorMessage,
  logApiCall,
};