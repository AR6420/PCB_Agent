"""
LLM response parser for KiCad S-expression content.
Extracts, validates, and cleans LLM responses for KiCad compatibility.
"""

import logging
import re
import json
from typing import List, Dict, Any, Optional, Tuple
import uuid

logger = logging.getLogger(__name__)

class LLMResponseParser:
    """
    Parser for LLM-generated KiCad S-expression content.
    Handles extraction, validation, and cleanup of LLM responses.
    """
    
    def __init__(self):
        """Initialize the LLM response parser."""
        self.validation_patterns = self._build_validation_patterns()
        self.cleanup_rules = self._build_cleanup_rules()
        self.required_sections = [
            '(kicad_sch',
            '(lib_symbols',
            '(sheet_instances',
            '(symbol_instances'
        ]
    
    def _build_validation_patterns(self) -> Dict[str, str]:
        """Build validation patterns for KiCad S-expressions."""
        return {
            'kicad_header': r'\(kicad_sch\s+\(version\s+\d+\)',
            'uuid_format': r'uuid\s+"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"',
            'lib_symbols_start': r'\(lib_symbols',
            'symbol_definition': r'\(symbol\s+"[^"]+"\s+\([^)]+\)',
            'polyline_coords': r'\(xy\s+-?\d+\.?\d*\s+-?\d+\.?\d*\)',
            'stroke_width': r'\(stroke\s+\(width\s+\d+\.?\d*\)',
            'pin_definition': r'\(pin\s+\w+\s+\w+',
            'property_definition': r'\(property\s+"[^"]+"\s+"[^"]*"'
        }
    
    def _build_cleanup_rules(self) -> List[Tuple[str, str]]:
        """Build cleanup rules for LLM responses."""
        return [
            # Remove markdown code blocks
            (r'```[\w]*\n', ''),
            (r'\n```', ''),
            
            # Remove explanatory text before S-expression
            (r'^[^(]*(?=\(kicad_sch)', ''),
            
            # Remove trailing explanatory text
            (r'\)\s*\n\n.*$', ')'),
            
            # Fix common spacing issues
            (r'\(\s+', '('),
            (r'\s+\)', ')'),
            
            # Fix quote issues
            (r'"\s+"', '" "'),
            (r'"\s*\n\s*"', '" "'),
            
            # Remove duplicate newlines
            (r'\n\s*\n\s*\n', '\n\n'),
            
            # Fix coordinate formatting
            (r'\(xy\s+([+-]?\d+\.?\d*)\s+([+-]?\d+\.?\d*)\s*\)', r'(xy \1 \2)'),
        ]
    
    def extract_schematic_content(self, llm_response: str) -> str:
        """
        Extract KiCad schematic content from LLM response.
        
        Args:
            llm_response: Raw LLM response text
            
        Returns:
            Clean KiCad schematic content
            
        Raises:
            ValueError: If no valid schematic content found
        """
        logger.info("🔍 Extracting schematic content from LLM response")
        
        if not llm_response or not llm_response.strip():
            raise ValueError("Empty LLM response")
        
        # Find the start of the KiCad schematic
        kicad_start = self._find_kicad_start(llm_response)
        if kicad_start == -1:
            raise ValueError("No KiCad schematic found in response")
        
        # Extract the S-expression content
        schematic_content = self._extract_s_expression(llm_response, kicad_start)
        
        # Clean up the content
        cleaned_content = self._clean_schematic_content(schematic_content)
        
        # Validate the extracted content
        validation_issues = self.validate_schematic_syntax(cleaned_content)
        if validation_issues:
            logger.warning(f"⚠️ Validation issues found: {validation_issues}")
            # Try to fix common issues
            cleaned_content = self._fix_common_issues(cleaned_content, validation_issues)
        
        logger.info(f"✅ Extracted schematic: {len(cleaned_content):,} characters")
        return cleaned_content
    
    def extract_lib_table_content(self, llm_response: str) -> Optional[str]:
        """
        Extract library table content from LLM response.
        
        Args:
            llm_response: Raw LLM response text
            
        Returns:
            Library table content or None if not found
        """
        logger.info("📚 Extracting library table from LLM response")
        
        # Look for library table pattern
        lib_table_patterns = [
            r'\(sym_lib_table.*?\)',
            r'\(lib_table.*?\)',
            r'sym-lib-table.*?(?=\n\n|\Z)'
        ]
        
        for pattern in lib_table_patterns:
            match = re.search(pattern, llm_response, re.DOTALL)
            if match:
                lib_table = match.group(0)
                # Clean up the content
                lib_table = self._clean_lib_table_content(lib_table)
                logger.info(f"✅ Extracted lib table: {len(lib_table)} characters")
                return lib_table
        
        logger.info("ℹ️ No library table found in response")
        return None
    
    def validate_schematic_syntax(self, schematic_content: str) -> List[str]:
        """
        Validate KiCad schematic syntax.
        
        Args:
            schematic_content: KiCad schematic content to validate
            
        Returns:
            List of validation issues found
        """
        logger.debug("🔍 Validating schematic syntax")
        
        issues = []
        
        # Check for balanced parentheses
        if not self._check_balanced_parentheses(schematic_content):
            issues.append("Unbalanced parentheses")
        
        # Check for required sections
        for section in self.required_sections:
            if section not in schematic_content:
                issues.append(f"Missing required section: {section}")
        
        # Check for valid UUID format
        if not re.search(self.validation_patterns['uuid_format'], schematic_content):
            issues.append("Invalid or missing UUID format")
        
        # Check for lib_symbols completeness
        lib_symbols_issues = self._validate_lib_symbols_section(schematic_content)
        issues.extend(lib_symbols_issues)
        
        # Check for proper coordinate formatting
        coord_issues = self._validate_coordinates(schematic_content)
        issues.extend(coord_issues)
        
        # Check for proper property definitions
        property_issues = self._validate_properties(schematic_content)
        issues.extend(property_issues)
        
        if issues:
            logger.warning(f"⚠️ Found {len(issues)} validation issues")
        else:
            logger.info("✅ Schematic syntax validation passed")
        
        return issues
    
    def clean_schematic_content(self, content: str) -> str:
        """
        Clean and format schematic content for KiCad compatibility.
        
        Args:
            content: Raw schematic content
            
        Returns:
            Cleaned schematic content
        """
        logger.debug("🧹 Cleaning schematic content")
        
        cleaned = content
        
        # Apply cleanup rules
        for pattern, replacement in self.cleanup_rules:
            cleaned = re.sub(pattern, replacement, cleaned, flags=re.MULTILINE | re.DOTALL)
        
        # Fix specific KiCad formatting issues
        cleaned = self._fix_kicad_formatting(cleaned)
        
        # Ensure proper line endings
        cleaned = cleaned.replace('\r\n', '\n').replace('\r', '\n')
        
        # Remove excessive whitespace while preserving structure
        lines = cleaned.split('\n')
        cleaned_lines = []
        
        for line in lines:
            # Preserve indentation but clean excess spaces
            stripped = line.rstrip()
            if stripped:
                # Count leading spaces for indentation
                indent = len(line) - len(line.lstrip())
                cleaned_line = ' ' * indent + ' '.join(stripped.split())
                cleaned_lines.append(cleaned_line)
            elif cleaned_lines and cleaned_lines[-1]:  # Empty line, keep if previous wasn't empty
                cleaned_lines.append('')
        
        return '\n'.join(cleaned_lines)
    
    def _find_kicad_start(self, response: str) -> int:
        """Find the start position of KiCad S-expression."""
        # Look for various patterns that indicate KiCad start
        patterns = [
            r'\(kicad_sch',
            r'^\s*\(',  # Start of any S-expression at beginning of line
        ]
        
        for pattern in patterns:
            match = re.search(pattern, response, re.MULTILINE)
            if match:
                return match.start()
        
        return -1
    
    def _extract_s_expression(self, text: str, start_pos: int) -> str:
        """Extract complete S-expression from text starting at position."""
        if start_pos >= len(text):
            return ""
        
        # Find the complete S-expression by matching parentheses
        depth = 0
        in_string = False
        escape_next = False
        
        for i, char in enumerate(text[start_pos:], start_pos):
            if escape_next:
                escape_next = False
                continue
            
            if char == '\\':
                escape_next = True
                continue
            
            if char == '"':
                in_string = not in_string
                continue
            
            if not in_string:
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
                    if depth == 0:
                        return text[start_pos:i+1]
        
        # If we reach here, parentheses weren't balanced, return what we have
        return text[start_pos:]
    
    def _clean_schematic_content(self, content: str) -> str:
        """Apply specific cleaning rules for schematic content."""
        return self.clean_schematic_content(content)
    
    def _clean_lib_table_content(self, content: str) -> str:
        """Clean library table content."""
        # Remove markdown formatting
        content = re.sub(r'```[\w]*\n?', '', content)
        content = re.sub(r'\n?```', '', content)
        
        # Ensure proper formatting
        if not content.strip().startswith('('):
            # Wrap in proper S-expression if needed
            content = f'(sym_lib_table\n  (version 7)\n{content}\n)'
        
        return content.strip()
    
    def _check_balanced_parentheses(self, content: str) -> bool:
        """Check if parentheses are balanced in S-expression."""
        depth = 0
        in_string = False
        escape_next = False
        
        for char in content:
            if escape_next:
                escape_next = False
                continue
            
            if char == '\\':
                escape_next = True
                continue
            
            if char == '"':
                in_string = not in_string
                continue
            
            if not in_string:
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
                    if depth < 0:
                        return False
        
        return depth == 0
    
    def _validate_lib_symbols_section(self, content: str) -> List[str]:
        """Validate lib_symbols section completeness."""
        issues = []
        
        # Extract lib_symbols section
        lib_symbols_match = re.search(r'\(lib_symbols.*?\n  \)', content, re.DOTALL)
        if not lib_symbols_match:
            issues.append("lib_symbols section not found or malformed")
            return issues
        
        lib_symbols = lib_symbols_match.group(0)
        
        # Find all referenced lib_ids in symbol instances
        symbol_instances = re.findall(r'\(symbol\s+\(lib_id\s+"([^"]+)"\)', content)
        lib_symbols_defined = re.findall(r'\(symbol\s+"([^"]+)"', lib_symbols)
        
        # Check if all referenced symbols are defined
        for lib_id in set(symbol_instances):
            if lib_id not in lib_symbols_defined:
                issues.append(f"Referenced symbol not defined in lib_symbols: {lib_id}")
        
        return issues
    
    def _validate_coordinates(self, content: str) -> List[str]:
        """Validate coordinate formatting."""
        issues = []
        
        # Find all coordinate patterns
        coords = re.findall(r'\(xy\s+([+-]?\d*\.?\d*)\s+([+-]?\d*\.?\d*)\)', content)
        
        for x, y in coords:
            if not x or not y:
                issues.append(f"Invalid coordinate: xy {x} {y}")
            try:
                float(x)
                float(y)
            except ValueError:
                issues.append(f"Non-numeric coordinate: xy {x} {y}")
        
        return issues
    
    def _validate_properties(self, content: str) -> List[str]:
        """Validate property definitions."""
        issues = []
        
        required_properties = ['Reference', 'Value', 'Footprint', 'Datasheet']
        
        # Find all symbol definitions
        symbols = re.findall(r'\(symbol\s+\(lib_id\s+"[^"]+"\).*?\n  \)', content, re.DOTALL)
        
        for symbol in symbols:
            for prop in required_properties:
                if f'property "{prop}"' not in symbol:
                    issues.append(f"Missing required property: {prop}")
        
        return issues
    
    def _fix_common_issues(self, content: str, issues: List[str]) -> str:
        """Fix common validation issues automatically."""
        logger.info("🔧 Attempting to fix common issues")
        
        fixed_content = content
        
        # Fix unbalanced parentheses (basic attempt)
        if "Unbalanced parentheses" in issues:
            # Count opening and closing parens
            open_count = fixed_content.count('(')
            close_count = fixed_content.count(')')
            
            if open_count > close_count:
                # Add missing closing parentheses
                fixed_content += ')' * (open_count - close_count)
            elif close_count > open_count:
                # Remove excess closing parentheses (simple approach)
                excess = close_count - open_count
                for _ in range(excess):
                    last_close = fixed_content.rfind(')')
                    if last_close != -1:
                        fixed_content = fixed_content[:last_close] + fixed_content[last_close+1:]
        
        # Fix missing UUID
        if "Invalid or missing UUID" in issues:
            if 'uuid "' not in fixed_content:
                # Generate and insert UUID
                new_uuid = str(uuid.uuid4())
                # Insert after the kicad_sch line
                fixed_content = re.sub(
                    r'(\(kicad_sch[^)]*\))',
                    f'\\1\n\n  (uuid "{new_uuid}")',
                    fixed_content
                )
        
        # Fix coordinate formatting
        for issue in issues:
            if "Invalid coordinate" in issue:
                # Fix malformed coordinates
                fixed_content = re.sub(
                    r'\(xy\s+([+-]?\d*\.?\d*)\s*([+-]?\d*\.?\d*)\s*\)',
                    lambda m: f'(xy {m.group(1) or "0"} {m.group(2) or "0"})',
                    fixed_content
                )
        
        return fixed_content
    
    def _fix_kicad_formatting(self, content: str) -> str:
        """Fix KiCad-specific formatting issues."""
        # Ensure proper spacing around keywords
        content = re.sub(r'\(\s*(\w+)', r'(\1', content)
        content = re.sub(r'(\w+)\s*\)', r'\1)', content)
        
        # Fix property formatting
        content = re.sub(
            r'\(property\s+"([^"]+)"\s+"([^"]*)"\s*([^)]*)\)',
            r'(property "\1" "\2" \3)',
            content
        )
        
        # Fix coordinate spacing
        content = re.sub(
            r'\(xy\s+([+-]?\d+\.?\d*)\s+([+-]?\d+\.?\d*)\)',
            r'(xy \1 \2)',
            content
        )
        
        # Fix stroke width formatting
        content = re.sub(
            r'\(stroke\s+\(width\s+(\d+\.?\d*)\)\s*\(type\s+(\w+)\)\)',
            r'(stroke (width \1) (type \2))',
            content
        )
        
        return content
    
    def extract_component_references(self, content: str) -> List[str]:
        """Extract all component references from schematic."""
        # Find all symbol instances
        references = re.findall(r'\(path\s+"[^"]*"\s+\(reference\s+"([^"]+)"\)', content)
        return list(set(references))
    
    def extract_lib_ids(self, content: str) -> List[str]:
        """Extract all lib_ids used in schematic."""
        lib_ids = re.findall(r'\(lib_id\s+"([^"]+)"\)', content)
        return list(set(lib_ids))
    
    def get_parsing_statistics(self, content: str) -> Dict[str, Any]:
        """Get parsing and validation statistics."""
        return {
            'content_length': len(content),
            'line_count': len(content.split('\n')),
            'parentheses_balanced': self._check_balanced_parentheses(content),
            'component_count': len(self.extract_component_references(content)),
            'lib_ids_count': len(self.extract_lib_ids(content)),
            'validation_issues': len(self.validate_schematic_syntax(content)),
            'has_lib_symbols': '(lib_symbols' in content,
            'has_symbol_instances': '(symbol_instances' in content
        }


if __name__ == "__main__":
    # Test the LLM response parser
    parser = LLMResponseParser()
    
    # Test response with markdown and explanations
    test_response = '''
Here's the KiCad schematic for your components:

```kicad
(kicad_sch (version 20230121) (generator "PCB Agent LLM Generator")

  (uuid "test-uuid-1234")

  (paper "A4")

  (lib_symbols
    (symbol "Device:R" (pin_numbers hide) (pin_names (offset 0)) (in_bom yes) (on_board yes)
      (property "Reference" "R" (at 0 2.54 0) (effects (font (size 1.27 1.27))))
      (property "Value" "R" (at 0 -2.54 0) (effects (font (size 1.27 1.27))))
      (symbol "R_0_1"
        (polyline
          (pts
            (xy -2.54 0)
            (xy -2.032 0.508)
            (xy 2.54 0)
          )
          (stroke (width 0.254) (type default))
        )
      )
    )
  )

  (sheet_instances
    (path "/" (page "1"))
  )

  (symbol_instances
    (path "/test-path" (reference "R1") (unit 1))
  )
)
```

This schematic includes proper IEEE standard symbols.
'''
    
    print("🧪 Testing LLM Response Parser")
    print("=" * 50)
    
    try:
        # Test extraction
        schematic = parser.extract_schematic_content(test_response)
        print(f"✅ Extracted schematic: {len(schematic):,} characters")
        
        # Test validation
        issues = parser.validate_schematic_syntax(schematic)
        print(f"Validation issues: {len(issues)}")
        for issue in issues:
            print(f"  ⚠️ {issue}")
        
        # Test cleaning
        cleaned = parser.clean_schematic_content(schematic)
        print(f"✅ Cleaned content: {len(cleaned):,} characters")
        
        # Test statistics
        stats = parser.get_parsing_statistics(cleaned)
        print(f"📊 Statistics:")
        for key, value in stats.items():
            print(f"  {key}: {value}")
        
        # Test component extraction
        components = parser.extract_component_references(cleaned)
        lib_ids = parser.extract_lib_ids(cleaned)
        
        print(f"Components found: {components}")
        print(f"Lib IDs found: {lib_ids}")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
    
    print("\n✅ LLM response parser ready")