import React, { useState, useEffect } from 'react';
import { Clock, Activity, Wifi, WifiOff, RefreshCw, AlertCircle, CheckCircle } from 'lucide-react';

interface SessionStatus {
  sessionId: string;
  mode: string;
  isExpired: boolean;
  componentCount: number;
  connectionCount: number;
  createdAt: string;
  lastActivity: string;
  projectName: string;
  debugMode: boolean;
}

interface SessionStatusDisplayProps {
  sessionId: string | null;
  status: SessionStatus | null;
  isRefreshing: boolean;
  connectionStatus: 'connected' | 'disconnected' | 'connecting';
  onRefreshSession: () => void;
  onToggleDebugInfo: () => void;
  showDebugInfo: boolean;
}

export const SessionStatusDisplay: React.FC<SessionStatusDisplayProps> = ({
  sessionId,
  status,
  isRefreshing,
  connectionStatus,
  onRefreshSession,
  onToggleDebugInfo,
  showDebugInfo
}) => {
  const [sessionAge, setSessionAge] = useState<string>('');
  const [timeSinceActivity, setTimeSinceActivity] = useState<string>('');

  useEffect(() => {
    if (!status) return;

    const updateTimes = () => {
      const now = new Date();
      const created = new Date(status.createdAt);
      const lastActivity = new Date(status.lastActivity);

      // Calculate session age
      const ageMs = now.getTime() - created.getTime();
      const ageMinutes = Math.floor(ageMs / (1000 * 60));
      const ageHours = Math.floor(ageMinutes / 60);
      const ageDays = Math.floor(ageHours / 24);

      if (ageDays > 0) {
        setSessionAge(`${ageDays}d ${ageHours % 24}h`);
      } else if (ageHours > 0) {
        setSessionAge(`${ageHours}h ${ageMinutes % 60}m`);
      } else {
        setSessionAge(`${ageMinutes}m`);
      }

      // Calculate time since last activity
      const activityMs = now.getTime() - lastActivity.getTime();
      const activityMinutes = Math.floor(activityMs / (1000 * 60));
      const activitySeconds = Math.floor(activityMs / 1000);

      if (activityMinutes > 0) {
        setTimeSinceActivity(`${activityMinutes}m ago`);
      } else {
        setTimeSinceActivity(`${activitySeconds}s ago`);
      }
    };

    updateTimes();
    const interval = setInterval(updateTimes, 1000);
    return () => clearInterval(interval);
  }, [status]);

  const getConnectionStatusColor = () => {
    switch (connectionStatus) {
      case 'connected': return 'text-green-600';
      case 'connecting': return 'text-yellow-600';
      case 'disconnected': return 'text-red-600';
      default: return 'text-gray-600';
    }
  };

  const getConnectionStatusIcon = () => {
    switch (connectionStatus) {
      case 'connected': return <Wifi className="w-4 h-4" />;
      case 'connecting': return <RefreshCw className="w-4 h-4 animate-spin" />;
      case 'disconnected': return <WifiOff className="w-4 h-4" />;
      default: return <WifiOff className="w-4 h-4" />;
    }
  };

  const getSessionStatusIcon = () => {
    if (!status) return <AlertCircle className="w-4 h-4 text-gray-400" />;
    if (status.isExpired) return <AlertCircle className="w-4 h-4 text-red-500" />;
    return <CheckCircle className="w-4 h-4 text-green-500" />;
  };

  if (!sessionId) {
    return (
      <div className="bg-gray-50 border border-gray-200 rounded-lg p-3 mb-4">
        <div className="flex items-center space-x-2">
          <AlertCircle className="w-4 h-4 text-gray-400" />
          <span className="text-sm text-gray-600">No active session</span>
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white border border-gray-200 rounded-lg shadow-sm mb-4">
      {/* Main Status Bar */}
      <div className="p-3 border-b border-gray-100">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            {getSessionStatusIcon()}
            <span className="text-sm font-medium text-gray-900">
              Session: {sessionId.substring(0, 8)}...
            </span>
            <div className={`flex items-center space-x-1 ${getConnectionStatusColor()}`}>
              {getConnectionStatusIcon()}
              <span className="text-xs capitalize">{connectionStatus}</span>
            </div>
          </div>
          
          <div className="flex items-center space-x-2">
            <button
              onClick={onRefreshSession}
              disabled={isRefreshing}
              className="flex items-center space-x-1 px-2 py-1 text-xs bg-blue-50 text-blue-600 rounded hover:bg-blue-100 disabled:opacity-50"
              title="Refresh session"
            >
              <RefreshCw className={`w-3 h-3 ${isRefreshing ? 'animate-spin' : ''}`} />
              <span>Refresh</span>
            </button>
            
            <button
              onClick={onToggleDebugInfo}
              className="px-2 py-1 text-xs bg-gray-50 text-gray-600 rounded hover:bg-gray-100"
            >
              {showDebugInfo ? 'Hide' : 'Debug'}
            </button>
          </div>
        </div>
      </div>

      {/* Session Info Grid */}
      <div className="p-3">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
          <div className="flex items-center space-x-2">
            <Clock className="w-3 h-3 text-gray-400" />
            <div>
              <div className="text-gray-500">Age</div>
              <div className="font-medium">{sessionAge}</div>
            </div>
          </div>
          
          <div className="flex items-center space-x-2">
            <Activity className="w-3 h-3 text-gray-400" />
            <div>
              <div className="text-gray-500">Last Activity</div>
              <div className="font-medium">{timeSinceActivity}</div>
            </div>
          </div>
          
          <div>
            <div className="text-gray-500">Components</div>
            <div className="font-medium">{status?.componentCount || 0}</div>
          </div>
          
          <div>
            <div className="text-gray-500">Connections</div>
            <div className="font-medium">{status?.connectionCount || 0}</div>
          </div>
        </div>

        {status?.debugMode && (
          <div className="mt-2 px-2 py-1 bg-yellow-50 border border-yellow-200 rounded text-xs text-yellow-800">
            <span className="font-medium">Debug Mode:</span> Session expiration disabled
          </div>
        )}

        {status?.isExpired && !status?.debugMode && (
          <div className="mt-2 px-2 py-1 bg-red-50 border border-red-200 rounded text-xs text-red-800">
            <AlertCircle className="w-3 h-3 inline mr-1" />
            <span className="font-medium">Session Expired:</span> Please refresh or create a new session
          </div>
        )}
      </div>

      {/* Debug Info Panel */}
      {showDebugInfo && status && (
        <div className="border-t border-gray-100 bg-gray-50 p-3">
          <h4 className="text-xs font-semibold text-gray-700 mb-2">Debug Information</h4>
          <div className="space-y-1 text-xs font-mono text-gray-600">
            <div><span className="text-gray-500">ID:</span> {sessionId}</div>
            <div><span className="text-gray-500">Mode:</span> {status.mode}</div>
            <div><span className="text-gray-500">Project:</span> {status.projectName}</div>
            <div><span className="text-gray-500">Created:</span> {new Date(status.createdAt).toLocaleString()}</div>
            <div><span className="text-gray-500">Last Activity:</span> {new Date(status.lastActivity).toLocaleString()}</div>
            <div><span className="text-gray-500">Expired:</span> {status.isExpired ? 'Yes' : 'No'}</div>
            <div><span className="text-gray-500">Debug Mode:</span> {status.debugMode ? 'Enabled' : 'Disabled'}</div>
          </div>
        </div>
      )}
    </div>
  );
};