import React, { useState, useEffect } from 'react';
import { 
  Brain, 
  Cpu, 
  CheckCircle, 
  XCircle, 
  AlertTriangle, 
  RefreshCw, 
  Info, 
  Server,
  Database,
  Zap,
  Clock,
  Activity
} from 'lucide-react';
import axios from 'axios';
import { BOM_ENDPOINTS } from '../../config/api';

interface OllamaModel {
  name: string;
  size: number;
  parameter_size: string;
  quantization: string;
  modified_at: string;
}

interface LLMServiceStatus {
  success: boolean;
  llm_available: boolean;
  llm_service: string;
  model: string;
  status: string;
  capabilities: string[];
  message: string;
  bom_parsing: string;
  models_available: number;
  connection: {
    host: string;
    port: number;
    available: boolean;
  };
  timestamp: string;
  endpoint: string;
  error?: string;
}

interface LLMStatusProps {
  refreshInterval?: number;
  showDetailedInfo?: boolean;
  onStatusChange?: (available: boolean) => void;
  className?: string;
}

const LLMStatus: React.FC<LLMStatusProps> = ({
  refreshInterval = 30000,
  showDetailedInfo = true,
  onStatusChange,
  className = ''
}) => {
  const [status, setStatus] = useState<LLMServiceStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const fetchStatus = async (manual = false) => {
    if (manual) setIsRefreshing(true);
    if (!manual && !loading) setLoading(false);

    try {
      const response = await axios.get(BOM_ENDPOINTS.LLM_STATUS, {
        timeout: 10000
      });
      
      const statusData = response.data;
      setStatus(statusData);
      setError(statusData.error || null);
      setLastUpdate(new Date());
      
      // Notify parent component of status change
      if (onStatusChange) {
        const isAvailable = statusData.success && 
                           statusData.llm_available && 
                           statusData.status === 'operational';
        onStatusChange(isAvailable);
      }
      
    } catch (err: any) {
      console.error('Failed to fetch LLM status:', err);
      const errorMessage = err.response?.data?.message || err.message || 'Failed to connect to LLM service';
      setError(errorMessage);
      setStatus(null);
      
      if (onStatusChange) {
        onStatusChange(false);
      }
    } finally {
      setLoading(false);
      setIsRefreshing(false);
    }
  };

  useEffect(() => {
    fetchStatus();
    
    const interval = setInterval(() => fetchStatus(), refreshInterval);
    return () => clearInterval(interval);
  }, [refreshInterval]);

  const formatBytes = (bytes: number): string => {
    const gb = bytes / (1024 ** 3);
    return `${gb.toFixed(1)} GB`;
  };

  const formatTime = (seconds: number): string => {
    return `${seconds.toFixed(1)}s`;
  };

  const getStatusColor = () => {
    if (loading) return 'gray';
    if (error) return 'red';
    if (status?.success && status.llm_available && status.status === 'operational') {
      return 'green';
    }
    return 'yellow';
  };

  const getStatusIcon = () => {
    const color = getStatusColor();
    const iconClass = "w-5 h-5";
    
    if (loading || isRefreshing) {
      return <RefreshCw className={`${iconClass} text-blue-500 animate-spin`} />;
    }
    
    switch (color) {
      case 'green':
        return <CheckCircle className={`${iconClass} text-green-500`} />;
      case 'yellow':
        return <AlertTriangle className={`${iconClass} text-yellow-500`} />;
      case 'red':
        return <XCircle className={`${iconClass} text-red-500`} />;
      default:
        return <Brain className={`${iconClass} text-gray-500`} />;
    }
  };

  const getStatusText = () => {
    if (loading) return 'Checking...';
    if (error) return 'Error';
    if (status?.success && status.llm_available && status.status === 'operational') {
      return 'Ready';
    }
    if (status?.connection?.available) return 'Model Missing';
    return 'Disconnected';
  };

  const getStatusBgColor = () => {
    const color = getStatusColor();
    switch (color) {
      case 'green': return 'bg-green-50 border-green-200';
      case 'yellow': return 'bg-yellow-50 border-yellow-200';
      case 'red': return 'bg-red-50 border-red-200';
      default: return 'bg-gray-50 border-gray-200';
    }
  };

  return (
    <div className={`space-y-4 ${className}`}>
      {/* Main Status Card */}
      <div className={`border rounded-lg p-4 ${getStatusBgColor()}`}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            {getStatusIcon()}
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-medium text-gray-900">
                  Ollama LLM Service (gpt-oss:120b)
                </h3>
                <span className={`px-2 py-1 rounded text-xs font-medium ${
                  getStatusColor() === 'green' ? 'bg-green-100 text-green-700' :
                  getStatusColor() === 'yellow' ? 'bg-yellow-100 text-yellow-700' :
                  getStatusColor() === 'red' ? 'bg-red-100 text-red-700' :
                  'bg-gray-100 text-gray-700'
                }`}>
                  {getStatusText()}
                </span>
              </div>
              <p className="text-xs text-gray-600 mt-1">
                {status?.message || 'http://localhost:11434 • 120B Parameter Model'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {lastUpdate && (
              <div className="text-right text-xs text-gray-500">
                <div className="flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  <span>Updated {lastUpdate.toLocaleTimeString()}</span>
                </div>
              </div>
            )}
            
            <button
              onClick={() => fetchStatus(true)}
              disabled={isRefreshing}
              className="p-1 text-gray-400 hover:text-gray-600 disabled:opacity-50"
              title="Refresh status"
            >
              <RefreshCw className={`w-4 h-4 ${isRefreshing ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>

        {/* Error Display */}
        {error && (
          <div className="mt-3 p-2 bg-red-50 border border-red-200 rounded text-sm text-red-700">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4" />
              <span className="font-medium">Connection Error</span>
            </div>
            <p className="mt-1 text-xs">{error}</p>
          </div>
        )}
      </div>

      {/* Detailed Status Information */}
      {showDetailedInfo && status && (
        <div className="space-y-4">
          {/* Connection Details */}
          <div className="border border-gray-200 rounded-lg p-4 bg-white">
            <div className="flex items-center gap-2 mb-3">
              <Server className="w-4 h-4 text-blue-600" />
              <h4 className="text-sm font-medium text-gray-900">Connection Details</h4>
            </div>
            
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div className="flex items-center justify-between p-2 bg-gray-50 rounded">
                <span className="text-gray-600">Host</span>
                <span className="font-mono text-xs">{status.connection.host}:{status.connection.port}</span>
              </div>
              <div className="flex items-center justify-between p-2 bg-gray-50 rounded">
                <span className="text-gray-600">Status</span>
                <span className={`px-2 py-1 rounded text-xs font-medium ${
                  status.connection.available 
                    ? 'bg-green-100 text-green-700' 
                    : 'bg-red-100 text-red-700'
                }`}>
                  {status.connection.available ? 'Connected' : 'Disconnected'}
                </span>
              </div>
            </div>
          </div>

          {/* Model Information */}
          <div className="border border-gray-200 rounded-lg p-4 bg-white">
            <div className="flex items-center gap-2 mb-3">
              <Database className="w-4 h-4 text-purple-600" />
              <h4 className="text-sm font-medium text-gray-900">
                Models ({status.models_available})
              </h4>
            </div>

            {/* gpt-oss:120b specific info */}
            {status.llm_available && status.model === 'gpt-oss:120b' ? (
              <div className="mb-4 p-3 bg-purple-50 border border-purple-200 rounded">
                <div className="flex items-center gap-2 mb-2">
                  <Brain className="w-4 h-4 text-purple-600" />
                  <span className="text-sm font-medium text-purple-900">{status.model}</span>
                  <span className="px-2 py-1 bg-green-100 text-green-700 rounded text-xs">Ready</span>
                  <span className="px-2 py-1 bg-blue-100 text-blue-700 rounded text-xs">120B Model</span>
                </div>
                <div className="text-xs text-purple-800">
                  <div>Service: {status.llm_service}</div>
                  <div>Status: {status.status}</div>
                  <div>Models Available: {status.models_available}</div>
                  <div>Parameters: 120B (Enhanced Reasoning)</div>
                </div>
              </div>
            ) : (
              <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded">
                <div className="flex items-center gap-2 mb-2">
                  <XCircle className="w-4 h-4 text-red-600" />
                  <span className="text-sm font-medium text-red-900">gpt-oss:120b</span>
                  <span className="px-2 py-1 bg-red-100 text-red-700 rounded text-xs">Missing</span>
                </div>
                <div className="text-xs text-red-800">
                  <p>120B parameter model not found. Install with:</p>
                  <code className="bg-red-100 px-1 rounded mt-1 block">ollama pull gpt-oss:120b</code>
                </div>
              </div>
            )}

            {/* Capabilities list */}
            {status.capabilities && status.capabilities.length > 0 && (
              <div className="space-y-2">
                <h5 className="text-xs font-medium text-gray-700">AI Capabilities:</h5>
                <div className="space-y-1">
                  {status.capabilities.map((capability, index) => (
                    <div key={index} className="flex items-center gap-2 p-2 bg-gray-50 rounded text-xs">
                      <CheckCircle className="w-3 h-3 text-green-500" />
                      <span>{capability}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* BOM Parsing Information */}
          <div className="border border-gray-200 rounded-lg p-4 bg-white">
            <div className="flex items-center gap-2 mb-3">
              <Activity className="w-4 h-4 text-blue-600" />
              <h4 className="text-sm font-medium text-gray-900">BOM Processing</h4>
            </div>
            
            <div className="p-3 bg-blue-50 border border-blue-200 rounded">
              <div className="text-sm text-blue-900">
                {status.bom_parsing}
              </div>
            </div>
          </div>

          {/* Instructions */}
          {!status.connection.available && (
            <div className="border border-blue-200 rounded-lg p-4 bg-blue-50">
              <div className="flex items-center gap-2 mb-2">
                <Info className="w-4 h-4 text-blue-600" />
                <h4 className="text-sm font-medium text-blue-900">Setup Instructions</h4>
              </div>
              <div className="text-sm text-blue-800 space-y-1">
                <p>To enable AI-powered BOM generation with 120B reasoning:</p>
                <ol className="list-decimal list-inside space-y-1 text-xs ml-2">
                  <li>Install Ollama: <code className="bg-blue-100 px-1 rounded">curl -fsSL https://ollama.ai/install.sh | sh</code></li>
                  <li>Start service: <code className="bg-blue-100 px-1 rounded">ollama serve</code></li>
                  <li>Install 120B model: <code className="bg-blue-100 px-1 rounded">ollama pull gpt-oss:120b</code></li>
                  <li>Refresh this page to verify connection</li>
                </ol>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default LLMStatus;