/**
 * Actionable Error Display Component
 * 
 * Displays user-friendly error messages with specific recovery actions,
 * examples, and guidance based on our comprehensive fallback system.
 */

import React, { useState } from 'react';
import { 
  AlertCircle, 
  AlertTriangle, 
  Info, 
  HelpCircle, 
  CheckCircle, 
  X, 
  RefreshCw,
  Settings,
  Edit,
  WrenchIcon,
  ExternalLink
} from 'lucide-react';
import { ActionableError, RecoveryOption } from '../../services/ErrorHandlingService';

interface ActionableErrorDisplayProps {
  error: ActionableError;
  onClose: () => void;
  onRecoveryAction?: (action: string) => void;
  className?: string;
  showTechnicalDetails?: boolean;
}

export const ActionableErrorDisplay: React.FC<ActionableErrorDisplayProps> = ({
  error,
  onClose,
  onRecoveryAction,
  className = '',
  showTechnicalDetails = false,
}) => {
  const [showDetails, setShowDetails] = useState(showTechnicalDetails);
  const [executingAction, setExecutingAction] = useState<string | null>(null);

  const getSeverityIcon = (severity: string) => {
    switch (severity) {
      case 'critical':
        return <AlertCircle className="w-5 h-5 text-red-500" />;
      case 'high':
        return <AlertCircle className="w-5 h-5 text-red-500" />;
      case 'medium':
        return <AlertTriangle className="w-5 h-5 text-yellow-500" />;
      case 'low':
        return <Info className="w-5 h-5 text-blue-500" />;
      default:
        return <AlertCircle className="w-5 h-5 text-gray-500" />;
    }
  };

  const getSeverityColorClass = (severity: string) => {
    switch (severity) {
      case 'critical':
        return 'border-red-300 bg-red-50';
      case 'high':
        return 'border-red-200 bg-red-50';
      case 'medium':
        return 'border-yellow-200 bg-yellow-50';
      case 'low':
        return 'border-blue-200 bg-blue-50';
      default:
        return 'border-gray-200 bg-gray-50';
    }
  };

  const getActionIcon = (action: string) => {
    switch (action) {
      case 'repair_data':
        return <WrenchIcon className="w-4 h-4" />;
      case 'manual_mode':
      case 'partial_init':
      case 'progressive_init':
        return <Settings className="w-4 h-4" />;
      case 'edit_data':
        return <Edit className="w-4 h-4" />;
      case 'refresh':
      case 'retry':
        return <RefreshCw className="w-4 h-4" />;
      default:
        return <CheckCircle className="w-4 h-4" />;
    }
  };

  const getPriorityClass = (priority: string) => {
    switch (priority) {
      case 'high':
        return 'bg-blue-600 hover:bg-blue-700 text-white';
      case 'medium':
        return 'bg-blue-100 hover:bg-blue-200 text-blue-800';
      case 'low':
        return 'bg-gray-100 hover:bg-gray-200 text-gray-700';
      default:
        return 'bg-gray-100 hover:bg-gray-200 text-gray-700';
    }
  };

  const handleRecoveryAction = async (action: string) => {
    if (!onRecoveryAction) return;

    setExecutingAction(action);
    try {
      await onRecoveryAction(action);
    } finally {
      setExecutingAction(null);
    }
  };

  const availableRecoveryOptions = error.recovery_options.filter(option => option.available);
  const highPriorityActions = availableRecoveryOptions.filter(option => option.priority === 'high');
  const otherActions = availableRecoveryOptions.filter(option => option.priority !== 'high');

  return (
    <div className={`rounded-lg border p-4 ${getSeverityColorClass(error.severity)} ${className}`}>
      <div className="flex items-start">
        {getSeverityIcon(error.severity)}
        <div className="ml-3 flex-1">
          <div className="flex items-start justify-between">
            <div className="flex-1">
              <h3 className="text-sm font-semibold text-gray-900 mb-1">
                {error.title}
              </h3>
              <p className="text-sm text-gray-700 mb-3">
                {error.message}
              </p>
            </div>
            <button
              onClick={onClose}
              className="ml-3 flex-shrink-0 text-gray-400 hover:text-gray-600 transition-colors"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Progress Information */}
          {error.progress_info && (
            <div className="mb-3 p-2 bg-white rounded border border-gray-200">
              <div className="text-sm text-gray-600">
                <strong>Progress:</strong> {error.progress_info}
              </div>
            </div>
          )}

          {/* User Actions */}
          {error.user_actions.length > 0 && (
            <div className="mb-3">
              <h4 className="text-sm font-medium text-gray-800 mb-2">What you can do:</h4>
              <ul className="list-disc list-inside space-y-1 text-sm text-gray-700">
                {error.user_actions.map((action, index) => (
                  <li key={index}>{action}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Example Fix */}
          {error.example_fix && (
            <div className="mb-3 p-3 bg-green-50 border border-green-200 rounded">
              <div className="flex items-start">
                <CheckCircle className="w-4 h-4 text-green-500 mr-2 mt-0.5 flex-shrink-0" />
                <div className="text-sm">
                  <div className="font-medium text-green-800 mb-1">Example Fix:</div>
                  <code className="text-green-700 bg-green-100 px-2 py-1 rounded">
                    {error.example_fix}
                  </code>
                </div>
              </div>
            </div>
          )}

          {/* High Priority Recovery Actions */}
          {highPriorityActions.length > 0 && (
            <div className="mb-3">
              <h4 className="text-sm font-medium text-gray-800 mb-2">Recommended Actions:</h4>
              <div className="flex flex-wrap gap-2">
                {highPriorityActions.map((option, index) => (
                  <button
                    key={index}
                    onClick={() => handleRecoveryAction(option.action)}
                    disabled={executingAction !== null}
                    className={`inline-flex items-center px-3 py-1.5 rounded text-sm font-medium transition-colors ${
                      getPriorityClass(option.priority)
                    } ${executingAction === option.action ? 'opacity-75 cursor-wait' : ''}`}
                    title={option.description}
                  >
                    {executingAction === option.action ? (
                      <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                    ) : (
                      <span className="mr-2">{getActionIcon(option.action)}</span>
                    )}
                    {option.title}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Additional Recovery Actions */}
          {otherActions.length > 0 && (
            <div className="mb-3">
              <h4 className="text-sm font-medium text-gray-800 mb-2">Other Options:</h4>
              <div className="flex flex-wrap gap-2">
                {otherActions.map((option, index) => (
                  <button
                    key={index}
                    onClick={() => handleRecoveryAction(option.action)}
                    disabled={executingAction !== null}
                    className={`inline-flex items-center px-3 py-1.5 rounded text-sm transition-colors ${
                      getPriorityClass(option.priority)
                    } ${executingAction === option.action ? 'opacity-75 cursor-wait' : ''}`}
                    title={option.description}
                  >
                    {executingAction === option.action ? (
                      <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                    ) : (
                      <span className="mr-2">{getActionIcon(option.action)}</span>
                    )}
                    {option.title}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Help Links */}
          {error.help_links.length > 0 && (
            <div className="mb-3">
              <h4 className="text-sm font-medium text-gray-800 mb-2">Additional Help:</h4>
              <div className="flex flex-wrap gap-2">
                {error.help_links.map((link, index) => (
                  <a
                    key={index}
                    href={`#help-${link.toLowerCase().replace(/\s+/g, '-')}`}
                    className="inline-flex items-center text-sm text-blue-600 hover:text-blue-800 transition-colors"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    <ExternalLink className="w-3 h-3 mr-1" />
                    {link}
                  </a>
                ))}
              </div>
            </div>
          )}

          {/* Technical Details Toggle */}
          {error.technical_details && (
            <div className="border-t border-gray-200 pt-3">
              <button
                onClick={() => setShowDetails(!showDetails)}
                className="flex items-center text-sm text-gray-600 hover:text-gray-800 transition-colors"
              >
                <HelpCircle className="w-4 h-4 mr-1" />
                {showDetails ? 'Hide' : 'Show'} Technical Details
              </button>
              
              {showDetails && (
                <div className="mt-2 p-3 bg-gray-100 rounded border text-sm text-gray-700">
                  <div className="font-medium mb-1">Technical Information:</div>
                  <pre className="whitespace-pre-wrap text-xs">{error.technical_details}</pre>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default ActionableErrorDisplay;