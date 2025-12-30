import React, { useState, useRef, useEffect, useMemo } from 'react';
import { 
  Copy, Download, Search, Maximize2, Minimize2, Settings, 
  FileText, Hash, Eye, EyeOff, RotateCcw, Clipboard, Check,
  AlertTriangle, AlertCircle, Info, Zap, Activity, ChevronDown,
  ChevronRight, RefreshCw
} from 'lucide-react';

// Import the interface from types
import { SExpressionPreviewProps } from '../../types/bom';

// Import validation utilities
import { 
  SExpressionValidator, 
  ValidationResult, 
  ValidationIssue, 
  ValidationSeverity,
  validateSExpression,
  SyntaxToken
} from '../../utils/sexpValidator';

// Keep the existing interface for backward compatibility
interface LocalSExpressionPreviewProps {
  content: string;
  filename?: string;
  isVisible: boolean;
  onClose: () => void;
  onDownload?: () => void;
}

interface SearchResult {
  line: number;
  column: number;
  text: string;
}

const SExpressionPreview: React.FC<LocalSExpressionPreviewProps> = ({ 
  content, 
  filename = 'schematic.kicad_sch',
  isVisible,
  onClose,
  onDownload 
}) => {
  const [searchTerm, setSearchTerm] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);
  const [currentSearchIndex, setCurrentSearchIndex] = useState(0);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [showLineNumbers, setShowLineNumbers] = useState(true);
  const [wordWrap, setWordWrap] = useState(false);
  const [fontSize, setFontSize] = useState(14);
  const [tabSize, setTabSize] = useState(2);
  const [highlightBrackets, setHighlightBrackets] = useState(true);
  const [copied, setCopied] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [showValidation, setShowValidation] = useState(true);
  const [showIssuesSummary, setShowIssuesSummary] = useState(true);
  const [validationResult, setValidationResult] = useState<ValidationResult | null>(null);
  const [hoveredLine, setHoveredLine] = useState<number | null>(null);
  const [isValidating, setIsValidating] = useState(false);
  
  const textAreaRef = useRef<HTMLTextAreaElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const validatorRef = useRef<SExpressionValidator | null>(null);

  const lines = content.split('\n');
  const totalLines = lines.length;
  const totalChars = content.length;
  const fileSizeKB = (totalChars / 1024).toFixed(1);

  // Memoized validation
  const memoizedValidation = useMemo(() => {
    if (!content.trim()) return null;
    return validateSExpression(content);
  }, [content]);

  // Update validation result when content changes
  useEffect(() => {
    if (memoizedValidation) {
      setValidationResult(memoizedValidation);
    }
  }, [memoizedValidation]);

  // Initialize validator
  useEffect(() => {
    if (content) {
      validatorRef.current = new SExpressionValidator(content);
    }
  }, [content]);

  // Real-time validation
  const runValidation = async () => {
    if (!content.trim()) return;
    
    setIsValidating(true);
    
    try {
      await new Promise(resolve => setTimeout(resolve, 100)); // Small delay for UX
      const result = validateSExpression(content);
      setValidationResult(result);
    } catch (error) {
      console.error('Validation error:', error);
    } finally {
      setIsValidating(false);
    }
  };

  // Search functionality
  useEffect(() => {
    if (searchTerm) {
      const results: SearchResult[] = [];
      const searchRegex = new RegExp(searchTerm.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi');
      
      lines.forEach((line, lineIndex) => {
        let match;
        while ((match = searchRegex.exec(line)) !== null) {
          results.push({
            line: lineIndex + 1,
            column: match.index + 1,
            text: match[0]
          });
        }
      });
      
      setSearchResults(results);
      setCurrentSearchIndex(0);
    } else {
      setSearchResults([]);
      setCurrentSearchIndex(0);
    }
  }, [searchTerm, content]);

  // Scroll to search result
  const scrollToResult = (index: number) => {
    if (searchResults.length === 0 || !textAreaRef.current) return;
    
    const result = searchResults[index];
    const lineHeight = parseInt(getComputedStyle(textAreaRef.current).lineHeight);
    const scrollTop = (result.line - 1) * lineHeight - textAreaRef.current.clientHeight / 2;
    
    textAreaRef.current.scrollTop = Math.max(0, scrollTop);
    setCurrentSearchIndex(index);
  };

  // Navigate search results
  const nextResult = () => {
    if (searchResults.length > 0) {
      const nextIndex = (currentSearchIndex + 1) % searchResults.length;
      scrollToResult(nextIndex);
    }
  };

  const previousResult = () => {
    if (searchResults.length > 0) {
      const prevIndex = currentSearchIndex === 0 ? searchResults.length - 1 : currentSearchIndex - 1;
      scrollToResult(prevIndex);
    }
  };

  // Copy to clipboard
  const copyToClipboard = async () => {
    try {
      await navigator.clipboard.writeText(content);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error('Failed to copy to clipboard:', err);
    }
  };

  // Download file
  const downloadFile = () => {
    try {
      // Call onDownload callback if provided
      if (onDownload) {
        onDownload();
      } else {
        // Default download behavior with enhanced MIME type
        const blob = new Blob([content], { 
          type: filename.endsWith('.kicad_sch') ? 'application/octet-stream' : 'text/plain' 
        });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename.endsWith('.kicad_sch') ? filename : `${filename}.kicad_sch`;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      }
    } catch (error) {
      console.error('Download failed:', error);
    }
  };

  // Enhanced syntax highlighting with validation
  const highlightSyntax = (text: string): string => {
    if (!highlightBrackets) return text;
    
    let highlightedText = text;
    
    // Get validation issues for line highlighting
    const issuesByLine = validationResult?.issues.reduce((acc, issue) => {
      if (!acc[issue.line]) acc[issue.line] = [];
      acc[issue.line].push(issue);
      return acc;
    }, {} as Record<number, ValidationIssue[]>) || {};
    
    // Enhanced syntax highlighting with more comprehensive patterns
    highlightedText = highlightedText
      // Parentheses with different colors for nesting depth
      .replace(/(\()/g, '<span class="text-blue-600 font-bold hover:bg-blue-100 cursor-pointer">$1</span>')
      .replace(/(\))/g, '<span class="text-blue-600 font-bold hover:bg-blue-100 cursor-pointer">$1</span>')
      
      // Strings with better highlighting
      .replace(/"([^"]*)"/g, '<span class="text-green-600 bg-green-50 px-1 rounded">"$1"</span>')
      
      // Numbers (integers and floats)
      .replace(/\b(-?\d+\.?\d*)\b/g, '<span class="text-purple-600 font-medium">$1</span>')
      
      // KiCad keywords with categories
      .replace(/\b(kicad_sch|version|generator|uuid)\b/g, '<span class="text-red-600 font-bold">$1</span>')
      .replace(/\b(paper|title_block|lib_symbols|sheet_instances)\b/g, '<span class="text-orange-600 font-semibold">$1</span>')
      .replace(/\b(symbol|property|at|effects|font|size|stroke|width|fill|type|pts|xy|pin|wire|junction)\b/g, '<span class="text-indigo-600 font-medium">$1</span>')
      .replace(/\b(Reference|Value|Footprint|Datasheet|Description|lib_id|in_bom|on_board)\b/g, '<span class="text-teal-600 font-medium">$1</span>')
      
      // Component references (R1, C2, U3, etc.)
      .replace(/\b([A-Z]+\d+)\b/g, '<span class="text-cyan-600 font-bold bg-cyan-50 px-1 rounded">$1</span>')
      
      // UUIDs
      .replace(/\b([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\b/g, '<span class="text-gray-500 font-mono text-sm">$1</span>')
      
      // Comments
      .replace(/;(.*)$/gm, '<span class="text-gray-400 italic">$&</span>');
    
    return highlightedText;
  };

  // Get validation issues for a specific line
  const getIssuesForLine = (lineNumber: number): ValidationIssue[] => {
    if (!validationResult) return [];
    return validationResult.issues.filter(issue => issue.line === lineNumber);
  };

  // Get severity icon
  const getSeverityIcon = (severity: ValidationSeverity) => {
    switch (severity) {
      case ValidationSeverity.ERROR:
        return <AlertCircle className="w-4 h-4 text-red-500" />;
      case ValidationSeverity.WARNING:
        return <AlertTriangle className="w-4 h-4 text-yellow-500" />;
      case ValidationSeverity.INFO:
        return <Info className="w-4 h-4 text-blue-500" />;
      default:
        return null;
    }
  };

  // Get severity color classes
  const getSeverityColors = (severity: ValidationSeverity) => {
    switch (severity) {
      case ValidationSeverity.ERROR:
        return { bg: 'bg-red-50', border: 'border-red-200', text: 'text-red-700' };
      case ValidationSeverity.WARNING:
        return { bg: 'bg-yellow-50', border: 'border-yellow-200', text: 'text-yellow-700' };
      case ValidationSeverity.INFO:
        return { bg: 'bg-blue-50', border: 'border-blue-200', text: 'text-blue-700' };
      default:
        return { bg: 'bg-gray-50', border: 'border-gray-200', text: 'text-gray-700' };
    }
  };

  // Generate enhanced line numbers with validation indicators
  const generateLineNumbers = () => {
    return Array.from({ length: totalLines }, (_, i) => {
      const lineNumber = i + 1;
      const issues = getIssuesForLine(lineNumber);
      const hasError = issues.some(issue => issue.severity === ValidationSeverity.ERROR);
      const hasWarning = issues.some(issue => issue.severity === ValidationSeverity.WARNING);
      const hasInfo = issues.some(issue => issue.severity === ValidationSeverity.INFO);
      
      let indicatorClass = '';
      let title = '';
      
      if (hasError) {
        indicatorClass = 'bg-red-100 border-l-2 border-red-500 text-red-700';
        title = `Line ${lineNumber} has errors`;
      } else if (hasWarning) {
        indicatorClass = 'bg-yellow-100 border-l-2 border-yellow-500 text-yellow-700';
        title = `Line ${lineNumber} has warnings`;
      } else if (hasInfo) {
        indicatorClass = 'bg-blue-100 border-l-2 border-blue-500 text-blue-700';
        title = `Line ${lineNumber} has info`;
      }
      
      return `<div class="text-gray-400 text-right pr-2 select-none hover:bg-gray-100 cursor-pointer ${indicatorClass}" title="${title}" data-line="${lineNumber}">${lineNumber}</div>`;
    }).join('');
  };

  if (!isVisible) return null;

  return (
    <div className={`fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4 ${isFullscreen ? 'p-0' : ''}`}>
      <div 
        ref={containerRef}
        className={`bg-white rounded-lg shadow-2xl flex flex-col ${
          isFullscreen ? 'w-full h-full rounded-none' : 'w-full max-w-6xl h-5/6'
        }`}
      >
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-gray-200 bg-gray-50 rounded-t-lg">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2">
              <FileText className="w-5 h-5 text-blue-600" />
              <h3 className="text-lg font-semibold text-gray-900">S-Expression Preview</h3>
              {isValidating && (
                <RefreshCw className="w-4 h-4 text-blue-500 animate-spin" />
              )}
            </div>
            <div className="text-sm text-gray-600">
              {filename} • {fileSizeKB} KB • {totalLines.toLocaleString()} lines
              {validationResult && (
                <>
                  • {validationResult.statistics.componentCount} components
                  • {validationResult.statistics.symbolCount} symbols
                  • {validationResult.statistics.netCount} nets
                </>
              )}
            </div>
            
            {/* Validation Status */}
            {validationResult && (
              <div className="flex items-center gap-2">
                {validationResult.isValid ? (
                  <div className="flex items-center gap-1 px-2 py-1 bg-green-100 text-green-700 rounded-md text-sm">
                    <Check className="w-4 h-4" />
                    Valid
                  </div>
                ) : (
                  <div className="flex items-center gap-1 px-2 py-1 bg-red-100 text-red-700 rounded-md text-sm">
                    <AlertCircle className="w-4 h-4" />
                    {validationResult.issues.filter(i => i.severity === ValidationSeverity.ERROR).length} Error(s)
                  </div>
                )}
                
                {validationResult.issues.filter(i => i.severity === ValidationSeverity.WARNING).length > 0 && (
                  <div className="flex items-center gap-1 px-2 py-1 bg-yellow-100 text-yellow-700 rounded-md text-sm">
                    <AlertTriangle className="w-4 h-4" />
                    {validationResult.issues.filter(i => i.severity === ValidationSeverity.WARNING).length} Warning(s)
                  </div>
                )}
              </div>
            )}
          </div>
          
          <div className="flex items-center gap-2">
            <button
              onClick={runValidation}
              className="p-2 text-gray-600 hover:text-gray-800 hover:bg-gray-200 rounded"
              title="Re-validate"
              disabled={isValidating}
            >
              <RefreshCw className={`w-4 h-4 ${isValidating ? 'animate-spin' : ''}`} />
            </button>
            
            <button
              onClick={() => setShowValidation(!showValidation)}
              className="p-2 text-gray-600 hover:text-gray-800 hover:bg-gray-200 rounded"
              title={showValidation ? 'Hide Validation' : 'Show Validation'}
            >
              {showValidation ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
            </button>
            
            <button
              onClick={() => setShowSettings(!showSettings)}
              className="p-2 text-gray-600 hover:text-gray-800 hover:bg-gray-200 rounded"
              title="Settings"
            >
              <Settings className="w-4 h-4" />
            </button>
            
            <button
              onClick={() => setIsFullscreen(!isFullscreen)}
              className="p-2 text-gray-600 hover:text-gray-800 hover:bg-gray-200 rounded"
              title={isFullscreen ? 'Exit Fullscreen' : 'Fullscreen'}
            >
              {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
            </button>
            
            <button
              onClick={onClose}
              className="p-2 text-gray-600 hover:text-gray-800 hover:bg-gray-200 rounded"
              title="Close"
            >
              ×
            </button>
          </div>
        </div>

        {/* Toolbar */}
        <div className="flex items-center justify-between p-3 border-b border-gray-200 bg-gray-50">
          {/* Search */}
          <div className="flex items-center gap-3">
            <div className="relative">
              <Search className="w-4 h-4 absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search in content..."
                className="pl-10 pr-4 py-2 border border-gray-300 rounded-lg text-sm w-64 focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              />
            </div>
            
            {searchResults.length > 0 && (
              <div className="flex items-center gap-2">
                <span className="text-sm text-gray-600">
                  {currentSearchIndex + 1} of {searchResults.length}
                </span>
                <button
                  onClick={previousResult}
                  className="p-1 text-gray-600 hover:text-gray-800 hover:bg-gray-200 rounded"
                  title="Previous"
                >
                  ↑
                </button>
                <button
                  onClick={nextResult}
                  className="p-1 text-gray-600 hover:text-gray-800 hover:bg-gray-200 rounded"
                  title="Next"
                >
                  ↓
                </button>
              </div>
            )}
          </div>

          {/* Actions */}
          <div className="flex items-center gap-2">
            <button
              onClick={copyToClipboard}
              className={`flex items-center gap-2 px-3 py-2 text-sm rounded-lg transition-colors ${
                copied 
                  ? 'bg-green-600 text-white hover:bg-green-700' 
                  : 'bg-blue-600 text-white hover:bg-blue-700'
              }`}
            >
              {copied ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
              {copied ? 'Copied!' : 'Copy All'}
            </button>
            
            <button
              onClick={downloadFile}
              className="flex items-center gap-2 px-3 py-2 text-sm bg-green-600 text-white rounded-lg hover:bg-green-700 transition-colors"
              title={`Download ${filename.endsWith('.kicad_sch') ? filename : filename + '.kicad_sch'}`}
            >
              <Download className="w-4 h-4" />
              Download .kicad_sch
            </button>
          </div>
        </div>

        {/* Settings Panel */}
        {showSettings && (
          <div className="p-4 border-b border-gray-200 bg-gray-50">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={showLineNumbers}
                  onChange={(e) => setShowLineNumbers(e.target.checked)}
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded"
                />
                <span className="text-sm">Line Numbers</span>
              </label>
              
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={wordWrap}
                  onChange={(e) => setWordWrap(e.target.checked)}
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded"
                />
                <span className="text-sm">Word Wrap</span>
              </label>
              
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={highlightBrackets}
                  onChange={(e) => setHighlightBrackets(e.target.checked)}
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded"
                />
                <span className="text-sm">Syntax Highlighting</span>
              </label>
              
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={showValidation}
                  onChange={(e) => setShowValidation(e.target.checked)}
                  className="w-4 h-4 text-blue-600 border-gray-300 rounded"
                />
                <span className="text-sm">Show Validation</span>
              </label>
              
              <div className="flex items-center gap-2">
                <span className="text-sm">Font Size:</span>
                <select
                  value={fontSize}
                  onChange={(e) => setFontSize(parseInt(e.target.value))}
                  className="text-sm border border-gray-300 rounded px-2 py-1"
                >
                  <option value={12}>12px</option>
                  <option value={14}>14px</option>
                  <option value={16}>16px</option>
                  <option value={18}>18px</option>
                </select>
              </div>
            </div>
          </div>
        )}

        {/* Validation Panel */}
        {showValidation && validationResult && (
          <div className="border-b border-gray-200 bg-gray-50">
            {/* Validation Summary */}
            <div className="p-4">
              <div className="flex items-center justify-between mb-3">
                <h4 className="text-sm font-semibold text-gray-900 flex items-center gap-2">
                  <Activity className="w-4 h-4" />
                  Validation Results
                </h4>
                <button
                  onClick={() => setShowIssuesSummary(!showIssuesSummary)}
                  className="text-sm text-blue-600 hover:text-blue-800 flex items-center gap-1"
                >
                  {showIssuesSummary ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
                  {showIssuesSummary ? 'Hide' : 'Show'} Issues
                </button>
              </div>
              
              {/* Statistics */}
              <div className="grid grid-cols-2 md:grid-cols-6 gap-4 mb-3">
                <div className="text-center p-2 bg-white rounded border">
                  <div className="text-lg font-semibold text-blue-600">{validationResult.statistics.componentCount}</div>
                  <div className="text-xs text-gray-500">Components</div>
                </div>
                <div className="text-center p-2 bg-white rounded border">
                  <div className="text-lg font-semibold text-purple-600">{validationResult.statistics.symbolCount}</div>
                  <div className="text-xs text-gray-500">Symbols</div>
                </div>
                <div className="text-center p-2 bg-white rounded border">
                  <div className="text-lg font-semibold text-green-600">{validationResult.statistics.netCount}</div>
                  <div className="text-xs text-gray-500">Nets</div>
                </div>
                <div className="text-center p-2 bg-white rounded border">
                  <div className={`text-lg font-semibold ${validationResult.statistics.parenBalance === 0 ? 'text-green-600' : 'text-red-600'}`}>
                    {validationResult.statistics.parenBalance === 0 ? '✓' : validationResult.statistics.parenBalance}
                  </div>
                  <div className="text-xs text-gray-500">Parens</div>
                </div>
                <div className="text-center p-2 bg-white rounded border">
                  <div className="text-lg font-semibold text-red-600">
                    {validationResult.issues.filter(i => i.severity === ValidationSeverity.ERROR).length}
                  </div>
                  <div className="text-xs text-gray-500">Errors</div>
                </div>
                <div className="text-center p-2 bg-white rounded border">
                  <div className="text-lg font-semibold text-yellow-600">
                    {validationResult.issues.filter(i => i.severity === ValidationSeverity.WARNING).length}
                  </div>
                  <div className="text-xs text-gray-500">Warnings</div>
                </div>
              </div>
              
              {/* Issues List */}
              {showIssuesSummary && validationResult.issues.length > 0 && (
                <div className="space-y-2 max-h-64 overflow-y-auto">
                  {validationResult.issues.map((issue, index) => {
                    const colors = getSeverityColors(issue.severity);
                    return (
                      <div
                        key={index}
                        className={`p-3 rounded-lg border ${colors.bg} ${colors.border}`}
                      >
                        <div className="flex items-start gap-2">
                          {getSeverityIcon(issue.severity)}
                          <div className="flex-1">
                            <div className={`text-sm font-medium ${colors.text}`}>
                              Line {issue.line}: {issue.message}
                            </div>
                            {issue.suggestion && (
                              <div className="text-xs text-gray-600 mt-1">
                                💡 {issue.suggestion}
                              </div>
                            )}
                            {issue.context && (
                              <div className="text-xs text-gray-500 mt-1 font-mono bg-gray-100 p-1 rounded">
                                {issue.context}
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Content Area */}
        <div className="flex-1 overflow-hidden">
          <div className="h-full flex">
            {/* Line Numbers */}
            {showLineNumbers && (
              <div 
                className="bg-gray-100 border-r border-gray-300 overflow-hidden"
                style={{ fontSize: `${fontSize}px`, fontFamily: 'Monaco, Consolas, "Liberation Mono", monospace' }}
              >
                <div 
                  className="p-3 whitespace-pre leading-relaxed"
                  dangerouslySetInnerHTML={{ __html: generateLineNumbers() }}
                />
              </div>
            )}

            {/* Code Content */}
            <div className="flex-1 overflow-auto">
              {highlightBrackets ? (
                <pre
                  className="p-3 h-full overflow-auto whitespace-pre leading-relaxed font-mono"
                  style={{ 
                    fontSize: `${fontSize}px`,
                    whiteSpace: wordWrap ? 'pre-wrap' : 'pre',
                    tabSize: tabSize
                  }}
                  dangerouslySetInnerHTML={{ __html: highlightSyntax(content) }}
                />
              ) : (
                <textarea
                  ref={textAreaRef}
                  value={content}
                  readOnly
                  className="w-full h-full p-3 font-mono border-none resize-none focus:outline-none leading-relaxed"
                  style={{ 
                    fontSize: `${fontSize}px`,
                    whiteSpace: wordWrap ? 'pre-wrap' : 'pre',
                    tabSize: tabSize
                  }}
                />
              )}
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="flex items-center justify-between p-3 border-t border-gray-200 bg-gray-50 text-sm text-gray-600">
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-1">
              <Hash className="w-4 h-4" />
              Lines: {totalLines.toLocaleString()}
            </div>
            <div>Characters: {totalChars.toLocaleString()}</div>
            <div>Size: {fileSizeKB} KB</div>
            {validationResult && (
              <>
                <div className="text-blue-600">
                  Components: {validationResult.statistics.componentCount}
                </div>
                <div className="text-purple-600">
                  Symbols: {validationResult.statistics.symbolCount}
                </div>
                {validationResult.statistics.parenBalance !== 0 && (
                  <div className="text-red-600">
                    Unbalanced: {validationResult.statistics.parenBalance}
                  </div>
                )}
              </>
            )}
          </div>
          
          <div className="flex items-center gap-4">
            {searchResults.length > 0 && (
              <div className="text-blue-600">
                Found {searchResults.length} matches for "{searchTerm}"
              </div>
            )}
            
            {validationResult && (
              <div className="flex items-center gap-2">
                {validationResult.issues.filter(i => i.severity === ValidationSeverity.ERROR).length > 0 && (
                  <div className="flex items-center gap-1 text-red-600">
                    <AlertCircle className="w-4 h-4" />
                    {validationResult.issues.filter(i => i.severity === ValidationSeverity.ERROR).length}
                  </div>
                )}
                {validationResult.issues.filter(i => i.severity === ValidationSeverity.WARNING).length > 0 && (
                  <div className="flex items-center gap-1 text-yellow-600">
                    <AlertTriangle className="w-4 h-4" />
                    {validationResult.issues.filter(i => i.severity === ValidationSeverity.WARNING).length}
                  </div>
                )}
                {validationResult.isValid && (
                  <div className="flex items-center gap-1 text-green-600">
                    <Check className="w-4 h-4" />
                    Valid
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};

export default SExpressionPreview;