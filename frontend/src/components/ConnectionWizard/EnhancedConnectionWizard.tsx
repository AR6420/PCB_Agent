import React from 'react';
import { EnhancedWizardProvider, useEnhancedWizard } from './EnhancedWizardContext';
import { SessionStatusDisplay } from './SessionStatusDisplay';
import { DeveloperToolsPanel } from './DeveloperToolsPanel';
import { SessionRecoveryModal } from './SessionRecoveryModal';
import { SessionFeedback } from './SessionFeedback';
import { WizardMode } from './ConnectionWizard.types';

interface EnhancedConnectionWizardProps {
  bomData: any[];
  projectName?: string;
  onWizardComplete?: (connections: any[], sessionId: string) => void;
  onSkipWizard?: () => void;
  enableDebugMode?: boolean;
}

const WizardContent: React.FC<{
  bomData: any[];
  projectName?: string;
  onWizardComplete?: (connections: any[], sessionId: string) => void;
  onSkipWizard?: () => void;
  enableDebugMode?: boolean;
}> = ({ bomData, projectName, onWizardComplete, onSkipWizard, enableDebugMode = true }) => {
  const {
    // Core state
    sessionId,
    mode,
    currentStep,
    components,
    connections,
    isLoading,
    error,
    
    // Session visualization
    sessionStatus,
    connectionStatus,
    lastRefreshTime,
    
    // Developer tools
    apiCalls,
    operations,
    developerToolsVisible,
    sessionDebugData,
    
    // Session recovery
    recoveryModalVisible,
    recoveryData,
    
    // UI state
    showSessionDebugInfo,
    isRefreshingSession,
    
    // Actions
    initializeWizard,
    refreshSession,
    toggleSessionDebugInfo,
    restoreSession,
    createNewSession,
    dismissRecoveryModal,
    toggleDeveloperTools,
    clearApiLogs,
    exportLogs,
    dismissOperation,
  } = useEnhancedWizard();

  // Handle wizard initialization
  const handleStartWizard = async (selectedMode: WizardMode) => {
    await initializeWizard(bomData, selectedMode, projectName);
  };

  // Handle session expiration warning
  const getSessionExpirationMinutes = (): number | undefined => {
    if (!sessionStatus || sessionStatus.debugMode) return undefined; // No expiration in debug mode
    
    const lastActivity = new Date(sessionStatus.lastActivity);
    const now = new Date();
    const hoursElapsed = (now.getTime() - lastActivity.getTime()) / (1000 * 60 * 60);
    const remainingHours = 24 - hoursElapsed; // 24 hour session timeout
    
    return Math.max(0, remainingHours * 60);
  };

  const sessionExpiresIn = getSessionExpirationMinutes();
  const isSessionAtRisk = sessionExpiresIn !== undefined && sessionExpiresIn < 60; // Less than 1 hour

  // If no session yet, show initialization UI
  if (!sessionId && !recoveryModalVisible) {
    return (
      <div className="max-w-4xl mx-auto p-6">
        <div className="bg-white rounded-lg shadow-sm border border-gray-200">
          <div className="p-6 border-b border-gray-100">
            <h2 className="text-xl font-semibold text-gray-900">Connection Wizard</h2>
            <p className="text-sm text-gray-600 mt-1">
              AI-assisted electrical connection definition for your PCB components
            </p>
          </div>
          
          <div className="p-6">
            <div className="grid md:grid-cols-2 gap-4 mb-6">
              <button
                onClick={() => handleStartWizard(WizardMode.AI_ASSISTED)}
                disabled={isLoading}
                className="p-4 border border-gray-200 rounded-lg hover:bg-blue-50 hover:border-blue-200 transition-colors"
              >
                <div className="text-lg font-medium text-gray-900 mb-2">🤖 AI Assisted</div>
                <div className="text-sm text-gray-600">
                  Full AI-powered connection suggestions with natural language processing
                </div>
              </button>

              <button
                onClick={onSkipWizard}
                disabled={isLoading}
                className="p-4 border border-gray-200 rounded-lg hover:bg-gray-50 hover:border-gray-300 transition-colors"
              >
                <div className="text-lg font-medium text-gray-900 mb-2">⏭️ Skip</div>
                <div className="text-sm text-gray-600">
                  Process components only, no connection definition
                </div>
              </button>
            </div>
            
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
              <h3 className="font-medium text-blue-900 mb-2">Project Summary</h3>
              <div className="text-sm text-blue-800">
                <p><strong>Components:</strong> {bomData.length}</p>
                <p><strong>Project:</strong> {projectName || 'Untitled Project'}</p>
              </div>
            </div>
          </div>
        </div>

        {/* Session Feedback - Show operations even during initialization */}
        <div className="mt-4">
          <SessionFeedback
            operations={operations}
            connectionStatus={connectionStatus}
            isSessionAtRisk={false}
            onDismissOperation={dismissOperation}
          />
        </div>

        {/* Developer Tools */}
        {enableDebugMode && (
          <DeveloperToolsPanel
            isVisible={developerToolsVisible}
            onToggle={toggleDeveloperTools}
            apiCalls={apiCalls}
            onClearLogs={clearApiLogs}
            onExportLogs={exportLogs}
            sessionDebugData={sessionDebugData}
          />
        )}
      </div>
    );
  }

  // Main wizard interface with session active
  return (
    <div className="max-w-6xl mx-auto p-6">
      {/* Session Status Display */}
      <SessionStatusDisplay
        sessionId={sessionId}
        status={sessionStatus}
        isRefreshing={isRefreshingSession}
        connectionStatus={connectionStatus}
        onRefreshSession={refreshSession}
        onToggleDebugInfo={toggleSessionDebugInfo}
        showDebugInfo={showSessionDebugInfo}
      />

      {/* Main Wizard Content */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="p-6 border-b border-gray-100">
          <h2 className="text-xl font-semibold text-gray-900">
            Connection Wizard - {mode?.replace('_', ' ').toUpperCase()}
          </h2>
          <p className="text-sm text-gray-600 mt-1">
            Session: {sessionId?.substring(0, 8)}... | Step: {currentStep}
          </p>
        </div>
        
        <div className="p-6">
          {error && (
            <div className="bg-red-50 border border-red-200 rounded-lg p-4 mb-4">
              <div className="text-red-800 font-medium">Error</div>
              <div className="text-red-700 text-sm mt-1">{error}</div>
            </div>
          )}
          
          {isLoading ? (
            <div className="flex items-center justify-center py-8">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
              <span className="ml-3 text-gray-600">Processing...</span>
            </div>
          ) : (
            <div>
              {/* Wizard step content would go here */}
              <div className="bg-gray-50 border border-gray-200 rounded-lg p-6 text-center">
                <h3 className="text-lg font-medium text-gray-900 mb-2">
                  Wizard Interface - {currentStep}
                </h3>
                <p className="text-gray-600 mb-4">
                  Components: {components.length} | Connections: {connections.length}
                </p>
                
                {/* Demo buttons */}
                <div className="flex justify-center space-x-4">
                  <button className="px-4 py-2 bg-blue-600 text-white rounded hover:bg-blue-700">
                    Add Connection
                  </button>
                  <button 
                    onClick={() => onWizardComplete?.(connections, sessionId!)}
                    className="px-4 py-2 bg-green-600 text-white rounded hover:bg-green-700"
                  >
                    Complete Wizard
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Session Feedback */}
      <div className="mt-4">
        <SessionFeedback
          operations={operations}
          connectionStatus={connectionStatus}
          isSessionAtRisk={isSessionAtRisk}
          sessionExpiresIn={sessionExpiresIn}
          onDismissOperation={dismissOperation}
        />
      </div>

      {/* Session Recovery Modal */}
      <SessionRecoveryModal
        isVisible={recoveryModalVisible}
        recoveryData={recoveryData}
        onRestore={restoreSession}
        onCreateNew={createNewSession}
        onDismiss={dismissRecoveryModal}
        isLoading={isLoading}
      />

      {/* Developer Tools Panel */}
      {enableDebugMode && (
        <DeveloperToolsPanel
          isVisible={developerToolsVisible}
          onToggle={toggleDeveloperTools}
          apiCalls={apiCalls}
          onClearLogs={clearApiLogs}
          currentSessionId={sessionId || undefined}
          onExportLogs={exportLogs}
          sessionDebugData={sessionDebugData}
        />
      )}
    </div>
  );
};

export const EnhancedConnectionWizard: React.FC<EnhancedConnectionWizardProps> = (props) => {
  return (
    <EnhancedWizardProvider>
      <WizardContent {...props} />
    </EnhancedWizardProvider>
  );
};