/**
 * useSchematicEnhancement Hook
 * 
 * Custom React hook for managing two-stage schematic enhancement workflow.
 * Provides complete integration with the SchematicEnhancementService for
 * React components with proper state management and error handling.
 * 
 * Features:
 * - Service instance management with dependency injection
 * - Method wrappers with error handling and state management
 * - Loading states and progress tracking
 * - Automatic cleanup and resource management
 * - TypeScript integration with comprehensive type safety
 */

import { useState, useRef, useCallback, useEffect } from 'react';
import { SchematicEnhancementService } from '../services/SchematicEnhancementService';
import type {
  TwoStageRequest,
  TwoStageResponse,
  BaseSchematicRequest,
  BaseSchematicResponse,
  EnhancementRequest,
  EnhancementResponse,
  ValidationRequest,
  ValidationResponse,
  ServiceStatus
} from '../services/SchematicEnhancementService';

export interface UseSchematicEnhancementOptions {
  /** Custom base URL for API requests */
  baseUrl?: string;
  
  /** Request timeout in milliseconds */
  timeout?: number;
  
  /** Enable automatic retry on failures */
  enableRetry?: boolean;
  
  /** Maximum number of retries */
  maxRetries?: number;
  
  /** Enable debug logging */
  debug?: boolean;
}

export interface UseSchematicEnhancementState {
  /** Current loading state */
  isLoading: boolean;
  
  /** Current error state */
  error: string | null;
  
  /** Last operation type */
  lastOperation: string | null;
  
  /** Operation progress (0-100) */
  progress: number;
  
  /** Performance metrics */
  metrics: {
    lastOperationTime: number;
    totalOperations: number;
    averageResponseTime: number;
    errorCount: number;
  };
}

export interface UseSchematicEnhancementReturn {
  /** SchematicEnhancementService instance */
  service: SchematicEnhancementService;
  
  /** Current hook state */
  state: UseSchematicEnhancementState;
  
  /** Generate complete two-stage schematic workflow */
  generateComplete: (request: TwoStageRequest) => Promise<TwoStageResponse>;
  
  /** Generate base schematic only */
  generateBase: (request: BaseSchematicRequest) => Promise<BaseSchematicResponse>;
  
  /** Enhance existing schematic with connections */
  enhance: (request: EnhancementRequest) => Promise<EnhancementResponse>;
  
  /** Validate schematic enhancement */
  validate: (request: ValidationRequest) => Promise<ValidationResponse>;
  
  /** Check service status */
  checkStatus: () => Promise<ServiceStatus>;
  
  /** Clear current error state */
  clearError: () => void;
  
  /** Reset hook state */
  reset: () => void;
  
  /** Manual loading state control */
  setLoading: (loading: boolean) => void;
}

const DEFAULT_OPTIONS: UseSchematicEnhancementOptions = {
  timeout: 60000,
  enableRetry: true,
  maxRetries: 3,
  debug: process.env.NODE_ENV === 'development'
};

/**
 * Custom hook for two-stage schematic enhancement workflow
 * 
 * @param options Configuration options for the hook
 * @returns Hook interface with service methods and state management
 */
export const useSchematicEnhancement = (
  options: UseSchematicEnhancementOptions = {}
): UseSchematicEnhancementReturn => {
  const config = { ...DEFAULT_OPTIONS, ...options };
  
  // Service instance with memoization
  const serviceRef = useRef<SchematicEnhancementService | null>(null);
  
  // Initialize service instance
  if (!serviceRef.current) {
    serviceRef.current = new SchematicEnhancementService(
      config.baseUrl || process.env.REACT_APP_API_URL || 'http://localhost:3010'
    );
  }
  
  // Hook state management
  const [state, setState] = useState<UseSchematicEnhancementState>({
    isLoading: false,
    error: null,
    lastOperation: null,
    progress: 0,
    metrics: {
      lastOperationTime: 0,
      totalOperations: 0,
      averageResponseTime: 0,
      errorCount: 0
    }
  });
  
  // Helper function to update metrics
  const updateMetrics = useCallback((operationTime: number, isError: boolean = false) => {
    setState(prev => {
      const newTotalOps = prev.metrics.totalOperations + 1;
      const newAvgTime = ((prev.metrics.averageResponseTime * prev.metrics.totalOperations) + operationTime) / newTotalOps;
      
      return {
        ...prev,
        metrics: {
          lastOperationTime: operationTime,
          totalOperations: newTotalOps,
          averageResponseTime: newAvgTime,
          errorCount: prev.metrics.errorCount + (isError ? 1 : 0)
        }
      };
    });
  }, []);
  
  // Helper function to handle operation wrapper
  const handleOperation = useCallback(async <T>(
    operationName: string,
    operation: () => Promise<T>
  ): Promise<T> => {
    const startTime = Date.now();
    
    setState(prev => ({
      ...prev,
      isLoading: true,
      error: null,
      lastOperation: operationName,
      progress: 0
    }));
    
    try {
      if (config.debug) {
        console.log(`[useSchematicEnhancement] Starting operation: ${operationName}`);
      }
      
      // Simulate progress for user feedback
      const progressInterval = setInterval(() => {
        setState(prev => ({
          ...prev,
          progress: Math.min(prev.progress + Math.random() * 20, 90)
        }));
      }, 500);
      
      const result = await operation();
      
      clearInterval(progressInterval);
      
      const operationTime = Date.now() - startTime;
      updateMetrics(operationTime, false);
      
      setState(prev => ({
        ...prev,
        isLoading: false,
        progress: 100,
        lastOperation: operationName
      }));
      
      if (config.debug) {
        console.log(`[useSchematicEnhancement] Completed operation: ${operationName} in ${operationTime}ms`);
      }
      
      // Clear progress after short delay
      setTimeout(() => {
        setState(prev => ({ ...prev, progress: 0 }));
      }, 1000);
      
      return result;
      
    } catch (error: any) {
      const operationTime = Date.now() - startTime;
      updateMetrics(operationTime, true);
      
      const errorMessage = error.message || `${operationName} failed`;
      
      setState(prev => ({
        ...prev,
        isLoading: false,
        error: errorMessage,
        progress: 0
      }));
      
      if (config.debug) {
        console.error(`[useSchematicEnhancement] Operation failed: ${operationName}`, error);
      }
      
      throw error;
    }
  }, [config.debug, updateMetrics]);
  
  // Wrapped service methods with state management
  const generateComplete = useCallback(async (request: TwoStageRequest): Promise<TwoStageResponse> => {
    return handleOperation('generateComplete', () => 
      serviceRef.current!.generateTwoStageSchematic(request)
    );
  }, [handleOperation]);
  
  const generateBase = useCallback(async (request: BaseSchematicRequest): Promise<BaseSchematicResponse> => {
    return handleOperation('generateBase', () => 
      serviceRef.current!.generateBaseSchematic(request)
    );
  }, [handleOperation]);
  
  const enhance = useCallback(async (request: EnhancementRequest): Promise<EnhancementResponse> => {
    return handleOperation('enhance', () => 
      serviceRef.current!.enhanceSchematic(request)
    );
  }, [handleOperation]);
  
  const validate = useCallback(async (request: ValidationRequest): Promise<ValidationResponse> => {
    return handleOperation('validate', () => 
      serviceRef.current!.validateSchematic(request)
    );
  }, [handleOperation]);
  
  const checkStatus = useCallback(async (): Promise<ServiceStatus> => {
    return handleOperation('checkStatus', () => 
      serviceRef.current!.getServiceStatus()
    );
  }, [handleOperation]);
  
  // State management methods
  const clearError = useCallback(() => {
    setState(prev => ({ ...prev, error: null }));
  }, []);
  
  const reset = useCallback(() => {
    setState({
      isLoading: false,
      error: null,
      lastOperation: null,
      progress: 0,
      metrics: {
        lastOperationTime: 0,
        totalOperations: 0,
        averageResponseTime: 0,
        errorCount: 0
      }
    });
  }, []);
  
  const setLoading = useCallback((loading: boolean) => {
    setState(prev => ({ ...prev, isLoading: loading }));
  }, []);
  
  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (config.debug) {
        console.log('[useSchematicEnhancement] Cleaning up hook');
      }
    };
  }, [config.debug]);
  
  return {
    service: serviceRef.current,
    state,
    generateComplete,
    generateBase,
    enhance,
    validate,
    checkStatus,
    clearError,
    reset,
    setLoading
  };
};

export default useSchematicEnhancement;