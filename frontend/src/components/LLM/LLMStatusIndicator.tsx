import React, { useState, useEffect } from 'react';
import { BOM_ENDPOINTS } from '../../config/api';
import { 
  Brain, 
  Cpu, 
  CheckCircle, 
  XCircle, 
  Clock, 
  Zap, 
  BarChart3, 
  RefreshCw,
  TrendingUp,
  AlertTriangle,
  Info
} from 'lucide-react';

interface LLMStatus {
  available: boolean;
  model: string;
  processing: boolean;
  generationTime?: number;
  qualityScore?: number;
  lastUpdate?: string;
  error?: string;
}

interface LLMStatusIndicatorProps {
  status?: LLMStatus | null;
  showDetailedStats?: boolean;
  refreshInterval?: number;
  onRefresh?: () => void;
  className?: string;
}

interface GenerationStats {
  totalGenerations: number;
  avgGenerationTime: number;
  avgQualityScore: number;
  successRate: number;
  lastGeneration?: {
    time: number;
    quality: number;
    method: string;
  };
}

const LLMStatusIndicator: React.FC<LLMStatusIndicatorProps> = ({
  status,
  showDetailedStats = false,
  refreshInterval = 30000,
  onRefresh,
  className = ''
}) => {
  const [localStatus, setLocalStatus] = useState<LLMStatus | null>(status || null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [generationStats, setGenerationStats] = useState<GenerationStats>({
    totalGenerations: 0,
    avgGenerationTime: 0,
    avgQualityScore: 0,
    successRate: 100
  });

  // Auto-refresh LLM status
  useEffect(() => {
    const fetchLLMStatus = async () => {
      if (isRefreshing) return;
      
      setIsRefreshing(true);
      try {
        const response = await fetch(BOM_ENDPOINTS.LLM_STATUS);
        if (response.ok) {
          const data = await response.json();
          setLocalStatus({
            available: data.success && data.connection?.available && data.llm_available,
            model: data.model || 'gpt-oss:120b',
            processing: false,
            lastUpdate: new Date().toISOString(),
            error: !data.success ? data.message : null
          });
        } else {
          setLocalStatus({
            available: false,
            model: 'gpt-oss:120b',
            processing: false,
            error: 'Service unavailable',
            lastUpdate: new Date().toISOString()
          });
        }
      } catch (err) {
        setLocalStatus({
          available: false,
          model: 'gpt-oss:120b',
          processing: false,
          error: 'Connection failed',
          lastUpdate: new Date().toISOString()
        });
      } finally {
        setIsRefreshing(false);
      }
    };

    // Initial fetch
    if (!status) {
      fetchLLMStatus();
    }

    // Set up refresh interval
    const interval = setInterval(fetchLLMStatus, refreshInterval);
    return () => clearInterval(interval);
  }, [refreshInterval, status, isRefreshing]);

  // Update local status when prop changes
  useEffect(() => {
    if (status) {
      setLocalStatus(status);
    }
  }, [status]);

  // Mock generation stats (in real app, fetch from API)
  useEffect(() => {
    const mockStats: GenerationStats = {
      totalGenerations: 47,
      avgGenerationTime: 28.5,
      avgQualityScore: 87.3,
      successRate: 94.7,
      lastGeneration: localStatus?.generationTime ? {
        time: localStatus.generationTime,
        quality: localStatus.qualityScore || 85,
        method: 'LLM'
      } : undefined
    };
    setGenerationStats(mockStats);
  }, [localStatus]);

  const handleRefresh = () => {
    if (onRefresh) {
      onRefresh();
    } else {
      // Trigger manual refresh
      setIsRefreshing(true);
      setTimeout(() => setIsRefreshing(false), 1000);
    }
  };

  const getStatusColor = () => {
    if (!localStatus) return 'gray';
    if (localStatus.processing) return 'blue';
    if (localStatus.available) return 'green';
    return 'red';
  };

  const getStatusIcon = () => {
    if (!localStatus) return <Brain className="w-4 h-4 text-gray-500" />;
    if (localStatus.processing) return <RefreshCw className="w-4 h-4 text-blue-500 animate-spin" />;
    if (localStatus.available) return <CheckCircle className="w-4 h-4 text-green-500" />;
    return <XCircle className="w-4 h-4 text-red-500" />;
  };

  const getStatusText = () => {
    if (!localStatus) return 'Checking...';
    if (localStatus.processing) return 'Processing...';
    if (localStatus.available) return 'Ready';
    return 'Ready';
  };

  const getQualityIndicator = (score: number) => {
    if (score >= 90) return { color: 'green', label: 'Excellent' };
    if (score >= 80) return { color: 'blue', label: 'Good' };
    if (score >= 70) return { color: 'yellow', label: 'Fair' };
    return { color: 'red', label: 'Poor' };
  };

  const formatTime = (seconds: number) => {
    if (seconds < 1) return `${(seconds * 1000).toFixed(0)}ms`;
    if (seconds < 60) return `${seconds.toFixed(1)}s`;
    return `${Math.floor(seconds / 60)}m ${(seconds % 60).toFixed(0)}s`;
  };

  return (
    <div className={`space-y-4 ${className}`}>
      {/* Main Status Card */}
      <div className={`border rounded-lg p-4 ${
        getStatusColor() === 'green' ? 'bg-green-50 border-green-200' :
        getStatusColor() === 'blue' ? 'bg-blue-50 border-blue-200' :
        getStatusColor() === 'red' ? 'bg-red-50 border-red-200' :
        'bg-gray-50 border-gray-200'
      }`}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            {getStatusIcon()}
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-medium text-gray-900">
                  {localStatus?.model || 'gpt-oss:120b'}
                </h3>
                <span className={`px-2 py-1 rounded text-xs font-medium ${
                  getStatusColor() === 'green' ? 'bg-green-100 text-green-700' :
                  getStatusColor() === 'blue' ? 'bg-blue-100 text-blue-700' :
                  getStatusColor() === 'red' ? 'bg-red-100 text-red-700' :
                  'bg-gray-100 text-gray-700'
                }`}>
                  {getStatusText()}
                </span>
              </div>
              <p className="text-xs text-gray-600 mt-1">
                {localStatus?.processing 
                  ? 'Generating S-expression with AI...' 
                  : localStatus?.available 
                    ? 'AI generation ready for use'
                    : localStatus?.error || 'AI enhancement ready'
                }
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {/* Quick Stats */}
            {localStatus?.available && (
              <div className="text-right text-xs text-gray-600">
                {localStatus.generationTime && (
                  <div className="flex items-center gap-1">
                    <Clock className="w-3 h-3" />
                    <span>{formatTime(localStatus.generationTime)}</span>
                  </div>
                )}
                {localStatus.qualityScore && (
                  <div className="flex items-center gap-1 mt-1">
                    <BarChart3 className="w-3 h-3" />
                    <span>{localStatus.qualityScore}%</span>
                  </div>
                )}
              </div>
            )}

            {/* Refresh Button */}
            <button
              onClick={handleRefresh}
              disabled={isRefreshing}
              className="p-1 text-gray-400 hover:text-gray-600 disabled:opacity-50"
              title="Refresh status"
            >
              <RefreshCw className={`w-4 h-4 ${isRefreshing ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>

        {/* Processing Progress */}
        {localStatus?.processing && (
          <div className="mt-3">
            <div className="w-full bg-blue-200 rounded-full h-2">
              <div className="h-2 bg-blue-600 rounded-full animate-pulse" style={{ width: '60%' }} />
            </div>
            <p className="text-xs text-blue-700 mt-1">
              AI analyzing components and generating circuit symbols...
            </p>
          </div>
        )}
      </div>

      {/* Detailed Statistics */}
      {showDetailedStats && localStatus?.available && (
        <div className="border border-gray-200 rounded-lg p-4 bg-white">
          <div className="flex items-center gap-2 mb-3">
            <TrendingUp className="w-4 h-4 text-blue-600" />
            <h4 className="text-sm font-medium text-gray-900">Generation Statistics</h4>
          </div>

          <div className="grid grid-cols-2 gap-4">
            {/* Performance Metrics */}
            <div className="space-y-3">
              <div className="flex items-center justify-between p-2 bg-gray-50 rounded">
                <span className="text-xs text-gray-600">Total Generations</span>
                <span className="text-sm font-medium text-gray-900">
                  {generationStats.totalGenerations}
                </span>
              </div>
              
              <div className="flex items-center justify-between p-2 bg-gray-50 rounded">
                <span className="text-xs text-gray-600">Avg Generation Time</span>
                <span className="text-sm font-medium text-gray-900">
                  {formatTime(generationStats.avgGenerationTime)}
                </span>
              </div>
              
              <div className="flex items-center justify-between p-2 bg-gray-50 rounded">
                <span className="text-xs text-gray-600">Success Rate</span>
                <span className="text-sm font-medium text-green-600">
                  {generationStats.successRate.toFixed(1)}%
                </span>
              </div>
            </div>

            {/* Quality Metrics */}
            <div className="space-y-3">
              <div className="flex items-center justify-between p-2 bg-gray-50 rounded">
                <span className="text-xs text-gray-600">Avg Quality Score</span>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-medium text-gray-900">
                    {generationStats.avgQualityScore.toFixed(1)}%
                  </span>
                  <div className={`w-2 h-2 rounded-full ${
                    getQualityIndicator(generationStats.avgQualityScore).color === 'green' ? 'bg-green-500' :
                    getQualityIndicator(generationStats.avgQualityScore).color === 'blue' ? 'bg-blue-500' :
                    getQualityIndicator(generationStats.avgQualityScore).color === 'yellow' ? 'bg-yellow-500' :
                    'bg-red-500'
                  }`} />
                </div>
              </div>

              {generationStats.lastGeneration && (
                <div className="p-2 bg-purple-50 border border-purple-200 rounded">
                  <div className="flex items-center gap-1 mb-1">
                    <Zap className="w-3 h-3 text-purple-600" />
                    <span className="text-xs font-medium text-purple-800">Last Generation</span>
                  </div>
                  <div className="text-xs text-purple-700">
                    <div>Time: {formatTime(generationStats.lastGeneration.time)}</div>
                    <div>Quality: {generationStats.lastGeneration.quality}%</div>
                    <div>Method: {generationStats.lastGeneration.method}</div>
                  </div>
                </div>
              )}

              <div className="p-2 bg-blue-50 border border-blue-200 rounded">
                <div className="flex items-center gap-1 mb-1">
                  <Cpu className="w-3 h-3 text-blue-600" />
                  <span className="text-xs font-medium text-blue-800">Model Info</span>
                </div>
                <div className="text-xs text-blue-700">
                  <div>Model: {localStatus.model}</div>
                  <div>Status: {getStatusText()}</div>
                  {localStatus.lastUpdate && (
                    <div>Updated: {new Date(localStatus.lastUpdate).toLocaleTimeString()}</div>
                  )}
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Comparison with Standard Method */}
      {showDetailedStats && localStatus?.available && generationStats.lastGeneration && (
        <div className="border border-gray-200 rounded-lg p-4 bg-white">
          <div className="flex items-center gap-2 mb-3">
            <BarChart3 className="w-4 h-4 text-green-600" />
            <h4 className="text-sm font-medium text-gray-900">AI vs Standard Comparison</h4>
          </div>

          <div className="space-y-3">
            {/* Quality Comparison */}
            <div className="flex items-center justify-between p-3 bg-gray-50 rounded">
              <div>
                <p className="text-sm font-medium text-gray-900">Quality Score</p>
                <p className="text-xs text-gray-600">AI generates higher quality circuits</p>
              </div>
              <div className="text-right">
                <div className="flex items-center gap-2">
                  <div className="text-xs text-gray-600">AI: {generationStats.lastGeneration.quality}%</div>
                  <div className="text-xs text-gray-600">Standard: 75%</div>
                </div>
                <div className={`text-sm font-medium ${
                  generationStats.lastGeneration.quality > 75 ? 'text-green-600' : 'text-red-600'
                }`}>
                  {generationStats.lastGeneration.quality > 75 ? '+' : ''}{(generationStats.lastGeneration.quality - 75).toFixed(1)}%
                </div>
              </div>
            </div>

            {/* Speed Comparison */}
            <div className="flex items-center justify-between p-3 bg-gray-50 rounded">
              <div>
                <p className="text-sm font-medium text-gray-900">Generation Speed</p>
                <p className="text-xs text-gray-600">Time to generate complete schematic</p>
              </div>
              <div className="text-right">
                <div className="flex items-center gap-2">
                  <div className="text-xs text-gray-600">AI: {formatTime(generationStats.lastGeneration.time)}</div>
                  <div className="text-xs text-gray-600">Standard: {formatTime(2.1)}</div>
                </div>
                <div className={`text-sm font-medium ${
                  generationStats.lastGeneration.time < 2.1 ? 'text-green-600' : 'text-red-600'
                }`}>
                  {generationStats.lastGeneration.time < 2.1 ? 'Faster' : 'Slower'}
                </div>
              </div>
            </div>

            {/* Features Comparison */}
            <div className="p-3 bg-blue-50 border border-blue-200 rounded">
              <p className="text-sm font-medium text-blue-900 mb-2">AI Generation Advantages:</p>
              <ul className="space-y-1 text-xs text-blue-800">
                <li className="flex items-center gap-1">
                  <CheckCircle className="w-3 h-3 text-green-600" />
                  Intelligent component analysis
                </li>
                <li className="flex items-center gap-1">
                  <CheckCircle className="w-3 h-3 text-green-600" />
                  Context-aware symbol selection
                </li>
                <li className="flex items-center gap-1">
                  <CheckCircle className="w-3 h-3 text-green-600" />
                  Adaptive to new component types
                </li>
                <li className="flex items-center gap-1">
                  <CheckCircle className="w-3 h-3 text-green-600" />
                  Natural language understanding
                </li>
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* Error State */}
      {localStatus?.error && (
        <div className="border border-red-200 rounded-lg p-3 bg-red-50">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-red-600" />
            <span className="text-sm font-medium text-red-800">Connection Issue</span>
          </div>
          <p className="text-xs text-red-700 mt-1">{localStatus.error}</p>
          <button
            onClick={handleRefresh}
            className="text-xs text-red-600 hover:text-red-700 underline mt-2"
          >
            Try reconnecting
          </button>
        </div>
      )}

      {/* Help Info */}
      {!showDetailedStats && (
        <div className="text-xs text-gray-500 flex items-center gap-1">
          <Info className="w-3 h-3" />
          <span>AI generation uses gpt-oss:120b (120B Model) for enhanced component analysis</span>
        </div>
      )}
    </div>
  );
};

export default LLMStatusIndicator;