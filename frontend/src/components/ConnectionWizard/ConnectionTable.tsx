/**
 * Connection Table - Structured Connection Management
 * 
 * Comprehensive table component for viewing, editing, and managing electrical
 * connections with sorting, filtering, bulk operations, and validation indicators.
 */

import React, { useState, useMemo, useCallback, useRef, useEffect } from 'react';
import {
  Connection,
  ComponentData,
  ComponentPin,
  ValidationIssue,
  ConnectionCategory,
  ValidationSeverity
} from './ConnectionWizard.types';
import { useWizard } from './WizardContext';
import styles from './ConnectionWizard.module.css';

interface ConnectionTableProps {
  connections: Connection[];
  components: ComponentData[];
  onConnectionEdit: (connection: Connection, index: number) => void;
  onConnectionDelete: (index: number) => void;
  onConnectionCreate: (connection: Connection) => void;
  onBulkDelete: (indices: number[]) => void;
  onBulkEdit: (indices: number[], changes: Partial<Connection>) => void;
  validationResults?: ValidationIssue[];
  className?: string;
  readonly?: boolean;
}

interface TableColumn {
  key: keyof Connection | 'fromComponent' | 'toComponents' | 'status' | 'actions';
  label: string;
  width: number;
  sortable: boolean;
  resizable: boolean;
  type?: 'text' | 'select' | 'multiselect' | 'status' | 'actions';
}

interface SortConfig {
  key: string;
  direction: 'asc' | 'desc';
}

interface FilterConfig {
  component: string;
  netName: string;
  status: 'all' | 'valid' | 'warning' | 'error';
  category: ConnectionCategory | 'all';
  searchTerm: string;
}

interface GroupConfig {
  groupBy: 'none' | 'netName' | 'component' | 'category' | 'status';
  showGroupSummary: boolean;
}

interface EditingCell {
  rowIndex: number;
  columnKey: string;
  value: any;
}

interface BulkOperationsConfig {
  selectedRows: Set<number>;
  showBulkToolbar: boolean;
  operation: 'none' | 'delete' | 'edit' | 'export';
}

interface ConnectionValidation {
  status: 'valid' | 'warning' | 'error';
  issues: ValidationIssue[];
  message: string;
}

// Default table columns configuration
const DEFAULT_COLUMNS: TableColumn[] = [
  { key: 'fromComponent', label: 'From Component', width: 120, sortable: true, resizable: true, type: 'text' },
  { key: 'from_pin', label: 'From Pin', width: 100, sortable: true, resizable: true, type: 'select' },
  { key: 'toComponents', label: 'To Component(s)', width: 120, sortable: true, resizable: true, type: 'text' },
  { key: 'to_pins', label: 'To Pin(s)', width: 100, sortable: true, resizable: true, type: 'multiselect' },
  { key: 'net_name', label: 'Net Name', width: 120, sortable: true, resizable: true, type: 'text' },
  { key: 'category', label: 'Category', width: 100, sortable: true, resizable: true, type: 'select' },
  { key: 'status', label: 'Status', width: 80, sortable: true, resizable: false, type: 'status' },
  { key: 'actions', label: 'Actions', width: 120, sortable: false, resizable: false, type: 'actions' }
];

// Validation status computation
const getConnectionValidation = (connection: Connection, validationResults: ValidationIssue[]): ConnectionValidation => {
  const issues = validationResults.filter(issue => issue.net_name === connection.net_name);
  
  if (issues.length === 0) {
    return { status: 'valid', issues: [], message: 'Valid connection' };
  }
  
  const hasErrors = issues.some(issue => issue.severity === 'error');
  const hasWarnings = issues.some(issue => issue.severity === 'warning');
  
  if (hasErrors) {
    return { 
      status: 'error', 
      issues, 
      message: `${issues.filter(i => i.severity === 'error').length} error(s)`
    };
  } else if (hasWarnings) {
    return { 
      status: 'warning', 
      issues, 
      message: `${issues.filter(i => i.severity === 'warning').length} warning(s)`
    };
  }
  
  return { status: 'valid', issues, message: 'Valid connection' };
};

// Inline Edit Cell Component
const EditableCell: React.FC<{
  value: any;
  column: TableColumn;
  rowIndex: number;
  connection: Connection;
  components: ComponentData[];
  isEditing: boolean;
  onStartEdit: () => void;
  onSaveEdit: (value: any) => void;
  onCancelEdit: () => void;
}> = ({ 
  value, 
  column, 
  rowIndex, 
  connection, 
  components, 
  isEditing, 
  onStartEdit, 
  onSaveEdit, 
  onCancelEdit 
}) => {
  const [editValue, setEditValue] = useState(value);
  const inputRef = useRef<HTMLInputElement | HTMLSelectElement>(null);

  useEffect(() => {
    if (isEditing && inputRef.current) {
      inputRef.current.focus();
    }
  }, [isEditing]);

  const handleSave = () => {
    onSaveEdit(editValue);
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') {
      handleSave();
    } else if (e.key === 'Escape') {
      onCancelEdit();
    }
  };

  if (!isEditing) {
    return (
      <span 
        className={styles.editableCell}
        onClick={onStartEdit}
        title="Click to edit"
      >
        {value}
      </span>
    );
  }

  // Render different input types based on column type
  switch (column.type) {
    case 'select':
      if (column.key === 'from_pin') {
        const fromComponent = components.find(c => c.reference === connection.from_pin.component_ref);
        const pins = fromComponent?.pins || [];
        
        return (
          <select
            ref={inputRef as React.RefObject<HTMLSelectElement>}
            value={editValue}
            onChange={(e) => setEditValue(e.target.value)}
            onBlur={handleSave}
            onKeyDown={handleKeyDown}
            className={styles.editInput}
          >
            {pins.map(pin => (
              <option key={pin.pin_id} value={pin.pin_id}>
                {pin.pin_name || pin.pin_id}
              </option>
            ))}
          </select>
        );
      } else if (column.key === 'category') {
        return (
          <select
            ref={inputRef as React.RefObject<HTMLSelectElement>}
            value={editValue}
            onChange={(e) => setEditValue(e.target.value)}
            onBlur={handleSave}
            onKeyDown={handleKeyDown}
            className={styles.editInput}
          >
            {Object.values(ConnectionCategory).map(category => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
        );
      }
      // fallthrough - add default text input for unhandled select cases
      return (
        <input
          ref={inputRef as React.RefObject<HTMLInputElement>}
          type="text"
          value={editValue}
          onChange={(e) => setEditValue(e.target.value)}
          onBlur={handleSave}
          onKeyDown={handleKeyDown}
          className={styles.editInput}
        />
      );
      
    case 'multiselect':
      // For to_pins, we need a more complex multi-select interface
      return (
        <input
          ref={inputRef as React.RefObject<HTMLInputElement>}
          type="text"
          value={editValue}
          onChange={(e) => setEditValue(e.target.value)}
          onBlur={handleSave}
          onKeyDown={handleKeyDown}
          className={styles.editInput}
          placeholder="Pin IDs separated by commas"
        />
      );
      
    default:
      return (
        <input
          ref={inputRef as React.RefObject<HTMLInputElement>}
          type="text"
          value={editValue}
          onChange={(e) => setEditValue(e.target.value)}
          onBlur={handleSave}
          onKeyDown={handleKeyDown}
          className={styles.editInput}
        />
      );
  }
};

// Status Cell Component
const StatusCell: React.FC<{ validation: ConnectionValidation }> = ({ validation }) => {
  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'valid': return '✅';
      case 'warning': return '⚠️';
      case 'error': return '❌';
      default: return '❓';
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'valid': return '#10b981';
      case 'warning': return '#f59e0b';
      case 'error': return '#ef4444';
      default: return '#6b7280';
    }
  };

  return (
    <div 
      className={styles.statusCell}
      style={{ color: getStatusColor(validation.status) }}
      title={`${validation.message}\n${validation.issues.map(i => i.message).join('\n')}`}
    >
      <span className={styles.statusIcon}>{getStatusIcon(validation.status)}</span>
      <span className={styles.statusText}>{validation.status}</span>
    </div>
  );
};

// Actions Cell Component
const ActionsCell: React.FC<{
  rowIndex: number;
  connection: Connection;
  onEdit: () => void;
  onDelete: () => void;
  onDuplicate: () => void;
  onMoveUp: () => void;
  onMoveDown: () => void;
  onExpand: () => void;
  canMoveUp: boolean;
  canMoveDown: boolean;
  readonly?: boolean;
}> = ({ 
  rowIndex, 
  connection, 
  onEdit, 
  onDelete, 
  onDuplicate, 
  onMoveUp, 
  onMoveDown, 
  onExpand,
  canMoveUp, 
  canMoveDown, 
  readonly 
}) => {
  return (
    <div className={styles.actionsCell}>
      <button
        onClick={onExpand}
        className={styles.actionButton}
        title="View Details"
      >
        ℹ️
      </button>
      
      {!readonly && (
        <>
          <button
            onClick={onEdit}
            className={styles.actionButton}
            title="Edit Connection"
          >
            ✏️
          </button>
          
          <button
            onClick={onDuplicate}
            className={styles.actionButton}
            title="Duplicate Connection"
          >
            📋
          </button>
          
          <button
            onClick={onMoveUp}
            className={styles.actionButton}
            disabled={!canMoveUp}
            title="Move Up"
          >
            ⬆️
          </button>
          
          <button
            onClick={onMoveDown}
            className={styles.actionButton}
            disabled={!canMoveDown}
            title="Move Down"
          >
            ⬇️
          </button>
          
          <button
            onClick={onDelete}
            className={`${styles.actionButton} ${styles.deleteButton}`}
            title="Delete Connection"
          >
            🗑️
          </button>
        </>
      )}
    </div>
  );
};

// Bulk Operations Toolbar Component
const BulkOperationsToolbar: React.FC<{
  selectedCount: number;
  totalCount: number;
  onSelectAll: () => void;
  onSelectNone: () => void;
  onBulkDelete: () => void;
  onBulkEdit: () => void;
  onBulkExport: () => void;
  onImport: () => void;
}> = ({
  selectedCount,
  totalCount,
  onSelectAll,
  onSelectNone,
  onBulkDelete,
  onBulkEdit,
  onBulkExport,
  onImport
}) => {
  const allSelected = selectedCount === totalCount && totalCount > 0;
  const someSelected = selectedCount > 0 && selectedCount < totalCount;

  return (
    <div className={styles.bulkToolbar}>
      <div className={styles.bulkSelectionControls}>
        <label className={styles.bulkCheckbox}>
          <input
            type="checkbox"
            checked={allSelected}
            ref={(input) => {
              if (input) input.indeterminate = someSelected;
            }}
            onChange={allSelected || someSelected ? onSelectNone : onSelectAll}
          />
          <span>{selectedCount} of {totalCount} selected</span>
        </label>
      </div>

      {selectedCount > 0 && (
        <div className={styles.bulkActions}>
          <button onClick={onBulkEdit} className={styles.bulkActionButton}>
            ✏️ Edit Selected
          </button>
          <button onClick={onBulkExport} className={styles.bulkActionButton}>
            📤 Export Selected
          </button>
          <button onClick={onBulkDelete} className={`${styles.bulkActionButton} ${styles.bulkDeleteButton}`}>
            🗑️ Delete Selected
          </button>
        </div>
      )}

      <div className={styles.bulkImportActions}>
        <button onClick={onImport} className={styles.bulkActionButton}>
          📥 Import CSV
        </button>
      </div>
    </div>
  );
};

// Filters Component
const FiltersPanel: React.FC<{
  filters: FilterConfig;
  onFiltersChange: (filters: FilterConfig) => void;
  components: ComponentData[];
  connections: Connection[];
}> = ({ filters, onFiltersChange, components, connections }) => {
  const componentRefs = useMemo(() => {
    const refs = new Set<string>();
    components.forEach(comp => refs.add(comp.reference));
    return Array.from(refs).sort();
  }, [components]);

  const categories = useMemo(() => {
    return Object.values(ConnectionCategory);
  }, []);

  return (
    <div className={styles.filtersPanel}>
      <div className={styles.filterGroup}>
        <label>Search:</label>
        <input
          type="text"
          value={filters.searchTerm}
          onChange={(e) => onFiltersChange({ ...filters, searchTerm: e.target.value })}
          placeholder="Search all fields..."
          className={styles.filterInput}
        />
      </div>

      <div className={styles.filterGroup}>
        <label>Component:</label>
        <select
          value={filters.component}
          onChange={(e) => onFiltersChange({ ...filters, component: e.target.value })}
          className={styles.filterSelect}
        >
          <option value="">All Components</option>
          {componentRefs.map(ref => (
            <option key={ref} value={ref}>{ref}</option>
          ))}
        </select>
      </div>

      <div className={styles.filterGroup}>
        <label>Status:</label>
        <select
          value={filters.status}
          onChange={(e) => onFiltersChange({ ...filters, status: e.target.value as FilterConfig['status'] })}
          className={styles.filterSelect}
        >
          <option value="all">All Status</option>
          <option value="valid">Valid</option>
          <option value="warning">Warning</option>
          <option value="error">Error</option>
        </select>
      </div>

      <div className={styles.filterGroup}>
        <label>Category:</label>
        <select
          value={filters.category}
          onChange={(e) => onFiltersChange({ ...filters, category: e.target.value as FilterConfig['category'] })}
          className={styles.filterSelect}
        >
          <option value="all">All Categories</option>
          {categories.map(category => (
            <option key={category} value={category}>{category}</option>
          ))}
        </select>
      </div>

      <div className={styles.filterGroup}>
        <label>Net Name:</label>
        <input
          type="text"
          value={filters.netName}
          onChange={(e) => onFiltersChange({ ...filters, netName: e.target.value })}
          placeholder="Filter by net name..."
          className={styles.filterInput}
        />
      </div>
    </div>
  );
};

// Main Connection Table Component
const ConnectionTable: React.FC<ConnectionTableProps> = ({
  connections,
  components,
  onConnectionEdit,
  onConnectionDelete,
  onConnectionCreate,
  onBulkDelete,
  onBulkEdit,
  validationResults = [],
  className,
  readonly = false
}) => {
  // Component state
  const [columns, setColumns] = useState<TableColumn[]>(DEFAULT_COLUMNS);
  const [sortConfig, setSortConfig] = useState<SortConfig>({ key: 'net_name', direction: 'asc' });
  const [filters, setFilters] = useState<FilterConfig>({
    component: '',
    netName: '',
    status: 'all',
    category: 'all',
    searchTerm: ''
  });
  const [groupConfig, setGroupConfig] = useState<GroupConfig>({
    groupBy: 'none',
    showGroupSummary: true
  });
  const [editingCell, setEditingCell] = useState<EditingCell | null>(null);
  const [selectedRows, setSelectedRows] = useState<Set<number>>(new Set());
  const [expandedRows, setExpandedRows] = useState<Set<number>>(new Set());
  const [showFilters, setShowFilters] = useState(false);

  // Refs
  const tableRef = useRef<HTMLDivElement>(null);
  const resizeRef = useRef<{ columnIndex: number; startX: number; startWidth: number } | null>(null);

  // Get validation for connection
  const getValidation = useCallback((connection: Connection): ConnectionValidation => {
    return getConnectionValidation(connection, validationResults);
  }, [validationResults]);

  // Filter and sort connections
  const filteredConnections = useMemo(() => {
    let filtered = connections.filter(connection => {
      // Component filter
      if (filters.component) {
        const matchesFrom = connection.from_pin.component_ref.includes(filters.component);
        const matchesTo = connection.to_pins.some(pin => pin.component_ref.includes(filters.component));
        if (!matchesFrom && !matchesTo) return false;
      }

      // Net name filter
      if (filters.netName && !connection.net_name.toLowerCase().includes(filters.netName.toLowerCase())) {
        return false;
      }

      // Status filter
      if (filters.status !== 'all') {
        const validation = getValidation(connection);
        if (validation.status !== filters.status) return false;
      }

      // Category filter
      if (filters.category !== 'all' && connection.category !== filters.category) {
        return false;
      }

      // Search term filter
      if (filters.searchTerm) {
        const term = filters.searchTerm.toLowerCase();
        const searchFields = [
          connection.net_name,
          connection.from_pin.component_ref,
          connection.from_pin.pin_id,
          connection.from_pin.pin_name || '',
          connection.category,
          ...connection.to_pins.map(pin => pin.component_ref),
          ...connection.to_pins.map(pin => pin.pin_id),
          ...connection.to_pins.map(pin => pin.pin_name || '')
        ];
        
        if (!searchFields.some(field => field.toLowerCase().includes(term))) {
          return false;
        }
      }

      return true;
    });

    // Apply sorting
    filtered.sort((a, b) => {
      let aValue: any;
      let bValue: any;

      switch (sortConfig.key) {
        case 'fromComponent':
          aValue = a.from_pin.component_ref;
          bValue = b.from_pin.component_ref;
          break;
        case 'toComponents':
          aValue = a.to_pins.map(pin => pin.component_ref).join(', ');
          bValue = b.to_pins.map(pin => pin.component_ref).join(', ');
          break;
        case 'status':
          aValue = getValidation(a).status;
          bValue = getValidation(b).status;
          break;
        case 'from_pin':
          aValue = a.from_pin.pin_id;
          bValue = b.from_pin.pin_id;
          break;
        case 'to_pins':
          aValue = a.to_pins.map(pin => pin.pin_id).join(', ');
          bValue = b.to_pins.map(pin => pin.pin_id).join(', ');
          break;
        default:
          aValue = (a as any)[sortConfig.key];
          bValue = (b as any)[sortConfig.key];
      }

      if (aValue < bValue) return sortConfig.direction === 'asc' ? -1 : 1;
      if (aValue > bValue) return sortConfig.direction === 'asc' ? 1 : -1;
      return 0;
    });

    return filtered;
  }, [connections, filters, sortConfig, getValidation]);

  // Handle sorting
  const handleSort = useCallback((columnKey: string) => {
    setSortConfig(prev => ({
      key: columnKey,
      direction: prev.key === columnKey && prev.direction === 'asc' ? 'desc' : 'asc'
    }));
  }, []);

  // Handle column resize
  const handleColumnResize = useCallback((columnIndex: number, newWidth: number) => {
    setColumns(prev => prev.map((col, index) => 
      index === columnIndex ? { ...col, width: Math.max(50, newWidth) } : col
    ));
  }, []);

  // Handle cell editing
  const handleStartEdit = useCallback((rowIndex: number, columnKey: string, value: any) => {
    if (readonly) return;
    setEditingCell({ rowIndex, columnKey, value });
  }, [readonly]);

  const handleSaveEdit = useCallback((newValue: any) => {
    if (!editingCell) return;

    const connectionIndex = connections.findIndex((_, index) => index === editingCell.rowIndex);
    const connection = connections[connectionIndex];
    
    if (!connection) return;

    let updatedConnection = { ...connection };
    
    switch (editingCell.columnKey) {
      case 'net_name':
        updatedConnection.net_name = newValue;
        break;
      case 'category':
        updatedConnection.category = newValue;
        break;
      case 'from_pin':
        updatedConnection.from_pin = { ...updatedConnection.from_pin, pin_id: newValue };
        break;
      // Handle other fields as needed
    }

    onConnectionEdit(updatedConnection, connectionIndex);
    setEditingCell(null);
  }, [editingCell, connections, onConnectionEdit]);

  const handleCancelEdit = useCallback(() => {
    setEditingCell(null);
  }, []);

  // Handle row selection
  const handleRowSelect = useCallback((index: number, selected: boolean) => {
    setSelectedRows(prev => {
      const newSet = new Set(prev);
      if (selected) {
        newSet.add(index);
      } else {
        newSet.delete(index);
      }
      return newSet;
    });
  }, []);

  const handleSelectAll = useCallback(() => {
    setSelectedRows(new Set(Array.from({ length: filteredConnections.length }, (_, i) => i)));
  }, [filteredConnections.length]);

  const handleSelectNone = useCallback(() => {
    setSelectedRows(new Set());
  }, []);

  // Handle bulk operations
  const handleBulkDelete = useCallback(() => {
    const indices = Array.from(selectedRows).sort((a, b) => b - a);
    onBulkDelete(indices);
    setSelectedRows(new Set());
  }, [selectedRows, onBulkDelete]);

  const handleBulkEdit = useCallback(() => {
    // Open bulk edit dialog
    console.log('Bulk edit for rows:', Array.from(selectedRows));
  }, [selectedRows]);

  const handleBulkExport = useCallback(() => {
    const selectedConnections = Array.from(selectedRows).map(index => filteredConnections[index]);
    const csv = convertConnectionsToCSV(selectedConnections);
    downloadCSV(csv, 'selected_connections.csv');
  }, [selectedRows, filteredConnections]);

  const handleImport = useCallback(() => {
    // Open import dialog
    console.log('Import connections');
  }, []);

  // Handle connection actions
  const handleDuplicateConnection = useCallback((index: number) => {
    const original = filteredConnections[index];
    const duplicate: Connection = {
      ...original,
      net_name: `${original.net_name}_copy`,
    };
    onConnectionCreate(duplicate);
  }, [filteredConnections, onConnectionCreate]);

  const handleMoveConnection = useCallback((index: number, direction: 'up' | 'down') => {
    // Implementation depends on how connections are ordered in parent component
    console.log(`Move connection ${index} ${direction}`);
  }, []);

  // Utility functions
  const convertConnectionsToCSV = (connections: Connection[]): string => {
    const headers = ['Net Name', 'From Component', 'From Pin', 'To Components', 'To Pins', 'Category'];
    const rows = connections.map(conn => [
      conn.net_name,
      conn.from_pin.component_ref,
      conn.from_pin.pin_id,
      conn.to_pins.map(pin => pin.component_ref).join(';'),
      conn.to_pins.map(pin => pin.pin_id).join(';'),
      conn.category
    ]);
    
    return [headers, ...rows].map(row => row.map(cell => `"${cell}"`).join(',')).join('\n');
  };

  const downloadCSV = (content: string, filename: string) => {
    const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    const url = URL.createObjectURL(blob);
    link.setAttribute('href', url);
    link.setAttribute('download', filename);
    link.style.visibility = 'hidden';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // Render table cell content
  const renderCellContent = (connection: Connection, column: TableColumn, rowIndex: number) => {
    const isEditing = editingCell?.rowIndex === rowIndex && editingCell?.columnKey === column.key;
    
    switch (column.key) {
      case 'fromComponent':
        return (
          <EditableCell
            value={connection.from_pin.component_ref}
            column={column}
            rowIndex={rowIndex}
            connection={connection}
            components={components}
            isEditing={isEditing}
            onStartEdit={() => handleStartEdit(rowIndex, column.key, connection.from_pin.component_ref)}
            onSaveEdit={handleSaveEdit}
            onCancelEdit={handleCancelEdit}
          />
        );
        
      case 'from_pin':
        return (
          <EditableCell
            value={connection.from_pin.pin_id}
            column={column}
            rowIndex={rowIndex}
            connection={connection}
            components={components}
            isEditing={isEditing}
            onStartEdit={() => handleStartEdit(rowIndex, column.key, connection.from_pin.pin_id)}
            onSaveEdit={handleSaveEdit}
            onCancelEdit={handleCancelEdit}
          />
        );
        
      case 'toComponents':
        return (
          <span className={styles.toComponents}>
            {connection.to_pins.map(pin => pin.component_ref).join(', ')}
          </span>
        );
        
      case 'to_pins':
        return (
          <span className={styles.toPins}>
            {connection.to_pins.map(pin => pin.pin_id).join(', ')}
          </span>
        );
        
      case 'net_name':
        return (
          <EditableCell
            value={connection.net_name}
            column={column}
            rowIndex={rowIndex}
            connection={connection}
            components={components}
            isEditing={isEditing}
            onStartEdit={() => handleStartEdit(rowIndex, column.key, connection.net_name)}
            onSaveEdit={handleSaveEdit}
            onCancelEdit={handleCancelEdit}
          />
        );
        
      case 'category':
        return (
          <EditableCell
            value={connection.category}
            column={column}
            rowIndex={rowIndex}
            connection={connection}
            components={components}
            isEditing={isEditing}
            onStartEdit={() => handleStartEdit(rowIndex, column.key, connection.category)}
            onSaveEdit={handleSaveEdit}
            onCancelEdit={handleCancelEdit}
          />
        );
        
      case 'status':
        return <StatusCell validation={getValidation(connection)} />;
        
      case 'actions':
        return (
          <ActionsCell
            rowIndex={rowIndex}
            connection={connection}
            onEdit={() => onConnectionEdit(connection, rowIndex)}
            onDelete={() => onConnectionDelete(rowIndex)}
            onDuplicate={() => handleDuplicateConnection(rowIndex)}
            onMoveUp={() => handleMoveConnection(rowIndex, 'up')}
            onMoveDown={() => handleMoveConnection(rowIndex, 'down')}
            onExpand={() => setExpandedRows(prev => {
              const newSet = new Set(prev);
              if (newSet.has(rowIndex)) {
                newSet.delete(rowIndex);
              } else {
                newSet.add(rowIndex);
              }
              return newSet;
            })}
            canMoveUp={rowIndex > 0}
            canMoveDown={rowIndex < filteredConnections.length - 1}
            readonly={readonly}
          />
        );
        
      default:
        return <span>{(connection as any)[column.key]}</span>;
    }
  };

  if (connections.length === 0) {
    return (
      <div className={`${styles.connectionTable} ${className || ''}`}>
        <div className={styles.emptyTable}>
          <div className={styles.emptyIcon}>🔗</div>
          <div className={styles.emptyTitle}>No Connections</div>
          <div className={styles.emptyMessage}>
            Create connections using the visualizer or natural language input to see them listed here.
          </div>
        </div>
      </div>
    );
  }

  return (
    <div ref={tableRef} className={`${styles.connectionTable} ${className || ''}`}>
      {/* Table Header */}
      <div className={styles.tableHeader}>
        <div className={styles.tableTitle}>
          <h3>📊 Connections Table ({filteredConnections.length})</h3>
          <div className={styles.tableControls}>
            <button
              onClick={() => setShowFilters(!showFilters)}
              className={`${styles.controlButton} ${showFilters ? styles.active : ''}`}
              title="Toggle Filters"
            >
              🔍 Filters
            </button>
            
            <select
              value={groupConfig.groupBy}
              onChange={(e) => setGroupConfig(prev => ({ ...prev, groupBy: e.target.value as GroupConfig['groupBy'] }))}
              className={styles.groupSelect}
            >
              <option value="none">No Grouping</option>
              <option value="netName">Group by Net</option>
              <option value="component">Group by Component</option>
              <option value="category">Group by Category</option>
              <option value="status">Group by Status</option>
            </select>
          </div>
        </div>

        {/* Bulk Operations Toolbar */}
        <BulkOperationsToolbar
          selectedCount={selectedRows.size}
          totalCount={filteredConnections.length}
          onSelectAll={handleSelectAll}
          onSelectNone={handleSelectNone}
          onBulkDelete={handleBulkDelete}
          onBulkEdit={handleBulkEdit}
          onBulkExport={handleBulkExport}
          onImport={handleImport}
        />

        {/* Filters Panel */}
        {showFilters && (
          <FiltersPanel
            filters={filters}
            onFiltersChange={setFilters}
            components={components}
            connections={connections}
          />
        )}
      </div>

      {/* Table Content */}
      <div className={styles.tableContainer}>
        <table className={styles.table}>
          {/* Table Header */}
          <thead className={styles.tableHead}>
            <tr>
              <th className={styles.selectColumn}>
                <input
                  type="checkbox"
                  checked={selectedRows.size === filteredConnections.length && filteredConnections.length > 0}
                  onChange={selectedRows.size === filteredConnections.length ? handleSelectNone : handleSelectAll}
                />
              </th>
              {columns.map((column, index) => (
                <th
                  key={column.key}
                  className={`${styles.tableHeaderCell} ${column.sortable ? styles.sortable : ''}`}
                  style={{ width: column.width }}
                  onClick={() => column.sortable && handleSort(column.key)}
                >
                  <div className={styles.headerContent}>
                    <span>{column.label}</span>
                    {column.sortable && sortConfig.key === column.key && (
                      <span className={styles.sortIndicator}>
                        {sortConfig.direction === 'asc' ? '↑' : '↓'}
                      </span>
                    )}
                  </div>
                  {column.resizable && index < columns.length - 1 && (
                    <div 
                      className={styles.resizeHandle}
                      onMouseDown={(e) => {
                        resizeRef.current = {
                          columnIndex: index,
                          startX: e.clientX,
                          startWidth: column.width
                        };
                      }}
                    />
                  )}
                </th>
              ))}
            </tr>
          </thead>

          {/* Table Body */}
          <tbody className={styles.tableBody}>
            {filteredConnections.map((connection, index) => {
              const validation = getValidation(connection);
              const isSelected = selectedRows.has(index);
              const isExpanded = expandedRows.has(index);
              
              return (
                <React.Fragment key={`${connection.net_name}-${index}`}>
                  <tr 
                    className={`${styles.tableRow} ${isSelected ? styles.selected : ''} ${styles[validation.status]}`}
                  >
                    <td className={styles.selectCell}>
                      <input
                        type="checkbox"
                        checked={isSelected}
                        onChange={(e) => handleRowSelect(index, e.target.checked)}
                      />
                    </td>
                    {columns.map(column => (
                      <td 
                        key={column.key}
                        className={styles.tableCell}
                        style={{ width: column.width }}
                      >
                        {renderCellContent(connection, column, index)}
                      </td>
                    ))}
                  </tr>
                  
                  {/* Expanded Row Details */}
                  {isExpanded && (
                    <tr className={styles.expandedRow}>
                      <td colSpan={columns.length + 1}>
                        <div className={styles.expandedContent}>
                          <div className={styles.connectionDetails}>
                            <h4>Connection Details</h4>
                            <div className={styles.detailsGrid}>
                              <div className={styles.detailItem}>
                                <strong>Net Name:</strong> {connection.net_name}
                              </div>
                              <div className={styles.detailItem}>
                                <strong>Category:</strong> {connection.category}
                              </div>
                              {connection.voltage_level && (
                                <div className={styles.detailItem}>
                                  <strong>Voltage:</strong> {connection.voltage_level}V
                                </div>
                              )}
                              {connection.current_rating && (
                                <div className={styles.detailItem}>
                                  <strong>Current:</strong> {connection.current_rating}A
                                </div>
                              )}
                            </div>
                            
                            {validation.issues.length > 0 && (
                              <div className={styles.validationIssues}>
                                <h5>Validation Issues</h5>
                                {validation.issues.map((issue, issueIndex) => (
                                  <div key={issueIndex} className={`${styles.validationIssue} ${styles[issue.severity]}`}>
                                    <span className={styles.issueIcon}>
                                      {issue.severity === 'error' ? '❌' : '⚠️'}
                                    </span>
                                    <span className={styles.issueMessage}>{issue.message}</span>
                                    {issue.fix_suggestion && (
                                      <span className={styles.fixSuggestion}>
                                        <strong>Fix:</strong> {issue.fix_suggestion}
                                      </span>
                                    )}
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Table Footer */}
      <div className={styles.tableFooter}>
        <div className={styles.tableStats}>
          Showing {filteredConnections.length} of {connections.length} connections
        </div>
        
        <div className={styles.validationSummary}>
          <span className={styles.validCount}>
            ✅ {filteredConnections.filter(conn => getValidation(conn).status === 'valid').length} Valid
          </span>
          <span className={styles.warningCount}>
            ⚠️ {filteredConnections.filter(conn => getValidation(conn).status === 'warning').length} Warnings
          </span>
          <span className={styles.errorCount}>
            ❌ {filteredConnections.filter(conn => getValidation(conn).status === 'error').length} Errors
          </span>
        </div>
      </div>
    </div>
  );
};

export default ConnectionTable;