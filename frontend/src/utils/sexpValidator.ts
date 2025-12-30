/**
 * Frontend S-expression validator for real-time validation and syntax checking
 * Provides immediate feedback for KiCad S-expression format compliance
 */

export enum ValidationSeverity {
  ERROR = 'error',
  WARNING = 'warning',
  INFO = 'info'
}

export interface ValidationIssue {
  severity: ValidationSeverity;
  message: string;
  line: number;
  column: number;
  length: number;
  suggestion?: string;
  context?: string;
}

export interface ValidationResult {
  isValid: boolean;
  issues: ValidationIssue[];
  statistics: {
    totalLines: number;
    totalChars: number;
    componentCount: number;
    symbolCount: number;
    netCount: number;
    parenBalance: number;
  };
}

export interface SyntaxToken {
  type: 'paren_open' | 'paren_close' | 'string' | 'number' | 'keyword' | 'identifier' | 'whitespace' | 'comment';
  value: string;
  line: number;
  column: number;
  length: number;
}

export class SExpressionValidator {
  private content: string = '';
  private lines: string[] = [];
  private tokens: SyntaxToken[] = [];
  private issues: ValidationIssue[] = [];

  constructor(content: string = '') {
    this.content = content;
    this.lines = content.split('\n');
    this.issues = [];
  }

  /**
   * Validate S-expression content and return comprehensive results
   */
  validate(): ValidationResult {
    this.issues = [];
    this.tokenize();
    
    const statistics = this.calculateStatistics();
    
    // Run validation checks
    this.validateSyntax();
    this.validateStructure();
    this.validateComponents();
    this.validateReferences();
    this.validateKiCadFormat();
    
    return {
      isValid: this.issues.filter(i => i.severity === ValidationSeverity.ERROR).length === 0,
      issues: [...this.issues],
      statistics
    };
  }

  /**
   * Tokenize the S-expression content
   */
  private tokenize(): void {
    this.tokens = [];
    
    for (let lineIndex = 0; lineIndex < this.lines.length; lineIndex++) {
      const line = this.lines[lineIndex];
      let column = 0;
      
      while (column < line.length) {
        const char = line[column];
        
        // Skip whitespace
        if (/\s/.test(char)) {
          column++;
          continue;
        }
        
        // Handle comments
        if (char === ';') {
          const commentStart = column;
          while (column < line.length && line[column] !== '\n') {
            column++;
          }
          this.tokens.push({
            type: 'comment',
            value: line.slice(commentStart, column),
            line: lineIndex + 1,
            column: commentStart + 1,
            length: column - commentStart
          });
          continue;
        }
        
        // Handle parentheses
        if (char === '(') {
          this.tokens.push({
            type: 'paren_open',
            value: '(',
            line: lineIndex + 1,
            column: column + 1,
            length: 1
          });
          column++;
          continue;
        }
        
        if (char === ')') {
          this.tokens.push({
            type: 'paren_close',
            value: ')',
            line: lineIndex + 1,
            column: column + 1,
            length: 1
          });
          column++;
          continue;
        }
        
        // Handle strings
        if (char === '"') {
          const stringStart = column;
          column++; // Skip opening quote
          let stringValue = '"';
          let escaped = false;
          
          while (column < line.length) {
            const stringChar = line[column];
            stringValue += stringChar;
            
            if (escaped) {
              escaped = false;
            } else if (stringChar === '\\') {
              escaped = true;
            } else if (stringChar === '"') {
              column++;
              break;
            }
            
            column++;
          }
          
          this.tokens.push({
            type: 'string',
            value: stringValue,
            line: lineIndex + 1,
            column: stringStart + 1,
            length: column - stringStart
          });
          continue;
        }
        
        // Handle numbers and identifiers
        const tokenStart = column;
        let tokenValue = '';
        
        while (column < line.length && !/[\s()]/.test(line[column])) {
          tokenValue += line[column];
          column++;
        }
        
        const tokenType = this.getTokenType(tokenValue);
        
        this.tokens.push({
          type: tokenType,
          value: tokenValue,
          line: lineIndex + 1,
          column: tokenStart + 1,
          length: tokenValue.length
        });
      }
    }
  }

  /**
   * Determine token type based on value
   */
  private getTokenType(value: string): SyntaxToken['type'] {
    // Check if it's a number
    if (/^-?\d+(\.\d+)?$/.test(value)) {
      return 'number';
    }
    
    // Check if it's a KiCad keyword
    const keywords = [
      'kicad_sch', 'version', 'generator', 'uuid', 'paper', 'title_block',
      'lib_symbols', 'symbol', 'property', 'at', 'effects', 'font', 'size',
      'stroke', 'width', 'fill', 'type', 'pts', 'xy', 'pin', 'wire', 'junction',
      'no_connect', 'global_label', 'hierarchical_label', 'sheet_instances',
      'path', 'page', 'lib_id', 'reference', 'value', 'footprint', 'datasheet',
      'description', 'pins', 'in_bom', 'on_board', 'fields_autoplaced'
    ];
    
    if (keywords.includes(value.toLowerCase())) {
      return 'keyword';
    }
    
    return 'identifier';
  }

  /**
   * Calculate content statistics
   */
  private calculateStatistics(): ValidationResult['statistics'] {
    const parenBalance = this.tokens.reduce((balance, token) => {
      if (token.type === 'paren_open') return balance + 1;
      if (token.type === 'paren_close') return balance - 1;
      return balance;
    }, 0);
    
    // Count components (rough estimate)
    const componentCount = this.tokens.filter(token => 
      token.type === 'string' && /^[A-Z]+\d+$/.test(token.value.slice(1, -1))
    ).length;
    
    // Count symbols
    const symbolCount = this.content.split('(symbol ').length - 1;
    
    // Count nets (rough estimate)
    const netCount = this.content.split('(net ').length - 1;
    
    return {
      totalLines: this.lines.length,
      totalChars: this.content.length,
      componentCount,
      symbolCount,
      netCount,
      parenBalance
    };
  }

  /**
   * Validate basic S-expression syntax
   */
  private validateSyntax(): void {
    let parenStack: SyntaxToken[] = [];
    let inString = false;
    
    for (const token of this.tokens) {
      if (token.type === 'string') {
        // Validate string syntax
        if (!token.value.startsWith('"') || !token.value.endsWith('"')) {
          this.addIssue(
            ValidationSeverity.ERROR,
            'Unterminated string literal',
            token.line,
            token.column,
            token.length,
            'Ensure strings are properly quoted'
          );
        }
      } else if (token.type === 'paren_open') {
        parenStack.push(token);
      } else if (token.type === 'paren_close') {
        if (parenStack.length === 0) {
          this.addIssue(
            ValidationSeverity.ERROR,
            'Unmatched closing parenthesis',
            token.line,
            token.column,
            token.length,
            'Remove extra closing parenthesis or add matching opening parenthesis'
          );
        } else {
          parenStack.pop();
        }
      }
    }
    
    // Check for unmatched opening parentheses
    for (const openParen of parenStack) {
      this.addIssue(
        ValidationSeverity.ERROR,
        'Unmatched opening parenthesis',
        openParen.line,
        openParen.column,
        openParen.length,
        'Add matching closing parenthesis'
      );
    }
  }

  /**
   * Validate KiCad S-expression structure
   */
  private validateStructure(): void {
    // Check for required root element
    if (!this.content.trim().startsWith('(kicad_sch')) {
      this.addIssue(
        ValidationSeverity.ERROR,
        'Missing required root element (kicad_sch)',
        1,
        1,
        1,
        'S-expression must start with (kicad_sch'
      );
    }
    
    // Check for required sections
    const requiredSections = ['version', 'generator', 'uuid', 'paper', 'title_block'];
    
    for (const section of requiredSections) {
      if (!this.content.includes(`(${section}`)) {
        this.addIssue(
          ValidationSeverity.ERROR,
          `Missing required section: ${section}`,
          1,
          1,
          1,
          `Add (${section} ...) section to the schematic`
        );
      }
    }
    
    // Check version format
    const versionMatch = this.content.match(/\(version\s+(\d{8})\)/);
    if (!versionMatch) {
      this.addIssue(
        ValidationSeverity.WARNING,
        'Invalid or missing version format',
        1,
        1,
        1,
        'Version should be in YYYYMMDD format'
      );
    }
    
    // Check UUID format
    const uuidPattern = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/;
    if (!uuidPattern.test(this.content)) {
      this.addIssue(
        ValidationSeverity.WARNING,
        'No valid UUIDs found',
        1,
        1,
        1,
        'Each element should have a valid UUID'
      );
    }
  }

  /**
   * Validate component definitions
   */
  private validateComponents(): void {
    // Find all component references
    const referencePattern = /\(property\s+"Reference"\s+"([^"]+)"/g;
    const references = new Set<string>();
    const duplicates = new Set<string>();
    
    let match;
    while ((match = referencePattern.exec(this.content)) !== null) {
      const reference = match[1];
      
      // Validate reference format
      if (!/^[A-Z]+\d+$/.test(reference)) {
        const lineNumber = this.getLineNumber(match.index || 0);
        this.addIssue(
          ValidationSeverity.WARNING,
          `Invalid component reference format: ${reference}`,
          lineNumber,
          1,
          reference.length,
          'Use format: R1, C2, U3, etc.'
        );
      }
      
      // Check for duplicates
      if (references.has(reference)) {
        duplicates.add(reference);
      } else {
        references.add(reference);
      }
    }
    
    // Report duplicates
    duplicates.forEach(duplicate => {
      this.addIssue(
        ValidationSeverity.ERROR,
        `Duplicate component reference: ${duplicate}`,
        1,
        1,
        duplicate.length,
        'Each component reference must be unique'
      );
    });
  }

  /**
   * Validate symbol and footprint references
   */
  private validateReferences(): void {
    // Validate symbol references
    const symbolPattern = /\(lib_id\s+"([^"]+)"\)/g;
    let match;
    while ((match = symbolPattern.exec(this.content)) !== null) {
      const libId = match[1];
      if (!libId.includes(':')) {
        const lineNumber = this.getLineNumber(match.index || 0);
        this.addIssue(
          ValidationSeverity.WARNING,
          `Invalid symbol reference format: ${libId}`,
          lineNumber,
          1,
          libId.length,
          'Use format: LibraryName:SymbolName'
        );
      }
    }
    
    // Validate footprint references
    const footprintPattern = /\(property\s+"Footprint"\s+"([^"]+)"/g;
    while ((match = footprintPattern.exec(this.content)) !== null) {
      const footprint = match[1];
      if (footprint && !footprint.includes(':')) {
        const lineNumber = this.getLineNumber(match.index || 0);
        this.addIssue(
          ValidationSeverity.INFO,
          `Footprint reference may need library prefix: ${footprint}`,
          lineNumber,
          1,
          footprint.length,
          'Consider using LibraryName:FootprintName format'
        );
      }
    }
  }

  /**
   * Validate KiCad-specific format requirements
   */
  private validateKiCadFormat(): void {
    // Check for proper paper size
    const paperMatch = this.content.match(/\(paper\s+"([^"]+)"/);
    if (paperMatch) {
      const paperSize = paperMatch[1];
      const validSizes = ['A0', 'A1', 'A2', 'A3', 'A4', 'A5', 'User'];
      if (!validSizes.includes(paperSize)) {
        const lineNumber = this.getLineNumber(paperMatch.index || 0);
        this.addIssue(
          ValidationSeverity.WARNING,
          `Invalid paper size: ${paperSize}`,
          lineNumber,
          1,
          paperSize.length,
          `Use one of: ${validSizes.join(', ')}`
        );
      }
    }
    
    // Check for proper coordinate format
    const coordinatePattern = /\(at\s+([^)]+)\)/g;
    let match;
    while ((match = coordinatePattern.exec(this.content)) !== null) {
      const coords = match[1].trim();
      const coordParts = coords.split(/\s+/);
      
      if (coordParts.length < 2) {
        const lineNumber = this.getLineNumber(match.index || 0);
        this.addIssue(
          ValidationSeverity.WARNING,
          'Coordinate should have at least X and Y values',
          lineNumber,
          1,
          coords.length,
          'Format: (at x y [rotation])'
        );
      }
    }
  }

  /**
   * Get line number for a character position
   */
  private getLineNumber(position: number): number {
    let lineNumber = 1;
    let currentPos = 0;
    
    for (const line of this.lines) {
      currentPos += line.length + 1; // +1 for newline
      if (currentPos > position) {
        break;
      }
      lineNumber++;
    }
    
    return lineNumber;
  }

  /**
   * Add validation issue
   */
  private addIssue(
    severity: ValidationSeverity,
    message: string,
    line: number,
    column: number,
    length: number,
    suggestion?: string
  ): void {
    this.issues.push({
      severity,
      message,
      line,
      column,
      length,
      suggestion,
      context: this.lines[line - 1]?.substring(Math.max(0, column - 10), column + length + 10)
    });
  }

  /**
   * Get syntax highlighting tokens for rendering
   */
  getSyntaxTokens(): SyntaxToken[] {
    if (this.tokens.length === 0) {
      this.tokenize();
    }
    return [...this.tokens];
  }

  /**
   * Get validation issues for a specific line
   */
  getIssuesForLine(lineNumber: number): ValidationIssue[] {
    return this.issues.filter(issue => issue.line === lineNumber);
  }

  /**
   * Get validation issues by severity
   */
  getIssuesBySeverity(severity: ValidationSeverity): ValidationIssue[] {
    return this.issues.filter(issue => issue.severity === severity);
  }

  /**
   * Format validation result for display
   */
  static formatValidationResult(result: ValidationResult): string {
    const { isValid, issues, statistics } = result;
    
    let report = `Validation Result: ${isValid ? 'VALID' : 'INVALID'}\n\n`;
    
    report += `Statistics:\n`;
    report += `  Lines: ${statistics.totalLines}\n`;
    report += `  Characters: ${statistics.totalChars}\n`;
    report += `  Components: ${statistics.componentCount}\n`;
    report += `  Symbols: ${statistics.symbolCount}\n`;
    report += `  Nets: ${statistics.netCount}\n`;
    report += `  Parentheses Balance: ${statistics.parenBalance === 0 ? 'Balanced' : `Unbalanced (${statistics.parenBalance})`}\n\n`;
    
    if (issues.length > 0) {
      report += `Issues Found:\n`;
      
      const errors = issues.filter(i => i.severity === ValidationSeverity.ERROR);
      const warnings = issues.filter(i => i.severity === ValidationSeverity.WARNING);
      const info = issues.filter(i => i.severity === ValidationSeverity.INFO);
      
      if (errors.length > 0) {
        report += `\n  Errors (${errors.length}):\n`;
        errors.forEach(issue => {
          report += `    Line ${issue.line}: ${issue.message}\n`;
          if (issue.suggestion) {
            report += `      Suggestion: ${issue.suggestion}\n`;
          }
        });
      }
      
      if (warnings.length > 0) {
        report += `\n  Warnings (${warnings.length}):\n`;
        warnings.forEach(issue => {
          report += `    Line ${issue.line}: ${issue.message}\n`;
          if (issue.suggestion) {
            report += `      Suggestion: ${issue.suggestion}\n`;
          }
        });
      }
      
      if (info.length > 0) {
        report += `\n  Info (${info.length}):\n`;
        info.forEach(issue => {
          report += `    Line ${issue.line}: ${issue.message}\n`;
        });
      }
    } else {
      report += `No issues found.\n`;
    }
    
    return report;
  }
}

/**
 * Convenience function for quick validation
 */
export function validateSExpression(content: string): ValidationResult {
  const validator = new SExpressionValidator(content);
  return validator.validate();
}

/**
 * Real-time validation for text editor
 */
export function validateAsYouType(content: string, debounceMs: number = 500): Promise<ValidationResult> {
  return new Promise((resolve) => {
    setTimeout(() => {
      resolve(validateSExpression(content));
    }, debounceMs);
  });
}