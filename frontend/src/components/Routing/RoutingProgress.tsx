import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Play, Pause, Square, Clock, Zap, Target, AlertCircle, CheckCircle2, XCircle, BarChart3, Activity, Layers, Route, Settings, TrendingUp } from 'lucide-react';
import './RoutingProgress.css';

// Types
interface RoutingProgressData {
  jobId: string;
  status: 'pending' | 'in_progress' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  currentNet?: string;
  completedNets: number;
  totalNets: number;
  currentPhase: string;
  phaseProgress: number;
  estimatedTimeRemaining?: number;
  timestamp: string;
}

interface RoutingMetrics {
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

interface OptimizationUpdate {
  generation: number;
  bestFitness: number;
  averageFitness: number;
  improvement: number;
  convergenceRate: number;
  objectiveValues: Record<string, number>;
}

interface RoutingProgressProps {
  jobId: string;
  initialProgress?: RoutingProgressData;
  onComplete?: (metrics: RoutingMetrics) => void;
  onError?: (error: string) => void;
  showAdvancedMetrics?: boolean;
  enableVisualization?: boolean;
}

const RoutingProgress: React.FC<RoutingProgressProps> = ({
  jobId,
  initialProgress,
  onComplete,
  onError,
  showAdvancedMetrics = false,
  enableVisualization = true
}) => {
  // State
  const [progress, setProgress] = useState<RoutingProgressData | null>(initialProgress || null);
  const [metrics, setMetrics] = useState<RoutingMetrics | null>(null);
  const [optimizationUpdates, setOptimizationUpdates] = useState<OptimizationUpdate[]>([]);
  const [connectionStatus, setConnectionStatus] = useState<'connecting' | 'connected' | 'disconnected' | 'error'>('connecting');
  const [logs, setLogs] = useState<string[]>([]);
  const [isMinimized, setIsMinimized] = useState(false);
  const [selectedTab, setSelectedTab] = useState<'progress' | 'metrics' | 'optimization' | 'logs'>('progress');
  
  // Refs
  const wsRef = useRef<WebSocket | null>(null);
  const progressChartRef = useRef<HTMLCanvasElement>(null);
  const optimizationChartRef = useRef<HTMLCanvasElement>(null);
  const logContainerRef = useRef<HTMLDivElement>(null);
  
  // Add log entry
  const addLog = useCallback((message: string) => {
    const timestamp = new Date().toLocaleTimeString();
    setLogs(prev => [...prev.slice(-99), `[${timestamp}] ${message}`]);
  }, []);

  // Handle WebSocket messages
  const handleWebSocketMessage = useCallback((data: any) => {
    switch (data.type) {
      case 'routing_progress':
        setProgress(data.data);
        addLog(`Progress: ${Math.round(data.data.progress * 100)}% - ${data.data.currentPhase}`);
        break;
        
      case 'routing_complete':
        setProgress(data.data);
        if (data.data.metrics) {
          setMetrics(data.data.metrics);
          onComplete?.(data.data.metrics);
        }
        addLog('Routing completed successfully');
        break;
        
      case 'routing_failed':
        setProgress(data.data);
        addLog(`Routing failed: ${data.data.error_message}`);
        onError?.(data.data.error_message);
        break;
        
      case 'optimization_update':
        const update: OptimizationUpdate = data.data;
        setOptimizationUpdates(prev => [...prev, update]);
        addLog(`Optimization generation ${update.generation}: fitness = ${update.bestFitness.toFixed(3)}`);
        break;
        
      case 'connection_ack':
        addLog('Connection acknowledged by server');
        break;
        
      case 'error':
        addLog(`Error: ${data.data.error_message}`);
        onError?.(data.data.error_message);
        break;
        
      default:
        console.log('Unknown message type:', data.type);
    }
  }, [onComplete, onError, addLog]);

  // WebSocket connection
  const connectWebSocket = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return;
    }

    const wsUrl = `${process.env.REACT_APP_WS_URL || 'ws://localhost:3010'}/api/v1/routing/ws/${jobId}`;
    
    try {
      wsRef.current = new WebSocket(wsUrl);
      
      wsRef.current.onopen = () => {
        setConnectionStatus('connected');
        addLog('WebSocket connected');
      };
      
      wsRef.current.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          handleWebSocketMessage(data);
        } catch (error) {
          console.error('Failed to parse WebSocket message:', error);
        }
      };
      
      wsRef.current.onerror = (error) => {
        console.error('WebSocket error:', error);
        setConnectionStatus('error');
        addLog('WebSocket error occurred');
      };
      
      wsRef.current.onclose = () => {
        setConnectionStatus('disconnected');
        addLog('WebSocket disconnected');
        
        // Attempt to reconnect after delay
        setTimeout(() => {
          if (wsRef.current?.readyState !== WebSocket.OPEN) {
            connectWebSocket();
          }
        }, 3000);
      };
      
    } catch (error) {
      console.error('Failed to create WebSocket connection:', error);
      setConnectionStatus('error');
    }
  }, [jobId, handleWebSocketMessage, addLog]);

  // Format time duration
  const formatDuration = (seconds: number): string => {
    if (seconds < 60) return `${Math.round(seconds)}s`;
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
    return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
  };

  // Get status icon
  const getStatusIcon = () => {
    switch (progress?.status) {
      case 'pending':
        return <Clock className="w-5 h-5 text-yellow-500" />;
      case 'in_progress':
        return <Activity className="w-5 h-5 text-blue-500 animate-pulse" />;
      case 'completed':
        return <CheckCircle2 className="w-5 h-5 text-green-500" />;
      case 'failed':
        return <XCircle className="w-5 h-5 text-red-500" />;
      case 'cancelled':
        return <Square className="w-5 h-5 text-gray-500" />;
      default:
        return <Clock className="w-5 h-5 text-gray-400" />;
    }
  };

  // Get status color
  const getStatusColor = () => {
    switch (progress?.status) {
      case 'pending': return 'bg-yellow-100 text-yellow-800';
      case 'in_progress': return 'bg-blue-100 text-blue-800';
      case 'completed': return 'bg-green-100 text-green-800';
      case 'failed': return 'bg-red-100 text-red-800';
      case 'cancelled': return 'bg-gray-100 text-gray-800';
      default: return 'bg-gray-100 text-gray-600';
    }
  };

  // Draw progress visualization
  useEffect(() => {
    if (!enableVisualization || !progressChartRef.current || !progress) return;

    const canvas = progressChartRef.current;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;

    // Clear canvas
    ctx.clearRect(0, 0, width, height);

    // Draw overall progress arc
    const centerX = width / 2;
    const centerY = height / 2;
    const radius = Math.min(width, height) / 2 - 20;

    // Background arc
    ctx.beginPath();
    ctx.arc(centerX, centerY, radius, -Math.PI / 2, Math.PI * 1.5);
    ctx.strokeStyle = '#e5e7eb';
    ctx.lineWidth = 8;
    ctx.stroke();

    // Progress arc
    const progressAngle = (progress.progress * 2 * Math.PI) - Math.PI / 2;
    ctx.beginPath();
    ctx.arc(centerX, centerY, radius, -Math.PI / 2, progressAngle);
    ctx.strokeStyle = progress.status === 'completed' ? '#10b981' : '#3b82f6';
    ctx.lineWidth = 8;
    ctx.stroke();

    // Progress text
    ctx.fillStyle = '#374151';
    ctx.font = 'bold 24px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText(`${Math.round(progress.progress * 100)}%`, centerX, centerY);

    // Phase text
    ctx.font = '14px sans-serif';
    ctx.fillText(progress.currentPhase, centerX, centerY + 25);

    // Net progress if available
    if (progress.totalNets > 0) {
      ctx.font = '12px sans-serif';
      ctx.fillText(`${progress.completedNets}/${progress.totalNets} nets`, centerX, centerY + 45);
    }

  }, [progress, enableVisualization]);

  // Draw optimization chart
  useEffect(() => {
    if (!enableVisualization || !optimizationChartRef.current || optimizationUpdates.length === 0) return;

    const canvas = optimizationChartRef.current;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const width = canvas.width;
    const height = canvas.height;
    const padding = 40;

    // Clear canvas
    ctx.clearRect(0, 0, width, height);

    if (optimizationUpdates.length < 2) return;

    // Find data ranges
    const maxGeneration = Math.max(...optimizationUpdates.map(u => u.generation));
    const minFitness = Math.min(...optimizationUpdates.map(u => u.bestFitness));
    const maxFitness = Math.max(...optimizationUpdates.map(u => u.bestFitness));

    // Scale functions
    const scaleX = (gen: number) => padding + (gen / maxGeneration) * (width - 2 * padding);
    const scaleY = (fitness: number) => height - padding - ((fitness - minFitness) / (maxFitness - minFitness)) * (height - 2 * padding);

    // Draw axes
    ctx.strokeStyle = '#d1d5db';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(padding, height - padding);
    ctx.lineTo(width - padding, height - padding);
    ctx.moveTo(padding, padding);
    ctx.lineTo(padding, height - padding);
    ctx.stroke();

    // Draw best fitness line
    ctx.strokeStyle = '#ef4444';
    ctx.lineWidth = 2;
    ctx.beginPath();
    optimizationUpdates.forEach((update, index) => {
      const x = scaleX(update.generation);
      const y = scaleY(update.bestFitness);
      if (index === 0) {
        ctx.moveTo(x, y);
      } else {
        ctx.lineTo(x, y);
      }
    });
    ctx.stroke();

    // Draw average fitness line
    ctx.strokeStyle = '#3b82f6';
    ctx.lineWidth = 2;
    ctx.beginPath();
    optimizationUpdates.forEach((update, index) => {
      const x = scaleX(update.generation);
      const y = scaleY(update.averageFitness);
      if (index === 0) {
        ctx.moveTo(x, y);
      } else {
        ctx.lineTo(x, y);
      }
    });
    ctx.stroke();

    // Labels
    ctx.fillStyle = '#374151';
    ctx.font = '12px sans-serif';
    ctx.textAlign = 'center';
    ctx.fillText('Generation', width / 2, height - 10);
    
    ctx.save();
    ctx.translate(15, height / 2);
    ctx.rotate(-Math.PI / 2);
    ctx.fillText('Fitness', 0, 0);
    ctx.restore();

  }, [optimizationUpdates, enableVisualization]);

  // Auto-scroll logs
  useEffect(() => {
    if (logContainerRef.current) {
      logContainerRef.current.scrollTop = logContainerRef.current.scrollHeight;
    }
  }, [logs]);

  // Initialize WebSocket connection
  useEffect(() => {
    connectWebSocket();
    
    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [connectWebSocket]);

  if (!progress) {
    return (
      <div className="routing-progress-container loading">
        <div className="loading-spinner">
          <Activity className="w-8 h-8 animate-spin" />
        </div>
        <p>Connecting to routing service...</p>
      </div>
    );
  }

  return (
    <div className={`routing-progress-container ${isMinimized ? 'minimized' : ''}`}>
      {/* Header */}
      <div className="routing-progress-header">
        <div className="status-info">
          {getStatusIcon()}
          <span className={`status-badge ${getStatusColor()}`}>
            {progress.status.replace('_', ' ').toUpperCase()}
          </span>
          <span className="job-id">Job: {jobId.slice(-8)}</span>
        </div>
        
        <div className="header-controls">
          <div className={`connection-indicator ${connectionStatus}`}>
            <div className="connection-dot"></div>
            {connectionStatus}
          </div>
          
          <button 
            className="minimize-btn"
            onClick={() => setIsMinimized(!isMinimized)}
          >
            {isMinimized ? <TrendingUp className="w-4 h-4" /> : <BarChart3 className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {!isMinimized && (
        <>
          {/* Tab Navigation */}
          <div className="tab-navigation">
            <button 
              className={`tab-btn ${selectedTab === 'progress' ? 'active' : ''}`}
              onClick={() => setSelectedTab('progress')}
            >
              <Activity className="w-4 h-4" />
              Progress
            </button>
            
            {showAdvancedMetrics && (
              <button 
                className={`tab-btn ${selectedTab === 'metrics' ? 'active' : ''}`}
                onClick={() => setSelectedTab('metrics')}
              >
                <BarChart3 className="w-4 h-4" />
                Metrics
              </button>
            )}
            
            {optimizationUpdates.length > 0 && (
              <button 
                className={`tab-btn ${selectedTab === 'optimization' ? 'active' : ''}`}
                onClick={() => setSelectedTab('optimization')}
              >
                <Target className="w-4 h-4" />
                Optimization
              </button>
            )}
            
            <button 
              className={`tab-btn ${selectedTab === 'logs' ? 'active' : ''}`}
              onClick={() => setSelectedTab('logs')}
            >
              <Settings className="w-4 h-4" />
              Logs
            </button>
          </div>

          {/* Tab Content */}
          <div className="tab-content">
            {/* Progress Tab */}
            {selectedTab === 'progress' && (
              <div className="progress-tab">
                <div className="progress-visualization">
                  {enableVisualization && (
                    <canvas 
                      ref={progressChartRef}
                      width="200"
                      height="200"
                      className="progress-chart"
                    />
                  )}
                  
                  <div className="progress-details">
                    <div className="progress-bar-container">
                      <div className="progress-label">
                        <span>Overall Progress</span>
                        <span>{Math.round(progress.progress * 100)}%</span>
                      </div>
                      <div className="progress-bar">
                        <div 
                          className="progress-fill"
                          style={{ width: `${progress.progress * 100}%` }}
                        />
                      </div>
                    </div>

                    {progress.totalNets > 0 && (
                      <div className="progress-bar-container">
                        <div className="progress-label">
                          <span>Nets Completed</span>
                          <span>{progress.completedNets}/{progress.totalNets}</span>
                        </div>
                        <div className="progress-bar">
                          <div 
                            className="progress-fill"
                            style={{ width: `${(progress.completedNets / progress.totalNets) * 100}%` }}
                          />
                        </div>
                      </div>
                    )}

                    {progress.phaseProgress > 0 && (
                      <div className="progress-bar-container">
                        <div className="progress-label">
                          <span>Phase: {progress.currentPhase}</span>
                          <span>{Math.round(progress.phaseProgress * 100)}%</span>
                        </div>
                        <div className="progress-bar">
                          <div 
                            className="progress-fill phase"
                            style={{ width: `${progress.phaseProgress * 100}%` }}
                          />
                        </div>
                      </div>
                    )}
                  </div>
                </div>

                <div className="progress-info">
                  {progress.currentNet && (
                    <div className="info-item">
                      <Route className="w-4 h-4" />
                      <span>Current Net: {progress.currentNet}</span>
                    </div>
                  )}
                  
                  {progress.estimatedTimeRemaining && (
                    <div className="info-item">
                      <Clock className="w-4 h-4" />
                      <span>Est. Time Remaining: {formatDuration(progress.estimatedTimeRemaining)}</span>
                    </div>
                  )}
                  
                  <div className="info-item">
                    <Activity className="w-4 h-4" />
                    <span>Phase: {progress.currentPhase}</span>
                  </div>
                </div>
              </div>
            )}

            {/* Metrics Tab */}
            {selectedTab === 'metrics' && metrics && (
              <div className="metrics-tab">
                <div className="metrics-grid">
                  <div className="metric-card">
                    <div className="metric-header">
                      <Route className="w-5 h-5" />
                      <span>Total Length</span>
                    </div>
                    <div className="metric-value">{metrics.totalLength.toFixed(2)} mm</div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-header">
                      <Layers className="w-5 h-5" />
                      <span>Via Count</span>
                    </div>
                    <div className="metric-value">{metrics.viaCount}</div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-header">
                      <Target className="w-5 h-5" />
                      <span>Efficiency</span>
                    </div>
                    <div className="metric-value">{(metrics.routingEfficiency * 100).toFixed(1)}%</div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-header">
                      <Zap className="w-5 h-5" />
                      <span>Completion Rate</span>
                    </div>
                    <div className="metric-value">{(metrics.completionRate * 100).toFixed(1)}%</div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-header">
                      <AlertCircle className="w-5 h-5" />
                      <span>DRC Violations</span>
                    </div>
                    <div className="metric-value">{metrics.designRuleViolations}</div>
                  </div>

                  <div className="metric-card">
                    <div className="metric-header">
                      <Clock className="w-5 h-5" />
                      <span>Routing Time</span>
                    </div>
                    <div className="metric-value">{formatDuration(metrics.routingTime)}</div>
                  </div>
                </div>

                <div className="algorithm-info">
                  <h4>Algorithm Used: {metrics.algorithmUsed}</h4>
                  <p>Congestion Score: {metrics.congestionScore.toFixed(3)}</p>
                </div>
              </div>
            )}

            {/* Optimization Tab */}
            {selectedTab === 'optimization' && optimizationUpdates.length > 0 && (
              <div className="optimization-tab">
                <canvas 
                  ref={optimizationChartRef}
                  width="400"
                  height="200"
                  className="optimization-chart"
                />
                
                <div className="optimization-stats">
                  <div className="stat-item">
                    <span>Generations: {optimizationUpdates.length}</span>
                  </div>
                  <div className="stat-item">
                    <span>Best Fitness: {optimizationUpdates[optimizationUpdates.length - 1]?.bestFitness.toFixed(3)}</span>
                  </div>
                  <div className="stat-item">
                    <span>Improvement: {optimizationUpdates[optimizationUpdates.length - 1]?.improvement.toFixed(1)}%</span>
                  </div>
                </div>
              </div>
            )}

            {/* Logs Tab */}
            {selectedTab === 'logs' && (
              <div className="logs-tab">
                <div className="logs-container" ref={logContainerRef}>
                  {logs.map((log, index) => (
                    <div key={index} className="log-entry">
                      {log}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
};

export default RoutingProgress;