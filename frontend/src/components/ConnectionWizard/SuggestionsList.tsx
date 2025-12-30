/**
 * Suggestions List - AI-Generated Connection Suggestions Manager
 * 
 * Comprehensive component for displaying, filtering, and managing AI-generated
 * connection suggestions with confidence scoring, categorization, and educational features.
 */

import React, { useState, useMemo, useCallback, useEffect } from 'react';
import {
  ConnectionSuggestion,
  Connection,
  ConnectionCategory,
  CircuitPattern,
  ComponentData,
  ValidationIssue
} from './ConnectionWizard.types';
import { useWizard } from './WizardContext';
import styles from './ConnectionWizard.module.css';

interface SuggestionsListProps {
  suggestions: ConnectionSuggestion[];
  onApplySuggestion: (suggestion: ConnectionSuggestion) => void;
  onRejectSuggestion: (suggestion: ConnectionSuggestion) => void;
  onModifySuggestion: (suggestion: ConnectionSuggestion) => void;
  onApplyBulk: (suggestions: ConnectionSuggestion[]) => void;
  appliedSuggestions: string[];
  rejectedSuggestions: string[];
  isLoading?: boolean;
  className?: string;
}

interface SuggestionCategory {
  id: ConnectionCategory;
  name: string;
  icon: string;
  color: string;
  description: string;
}

interface SortOption {
  key: 'confidence' | 'category' | 'pattern' | 'complexity';
  label: string;
  direction: 'asc' | 'desc';
}

interface ProgressStats {
  total: number;
  reviewed: number;
  accepted: number;
  rejected: number;
  pending: number;
  criticalPending: number;
}

interface SuggestionDetailsProps {
  suggestion: ConnectionSuggestion;
  onClose: () => void;
  onApply: () => void;
  onReject: () => void;
  onModify: () => void;
  conflicts: ValidationIssue[];
  similarPatterns: ConnectionSuggestion[];
}

// Suggestion categories with metadata
const SUGGESTION_CATEGORIES: SuggestionCategory[] = [
  {
    id: ConnectionCategory.POWER,
    name: 'Power',
    icon: '⚡',
    color: '#dc2626',
    description: 'Power supply and distribution connections'
  },
  {
    id: ConnectionCategory.GROUND,
    name: 'Ground',
    icon: '🔌',
    color: '#166534',
    description: 'Ground and reference connections'
  },
  {
    id: ConnectionCategory.SIGNAL,
    name: 'Signal',
    icon: '📶',
    color: '#2563eb',
    description: 'Digital and analog signal connections'
  },
  {
    id: ConnectionCategory.COMMUNICATION,
    name: 'Communication',
    icon: '📡',
    color: '#0891b2',
    description: 'Communication buses and protocols'
  },
  {
    id: ConnectionCategory.CLOCK,
    name: 'Timing',
    icon: '⏰',
    color: '#7c3aed',
    description: 'Clock and timing signals'
  },
  {
    id: ConnectionCategory.CONTROL,
    name: 'Control',
    icon: '🎛️',
    color: '#ea580c',
    description: 'Control and enable signals'
  },
  {
    id: ConnectionCategory.ANALOG,
    name: 'Analog',
    icon: '〰️',
    color: '#be123c',
    description: 'Analog signals and references'
  }
];

// Sort options for suggestions
const SORT_OPTIONS: SortOption[] = [
  { key: 'confidence', label: 'Confidence', direction: 'desc' },
  { key: 'category', label: 'Category', direction: 'asc' },
  { key: 'pattern', label: 'Pattern', direction: 'asc' },
  { key: 'complexity', label: 'Complexity', direction: 'asc' }
];

// Suggestion Details Panel Component
const SuggestionDetails: React.FC<SuggestionDetailsProps> = ({
  suggestion,
  onClose,
  onApply,
  onReject,
  onModify,
  conflicts,
  similarPatterns
}) => {
  const category = SUGGESTION_CATEGORIES.find(cat => cat.id === suggestion.connection.category);
  const confidence = suggestion.confidence * 100;

  return (
    <div className={styles.suggestionDetails}>
      <div className={styles.detailsHeader}>
        <div className={styles.detailsTitle}>
          <span className={styles.categoryIcon}>{category?.icon}</span>
          <h3>{suggestion.connection.net_name}</h3>
          <span className={`${styles.confidenceBadge} ${
            confidence > 80 ? styles.highConfidence :
            confidence > 60 ? styles.mediumConfidence :
            styles.lowConfidence
          }`}>
            {confidence.toFixed(0)}%
          </span>
        </div>
        <button onClick={onClose} className={styles.closeButton}>✕</button>
      </div>

      <div className={styles.detailsContent}>
        {/* Connection Information */}
        <div className={styles.detailsSection}>
          <h4>Connection Details</h4>
          <div className={styles.connectionInfo}>
            <div className={styles.connectionEndpoint}>
              <strong>From:</strong> {suggestion.connection.from_pin.component_ref}:{suggestion.connection.from_pin.pin_id}
              {suggestion.connection.from_pin.pin_name && 
                ` (${suggestion.connection.from_pin.pin_name})`
              }
            </div>
            <div className={styles.connectionEndpoint}>
              <strong>To:</strong> {suggestion.connection.to_pins.map(pin => 
                `${pin.component_ref}:${pin.pin_id}${pin.pin_name ? ` (${pin.pin_name})` : ''}`
              ).join(', ')}
            </div>
            <div className={styles.connectionMeta}>
              <span><strong>Category:</strong> {category?.name}</span>
              <span><strong>Pattern:</strong> {suggestion.circuit_pattern?.replace(/_/g, ' ')}</span>
              {suggestion.connection.voltage_level && (
                <span><strong>Voltage:</strong> {suggestion.connection.voltage_level}V</span>
              )}
              {suggestion.connection.current_rating && (
                <span><strong>Current:</strong> {suggestion.connection.current_rating}A</span>
              )}
            </div>
          </div>
        </div>

        {/* AI Reasoning */}
        <div className={styles.detailsSection}>
          <h4>🤖 AI Reasoning</h4>
          <div className={styles.reasoningContent}>
            <p>{suggestion.reasoning}</p>
            {suggestion.explanation && (
              <div className={styles.explanation}>
                <strong>Technical Explanation:</strong>
                <p>{suggestion.explanation}</p>
              </div>
            )}
          </div>
        </div>

        {/* Conflicts */}
        {conflicts.length > 0 && (
          <div className={styles.detailsSection}>
            <h4>⚠️ Potential Conflicts</h4>
            <div className={styles.conflictsList}>
              {conflicts.map((conflict, index) => (
                <div key={index} className={styles.conflictItem}>
                  <span className={styles.conflictSeverity}>
                    {conflict.severity === 'error' ? '❌' : '⚠️'}
                  </span>
                  <div className={styles.conflictDetails}>
                    <div className={styles.conflictMessage}>{conflict.message}</div>
                    {conflict.fix_suggestion && (
                      <div className={styles.conflictFix}>
                        <strong>Suggestion:</strong> {conflict.fix_suggestion}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Similar Patterns */}
        {similarPatterns.length > 0 && (
          <div className={styles.detailsSection}>
            <h4>🔗 Similar Patterns</h4>
            <div className={styles.similarPatterns}>
              {similarPatterns.slice(0, 3).map((pattern, index) => (
                <div key={index} className={styles.patternItem}>
                  <div className={styles.patternConnection}>
                    {pattern.connection.from_pin.component_ref} → {pattern.connection.to_pins.map(p => p.component_ref).join(', ')}
                  </div>
                  <div className={styles.patternConfidence}>
                    {(pattern.confidence * 100).toFixed(0)}% confidence
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Best Practices */}
        <div className={styles.detailsSection}>
          <h4>💡 Best Practices</h4>
          <div className={styles.bestPractices}>
            {category?.id === ConnectionCategory.POWER && (
              <ul>
                <li>Use appropriate trace width for current requirements</li>
                <li>Add decoupling capacitors near power pins</li>
                <li>Consider power plane vs. traces for distribution</li>
              </ul>
            )}
            {category?.id === ConnectionCategory.COMMUNICATION && (
              <ul>
                <li>Match impedance for high-speed signals</li>
                <li>Use differential pairs where appropriate</li>
                <li>Add termination resistors as needed</li>
              </ul>
            )}
            {category?.id === ConnectionCategory.SIGNAL && (
              <ul>
                <li>Keep signal traces short and direct</li>
                <li>Avoid crossing power/ground planes</li>
                <li>Add pull-up/pull-down resistors as needed</li>
              </ul>
            )}
          </div>
        </div>
      </div>

      <div className={styles.detailsActions}>
        <button onClick={onReject} className={styles.rejectButton}>
          ❌ Reject
        </button>
        <button onClick={onModify} className={styles.modifyButton}>
          ✏️ Modify
        </button>
        <button onClick={onApply} className={styles.applyButton}>
          ✅ Apply
        </button>
      </div>
    </div>
  );
};

// Individual Suggestion Card Component
const SuggestionCard: React.FC<{
  suggestion: ConnectionSuggestion;
  isSelected: boolean;
  isApplied: boolean;
  isRejected: boolean;
  onSelect: () => void;
  onApply: () => void;
  onReject: () => void;
  onModify: () => void;
  onShowDetails: () => void;
}> = ({
  suggestion,
  isSelected,
  isApplied,
  isRejected,
  onSelect,
  onApply,
  onReject,
  onModify,
  onShowDetails
}) => {
  const category = SUGGESTION_CATEGORIES.find(cat => cat.id === suggestion.connection.category);
  const confidence = suggestion.confidence * 100;
  const confidenceClass = confidence > 80 ? 'high' : confidence > 60 ? 'medium' : 'low';

  return (
    <div className={`${styles.suggestionCard} ${
      isSelected ? styles.selected : ''
    } ${
      isApplied ? styles.applied : isRejected ? styles.rejected : ''
    }`}>
      <div className={styles.cardHeader}>
        <div className={styles.cardTitle}>
          <input
            type="checkbox"
            checked={isSelected}
            onChange={onSelect}
            className={styles.cardCheckbox}
          />
          <span className={styles.categoryIcon} style={{ color: category?.color }}>
            {category?.icon}
          </span>
          <span className={styles.netName}>{suggestion.connection.net_name}</span>
          <span className={`${styles.confidence} ${styles[`${confidenceClass}Confidence`]}`}>
            {confidence.toFixed(0)}%
          </span>
        </div>
        
        {isApplied && <span className={styles.statusBadge}>✅ Applied</span>}
        {isRejected && <span className={styles.statusBadge}>❌ Rejected</span>}
      </div>

      <div className={styles.cardContent}>
        <div className={styles.connectionSummary}>
          <div className={styles.connectionPath}>
            <span className={styles.fromComponent}>
              {suggestion.connection.from_pin.component_ref}:{suggestion.connection.from_pin.pin_id}
            </span>
            <span className={styles.connectionArrow}>→</span>
            <span className={styles.toComponents}>
              {suggestion.connection.to_pins.map(pin => `${pin.component_ref}:${pin.pin_id}`).join(', ')}
            </span>
          </div>
          
          <div className={styles.connectionMetadata}>
            <span className={styles.pattern}>📋 {suggestion.circuit_pattern?.replace(/_/g, ' ')}</span>
            {suggestion.connection.voltage_level && (
              <span className={styles.voltage}>⚡ {suggestion.connection.voltage_level}V</span>
            )}
          </div>
        </div>

        <div className={styles.reasoning}>
          <strong>Why:</strong> {
            suggestion.reasoning.length > 80 
              ? suggestion.reasoning.substring(0, 80) + '...'
              : suggestion.reasoning
          }
        </div>
      </div>

      <div className={styles.cardActions}>
        <button 
          onClick={onShowDetails} 
          className={styles.detailsButton}
          title="Show Details"
        >
          ℹ️
        </button>
        {!isApplied && !isRejected && (
          <>
            <button 
              onClick={onReject} 
              className={styles.cardRejectButton}
              title="Reject"
            >
              ❌
            </button>
            <button 
              onClick={onModify} 
              className={styles.cardModifyButton}
              title="Modify"
            >
              ✏️
            </button>
            <button 
              onClick={onApply} 
              className={styles.cardApplyButton}
              title="Apply"
            >
              ✅
            </button>
          </>
        )}
      </div>
    </div>
  );
};

// Progress Tracking Component
const ProgressTracker: React.FC<{ stats: ProgressStats }> = ({ stats }) => {
  const completionPercentage = stats.total > 0 ? (stats.reviewed / stats.total) * 100 : 0;
  const acceptanceRate = stats.reviewed > 0 ? (stats.accepted / stats.reviewed) * 100 : 0;

  return (
    <div className={styles.progressTracker}>
      <h4>📊 Progress Overview</h4>
      
      <div className={styles.progressStats}>
        <div className={styles.progressItem}>
          <span className={styles.progressValue}>{stats.total}</span>
          <span className={styles.progressLabel}>Total Suggestions</span>
        </div>
        <div className={styles.progressItem}>
          <span className={styles.progressValue}>{stats.reviewed}</span>
          <span className={styles.progressLabel}>Reviewed</span>
        </div>
        <div className={styles.progressItem}>
          <span className={styles.progressValue}>{stats.accepted}</span>
          <span className={styles.progressLabel}>Accepted</span>
        </div>
        <div className={styles.progressItem}>
          <span className={styles.progressValue}>{stats.pending}</span>
          <span className={styles.progressLabel}>Pending</span>
        </div>
      </div>

      <div className={styles.progressBars}>
        <div className={styles.progressBar}>
          <div className={styles.progressBarLabel}>
            <span>Completion</span>
            <span>{completionPercentage.toFixed(0)}%</span>
          </div>
          <div className={styles.progressBarTrack}>
            <div 
              className={styles.progressBarFill}
              style={{ width: `${completionPercentage}%` }}
            />
          </div>
        </div>

        {stats.reviewed > 0 && (
          <div className={styles.progressBar}>
            <div className={styles.progressBarLabel}>
              <span>Acceptance Rate</span>
              <span>{acceptanceRate.toFixed(0)}%</span>
            </div>
            <div className={styles.progressBarTrack}>
              <div 
                className={`${styles.progressBarFill} ${styles.acceptanceRate}`}
                style={{ width: `${acceptanceRate}%` }}
              />
            </div>
          </div>
        )}
      </div>

      {stats.criticalPending > 0 && (
        <div className={styles.criticalAlert}>
          <span className={styles.alertIcon}>🚨</span>
          <span>{stats.criticalPending} critical suggestions pending review</span>
        </div>
      )}
    </div>
  );
};

// Main Suggestions List Component
const SuggestionsList: React.FC<SuggestionsListProps> = ({
  suggestions,
  onApplySuggestion,
  onRejectSuggestion,
  onModifySuggestion,
  onApplyBulk,
  appliedSuggestions,
  rejectedSuggestions,
  isLoading = false,
  className
}) => {
  // Component state
  const [selectedSuggestions, setSelectedSuggestions] = useState<Set<string>>(new Set());
  const [collapsedCategories, setCollapsedCategories] = useState<Set<ConnectionCategory>>(new Set());
  const [sortOption, setSortOption] = useState<SortOption>(SORT_OPTIONS[0]);
  const [searchTerm, setSearchTerm] = useState('');
  const [confidenceThreshold, setConfidenceThreshold] = useState(0.0);
  const [autoApplyThreshold, setAutoApplyThreshold] = useState(0.95);
  const [showAutoApply, setShowAutoApply] = useState(false);
  const [selectedDetail, setSelectedDetail] = useState<ConnectionSuggestion | null>(null);

  // Get unique suggestion ID
  const getSuggestionId = useCallback((suggestion: ConnectionSuggestion): string => {
    return `${suggestion.connection.net_name}-${suggestion.connection.from_pin.component_ref}-${suggestion.connection.from_pin.pin_id}`;
  }, []);

  // Check if suggestion is applied/rejected
  const getSuggestionStatus = useCallback((suggestion: ConnectionSuggestion) => {
    const id = getSuggestionId(suggestion);
    return {
      isApplied: appliedSuggestions.includes(id),
      isRejected: rejectedSuggestions.includes(id)
    };
  }, [getSuggestionId, appliedSuggestions, rejectedSuggestions]);

  // Filter and sort suggestions
  const filteredSuggestions = useMemo(() => {
    let filtered = suggestions.filter(suggestion => {
      // Confidence threshold
      if (suggestion.confidence < confidenceThreshold) return false;
      
      // Search term
      if (searchTerm) {
        const term = searchTerm.toLowerCase();
        return (
          suggestion.connection.net_name.toLowerCase().includes(term) ||
          suggestion.connection.from_pin.component_ref.toLowerCase().includes(term) ||
          suggestion.connection.to_pins.some(pin => 
            pin.component_ref.toLowerCase().includes(term)
          ) ||
          suggestion.reasoning.toLowerCase().includes(term) ||
          suggestion.circuit_pattern?.toLowerCase().includes(term)
        );
      }
      
      return true;
    });

    // Sort suggestions
    filtered.sort((a, b) => {
      switch (sortOption.key) {
        case 'confidence':
          return sortOption.direction === 'desc' 
            ? b.confidence - a.confidence
            : a.confidence - b.confidence;
        case 'category':
          return sortOption.direction === 'asc'
            ? a.connection.category.localeCompare(b.connection.category)
            : b.connection.category.localeCompare(a.connection.category);
        case 'pattern':
          const aPattern = a.circuit_pattern || '';
          const bPattern = b.circuit_pattern || '';
          return sortOption.direction === 'asc'
            ? aPattern.localeCompare(bPattern)
            : bPattern.localeCompare(aPattern);
        default:
          return 0;
      }
    });

    return filtered;
  }, [suggestions, confidenceThreshold, searchTerm, sortOption]);

  // Group suggestions by category
  const groupedSuggestions = useMemo(() => {
    const groups = new Map<ConnectionCategory, ConnectionSuggestion[]>();
    
    filteredSuggestions.forEach(suggestion => {
      const category = suggestion.connection.category;
      if (!groups.has(category)) {
        groups.set(category, []);
      }
      groups.get(category)!.push(suggestion);
    });

    return groups;
  }, [filteredSuggestions]);

  // Calculate progress stats
  const progressStats = useMemo((): ProgressStats => {
    const total = suggestions.length;
    const reviewed = appliedSuggestions.length + rejectedSuggestions.length;
    const accepted = appliedSuggestions.length;
    const rejected = rejectedSuggestions.length;
    const pending = total - reviewed;
    const criticalPending = suggestions.filter(s => 
      s.confidence > 0.8 && 
      !getSuggestionStatus(s).isApplied && 
      !getSuggestionStatus(s).isRejected
    ).length;

    return {
      total,
      reviewed,
      accepted,
      rejected,
      pending,
      criticalPending
    };
  }, [suggestions, appliedSuggestions, rejectedSuggestions, getSuggestionStatus]);

  // Handle selection
  const handleSelectSuggestion = useCallback((suggestion: ConnectionSuggestion) => {
    const id = getSuggestionId(suggestion);
    setSelectedSuggestions(prev => {
      const newSet = new Set(prev);
      if (newSet.has(id)) {
        newSet.delete(id);
      } else {
        newSet.add(id);
      }
      return newSet;
    });
  }, [getSuggestionId]);

  // Handle bulk actions
  const handleSelectAll = useCallback(() => {
    const allIds = filteredSuggestions
      .filter(s => !getSuggestionStatus(s).isApplied && !getSuggestionStatus(s).isRejected)
      .map(getSuggestionId);
    setSelectedSuggestions(new Set(allIds));
  }, [filteredSuggestions, getSuggestionStatus, getSuggestionId]);

  const handleSelectNone = useCallback(() => {
    setSelectedSuggestions(new Set());
  }, []);

  const handleBulkApply = useCallback(() => {
    const selectedSuggestionObjects = filteredSuggestions.filter(s => 
      selectedSuggestions.has(getSuggestionId(s))
    );
    onApplyBulk(selectedSuggestionObjects);
    setSelectedSuggestions(new Set());
  }, [filteredSuggestions, selectedSuggestions, getSuggestionId, onApplyBulk]);

  // Auto-apply high confidence suggestions
  useEffect(() => {
    if (showAutoApply) {
      const autoApplySuggestions = suggestions.filter(s => 
        s.confidence >= autoApplyThreshold &&
        !getSuggestionStatus(s).isApplied &&
        !getSuggestionStatus(s).isRejected
      );
      
      if (autoApplySuggestions.length > 0) {
        onApplyBulk(autoApplySuggestions);
      }
    }
  }, [suggestions, autoApplyThreshold, showAutoApply, getSuggestionStatus, onApplyBulk]);

  // Toggle category collapse
  const toggleCategory = useCallback((category: ConnectionCategory) => {
    setCollapsedCategories(prev => {
      const newSet = new Set(prev);
      if (newSet.has(category)) {
        newSet.delete(category);
      } else {
        newSet.add(category);
      }
      return newSet;
    });
  }, []);

  if (isLoading) {
    return (
      <div className={styles.suggestionsLoading}>
        <div className={styles.loadingSpinner} />
        <div>Loading AI suggestions...</div>
      </div>
    );
  }

  return (
    <div className={`${styles.suggestionsList} ${className || ''}`}>
      {/* Header Controls */}
      <div className={styles.suggestionsHeader}>
        <div className={styles.headerTitle}>
          <h3>🤖 AI Suggestions ({filteredSuggestions.length})</h3>
          <div className={styles.headerActions}>
            <button
              onClick={handleSelectAll}
              className={styles.bulkActionButton}
              disabled={filteredSuggestions.length === 0}
            >
              Select All
            </button>
            <button
              onClick={handleSelectNone}
              className={styles.bulkActionButton}
              disabled={selectedSuggestions.size === 0}
            >
              Clear
            </button>
            {selectedSuggestions.size > 0 && (
              <button
                onClick={handleBulkApply}
                className={styles.bulkApplyButton}
              >
                Apply Selected ({selectedSuggestions.size})
              </button>
            )}
          </div>
        </div>

        {/* Search and Filters */}
        <div className={styles.filtersRow}>
          <div className={styles.searchContainer}>
            <input
              type="text"
              placeholder="Search suggestions..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className={styles.searchInput}
            />
          </div>

          <div className={styles.sortContainer}>
            <select
              value={`${sortOption.key}-${sortOption.direction}`}
              onChange={(e) => {
                const [key, direction] = e.target.value.split('-');
                setSortOption({ 
                  key: key as SortOption['key'], 
                  label: SORT_OPTIONS.find(opt => opt.key === key)?.label || '',
                  direction: direction as 'asc' | 'desc' 
                });
              }}
              className={styles.sortSelect}
            >
              {SORT_OPTIONS.map(option => (
                <option key={`${option.key}-${option.direction}`} value={`${option.key}-${option.direction}`}>
                  {option.label} ({option.direction === 'asc' ? '↑' : '↓'})
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Confidence Controls */}
        <div className={styles.confidenceControls}>
          <div className={styles.thresholdControl}>
            <label htmlFor="confidenceThreshold">
              Min Confidence: {(confidenceThreshold * 100).toFixed(0)}%
            </label>
            <input
              id="confidenceThreshold"
              type="range"
              min="0"
              max="1"
              step="0.05"
              value={confidenceThreshold}
              onChange={(e) => setConfidenceThreshold(parseFloat(e.target.value))}
              className={styles.confidenceSlider}
            />
          </div>

          <div className={styles.autoApplyControl}>
            <label>
              <input
                type="checkbox"
                checked={showAutoApply}
                onChange={(e) => setShowAutoApply(e.target.checked)}
              />
              Auto-apply above {(autoApplyThreshold * 100).toFixed(0)}%
            </label>
            {showAutoApply && (
              <input
                type="range"
                min="0.8"
                max="1"
                step="0.01"
                value={autoApplyThreshold}
                onChange={(e) => setAutoApplyThreshold(parseFloat(e.target.value))}
                className={styles.autoApplySlider}
              />
            )}
          </div>
        </div>
      </div>

      {/* Progress Tracker */}
      <ProgressTracker stats={progressStats} />

      {/* Suggestions by Category */}
      <div className={styles.suggestionsContent}>
        {SUGGESTION_CATEGORIES
          .filter(category => groupedSuggestions.has(category.id))
          .map(category => {
            const categorySuggestions = groupedSuggestions.get(category.id) || [];
            const isCollapsed = collapsedCategories.has(category.id);

            return (
              <div key={category.id} className={styles.categorySection}>
                <div 
                  className={styles.categoryHeader}
                  onClick={() => toggleCategory(category.id)}
                >
                  <div className={styles.categoryInfo}>
                    <span className={styles.categoryIcon} style={{ color: category.color }}>
                      {category.icon}
                    </span>
                    <span className={styles.categoryName}>{category.name}</span>
                    <span className={styles.categoryCount}>({categorySuggestions.length})</span>
                  </div>
                  <span className={styles.collapseIcon}>
                    {isCollapsed ? '▶' : '▼'}
                  </span>
                </div>

                {!isCollapsed && (
                  <div className={styles.categoryContent}>
                    <div className={styles.categoryDescription}>
                      {category.description}
                    </div>
                    
                    <div className={styles.categorySuggestions}>
                      {categorySuggestions.map((suggestion, index) => {
                        const suggestionId = getSuggestionId(suggestion);
                        const status = getSuggestionStatus(suggestion);
                        
                        return (
                          <SuggestionCard
                            key={suggestionId}
                            suggestion={suggestion}
                            isSelected={selectedSuggestions.has(suggestionId)}
                            isApplied={status.isApplied}
                            isRejected={status.isRejected}
                            onSelect={() => handleSelectSuggestion(suggestion)}
                            onApply={() => onApplySuggestion(suggestion)}
                            onReject={() => onRejectSuggestion(suggestion)}
                            onModify={() => onModifySuggestion(suggestion)}
                            onShowDetails={() => setSelectedDetail(suggestion)}
                          />
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            );
          })}
      </div>

      {/* Empty State */}
      {filteredSuggestions.length === 0 && !isLoading && (
        <div className={styles.emptySuggestions}>
          <div className={styles.emptyIcon}>🤖</div>
          <div className={styles.emptyTitle}>No Suggestions Available</div>
          <div className={styles.emptyMessage}>
            {suggestions.length === 0 
              ? 'AI analysis has not generated any connection suggestions yet.'
              : 'No suggestions match your current filters. Try adjusting the confidence threshold or search terms.'
            }
          </div>
        </div>
      )}

      {/* Suggestion Details Modal */}
      {selectedDetail && (
        <div className={styles.detailsOverlay} onClick={() => setSelectedDetail(null)}>
          <div className={styles.detailsModal} onClick={(e) => e.stopPropagation()}>
            <SuggestionDetails
              suggestion={selectedDetail}
              onClose={() => setSelectedDetail(null)}
              onApply={() => {
                onApplySuggestion(selectedDetail);
                setSelectedDetail(null);
              }}
              onReject={() => {
                onRejectSuggestion(selectedDetail);
                setSelectedDetail(null);
              }}
              onModify={() => {
                onModifySuggestion(selectedDetail);
                setSelectedDetail(null);
              }}
              conflicts={[]} // Would be populated with actual validation data
              similarPatterns={[]} // Would be populated with similar suggestions
            />
          </div>
        </div>
      )}
    </div>
  );
};

export default SuggestionsList;