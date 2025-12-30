/**
 * React Error Boundary with Graceful Fallbacks and Error Reporting
 * 
 * This component provides comprehensive error handling for React applications:
 * - Catches JavaScript errors anywhere in the component tree
 * - Provides graceful fallback UIs for different error types
 * - Logs errors with context for debugging
 * - Offers user-friendly error reporting and recovery options
 * - Includes retry mechanisms and state recovery
 */

import React, { Component, ReactNode, ErrorInfo } from 'react';
import { 
  AlertTriangle, 
  RefreshCw, 
  Bug, 
  Download, 
  Send, 
  ChevronDown, 
  ChevronUp,
  Home,
  Info
} from 'lucide-react';

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
  errorInfo: ErrorInfo | null;
  errorId: string;
  retryCount: number;
  showDetails: boolean;
  isReporting: boolean;
  reportSent: boolean;
}

interface ErrorBoundaryProps {
  children: ReactNode;
  fallback?: ReactNode;
  onError?: (error: Error, errorInfo: ErrorInfo, errorId: string) => void;
  enableReporting?: boolean;
  enableRetry?: boolean;
  maxRetries?: number;
  isolate?: boolean;
  level?: 'page' | 'section' | 'component';
  componentName?: string;
  developmentMode?: boolean;
}

interface ErrorReport {
  errorId: string;
  message: string;
  stack: string;
  componentStack?: string;
  userAgent: string;
  url: string;
  timestamp: string;
  userId?: string;
  sessionId?: string;
  additionalContext?: Record<string, any>;
}

interface ErrorFallbackProps {
  error: Error;
  errorInfo: ErrorInfo;
  errorId: string;
  retryCount: number;
  onRetry: () => void;
  onReport: () => void;
  onReset: () => void;
  showDetails: boolean;
  onToggleDetails: () => void;
  isReporting: boolean;
  reportSent: boolean;
  level: string;
  componentName?: string;
  enableReporting: boolean;
  enableRetry: boolean;
  maxRetries: number;
  developmentMode: boolean;
}

class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  private retryTimeoutId: NodeJS.Timeout | null = null;
  
  constructor(props: ErrorBoundaryProps) {
    super(props);
    
    this.state = {
      hasError: false,
      error: null,
      errorInfo: null,
      errorId: '',
      retryCount: 0,
      showDetails: false,
      isReporting: false,
      reportSent: false
    };
  }

  static getDerivedStateFromError(error: Error): Partial<ErrorBoundaryState> {
    // Generate unique error ID
    const errorId = `error_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    
    return {
      hasError: true,
      error,
      errorId,
      showDetails: false,
      isReporting: false,
      reportSent: false
    };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    const errorId = this.state.errorId;
    
    // Log error to console in development
    if (this.props.developmentMode) {
      console.error('ErrorBoundary caught an error:', error);
      console.error('Error Info:', errorInfo);
      console.error('Error ID:', errorId);
    }
    
    // Store error info in state
    this.setState({
      error,
      errorInfo
    });
    
    // Call onError callback if provided
    if (this.props.onError) {
      this.props.onError(error, errorInfo, errorId);
    }
    
    // Log error to external service
    this.logErrorToService(error, errorInfo, errorId);
    
    // Store error in localStorage for persistence
    this.storeErrorLocally(error, errorInfo, errorId);
  }

  private logErrorToService = async (error: Error, errorInfo: ErrorInfo, errorId: string) => {
    try {
      const errorReport: ErrorReport = {
        errorId,
        message: error.message,
        stack: error.stack || '',
        componentStack: errorInfo.componentStack || '',
        userAgent: navigator.userAgent,
        url: window.location.href,
        timestamp: new Date().toISOString(),
        userId: this.getUserId(),
        sessionId: this.getSessionId(),
        additionalContext: {
          props: this.props.componentName ? { componentName: this.props.componentName } : {},
          level: this.props.level || 'component',
          retryCount: this.state.retryCount
        }
      };
      
      // Send to backend error logging endpoint
      await fetch('/api/v1/errors/log', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(errorReport)
      });
      
    } catch (loggingError) {
      console.error('Failed to log error to service:', loggingError);
    }
  };

  private storeErrorLocally = (error: Error, errorInfo: ErrorInfo, errorId: string) => {
    try {
      const errorData = {
        errorId,
        message: error.message,
        stack: error.stack,
        componentStack: errorInfo.componentStack || '',
        timestamp: new Date().toISOString(),
        componentName: this.props.componentName,
        level: this.props.level
      };
      
      const existingErrors = JSON.parse(localStorage.getItem('errorBoundaryErrors') || '[]');
      existingErrors.push(errorData);
      
      // Keep only last 10 errors
      if (existingErrors.length > 10) {
        existingErrors.splice(0, existingErrors.length - 10);
      }
      
      localStorage.setItem('errorBoundaryErrors', JSON.stringify(existingErrors));
    } catch (storageError) {
      console.error('Failed to store error locally:', storageError);
    }
  };

  private getUserId = (): string | undefined => {
    // Get user ID from localStorage, session, or other auth mechanism
    return localStorage.getItem('userId') || undefined;
  };

  private getSessionId = (): string | undefined => {
    // Get session ID from sessionStorage or generate one
    let sessionId = sessionStorage.getItem('sessionId');
    if (!sessionId) {
      sessionId = `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
      sessionStorage.setItem('sessionId', sessionId);
    }
    return sessionId;
  };

  private handleRetry = () => {
    const maxRetries = this.props.maxRetries || 3;
    
    if (this.state.retryCount < maxRetries) {
      this.setState(prevState => ({
        hasError: false,
        error: null,
        errorInfo: null,
        retryCount: prevState.retryCount + 1,
        showDetails: false,
        isReporting: false,
        reportSent: false
      }));
    }
  };

  private handleReset = () => {
    this.setState({
      hasError: false,
      error: null,
      errorInfo: null,
      errorId: '',
      retryCount: 0,
      showDetails: false,
      isReporting: false,
      reportSent: false
    });
  };

  private handleReport = async () => {
    if (!this.props.enableReporting || this.state.reportSent) return;
    
    this.setState({ isReporting: true });
    
    try {
      const { error, errorInfo, errorId } = this.state;
      if (!error || !errorInfo) return;
      
      const errorReport: ErrorReport = {
        errorId,
        message: error.message,
        stack: error.stack || '',
        componentStack: errorInfo.componentStack || '',
        userAgent: navigator.userAgent,
        url: window.location.href,
        timestamp: new Date().toISOString(),
        userId: this.getUserId(),
        sessionId: this.getSessionId(),
        additionalContext: {
          userReported: true,
          retryCount: this.state.retryCount
        }
      };
      
      await fetch('/api/v1/errors/report', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(errorReport)
      });
      
      this.setState({ reportSent: true });
      
    } catch (reportError) {
      console.error('Failed to send error report:', reportError);
    } finally {
      this.setState({ isReporting: false });
    }
  };

  private handleToggleDetails = () => {
    this.setState(prevState => ({
      showDetails: !prevState.showDetails
    }));
  };

  private downloadErrorReport = () => {
    const { error, errorInfo, errorId } = this.state;
    if (!error || !errorInfo) return;
    
    const errorReport = {
      errorId,
      message: error.message,
      stack: error.stack,
      componentStack: errorInfo.componentStack,
      timestamp: new Date().toISOString(),
      url: window.location.href,
      userAgent: navigator.userAgent,
      componentName: this.props.componentName,
      level: this.props.level
    };
    
    const blob = new Blob([JSON.stringify(errorReport, null, 2)], {
      type: 'application/json'
    });
    
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `error-report-${errorId}.json`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  componentWillUnmount() {
    if (this.retryTimeoutId) {
      clearTimeout(this.retryTimeoutId);
    }
  }

  render() {
    if (this.state.hasError) {
      // Use custom fallback if provided
      if (this.props.fallback) {
        return this.props.fallback;
      }
      
      // Render error fallback UI
      return (
        <ErrorFallback
          error={this.state.error!}
          errorInfo={this.state.errorInfo!}
          errorId={this.state.errorId}
          retryCount={this.state.retryCount}
          onRetry={this.handleRetry}
          onReport={this.handleReport}
          onReset={this.handleReset}
          showDetails={this.state.showDetails}
          onToggleDetails={this.handleToggleDetails}
          isReporting={this.state.isReporting}
          reportSent={this.state.reportSent}
          level={this.props.level || 'component'}
          componentName={this.props.componentName}
          enableReporting={this.props.enableReporting ?? true}
          enableRetry={this.props.enableRetry ?? true}
          maxRetries={this.props.maxRetries || 3}
          developmentMode={this.props.developmentMode ?? process.env.NODE_ENV === 'development'}
        />
      );
    }

    return this.props.children;
  }
}

// Default Error Fallback Component
const ErrorFallback: React.FC<ErrorFallbackProps> = ({
  error,
  errorInfo,
  errorId,
  retryCount,
  onRetry,
  onReport,
  onReset,
  showDetails,
  onToggleDetails,
  isReporting,
  reportSent,
  level,
  componentName,
  enableReporting,
  enableRetry,
  maxRetries,
  developmentMode
}) => {
  const getErrorTitle = () => {
    switch (level) {
      case 'page':
        return 'Page Error';
      case 'section':
        return 'Section Error';
      default:
        return 'Component Error';
    }
  };

  const getErrorMessage = () => {
    if (error.message.includes('ChunkLoadError') || error.message.includes('Loading chunk')) {
      return 'Failed to load application resources. This usually happens after an update.';
    }
    
    if (error.message.includes('Network')) {
      return 'Network connection error. Please check your internet connection.';
    }
    
    if (error.name === 'TypeError') {
      return 'A data type error occurred. Some information may be missing or incorrect.';
    }
    
    if (error.name === 'ReferenceError') {
      return 'A reference error occurred. Some functionality may be unavailable.';
    }
    
    return 'An unexpected error occurred while rendering this component.';
  };

  const getRecoveryActions = () => {
    const actions = [];
    
    if (enableRetry && retryCount < maxRetries) {
      actions.push({
        id: 'retry',
        label: `Retry (${retryCount}/${maxRetries})`,
        icon: RefreshCw,
        action: onRetry,
        primary: true
      });
    }
    
    if (error.message.includes('ChunkLoadError')) {
      actions.push({
        id: 'reload',
        label: 'Reload Page',
        icon: RefreshCw,
        action: () => window.location.reload(),
        primary: true
      });
    }
    
    actions.push({
      id: 'reset',
      label: 'Reset',
      icon: Home,
      action: onReset,
      primary: false
    });
    
    return actions;
  };

  const recoveryActions = getRecoveryActions();

  return (
    <div style={{
      background: 'linear-gradient(135deg, #1a1a1a 0%, #2d1b1b 100%)',
      border: '1px solid #664444',
      borderRadius: '12px',
      padding: '24px',
      margin: '16px',
      color: '#ffffff',
      fontFamily: 'Arial, sans-serif',
      maxWidth: level === 'page' ? '800px' : '600px',
      marginLeft: 'auto',
      marginRight: 'auto'
    }}>
      {/* Header */}
      <div style={{
        display: 'flex',
        alignItems: 'center',
        gap: '12px',
        marginBottom: '16px',
        paddingBottom: '16px',
        borderBottom: '1px solid #444'
      }}>
        <div style={{
          background: '#dc3545',
          borderRadius: '50%',
          padding: '8px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center'
        }}>
          <AlertTriangle size={20} color="white" />
        </div>
        <div>
          <h3 style={{ margin: 0, color: '#ff6b6b', fontSize: '18px' }}>
            {getErrorTitle()}
          </h3>
          {componentName && (
            <p style={{ margin: '4px 0 0 0', color: '#ccc', fontSize: '14px' }}>
              Component: {componentName}
            </p>
          )}
        </div>
        <div style={{ marginLeft: 'auto', color: '#888', fontSize: '12px' }}>
          ID: {errorId.slice(-8)}
        </div>
      </div>

      {/* Error Message */}
      <div style={{
        background: '#2a2a2a',
        borderRadius: '6px',
        padding: '16px',
        marginBottom: '16px'
      }}>
        <p style={{ 
          margin: 0, 
          color: '#fff', 
          fontSize: '16px',
          lineHeight: '1.5'
        }}>
          {getErrorMessage()}
        </p>
      </div>

      {/* Recovery Actions */}
      {recoveryActions.length > 0 && (
        <div style={{
          display: 'flex',
          gap: '12px',
          marginBottom: '16px',
          flexWrap: 'wrap'
        }}>
          {recoveryActions.map(action => {
            const Icon = action.icon;
            return (
              <button
                key={action.id}
                onClick={action.action}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                  padding: '10px 16px',
                  background: action.primary ? '#007bff' : '#666',
                  color: 'white',
                  border: 'none',
                  borderRadius: '6px',
                  cursor: 'pointer',
                  fontSize: '14px',
                  transition: 'all 0.2s ease'
                }}
                onMouseOver={(e) => {
                  (e.target as HTMLElement).style.background = action.primary ? '#0056b3' : '#777';
                }}
                onMouseOut={(e) => {
                  (e.target as HTMLElement).style.background = action.primary ? '#007bff' : '#666';
                }}
              >
                <Icon size={16} />
                {action.label}
              </button>
            );
          })}
        </div>
      )}

      {/* Reporting and Details */}
      <div style={{
        display: 'flex',
        gap: '12px',
        alignItems: 'center',
        marginBottom: '16px',
        flexWrap: 'wrap'
      }}>
        {enableReporting && (
          <button
            onClick={onReport}
            disabled={isReporting || reportSent}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              padding: '8px 12px',
              background: reportSent ? '#28a745' : '#ffc107',
              color: reportSent ? 'white' : '#000',
              border: 'none',
              borderRadius: '6px',
              cursor: isReporting || reportSent ? 'not-allowed' : 'pointer',
              fontSize: '13px',
              opacity: isReporting || reportSent ? 0.7 : 1
            }}
          >
            <Send size={14} />
            {isReporting ? 'Reporting...' : reportSent ? 'Report Sent' : 'Report Error'}
          </button>
        )}
        
        <button
          onClick={onToggleDetails}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            padding: '8px 12px',
            background: '#555',
            color: 'white',
            border: 'none',
            borderRadius: '6px',
            cursor: 'pointer',
            fontSize: '13px'
          }}
        >
          {showDetails ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          {showDetails ? 'Hide Details' : 'Show Details'}
        </button>
        
        <button
          onClick={() => {
            const errorData = {
              errorId,
              message: error.message,
              stack: error.stack,
              componentStack: errorInfo.componentStack || '',
              timestamp: new Date().toISOString()
            };
            
            const blob = new Blob([JSON.stringify(errorData, null, 2)], {
              type: 'application/json'
            });
            
            const url = URL.createObjectURL(blob);
            const link = document.createElement('a');
            link.href = url;
            link.download = `error-report-${errorId.slice(-8)}.json`;
            link.click();
            URL.revokeObjectURL(url);
          }}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            padding: '8px 12px',
            background: '#17a2b8',
            color: 'white',
            border: 'none',
            borderRadius: '6px',
            cursor: 'pointer',
            fontSize: '13px'
          }}
        >
          <Download size={14} />
          Download Report
        </button>
      </div>

      {/* Error Details */}
      {showDetails && (
        <div style={{
          background: '#1a1a1a',
          border: '1px solid #444',
          borderRadius: '6px',
          padding: '16px',
          marginTop: '16px'
        }}>
          <h4 style={{ margin: '0 0 12px 0', color: '#ff6b6b', fontSize: '14px' }}>
            <Bug size={16} style={{ marginRight: '8px' }} />
            Technical Details
          </h4>
          
          <div style={{ marginBottom: '12px' }}>
            <strong style={{ color: '#ccc', fontSize: '13px' }}>Error Type:</strong>
            <pre style={{
              color: '#fff',
              fontSize: '12px',
              fontFamily: 'monospace',
              margin: '4px 0',
              whiteSpace: 'pre-wrap'
            }}>
              {error.name}: {error.message}
            </pre>
          </div>
          
          {developmentMode && (
            <>
              <div style={{ marginBottom: '12px' }}>
                <strong style={{ color: '#ccc', fontSize: '13px' }}>Stack Trace:</strong>
                <pre style={{
                  color: '#ffc107',
                  fontSize: '11px',
                  fontFamily: 'monospace',
                  margin: '4px 0',
                  whiteSpace: 'pre-wrap',
                  maxHeight: '200px',
                  overflow: 'auto',
                  background: '#000',
                  padding: '8px',
                  borderRadius: '4px'
                }}>
                  {error.stack}
                </pre>
              </div>
              
              <div>
                <strong style={{ color: '#ccc', fontSize: '13px' }}>Component Stack:</strong>
                <pre style={{
                  color: '#17a2b8',
                  fontSize: '11px',
                  fontFamily: 'monospace',
                  margin: '4px 0',
                  whiteSpace: 'pre-wrap',
                  maxHeight: '150px',
                  overflow: 'auto',
                  background: '#000',
                  padding: '8px',
                  borderRadius: '4px'
                }}>
                  {errorInfo.componentStack}
                </pre>
              </div>
            </>
          )}
        </div>
      )}

      {/* Help Text */}
      <div style={{
        marginTop: '16px',
        padding: '12px',
        background: 'rgba(0, 123, 255, 0.1)',
        border: '1px solid rgba(0, 123, 255, 0.3)',
        borderRadius: '6px',
        fontSize: '13px',
        color: '#ccc'
      }}>
        <Info size={14} style={{ marginRight: '8px', verticalAlign: 'text-top' }} />
        If this error persists, try refreshing the page or contact support with the error ID.
      </div>
    </div>
  );
};

// Higher-order component for wrapping components with error boundaries
export function withErrorBoundary<P extends object>(
  WrappedComponent: React.ComponentType<P>,
  errorBoundaryProps?: Omit<ErrorBoundaryProps, 'children'>
) {
  const WithErrorBoundaryComponent = (props: P) => (
    <ErrorBoundary {...errorBoundaryProps}>
      <WrappedComponent {...props} />
    </ErrorBoundary>
  );
  
  WithErrorBoundaryComponent.displayName = 
    `withErrorBoundary(${WrappedComponent.displayName || WrappedComponent.name})`;
  
  return WithErrorBoundaryComponent;
}

// Hook for error reporting from functional components
export function useErrorHandler() {
  const reportError = async (error: Error, context?: Record<string, any>) => {
    const errorId = `error_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
    
    try {
      const errorReport: ErrorReport = {
        errorId,
        message: error.message,
        stack: error.stack || '',
        componentStack: '',
        userAgent: navigator.userAgent,
        url: window.location.href,
        timestamp: new Date().toISOString(),
        additionalContext: context
      };
      
      await fetch('/api/v1/errors/report', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(errorReport)
      });
      
      return errorId;
    } catch (reportingError) {
      console.error('Failed to report error:', reportingError);
      return null;
    }
  };
  
  return { reportError };
}

// Utility function to get stored errors
export function getStoredErrors(): any[] {
  try {
    return JSON.parse(localStorage.getItem('errorBoundaryErrors') || '[]');
  } catch {
    return [];
  }
}

// Utility function to clear stored errors
export function clearStoredErrors(): void {
  try {
    localStorage.removeItem('errorBoundaryErrors');
  } catch (error) {
    console.error('Failed to clear stored errors:', error);
  }
}

export { ErrorBoundary };
export default ErrorBoundary;
export type { ErrorBoundaryProps, ErrorBoundaryState, ErrorReport };