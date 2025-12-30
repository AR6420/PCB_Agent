import React, { useState, useEffect } from 'react';
import { CheckCircle, AlertCircle, RefreshCw, Wifi, WifiOff, Clock, Zap } from 'lucide-react';

interface SessionOperation {
  id: string;
  type: 'refresh' | 'save' | 'create' | 'restore' | 'api_call';
  status: 'pending' | 'success' | 'error';
  message: string;
  timestamp: Date;
  details?: string;
}

interface SessionFeedbackProps {
  operations: SessionOperation[];
  connectionStatus: 'connected' | 'connecting' | 'disconnected';
  isSessionAtRisk?: boolean;
  sessionExpiresIn?: number; // minutes until expiration
  onDismissOperation?: (id: string) => void;
  maxVisibleOperations?: number;
}

const OperationItem: React.FC<{
  operation: SessionOperation;
  onDismiss?: (id: string) => void;
}> = ({ operation, onDismiss }) => {
  const [isVisible, setIsVisible] = useState(true);

  useEffect(() => {
    // Auto-dismiss successful operations after 3 seconds
    if (operation.status === 'success') {
      const timer = setTimeout(() => {
        setIsVisible(false);
        setTimeout(() => onDismiss?.(operation.id), 300); // Allow fade animation
      }, 3000);

      return () => clearTimeout(timer);
    }
  }, [operation.status, operation.id, onDismiss]);

  const getIcon = () => {
    switch (operation.status) {
      case 'pending':
        return <RefreshCw className="w-4 h-4 animate-spin text-blue-500" />;
      case 'success':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'error':
        return <AlertCircle className="w-4 h-4 text-red-500" />;
      default:
        return <RefreshCw className="w-4 h-4 text-gray-400" />;
    }
  };

  const getBgColor = () => {
    switch (operation.status) {
      case 'pending':
        return 'bg-blue-50 border-blue-200';
      case 'success':
        return 'bg-green-50 border-green-200';
      case 'error':
        return 'bg-red-50 border-red-200';
      default:
        return 'bg-gray-50 border-gray-200';
    }
  };

  const getTextColor = () => {
    switch (operation.status) {
      case 'pending':
        return 'text-blue-800';
      case 'success':
        return 'text-green-800';
      case 'error':
        return 'text-red-800';
      default:
        return 'text-gray-800';
    }
  };

  return (
    <div
      className={`
        ${getBgColor()} ${getTextColor()} 
        border rounded-lg p-2 transition-all duration-300
        ${isVisible ? 'opacity-100 transform translate-x-0' : 'opacity-0 transform translate-x-full'}
      `}
    >
      <div className="flex items-center space-x-2">
        {getIcon()}
        <div className="flex-1 min-w-0">
          <p className="text-sm font-medium truncate">{operation.message}</p>
          {operation.details && (
            <p className="text-xs opacity-75 mt-1">{operation.details}</p>
          )}
          <p className="text-xs opacity-60 mt-1">
            {operation.timestamp.toLocaleTimeString()}
          </p>
        </div>
        
        {operation.status === 'error' && onDismiss && (
          <button
            onClick={() => onDismiss(operation.id)}
            className="text-red-400 hover:text-red-600 p-1"
          >
            ×
          </button>
        )}
      </div>
    </div>
  );
};

const ConnectionStatusBadge: React.FC<{ status: 'connected' | 'connecting' | 'disconnected' }> = ({ status }) => {
  const getStatusConfig = () => {
    switch (status) {
      case 'connected':
        return {
          icon: <Wifi className="w-3 h-3" />,
          text: 'Connected',
          color: 'text-green-600 bg-green-50 border-green-200'
        };
      case 'connecting':
        return {
          icon: <RefreshCw className="w-3 h-3 animate-spin" />,
          text: 'Connecting',
          color: 'text-yellow-600 bg-yellow-50 border-yellow-200'
        };
      case 'disconnected':
        return {
          icon: <WifiOff className="w-3 h-3" />,
          text: 'Disconnected',
          color: 'text-red-600 bg-red-50 border-red-200'
        };
    }
  };

  const config = getStatusConfig();

  return (
    <div className={`flex items-center space-x-1 px-2 py-1 border rounded-full text-xs ${config.color}`}>
      {config.icon}
      <span>{config.text}</span>
    </div>
  );
};

const ExpirationWarning: React.FC<{ expiresIn: number }> = ({ expiresIn }) => {
  const [timeLeft, setTimeLeft] = useState(expiresIn);

  useEffect(() => {
    setTimeLeft(expiresIn);
    
    const interval = setInterval(() => {
      setTimeLeft(prev => Math.max(0, prev - 1));
    }, 60000); // Update every minute

    return () => clearInterval(interval);
  }, [expiresIn]);

  const getWarningLevel = () => {
    if (timeLeft <= 5) return 'critical';
    if (timeLeft <= 15) return 'warning';
    return 'normal';
  };

  const getWarningConfig = () => {
    const level = getWarningLevel();
    
    switch (level) {
      case 'critical':
        return {
          color: 'text-red-700 bg-red-100 border-red-300',
          icon: <AlertCircle className="w-4 h-4" />,
          pulse: true
        };
      case 'warning':
        return {
          color: 'text-yellow-700 bg-yellow-100 border-yellow-300',
          icon: <Clock className="w-4 h-4" />,
          pulse: false
        };
      default:
        return {
          color: 'text-blue-700 bg-blue-100 border-blue-300',
          icon: <Clock className="w-4 h-4" />,
          pulse: false
        };
    }
  };

  const config = getWarningConfig();
  const formatTime = (minutes: number) => {
    if (minutes >= 60) {
      const hours = Math.floor(minutes / 60);
      const mins = minutes % 60;
      return `${hours}h ${mins}m`;
    }
    return `${minutes}m`;
  };

  return (
    <div 
      className={`
        flex items-center space-x-2 px-3 py-2 border rounded-lg text-sm
        ${config.color}
        ${config.pulse ? 'animate-pulse' : ''}
      `}
    >
      {config.icon}
      <span>
        Session expires in {formatTime(timeLeft)}
        {timeLeft <= 5 && ' - Please refresh soon!'}
      </span>
    </div>
  );
};

export const SessionFeedback: React.FC<SessionFeedbackProps> = ({
  operations,
  connectionStatus,
  isSessionAtRisk = false,
  sessionExpiresIn,
  onDismissOperation,
  maxVisibleOperations = 3
}) => {
  const recentOperations = operations
    .sort((a, b) => b.timestamp.getTime() - a.timestamp.getTime())
    .slice(0, maxVisibleOperations);

  const hasActiveOperations = operations.some(op => op.status === 'pending');
  const hasErrors = operations.some(op => op.status === 'error');

  return (
    <div className="space-y-2">
      {/* Connection Status and Session Warning */}
      <div className="flex items-center justify-between space-x-2">
        <ConnectionStatusBadge status={connectionStatus} />
        
        {/* Session expiration warning */}
        {isSessionAtRisk && sessionExpiresIn !== undefined && sessionExpiresIn > 0 && (
          <ExpirationWarning expiresIn={sessionExpiresIn} />
        )}
        
        {/* Activity indicator */}
        {hasActiveOperations && (
          <div className="flex items-center space-x-1 text-blue-600 bg-blue-50 px-2 py-1 rounded-full text-xs">
            <Zap className="w-3 h-3" />
            <span>Active</span>
          </div>
        )}
        
        {hasErrors && (
          <div className="flex items-center space-x-1 text-red-600 bg-red-50 px-2 py-1 rounded-full text-xs">
            <AlertCircle className="w-3 h-3" />
            <span>Issues</span>
          </div>
        )}
      </div>

      {/* Recent Operations */}
      <div className="space-y-2">
        {recentOperations.map(operation => (
          <OperationItem
            key={operation.id}
            operation={operation}
            onDismiss={onDismissOperation}
          />
        ))}
      </div>

      {/* Summary for many operations */}
      {operations.length > maxVisibleOperations && (
        <div className="text-xs text-gray-500 text-center py-1">
          {operations.length - maxVisibleOperations} more operation{operations.length - maxVisibleOperations !== 1 ? 's' : ''}
        </div>
      )}
    </div>
  );
};