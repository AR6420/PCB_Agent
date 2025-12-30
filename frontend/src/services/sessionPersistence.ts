// Session Persistence Service
// Handles saving and restoring Connection Wizard session state to localStorage

interface SessionPersistenceData {
  sessionId: string;
  bomData: any[];
  connections: any[];
  projectName: string;
  mode: string;
  savedAt: Date;
  componentCount: number;
  connectionCount: number;
  userInteractions: any[];
  metadata: {
    [key: string]: any;
  };
}

interface SessionStorage {
  current: SessionPersistenceData | null;
  expired: SessionPersistenceData[];
  settings: {
    autoSave: boolean;
    maxExpiredSessions: number;
    retentionDays: number;
  };
}

class SessionPersistenceService {
  private readonly STORAGE_KEY = 'wizard_session_data';
  private readonly SETTINGS_KEY = 'wizard_session_settings';
  private readonly DEFAULT_SETTINGS = {
    autoSave: true,
    maxExpiredSessions: 5,
    retentionDays: 7
  };

  private autoSaveTimeout: NodeJS.Timeout | null = null;

  constructor() {
    this.cleanupExpiredSessions();
  }

  /**
   * Save current session data to localStorage
   */
  saveSession(data: {
    sessionId: string;
    bomData: any[];
    connections: any[];
    projectName: string;
    mode: string;
    userInteractions?: any[];
    metadata?: any;
  }): void {
    try {
      const storage = this.getStorage();
      
      const sessionData: SessionPersistenceData = {
        ...data,
        savedAt: new Date(),
        componentCount: data.bomData?.length || 0,
        connectionCount: data.connections?.length || 0,
        userInteractions: data.userInteractions || [],
        metadata: data.metadata || {}
      };

      storage.current = sessionData;
      
      localStorage.setItem(this.STORAGE_KEY, JSON.stringify(storage));
      
      console.log(`Session ${data.sessionId.substring(0, 8)}... saved with ${sessionData.componentCount} components and ${sessionData.connectionCount} connections`);
    } catch (error) {
      console.error('Failed to save session data:', error);
    }
  }

  /**
   * Auto-save session data with debouncing
   */
  autoSaveSession(data: {
    sessionId: string;
    bomData: any[];
    connections: any[];
    projectName: string;
    mode: string;
    userInteractions?: any[];
    metadata?: any;
  }): void {
    const settings = this.getSettings();
    if (!settings.autoSave) return;

    // Clear existing timeout
    if (this.autoSaveTimeout) {
      clearTimeout(this.autoSaveTimeout);
    }

    // Set new timeout for debounced save
    this.autoSaveTimeout = setTimeout(() => {
      this.saveSession(data);
    }, 2000); // Save after 2 seconds of inactivity
  }

  /**
   * Get current saved session data
   */
  getCurrentSession(): SessionPersistenceData | null {
    try {
      const storage = this.getStorage();
      return storage.current;
    } catch (error) {
      console.error('Failed to get current session:', error);
      return null;
    }
  }

  /**
   * Check if there's a saved session for recovery
   */
  hasRecoverableSession(): boolean {
    const current = this.getCurrentSession();
    return current !== null && this.isRecentSession(current);
  }

  /**
   * Get recovery data for the current session
   */
  getRecoveryData(): SessionPersistenceData | null {
    const current = this.getCurrentSession();
    if (!current || !this.isRecentSession(current)) {
      return null;
    }
    return current;
  }

  /**
   * Move current session to expired sessions list
   */
  expireCurrentSession(): void {
    try {
      const storage = this.getStorage();
      
      if (storage.current) {
        // Add current session to expired list
        storage.expired.unshift(storage.current);
        
        // Limit expired sessions
        if (storage.expired.length > storage.settings.maxExpiredSessions) {
          storage.expired = storage.expired.slice(0, storage.settings.maxExpiredSessions);
        }
        
        // Clear current session
        storage.current = null;
        
        localStorage.setItem(this.STORAGE_KEY, JSON.stringify(storage));
        console.log('Current session moved to expired sessions');
      }
    } catch (error) {
      console.error('Failed to expire current session:', error);
    }
  }

  /**
   * Clear current session data
   */
  clearCurrentSession(): void {
    try {
      const storage = this.getStorage();
      storage.current = null;
      localStorage.setItem(this.STORAGE_KEY, JSON.stringify(storage));
      console.log('Current session cleared');
    } catch (error) {
      console.error('Failed to clear current session:', error);
    }
  }

  /**
   * Clear all session data
   */
  clearAllSessions(): void {
    try {
      localStorage.removeItem(this.STORAGE_KEY);
      console.log('All session data cleared');
    } catch (error) {
      console.error('Failed to clear all sessions:', error);
    }
  }

  /**
   * Get expired sessions
   */
  getExpiredSessions(): SessionPersistenceData[] {
    try {
      const storage = this.getStorage();
      return storage.expired;
    } catch (error) {
      console.error('Failed to get expired sessions:', error);
      return [];
    }
  }

  /**
   * Get session storage settings
   */
  getSettings() {
    try {
      const stored = localStorage.getItem(this.SETTINGS_KEY);
      if (stored) {
        return { ...this.DEFAULT_SETTINGS, ...JSON.parse(stored) };
      }
    } catch (error) {
      console.error('Failed to get settings:', error);
    }
    return this.DEFAULT_SETTINGS;
  }

  /**
   * Update session storage settings
   */
  updateSettings(newSettings: Partial<typeof this.DEFAULT_SETTINGS>): void {
    try {
      const currentSettings = this.getSettings();
      const updatedSettings = { ...currentSettings, ...newSettings };
      localStorage.setItem(this.SETTINGS_KEY, JSON.stringify(updatedSettings));
      console.log('Session settings updated:', updatedSettings);
    } catch (error) {
      console.error('Failed to update settings:', error);
    }
  }

  /**
   * Export session data for debugging
   */
  exportSessionData(): string {
    try {
      const storage = this.getStorage();
      return JSON.stringify(storage, null, 2);
    } catch (error) {
      console.error('Failed to export session data:', error);
      return JSON.stringify({ error: 'Failed to export data' }, null, 2);
    }
  }

  /**
   * Import session data (for debugging/recovery)
   */
  importSessionData(jsonData: string): boolean {
    try {
      const data = JSON.parse(jsonData);
      localStorage.setItem(this.STORAGE_KEY, JSON.stringify(data));
      console.log('Session data imported successfully');
      return true;
    } catch (error) {
      console.error('Failed to import session data:', error);
      return false;
    }
  }

  /**
   * Get storage object with defaults
   */
  private getStorage(): SessionStorage {
    try {
      const stored = localStorage.getItem(this.STORAGE_KEY);
      if (stored) {
        const parsed = JSON.parse(stored);
        // Ensure structure is correct
        return {
          current: parsed.current || null,
          expired: Array.isArray(parsed.expired) ? parsed.expired : [],
          settings: { ...this.DEFAULT_SETTINGS, ...parsed.settings }
        };
      }
    } catch (error) {
      console.error('Failed to parse stored session data:', error);
    }

    // Return default structure
    return {
      current: null,
      expired: [],
      settings: this.DEFAULT_SETTINGS
    };
  }

  /**
   * Check if session is recent enough for recovery
   */
  private isRecentSession(session: SessionPersistenceData): boolean {
    const now = new Date();
    const savedAt = new Date(session.savedAt);
    const hoursSinceLastSave = (now.getTime() - savedAt.getTime()) / (1000 * 60 * 60);
    
    // Consider sessions recent if saved within last 24 hours
    return hoursSinceLastSave < 24;
  }

  /**
   * Clean up old expired sessions
   */
  private cleanupExpiredSessions(): void {
    try {
      const storage = this.getStorage();
      const now = new Date();
      const retentionMs = storage.settings.retentionDays * 24 * 60 * 60 * 1000;

      storage.expired = storage.expired.filter(session => {
        const age = now.getTime() - new Date(session.savedAt).getTime();
        return age < retentionMs;
      });

      localStorage.setItem(this.STORAGE_KEY, JSON.stringify(storage));
    } catch (error) {
      console.error('Failed to cleanup expired sessions:', error);
    }
  }

  /**
   * Get session statistics
   */
  getStatistics() {
    try {
      const storage = this.getStorage();
      const current = storage.current;
      const expired = storage.expired;

      return {
        hasCurrentSession: current !== null,
        hasRecoverableSession: current !== null && this.isRecentSession(current),
        currentSessionAge: current ? new Date().getTime() - new Date(current.savedAt).getTime() : null,
        expiredSessionsCount: expired.length,
        totalStorageSize: new Blob([localStorage.getItem(this.STORAGE_KEY) || '']).size,
        settings: storage.settings
      };
    } catch (error) {
      console.error('Failed to get statistics:', error);
      return null;
    }
  }
}

// Export singleton instance
export const sessionPersistence = new SessionPersistenceService();

// Export types for use in components
export type { SessionPersistenceData };

// Utility functions
export const formatSessionAge = (savedAt: Date): string => {
  const now = new Date();
  const diffMs = now.getTime() - savedAt.getTime();
  const diffMinutes = Math.floor(diffMs / (1000 * 60));
  const diffHours = Math.floor(diffMinutes / 60);
  const diffDays = Math.floor(diffHours / 24);

  if (diffDays > 0) {
    return `${diffDays}d ${diffHours % 24}h ago`;
  } else if (diffHours > 0) {
    return `${diffHours}h ${diffMinutes % 60}m ago`;
  } else {
    return `${diffMinutes}m ago`;
  }
};