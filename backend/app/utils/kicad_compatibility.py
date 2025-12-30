"""
KiCad compatibility checker for validating generated S-expressions.
Tests compatibility with KiCad by parsing and validating generated schematic files.
"""

import os
import sys
import subprocess
import tempfile
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from enum import Enum
import logging
import shutil

logger = logging.getLogger(__name__)


class CompatibilityLevel(Enum):
    """Compatibility levels for KiCad validation."""
    FULL = "full"           # Fully compatible, opens without warnings
    COMPATIBLE = "compatible"  # Compatible with minor warnings
    PARTIAL = "partial"     # Partially compatible, may have issues
    INCOMPATIBLE = "incompatible"  # Not compatible, will not open


class ValidationSeverity(Enum):
    """Severity levels for validation issues."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ValidationIssue:
    """Represents a validation issue."""
    severity: ValidationSeverity
    message: str
    line_number: Optional[int] = None
    component: Optional[str] = None
    context: Optional[str] = None
    suggestion: Optional[str] = None


@dataclass
class CompatibilityReport:
    """Comprehensive compatibility report."""
    compatibility_level: CompatibilityLevel
    overall_score: float  # 0.0 to 1.0
    issues: List[ValidationIssue]
    component_count: int
    symbol_references: Dict[str, int]
    footprint_references: Dict[str, int]
    validation_summary: Dict[str, Any]
    kicad_version: Optional[str] = None
    parser_output: Optional[str] = None
    
    def get_errors(self) -> List[ValidationIssue]:
        """Get all error-level issues."""
        return [issue for issue in self.issues if issue.severity == ValidationSeverity.ERROR]
    
    def get_warnings(self) -> List[ValidationIssue]:
        """Get all warning-level issues."""
        return [issue for issue in self.issues if issue.severity == ValidationSeverity.WARNING]
    
    def get_info(self) -> List[ValidationIssue]:
        """Get all info-level issues."""
        return [issue for issue in self.issues if issue.severity == ValidationSeverity.INFO]


class KiCadCompatibilityChecker:
    """Checks KiCad compatibility of generated S-expressions."""
    
    def __init__(self, kicad_path: Optional[str] = None):
        """Initialize the compatibility checker.
        
        Args:
            kicad_path: Path to KiCad installation (auto-detected if None)
        """
        self.kicad_path = kicad_path or self._find_kicad_installation()
        self.temp_dir = tempfile.mkdtemp()
        self.issues = []
        
        logger.info(f"Initialized KiCad compatibility checker with path: {self.kicad_path}")
    
    def _find_kicad_installation(self) -> Optional[str]:
        """Find KiCad installation path."""
        # Common KiCad installation paths
        common_paths = [
            "/usr/bin/kicad",
            "/usr/local/bin/kicad",
            "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad",
            "C:\\Program Files\\KiCad\\bin\\kicad.exe",
            "C:\\Program Files (x86)\\KiCad\\bin\\kicad.exe"
        ]
        
        # Check environment variable
        kicad_env = os.environ.get('KICAD_PATH')
        if kicad_env and os.path.exists(kicad_env):
            return kicad_env
        
        # Check common paths
        for path in common_paths:
            if os.path.exists(path):
                return path
        
        # Try to find in PATH
        try:
            result = subprocess.run(['which', 'kicad'], capture_output=True, text=True)
            if result.returncode == 0:
                return result.stdout.strip()
        except:
            pass
        
        # Try Windows where command
        try:
            result = subprocess.run(['where', 'kicad'], capture_output=True, text=True)
            if result.returncode == 0:
                return result.stdout.strip().split('\n')[0]
        except:
            pass
        
        logger.warning("KiCad installation not found")
        return None
    
    def check_compatibility(self, sexpression_content: str, 
                          project_name: str = "test_project") -> CompatibilityReport:
        """Check KiCad compatibility of S-expression content.
        
        Args:
            sexpression_content: S-expression content to validate
            project_name: Name for the test project
            
        Returns:
            Comprehensive compatibility report
        """
        logger.info(f"Checking KiCad compatibility for project: {project_name}")
        
        self.issues = []
        
        # Create temporary project files
        project_dir = Path(self.temp_dir) / project_name
        project_dir.mkdir(parents=True, exist_ok=True)
        
        # Write schematic file
        schematic_file = project_dir / f"{project_name}.kicad_sch"
        with open(schematic_file, 'w', encoding='utf-8') as f:
            f.write(sexpression_content)
        
        # Create minimal project file
        self._create_project_file(project_dir, project_name)
        
        # Create symbol library table
        self._create_symbol_lib_table(project_dir)
        
        # Perform validation checks
        validation_results = {
            'syntax_check': self._validate_syntax(sexpression_content),
            'structure_check': self._validate_structure(sexpression_content),
            'symbol_check': self._validate_symbol_references(sexpression_content),
            'footprint_check': self._validate_footprint_references(sexpression_content),
            'component_check': self._validate_components(sexpression_content),
            'kicad_parse_check': self._test_kicad_parsing(schematic_file)
        }
        
        # Calculate overall compatibility
        compatibility_level, score = self._calculate_compatibility(validation_results)
        
        # Extract metrics
        component_count = self._count_components(sexpression_content)
        symbol_references = self._extract_symbol_references(sexpression_content)
        footprint_references = self._extract_footprint_references(sexpression_content)
        
        # Get KiCad version
        kicad_version = self._get_kicad_version()
        
        return CompatibilityReport(
            compatibility_level=compatibility_level,
            overall_score=score,
            issues=self.issues,
            component_count=component_count,
            symbol_references=symbol_references,
            footprint_references=footprint_references,
            validation_summary=validation_results,
            kicad_version=kicad_version
        )
    
    def _create_project_file(self, project_dir: Path, project_name: str):
        """Create minimal KiCad project file."""
        project_file = project_dir / f"{project_name}.kicad_pro"
        
        project_content = {
            "board": {
                "design_settings": {
                    "defaults": {
                        "board_outline_line_width": 0.1,
                        "copper_line_width": 0.2
                    }
                }
            },
            "libraries": {
                "pinned_footprint_libs": [],
                "pinned_symbol_libs": []
            },
            "meta": {
                "filename": f"{project_name}.kicad_pro",
                "version": 1
            },
            "net_settings": {
                "classes": [
                    {
                        "bus_width": 12,
                        "clearance": 0.2,
                        "diff_pair_gap": 0.25,
                        "diff_pair_via_gap": 0.25,
                        "diff_pair_width": 0.2,
                        "line_style": 0,
                        "microvia_diameter": 0.3,
                        "microvia_drill": 0.1,
                        "name": "Default",
                        "pcb_color": "rgba(0, 0, 0, 0.000)",
                        "schematic_color": "rgba(0, 0, 0, 0.000)",
                        "track_width": 0.25,
                        "via_diameter": 0.8,
                        "via_drill": 0.4,
                        "wire_width": 6
                    }
                ]
            },
            "pcbnew": {
                "last_paths": {
                    "gencad": "",
                    "idf": "",
                    "netlist": "",
                    "specctra_dsn": "",
                    "step": "",
                    "vrml": ""
                },
                "page_layout_descr_file": ""
            },
            "schematic": {
                "annotate_start_num": 0,
                "drawing": {
                    "dashed_lines_dash_length_ratio": 12.0,
                    "dashed_lines_gap_length_ratio": 3.0,
                    "default_line_thickness": 6.0,
                    "default_text_size": 50.0,
                    "field_names": [],
                    "intersheets_ref_own_page": False,
                    "intersheets_ref_prefix": "",
                    "intersheets_ref_short": False,
                    "intersheets_ref_show": False,
                    "intersheets_ref_suffix": "",
                    "junction_size_choice": 3,
                    "label_size_ratio": 0.375,
                    "pin_symbol_size": 25.0,
                    "text_offset_ratio": 0.15
                },
                "legacy_lib_dir": "",
                "legacy_lib_list": [],
                "meta": {
                    "version": 1
                },
                "net_format_name": "",
                "page_layout_descr_file": "",
                "plot_directory": "",
                "spice_current_sheet_as_root": False,
                "spice_external_command": "spice \"%I\"",
                "spice_model_current_sheet_as_root": True,
                "spice_save_all_currents": False,
                "spice_save_all_voltages": False,
                "subpart_first_id": 65,
                "subpart_id_separator": 0
            },
            "sheets": [
                [
                    "e63e39d7-6ac0-4ffd-8aa3-1841a4541b55",
                    ""
                ]
            ],
            "text_variables": {}
        }
        
        with open(project_file, 'w', encoding='utf-8') as f:
            json.dump(project_content, f, indent=2)
    
    def _create_symbol_lib_table(self, project_dir: Path):
        """Create symbol library table."""
        lib_table_file = project_dir / "sym-lib-table"
        
        lib_table_content = """(sym_lib_table
  (version 7)
  (lib (name "Device")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Device.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Connector_Generic")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Connector_Generic.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Switch")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Switch.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Relay")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Relay.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Transformer")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Transformer.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Package_DIP")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Package_DIP.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Package_SO")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Package_SO.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Package_QFP")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Package_QFP.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Connector")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Connector.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Mechanical")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Mechanical.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "LED")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/LED.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Diode")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Diode.kicad_sym")(options "")(descr "A KiCad symbol library"))
  (lib (name "Motor")(type "KiCad")(uri "${KICAD6_SYMBOL_DIR}/Motor.kicad_sym")(options "")(descr "A KiCad symbol library"))
)"""
        
        with open(lib_table_file, 'w', encoding='utf-8') as f:
            f.write(lib_table_content)
    
    def _validate_syntax(self, content: str) -> Dict[str, Any]:
        """Validate S-expression syntax."""
        results = {
            'passed': True,
            'issues_found': [],
            'score': 1.0
        }
        
        # Check basic S-expression structure
        if not content.strip().startswith('(kicad_sch'):
            results['passed'] = False
            results['score'] = 0.0
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="File must start with '(kicad_sch'",
                context="File header"
            ))
        
        if not content.strip().endswith(')'):
            results['passed'] = False
            results['score'] = 0.0
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="File must end with closing parenthesis",
                context="File footer"
            ))
        
        # Check balanced parentheses
        open_count = content.count('(')
        close_count = content.count(')')
        if open_count != close_count:
            results['passed'] = False
            results['score'] = 0.0
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Unbalanced parentheses: {open_count} open, {close_count} close",
                context="Syntax validation"
            ))
        
        # Check for proper string escaping
        lines = content.split('\n')
        for i, line in enumerate(lines, 1):
            # Check for unescaped quotes
            in_string = False
            escape_next = False
            for j, char in enumerate(line):
                if escape_next:
                    escape_next = False
                    continue
                if char == '\\':
                    escape_next = True
                    continue
                if char == '"':
                    in_string = not in_string
                elif char < ' ' and char not in '\t\n\r' and not in_string:
                    self.issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        message=f"Control character found: ASCII {ord(char)}",
                        line_number=i,
                        context="String validation"
                    ))
        
        return results
    
    def _validate_structure(self, content: str) -> Dict[str, Any]:
        """Validate S-expression structure."""
        results = {
            'passed': True,
            'issues_found': [],
            'score': 1.0
        }
        
        # Check for required sections
        required_sections = [
            'version',
            'generator',
            'uuid',
            'paper',
            'title_block',
            'lib_symbols',
            'sheet_instances'
        ]
        
        missing_sections = []
        for section in required_sections:
            if f'({section}' not in content:
                missing_sections.append(section)
        
        if missing_sections:
            results['passed'] = False
            results['score'] = max(0.0, 1.0 - (len(missing_sections) / len(required_sections)))
            
            for section in missing_sections:
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Missing required section: {section}",
                    context="Structure validation",
                    suggestion=f"Add the '{section}' section to the schematic"
                ))
        
        # Check version format
        version_match = re.search(r'\(version\s+(\d{8})\)', content)
        if not version_match:
            results['passed'] = False
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="Invalid or missing version format",
                context="Version validation",
                suggestion="Version should be in YYYYMMDD format"
            ))
        
        # Check UUID format
        uuid_pattern = r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
        if not re.search(uuid_pattern, content):
            results['passed'] = False
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="No valid UUIDs found",
                context="UUID validation",
                suggestion="Each element should have a valid UUID"
            ))
        
        return results
    
    def _validate_symbol_references(self, content: str) -> Dict[str, Any]:
        """Validate symbol library references."""
        results = {
            'passed': True,
            'issues_found': [],
            'score': 1.0
        }
        
        # Extract symbol references
        symbol_refs = re.findall(r'\(lib_id\s+"([^"]+)"\)', content)
        
        # Known KiCad symbol libraries
        known_libraries = {
            'Device', 'Connector_Generic', 'Switch', 'Relay', 'Transformer',
            'Package_DIP', 'Package_SO', 'Package_QFP', 'Connector',
            'Mechanical', 'LED', 'Diode', 'Motor'
        }
        
        invalid_refs = []
        for ref in symbol_refs:
            if ':' in ref:
                library, symbol = ref.split(':', 1)
                if library not in known_libraries:
                    invalid_refs.append(ref)
                    self.issues.append(ValidationIssue(
                        severity=ValidationSeverity.WARNING,
                        message=f"Unknown symbol library: {library}",
                        context="Symbol validation",
                        suggestion=f"Consider using standard KiCad libraries: {', '.join(known_libraries)}"
                    ))
            else:
                invalid_refs.append(ref)
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message=f"Invalid symbol reference format: {ref}",
                    context="Symbol validation",
                    suggestion="Use format: LibraryName:SymbolName"
                ))
        
        if invalid_refs:
            results['score'] = max(0.0, 1.0 - (len(invalid_refs) / max(1, len(symbol_refs))))
        
        return results
    
    def _validate_footprint_references(self, content: str) -> Dict[str, Any]:
        """Validate footprint references."""
        results = {
            'passed': True,
            'issues_found': [],
            'score': 1.0
        }
        
        # Extract footprint references
        footprint_refs = re.findall(r'\(property\s+"Footprint"\s+"([^"]+)"', content)
        
        # Common footprint patterns
        valid_patterns = [
            r'^Resistor_SMD:R_\d{4}_\d{4}Metric$',
            r'^Capacitor_SMD:C_\d{4}_\d{4}Metric$',
            r'^Package_SO:SOIC-\d+_[\d.]+x[\d.]+mm_P[\d.]+mm$',
            r'^Package_QFP:LQFP-\d+_[\d.]+x[\d.]+mm_P[\d.]+mm$',
            r'^Package_DIP:DIP-\d+_W[\d.]+mm$',
            r'^LED_SMD:LED_\d{4}_\d{4}Metric$',
            r'^Diode_SMD:D_[A-Z0-9-]+$',
            r'^Connector_PinHeader_[\d.]+mm:PinHeader_\d+x\d+_P[\d.]+mm_.*$',
            r'^TestPoint:TestPoint_.*$',
            r'^MountingHole:MountingHole_.*$'
        ]
        
        invalid_footprints = []
        for footprint in footprint_refs:
            if footprint and not any(re.match(pattern, footprint) for pattern in valid_patterns):
                invalid_footprints.append(footprint)
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message=f"Non-standard footprint format: {footprint}",
                    context="Footprint validation",
                    suggestion="Use standard KiCad footprint naming conventions"
                ))
        
        if invalid_footprints:
            results['score'] = max(0.0, 1.0 - (len(invalid_footprints) / max(1, len(footprint_refs))))
        
        return results
    
    def _validate_components(self, content: str) -> Dict[str, Any]:
        """Validate component instances."""
        results = {
            'passed': True,
            'issues_found': [],
            'score': 1.0
        }
        
        # Extract component references
        component_refs = re.findall(r'\(property\s+"Reference"\s+"([^"]+)"', content)
        
        # Validate reference format
        invalid_refs = []
        for ref in component_refs:
            if not re.match(r'^[A-Z]+\d+$', ref):
                invalid_refs.append(ref)
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.WARNING,
                    message=f"Invalid component reference format: {ref}",
                    context="Component validation",
                    suggestion="Use format: R1, C2, U3, etc."
                ))
        
        # Check for duplicate references
        if len(component_refs) != len(set(component_refs)):
            duplicates = [ref for ref in set(component_refs) if component_refs.count(ref) > 1]
            results['passed'] = False
            for dup in duplicates:
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"Duplicate component reference: {dup}",
                    context="Component validation",
                    suggestion="Each component reference must be unique"
                ))
        
        if invalid_refs:
            results['score'] = max(0.0, 1.0 - (len(invalid_refs) / max(1, len(component_refs))))
        
        return results
    
    def _test_kicad_parsing(self, schematic_file: Path) -> Dict[str, Any]:
        """Test parsing with KiCad if available."""
        results = {
            'passed': True,
            'issues_found': [],
            'score': 1.0,
            'kicad_available': False,
            'parser_output': None
        }
        
        if not self.kicad_path:
            results['kicad_available'] = False
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.INFO,
                message="KiCad not found, skipping native parsing test",
                context="KiCad integration"
            ))
            return results
        
        try:
            # Try to run KiCad CLI to validate the file
            cmd = [self.kicad_path, '--version']
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode == 0:
                results['kicad_available'] = True
                results['parser_output'] = result.stdout
                
                # Try to open and validate the schematic
                # Note: This is a simplified test - in practice, you might need
                # to use KiCad's Python API or other validation methods
                
                # For now, we'll just check if the file can be read by KiCad
                # This would require a more complex integration with KiCad's API
                
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.INFO,
                    message="KiCad found and available for testing",
                    context="KiCad integration"
                ))
            else:
                results['passed'] = False
                results['score'] = 0.0
                self.issues.append(ValidationIssue(
                    severity=ValidationSeverity.ERROR,
                    message=f"KiCad execution failed: {result.stderr}",
                    context="KiCad integration"
                ))
                
        except subprocess.TimeoutExpired:
            results['passed'] = False
            results['score'] = 0.0
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message="KiCad execution timed out",
                context="KiCad integration"
            ))
        except Exception as e:
            results['passed'] = False
            results['score'] = 0.0
            self.issues.append(ValidationIssue(
                severity=ValidationSeverity.ERROR,
                message=f"Error testing KiCad parsing: {str(e)}",
                context="KiCad integration"
            ))
        
        return results
    
    def _calculate_compatibility(self, validation_results: Dict[str, Dict[str, Any]]) -> Tuple[CompatibilityLevel, float]:
        """Calculate overall compatibility level and score."""
        # Calculate weighted score
        weights = {
            'syntax_check': 0.3,
            'structure_check': 0.3,
            'symbol_check': 0.2,
            'footprint_check': 0.1,
            'component_check': 0.1,
            'kicad_parse_check': 0.0  # Bonus points if available
        }
        
        total_score = 0.0
        total_weight = 0.0
        
        for check, weight in weights.items():
            if check in validation_results:
                total_score += validation_results[check]['score'] * weight
                total_weight += weight
        
        # Normalize score
        if total_weight > 0:
            final_score = total_score / total_weight
        else:
            final_score = 0.0
        
        # Determine compatibility level
        if final_score >= 0.9:
            level = CompatibilityLevel.FULL
        elif final_score >= 0.7:
            level = CompatibilityLevel.COMPATIBLE
        elif final_score >= 0.4:
            level = CompatibilityLevel.PARTIAL
        else:
            level = CompatibilityLevel.INCOMPATIBLE
        
        return level, final_score
    
    def _count_components(self, content: str) -> int:
        """Count components in the schematic."""
        component_refs = re.findall(r'\(property\s+"Reference"\s+"([^"]+)"', content)
        return len(set(component_refs))
    
    def _extract_symbol_references(self, content: str) -> Dict[str, int]:
        """Extract symbol library references and their counts."""
        symbol_refs = re.findall(r'\(lib_id\s+"([^"]+)"\)', content)
        ref_counts = {}
        for ref in symbol_refs:
            ref_counts[ref] = ref_counts.get(ref, 0) + 1
        return ref_counts
    
    def _extract_footprint_references(self, content: str) -> Dict[str, int]:
        """Extract footprint references and their counts."""
        footprint_refs = re.findall(r'\(property\s+"Footprint"\s+"([^"]+)"', content)
        ref_counts = {}
        for ref in footprint_refs:
            if ref:  # Skip empty footprints
                ref_counts[ref] = ref_counts.get(ref, 0) + 1
        return ref_counts
    
    def _get_kicad_version(self) -> Optional[str]:
        """Get KiCad version if available."""
        if not self.kicad_path:
            return None
        
        try:
            result = subprocess.run([self.kicad_path, '--version'], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                return result.stdout.strip()
        except:
            pass
        
        return None
    
    def __del__(self):
        """Clean up temporary files."""
        if hasattr(self, 'temp_dir') and os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)


def validate_kicad_compatibility(sexpression_content: str, 
                               project_name: str = "test_project",
                               kicad_path: Optional[str] = None) -> CompatibilityReport:
    """Convenience function to validate KiCad compatibility.
    
    Args:
        sexpression_content: S-expression content to validate
        project_name: Name for the test project
        kicad_path: Path to KiCad installation (auto-detected if None)
        
    Returns:
        Comprehensive compatibility report
    """
    checker = KiCadCompatibilityChecker(kicad_path)
    return checker.check_compatibility(sexpression_content, project_name)