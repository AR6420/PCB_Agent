/**
 * Validation Error Display Component
 * 
 * Displays detailed validation errors with field-specific information,
 * suggestions, and examples for fixing 422 validation errors from the backend.
 */

import React from 'react';
import { AlertCircle, HelpCircle, CheckCircle, X } from 'lucide-react';
import { WizardError } from './ConnectionWizard.types';

interface ValidationErrorDetail {
  field: string;
  error_type: string;
  message: string;
  input_value?: any;
  suggestion: string;
  example: string;
}

interface DetailedValidationError {
  error_type: string;
  message: string;
  field_errors: ValidationErrorDetail[];
  total_errors: number;
  suggestion: string;
}

interface ValidationErrorDisplayProps {
  error: WizardError;
  onClose: () => void;
  onRetry?: () => void;
  className?: string;
}

export const ValidationErrorDisplay: React.FC<ValidationErrorDisplayProps> = ({
  error,
  onClose,
  onRetry,
  className = ''
}) => {
  // Check for different types of session errors
  const isSessionNotFound = error.code === 'SESSION_NOT_FOUND' || 
                            error.message.includes('session not found') || 
                            error.message.includes('Session not found');

  const isSessionExpired = error.code === 'SESSION_EXPIRED' || 
                           error.message.includes('session expired') || 
                           error.message.includes('Session timeout') || 
                           error.message.includes('Session has expired');

  // Check if this is a detailed validation error
  const isValidationError = error.code === 'VALIDATION_ERROR' && error.details;
  const validationDetails = isValidationError ? error.details as DetailedValidationError : null;
  
  // Special handling for session not found errors (404)
  if (isSessionNotFound) {
    return (
      <div className={`bg-blue-50 border border-blue-200 rounded-lg p-4 ${className}`}>
        <div className="flex items-start">
          <HelpCircle className="w-5 h-5 text-blue-500 mr-3 mt-0.5 flex-shrink-0" />
          <div className="flex-1">
            <h3 className="text-sm font-medium text-blue-800 mb-2">
              🚀 Wizard Not Started
            </h3>
            <p className="text-sm text-blue-700 mb-3">
              The Connection Wizard hasn't been initialized yet. You need to start the wizard to begin defining connections.
            </p>
            <div className="bg-blue-100 rounded p-3 mb-3">
              <div className="flex items-start">
                <HelpCircle className="w-4 h-4 text-blue-600 mr-2 mt-0.5 flex-shrink-0" />
                <div className="text-sm text-blue-800">
                  <p className="font-medium mb-1">Quick setup:</p>
                  <ul className="list-disc list-inside space-y-1 text-xs">
                    <li>Go to the "Welcome" tab in the Connection Wizard</li>
                    <li>Click "Start Wizard" to initialize a new session</li>
                    <li>Choose your preferred mode (AI_ASSISTED recommended)</li>
                    <li>Your BOM data is already loaded and ready</li>
                  </ul>
                </div>
              </div>
            </div>
          </div>
          <button
            onClick={onClose}
            className="ml-3 flex-shrink-0 text-blue-400 hover:text-blue-600"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => {
              onClose();
              // Could add logic to navigate to Welcome tab here
            }}
            className="text-sm bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded transition-colors font-medium"
          >
            📝 Go to Welcome Tab
          </button>
          <button
            onClick={onClose}
            className="text-sm bg-blue-100 hover:bg-blue-200 text-blue-700 px-3 py-2 rounded transition-colors"
          >
            Dismiss
          </button>
        </div>
      </div>
    );
  }
  
  // Special handling for session expiration errors (410)
  if (isSessionExpired) {
    return (
      <div className={`bg-orange-50 border border-orange-200 rounded-lg p-4 ${className}`}>
        <div className="flex items-start">
          <AlertCircle className="w-5 h-5 text-orange-500 mr-3 mt-0.5 flex-shrink-0" />
          <div className="flex-1">
            <h3 className="text-sm font-medium text-orange-800 mb-2">
              ⏰ Session Expired
            </h3>
            <p className="text-sm text-orange-700 mb-3">
              Your Connection Wizard session has expired for security reasons. This helps protect your work and maintain system performance.
            </p>
            <div className="bg-orange-100 rounded p-3 mb-3">
              <div className="flex items-start">
                <HelpCircle className="w-4 h-4 text-orange-600 mr-2 mt-0.5 flex-shrink-0" />
                <div className="text-sm text-orange-800">
                  <p className="font-medium mb-1">What happens now:</p>
                  <ul className="list-disc list-inside space-y-1 text-xs">
                    <li>Click "Restart Wizard" to begin a new session</li>
                    <li>Your uploaded BOM data will be preserved</li>
                    <li>Connection work will need to be redone</li>
                    <li>Sessions now last 6 hours instead of 1 hour</li>
                  </ul>
                </div>
              </div>
            </div>
          </div>
          <button
            onClick={onClose}
            className="ml-3 flex-shrink-0 text-orange-400 hover:text-orange-600"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => {
              onClose();
              window.location.reload();
            }}
            className="text-sm bg-orange-600 hover:bg-orange-700 text-white px-4 py-2 rounded transition-colors font-medium"
          >
            🔄 Restart Wizard
          </button>
          <button
            onClick={onClose}
            className="text-sm bg-orange-100 hover:bg-orange-200 text-orange-700 px-3 py-2 rounded transition-colors"
          >
            Dismiss
          </button>
        </div>
      </div>
    );
  }
  
  if (!isValidationError || !validationDetails) {
    // Enhanced fallback to simple error display with better error message extraction
    let displayMessage = '';
    
    // Enhanced error message extraction logic
    if (typeof error.message === 'string') {
      displayMessage = error.message;
    } else if (error.message && typeof error.message === 'object') {
      // If message is an object, try to extract meaningful information
      if ((error.message as any).detail) {
        displayMessage = typeof (error.message as any).detail === 'string' 
          ? (error.message as any).detail 
          : JSON.stringify((error.message as any).detail, null, 2);
      } else if ((error.message as any).message) {
        displayMessage = (error.message as any).message;
      } else {
        // Last resort: stringify the object with proper formatting
        displayMessage = JSON.stringify(error.message, null, 2);
      }
    } else if (error.details) {
      // Check if details contain useful error information
      if (typeof error.details === 'string') {
        displayMessage = error.details;
      } else if (error.details.message) {
        displayMessage = error.details.message;
      } else {
        displayMessage = JSON.stringify(error.details, null, 2);
      }
    } else {
      // Final fallback
      displayMessage = error.toString() || 'An unknown error occurred';
    }

    // Clean up the message - remove [object Object] if it appears and provide helpful alternatives
    if (displayMessage === '[object Object]' || displayMessage.includes('[object Object]')) {
      displayMessage = 'Validation failed. Please check your input and try again.';
      
      // Add specific help for common parsing issues
      displayMessage += '\n\nCommon issues:\n';
      displayMessage += '• Check component name spelling (e.g., "Capacitor" not "Capcitor")\n';
      displayMessage += '• Use specific component references like D1, R1, U1\n';
      displayMessage += '• Make sure the wizard session is active\n';
      displayMessage += '• Try: "Connect LED D1 to pin 5 of U1 through resistor R1"';
    }

    console.log('ValidationErrorDisplay: Displaying error', {
      originalError: error,
      extractedMessage: displayMessage,
      errorType: typeof error.message,
      hasDetails: !!error.details
    });

    return (
      <div className={`bg-red-50 border border-red-200 rounded-lg p-4 ${className}`}>
        <div className="flex items-start">
          <AlertCircle className="w-5 h-5 text-red-500 mr-3 mt-0.5 flex-shrink-0" />
          <div className="flex-1">
            <h3 className="text-sm font-medium text-red-800 mb-1">
              {error.code === 'VALIDATION_ERROR' ? 'Validation Error' : 'Error'}
            </h3>
            <div className="text-sm text-red-700 whitespace-pre-wrap">
              {displayMessage.split('\n').map((line, index) => (
                <div key={index}>{line}</div>
              ))}
            </div>
          </div>
          <button
            onClick={onClose}
            className="ml-3 flex-shrink-0 text-red-400 hover:text-red-600"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        {onRetry && (
          <div className="mt-3">
            <button
              onClick={onRetry}
              className="text-sm bg-red-100 hover:bg-red-200 text-red-800 px-3 py-1 rounded transition-colors"
            >
              Try Again
            </button>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className={`bg-red-50 border border-red-200 rounded-lg p-4 ${className}`}>
      <div className="flex items-start">
        <AlertCircle className="w-5 h-5 text-red-500 mr-3 mt-0.5 flex-shrink-0" />
        <div className="flex-1">
          <div className="flex items-center justify-between mb-2">
            <h3 className="text-sm font-medium text-red-800">
              Validation Error ({validationDetails.total_errors} issue{validationDetails.total_errors !== 1 ? 's' : ''})
            </h3>
            <button
              onClick={onClose}
              className="text-red-400 hover:text-red-600"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          
          <p className="text-sm text-red-700 mb-3">
            {validationDetails.message}
          </p>
          
          {/* Field-specific errors */}
          <div className="space-y-2 mb-3">
            {validationDetails.field_errors.map((fieldError, index) => (
              <div key={index} className="bg-white border border-red-200 rounded p-3">
                <div className="flex items-start">
                  <div className="flex-1">
                    <h4 className="text-sm font-medium text-red-800 mb-1">
                      Field: {fieldError.field}
                    </h4>
                    <p className="text-sm text-red-700 mb-2">
                      {fieldError.message}
                    </p>
                    
                    {fieldError.input_value !== undefined && (
                      <div className="mb-2">
                        <span className="text-xs text-gray-600">Received value:</span>
                        <code className="ml-1 text-xs bg-gray-100 px-1 py-0.5 rounded">
                          {typeof fieldError.input_value === 'object' 
                            ? JSON.stringify(fieldError.input_value) 
                            : String(fieldError.input_value)}
                        </code>
                      </div>
                    )}
                    
                    {/* Suggestion */}
                    {fieldError.suggestion && (
                      <div className="flex items-start mb-2">
                        <HelpCircle className="w-3 h-3 text-blue-500 mr-1 mt-0.5 flex-shrink-0" />
                        <p className="text-xs text-blue-700">
                          <span className="font-medium">Suggestion:</span> {fieldError.suggestion}
                        </p>
                      </div>
                    )}
                    
                    {/* Example */}
                    {fieldError.example && (
                      <div className="flex items-start">
                        <CheckCircle className="w-3 h-3 text-green-500 mr-1 mt-0.5 flex-shrink-0" />
                        <div className="text-xs text-green-700">
                          <span className="font-medium">Example:</span>
                          <code className="ml-1 bg-green-100 px-1 py-0.5 rounded">
                            {fieldError.example}
                          </code>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
          
          {/* General suggestion */}
          {validationDetails.suggestion && (
            <div className="bg-blue-50 border border-blue-200 rounded p-3 mb-3">
              <div className="flex items-start">
                <HelpCircle className="w-4 h-4 text-blue-500 mr-2 mt-0.5 flex-shrink-0" />
                <div>
                  <h4 className="text-sm font-medium text-blue-800 mb-1">
                    How to fix this:
                  </h4>
                  <p className="text-sm text-blue-700">
                    {validationDetails.suggestion}
                  </p>
                </div>
              </div>
            </div>
          )}
          
          {/* Action buttons */}
          <div className="flex gap-2">
            {onRetry && (
              <button
                onClick={onRetry}
                className="text-sm bg-red-600 hover:bg-red-700 text-white px-3 py-1.5 rounded transition-colors"
              >
                Fix and Try Again
              </button>
            )}
            <button
              onClick={onClose}
              className="text-sm bg-gray-200 hover:bg-gray-300 text-gray-700 px-3 py-1.5 rounded transition-colors"
            >
              Dismiss
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

/**
 * Hook for extracting validation error details
 */
export function useValidationError(error: WizardError | null) {
  if (!error || error.code !== 'VALIDATION_ERROR') {
    return null;
  }
  
  const details = error.details as DetailedValidationError | null;
  if (!details || !details.field_errors) {
    return null;
  }
  
  return {
    isValidationError: true,
    totalErrors: details.total_errors,
    fieldErrors: details.field_errors,
    message: details.message,
    suggestion: details.suggestion,
    hasFieldSpecificErrors: details.field_errors.length > 0
  };
}

export default ValidationErrorDisplay;