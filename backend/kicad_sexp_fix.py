#!/usr/bin/env python3
"""
KiCad S-Expression Syntax Fix
Comprehensive fix for KiCad schematic generation syntax errors.
"""

import re
import logging
from typing import List, Dict, Any, Tuple

logger = logging.getLogger(__name__)

class KiCadSExpressionFixer:
    """
    Comprehensive S-expression syntax fixer for KiCad schematics.
    Fixes common issues that cause parsing errors at specific line numbers.
    """
    
    def __init__(self):
        self.fixes_applied = []
        
    def fix_schematic_content(self, content: str) -> Tuple[str, List[str]]:
        """
        Apply comprehensive fixes to S-expression content.
        
        Args:
            content: Raw S-expression content
            
        Returns:
            Tuple of (fixed_content, list_of_fixes_applied)
        """
        self.fixes_applied = []
        fixed_content = content
        
        # Apply fixes in order of importance
        fixed_content = self._fix_string_escaping(fixed_content)
        fixed_content = self._fix_parentheses_balance(fixed_content)
        fixed_content = self._fix_property_syntax(fixed_content)
        fixed_content = self._fix_coordinate_format(fixed_content)
        fixed_content = self._fix_uuid_format(fixed_content)
        fixed_content = self._fix_symbol_references(fixed_content)
        fixed_content = self._fix_label_syntax(fixed_content)
        fixed_content = self._fix_whitespace_issues(fixed_content)
        fixed_content = self._validate_and_repair_structure(fixed_content)
        
        logger.info(f"Applied {len(self.fixes_applied)} S-expression fixes")
        return fixed_content, self.fixes_applied
    
    def _fix_string_escaping(self, content: str) -> str:
        """Fix improperly escaped strings in S-expressions."""
        
        # CRITICAL FIX: Conservative double quote fix
        # Only fix actual double quote errors, not valid adjacent quotes
        
        fixed_content = content
        
        # CONSERVATIVE: Only fix specific patterns that are actually errors
        # Look for property values that have been JSON-escaped
        
        # CRITICAL FIX: Protect valid empty strings before any other processing
        # Pattern 1: Fix JSON-escaped property values like (property "Reference" ""R1"
        # But EXCLUDE empty string cases like (property "Footprint" "" ...)
        # Use negative lookahead to ensure we don't match empty strings
        property_double_quote_pattern = r'(\(property\s+"[^"]+"\s+)""([^"\s][^"]*)"'
        matches = re.findall(property_double_quote_pattern, fixed_content)
        
        if matches:
            logger.info(f"🔧 Found {len(matches)} JSON-escaped property values - applying conservative fix")
            fixed_content = re.sub(property_double_quote_pattern, r'\1"\2"', fixed_content)
            self.fixes_applied.append(f"Fixed {len(matches)} JSON-escaped property values")
        
        # Pattern 2: Fix JSON-escaped strings in other contexts (very specific)
        # Only match clear JSON-escape patterns where value has content and no quotes
        # EXCLUDE empty strings by requiring at least one character that's not whitespace
        json_escape_pattern = r'""([a-zA-Z0-9_\-\.~]+)"'
        json_matches = re.findall(json_escape_pattern, fixed_content)
        
        if json_matches:
            logger.info(f"🔧 Found {len(json_matches)} JSON-escaped strings - applying conservative fix")
            fixed_content = re.sub(json_escape_pattern, r'"\1"', fixed_content)
            self.fixes_applied.append(f"Fixed {len(json_matches)} JSON-escaped strings")
        
        # CRITICAL PATTERN 3: Fix malformed empty property values
        # This addresses the core issue: (property "Footprint" " (at ...)) should be (property "Footprint" "" (at ...))
        malformed_empty_pattern = r'(\(property\s+"[^"]+"\s+)" (\(at[^)]*\))'
        empty_fixes = re.findall(malformed_empty_pattern, fixed_content)
        
        if empty_fixes:
            logger.info(f"🔧 Found {len(empty_fixes)} malformed empty property values - restoring correct syntax")
            fixed_content = re.sub(malformed_empty_pattern, r'\1"" \2', fixed_content)
            self.fixes_applied.append(f"Restored {len(empty_fixes)} malformed empty property values to proper empty string format")
        
        # REMOVED: The problematic empty_special_pattern that was corrupting valid empty strings
        
        return fixed_content
    
    def _fix_parentheses_balance(self, content: str) -> str:
        """Fix unbalanced parentheses."""
        
        open_count = content.count('(')
        close_count = content.count(')')
        
        if open_count != close_count:
            if open_count > close_count:
                # Add missing closing parentheses
                missing_close = open_count - close_count
                content = content.rstrip() + ')' * missing_close + '\n'
                self.fixes_applied.append(f"Added {missing_close} missing closing parentheses")
            else:
                # Remove extra closing parentheses
                extra_close = close_count - open_count
                # Remove from the end
                for _ in range(extra_close):
                    content = content.rstrip(')')
                self.fixes_applied.append(f"Removed {extra_close} extra closing parentheses")
                
        return content
    
    def _fix_property_syntax(self, content: str) -> str:
        """Fix property syntax issues."""
        
        # CRITICAL FIX: More precise property pattern that doesn't capture multi-line content
        # Only match simple property values, not multi-line property definitions
        
        # Pattern 1: Match simple unquoted property values that need quotes
        # (property "Name" value) where value is a simple word/identifier
        simple_property_pattern = r'\(property\s+"([^"]+)"\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\)'
        
        def fix_simple_property(match):
            name = match.group(1)
            value = match.group(2)
            # Only add quotes to simple identifiers that aren't already quoted
            return f'(property "{name}" "{value}")'
        
        fixed_content = re.sub(simple_property_pattern, fix_simple_property, content)
        
        # Pattern 2: Fix numeric properties that might have been incorrectly quoted
        # (property "Name" "123") -> (property "Name" "123") (leave as-is, they're fine)
        
        # DON'T attempt to fix complex multi-line property definitions
        # They should be left as-is since they're already correctly formatted
        
        if fixed_content != content:
            self.fixes_applied.append("Fixed property syntax")
            
        return fixed_content
    
    def _fix_coordinate_format(self, content: str) -> str:
        """Fix coordinate format issues."""
        
        # CRITICAL FIX 2: Fix coordinate syntax with trailing quotes
        # Pattern: (at 0.0 7.62 0") -> (at 0.0 7.62 0)
        quoted_coord_pattern = r'\(at\s+([0-9.-]+)\s+([0-9.-]+)\s+([0-9.-]+)"\)'
        
        def fix_quoted_coords(match):
            x, y, angle = match.group(1), match.group(2), match.group(3)
            logger.info(f"🔧 Fixing quoted coordinates: (at {x} {y} {angle}\") -> (at {x} {y} {angle})")
            return f'(at {x} {y} {angle})'
        
        fixed_content = re.sub(quoted_coord_pattern, fix_quoted_coords, content)
        
        # CRITICAL FIX 2B: Fix decimal rotation angles: 0.0 -> 0, 90.0 -> 90, etc.
        decimal_angle_pattern = r'\(at\s+([0-9.-]+)\s+([0-9.-]+)\s+([0-9]+)\.0\)'
        
        def fix_decimal_angles(match):
            x, y, angle = match.group(1), match.group(2), match.group(3)
            logger.info(f"🔧 Fixing decimal angle: {angle}.0 -> {angle}")
            return f'(at {x} {y} {angle})'
        
        fixed_content = re.sub(decimal_angle_pattern, fix_decimal_angles, fixed_content)
        
        # General coordinate validation and cleanup
        coord_pattern = r'\(at\s+([^)]+)\)'
        
        def fix_coordinates(match):
            coords_str = match.group(1).strip()
            coords = coords_str.split()
            
            # Validate and fix each coordinate
            fixed_coords = []
            for coord in coords:
                # Remove any trailing quotes
                coord = coord.rstrip('"')
                try:
                    # Try to parse as float and clean up
                    float_val = float(coord)
                    # Remove unnecessary decimals (90.0 -> 90) for angles
                    if float_val == int(float_val):
                        fixed_coords.append(str(int(float_val)))
                    else:
                        fixed_coords.append(str(float_val))
                except ValueError:
                    # If not a number, clean and keep as is
                    fixed_coords.append(coord.strip('"'))
            
            return f'(at {" ".join(fixed_coords)})'
        
        fixed_content = re.sub(coord_pattern, fix_coordinates, fixed_content)
        
        if fixed_content != content:
            self.fixes_applied.append("Fixed coordinate format issues")
            
        return fixed_content
    
    def _fix_uuid_format(self, content: str) -> str:
        """Fix UUID format issues."""
        
        import uuid as uuid_module
        
        # Find and fix malformed UUIDs
        uuid_pattern = r'\(uuid\s+"([^"]+)"\)'
        
        def fix_uuid(match):
            uuid_str = match.group(1)
            
            # Check if UUID is valid
            try:
                uuid_module.UUID(uuid_str)
                return match.group(0)  # Valid UUID, no changes
            except ValueError:
                # Generate a new valid UUID
                new_uuid = str(uuid_module.uuid4())
                return f'(uuid "{new_uuid}")'
        
        fixed_content = re.sub(uuid_pattern, fix_uuid, content)
        
        if fixed_content != content:
            self.fixes_applied.append("Fixed UUID format")
            
        return fixed_content
    
    def _fix_symbol_references(self, content: str) -> str:
        """Fix symbol library references."""
        
        # CRITICAL FIX 4: Fix symbol reference mismatches
        # Find all lib_id references in symbols
        lib_id_pattern = r'\(lib_id\s+"([^"]+)"\)'
        lib_ids_in_symbols = set(re.findall(lib_id_pattern, content))
        
        # Find all symbol definitions in lib_symbols
        symbol_def_pattern = r'\(symbol\s+"([^"]+)"'
        defined_symbols = set(re.findall(symbol_def_pattern, content))
        
        logger.info(f"🔍 Found {len(lib_ids_in_symbols)} lib_id references, {len(defined_symbols)} symbol definitions")
        
        # Fix common mismatches
        original_content = content
        for lib_id in lib_ids_in_symbols:
            if lib_id not in defined_symbols:
                # Common mismatch: Conn_01x02_Male -> Conn_01x02
                if lib_id == "Connector_Generic:Conn_01x02_Male" and "Connector_Generic:Conn_01x02" in defined_symbols:
                    logger.info(f"🔧 Fixing symbol reference mismatch: {lib_id} -> Connector_Generic:Conn_01x02")
                    content = content.replace(f'(lib_id "{lib_id}")', f'(lib_id "Connector_Generic:Conn_01x02")')
                elif lib_id not in defined_symbols:
                    logger.warning(f"⚠️ Symbol reference '{lib_id}' not found in lib_symbols")
        
        # Fix lib_id format in symbol instances
        def fix_lib_id(match):
            lib_id = match.group(1)
            
            # Ensure lib_id has proper format (Library:Symbol)
            if ':' not in lib_id:
                # Add default library if missing
                lib_id = f"Device:{lib_id}"
                logger.info(f"🔧 Adding default library to lib_id: {match.group(1)} -> {lib_id}")
                return f'(lib_id "{lib_id}")'
            
            return match.group(0)
        
        content = re.sub(lib_id_pattern, fix_lib_id, content)
        
        if content != original_content:
            self.fixes_applied.append("Fixed symbol library references")
            
        return content
    
    def _fix_label_syntax(self, content: str) -> str:
        """Fix net label syntax issues."""
        
        # Fix label definitions
        label_pattern = r'\(label\s+"([^"]+)"\s*\n?\s*\(at\s+([^)]+)\)\s*\n?\s*(\(effects[^}]+\})?\s*\n?\s*(\(uuid[^)]+\))?\s*\n?\s*(\(property[^}]+\})?\s*\)'
        
        def fix_label(match):
            label_name = match.group(1)
            at_coords = match.group(2)
            effects = match.group(3) if match.group(3) else '(effects (font (size 1.27 1.27)))'
            uuid_part = match.group(4) if match.group(4) else f'(uuid "{uuid_module.uuid4()}")'
            property_part = match.group(5) if match.group(5) else '(property "Sheet" "1" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))'
            
            return f'''(label "{label_name}"
    (at {at_coords})
    {effects}
    {uuid_part}
    {property_part}
  )'''
        
        import uuid as uuid_module
        # Apply simpler label fix for now
        fixed_content = content
        
        # Ensure all labels have proper structure
        lines = content.split('\n')
        fixed_lines = []
        
        for line in lines:
            if '(label ' in line and line.strip().endswith(')') and line.count('(') != line.count(')'):
                # Simple parentheses fix for label lines
                open_count = line.count('(')
                close_count = line.count(')')
                if open_count > close_count:
                    line = line.rstrip() + ')' * (open_count - close_count)
            fixed_lines.append(line)
        
        fixed_content = '\n'.join(fixed_lines)
        
        if fixed_content != content:
            self.fixes_applied.append("Fixed label syntax")
            
        return fixed_content
    
    def _fix_whitespace_issues(self, content: str) -> str:
        """Fix whitespace and formatting issues."""
        
        # Remove extra blank lines
        fixed_content = re.sub(r'\n\s*\n\s*\n+', '\n\n', content)
        
        # Fix indentation consistency
        lines = fixed_content.split('\n')
        fixed_lines = []
        indent_level = 0
        
        for line in lines:
            stripped = line.strip()
            if not stripped:
                fixed_lines.append('')
                continue
                
            # Count opening and closing parentheses
            opens = stripped.count('(')
            closes = stripped.count(')')
            
            # Adjust indent level
            if stripped.startswith(')'):
                indent_level = max(0, indent_level - 1)
            
            # Apply indentation
            indent = '  ' * indent_level
            fixed_lines.append(indent + stripped)
            
            # Update indent level for next line
            indent_level += opens - closes
            indent_level = max(0, indent_level)
        
        fixed_content = '\n'.join(fixed_lines)
        
        if fixed_content != content:
            self.fixes_applied.append("Fixed whitespace and indentation")
            
        return fixed_content
    
    def _validate_and_repair_structure(self, content: str) -> str:
        """Final validation and repair of S-expression structure."""
        
        # Ensure proper S-expression nesting
        lines = content.split('\n')
        stack = []
        fixed_lines = []
        
        for line_num, line in enumerate(lines, 1):
            stripped = line.strip()
            if not stripped:
                fixed_lines.append(line)
                continue
            
            # Track S-expression structure
            for char in stripped:
                if char == '(':
                    stack.append(line_num)
                elif char == ')':
                    if stack:
                        stack.pop()
                    else:
                        # Unmatched closing parenthesis - remove it
                        stripped = stripped.replace(')', '', 1)
                        logger.warning(f"Removed unmatched ')' at line {line_num}")
            
            fixed_lines.append('  ' * len(stack) + stripped if stripped != line.strip() else line)
        
        # Add missing closing parentheses at the end
        while stack:
            fixed_lines.append('  ' * (len(stack) - 1) + ')')
            stack.pop()
            self.fixes_applied.append("Added missing closing parenthesis at end")
        
        return '\n'.join(fixed_lines)

def fix_kicad_schematic_syntax(content: str) -> Tuple[str, List[str]]:
    """
    Main function to fix KiCad schematic syntax issues.
    
    Args:
        content: Raw S-expression content
        
    Returns:
        Tuple of (fixed_content, list_of_fixes_applied)
    """
    fixer = KiCadSExpressionFixer()
    return fixer.fix_schematic_content(content)

if __name__ == "__main__":
    # Test the fixer with a sample file
    import sys
    
    if len(sys.argv) > 1:
        input_file = sys.argv[1]
        output_file = sys.argv[2] if len(sys.argv) > 2 else input_file.replace('.kicad_sch', '_fixed.kicad_sch')
        
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                content = f.read()
                
            fixed_content, fixes = fix_kicad_schematic_syntax(content)
            
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(fixed_content)
                
            print(f"✅ Fixed schematic saved to: {output_file}")
            print(f"📋 Applied fixes: {fixes}")
            
        except Exception as e:
            print(f"❌ Error: {e}")
            sys.exit(1)
    else:
        print("Usage: python kicad_sexp_fix.py <input.kicad_sch> [output.kicad_sch]")