import React, { useState, useEffect, useMemo, useRef } from 'react';
import { 
  BarChart3, Download, Eye, EyeOff, Filter, TrendingUp, TrendingDown, 
  Target, Route, Layers, Clock, Zap, AlertTriangle, CheckCircle2, 
  ArrowUpRight, ArrowDownRight, RefreshCw, Share2, Settings, 
  FileText, Image, Code, Database, Award, Cpu, Activity
} from 'lucide-react';
import './RoutingResults.css';

// Types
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

interface RouteInfo {
  routeId: string;
  netId: string;
  netName: string;
  totalLength: number;
  viaCount: number;
  layerChanges: number;
  efficiency: number;
  priority: number;
  segments: number;
  startPin: string;
  endPin: string;
}

interface ComparisonData {
  job1: {
    jobId: string;
    algorithm: string;
    metrics: RoutingMetrics;
    completedAt: string;
  };
  job2: {
    jobId: string;
    algorithm: string;
    metrics: RoutingMetrics;
    completedAt: string;
  };
  improvements: {
    totalLength: { difference: number; percentage: number; better: string };
    viaCount: { difference: number; percentage: number; better: string };
    routingEfficiency: { difference: number; percentage: number; better: string };
    completionRate: { difference: number; percentage: number; better: string };
  };
  overallWinner: string;
  recommendation: string;
}

interface QualityAnalysis {
  overall: 'excellent' | 'good' | 'fair' | 'poor';
  score: number;
  breakdown: {
    efficiency: { score: number; rating: string };
    congestion: { score: number; rating: string };
    viaOptimization: { score: number; rating: string };
    designRules: { score: number; rating: string };
    layerBalance: { score: number; rating: string };
  };
  recommendations: string[];
}

interface RoutingResultsProps {
  jobId: string;
  metrics: RoutingMetrics;
  routes: RouteInfo[];
  onExport: (format: string, options?: any) => Promise<void>;
  onCompare?: (otherJobId: string) => Promise<ComparisonData>;
  onVisualize?: (routeIds: string[]) => void;
  isLoading?: boolean;
  availableJobs?: Array<{ jobId: string; algorithm: string; completedAt: string }>;
}

const RoutingResults: React.FC<RoutingResultsProps> = ({
  jobId,
  metrics,
  routes,
  onExport,
  onCompare,
  onVisualize,
  isLoading = false,
  availableJobs = []
}) => {
  // State
  const [selectedTab, setSelectedTab] = useState<'overview' | 'routes' | 'analysis' | 'comparison'>('overview');
  const [routeFilter, setRouteFilter] = useState<'all' | 'critical' | 'failed' | 'optimized'>('all');
  const [sortBy, setSortBy] = useState<'length' | 'vias' | 'efficiency' | 'priority'>('length');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const [selectedRoutes, setSelectedRoutes] = useState<Set<string>>(new Set());
  const [comparisonData, setComparisonData] = useState<ComparisonData | null>(null);
  const [compareJobId, setCompareJobId] = useState<string>('');
  const [isComparing, setIsComparing] = useState(false);
  const [qualityAnalysis, setQualityAnalysis] = useState<QualityAnalysis | null>(null);
  const [showExportOptions, setShowExportOptions] = useState(false);
  const [visibleLayers, setVisibleLayers] = useState<Set<number>>(new Set());

  // Refs
  const chartRef = useRef<HTMLCanvasElement>(null);
  const layerChartRef = useRef<HTMLCanvasElement>(null);

  // Memoized calculations
  const filteredRoutes = useMemo(() => {
    let filtered = routes;

    // Apply filters
    switch (routeFilter) {
      case 'critical':
        filtered = routes.filter(r => r.priority >= 8);
        break;
      case 'failed':
        filtered = routes.filter(r => r.efficiency < 0.5);
        break;
      case 'optimized':
        filtered = routes.filter(r => r.efficiency >= 0.8 && r.viaCount <= 2);
        break;
    }

    // Apply sorting
    filtered.sort((a, b) => {
      let aVal, bVal;
      switch (sortBy) {
        case 'length':
          aVal = a.totalLength;
          bVal = b.totalLength;
          break;
        case 'vias':
          aVal = a.viaCount;
          bVal = b.viaCount;
          break;
        case 'efficiency':
          aVal = a.efficiency;
          bVal = b.efficiency;
          break;
        case 'priority':
          aVal = a.priority;
          bVal = b.priority;
          break;
        default:
          return 0;
      }

      if (sortOrder === 'asc') {
        return aVal - bVal;
      } else {
        return bVal - aVal;
      }
    });

    return filtered;
  }, [routes, routeFilter, sortBy, sortOrder]);

  // Calculate quality analysis
  useEffect(() => {
    const analysis = calculateQualityAnalysis(metrics, routes);
    setQualityAnalysis(analysis);
  }, [metrics, routes]);

  // Initialize visible layers
  useEffect(() => {
    const layers = new Set(Object.keys(metrics.layerUtilization).map(Number));
    setVisibleLayers(layers);
  }, [metrics.layerUtilization]);

  // Quality analysis calculation
  const calculateQualityAnalysis = (metrics: RoutingMetrics, routes: RouteInfo[]): QualityAnalysis => {
    const efficiency = {
      score: Math.round(metrics.routingEfficiency * 100),
      rating: metrics.routingEfficiency >= 0.9 ? 'excellent' : 
              metrics.routingEfficiency >= 0.8 ? 'good' : 
              metrics.routingEfficiency >= 0.6 ? 'fair' : 'poor'
    };

    const congestion = {
      score: Math.round(Math.max(0, 100 - metrics.congestionScore * 10)),
      rating: metrics.congestionScore <= 0.2 ? 'excellent' : 
              metrics.congestionScore <= 0.5 ? 'good' : 
              metrics.congestionScore <= 1.0 ? 'fair' : 'poor'
    };

    const avgVias = routes.reduce((sum, r) => sum + r.viaCount, 0) / routes.length;
    const viaOptimization = {
      score: Math.round(Math.max(0, 100 - avgVias * 15)),
      rating: avgVias <= 2 ? 'excellent' : 
              avgVias <= 4 ? 'good' : 
              avgVias <= 6 ? 'fair' : 'poor'
    };

    const designRules = {
      score: Math.round(Math.max(0, 100 - metrics.designRuleViolations * 20)),
      rating: metrics.designRuleViolations === 0 ? 'excellent' : 
              metrics.designRuleViolations <= 2 ? 'good' : 
              metrics.designRuleViolations <= 5 ? 'fair' : 'poor'
    };

    const layerValues = Object.values(metrics.layerUtilization);
    const layerVariance = layerValues.length > 1 ? 
      layerValues.reduce((sum, val) => sum + Math.pow(val - layerValues.reduce((a, b) => a + b) / layerValues.length, 2), 0) / layerValues.length : 0;
    const layerBalance = {
      score: Math.round(Math.max(0, 100 - layerVariance * 200)),
      rating: layerVariance <= 0.1 ? 'excellent' : 
              layerVariance <= 0.25 ? 'good' : 
              layerVariance <= 0.5 ? 'fair' : 'poor'
    };

    const overallScore = (efficiency.score + congestion.score + viaOptimization.score + designRules.score + layerBalance.score) / 5;
    const overall: QualityAnalysis['overall'] = 
      overallScore >= 90 ? 'excellent' : 
      overallScore >= 75 ? 'good' : 
      overallScore >= 60 ? 'fair' : 'poor';

    const recommendations: string[] = [];
    if (efficiency.score < 80) recommendations.push('Consider using genetic algorithm for better routing efficiency');
    if (congestion.score < 70) recommendations.push('Increase board size or reduce component density');
    if (viaOptimization.score < 70) recommendations.push('Enable via minimization optimization');
    if (designRules.score < 90) recommendations.push('Review and adjust design rule constraints');
    if (layerBalance.score < 70) recommendations.push('Better distribute routes across available layers');

    return {
      overall,
      score: Math.round(overallScore),
      breakdown: { efficiency, congestion, viaOptimization, designRules, layerBalance },
      recommendations
    };
  };

  // Handle route selection
  const toggleRouteSelection = (routeId: string) => {
    const newSelection = new Set(selectedRoutes);
    if (newSelection.has(routeId)) {
      newSelection.delete(routeId);
    } else {
      newSelection.add(routeId);
    }
    setSelectedRoutes(newSelection);
  };

  // Handle comparison
  const handleCompare = async () => {
    if (!compareJobId || !onCompare) return;

    setIsComparing(true);
    try {
      const data = await onCompare(compareJobId);
      setComparisonData(data);
    } catch (error) {
      console.error('Failed to compare:', error);
    } finally {
      setIsComparing(false);
    }
  };

  // Export handlers
  const handleExport = async (format: string) => {
    const options = {
      includeRoutes: selectedTab === 'routes',
      includeAnalysis: selectedTab === 'analysis',
      selectedRoutes: Array.from(selectedRoutes),
      layers: Array.from(visibleLayers)
    };

    try {
      await onExport(format, options);
    } catch (error) {
      console.error('Export failed:', error);
    }
  };

  // Format numbers
  const formatNumber = (num: number, decimals: number = 1): string => {
    return num.toFixed(decimals);
  };

  const formatPercentage = (num: number): string => {
    return `${(num * 100).toFixed(1)}%`;
  };

  const formatDuration = (seconds: number): string => {
    if (seconds < 60) return `${Math.round(seconds)}s`;
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
    return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
  };

  // Get metric trend icon
  const getTrendIcon = (current: number, baseline: number, higherIsBetter: boolean = true) => {
    const isImproved = higherIsBetter ? current > baseline : current < baseline;
    return isImproved ? 
      <TrendingUp className="w-4 h-4 text-green-500" /> : 
      <TrendingDown className="w-4 h-4 text-red-500" />;
  };

  // Get quality color
  const getQualityColor = (rating: string): string => {
    switch (rating) {
      case 'excellent': return 'text-green-600';
      case 'good': return 'text-blue-600';
      case 'fair': return 'text-yellow-600';
      case 'poor': return 'text-red-600';
      default: return 'text-gray-600';
    }
  };

  return (
    <div className="routing-results">
      {/* Header */}
      <div className="results-header">
        <div className="header-info">
          <h2>Routing Results</h2>
          <div className="job-details">
            <span className="job-id">Job: {jobId.slice(-8)}</span>
            <span className="algorithm-badge">{metrics.algorithmUsed}</span>
            {qualityAnalysis && (
              <span className={`quality-badge ${qualityAnalysis.overall}`}>
                <Award className="w-4 h-4" />
                {qualityAnalysis.overall.toUpperCase()} ({qualityAnalysis.score}/100)
              </span>
            )}
          </div>
        </div>

        <div className="header-actions">
          <div className="export-dropdown">
            <button 
              className="export-btn"
              onClick={() => setShowExportOptions(!showExportOptions)}
            >
              <Download className="w-4 h-4" />
              Export
            </button>
            {showExportOptions && (
              <div className="export-options">
                <button onClick={() => handleExport('json')}>
                  <Code className="w-4 h-4" />
                  JSON
                </button>
                <button onClick={() => handleExport('csv')}>
                  <FileText className="w-4 h-4" />
                  CSV
                </button>
                <button onClick={() => handleExport('kicad')}>
                  <Database className="w-4 h-4" />
                  KiCad
                </button>
                <button onClick={() => handleExport('gerber')}>
                  <Layers className="w-4 h-4" />
                  Gerber
                </button>
                <button onClick={() => handleExport('pdf')}>
                  <FileText className="w-4 h-4" />
                  Report (PDF)
                </button>
              </div>
            )}
          </div>

          <button className="share-btn">
            <Share2 className="w-4 h-4" />
            Share
          </button>
        </div>
      </div>

      {/* Tab Navigation */}
      <div className="tab-navigation">
        <button 
          className={`tab-btn ${selectedTab === 'overview' ? 'active' : ''}`}
          onClick={() => setSelectedTab('overview')}
        >
          <BarChart3 className="w-4 h-4" />
          Overview
        </button>
        <button 
          className={`tab-btn ${selectedTab === 'routes' ? 'active' : ''}`}
          onClick={() => setSelectedTab('routes')}
        >
          <Route className="w-4 h-4" />
          Routes ({routes.length})
        </button>
        <button 
          className={`tab-btn ${selectedTab === 'analysis' ? 'active' : ''}`}
          onClick={() => setSelectedTab('analysis')}
        >
          <Target className="w-4 h-4" />
          Quality Analysis
        </button>
        {availableJobs.length > 0 && (
          <button 
            className={`tab-btn ${selectedTab === 'comparison' ? 'active' : ''}`}
            onClick={() => setSelectedTab('comparison')}
          >
            <Activity className="w-4 h-4" />
            Comparison
          </button>
        )}
      </div>

      {/* Tab Content */}
      <div className="tab-content">
        {/* Overview Tab */}
        {selectedTab === 'overview' && (
          <div className="overview-tab">
            {/* Key Metrics */}
            <div className="metrics-grid">
              <div className="metric-card primary">
                <div className="metric-header">
                  <Route className="w-6 h-6" />
                  <span>Total Length</span>
                </div>
                <div className="metric-value">{formatNumber(metrics.totalLength, 2)} mm</div>
                <div className="metric-detail">
                  Avg: {formatNumber(metrics.avgRouteLength, 2)} mm
                </div>
              </div>

              <div className="metric-card">
                <div className="metric-header">
                  <Layers className="w-6 h-6" />
                  <span>Via Count</span>
                </div>
                <div className="metric-value">{metrics.viaCount}</div>
                <div className="metric-detail">
                  {formatNumber(metrics.viaCount / routes.length, 1)} per route
                </div>
              </div>

              <div className="metric-card">
                <div className="metric-header">
                  <Target className="w-6 h-6" />
                  <span>Efficiency</span>
                </div>
                <div className="metric-value">{formatPercentage(metrics.routingEfficiency)}</div>
                <div className="metric-detail">
                  Completion: {formatPercentage(metrics.completionRate)}
                </div>
              </div>

              <div className="metric-card">
                <div className="metric-header">
                  <Clock className="w-6 h-6" />
                  <span>Routing Time</span>
                </div>
                <div className="metric-value">{formatDuration(metrics.routingTime)}</div>
                <div className="metric-detail">
                  {metrics.optimizationIterations && `${metrics.optimizationIterations} iterations`}
                </div>
              </div>

              <div className="metric-card">
                <div className="metric-header">
                  <Zap className="w-6 h-6" />
                  <span>Congestion</span>
                </div>
                <div className="metric-value">{formatNumber(metrics.congestionScore, 3)}</div>
                <div className="metric-detail">
                  {metrics.congestionScore <= 0.5 ? 'Low' : metrics.congestionScore <= 1.0 ? 'Medium' : 'High'}
                </div>
              </div>

              <div className="metric-card">
                <div className="metric-header">
                  <AlertTriangle className="w-6 h-6" />
                  <span>DRC Violations</span>
                </div>
                <div className="metric-value">{metrics.designRuleViolations}</div>
                <div className="metric-detail">
                  {metrics.designRuleViolations === 0 ? 'Clean' : 'Needs review'}
                </div>
              </div>
            </div>

            {/* Layer Utilization */}
            <div className="layer-utilization">
              <h3>Layer Utilization</h3>
              <div className="layer-bars">
                {Object.entries(metrics.layerUtilization).map(([layer, utilization]) => (
                  <div key={layer} className="layer-bar">
                    <div className="layer-info">
                      <span className="layer-name">Layer {layer}</span>
                      <span className="layer-value">{formatPercentage(utilization)}</span>
                    </div>
                    <div className="utilization-bar">
                      <div 
                        className="utilization-fill"
                        style={{ width: `${utilization * 100}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Algorithm Performance */}
            <div className="algorithm-performance">
              <h3>Algorithm Performance</h3>
              <div className="performance-stats">
                <div className="stat-item">
                  <Cpu className="w-5 h-5" />
                  <div className="stat-content">
                    <span className="stat-label">Algorithm</span>
                    <span className="stat-value">{metrics.algorithmUsed}</span>
                  </div>
                </div>
                {metrics.optimizationIterations && (
                  <div className="stat-item">
                    <RefreshCw className="w-5 h-5" />
                    <div className="stat-content">
                      <span className="stat-label">Iterations</span>
                      <span className="stat-value">{metrics.optimizationIterations}</span>
                    </div>
                  </div>
                )}
                {metrics.convergenceAchieved !== undefined && (
                  <div className="stat-item">
                    <CheckCircle2 className="w-5 h-5" />
                    <div className="stat-content">
                      <span className="stat-label">Convergence</span>
                      <span className="stat-value">
                        {metrics.convergenceAchieved ? 'Achieved' : 'Not achieved'}
                      </span>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Routes Tab */}
        {selectedTab === 'routes' && (
          <div className="routes-tab">
            {/* Route Controls */}
            <div className="route-controls">
              <div className="filter-controls">
                <select 
                  value={routeFilter}
                  onChange={(e) => setRouteFilter(e.target.value as any)}
                  className="filter-select"
                >
                  <option value="all">All Routes</option>
                  <option value="critical">Critical Routes</option>
                  <option value="failed">Failed Routes</option>
                  <option value="optimized">Optimized Routes</option>
                </select>

                <select 
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as any)}
                  className="sort-select"
                >
                  <option value="length">Sort by Length</option>
                  <option value="vias">Sort by Via Count</option>
                  <option value="efficiency">Sort by Efficiency</option>
                  <option value="priority">Sort by Priority</option>
                </select>

                <button 
                  className="sort-order-btn"
                  onClick={() => setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc')}
                >
                  {sortOrder === 'asc' ? <ArrowUpRight className="w-4 h-4" /> : <ArrowDownRight className="w-4 h-4" />}
                </button>
              </div>

              <div className="selection-controls">
                <span className="selection-info">
                  {selectedRoutes.size} of {filteredRoutes.length} selected
                </span>
                {selectedRoutes.size > 0 && onVisualize && (
                  <button 
                    className="visualize-btn"
                    onClick={() => onVisualize(Array.from(selectedRoutes))}
                  >
                    <Eye className="w-4 h-4" />
                    Visualize Selected
                  </button>
                )}
              </div>
            </div>

            {/* Routes Table */}
            <div className="routes-table">
              <div className="table-header">
                <div className="header-cell select">
                  <input 
                    type="checkbox"
                    checked={selectedRoutes.size === filteredRoutes.length}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setSelectedRoutes(new Set(filteredRoutes.map(r => r.routeId)));
                      } else {
                        setSelectedRoutes(new Set());
                      }
                    }}
                  />
                </div>
                <div className="header-cell">Net</div>
                <div className="header-cell">Length (mm)</div>
                <div className="header-cell">Vias</div>
                <div className="header-cell">Efficiency</div>
                <div className="header-cell">Priority</div>
                <div className="header-cell">Layers</div>
              </div>

              <div className="table-body">
                {filteredRoutes.map((route) => (
                  <div key={route.routeId} className="table-row">
                    <div className="table-cell select">
                      <input 
                        type="checkbox"
                        checked={selectedRoutes.has(route.routeId)}
                        onChange={() => toggleRouteSelection(route.routeId)}
                      />
                    </div>
                    <div className="table-cell">
                      <div className="net-info">
                        <span className="net-name">{route.netName}</span>
                        <span className="net-pins">{route.startPin} → {route.endPin}</span>
                      </div>
                    </div>
                    <div className="table-cell">{formatNumber(route.totalLength, 2)}</div>
                    <div className="table-cell">
                      <span className={`via-count ${route.viaCount > 5 ? 'high' : route.viaCount > 2 ? 'medium' : 'low'}`}>
                        {route.viaCount}
                      </span>
                    </div>
                    <div className="table-cell">
                      <div className="efficiency-bar">
                        <div 
                          className="efficiency-fill"
                          style={{ width: `${route.efficiency * 100}%` }}
                        />
                        <span className="efficiency-text">{formatPercentage(route.efficiency)}</span>
                      </div>
                    </div>
                    <div className="table-cell">
                      <span className={`priority-badge priority-${route.priority >= 8 ? 'high' : route.priority >= 5 ? 'medium' : 'low'}`}>
                        {route.priority}
                      </span>
                    </div>
                    <div className="table-cell">{route.layerChanges + 1}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Quality Analysis Tab */}
        {selectedTab === 'analysis' && qualityAnalysis && (
          <div className="analysis-tab">
            {/* Overall Quality Score */}
            <div className="quality-overview">
              <div className="quality-score">
                <div className="score-circle">
                  <div className={`score-text ${qualityAnalysis.overall}`}>
                    {qualityAnalysis.score}
                  </div>
                  <div className="score-label">Quality Score</div>
                </div>
                <div className="score-details">
                  <h3 className={getQualityColor(qualityAnalysis.overall)}>
                    {qualityAnalysis.overall.toUpperCase()} Quality
                  </h3>
                  <p>Your routing demonstrates {qualityAnalysis.overall} performance across all metrics.</p>
                </div>
              </div>
            </div>

            {/* Quality Breakdown */}
            <div className="quality-breakdown">
              <h3>Quality Breakdown</h3>
              <div className="breakdown-grid">
                {Object.entries(qualityAnalysis.breakdown).map(([key, value]) => (
                  <div key={key} className="breakdown-item">
                    <div className="breakdown-header">
                      <span className="breakdown-name">
                        {key.charAt(0).toUpperCase() + key.slice(1).replace(/([A-Z])/g, ' $1')}
                      </span>
                      <span className={`breakdown-rating ${getQualityColor(value.rating)}`}>
                        {value.rating.toUpperCase()}
                      </span>
                    </div>
                    <div className="breakdown-bar">
                      <div 
                        className={`breakdown-fill ${value.rating}`}
                        style={{ width: `${value.score}%` }}
                      />
                    </div>
                    <div className="breakdown-score">{value.score}/100</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Recommendations */}
            {qualityAnalysis.recommendations.length > 0 && (
              <div className="recommendations">
                <h3>Recommendations for Improvement</h3>
                <div className="recommendation-list">
                  {qualityAnalysis.recommendations.map((rec, index) => (
                    <div key={index} className="recommendation-item">
                      <Settings className="w-4 h-4 text-blue-500" />
                      <span>{rec}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Comparison Tab */}
        {selectedTab === 'comparison' && (
          <div className="comparison-tab">
            {!comparisonData ? (
              <div className="comparison-setup">
                <h3>Compare with Another Job</h3>
                <div className="comparison-controls">
                  <select 
                    value={compareJobId}
                    onChange={(e) => setCompareJobId(e.target.value)}
                    className="job-select"
                  >
                    <option value="">Select a job to compare...</option>
                    {availableJobs.filter(job => job.jobId !== jobId).map(job => (
                      <option key={job.jobId} value={job.jobId}>
                        {job.jobId.slice(-8)} - {job.algorithm} ({new Date(job.completedAt).toLocaleDateString()})
                      </option>
                    ))}
                  </select>
                  <button 
                    className="compare-btn"
                    onClick={handleCompare}
                    disabled={!compareJobId || isComparing}
                  >
                    {isComparing ? <RefreshCw className="w-4 h-4 animate-spin" /> : <BarChart3 className="w-4 h-4" />}
                    Compare
                  </button>
                </div>
              </div>
            ) : (
              <div className="comparison-results">
                <div className="comparison-header">
                  <h3>Algorithm Comparison</h3>
                  <div className="winner-badge">
                    <Award className="w-5 h-5" />
                    Winner: {comparisonData.overallWinner === 'job1' ? comparisonData.job1.algorithm : comparisonData.job2.algorithm}
                  </div>
                </div>

                <div className="comparison-grid">
                  <div className="comparison-card">
                    <h4>{comparisonData.job1.algorithm}</h4>
                    <div className="job-metrics">
                      <div className="metric">
                        <span>Length:</span>
                        <span>{formatNumber(comparisonData.job1.metrics.totalLength, 2)} mm</span>
                      </div>
                      <div className="metric">
                        <span>Vias:</span>
                        <span>{comparisonData.job1.metrics.viaCount}</span>
                      </div>
                      <div className="metric">
                        <span>Efficiency:</span>
                        <span>{formatPercentage(comparisonData.job1.metrics.routingEfficiency)}</span>
                      </div>
                    </div>
                  </div>

                  <div className="vs-divider">VS</div>

                  <div className="comparison-card">
                    <h4>{comparisonData.job2.algorithm}</h4>
                    <div className="job-metrics">
                      <div className="metric">
                        <span>Length:</span>
                        <span>{formatNumber(comparisonData.job2.metrics.totalLength, 2)} mm</span>
                      </div>
                      <div className="metric">
                        <span>Vias:</span>
                        <span>{comparisonData.job2.metrics.viaCount}</span>
                      </div>
                      <div className="metric">
                        <span>Efficiency:</span>
                        <span>{formatPercentage(comparisonData.job2.metrics.routingEfficiency)}</span>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="improvements">
                  <h4>Performance Comparison</h4>
                  {Object.entries(comparisonData.improvements).map(([key, improvement]) => (
                    <div key={key} className="improvement-item">
                      <span className="improvement-metric">
                        {key.charAt(0).toUpperCase() + key.slice(1).replace(/([A-Z])/g, ' $1')}:
                      </span>
                      <span className={`improvement-value ${improvement.better === 'job1' ? 'better' : 'worse'}`}>
                        {improvement.percentage > 0 ? '+' : ''}{formatNumber(improvement.percentage, 1)}%
                        {getTrendIcon(improvement.percentage, 0, improvement.better === 'job1')}
                      </span>
                    </div>
                  ))}
                </div>

                <div className="recommendation">
                  <h4>Recommendation</h4>
                  <p>{comparisonData.recommendation}</p>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default RoutingResults;