/**
 * Auto-Save Hook with Conflict Resolution
 * 
 * This hook provides automatic saving functionality for PCB changes:
 * - Saves changes every 30 seconds automatically
 * - Detects and resolves conflicts in collaborative editing
 * - Provides manual save and restore capabilities
 * - Tracks save status and handles errors gracefully
 * - Integrates with backup service for version history
 * - Optimizes network usage with change detection
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import axios from 'axios';
import { Netlist } from '../types/netlist';

interface AutoSaveConfig {
  interval: number; // milliseconds
  enabled: boolean;
  enableConflictResolution: boolean;
  maxRetries: number;
  retryDelay: number; // milliseconds
  apiUrl: string;
  projectId: string;
  userId?: string;
  sessionId?: string;
}

interface SaveStatus {
  status: 'idle' | 'saving' | 'saved' | 'error' | 'conflict';
  lastSaved?: Date;
  lastError?: string;
  saveCount: number;
  conflictInfo?: ConflictInfo;
  isManualSave?: boolean;
}

interface ConflictInfo {
  conflictId: string;
  conflictType: 'concurrent_edit' | 'version_mismatch' | 'data_corruption';
  description: string;
  conflictingBackups: string[];
  autoResolvable: boolean;
  resolutionStrategies: ConflictResolutionStrategy[];
}

interface ConflictResolutionStrategy {
  id: string;
  name: string;
  description: string;
  automatic: boolean;
  risk: 'low' | 'medium' | 'high';
}

interface BackupInfo {
  backupId: string;
  createdAt: string;
  description: string;
  backupType: 'auto_save' | 'manual' | 'milestone';
  fileSize: number;
  changes?: ChangesSummary;
}

interface ChangesSummary {
  componentsAdded: string[];
  componentsRemoved: string[];
  componentsModified: string[];
  netsAdded: string[];
  netsRemoved: string[];
  netsModified: string[];
  routingModified: boolean;
  designRulesModified: boolean;
}

interface AutoSaveData {
  netlist: Netlist;
  componentPositions?: Record<string, { x: number; y: number; rotation: number }>;
  layerSettings?: Record<string, any>;
  userPreferences?: Record<string, any>;
  routingResults?: any;
  timestamp: string;
  sessionId: string;
  version: number;
}

interface AutoSaveHookReturn {
  // Status
  saveStatus: SaveStatus;
  isAutoSaveEnabled: boolean;
  lastBackup?: BackupInfo;
  backupHistory: BackupInfo[];
  hasUnsavedChanges: boolean;
  
  // Control functions
  enableAutoSave: () => void;
  disableAutoSave: () => void;
  saveNow: () => Promise<boolean>;
  loadBackup: (backupId: string) => Promise<boolean>;
  
  // Conflict resolution
  resolveConflict: (strategy: string) => Promise<boolean>;
  dismissConflict: () => void;
  
  // Version history
  getBackupHistory: () => Promise<BackupInfo[]>;
  createMilestone: (description: string) => Promise<string | null>;
  
  // Change tracking
  markAsChanged: () => void;
  markAsSaved: () => void;
  getChangesSince: (backupId: string) => Promise<ChangesSummary | null>;
}

const DEFAULT_CONFIG: Partial<AutoSaveConfig> = {
  interval: 30000, // 30 seconds
  enabled: true,
  enableConflictResolution: true,
  maxRetries: 3,
  retryDelay: 2000, // 2 seconds
  apiUrl: process.env.REACT_APP_API_URL || 'http://localhost:3010'
};

export function useAutoSave(
  projectId: string,
  getCurrentData: () => AutoSaveData,
  onDataLoaded: (data: AutoSaveData) => void,
  config: Partial<AutoSaveConfig> = {}
): AutoSaveHookReturn {
  
  const fullConfig: AutoSaveConfig = {
    ...DEFAULT_CONFIG,
    ...config,
    projectId,
    sessionId: config.sessionId || `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
  } as AutoSaveConfig;
  
  // State
  const [saveStatus, setSaveStatus] = useState<SaveStatus>({
    status: 'idle',
    saveCount: 0
  });
  
  const [isAutoSaveEnabled, setIsAutoSaveEnabled] = useState(fullConfig.enabled);
  const [lastBackup, setLastBackup] = useState<BackupInfo | undefined>();
  const [backupHistory, setBackupHistory] = useState<BackupInfo[]>([]);
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
  
  // Refs for stable references
  const autoSaveIntervalRef = useRef<NodeJS.Timeout | null>(null);
  const lastSaveDataRef = useRef<string>('');
  const versionRef = useRef(1);
  const retryCountRef = useRef(0);
  const saveInProgressRef = useRef(false);
  
  // Generate session ID
  const sessionId = useRef(fullConfig.sessionId);
  
  // Utility functions
  const generateDataHash = useCallback((data: AutoSaveData): string => {
    // Create a hash of the essential data to detect changes
    const essentialData = {
      netlist: data.netlist,
      componentPositions: data.componentPositions,
      routingResults: data.routingResults
    };
    return btoa(JSON.stringify(essentialData));
  }, []);
  
  const hasDataChanged = useCallback((data: AutoSaveData): boolean => {
    const currentHash = generateDataHash(data);
    const hasChanged = currentHash !== lastSaveDataRef.current;
    return hasChanged;
  }, [generateDataHash]);
  
  // API functions
  const createBackup = useCallback(async (
    data: AutoSaveData, 
    backupType: 'auto_save' | 'manual' | 'milestone' = 'auto_save',
    description?: string
  ): Promise<string | null> => {
    try {
      const payload = {
        snapshot: {
          snapshot_id: `${sessionId.current}_${Date.now()}`,
          project_id: projectId,
          timestamp: new Date().toISOString(),
          netlist: data.netlist,
          routing_results: data.routingResults,
          component_positions: data.componentPositions,
          layer_settings: data.layerSettings,
          user_preferences: data.userPreferences,
          metadata: {
            version: versionRef.current,
            session_id: sessionId.current,
            auto_save: backupType === 'auto_save'
          }
        },
        backup_type: backupType,
        description: description || (backupType === 'auto_save' ? 'Automatic save' : 'Manual save'),
        created_by: fullConfig.userId,
        session_id: sessionId.current
      };
      
      const response = await axios.post(
        `${fullConfig.apiUrl}/api/v1/backup/create`,
        payload,
        {
          headers: {
            'Content-Type': 'application/json'
          },
          timeout: 30000 // 30 second timeout
        }
      );
      
      if (response.data?.backup_id) {
        versionRef.current++;
        return response.data.backup_id;
      }
      
      return null;
    } catch (error) {
      console.error('Failed to create backup:', error);
      throw error;
    }
  }, [projectId, fullConfig.apiUrl, fullConfig.userId]);
  
  const restoreBackup = useCallback(async (backupId: string): Promise<AutoSaveData | null> => {
    try {
      const response = await axios.get(
        `${fullConfig.apiUrl}/api/v1/backup/${backupId}/restore`,
        { timeout: 30000 }
      );
      
      if (response.data?.snapshot) {
        const snapshot = response.data.snapshot;
        return {
          netlist: snapshot.netlist,
          componentPositions: snapshot.component_positions,
          layerSettings: snapshot.layer_settings,
          userPreferences: snapshot.user_preferences,
          routingResults: snapshot.routing_results,
          timestamp: snapshot.timestamp,
          sessionId: snapshot.metadata?.session_id || sessionId.current,
          version: snapshot.metadata?.version || 1
        };
      }
      
      return null;
    } catch (error) {
      console.error('Failed to restore backup:', error);
      throw error;
    }
  }, [fullConfig.apiUrl]);
  
  const detectConflicts = useCallback(async (data: AutoSaveData): Promise<ConflictInfo[]> => {
    try {
      const response = await axios.post(
        `${fullConfig.apiUrl}/api/v1/backup/detect-conflicts`,
        {
          project_id: projectId,
          current_snapshot: {
            snapshot_id: `${sessionId.current}_${Date.now()}`,
            project_id: projectId,
            timestamp: new Date().toISOString(),
            netlist: data.netlist,
            session_id: sessionId.current
          }
        },
        { timeout: 15000 }
      );
      
      return response.data?.conflicts || [];
    } catch (error) {
      console.error('Failed to detect conflicts:', error);
      return [];
    }
  }, [projectId, fullConfig.apiUrl]);
  
  const resolveConflictAPI = useCallback(async (conflictId: string, strategy: string): Promise<boolean> => {
    try {
      const response = await axios.post(
        `${fullConfig.apiUrl}/api/v1/backup/resolve-conflict`,
        {
          conflict_id: conflictId,
          resolution_strategy: strategy
        },
        { timeout: 15000 }
      );
      
      return response.data?.success || false;
    } catch (error) {
      console.error('Failed to resolve conflict:', error);
      return false;
    }
  }, [fullConfig.apiUrl]);
  
  // Auto-save function
  const performAutoSave = useCallback(async (): Promise<boolean> => {
    if (saveInProgressRef.current) {
      return false;
    }
    
    try {
      saveInProgressRef.current = true;
      setSaveStatus(prev => ({ ...prev, status: 'saving' }));
      
      const currentData = getCurrentData();
      
      // Check if data has changed
      if (!hasDataChanged(currentData)) {
        setSaveStatus(prev => ({ 
          ...prev, 
          status: 'idle'
        }));
        return true;
      }
      
      // Check for conflicts if enabled
      if (fullConfig.enableConflictResolution) {
        const conflicts = await detectConflicts(currentData);
        if (conflicts.length > 0) {
          setSaveStatus(prev => ({
            ...prev,
            status: 'conflict',
            conflictInfo: conflicts[0]
          }));
          return false;
        }
      }
      
      // Create backup
      const backupId = await createBackup(currentData, 'auto_save');
      
      if (backupId) {
        // Update state
        const currentHash = generateDataHash(currentData);
        lastSaveDataRef.current = currentHash;
        
        const newBackupInfo: BackupInfo = {
          backupId,
          createdAt: new Date().toISOString(),
          description: 'Automatic save',
          backupType: 'auto_save',
          fileSize: JSON.stringify(currentData).length
        };
        
        setSaveStatus(prev => ({
          ...prev,
          status: 'saved',
          lastSaved: new Date(),
          saveCount: prev.saveCount + 1,
          lastError: undefined
        }));
        
        setLastBackup(newBackupInfo);
        setHasUnsavedChanges(false);
        retryCountRef.current = 0;
        
        return true;
      }
      
      return false;
      
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : 'Unknown error';
      
      setSaveStatus(prev => ({
        ...prev,
        status: 'error',
        lastError: errorMessage
      }));
      
      // Retry logic
      if (retryCountRef.current < fullConfig.maxRetries) {
        retryCountRef.current++;
        setTimeout(() => {
          performAutoSave();
        }, fullConfig.retryDelay * retryCountRef.current);
      }
      
      return false;
    } finally {
      saveInProgressRef.current = false;
    }
  }, [
    getCurrentData, 
    hasDataChanged, 
    detectConflicts, 
    createBackup, 
    generateDataHash,
    fullConfig.enableConflictResolution,
    fullConfig.maxRetries,
    fullConfig.retryDelay
  ]);
  
  // Manual save function
  const saveNow = useCallback(async (): Promise<boolean> => {
    setSaveStatus(prev => ({ ...prev, isManualSave: true }));
    const result = await performAutoSave();
    setSaveStatus(prev => ({ ...prev, isManualSave: false }));
    return result;
  }, [performAutoSave]);
  
  // Load backup function
  const loadBackup = useCallback(async (backupId: string): Promise<boolean> => {
    try {
      const data = await restoreBackup(backupId);
      if (data) {
        onDataLoaded(data);
        
        // Update local state
        const dataHash = generateDataHash(data);
        lastSaveDataRef.current = dataHash;
        versionRef.current = data.version;
        
        setSaveStatus(prev => ({
          ...prev,
          status: 'saved',
          lastSaved: new Date(data.timestamp)
        }));
        
        setHasUnsavedChanges(false);
        
        return true;
      }
      return false;
    } catch (error) {
      console.error('Failed to load backup:', error);
      setSaveStatus(prev => ({
        ...prev,
        status: 'error',
        lastError: error instanceof Error ? error.message : 'Failed to load backup'
      }));
      return false;
    }
  }, [restoreBackup, onDataLoaded, generateDataHash]);
  
  // Conflict resolution
  const resolveConflict = useCallback(async (strategy: string): Promise<boolean> => {
    const conflictInfo = saveStatus.conflictInfo;
    if (!conflictInfo) return false;
    
    try {
      const success = await resolveConflictAPI(conflictInfo.conflictId, strategy);
      
      if (success) {
        setSaveStatus(prev => ({
          ...prev,
          status: 'idle',
          conflictInfo: undefined
        }));
        
        // Retry auto-save after conflict resolution
        setTimeout(performAutoSave, 1000);
      }
      
      return success;
    } catch (error) {
      console.error('Failed to resolve conflict:', error);
      return false;
    }
  }, [saveStatus.conflictInfo, resolveConflictAPI, performAutoSave]);
  
  const dismissConflict = useCallback(() => {
    setSaveStatus(prev => ({
      ...prev,
      status: 'idle',
      conflictInfo: undefined
    }));
  }, []);
  
  // Get backup history
  const getBackupHistory = useCallback(async (): Promise<BackupInfo[]> => {
    try {
      const response = await axios.get(
        `${fullConfig.apiUrl}/api/v1/backup/project/${projectId}/history`,
        { timeout: 15000 }
      );
      
      const backups = response.data?.backups?.map((backup: any) => ({
        backupId: backup.backup_id,
        createdAt: backup.created_at,
        description: backup.description,
        backupType: backup.backup_type,
        fileSize: backup.file_size,
        changes: backup.changes_summary
      })) || [];
      
      setBackupHistory(backups);
      return backups;
    } catch (error) {
      console.error('Failed to get backup history:', error);
      return [];
    }
  }, [fullConfig.apiUrl, projectId]);
  
  // Create milestone
  const createMilestone = useCallback(async (description: string): Promise<string | null> => {
    try {
      const currentData = getCurrentData();
      const backupId = await createBackup(currentData, 'milestone', description);
      
      if (backupId) {
        // Refresh backup history
        await getBackupHistory();
      }
      
      return backupId;
    } catch (error) {
      console.error('Failed to create milestone:', error);
      return null;
    }
  }, [getCurrentData, createBackup, getBackupHistory]);
  
  // Get changes since backup
  const getChangesSince = useCallback(async (backupId: string): Promise<ChangesSummary | null> => {
    try {
      const response = await axios.get(
        `${fullConfig.apiUrl}/api/v1/backup/${backupId}/changes`,
        { timeout: 15000 }
      );
      
      return response.data?.changes || null;
    } catch (error) {
      console.error('Failed to get changes:', error);
      return null;
    }
  }, [fullConfig.apiUrl]);
  
  // Change tracking
  const markAsChanged = useCallback(() => {
    setHasUnsavedChanges(true);
  }, []);
  
  const markAsSaved = useCallback(() => {
    setHasUnsavedChanges(false);
  }, []);
  
  // Auto-save control
  const enableAutoSave = useCallback(() => {
    setIsAutoSaveEnabled(true);
  }, []);
  
  const disableAutoSave = useCallback(() => {
    setIsAutoSaveEnabled(false);
  }, []);
  
  // Set up auto-save interval
  useEffect(() => {
    if (isAutoSaveEnabled && fullConfig.interval > 0) {
      autoSaveIntervalRef.current = setInterval(() => {
        if (!saveInProgressRef.current) {
          performAutoSave();
        }
      }, fullConfig.interval);
      
      return () => {
        if (autoSaveIntervalRef.current) {
          clearInterval(autoSaveIntervalRef.current);
        }
      };
    }
  }, [isAutoSaveEnabled, fullConfig.interval, performAutoSave]);
  
  // Load initial backup history
  useEffect(() => {
    getBackupHistory();
  }, [getBackupHistory]);
  
  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (autoSaveIntervalRef.current) {
        clearInterval(autoSaveIntervalRef.current);
      }
    };
  }, []);
  
  // Monitor data changes
  useEffect(() => {
    const checkForChanges = () => {
      try {
        const currentData = getCurrentData();
        if (hasDataChanged(currentData)) {
          setHasUnsavedChanges(true);
        }
      } catch (error) {
        // Ignore errors when getting current data
      }
    };
    
    const changeCheckInterval = setInterval(checkForChanges, 5000); // Check every 5 seconds
    
    return () => clearInterval(changeCheckInterval);
  }, [getCurrentData, hasDataChanged]);
  
  return {
    // Status
    saveStatus,
    isAutoSaveEnabled,
    lastBackup,
    backupHistory,
    hasUnsavedChanges,
    
    // Control functions
    enableAutoSave,
    disableAutoSave,
    saveNow,
    loadBackup,
    
    // Conflict resolution
    resolveConflict,
    dismissConflict,
    
    // Version history
    getBackupHistory,
    createMilestone,
    
    // Change tracking
    markAsChanged,
    markAsSaved,
    getChangesSince
  };
}

export default useAutoSave;
export type { 
  AutoSaveConfig, 
  SaveStatus, 
  ConflictInfo, 
  BackupInfo, 
  ChangesSummary, 
  AutoSaveData,
  AutoSaveHookReturn 
};