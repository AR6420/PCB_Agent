import React, { useState, useCallback, useRef, useEffect } from 'react';
import {
  Users,
  MessageCircle,
  Eye,
  EyeOff,
  Lock,
  Unlock,
  Settings,
  UserPlus,
  LogOut,
  Send,
  AlertTriangle,
  CheckCircle,
  Clock,
  Wifi,
  WifiOff,
  Crown,
  Edit3,
  Mouse,
  Hand,
  Square,
  Circle,
  Move,
  RotateCw,
  Trash2,
  Copy,
  X
} from 'lucide-react';
import './CollaborationPanel.css';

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

export interface CollaborationPanelProps {
  isCollaborating: boolean;
  currentUser: CollaborationUser | null;
  collaborators: CollaborationUser[];
  sessionId: string | null;
  projectName: string;
  connectionStatus: 'connected' | 'disconnected' | 'connecting' | 'error';
  onStartCollaboration: () => void;
  onStopCollaboration: () => void;
  onInviteUser: (email: string, role: string) => void;
  onKickUser: (userId: string) => void;
  onChangeUserRole: (userId: string, role: string) => void;
  onSendChatMessage: (message: string) => void;
  onLockObject: (objectId: string) => void;
  onUnlockObject: (objectId: string) => void;
  onCursorUpdate: (x: number, y: number, layerId?: number, tool?: string) => void;
  chatMessages: ChatMessage[];
  lockedObjects: Record<string, { user_id: string; username: string }>;
  conflicts: any[];
  className?: string;
}

const CollaborationPanel: React.FC<CollaborationPanelProps> = ({
  isCollaborating,
  currentUser,
  collaborators,
  sessionId,
  projectName,
  connectionStatus,
  onStartCollaboration,
  onStopCollaboration,
  onInviteUser,
  onKickUser,
  onChangeUserRole,
  onSendChatMessage,
  onLockObject,
  onUnlockObject,
  chatMessages,
  lockedObjects,
  conflicts,
  className = ''
}) => {
  const [showUserList, setShowUserList] = useState(true);
  const [showChat, setShowChat] = useState(false);
  const [showInviteDialog, setShowInviteDialog] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [chatMessage, setChatMessage] = useState('');
  const [inviteEmail, setInviteEmail] = useState('');
  const [inviteRole, setInviteRole] = useState('editor');
  const [selectedUser, setSelectedUser] = useState<string | null>(null);
  
  const chatContainerRef = useRef<HTMLDivElement>(null);
  const chatInputRef = useRef<HTMLInputElement>(null);

  // Auto-scroll chat to bottom when new messages arrive
  useEffect(() => {
    if (chatContainerRef.current) {
      chatContainerRef.current.scrollTop = chatContainerRef.current.scrollHeight;
    }
  }, [chatMessages]);

  // Focus chat input when chat is opened
  useEffect(() => {
    if (showChat && chatInputRef.current) {
      chatInputRef.current.focus();
    }
  }, [showChat]);

  const handleSendMessage = useCallback(() => {
    if (chatMessage.trim()) {
      onSendChatMessage(chatMessage.trim());
      setChatMessage('');
    }
  }, [chatMessage, onSendChatMessage]);

  const handleInviteUser = useCallback(() => {
    if (inviteEmail.trim()) {
      onInviteUser(inviteEmail.trim(), inviteRole);
      setInviteEmail('');
      setShowInviteDialog(false);
    }
  }, [inviteEmail, inviteRole, onInviteUser]);

  const formatTime = useCallback((timestamp: number) => {
    const date = new Date(timestamp * 1000);
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }, []);

  const formatLastSeen = useCallback((timestamp: number) => {
    const now = Date.now() / 1000;
    const diff = now - timestamp;
    
    if (diff < 60) return 'Just now';
    if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
    if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
    return `${Math.floor(diff / 86400)}d ago`;
  }, []);

  const getUserRoleIcon = useCallback((role: string) => {
    switch (role) {
      case 'owner': return <Crown size={12} className="role-icon owner" />;
      case 'editor': return <Edit3 size={12} className="role-icon editor" />;
      case 'viewer': return <Eye size={12} className="role-icon viewer" />;
      default: return <Users size={12} className="role-icon guest" />;
    }
  }, []);

  const getToolIcon = useCallback((tool?: string) => {
    switch (tool) {
      case 'select': return <Mouse size={12} />;
      case 'move': return <Move size={12} />;
      case 'rotate': return <RotateCw size={12} />;
      case 'draw': return <Edit3 size={12} />;
      case 'rectangle': return <Square size={12} />;
      case 'circle': return <Circle size={12} />;
      case 'hand': return <Hand size={12} />;
      default: return <Mouse size={12} />;
    }
  }, []);

  const getConnectionStatusIcon = useCallback(() => {
    switch (connectionStatus) {
      case 'connected': return <Wifi size={14} className="status-connected" />;
      case 'connecting': return <Clock size={14} className="status-connecting" />;
      case 'error': return <AlertTriangle size={14} className="status-error" />;
      default: return <WifiOff size={14} className="status-disconnected" />;
    }
  }, [connectionStatus]);

  const getConnectionStatusText = useCallback(() => {
    switch (connectionStatus) {
      case 'connected': return 'Connected';
      case 'connecting': return 'Connecting...';
      case 'error': return 'Connection Error';
      default: return 'Disconnected';
    }
  }, [connectionStatus]);

  // Render cursor overlay for other users
  const renderUserCursors = useCallback(() => {
    return collaborators
      .filter(user => user.cursor && user.user_id !== currentUser?.user_id)
      .map(user => (
        <div
          key={`cursor-${user.user_id}`}
          className="user-cursor"
          style={{
            position: 'absolute',
            left: user.cursor!.x,
            top: user.cursor!.y,
            pointerEvents: 'none',
            zIndex: 10000,
            transform: 'translate(-50%, -50%)'
          }}
        >
          <div
            className="cursor-pointer"
            style={{ 
              backgroundColor: user.color,
              boxShadow: `0 0 0 2px ${user.color}40`
            }}
          />
          <div
            className="cursor-label"
            style={{ backgroundColor: user.color }}
          >
            <span className="cursor-username">{user.username}</span>
            {user.current_tool && (
              <span className="cursor-tool">
                {getToolIcon(user.current_tool)}
              </span>
            )}
          </div>
        </div>
      ));
  }, [collaborators, currentUser, getToolIcon]);

  if (!isCollaborating) {
    return (
      <div className={`collaboration-panel not-collaborating ${className}`}>
        <div className="collaboration-header">
          <div className="header-title">
            <Users size={16} />
            <span>Collaboration</span>
          </div>
        </div>
        
        <div className="collaboration-content">
          <div className="start-collaboration">
            <div className="start-icon">
              <Users size={48} />
            </div>
            <h3>Start Collaborating</h3>
            <p>Enable real-time collaboration to work on this PCB with your team members.</p>
            <button
              onClick={onStartCollaboration}
              className="btn-primary start-btn"
            >
              <UserPlus size={16} />
              Start Collaboration
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <>
      {/* User cursors overlay */}
      {renderUserCursors()}
      
      <div className={`collaboration-panel collaborating ${className}`}>
        <div className="collaboration-header">
          <div className="header-title">
            <Users size={16} />
            <span>Collaboration</span>
            <div className="connection-status">
              {getConnectionStatusIcon()}
              <span className="status-text">{getConnectionStatusText()}</span>
            </div>
          </div>
          
          <div className="header-actions">
            <button
              onClick={() => setShowChat(!showChat)}
              className={`action-btn ${showChat ? 'active' : ''}`}
              title="Toggle Chat"
            >
              <MessageCircle size={14} />
              {chatMessages.filter(m => m.type !== 'system').length > 0 && (
                <span className="message-count">
                  {chatMessages.filter(m => m.type !== 'system').length}
                </span>
              )}
            </button>
            
            <button
              onClick={() => setShowSettings(!showSettings)}
              className={`action-btn ${showSettings ? 'active' : ''}`}
              title="Collaboration Settings"
            >
              <Settings size={14} />
            </button>
            
            <button
              onClick={onStopCollaboration}
              className="action-btn stop-btn"
              title="Stop Collaboration"
            >
              <LogOut size={14} />
            </button>
          </div>
        </div>

        <div className="collaboration-content">
          {/* Session Info */}
          <div className="session-info">
            <div className="session-details">
              <div className="project-name">{projectName}</div>
              <div className="session-id">Session: {sessionId}</div>
            </div>
            <div className="user-count">
              {collaborators.length + (currentUser ? 1 : 0)} user{collaborators.length > 0 ? 's' : ''}
            </div>
          </div>

          {/* Conflicts Alert */}
          {conflicts.length > 0 && (
            <div className="conflicts-alert">
              <AlertTriangle size={14} />
              <span>{conflicts.length} conflict{conflicts.length > 1 ? 's' : ''} detected</span>
            </div>
          )}

          {/* User List */}
          {showUserList && (
            <div className="users-section">
              <div className="section-header">
                <span>Users ({collaborators.length + (currentUser ? 1 : 0)})</span>
                <button
                  onClick={() => setShowInviteDialog(true)}
                  className="invite-btn"
                  title="Invite User"
                >
                  <UserPlus size={12} />
                </button>
              </div>
              
              <div className="users-list">
                {/* Current User */}
                {currentUser && (
                  <div className="user-item current-user">
                    <div
                      className="user-avatar"
                      style={{ backgroundColor: currentUser.color }}
                    >
                      {currentUser.username.charAt(0).toUpperCase()}
                    </div>
                    <div className="user-info">
                      <div className="user-name">
                        {currentUser.username} (You)
                        {getUserRoleIcon(currentUser.role)}
                      </div>
                      <div className="user-status">
                        <CheckCircle size={10} className="status-online" />
                        Active
                        {currentUser.current_tool && (
                          <span className="user-tool">
                            {getToolIcon(currentUser.current_tool)}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="user-actions">
                      {Object.values(lockedObjects).filter(lock => lock.user_id === currentUser.user_id).length > 0 && (
                        <span className="lock-count" title="Locked Objects">
                          <Lock size={10} />
                          {Object.values(lockedObjects).filter(lock => lock.user_id === currentUser.user_id).length}
                        </span>
                      )}
                    </div>
                  </div>
                )}

                {/* Other Users */}
                {collaborators.map(user => (
                  <div
                    key={user.user_id}
                    className={`user-item ${selectedUser === user.user_id ? 'selected' : ''}`}
                    onClick={() => setSelectedUser(selectedUser === user.user_id ? null : user.user_id)}
                  >
                    <div
                      className="user-avatar"
                      style={{ backgroundColor: user.color }}
                    >
                      {user.username.charAt(0).toUpperCase()}
                    </div>
                    <div className="user-info">
                      <div className="user-name">
                        {user.username}
                        {getUserRoleIcon(user.role)}
                      </div>
                      <div className="user-status">
                        {user.is_active ? (
                          <>
                            <CheckCircle size={10} className="status-online" />
                            Active
                          </>
                        ) : (
                          <>
                            <Clock size={10} className="status-away" />
                            {formatLastSeen(user.last_seen)}
                          </>
                        )}
                        {user.current_tool && (
                          <span className="user-tool">
                            {getToolIcon(user.current_tool)}
                          </span>
                        )}
                      </div>
                    </div>
                    <div className="user-actions">
                      {user.locked_objects.length > 0 && (
                        <span className="lock-count" title="Locked Objects">
                          <Lock size={10} />
                          {user.locked_objects.length}
                        </span>
                      )}
                      {currentUser?.role === 'owner' && user.role !== 'owner' && (
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            onKickUser(user.user_id);
                          }}
                          className="action-btn remove-user"
                          title="Remove User"
                        >
                          <X size={10} />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Chat */}
          {showChat && (
            <div className="chat-section">
              <div className="section-header">
                <span>Chat</span>
                <button
                  onClick={() => setShowChat(false)}
                  className="close-btn"
                >
                  <X size={12} />
                </button>
              </div>
              
              <div className="chat-messages" ref={chatContainerRef}>
                {chatMessages.map(message => (
                  <div
                    key={message.id}
                    className={`chat-message ${message.type || 'message'} ${
                      message.user_id === currentUser?.user_id ? 'own' : ''
                    }`}
                  >
                    {message.type === 'system' ? (
                      <div className="system-message">
                        <span className="message-text">{message.message}</span>
                        <span className="message-time">{formatTime(message.timestamp)}</span>
                      </div>
                    ) : (
                      <div className="user-message">
                        <div className="message-header">
                          <span className="message-author">{message.username}</span>
                          <span className="message-time">{formatTime(message.timestamp)}</span>
                        </div>
                        <div className="message-text">{message.message}</div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
              
              <div className="chat-input">
                <input
                  ref={chatInputRef}
                  type="text"
                  value={chatMessage}
                  onChange={(e) => setChatMessage(e.target.value)}
                  onKeyPress={(e) => e.key === 'Enter' && handleSendMessage()}
                  placeholder="Type a message..."
                  disabled={connectionStatus !== 'connected'}
                />
                <button
                  onClick={handleSendMessage}
                  disabled={!chatMessage.trim() || connectionStatus !== 'connected'}
                  className="send-btn"
                >
                  <Send size={14} />
                </button>
              </div>
            </div>
          )}

          {/* Locked Objects */}
          {Object.keys(lockedObjects).length > 0 && (
            <div className="locked-objects-section">
              <div className="section-header">
                <span>Locked Objects ({Object.keys(lockedObjects).length})</span>
              </div>
              <div className="locked-objects-list">
                {Object.entries(lockedObjects).map(([objectId, lock]) => (
                  <div key={objectId} className="locked-object-item">
                    <Lock size={12} />
                    <span className="object-id">{objectId}</span>
                    <span className="locked-by">by {lock.username}</span>
                    {lock.user_id === currentUser?.user_id && (
                      <button
                        onClick={() => onUnlockObject(objectId)}
                        className="unlock-btn"
                        title="Unlock Object"
                      >
                        <Unlock size={10} />
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Invite User Dialog */}
        {showInviteDialog && (
          <div className="dialog-overlay">
            <div className="dialog">
              <div className="dialog-header">
                <h4>Invite User</h4>
                <button onClick={() => setShowInviteDialog(false)}>
                  <X size={16} />
                </button>
              </div>
              <div className="dialog-content">
                <div className="form-group">
                  <label>Email Address</label>
                  <input
                    type="email"
                    value={inviteEmail}
                    onChange={(e) => setInviteEmail(e.target.value)}
                    placeholder="user@example.com"
                    autoFocus
                  />
                </div>
                <div className="form-group">
                  <label>Role</label>
                  <select
                    value={inviteRole}
                    onChange={(e) => setInviteRole(e.target.value)}
                  >
                    <option value="viewer">Viewer</option>
                    <option value="editor">Editor</option>
                    {currentUser?.role === 'owner' && (
                      <option value="editor">Editor</option>
                    )}
                  </select>
                </div>
              </div>
              <div className="dialog-actions">
                <button
                  onClick={() => setShowInviteDialog(false)}
                  className="btn-secondary"
                >
                  Cancel
                </button>
                <button
                  onClick={handleInviteUser}
                  disabled={!inviteEmail.trim()}
                  className="btn-primary"
                >
                  Send Invite
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Settings Dialog */}
        {showSettings && (
          <div className="dialog-overlay">
            <div className="dialog">
              <div className="dialog-header">
                <h4>Collaboration Settings</h4>
                <button onClick={() => setShowSettings(false)}>
                  <X size={16} />
                </button>
              </div>
              <div className="dialog-content">
                <div className="settings-section">
                  <h5>Session Information</h5>
                  <div className="setting-item">
                    <label>Session ID:</label>
                    <span className="setting-value">{sessionId}</span>
                  </div>
                  <div className="setting-item">
                    <label>Project:</label>
                    <span className="setting-value">{projectName}</span>
                  </div>
                  <div className="setting-item">
                    <label>Your Role:</label>
                    <span className="setting-value">{currentUser?.role}</span>
                  </div>
                </div>
                
                <div className="settings-section">
                  <h5>Preferences</h5>
                  <div className="setting-item">
                    <label>
                      <input type="checkbox" defaultChecked />
                      Show user cursors
                    </label>
                  </div>
                  <div className="setting-item">
                    <label>
                      <input type="checkbox" defaultChecked />
                      Show chat notifications
                    </label>
                  </div>
                  <div className="setting-item">
                    <label>
                      <input type="checkbox" defaultChecked />
                      Auto-lock objects on edit
                    </label>
                  </div>
                </div>
              </div>
              <div className="dialog-actions">
                <button
                  onClick={() => setShowSettings(false)}
                  className="btn-primary"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </>
  );
};

export default CollaborationPanel;