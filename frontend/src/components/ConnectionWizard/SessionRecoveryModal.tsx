import React, { useState } from 'react';
import { AlertTriangle, RefreshCw, Save, X, Clock, Database, Zap } from 'lucide-react';
import { SessionRecoveryData } from './ConnectionWizard.types';

interface SessionRecoveryModalProps {
  isVisible: boolean;
  recoveryData: SessionRecoveryData | null;
  onRestore: (data: SessionRecoveryData) => Promise<void>;
  onCreateNew: () => Promise<void>;
  onDismiss: () => void;
  isLoading: boolean;
}

export const SessionRecoveryModal: React.FC<SessionRecoveryModalProps> = ({
  isVisible,
  recoveryData,
  onRestore,
  onCreateNew,
  onDismiss,
  isLoading
}) => {
  const [selectedOption, setSelectedOption] = useState<'restore' | 'new'>('restore');

  if (!isVisible || !recoveryData) return null;

  const formatTimeAgo = (date: Date) => {
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMinutes = Math.floor(diffMs / (1000 * 60));
    const diffHours = Math.floor(diffMinutes / 60);
    const diffDays = Math.floor(diffHours / 24);

    if (diffDays > 0) {
      return `${diffDays} day${diffDays > 1 ? 's' : ''} ago`;
    } else if (diffHours > 0) {
      return `${diffHours} hour${diffHours > 1 ? 's' : ''} ago`;
    } else if (diffMinutes > 0) {
      return `${diffMinutes} minute${diffMinutes > 1 ? 's' : ''} ago`;
    } else {
      return 'Just now';
    }
  };

  const handleRestore = () => {
    if (selectedOption === 'restore') {
      onRestore(recoveryData);
    } else {
      onCreateNew();
    }
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-lg shadow-xl max-w-md w-full">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-gray-200">
          <div className="flex items-center space-x-2">
            <AlertTriangle className="w-5 h-5 text-yellow-500" />
            <h3 className="text-lg font-semibold text-gray-900">Session Recovery</h3>
          </div>
          <button
            onClick={onDismiss}
            className="text-gray-400 hover:text-gray-600"
            disabled={isLoading}
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-4">
          <div className="mb-4">
            <p className="text-sm text-gray-600 mb-3">
              Your previous session has expired or been lost. We found saved data from your last session:
            </p>

            {/* Recovery Data Summary */}
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 mb-4">
              <h4 className="font-medium text-blue-900 mb-2">{recoveryData.projectName}</h4>
              <div className="grid grid-cols-2 gap-2 text-sm text-blue-800">
                <div className="flex items-center space-x-1">
                  <Database className="w-4 h-4" />
                  <span>{recoveryData.componentCount} components</span>
                </div>
                <div className="flex items-center space-x-1">
                  <Zap className="w-4 h-4" />
                  <span>{recoveryData.connectionCount} connections</span>
                </div>
                <div className="flex items-center space-x-1">
                  <Clock className="w-4 h-4" />
                  <span>Saved {formatTimeAgo(recoveryData.lastSavedAt)}</span>
                </div>
                <div>
                  <span className="capitalize">{recoveryData.mode.replace('_', ' ').toLowerCase()}</span>
                </div>
              </div>
            </div>
          </div>

          {/* Recovery Options */}
          <div className="space-y-3 mb-6">
            <label className="flex items-start space-x-3 p-3 border border-gray-200 rounded-lg cursor-pointer hover:bg-gray-50">
              <input
                type="radio"
                name="recoveryOption"
                value="restore"
                checked={selectedOption === 'restore'}
                onChange={(e) => setSelectedOption(e.target.value as 'restore')}
                className="mt-1"
              />
              <div className="flex-1">
                <div className="font-medium text-gray-900">Restore Previous Session</div>
                <div className="text-sm text-gray-600 mt-1">
                  Continue where you left off with all your components and connections intact.
                  This will create a new session with your saved data.
                </div>
                {recoveryData.connectionCount > 0 && (
                  <div className="text-xs text-green-600 mt-1">
                    ✓ Your {recoveryData.connectionCount} connection{recoveryData.connectionCount !== 1 ? 's' : ''} will be preserved
                  </div>
                )}
              </div>
            </label>

            <label className="flex items-start space-x-3 p-3 border border-gray-200 rounded-lg cursor-pointer hover:bg-gray-50">
              <input
                type="radio"
                name="recoveryOption"
                value="new"
                checked={selectedOption === 'new'}
                onChange={(e) => setSelectedOption(e.target.value as 'new')}
                className="mt-1"
              />
              <div className="flex-1">
                <div className="font-medium text-gray-900">Start Fresh</div>
                <div className="text-sm text-gray-600 mt-1">
                  Create a new session with the same components but no connections.
                  You'll need to redefine your connections.
                </div>
                <div className="text-xs text-yellow-600 mt-1">
                  ⚠ Your previous connections will be lost
                </div>
              </div>
            </label>
          </div>

          {/* Action Buttons */}
          <div className="flex space-x-3">
            <button
              onClick={handleRestore}
              disabled={isLoading}
              className="flex-1 flex items-center justify-center space-x-2 bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isLoading ? (
                <RefreshCw className="w-4 h-4 animate-spin" />
              ) : selectedOption === 'restore' ? (
                <Save className="w-4 h-4" />
              ) : (
                <RefreshCw className="w-4 h-4" />
              )}
              <span>
                {isLoading ? 'Processing...' : selectedOption === 'restore' ? 'Restore Session' : 'Create New Session'}
              </span>
            </button>
            
            <button
              onClick={onDismiss}
              disabled={isLoading}
              className="px-4 py-2 text-gray-600 border border-gray-300 rounded-lg hover:bg-gray-50 disabled:opacity-50"
            >
              Cancel
            </button>
          </div>
        </div>

        {/* Warning Footer */}
        <div className="bg-gray-50 px-4 py-3 border-t border-gray-200 rounded-b-lg">
          <div className="flex items-start space-x-2">
            <AlertTriangle className="w-4 h-4 text-yellow-500 mt-0.5 flex-shrink-0" />
            <p className="text-xs text-gray-600">
              Session data is automatically saved locally. If you don't restore this session, 
              the saved data will be cleared after 24 hours.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};