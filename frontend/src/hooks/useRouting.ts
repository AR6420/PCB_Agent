/**
 * Custom React hook for managing routing state, WebSocket connections, and algorithm selection
 * 
 * This hook provides comprehensive routing workflow management including:
 * - Routing job lifecycle management
 * - Real-time WebSocket progress updates
 * - Algorithm configuration and selection
 * - Result handling and caching
 * - Error handling and retry logic
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import axios from 'axios';
import { API_BASE_URL, WS_BASE_URL, ROUTING_ENDPOINTS, REQUEST_CONFIG, logApiCall } from '../config/api';

// Types for routing functionality
export interface RoutingSettings {
  algorithm: 'astar' | 'dijkstra' | 'genetic' | 'hybrid';
  gridResolution: number;
  traceWidth: number;
  viaSize: number;
  clearance: number;
  maxIterations: number;
  optimizationLevel: 'fast' | 'balanced' | 'quality';
  layerPreference: number[];
  enableParallelProcessing: boolean;
  geneticPopulationSize?: number;
  geneticMutationRate?: number;
  hybridStrategy?: 'adaptive' | 'sequential' | 'parallel';
}

export interface RoutingConstraints {
  designRules: {
    minTraceWidth: number;
    minClearance: number;
    minViaSize: number;
    maxViaAspectRatio: number;
  };
  layerStackup: Array<{
    id: number;
    name: string;
    type: 'signal' | 'power' | 'ground';
    thickness: number;
    enabled: boolean;
  }>;
  routingPriorities: Array<{
    netName: string;
    priority: number;
    maxLength?: number;
    preferredLayers?: number[];
  }>;
  keepoutAreas: Array<{
    x: number;
    y: number;
    width: number;
    height: number;
    layers: number[];
  }>;
  differentialPairs: Array<{
    positive: string;
    negative: string;
    impedance: number;
    coupling: number;
  }>;
}

export interface RoutingJob {
  jobId: string;
  netlistId: string;
  status: 'pending' | 'in_progress' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  createdAt: string;
  startedAt?: string;
  completedAt?: string;
  estimatedTimeRemaining?: number;
  currentPhase?: string;
  currentNet?: string;
  completedNets?: number;
  totalNets?: number;
  settings: RoutingSettings;
  constraints: RoutingConstraints;
  errorMessage?: string;
  queuePosition?: number;
}

export interface RoutingProgress {
  jobId: string;
  progress: number;
  currentPhase: string;
  phaseProgress: number;
  currentNet: string;
  completedNets: number;
  totalNets: number;
  estimatedTimeRemaining: number;
  timestamp: string;
  metrics?: {
    routingEfficiency: number;
    congestionLevel: number;
    currentLength: number;
    viaCount: number;
  };
}

export interface RoutingMetrics {
  totalLength: number;
  viaCount: number;
  routingEfficiency: number;
  congestionScore: number;
  completionRate: number;
  designRuleViolations: number;
  routingTime: number;
  algorithmUsed: string;
  layerUtilization: Record<number, number>;
  avgRouteLength: number;
  maxRouteLength: number;
  minRouteLength: number;
  optimizationIterations?: number;
  convergenceAchieved?: boolean;
}

export interface RoutingResult {
  jobId: string;
  status: 'completed' | 'failed';
  metrics: RoutingMetrics;
  routes: Array<{
    routeId: string;
    netId: string;
    netName: string;
    totalLength: number;
    viaCount: number;
    segments: number;
    layerChanges: number;
    efficiency: number;
    priority: number;
    startPin: string;
    endPin: string;
  }>;
  completedAt: string;
  exportFormats: string[];
}

export interface UseRoutingOptions {
  apiBaseUrl?: string;
  wsBaseUrl?: string;
  autoReconnect?: boolean;
  maxRetries?: number;
  retryDelay?: number;
  enableCaching?: boolean;
  progressUpdateInterval?: number;
}

export interface UseRoutingReturn {
  // State
  activeJobs: RoutingJob[];
  currentJob: RoutingJob | null;
  progress: RoutingProgress | null;
  result: RoutingResult | null;
  isConnected: boolean;
  connectionStatus: 'connecting' | 'connected' | 'disconnected' | 'error';
  error: string | null;
  
  // Settings and constraints
  defaultSettings: RoutingSettings;
  defaultConstraints: RoutingConstraints;
  
  // Actions
  startRouting: (netlistId: string, settings: Partial<RoutingSettings>, constraints: Partial<RoutingConstraints>) => Promise<string>;
  cancelRouting: (jobId: string) => Promise<boolean>;
  retryRouting: (jobId: string) => Promise<string>;
  clearError: () => void;
  refreshJobs: () => Promise<void>;
  
  // WebSocket management
  connectToJob: (jobId: string) => void;
  disconnectFromJob: () => void;
  
  // Algorithm utilities
  getAlgorithmInfo: (algorithm: string) => { name: string; description: string; bestFor: string[] };
  validateSettings: (settings: RoutingSettings) => { isValid: boolean; errors: string[] };
  validateConstraints: (constraints: RoutingConstraints) => { isValid: boolean; errors: string[] };
  
  // Export utilities
  exportResults: (jobId: string, format: string, options?: any) => Promise<void>;
  getAvailableFormats: () => string[];
}

const defaultApiBaseUrl = API_BASE_URL;
const defaultWsBaseUrl = WS_BASE_URL;

export const useRouting = (options: UseRoutingOptions = {}): UseRoutingReturn => {
  const {
    apiBaseUrl = defaultApiBaseUrl,
    wsBaseUrl = defaultWsBaseUrl,
    autoReconnect = true,
    maxRetries = 3,
    retryDelay = 1000,
    enableCaching = true,
    progressUpdateInterval = 500
  } = options;

  // State management
  const [activeJobs, setActiveJobs] = useState<RoutingJob[]>([]);
  const [currentJob, setCurrentJob] = useState<RoutingJob | null>(null);
  const [progress, setProgress] = useState<RoutingProgress | null>(null);
  const [result, setResult] = useState<RoutingResult | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState<'connecting' | 'connected' | 'disconnected' | 'error'>('disconnected');
  const [error, setError] = useState<string | null>(null);

  // WebSocket connection
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const retryCountRef = useRef(0);

  // Default settings for routing algorithms
  const defaultSettings: RoutingSettings = {
    algorithm: 'hybrid',
    gridResolution: 0.1, // mm
    traceWidth: 0.15, // mm
    viaSize: 0.2, // mm
    clearance: 0.1, // mm
    maxIterations: 1000,
    optimizationLevel: 'balanced',
    layerPreference: [0, 1], // Top and bottom layers preferred
    enableParallelProcessing: true,
    geneticPopulationSize: 50,
    geneticMutationRate: 0.1,
    hybridStrategy: 'adaptive'
  };

  const defaultConstraints: RoutingConstraints = {
    designRules: {
      minTraceWidth: 0.1,
      minClearance: 0.1,
      minViaSize: 0.15,
      maxViaAspectRatio: 10.0
    },
    layerStackup: [
      { id: 0, name: 'Top', type: 'signal', thickness: 0.035, enabled: true },
      { id: 1, name: 'Bottom', type: 'signal', thickness: 0.035, enabled: true }
    ],
    routingPriorities: [],
    keepoutAreas: [],
    differentialPairs: []
  };

  // Algorithm information database
  const getAlgorithmInfo = useCallback((algorithm: string) => {
    const algorithms: Record<string, { name: string; description: string; bestFor: string[] }> = {
      'astar': {
        name: 'A* Search',
        description: 'Fast pathfinding algorithm with heuristic optimization',
        bestFor: ['Simple circuits', 'Fast prototyping', 'Low complexity boards']
      },
      'dijkstra': {
        name: 'Dijkstra\'s Algorithm',
        description: 'Guaranteed optimal shortest path algorithm',
        bestFor: ['Critical signal integrity', 'High-precision routing', 'Small to medium boards']
      },
      'genetic': {
        name: 'Genetic Algorithm',
        description: 'Evolutionary optimization for complex routing problems',
        bestFor: ['High-density boards', 'Complex constraints', 'Multi-objective optimization']
      },
      'hybrid': {
        name: 'Hybrid Approach',
        description: 'Combines multiple algorithms for balanced performance',
        bestFor: ['General-purpose routing', 'Balanced speed/quality', 'Most applications']
      }
    };
    
    return algorithms[algorithm] || { name: 'Unknown', description: 'Unknown algorithm', bestFor: [] };
  }, []);

  // Validation functions
  const validateSettings = useCallback((settings: RoutingSettings) => {
    const errors: string[] = [];
    
    if (settings.gridResolution <= 0) {
      errors.push('Grid resolution must be positive');
    }
    if (settings.traceWidth <= 0) {
      errors.push('Trace width must be positive');
    }
    if (settings.viaSize <= 0) {
      errors.push('Via size must be positive');
    }
    if (settings.clearance < 0) {
      errors.push('Clearance cannot be negative');
    }
    if (settings.maxIterations <= 0) {
      errors.push('Max iterations must be positive');
    }
    if (settings.algorithm === 'genetic') {
      if (!settings.geneticPopulationSize || settings.geneticPopulationSize < 10) {
        errors.push('Genetic population size must be at least 10');
      }
      if (!settings.geneticMutationRate || settings.geneticMutationRate <= 0 || settings.geneticMutationRate >= 1) {
        errors.push('Genetic mutation rate must be between 0 and 1');
      }
    }
    
    return { isValid: errors.length === 0, errors };
  }, []);

  const validateConstraints = useCallback((constraints: RoutingConstraints) => {
    const errors: string[] = [];
    
    if (constraints.designRules.minTraceWidth <= 0) {
      errors.push('Minimum trace width must be positive');
    }
    if (constraints.designRules.minClearance < 0) {
      errors.push('Minimum clearance cannot be negative');
    }
    if (constraints.designRules.minViaSize <= 0) {
      errors.push('Minimum via size must be positive');
    }
    if (constraints.designRules.maxViaAspectRatio <= 1) {
      errors.push('Maximum via aspect ratio must be greater than 1');
    }
    if (constraints.layerStackup.length === 0) {
      errors.push('At least one layer must be defined');
    }
    
    return { isValid: errors.length === 0, errors };
  }, []);

  // WebSocket connection management
  const connectToJob = useCallback((jobId: string) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.close();
    }

    const wsUrl = `${wsBaseUrl}/api/v1/routing/ws/${jobId}`;
    setConnectionStatus('connecting');
    
    try {
      const ws = new WebSocket(wsUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setIsConnected(true);
        setConnectionStatus('connected');
        setError(null);
        retryCountRef.current = 0;
        console.log(`Connected to routing job: ${jobId}`);
      };

      ws.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          
          switch (message.type) {
            case 'connection_ack':
              console.log('WebSocket connection acknowledged');
              break;
              
            case 'routing_progress':
              setProgress(message.data);
              // Update job progress in active jobs
              setActiveJobs(prev => prev.map(job => 
                job.jobId === jobId 
                  ? { ...job, progress: message.data.progress, status: 'in_progress' }
                  : job
              ));
              break;
              
            case 'routing_complete':
              setResult({
                jobId,
                status: 'completed',
                metrics: message.data.metrics,
                routes: message.data.routes || [],
                completedAt: new Date().toISOString(),
                exportFormats: ['json', 'xml', 'kicad', 'eagle']
              });
              setActiveJobs(prev => prev.map(job => 
                job.jobId === jobId 
                  ? { ...job, status: 'completed', progress: 1.0, completedAt: new Date().toISOString() }
                  : job
              ));
              break;
              
            case 'routing_failed':
              setError(message.data.error_message || 'Routing failed');
              setActiveJobs(prev => prev.map(job => 
                job.jobId === jobId 
                  ? { ...job, status: 'failed', errorMessage: message.data.error_message }
                  : job
              ));
              break;
              
            case 'routing_cancelled':
              setActiveJobs(prev => prev.map(job => 
                job.jobId === jobId 
                  ? { ...job, status: 'cancelled' }
                  : job
              ));
              break;
              
            case 'error':
              setError(message.data.error_message || 'WebSocket error');
              break;
              
            default:
              console.log('Unknown message type:', message.type);
          }
        } catch (e) {
          console.error('Failed to parse WebSocket message:', e);
          setError('Failed to parse progress update');
        }
      };

      ws.onerror = (error) => {
        console.error('WebSocket error:', error);
        setConnectionStatus('error');
        setError('WebSocket connection error');
      };

      ws.onclose = (event) => {
        setIsConnected(false);
        setConnectionStatus('disconnected');
        console.log(`WebSocket closed: ${event.code} ${event.reason}`);
        
        // Auto-reconnect if enabled and not a normal closure
        if (autoReconnect && event.code !== 1000 && retryCountRef.current < maxRetries) {
          retryCountRef.current++;
          const delay = retryDelay * Math.pow(2, retryCountRef.current - 1); // Exponential backoff
          
          reconnectTimeoutRef.current = setTimeout(() => {
            console.log(`Attempting to reconnect (${retryCountRef.current}/${maxRetries})...`);
            connectToJob(jobId);
          }, delay);
        }
      };

    } catch (e) {
      console.error('Failed to create WebSocket connection:', e);
      setConnectionStatus('error');
      setError('Failed to create WebSocket connection');
    }
  }, [wsBaseUrl, autoReconnect, maxRetries, retryDelay]);

  const disconnectFromJob = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    
    if (wsRef.current) {
      wsRef.current.close(1000, 'Manual disconnect');
      wsRef.current = null;
    }
    
    setIsConnected(false);
    setConnectionStatus('disconnected');
    setProgress(null);
    retryCountRef.current = 0;
  }, []);

  // Routing job management
  const startRouting = useCallback(async (
    netlistId: string, 
    settings: Partial<RoutingSettings>, 
    constraints: Partial<RoutingConstraints>
  ): Promise<string> => {
    try {
      setError(null);
      
      // Merge with defaults
      const finalSettings = { ...defaultSettings, ...settings };
      const finalConstraints = { ...defaultConstraints, ...constraints };
      
      // Validate inputs
      const settingsValidation = validateSettings(finalSettings);
      if (!settingsValidation.isValid) {
        throw new Error(`Invalid settings: ${settingsValidation.errors.join(', ')}`);
      }
      
      const constraintsValidation = validateConstraints(finalConstraints);
      if (!constraintsValidation.isValid) {
        throw new Error(`Invalid constraints: ${constraintsValidation.errors.join(', ')}`);
      }

      logApiCall('POST', ROUTING_ENDPOINTS.START, { netlist_id: netlistId, settings: finalSettings });
      const response = await axios.post(ROUTING_ENDPOINTS.START, {
        netlist_id: netlistId,
        settings: finalSettings,
        constraints: finalConstraints
      });

      const jobId = response.data.job_id;
      
      // Create job object
      const newJob: RoutingJob = {
        jobId,
        netlistId,
        status: 'pending',
        progress: 0,
        createdAt: new Date().toISOString(),
        settings: finalSettings,
        constraints: finalConstraints
      };

      setActiveJobs(prev => [...prev, newJob]);
      setCurrentJob(newJob);
      
      // Connect to WebSocket for real-time updates
      connectToJob(jobId);
      
      return jobId;
    } catch (error) {
      const errorMessage = axios.isAxiosError(error) 
        ? error.response?.data?.detail || error.message
        : String(error);
      setError(errorMessage);
      throw new Error(errorMessage);
    }
  }, [apiBaseUrl, defaultSettings, defaultConstraints, validateSettings, validateConstraints, connectToJob]);

  const cancelRouting = useCallback(async (jobId: string): Promise<boolean> => {
    try {
      setError(null);
      
      const cancelUrl = `${API_BASE_URL}/api/v1/routing/${jobId}/cancel`;
      logApiCall('POST', cancelUrl, { jobId });
      await axios.post(cancelUrl);
      
      setActiveJobs(prev => prev.map(job => 
        job.jobId === jobId 
          ? { ...job, status: 'cancelled', completedAt: new Date().toISOString() }
          : job
      ));
      
      return true;
    } catch (error) {
      const errorMessage = axios.isAxiosError(error) 
        ? error.response?.data?.detail || error.message
        : String(error);
      setError(errorMessage);
      return false;
    }
  }, [apiBaseUrl]);

  const retryRouting = useCallback(async (jobId: string): Promise<string> => {
    const originalJob = activeJobs.find(job => job.jobId === jobId);
    if (!originalJob) {
      throw new Error('Original job not found');
    }
    
    return startRouting(originalJob.netlistId, originalJob.settings, originalJob.constraints);
  }, [activeJobs, startRouting]);

  const refreshJobs = useCallback(async () => {
    try {
      setError(null);
      const jobsUrl = `${API_BASE_URL}/api/v1/routing/jobs`;
      logApiCall('GET', jobsUrl);
      const response = await axios.get(jobsUrl);
      
      // Update jobs with fresh data from server
      const serverJobs = response.data.jobs;
      setActiveJobs(prev => {
        const updatedJobs = [...prev];
        
        serverJobs.forEach((serverJob: any) => {
          const existingIndex = updatedJobs.findIndex(job => job.jobId === serverJob.job_id);
          if (existingIndex >= 0) {
            updatedJobs[existingIndex] = {
              ...updatedJobs[existingIndex],
              status: serverJob.status,
              progress: serverJob.progress,
              startedAt: serverJob.started_at,
              completedAt: serverJob.completed_at
            };
          }
        });
        
        return updatedJobs;
      });
    } catch (error) {
      const errorMessage = axios.isAxiosError(error) 
        ? error.response?.data?.detail || error.message
        : String(error);
      setError(errorMessage);
    }
  }, [apiBaseUrl]);

  // Export utilities
  const exportResults = useCallback(async (jobId: string, format: string, options?: any) => {
    try {
      setError(null);
      
      const exportUrl = `${API_BASE_URL}/api/v1/routing/${jobId}/export`;
      logApiCall('POST', exportUrl, { format, options });
      const response = await axios.post(exportUrl, {
        format,
        options
      }, {
        responseType: 'blob'
      });

      // Create download link
      const blob = new Blob([response.data]);
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `routing_results_${jobId}.${format}`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
    } catch (error) {
      const errorMessage = axios.isAxiosError(error) 
        ? error.response?.data?.detail || error.message
        : String(error);
      setError(errorMessage);
      throw new Error(errorMessage);
    }
  }, [apiBaseUrl]);

  const getAvailableFormats = useCallback(() => {
    return ['json', 'xml', 'kicad', 'eagle', 'gerber', 'excellon'];
  }, []);

  // Utility functions
  const clearError = useCallback(() => {
    setError(null);
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      disconnectFromJob();
    };
  }, [disconnectFromJob]);

  // Periodic job status refresh
  useEffect(() => {
    if (activeJobs.length > 0) {
      const interval = setInterval(refreshJobs, 30000); // Refresh every 30 seconds
      return () => clearInterval(interval);
    }
  }, [activeJobs.length, refreshJobs]);

  return {
    // State
    activeJobs,
    currentJob,
    progress,
    result,
    isConnected,
    connectionStatus,
    error,
    
    // Settings and constraints
    defaultSettings,
    defaultConstraints,
    
    // Actions
    startRouting,
    cancelRouting,
    retryRouting,
    clearError,
    refreshJobs,
    
    // WebSocket management
    connectToJob,
    disconnectFromJob,
    
    // Algorithm utilities
    getAlgorithmInfo,
    validateSettings,
    validateConstraints,
    
    // Export utilities
    exportResults,
    getAvailableFormats
  };
};

export default useRouting;