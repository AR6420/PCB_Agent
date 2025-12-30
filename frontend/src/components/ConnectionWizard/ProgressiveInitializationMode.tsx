/**
 * Progressive Initialization Mode Component
 * 
 * Implements the comprehensive fallback system UI flow,
 * providing multiple recovery options when standard initialization fails.
 */

import React, { useState, useEffect } from 'react';
import { 
  AlertCircle, 
  CheckCircle, 
  RefreshCw, 
  Settings, 
  WrenchIcon,
  Shield,
  Zap,
  Clock
} from 'lucide-react';
import { ActionableErrorDisplay } from '../common/ActionableErrorDisplay';
import { errorHandlingService, ActionableError } from '../../services/ErrorHandlingService';
import { API_BASE_URL } from '../../config/api';

interface ProgressiveInitializationProps {
  bomData: any[];
  mode: 'ai_assisted' | 'manual' | 'skip';
  projectName?: string;
  onSuccess: (result: any) => void;
  onSkip: () => void;
  className?: string;
}

interface InitializationAttempt {
  level: 'full' | 'standard' | 'manual' | 'minimal' | 'emergency';
  status: 'success' | 'partial_success' | 'degraded' | 'fallback' | 'emergency' | 'failed';
  session_id?: string;
  mode_used: string;
  success: boolean;
  error_message?: string;
  components_processed: number;
  features_available: string[];
  features_unavailable: string[];
  duration_ms: number;
}

interface ProgressiveInitResult {
  success: boolean;
  session_id?: string;
  final_level: string;
  final_status: string;
  mode_used: string;
  attempts: InitializationAttempt[];
  components_count: number;
  features_available: string[];
  features_unavailable: string[];
  quality_score: number;
  diagnostic_info: Record<string, any>;
  fallback_options: Array<{
    title: string;
    description: string;
    action: string;
    available: boolean;
  }>;
  user_message: string;
  recovery_suggestions: string[];
}

export const ProgressiveInitializationMode: React.FC<ProgressiveInitializationProps> = ({
  bomData,
  mode,
  projectName,
  onSuccess,
  onSkip,
  className = ''
}) => {
  const [isInitializing, setIsInitializing] = useState(false);
  const [currentAttempt, setCurrentAttempt] = useState<InitializationAttempt | null>(null);
  const [result, setResult] = useState<ProgressiveInitResult | null>(null);
  const [error, setError] = useState<ActionableError | null>(null);
  const [showDiagnostics, setShowDiagnostics] = useState(false);

  useEffect(() => {
    // Auto-start initialization
    startProgressiveInitialization();
  }, [bomData, mode, projectName]);

  const startProgressiveInitialization = async () => {
    setIsInitializing(true);
    setError(null);
    setResult(null);

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/wizard/init-progressive`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          bom_data: bomData,
          mode,
          project_name: projectName,
          allow_degraded: true,
          timeout_seconds: 30,
        }),
      });

      const data = await response.json();

      if (response.ok && data.success) {
        setResult(data);
        onSuccess(data);
      } else {
        // Transform error using our actionable error service
        const actionableError = await errorHandlingService.transformError(
          data.error || 'Initialization failed',
          {
            component_count: bomData.length,
            mode: mode,
            project_name: projectName,
          }
        );
        setError(actionableError);
      }
    } catch (err: any) {
      const actionableError = await errorHandlingService.transformError(err, {
        component_count: bomData.length,
        mode: mode,
        operation: 'progressive_initialization',
      });
      setError(actionableError);
    } finally {
      setIsInitializing(false);
    }
  };

  const handleDataRepair = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/wizard/repair-data`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          components: bomData,
          target_quality: 0.8,
          allow_major_repairs: true,
        }),
      });

      if (response.ok) {
        const repairedData = await response.json();
        // Retry initialization with repaired data
        await startProgressiveInitialization();
      }
    } catch (err: any) {
      console.error('Data repair failed:', err);
    }
  };

  const handlePartialInitialization = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/wizard/init-partial`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          components: bomData,
          mode: 'manual',
          skip_validation: true,
          repair_data: true,
        }),
      });

      if (response.ok) {
        const data = await response.json();
        onSuccess(data);
      }
    } catch (err: any) {
      console.error('Partial initialization failed:', err);
    }
  };

  const handleRecoveryAction = async (action: string) => {
    switch (action) {
      case 'repair_data':
        await handleDataRepair();
        break;
      case 'partial_init':
        await handlePartialInitialization();
        break;
      case 'manual_mode':
        await startProgressiveInitialization();
        break;
      case 'skip_validation':
        await handlePartialInitialization();
        break;
      case 'refresh':
        window.location.reload();
        break;
      case 'skip_wizard':
        onSkip();
        break;
      case 'emergency_mode':
        // Force emergency initialization
        setResult({
          success: true,
          session_id: `emergency_${Date.now()}`,
          final_level: 'emergency',
          final_status: 'emergency',
          mode_used: 'manual',
          attempts: [],
          components_count: bomData.length,
          features_available: ['emergency_mode'],
          features_unavailable: ['ai_assistance', 'validation'],
          quality_score: 0.1,
          diagnostic_info: {},
          fallback_options: [],
          user_message: 'Emergency mode activated - basic functionality available',
          recovery_suggestions: ['Use manual connection entry', 'Skip to schematic generation'],
        });
        onSuccess({
          session_id: `emergency_${Date.now()}`,
          mode: 'emergency',
          components: bomData,
        });
        break;
      default:
        console.warn(`Unknown recovery action: ${action}`);
    }
  };

  const getLevelIcon = (level: string) => {
    switch (level) {
      case 'full':
        return <Zap className="w-4 h-4 text-green-500" />;
      case 'standard':
        return <Settings className="w-4 h-4 text-blue-500" />;
      case 'manual':
        return <WrenchIcon className="w-4 h-4 text-yellow-500" />;
      case 'minimal':
        return <Shield className="w-4 h-4 text-orange-500" />;
      case 'emergency':
        return <AlertCircle className="w-4 h-4 text-red-500" />;
      default:
        return <Settings className="w-4 h-4 text-gray-500" />;
    }
  };

  const getStatusIcon = (success: boolean) => {
    return success ? (
      <CheckCircle className="w-4 h-4 text-green-500" />
    ) : (
      <AlertCircle className="w-4 h-4 text-red-500" />
    );
  };

  if (isInitializing) {
    return (
      <div className={`flex flex-col items-center justify-center p-8 bg-white rounded-lg border ${className}`}>
        <RefreshCw className="w-8 h-8 text-blue-500 animate-spin mb-4" />
        <h3 className="text-lg font-semibold text-gray-900 mb-2">
          🚀 Initializing Connection Wizard
        </h3>
        <p className="text-gray-600 text-center mb-4">
          Trying multiple strategies to ensure the wizard works with your data...
        </p>
        {currentAttempt && (
          <div className="flex items-center gap-2 text-sm text-gray-500">
            {getLevelIcon(currentAttempt.level)}
            <span>Attempting {currentAttempt.level} initialization...</span>
          </div>
        )}
      </div>
    );
  }

  if (error) {
    return (
      <div className={className}>
        <ActionableErrorDisplay
          error={error}
          onClose={() => setError(null)}
          onRecoveryAction={handleRecoveryAction}
          showTechnicalDetails={showDiagnostics}
        />
      </div>
    );
  }

  if (result) {
    return (
      <div className={`bg-white rounded-lg border p-6 ${className}`}>
        <div className="flex items-start justify-between mb-4">
          <div className="flex items-center gap-3">
            {result.success ? (
              <CheckCircle className="w-6 h-6 text-green-500" />
            ) : (
              <AlertCircle className="w-6 h-6 text-yellow-500" />
            )}
            <div>
              <h3 className="text-lg font-semibold text-gray-900">
                {result.success ? 'Initialization Successful!' : 'Initialization with Fallback'}
              </h3>
              <p className="text-gray-600">{result.user_message}</p>
            </div>
          </div>
        </div>

        {/* Initialization Summary */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
          <div className="bg-blue-50 rounded-lg p-4">
            <div className="text-2xl font-bold text-blue-600">{result.components_count}</div>
            <div className="text-sm text-blue-800">Components Processed</div>
          </div>
          <div className="bg-green-50 rounded-lg p-4">
            <div className="text-2xl font-bold text-green-600">{(result.quality_score * 100).toFixed(0)}%</div>
            <div className="text-sm text-green-800">Data Quality Score</div>
          </div>
          <div className="bg-purple-50 rounded-lg p-4">
            <div className="text-2xl font-bold text-purple-600">{result.features_available.length}</div>
            <div className="text-sm text-purple-800">Features Available</div>
          </div>
        </div>

        {/* Features Status */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
          <div>
            <h4 className="font-medium text-gray-900 mb-2">✅ Available Features</h4>
            <ul className="space-y-1 text-sm text-gray-700">
              {result.features_available.map((feature, index) => (
                <li key={index} className="flex items-center gap-2">
                  <CheckCircle className="w-3 h-3 text-green-500" />
                  {feature.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}
                </li>
              ))}
            </ul>
          </div>
          
          {result.features_unavailable.length > 0 && (
            <div>
              <h4 className="font-medium text-gray-900 mb-2">❌ Unavailable Features</h4>
              <ul className="space-y-1 text-sm text-gray-600">
                {result.features_unavailable.map((feature, index) => (
                  <li key={index} className="flex items-center gap-2">
                    <AlertCircle className="w-3 h-3 text-gray-400" />
                    {feature.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase())}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* Recovery Suggestions */}
        {result.recovery_suggestions.length > 0 && (
          <div className="mb-6">
            <h4 className="font-medium text-gray-900 mb-2">💡 Suggestions</h4>
            <ul className="space-y-1 text-sm text-gray-700">
              {result.recovery_suggestions.map((suggestion, index) => (
                <li key={index} className="flex items-start gap-2">
                  <span className="text-yellow-500">•</span>
                  {suggestion}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Diagnostic Information */}
        <div className="border-t pt-4">
          <button
            onClick={() => setShowDiagnostics(!showDiagnostics)}
            className="flex items-center gap-2 text-sm text-gray-600 hover:text-gray-800 transition-colors"
          >
            <Clock className="w-4 h-4" />
            {showDiagnostics ? 'Hide' : 'Show'} Diagnostic Information
          </button>

          {showDiagnostics && (
            <div className="mt-4 bg-gray-50 rounded-lg p-4">
              <div className="grid grid-cols-2 gap-4 mb-4">
                <div>
                  <div className="text-sm font-medium text-gray-700">Initialization Level</div>
                  <div className="flex items-center gap-2">
                    {getLevelIcon(result.final_level)}
                    <span className="capitalize">{result.final_level}</span>
                  </div>
                </div>
                <div>
                  <div className="text-sm font-medium text-gray-700">Mode Used</div>
                  <div className="capitalize">{result.mode_used}</div>
                </div>
              </div>

              {result.attempts.length > 0 && (
                <div>
                  <div className="text-sm font-medium text-gray-700 mb-2">Initialization Attempts</div>
                  <div className="space-y-2">
                    {result.attempts.map((attempt, index) => (
                      <div key={index} className="flex items-center justify-between bg-white rounded p-2 border">
                        <div className="flex items-center gap-2">
                          {getLevelIcon(attempt.level)}
                          <span className="text-sm capitalize">{attempt.level}</span>
                          {getStatusIcon(attempt.success)}
                        </div>
                        <div className="text-xs text-gray-500">
                          {attempt.duration_ms.toFixed(0)}ms
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    );
  }

  // Initial state - should not normally be reached due to auto-start
  return (
    <div className={`bg-white rounded-lg border p-6 ${className}`}>
      <div className="text-center">
        <RefreshCw className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <h3 className="text-lg font-semibold text-gray-900 mb-2">
          Ready to Initialize
        </h3>
        <p className="text-gray-600 mb-4">
          Progressive initialization will try multiple strategies to ensure the Connection Wizard works with your data.
        </p>
        <button
          onClick={startProgressiveInitialization}
          className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded transition-colors"
        >
          Start Initialization
        </button>
      </div>
    </div>
  );
};

export default ProgressiveInitializationMode;