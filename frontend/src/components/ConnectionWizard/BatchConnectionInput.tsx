/**
 * Batch Connection Input - Multi-line Connection Entry Component
 * 
 * Provides a user-friendly interface for entering multiple electrical connections
 * in a single text area, replacing the single-line natural language input.
 */

import React, { useState, useCallback, useRef, useEffect } from 'react';
import styles from './ConnectionWizard.module.css';

interface BatchConnectionInputProps {
  value: string;
  onChange: (value: string) => void;
  onAdd: () => void;
  placeholder?: string;
  disabled?: boolean;
  maxLines?: number;
  className?: string;
}

const BatchConnectionInput: React.FC<BatchConnectionInputProps> = ({
  value,
  onChange,
  onAdd,
  placeholder = "Enter connection descriptions (one per line):\n\nConnect LED D1 to pin 5\nConnect R1 to VCC\nConnect C1 between VCC and GND",
  disabled = false,
  maxLines = 10,
  className
}) => {
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const [lineCount, setLineCount] = useState(1);

  // Auto-resize textarea based on content
  const handleTextareaResize = useCallback(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = 'auto';
      const scrollHeight = textarea.scrollHeight;
      const lineHeight = 20; // Approximate line height
      const newLineCount = Math.min(Math.ceil(scrollHeight / lineHeight), maxLines);
      
      setLineCount(newLineCount);
      textarea.style.height = `${Math.max(120, scrollHeight)}px`;
    }
  }, [maxLines]);

  useEffect(() => {
    handleTextareaResize();
  }, [value, handleTextareaResize]);

  const handleInputChange = useCallback((e: React.ChangeEvent<HTMLTextAreaElement>) => {
    onChange(e.target.value);
  }, [onChange]);

  const handleKeyDown = useCallback((e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    // Allow Ctrl+Enter to trigger ADD
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
      e.preventDefault();
      onAdd();
    }
  }, [onAdd]);

  const isEmpty = value.trim().length === 0;
  const connectionLines = value.split('\n').filter(line => line.trim().length > 0);

  return (
    <div className={`${styles.batchInput} ${className || ''}`}>
      <div className={styles.inputHeader}>
        <h4>📝 Connection Input</h4>
        <div className={styles.inputStats}>
          {connectionLines.length > 0 && (
            <span className={styles.lineCount}>
              {connectionLines.length} connection{connectionLines.length !== 1 ? 's' : ''} ready
            </span>
          )}
        </div>
      </div>

      <div className={styles.inputSection}>
        <textarea
          ref={textareaRef}
          value={value}
          onChange={handleInputChange}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          disabled={disabled}
          className={styles.inputTextarea}
          rows={Math.max(4, lineCount)}
          maxLength={2000}
        />
        
        <div className={styles.inputControls}>
          <button
            onClick={onAdd}
            disabled={disabled || isEmpty}
            className={`${styles.addButton} ${isEmpty ? styles.disabled : ''}`}
            title={isEmpty ? 'Enter connections to add' : 'Add connections to queue (Ctrl+Enter)'}
          >
            ADD
          </button>
          
          {value.trim().length > 0 && (
            <button
              onClick={() => onChange('')}
              disabled={disabled}
              className={styles.clearButton}
              title="Clear input"
            >
              Clear
            </button>
          )}
        </div>
      </div>

      {connectionLines.length > 0 && (
        <div className={styles.inputPreview}>
          <div className={styles.previewHeader}>Preview:</div>
          <div className={styles.previewList}>
            {connectionLines.slice(0, 3).map((line, index) => (
              <div key={index} className={styles.previewItem}>
                <span className={styles.previewNumber}>{index + 1}.</span>
                <span className={styles.previewText}>{line.trim()}</span>
              </div>
            ))}
            {connectionLines.length > 3 && (
              <div className={styles.previewMore}>
                ... and {connectionLines.length - 3} more connection{connectionLines.length - 3 !== 1 ? 's' : ''}
              </div>
            )}
          </div>
        </div>
      )}

      <div className={styles.inputHints}>
        <div className={styles.hint}>
          <strong>💡 Tips:</strong>
        </div>
        <ul className={styles.hintList}>
          <li>Enter one connection per line</li>
          <li>Use component references like "D1", "R1", "U1"</li>
          <li>Examples: "Connect LED D1 to pin 5", "Connect R1 to VCC"</li>
          <li>Press Ctrl+Enter to add quickly</li>
        </ul>
      </div>
    </div>
  );
};

export default BatchConnectionInput;