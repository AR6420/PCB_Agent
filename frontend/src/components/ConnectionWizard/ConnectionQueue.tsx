/**
 * Connection Queue - Connection List Management Component
 * 
 * Displays and manages a queue of user-entered connections with
 * edit/delete capabilities and status indicators.
 */

import React, { useState, useCallback } from 'react';
import styles from './ConnectionWizard.module.css';

export interface ConnectionQueueItem {
  id: string;
  description: string;
  status: 'valid' | 'invalid' | 'pending';
  parsedConnection?: any;
  originalText: string;
  createdAt: Date;
  validationErrors?: string[];
  orderIndex: number;
}

interface ConnectionQueueProps {
  connections: ConnectionQueueItem[];
  onEdit: (id: string, newText: string) => void;
  onDelete: (id: string) => void;
  onReorder?: (oldIndex: number, newIndex: number) => void;
  className?: string;
  maxDisplayItems?: number;
}

interface EditModalProps {
  item: ConnectionQueueItem;
  onSave: (newText: string) => void;
  onCancel: () => void;
}

const EditModal: React.FC<EditModalProps> = ({ item, onSave, onCancel }) => {
  const [editText, setEditText] = useState(item.originalText);

  const handleSave = () => {
    if (editText.trim()) {
      onSave(editText.trim());
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      handleSave();
    } else if (e.key === 'Escape') {
      e.preventDefault();
      onCancel();
    }
  };

  return (
    <div className={styles.editModal}>
      <div className={styles.editModalContent}>
        <div className={styles.editModalHeader}>
          <h4>✏️ Edit Connection</h4>
          <button onClick={onCancel} className={styles.closeButton}>×</button>
        </div>
        
        <div className={styles.editModalBody}>
          <textarea
            value={editText}
            onChange={(e) => setEditText(e.target.value)}
            onKeyDown={handleKeyDown}
            className={styles.editTextarea}
            rows={3}
            placeholder="Enter connection description..."
            autoFocus
          />
        </div>
        
        <div className={styles.editModalFooter}>
          <button 
            onClick={onCancel}
            className={styles.cancelButton}
          >
            Cancel
          </button>
          <button 
            onClick={handleSave}
            disabled={!editText.trim()}
            className={styles.saveButton}
          >
            Save
          </button>
        </div>
      </div>
    </div>
  );
};

const ConnectionQueue: React.FC<ConnectionQueueProps> = ({
  connections,
  onEdit,
  onDelete,
  onReorder,
  className,
  maxDisplayItems = 50
}) => {
  const [editingItem, setEditingItem] = useState<ConnectionQueueItem | null>(null);
  const [expandedView, setExpandedView] = useState(false);

  const sortedConnections = [...connections].sort((a, b) => a.orderIndex - b.orderIndex);
  const displayConnections = expandedView ? sortedConnections : sortedConnections.slice(0, maxDisplayItems);
  
  const validCount = connections.filter(c => c.status === 'valid').length;
  const invalidCount = connections.filter(c => c.status === 'invalid').length;
  const pendingCount = connections.filter(c => c.status === 'pending').length;

  const handleEdit = useCallback((item: ConnectionQueueItem) => {
    setEditingItem(item);
  }, []);

  const handleSaveEdit = useCallback((newText: string) => {
    if (editingItem) {
      onEdit(editingItem.id, newText);
      setEditingItem(null);
    }
  }, [editingItem, onEdit]);

  const handleCancelEdit = useCallback(() => {
    setEditingItem(null);
  }, []);

  const handleDelete = useCallback((id: string) => {
    if (window.confirm('Are you sure you want to delete this connection?')) {
      onDelete(id);
    }
  }, [onDelete]);

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'valid': return '✅';
      case 'invalid': return '❌';
      case 'pending': return '⏳';
      default: return '❓';
    }
  };

  const getStatusText = (status: string) => {
    switch (status) {
      case 'valid': return 'Valid';
      case 'invalid': return 'Invalid';
      case 'pending': return 'Processing';
      default: return 'Unknown';
    }
  };

  if (connections.length === 0) {
    return (
      <div className={`${styles.connectionQueue} ${styles.emptyQueue} ${className || ''}`}>
        <div className={styles.emptyQueueContent}>
          <div className={styles.emptyIcon}>📋</div>
          <h3>Connection Queue Empty</h3>
          <p>Enter connections in the input area above and click "ADD" to get started.</p>
          
          <div className={styles.exampleConnections}>
            <h4>Example connections:</h4>
            <ul>
              <li>"Connect LED D1 to pin 5"</li>
              <li>"Connect R1 to VCC"</li>
              <li>"Connect C1 between VCC and GND"</li>
            </ul>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className={`${styles.connectionQueue} ${className || ''}`}>
      <div className={styles.queueHeader}>
        <h4>🔗 Connection Queue ({connections.length} connection{connections.length !== 1 ? 's' : ''})</h4>
        
        <div className={styles.queueStats}>
          {validCount > 0 && (
            <span className={styles.statValid}>✅ {validCount}</span>
          )}
          {invalidCount > 0 && (
            <span className={styles.statInvalid}>❌ {invalidCount}</span>
          )}
          {pendingCount > 0 && (
            <span className={styles.statPending}>⏳ {pendingCount}</span>
          )}
        </div>
        
        {connections.length > maxDisplayItems && (
          <button
            onClick={() => setExpandedView(!expandedView)}
            className={styles.expandButton}
          >
            {expandedView ? 'Show Less' : `Show All (${connections.length})`}
          </button>
        )}
      </div>

      <div className={styles.queueList}>
        {displayConnections.map((item, index) => (
          <div
            key={item.id}
            className={`${styles.queueItem} ${styles[item.status]}`}
          >
            <div className={styles.itemContent}>
              <div className={styles.itemHeader}>
                <span className={styles.itemNumber}>
                  {item.orderIndex + 1}.
                </span>
                <span className={styles.itemStatus}>
                  {getStatusIcon(item.status)}
                </span>
                <span className={styles.itemStatusText}>
                  {getStatusText(item.status)}
                </span>
              </div>
              
              <div className={styles.itemDescription}>
                <strong>User's {item.orderIndex + 1}${getOrdinalSuffix(item.orderIndex + 1)} Request:</strong> {item.description}
              </div>
              
              {item.validationErrors && item.validationErrors.length > 0 && (
                <div className={styles.itemErrors}>
                  <div className={styles.errorHeader}>⚠️ Issues:</div>
                  <ul className={styles.errorList}>
                    {item.validationErrors.map((error, errorIndex) => (
                      <li key={errorIndex} className={styles.errorItem}>{error}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            <div className={styles.itemActions}>
              <button
                onClick={() => handleEdit(item)}
                className={styles.editButton}
                title="Edit connection"
              >
                Edit
              </button>
              <button
                onClick={() => handleDelete(item.id)}
                className={styles.deleteButton}
                title="Delete connection"
              >
                Delete
              </button>
            </div>
          </div>
        ))}
      </div>

      {connections.length > maxDisplayItems && !expandedView && (
        <div className={styles.queueFooter}>
          <span className={styles.hiddenItemsNote}>
            ... and {connections.length - maxDisplayItems} more connection{connections.length - maxDisplayItems !== 1 ? 's' : ''}
          </span>
        </div>
      )}

      {editingItem && (
        <EditModal
          item={editingItem}
          onSave={handleSaveEdit}
          onCancel={handleCancelEdit}
        />
      )}
    </div>
  );
};

// Helper function for ordinal suffixes
function getOrdinalSuffix(num: number): string {
  const lastDigit = num % 10;
  const lastTwoDigits = num % 100;
  
  if (lastTwoDigits >= 11 && lastTwoDigits <= 13) {
    return 'th';
  }
  
  switch (lastDigit) {
    case 1: return 'st';
    case 2: return 'nd';
    case 3: return 'rd';
    default: return 'th';
  }
}

export default ConnectionQueue;