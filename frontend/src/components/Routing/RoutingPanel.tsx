import React, { useState, useEffect, useCallback } from 'react';
import { 
  Play, Pause, Square, Settings, Layers, Target, Zap, AlertTriangle, 
  Save, Upload, Download, RefreshCw, Clock, BarChart3, Sliders,
  ChevronDown, ChevronRight, X, Plus, Minus, Info, CheckCircle2
} from 'lucide-react';
import './RoutingPanel.css';

// Types
interface OptimizationSettings {
  algorithm: 'astar' | 'dijkstra' | 'genetic' | 'hybrid';
  maxIterations: number;
  populationSize: number;
  mutationRate: number;
  crossoverRate: number;
  viaPenalty: number;
  lengthWeight: number;
  congestionWeight: number;
  enableMultiThreading: boolean;
  maxThreads: number;
  convergenceThreshold: number;
  eliteRatio: number;
}

interface RoutingConstraints {
  maxViaCount?: number;
  preferredLayers: number[];
  avoidAreas: AvoidArea[];
  maxLength?: number;
  minBendRadius: number;
  maxStubLength: number;
  minClearance: number;
  differentialPair?: string;
  impedanceTarget?: number;
}

interface AvoidArea {
  x: number;
  y: number;
  width: number;
  height: number;
  layers: number[];
  reason: string;
}

interface RoutingJob {
  jobId: string;
  status: 'pending' | 'in_progress' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  netlistId: string;
  createdAt: string;
  estimatedTime?: number;
  queuePosition?: number;
}

interface RoutingPanelProps {
  netlistId?: string;
  availableLayers: number;
  onStartRouting: (settings: OptimizationSettings, constraints: RoutingConstraints) => Promise<string>;
  onCancelRouting: (jobId: string) => Promise<boolean>;
  onExportResults: (jobId: string, format: string) => Promise<void>;
  activeJobs: RoutingJob[];
  isLoading?: boolean;
}

const RoutingPanel: React.FC<RoutingPanelProps> = ({
  netlistId,
  availableLayers,
  onStartRouting,
  onCancelRouting,
  onExportResults,
  activeJobs,
  isLoading = false
}) => {
  // State
  const [settings, setSettings] = useState<OptimizationSettings>({
    algorithm: 'hybrid',
    maxIterations: 1000,
    populationSize: 50,
    mutationRate: 0.1,
    crossoverRate: 0.8,
    viaPenalty: 10.0,
    lengthWeight: 1.0,
    congestionWeight: 2.0,
    enableMultiThreading: true,
    maxThreads: 4,
    convergenceThreshold: 0.001,
    eliteRatio: 0.1
  });

  const [constraints, setConstraints] = useState<RoutingConstraints>({
    preferredLayers: [0, 1],
    avoidAreas: [],
    minBendRadius: 0.1,
    maxStubLength: 0.1,
    minClearance: 0.1
  });

  const [expandedSections, setExpandedSections] = useState({
    algorithm: true,
    optimization: false,
    constraints: false,
    jobs: true
  });

  const [presets, setPresets] = useState<string[]>(['Default', 'High Density', 'Low Noise', 'Fast Route']);
  const [selectedPreset, setSelectedPreset] = useState<string>('Default');
  const [isStarting, setIsStarting] = useState(false);
  const [validationErrors, setValidationErrors] = useState<string[]>([]);

  // Algorithm information
  const algorithmInfo = {
    astar: {
      name: 'A* Pathfinding',
      description: 'Fast pathfinding with heuristic guidance. Good for simple layouts.',
      complexity: 'Low',
      speed: 'Fast',
      quality: 'Good'
    },
    dijkstra: {
      name: 'Dijkstra\'s Algorithm',
      description: 'Guaranteed shortest path. Slower but more reliable.',
      complexity: 'Medium',
      speed: 'Medium',
      quality: 'Very Good'
    },
    genetic: {
      name: 'Genetic Algorithm',
      description: 'Multi-objective optimization. Best quality for complex designs.',
      complexity: 'High',
      speed: 'Slow',
      quality: 'Excellent'
    },
    hybrid: {
      name: 'Hybrid Approach',
      description: 'Combines A* with genetic optimization. Best overall performance.',
      complexity: 'Medium',
      speed: 'Medium',
      quality: 'Excellent'
    }
  };

  // Toggle section expansion
  const toggleSection = (section: keyof typeof expandedSections) => {
    setExpandedSections(prev => ({
      ...prev,
      [section]: !prev[section]
    }));
  };

  // Update settings
  const updateSettings = useCallback((key: keyof OptimizationSettings, value: any) => {
    setSettings(prev => ({
      ...prev,
      [key]: value
    }));
  }, []);

  // Update constraints
  const updateConstraints = useCallback((key: keyof RoutingConstraints, value: any) => {
    setConstraints(prev => ({
      ...prev,
      [key]: value
    }));
  }, []);

  // Add avoid area
  const addAvoidArea = () => {
    const newArea: AvoidArea = {
      x: 10,
      y: 10,
      width: 20,
      height: 20,
      layers: [0],
      reason: 'obstacle'
    };
    
    updateConstraints('avoidAreas', [...constraints.avoidAreas, newArea]);
  };

  // Remove avoid area
  const removeAvoidArea = (index: number) => {
    const newAreas = constraints.avoidAreas.filter((_, i) => i !== index);
    updateConstraints('avoidAreas', newAreas);
  };

  // Update avoid area
  const updateAvoidArea = (index: number, field: keyof AvoidArea, value: any) => {
    const newAreas = [...constraints.avoidAreas];
    newAreas[index] = { ...newAreas[index], [field]: value };
    updateConstraints('avoidAreas', newAreas);
  };

  // Validate settings
  const validateSettings = (): string[] => {
    const errors: string[] = [];

    if (!netlistId) {
      errors.push('No netlist selected');
    }

    if (settings.maxIterations < 1 || settings.maxIterations > 10000) {
      errors.push('Max iterations must be between 1 and 10000');
    }

    if (settings.populationSize < 10 || settings.populationSize > 200) {
      errors.push('Population size must be between 10 and 200');
    }

    if (settings.mutationRate < 0 || settings.mutationRate > 1) {
      errors.push('Mutation rate must be between 0 and 1');
    }

    if (settings.crossoverRate < 0 || settings.crossoverRate > 1) {
      errors.push('Crossover rate must be between 0 and 1');
    }

    if (constraints.minClearance <= 0) {
      errors.push('Minimum clearance must be positive');
    }

    if (constraints.preferredLayers.length === 0) {
      errors.push('At least one preferred layer must be selected');
    }

    return errors;
  };

  // Load preset
  const loadPreset = (presetName: string) => {
    switch (presetName) {
      case 'High Density':
        setSettings(prev => ({
          ...prev,
          algorithm: 'genetic',
          viaPenalty: 15.0,
          congestionWeight: 3.0,
          maxIterations: 1500
        }));
        setConstraints(prev => ({
          ...prev,
          minClearance: 0.05,
          maxViaCount: 3
        }));
        break;
        
      case 'Low Noise':
        setSettings(prev => ({
          ...prev,
          algorithm: 'hybrid',
          viaPenalty: 20.0,
          lengthWeight: 0.5
        }));
        setConstraints(prev => ({
          ...prev,
          preferredLayers: [0, 2],
          minBendRadius: 0.2
        }));
        break;
        
      case 'Fast Route':
        setSettings(prev => ({
          ...prev,
          algorithm: 'astar',
          maxIterations: 500,
          enableMultiThreading: true,
          maxThreads: 8
        }));
        break;
        
      default: // Default
        setSettings({
          algorithm: 'hybrid',
          maxIterations: 1000,
          populationSize: 50,
          mutationRate: 0.1,
          crossoverRate: 0.8,
          viaPenalty: 10.0,
          lengthWeight: 1.0,
          congestionWeight: 2.0,
          enableMultiThreading: true,
          maxThreads: 4,
          convergenceThreshold: 0.001,
          eliteRatio: 0.1
        });
        setConstraints({
          preferredLayers: [0, 1],
          avoidAreas: [],
          minBendRadius: 0.1,
          maxStubLength: 0.1,
          minClearance: 0.1
        });
    }
    
    setSelectedPreset(presetName);
  };

  // Start routing
  const handleStartRouting = async () => {
    const errors = validateSettings();
    setValidationErrors(errors);
    
    if (errors.length > 0) {
      return;
    }

    setIsStarting(true);
    try {
      await onStartRouting(settings, constraints);
    } catch (error) {
      console.error('Failed to start routing:', error);
    } finally {
      setIsStarting(false);
    }
  };

  // Cancel routing job
  const handleCancelJob = async (jobId: string) => {
    try {
      await onCancelRouting(jobId);
    } catch (error) {
      console.error('Failed to cancel job:', error);
    }
  };

  // Export results
  const handleExportResults = async (jobId: string, format: string) => {
    try {
      await onExportResults(jobId, format);
    } catch (error) {
      console.error('Failed to export results:', error);
    }
  };

  // Format time duration
  const formatDuration = (seconds: number): string => {
    if (seconds < 60) return `${Math.round(seconds)}s`;
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
    return `${Math.floor(seconds / 3600)}h ${Math.floor((seconds % 3600) / 60)}m`;
  };

  // Get job status icon
  const getJobStatusIcon = (status: string) => {
    switch (status) {
      case 'pending':
        return <Clock className="w-4 h-4 text-yellow-500" />;
      case 'in_progress':
        return <RefreshCw className="w-4 h-4 text-blue-500 animate-spin" />;
      case 'completed':
        return <CheckCircle2 className="w-4 h-4 text-green-500" />;
      case 'failed':
        return <X className="w-4 h-4 text-red-500" />;
      case 'cancelled':
        return <Square className="w-4 h-4 text-gray-500" />;
      default:
        return <Clock className="w-4 h-4 text-gray-400" />;
    }
  };

  return (
    <div className="routing-panel">
      {/* Header */}
      <div className="routing-panel-header">
        <div className="header-title">
          <Target className="w-5 h-5" />
          <h3>PCB Routing</h3>
        </div>
        
        {netlistId && (
          <div className="netlist-info">
            <span className="netlist-id">Netlist: {netlistId.slice(-8)}</span>
            <span className="layer-count">{availableLayers} layers</span>
          </div>
        )}
      </div>

      {/* Validation Errors */}
      {validationErrors.length > 0 && (
        <div className="validation-errors">
          <AlertTriangle className="w-4 h-4" />
          <div className="error-list">
            {validationErrors.map((error, index) => (
              <div key={index} className="error-item">{error}</div>
            ))}
          </div>
        </div>
      )}

      {/* Preset Selection */}
      <div className="preset-section">
        <label>Routing Preset:</label>
        <select 
          value={selectedPreset}
          onChange={(e) => loadPreset(e.target.value)}
          className="preset-select"
        >
          {presets.map(preset => (
            <option key={preset} value={preset}>{preset}</option>
          ))}
        </select>
      </div>

      {/* Algorithm Selection */}
      <div className="section">
        <div className="section-header" onClick={() => toggleSection('algorithm')}>
          {expandedSections.algorithm ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          <Zap className="w-4 h-4" />
          <span>Algorithm Selection</span>
        </div>
        
        {expandedSections.algorithm && (
          <div className="section-content">
            <div className="algorithm-grid">
              {Object.entries(algorithmInfo).map(([key, info]) => (
                <div 
                  key={key}
                  className={`algorithm-card ${settings.algorithm === key ? 'selected' : ''}`}
                  onClick={() => updateSettings('algorithm', key)}
                >
                  <div className="algorithm-header">
                    <input
                      type="radio"
                      checked={settings.algorithm === key}
                      onChange={() => updateSettings('algorithm', key)}
                    />
                    <strong>{info.name}</strong>
                  </div>
                  <p className="algorithm-description">{info.description}</p>
                  <div className="algorithm-stats">
                    <span className="stat">Speed: {info.speed}</span>
                    <span className="stat">Quality: {info.quality}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Optimization Settings */}
      <div className="section">
        <div className="section-header" onClick={() => toggleSection('optimization')}>
          {expandedSections.optimization ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          <Settings className="w-4 h-4" />
          <span>Optimization Settings</span>
        </div>
        
        {expandedSections.optimization && (
          <div className="section-content">
            <div className="settings-grid">
              <div className="setting-item">
                <label>Max Iterations:</label>
                <input
                  type="number"
                  min="1"
                  max="10000"
                  value={settings.maxIterations}
                  onChange={(e) => updateSettings('maxIterations', parseInt(e.target.value))}
                />
              </div>

              {(settings.algorithm === 'genetic' || settings.algorithm === 'hybrid') && (
                <>
                  <div className="setting-item">
                    <label>Population Size:</label>
                    <input
                      type="number"
                      min="10"
                      max="200"
                      value={settings.populationSize}
                      onChange={(e) => updateSettings('populationSize', parseInt(e.target.value))}
                    />
                  </div>

                  <div className="setting-item">
                    <label>Mutation Rate:</label>
                    <input
                      type="number"
                      min="0"
                      max="1"
                      step="0.01"
                      value={settings.mutationRate}
                      onChange={(e) => updateSettings('mutationRate', parseFloat(e.target.value))}
                    />
                  </div>

                  <div className="setting-item">
                    <label>Crossover Rate:</label>
                    <input
                      type="number"
                      min="0"
                      max="1"
                      step="0.01"
                      value={settings.crossoverRate}
                      onChange={(e) => updateSettings('crossoverRate', parseFloat(e.target.value))}
                    />
                  </div>

                  <div className="setting-item">
                    <label>Elite Ratio:</label>
                    <input
                      type="number"
                      min="0"
                      max="0.5"
                      step="0.01"
                      value={settings.eliteRatio}
                      onChange={(e) => updateSettings('eliteRatio', parseFloat(e.target.value))}
                    />
                  </div>
                </>
              )}

              <div className="setting-item">
                <label>Via Penalty:</label>
                <input
                  type="number"
                  min="0"
                  step="0.1"
                  value={settings.viaPenalty}
                  onChange={(e) => updateSettings('viaPenalty', parseFloat(e.target.value))}
                />
              </div>

              <div className="setting-item">
                <label>Length Weight:</label>
                <input
                  type="number"
                  min="0"
                  step="0.1"
                  value={settings.lengthWeight}
                  onChange={(e) => updateSettings('lengthWeight', parseFloat(e.target.value))}
                />
              </div>

              <div className="setting-item">
                <label>Congestion Weight:</label>
                <input
                  type="number"
                  min="0"
                  step="0.1"
                  value={settings.congestionWeight}
                  onChange={(e) => updateSettings('congestionWeight', parseFloat(e.target.value))}
                />
              </div>

              <div className="setting-item checkbox-item">
                <label>
                  <input
                    type="checkbox"
                    checked={settings.enableMultiThreading}
                    onChange={(e) => updateSettings('enableMultiThreading', e.target.checked)}
                  />
                  Enable Multi-threading
                </label>
              </div>

              {settings.enableMultiThreading && (
                <div className="setting-item">
                  <label>Max Threads:</label>
                  <input
                    type="number"
                    min="1"
                    max="16"
                    value={settings.maxThreads}
                    onChange={(e) => updateSettings('maxThreads', parseInt(e.target.value))}
                  />
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Routing Constraints */}
      <div className="section">
        <div className="section-header" onClick={() => toggleSection('constraints')}>
          {expandedSections.constraints ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          <Sliders className="w-4 h-4" />
          <span>Routing Constraints</span>
        </div>
        
        {expandedSections.constraints && (
          <div className="section-content">
            <div className="constraints-grid">
              <div className="constraint-item">
                <label>Max Via Count:</label>
                <input
                  type="number"
                  min="0"
                  value={constraints.maxViaCount || ''}
                  placeholder="No limit"
                  onChange={(e) => updateConstraints('maxViaCount', e.target.value ? parseInt(e.target.value) : undefined)}
                />
              </div>

              <div className="constraint-item">
                <label>Min Clearance (mm):</label>
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  value={constraints.minClearance}
                  onChange={(e) => updateConstraints('minClearance', parseFloat(e.target.value))}
                />
              </div>

              <div className="constraint-item">
                <label>Min Bend Radius (mm):</label>
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  value={constraints.minBendRadius}
                  onChange={(e) => updateConstraints('minBendRadius', parseFloat(e.target.value))}
                />
              </div>

              <div className="constraint-item">
                <label>Max Stub Length (mm):</label>
                <input
                  type="number"
                  min="0"
                  step="0.01"
                  value={constraints.maxStubLength}
                  onChange={(e) => updateConstraints('maxStubLength', parseFloat(e.target.value))}
                />
              </div>

              <div className="constraint-item">
                <label>Target Impedance (Ω):</label>
                <input
                  type="number"
                  min="0"
                  value={constraints.impedanceTarget || ''}
                  placeholder="No target"
                  onChange={(e) => updateConstraints('impedanceTarget', e.target.value ? parseFloat(e.target.value) : undefined)}
                />
              </div>
            </div>

            {/* Preferred Layers */}
            <div className="preferred-layers">
              <label>Preferred Layers:</label>
              <div className="layer-checkboxes">
                {Array.from({ length: availableLayers }, (_, i) => (
                  <label key={i} className="layer-checkbox">
                    <input
                      type="checkbox"
                      checked={constraints.preferredLayers.includes(i)}
                      onChange={(e) => {
                        const newLayers = e.target.checked
                          ? [...constraints.preferredLayers, i]
                          : constraints.preferredLayers.filter(l => l !== i);
                        updateConstraints('preferredLayers', newLayers);
                      }}
                    />
                    Layer {i}
                  </label>
                ))}
              </div>
            </div>

            {/* Avoid Areas */}
            <div className="avoid-areas">
              <div className="avoid-areas-header">
                <label>Avoid Areas:</label>
                <button className="add-area-btn" onClick={addAvoidArea}>
                  <Plus className="w-4 h-4" />
                  Add Area
                </button>
              </div>
              
              {constraints.avoidAreas.map((area, index) => (
                <div key={index} className="avoid-area-item">
                  <div className="area-controls">
                    <div className="area-coords">
                      <input
                        type="number"
                        placeholder="X"
                        value={area.x}
                        onChange={(e) => updateAvoidArea(index, 'x', parseFloat(e.target.value))}
                      />
                      <input
                        type="number"
                        placeholder="Y"
                        value={area.y}
                        onChange={(e) => updateAvoidArea(index, 'y', parseFloat(e.target.value))}
                      />
                      <input
                        type="number"
                        placeholder="Width"
                        value={area.width}
                        onChange={(e) => updateAvoidArea(index, 'width', parseFloat(e.target.value))}
                      />
                      <input
                        type="number"
                        placeholder="Height"
                        value={area.height}
                        onChange={(e) => updateAvoidArea(index, 'height', parseFloat(e.target.value))}
                      />
                    </div>
                    <input
                      type="text"
                      placeholder="Reason"
                      value={area.reason}
                      onChange={(e) => updateAvoidArea(index, 'reason', e.target.value)}
                    />
                    <button 
                      className="remove-area-btn"
                      onClick={() => removeAvoidArea(index)}
                    >
                      <Minus className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Active Jobs */}
      <div className="section">
        <div className="section-header" onClick={() => toggleSection('jobs')}>
          {expandedSections.jobs ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          <BarChart3 className="w-4 h-4" />
          <span>Active Jobs ({activeJobs.length})</span>
        </div>
        
        {expandedSections.jobs && (
          <div className="section-content">
            {activeJobs.length === 0 ? (
              <div className="no-jobs">
                <Info className="w-4 h-4" />
                <span>No active routing jobs</span>
              </div>
            ) : (
              <div className="jobs-list">
                {activeJobs.map(job => (
                  <div key={job.jobId} className="job-item">
                    <div className="job-header">
                      <div className="job-status">
                        {getJobStatusIcon(job.status)}
                        <span className="job-id">{job.jobId.slice(-8)}</span>
                        <span className={`status-badge ${job.status}`}>
                          {job.status.toUpperCase()}
                        </span>
                      </div>
                      
                      {job.status === 'in_progress' && (
                        <button 
                          className="cancel-job-btn"
                          onClick={() => handleCancelJob(job.jobId)}
                          title="Cancel Job"
                        >
                          <Square className="w-4 h-4" />
                        </button>
                      )}
                    </div>
                    
                    <div className="job-progress">
                      <div className="progress-bar">
                        <div 
                          className="progress-fill"
                          style={{ width: `${job.progress * 100}%` }}
                        />
                      </div>
                      <span className="progress-text">
                        {Math.round(job.progress * 100)}%
                      </span>
                    </div>
                    
                    <div className="job-details">
                      <span className="job-time">
                        Started: {new Date(job.createdAt).toLocaleTimeString()}
                      </span>
                      {job.queuePosition && job.queuePosition > 0 && (
                        <span className="queue-position">
                          Queue: #{job.queuePosition}
                        </span>
                      )}
                      {job.estimatedTime && (
                        <span className="estimated-time">
                          ETA: {formatDuration(job.estimatedTime)}
                        </span>
                      )}
                    </div>
                    
                    {job.status === 'completed' && (
                      <div className="job-actions">
                        <button 
                          className="export-btn"
                          onClick={() => handleExportResults(job.jobId, 'json')}
                        >
                          <Download className="w-4 h-4" />
                          Export JSON
                        </button>
                        <button 
                          className="export-btn"
                          onClick={() => handleExportResults(job.jobId, 'kicad')}
                        >
                          <Download className="w-4 h-4" />
                          Export KiCad
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Action Buttons */}
      <div className="action-buttons">
        <button 
          className="start-routing-btn"
          onClick={handleStartRouting}
          disabled={!netlistId || isStarting || isLoading || validationErrors.length > 0}
        >
          {isStarting ? (
            <>
              <RefreshCw className="w-4 h-4 animate-spin" />
              Starting...
            </>
          ) : (
            <>
              <Play className="w-4 h-4" />
              Start Routing
            </>
          )}
        </button>
        
        <button className="save-preset-btn">
          <Save className="w-4 h-4" />
          Save Preset
        </button>
        
        <button className="load-preset-btn">
          <Upload className="w-4 h-4" />
          Load Preset
        </button>
      </div>
    </div>
  );
};

export default RoutingPanel;