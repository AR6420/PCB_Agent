import React, { useState, useEffect } from 'react';
import { 
  Code, 
  Download, 
  Trash2, 
  RefreshCw, 
  Clock, 
  AlertTriangle,
  CheckCircle,
  XCircle,
  ChevronDown,
  ChevronRight,
  Copy,
  Eye,
  EyeOff
} from 'lucide-react';

interface APICall {
  id: string;
  timestamp: Date;
  method: string;
  url: string;
  sessionId?: string;
  status: 'pending' | 'success' | 'error';
  responseTime?: number;
  requestData?: any;
  responseData?: any;
  error?: string;
}

interface DeveloperToolsPanelProps {
  isVisible: boolean;
  onToggle: () => void;
  apiCalls: APICall[];
  onClearLogs: () => void;
  currentSessionId?: string;
  onExportLogs: () => void;
  sessionDebugData?: any;
}

const APICallItem: React.FC<{ call: APICall; isExpanded: boolean; onToggle: () => void }> = ({ 
  call, 
  isExpanded, 
  onToggle 
}) => {
  const getStatusIcon = () => {
    switch (call.status) {
      case 'pending':
        return <RefreshCw className="w-4 h-4 text-yellow-500 animate-spin" />;
      case 'success':
        return <CheckCircle className="w-4 h-4 text-green-500" />;
      case 'error':
        return <XCircle className="w-4 h-4 text-red-500" />;
      default:
        return <Clock className="w-4 h-4 text-gray-400" />;
    }
  };

  const getStatusColor = () => {
    switch (call.status) {
      case 'pending': return 'border-l-yellow-500';
      case 'success': return 'border-l-green-500';
      case 'error': return 'border-l-red-500';
      default: return 'border-l-gray-300';
    }
  };

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text);
  };

  const formatJson = (data: any) => {
    if (!data) return 'N/A';
    return JSON.stringify(data, null, 2);
  };

  return (
    <div className={`border-l-4 ${getStatusColor()} bg-white border border-gray-200 rounded-r mb-2`}>
      <div 
        className="p-3 cursor-pointer hover:bg-gray-50"
        onClick={onToggle}
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-2">
            {getStatusIcon()}
            <span className="font-mono text-sm text-blue-600">{call.method}</span>
            <span className="font-mono text-sm text-gray-600 truncate">
              {call.url.replace(/^.*\/api\/v1/, '')}
            </span>
            {call.sessionId && (
              <span className="px-2 py-1 bg-blue-50 text-blue-600 text-xs rounded">
                {call.sessionId.substring(0, 8)}...
              </span>
            )}
          </div>
          
          <div className="flex items-center space-x-2 text-xs text-gray-500">
            <span>{call.timestamp.toLocaleTimeString()}</span>
            {call.responseTime && (
              <span className="bg-gray-100 px-2 py-1 rounded">
                {call.responseTime}ms
              </span>
            )}
            {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          </div>
        </div>
        
        {call.error && (
          <div className="mt-2 text-sm text-red-600 bg-red-50 p-2 rounded">
            {call.error}
          </div>
        )}
      </div>
      
      {isExpanded && (
        <div className="border-t border-gray-100 p-3 bg-gray-50">
          <div className="space-y-3">
            {/* Request Details */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <h5 className="text-sm font-semibold text-gray-700">Request</h5>
                <button 
                  onClick={() => copyToClipboard(formatJson(call.requestData))}
                  className="text-xs text-gray-500 hover:text-gray-700 flex items-center space-x-1"
                >
                  <Copy className="w-3 h-3" />
                  <span>Copy</span>
                </button>
              </div>
              <pre className="text-xs bg-white p-2 border rounded overflow-x-auto max-h-40">
                {formatJson(call.requestData)}
              </pre>
            </div>
            
            {/* Response Details */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <h5 className="text-sm font-semibold text-gray-700">Response</h5>
                <button 
                  onClick={() => copyToClipboard(formatJson(call.responseData))}
                  className="text-xs text-gray-500 hover:text-gray-700 flex items-center space-x-1"
                >
                  <Copy className="w-3 h-3" />
                  <span>Copy</span>
                </button>
              </div>
              <pre className="text-xs bg-white p-2 border rounded overflow-x-auto max-h-40">
                {formatJson(call.responseData)}
              </pre>
            </div>
            
            {/* Full URL */}
            <div>
              <h5 className="text-sm font-semibold text-gray-700 mb-2">Full URL</h5>
              <code className="text-xs bg-white p-2 border rounded block break-all">
                {call.url}
              </code>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export const DeveloperToolsPanel: React.FC<DeveloperToolsPanelProps> = ({
  isVisible,
  onToggle,
  apiCalls,
  onClearLogs,
  currentSessionId,
  onExportLogs,
  sessionDebugData
}) => {
  const [expandedCalls, setExpandedCalls] = useState<Set<string>>(new Set());
  const [filterByCurrentSession, setFilterByCurrentSession] = useState(false);
  const [showOnlyErrors, setShowOnlyErrors] = useState(false);

  const toggleCallExpanded = (callId: string) => {
    const newExpanded = new Set(expandedCalls);
    if (newExpanded.has(callId)) {
      newExpanded.delete(callId);
    } else {
      newExpanded.add(callId);
    }
    setExpandedCalls(newExpanded);
  };

  const filteredCalls = apiCalls.filter(call => {
    if (filterByCurrentSession && currentSessionId && call.sessionId !== currentSessionId) {
      return false;
    }
    if (showOnlyErrors && call.status !== 'error') {
      return false;
    }
    return true;
  });

  const getCallStats = () => {
    const total = apiCalls.length;
    const successful = apiCalls.filter(c => c.status === 'success').length;
    const errors = apiCalls.filter(c => c.status === 'error').length;
    const pending = apiCalls.filter(c => c.status === 'pending').length;
    
    return { total, successful, errors, pending };
  };

  const stats = getCallStats();

  if (!isVisible) {
    return (
      <button
        onClick={onToggle}
        className="fixed bottom-4 right-4 bg-gray-800 text-white p-3 rounded-full shadow-lg hover:bg-gray-700 z-50"
        title="Open Developer Tools"
      >
        <Code className="w-5 h-5" />
      </button>
    );
  }

  return (
    <div className="fixed bottom-0 right-0 w-full md:w-2/3 lg:w-1/2 h-96 bg-white border-t border-l border-gray-300 shadow-lg z-40 flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between p-3 border-b border-gray-200 bg-gray-50">
        <div className="flex items-center space-x-2">
          <Code className="w-4 h-4 text-gray-600" />
          <h3 className="text-sm font-semibold text-gray-800">Developer Tools</h3>
          {currentSessionId && (
            <span className="px-2 py-1 bg-blue-50 text-blue-600 text-xs rounded">
              {currentSessionId.substring(0, 8)}...
            </span>
          )}
        </div>
        
        <div className="flex items-center space-x-2">
          <div className="flex items-center space-x-4 text-xs text-gray-600">
            <span>Total: {stats.total}</span>
            <span className="text-green-600">✓ {stats.successful}</span>
            <span className="text-red-600">✗ {stats.errors}</span>
            {stats.pending > 0 && <span className="text-yellow-600">⏳ {stats.pending}</span>}
          </div>
          
          <button
            onClick={onToggle}
            className="p-1 hover:bg-gray-200 rounded"
            title="Close Developer Tools"
          >
            <EyeOff className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Controls */}
      <div className="p-3 border-b border-gray-200 bg-gray-50">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-4">
            <label className="flex items-center space-x-2 text-sm">
              <input
                type="checkbox"
                checked={filterByCurrentSession}
                onChange={(e) => setFilterByCurrentSession(e.target.checked)}
                disabled={!currentSessionId}
                className="rounded"
              />
              <span>Current session only</span>
            </label>
            
            <label className="flex items-center space-x-2 text-sm">
              <input
                type="checkbox"
                checked={showOnlyErrors}
                onChange={(e) => setShowOnlyErrors(e.target.checked)}
                className="rounded"
              />
              <span>Errors only</span>
            </label>
          </div>
          
          <div className="flex items-center space-x-2">
            <button
              onClick={onExportLogs}
              className="flex items-center space-x-1 px-2 py-1 text-xs bg-blue-50 text-blue-600 rounded hover:bg-blue-100"
            >
              <Download className="w-3 h-3" />
              <span>Export</span>
            </button>
            
            <button
              onClick={onClearLogs}
              className="flex items-center space-x-1 px-2 py-1 text-xs bg-red-50 text-red-600 rounded hover:bg-red-100"
            >
              <Trash2 className="w-3 h-3" />
              <span>Clear</span>
            </button>
          </div>
        </div>
      </div>

      {/* API Calls List */}
      <div className="flex-1 overflow-y-auto p-3">
        {filteredCalls.length === 0 ? (
          <div className="flex items-center justify-center h-full text-gray-500">
            <div className="text-center">
              <Code className="w-8 h-8 mx-auto mb-2 opacity-50" />
              <p className="text-sm">No API calls to display</p>
              {apiCalls.length > 0 && (
                <p className="text-xs mt-1">Try adjusting the filters</p>
              )}
            </div>
          </div>
        ) : (
          <div className="space-y-2">
            {filteredCalls
              .sort((a, b) => b.timestamp.getTime() - a.timestamp.getTime())
              .map(call => (
                <APICallItem
                  key={call.id}
                  call={call}
                  isExpanded={expandedCalls.has(call.id)}
                  onToggle={() => toggleCallExpanded(call.id)}
                />
              ))
            }
          </div>
        )}
      </div>

      {/* Session Debug Data */}
      {sessionDebugData && (
        <div className="border-t border-gray-200 p-3 bg-gray-50 max-h-32 overflow-y-auto">
          <h4 className="text-sm font-semibold text-gray-700 mb-2">Session Debug Data</h4>
          <pre className="text-xs font-mono text-gray-600 bg-white p-2 border rounded">
            {JSON.stringify(sessionDebugData, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
};