import { useState, useEffect, useCallback, useRef } from 'react';
import { v4 as uuidv4 } from 'uuid';

export interface CollaborationUser {
  user_id: string;
  username: string;
  email: string;
  role: 'owner' | 'editor' | 'viewer' | 'guest';
  color: string;
  cursor?: {
    x: number;
    y: number;
    layer_id?: number;
    tool?: string;
  };
  last_seen: number;
  is_active: boolean;
  current_tool?: string;
  locked_objects: string[];
}

export interface CollaborationEvent {
  event_type: string;
  user_id: string;
  session_id: string;
  timestamp: number;
  data: Record<string, any>;
  operation_id?: string;
}

export interface ChatMessage {
  id: string;
  user_id: string;
  username: string;
  message: string;
  timestamp: number;
  type?: 'message' | 'system' | 'notification';
}

export interface ComponentOperation {
  operation_type: string;
  component_id: string;
  previous_state?: Record<string, any>;
  new_state: Record<string, any>;
  timestamp: number;
  user_id: string;
  operation_id?: string;
}

export interface CollaborationConfig {
  apiUrl: string;
  wsUrl: string;
  userId: string;
  username: string;
  email: string;
  projectName: string;
  autoReconnect?: boolean;
  maxReconnectAttempts?: number;
  reconnectInterval?: number;
  cursorThrottleMs?: number;
}

export interface UseCollaborationReturn {
  // State
  isCollaborating: boolean;
  connectionStatus: 'connected' | 'disconnected' | 'connecting' | 'error';
  currentUser: CollaborationUser | null;
  collaborators: CollaborationUser[];
  sessionId: string | null;
  chatMessages: ChatMessage[];
  lockedObjects: Record<string, { user_id: string; username: string }>;
  conflicts: any[];
  
  // Actions
  startCollaboration: () => Promise<boolean>;
  stopCollaboration: () => void;
  inviteUser: (email: string, role: string) => Promise<boolean>;
  kickUser: (userId: string) => void;
  changeUserRole: (userId: string, role: string) => void;
  sendChatMessage: (message: string) => void;
  lockObject: (objectId: string) => Promise<boolean>;
  unlockObject: (objectId: string) => void;
  updateCursor: (x: number, y: number, layerId?: number, tool?: string) => void;
  sendComponentOperation: (operation: ComponentOperation) => void;
  
  // Event handlers
  onUserJoin: (callback: (user: CollaborationUser) => void) => void;
  onUserLeave: (callback: (userId: string) => void) => void;
  onCursorUpdate: (callback: (userId: string, cursor: any) => void) => void;
  onComponentChange: (callback: (operation: ComponentOperation) => void) => void;
  onConflictDetected: (callback: (conflict: any) => void) => void;
}

export const useCollaboration = (config: CollaborationConfig): UseCollaborationReturn => {
  // Core state
  const [isCollaborating, setIsCollaborating] = useState(false);
  const [connectionStatus, setConnectionStatus] = useState<'connected' | 'disconnected' | 'connecting' | 'error'>('disconnected');
  const [currentUser, setCurrentUser] = useState<CollaborationUser | null>(null);
  const [collaborators, setCollaborators] = useState<CollaborationUser[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [lockedObjects, setLockedObjects] = useState<Record<string, { user_id: string; username: string }>>({});
  const [conflicts, setConflicts] = useState<any[]>([]);
  
  // WebSocket and connection management
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const reconnectAttempts = useRef(0);
  const cursorThrottleRef = useRef<NodeJS.Timeout | null>(null);
  
  // Event callbacks
  const eventCallbacksRef = useRef<{
    userJoin: ((user: CollaborationUser) => void)[];
    userLeave: ((userId: string) => void)[];
    cursorUpdate: ((userId: string, cursor: any) => void)[];
    componentChange: ((operation: ComponentOperation) => void)[];
    conflictDetected: ((conflict: any) => void)[];
  }>({
    userJoin: [],
    userLeave: [],
    cursorUpdate: [],
    componentChange: [],
    conflictDetected: []
  });
  
  const maxReconnectAttempts = config.maxReconnectAttempts || 5;
  const reconnectInterval = config.reconnectInterval || 3000;
  const cursorThrottleMs = config.cursorThrottleMs || 100;

  // WebSocket connection management
  const connectWebSocket = useCallback(async (sessionId: string) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return true;
    }

    setConnectionStatus('connecting');
    
    try {
      const wsUrl = `${config.wsUrl}/collaboration/ws/${sessionId}?user_id=${config.userId}&username=${encodeURIComponent(config.username)}&email=${encodeURIComponent(config.email)}`;
      const ws = new WebSocket(wsUrl);
      
      ws.onopen = () => {
        console.log('Collaboration WebSocket connected');
        setConnectionStatus('connected');
        reconnectAttempts.current = 0;
        
        // Clear any existing reconnect timeout
        if (reconnectTimeoutRef.current) {
          clearTimeout(reconnectTimeoutRef.current);
          reconnectTimeoutRef.current = null;
        }
      };
      
      ws.onmessage = (event) => {
        try {
          const collaborationEvent: CollaborationEvent = JSON.parse(event.data);
          handleCollaborationEvent(collaborationEvent);
        } catch (error) {
          console.error('Error parsing collaboration message:', error);
        }
      };
      
      ws.onclose = (event) => {
        console.log('Collaboration WebSocket closed:', event.code, event.reason);
        setConnectionStatus('disconnected');
        
        // Attempt to reconnect if collaboration is still active
        if (isCollaborating && config.autoReconnect && reconnectAttempts.current < maxReconnectAttempts) {
          scheduleReconnect();
        }
      };
      
      ws.onerror = (error) => {
        console.error('Collaboration WebSocket error:', error);
        setConnectionStatus('error');
      };
      
      wsRef.current = ws;
      return true;
      
    } catch (error) {
      console.error('Failed to connect collaboration WebSocket:', error);
      setConnectionStatus('error');
      return false;
    }
  }, [config, isCollaborating, maxReconnectAttempts]);

  const scheduleReconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
    }
    
    reconnectAttempts.current += 1;
    const delay = reconnectInterval * Math.pow(2, Math.min(reconnectAttempts.current - 1, 3)); // Exponential backoff
    
    reconnectTimeoutRef.current = setTimeout(() => {
      if (isCollaborating && sessionId) {
        connectWebSocket(sessionId);
      }
    }, delay);
  }, [reconnectInterval, isCollaborating, sessionId, connectWebSocket]);

  const disconnectWebSocket = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }
    
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    
    setConnectionStatus('disconnected');
  }, []);

  // Event handling
  const handleCollaborationEvent = useCallback((event: CollaborationEvent) => {
    switch (event.event_type) {
      case 'user_join':
        const newUser: CollaborationUser = {
          user_id: event.user_id,
          username: event.data.username,
          email: event.data.email || '',
          role: event.data.role,
          color: event.data.color,
          last_seen: event.timestamp,
          is_active: true,
          current_tool: event.data.current_tool,
          locked_objects: []
        };
        
        setCollaborators(prev => {
          if (prev.find(u => u.user_id === event.user_id)) {
            return prev;
          }
          return [...prev, newUser];
        });
        
        eventCallbacksRef.current.userJoin.forEach(callback => callback(newUser));
        
        // Add system message
        setChatMessages(prev => [...prev, {
          id: uuidv4(),
          user_id: 'system',
          username: 'System',
          message: `${event.data.username} joined the session`,
          timestamp: event.timestamp,
          type: 'system'
        }]);
        break;
        
      case 'user_leave':
        setCollaborators(prev => prev.filter(u => u.user_id !== event.user_id));
        eventCallbacksRef.current.userLeave.forEach(callback => callback(event.user_id));
        
        // Add system message
        setChatMessages(prev => [...prev, {
          id: uuidv4(),
          user_id: 'system',
          username: 'System',
          message: `${event.data.username} left the session`,
          timestamp: event.timestamp,
          type: 'system'
        }]);
        break;
        
      case 'cursor_update':
        setCollaborators(prev => prev.map(user => 
          user.user_id === event.user_id 
            ? {
                ...user,
                cursor: {
                  x: event.data.x,
                  y: event.data.y,
                  layer_id: event.data.layer_id,
                  tool: event.data.tool
                },
                last_seen: event.timestamp
              }
            : user
        ));
        
        eventCallbacksRef.current.cursorUpdate.forEach(callback => 
          callback(event.user_id, event.data)
        );
        break;
        
      case 'component_move':
      case 'component_rotate':
      case 'component_delete':
      case 'component_add':
      case 'component_select':
        const operation: ComponentOperation = event.data.operation;
        eventCallbacksRef.current.componentChange.forEach(callback => callback(operation));
        break;
        
      case 'chat_message':
        const chatMessage: ChatMessage = {
          id: uuidv4(),
          user_id: event.user_id,
          username: event.data.username,
          message: event.data.message,
          timestamp: event.timestamp,
          type: 'message'
        };
        
        setChatMessages(prev => [...prev, chatMessage]);
        break;
        
      case 'operation_lock':
        setLockedObjects(prev => ({
          ...prev,
          [event.data.object_id]: {
            user_id: event.user_id,
            username: event.data.username
          }
        }));
        break;
        
      case 'operation_unlock':
        setLockedObjects(prev => {
          const newLocked = { ...prev };
          delete newLocked[event.data.object_id];
          return newLocked;
        });
        break;
        
      case 'conflict_detected':
        const conflict = {
          id: uuidv4(),
          type: event.data.conflict_type,
          operation: event.data.operation,
          message: event.data.message,
          timestamp: event.timestamp
        };
        
        setConflicts(prev => [...prev, conflict]);
        eventCallbacksRef.current.conflictDetected.forEach(callback => callback(conflict));
        
        // Auto-remove conflict after 10 seconds
        setTimeout(() => {
          setConflicts(prev => prev.filter(c => c.id !== conflict.id));
        }, 10000);
        break;
        
      case 'system_message':
        if (event.data.type === 'session_state') {
          // Initialize session state
          const users: CollaborationUser[] = event.data.users.map((user: any) => ({
            user_id: user.user_id,
            username: user.username,
            email: user.email || '',
            role: user.role,
            color: user.color,
            cursor: user.cursor,
            last_seen: user.last_seen || event.timestamp,
            is_active: user.is_active,
            current_tool: user.current_tool,
            locked_objects: user.locked_objects || []
          }));
          
          setCollaborators(users);
          
          // Set current user info
          setCurrentUser({
            user_id: event.data.your_user_id,
            username: config.username,
            email: config.email,
            role: 'editor', // Will be updated from session state
            color: event.data.your_color,
            last_seen: event.timestamp,
            is_active: true,
            current_tool: undefined,
            locked_objects: []
          });
          
          // Set locked objects
          const locks: Record<string, { user_id: string; username: string }> = {};
          event.data.locked_objects.forEach((lock: any) => {
            locks[lock.object_id] = {
              user_id: lock.user_id,
              username: lock.username
            };
          });
          setLockedObjects(locks);
        }
        break;
    }
  }, [config.username, config.email]);

  // Send message via WebSocket
  const sendMessage = useCallback((message: any) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message));
      return true;
    }
    return false;
  }, []);

  // Public API methods
  const startCollaboration = useCallback(async (): Promise<boolean> => {
    try {
      // Create collaboration session
      const response = await fetch(`${config.apiUrl}/api/v1/collaboration/create`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          project_name: config.projectName,
          owner_id: config.userId,
          owner_username: config.username,
          owner_email: config.email
        })
      });
      
      if (!response.ok) {
        throw new Error('Failed to create collaboration session');
      }
      
      const data = await response.json();
      const newSessionId = data.session_id;
      
      setSessionId(newSessionId);
      setIsCollaborating(true);
      
      // Connect WebSocket
      const connected = await connectWebSocket(newSessionId);
      
      if (connected) {
        // Add initial system message
        setChatMessages([{
          id: uuidv4(),
          user_id: 'system',
          username: 'System',
          message: 'Collaboration session started',
          timestamp: Date.now() / 1000,
          type: 'system'
        }]);
        
        return true;
      } else {
        setIsCollaborating(false);
        setSessionId(null);
        return false;
      }
      
    } catch (error) {
      console.error('Failed to start collaboration:', error);
      setIsCollaborating(false);
      setSessionId(null);
      return false;
    }
  }, [config, connectWebSocket]);

  const stopCollaboration = useCallback(() => {
    setIsCollaborating(false);
    disconnectWebSocket();
    setSessionId(null);
    setCurrentUser(null);
    setCollaborators([]);
    setChatMessages([]);
    setLockedObjects({});
    setConflicts([]);
  }, [disconnectWebSocket]);

  const inviteUser = useCallback(async (email: string, role: string): Promise<boolean> => {
    if (!sessionId) return false;
    
    try {
      const response = await fetch(`${config.apiUrl}/api/v1/collaboration/${sessionId}/invite`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ email, role })
      });
      
      return response.ok;
    } catch (error) {
      console.error('Failed to invite user:', error);
      return false;
    }
  }, [config.apiUrl, sessionId]);

  const kickUser = useCallback((userId: string) => {
    sendMessage({
      event_type: 'kick_user',
      data: { user_id: userId }
    });
  }, [sendMessage]);

  const changeUserRole = useCallback((userId: string, role: string) => {
    sendMessage({
      event_type: 'change_user_role',
      data: { user_id: userId, role }
    });
  }, [sendMessage]);

  const sendChatMessage = useCallback((message: string) => {
    sendMessage({
      event_type: 'chat_message',
      data: { message }
    });
  }, [sendMessage]);

  const lockObject = useCallback(async (objectId: string): Promise<boolean> => {
    const success = sendMessage({
      event_type: 'lock_object',
      data: { object_id: objectId }
    });
    
    if (success && currentUser) {
      // Optimistically update local state
      setCurrentUser(prev => prev ? {
        ...prev,
        locked_objects: [...prev.locked_objects, objectId]
      } : null);
    }
    
    return success;
  }, [sendMessage, currentUser]);

  const unlockObject = useCallback((objectId: string) => {
    const success = sendMessage({
      event_type: 'unlock_object',
      data: { object_id: objectId }
    });
    
    if (success && currentUser) {
      // Optimistically update local state
      setCurrentUser(prev => prev ? {
        ...prev,
        locked_objects: prev.locked_objects.filter(id => id !== objectId)
      } : null);
    }
  }, [sendMessage, currentUser]);

  const updateCursor = useCallback((x: number, y: number, layerId?: number, tool?: string) => {
    // Throttle cursor updates
    if (cursorThrottleRef.current) {
      clearTimeout(cursorThrottleRef.current);
    }
    
    cursorThrottleRef.current = setTimeout(() => {
      sendMessage({
        event_type: 'cursor_update',
        data: { x, y, layer_id: layerId, tool }
      });
    }, cursorThrottleMs);
  }, [sendMessage, cursorThrottleMs]);

  const sendComponentOperation = useCallback((operation: ComponentOperation) => {
    sendMessage({
      event_type: 'component_operation',
      data: operation
    });
  }, [sendMessage]);

  // Event callback registration
  const onUserJoin = useCallback((callback: (user: CollaborationUser) => void) => {
    eventCallbacksRef.current.userJoin.push(callback);
  }, []);

  const onUserLeave = useCallback((callback: (userId: string) => void) => {
    eventCallbacksRef.current.userLeave.push(callback);
  }, []);

  const onCursorUpdate = useCallback((callback: (userId: string, cursor: any) => void) => {
    eventCallbacksRef.current.cursorUpdate.push(callback);
  }, []);

  const onComponentChange = useCallback((callback: (operation: ComponentOperation) => void) => {
    eventCallbacksRef.current.componentChange.push(callback);
  }, []);

  const onConflictDetected = useCallback((callback: (conflict: any) => void) => {
    eventCallbacksRef.current.conflictDetected.push(callback);
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (cursorThrottleRef.current) {
        clearTimeout(cursorThrottleRef.current);
      }
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      disconnectWebSocket();
    };
  }, [disconnectWebSocket]);

  return {
    // State
    isCollaborating,
    connectionStatus,
    currentUser,
    collaborators,
    sessionId,
    chatMessages,
    lockedObjects,
    conflicts,
    
    // Actions
    startCollaboration,
    stopCollaboration,
    inviteUser,
    kickUser,
    changeUserRole,
    sendChatMessage,
    lockObject,
    unlockObject,
    updateCursor,
    sendComponentOperation,
    
    // Event handlers
    onUserJoin,
    onUserLeave,
    onCursorUpdate,
    onComponentChange,
    onConflictDetected
  };
};