"""
Actionable Error Messages Service

This service transforms technical error messages into user-friendly,
actionable guidance that helps users understand and fix issues.
"""

import re
import logging
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

class ErrorCategory(Enum):
    """Categories of errors with different handling strategies."""
    DATA_QUALITY = "data_quality"
    VALIDATION = "validation" 
    SYSTEM = "system"
    NETWORK = "network"
    USER_INPUT = "user_input"
    CONFIGURATION = "configuration"

class ErrorSeverity(Enum):
    """Error severity levels."""
    CRITICAL = "critical"    # Blocks all functionality
    HIGH = "high"           # Blocks primary functionality 
    MEDIUM = "medium"       # Reduces functionality
    LOW = "low"             # Minor issues, warnings only

@dataclass
class ActionableError:
    """User-friendly error with actionable guidance."""
    title: str
    message: str
    category: ErrorCategory
    severity: ErrorSeverity
    user_actions: List[str]
    technical_details: Optional[str]
    help_links: List[str]
    recovery_options: List[Dict[str, Any]]
    progress_info: Optional[str]
    example_fix: Optional[str]

class ActionableErrorService:
    """Service for creating user-friendly, actionable error messages."""
    
    # Common error patterns and their user-friendly translations
    ERROR_PATTERNS = {
        # Data Quality Errors
        r"validation error.*missing": {
            "category": ErrorCategory.DATA_QUALITY,
            "severity": ErrorSeverity.MEDIUM,
            "title": "Missing Required Information",
            "message_template": "Some components are missing required information",
            "actions": [
                "Add missing component references (R1, C1, U1, etc.)",
                "Provide component values (1K, 100nF, ATmega328P, etc.)",
                "Include component descriptions",
                "Try the data repair tool to fix automatically"
            ]
        },
        
        r"Field required.*reference": {
            "category": ErrorCategory.DATA_QUALITY,
            "severity": ErrorSeverity.HIGH,
            "title": "Component References Missing",
            "message_template": "Components need reference designators like R1, C1, U1",
            "actions": [
                "Add reference designators to all components",
                "Use standard format: R1, R2, C1, C2, U1, D1, etc.",
                "Check that your BOM file has a Reference or Ref column",
                "Use the progressive initialization to auto-fix references"
            ]
        },
        
        r"object of type.*has no len": {
            "category": ErrorCategory.SYSTEM,
            "severity": ErrorSeverity.MEDIUM,
            "title": "Data Format Issue",
            "message_template": "The data format is not what the system expected",
            "actions": [
                "Check that you uploaded a valid BOM file",
                "Ensure the file has the correct format (CSV, Excel, JSON)",
                "Try refreshing the page and uploading again",
                "Use the data repair tool to normalize the format"
            ]
        },
        
        r"Unprocessable Entity": {
            "category": ErrorCategory.VALIDATION,
            "severity": ErrorSeverity.MEDIUM,
            "title": "Data Validation Failed",
            "message_template": "Some component data couldn't be validated",
            "actions": [
                "Check component data for missing or invalid values",
                "Ensure all components have references and values",
                "Use manual mode to skip strict validation",
                "Try the partial initialization endpoint"
            ]
        },
        
        r"Ollama.*not.*available|AI.*service.*unavailable": {
            "category": ErrorCategory.SYSTEM,
            "severity": ErrorSeverity.LOW,
            "title": "AI Features Unavailable",
            "message_template": "AI assistance is currently unavailable",
            "actions": [
                "Continue with manual mode - full functionality available",
                "AI features are optional and not required",
                "Contact administrator if AI features are needed",
                "All core features work without AI"
            ]
        },
        
        r"timeout|timed out": {
            "category": ErrorCategory.NETWORK,
            "severity": ErrorSeverity.MEDIUM,
            "title": "Operation Timed Out",
            "message_template": "The operation took too long to complete",
            "actions": [
                "Try again with a smaller BOM file",
                "Check your internet connection",
                "Use manual mode for faster processing",
                "Contact support if timeouts persist"
            ]
        },
        
        r"session.*not.*found|session.*expired": {
            "category": ErrorCategory.SYSTEM,
            "severity": ErrorSeverity.MEDIUM,
            "title": "Session Expired",
            "message_template": "Your session has expired or was not found",
            "actions": [
                "Refresh the page to start a new session",
                "Upload your BOM file again",
                "Check that you haven't been idle too long",
                "Your data is safe - just need to restart the wizard"
            ]
        },
        
        r"Connection.*refused|service.*unavailable": {
            "category": ErrorCategory.NETWORK,
            "severity": ErrorSeverity.HIGH,
            "title": "Service Connection Failed",
            "message_template": "Unable to connect to required services",
            "actions": [
                "Check your internet connection",
                "Try refreshing the page",
                "Contact support if the issue persists",
                "Use offline mode if available"
            ]
        },
        
        r"Unknown.*Generic.*value": {
            "category": ErrorCategory.DATA_QUALITY,
            "severity": ErrorSeverity.LOW,
            "title": "Generic Component Values",
            "message_template": "Some components have placeholder values",
            "actions": [
                "Replace 'Unknown' with actual component values",
                "Use specific values like '1K', '100nF', 'ATmega328P'",
                "The system can extract values from descriptions",
                "Use data repair to automatically fix these issues"
            ]
        }
    }
    
    # Recovery options based on error category
    RECOVERY_OPTIONS = {
        ErrorCategory.DATA_QUALITY: [
            {
                "title": "Use Data Repair Tool",
                "description": "Automatically fix common data issues",
                "action": "repair_data",
                "priority": "high"
            },
            {
                "title": "Try Manual Mode",
                "description": "Continue with reduced validation",
                "action": "manual_mode", 
                "priority": "medium"
            },
            {
                "title": "Edit Component Data",
                "description": "Fix issues in your BOM file",
                "action": "edit_data",
                "priority": "low"
            }
        ],
        
        ErrorCategory.VALIDATION: [
            {
                "title": "Use Partial Initialization",
                "description": "Initialize with incomplete data",
                "action": "partial_init",
                "priority": "high"
            },
            {
                "title": "Skip Validation",
                "description": "Continue without strict validation",
                "action": "skip_validation",
                "priority": "medium"
            },
            {
                "title": "Progressive Initialization",
                "description": "Try multiple initialization strategies",
                "action": "progressive_init",
                "priority": "high"
            }
        ],
        
        ErrorCategory.SYSTEM: [
            {
                "title": "Refresh and Retry",
                "description": "Start fresh with a new session",
                "action": "refresh",
                "priority": "high"
            },
            {
                "title": "Use Emergency Mode",
                "description": "Basic functionality with minimal features",
                "action": "emergency_mode",
                "priority": "medium"
            },
            {
                "title": "Contact Support", 
                "description": "Get help with technical issues",
                "action": "contact_support",
                "priority": "low"
            }
        ],
        
        ErrorCategory.NETWORK: [
            {
                "title": "Check Connection",
                "description": "Verify internet connectivity",
                "action": "check_connection",
                "priority": "high"
            },
            {
                "title": "Retry Operation",
                "description": "Try the same operation again",
                "action": "retry",
                "priority": "high"
            },
            {
                "title": "Use Offline Mode",
                "description": "Continue without network features",
                "action": "offline_mode",
                "priority": "medium"
            }
        ]
    }
    
    # Help links for different error types
    HELP_LINKS = {
        ErrorCategory.DATA_QUALITY: [
            "BOM File Format Guide",
            "Component Data Requirements",
            "Data Repair Tool Documentation"
        ],
        ErrorCategory.VALIDATION: [
            "Connection Wizard Modes",
            "Component Validation Rules",
            "Troubleshooting Guide"
        ],
        ErrorCategory.SYSTEM: [
            "System Status Page",
            "Technical Support",
            "Known Issues"
        ]
    }
    
    def create_actionable_error(
        self,
        original_error: str,
        context: Optional[Dict[str, Any]] = None,
        component_info: Optional[Dict[str, Any]] = None
    ) -> ActionableError:
        """
        Transform a technical error into user-friendly actionable guidance.
        
        Args:
            original_error: Original technical error message
            context: Additional context (component count, session info, etc.)
            component_info: Information about which components failed
            
        Returns:
            ActionableError with user-friendly guidance
        """
        
        # Find matching error pattern
        error_config = self._match_error_pattern(original_error)
        
        if not error_config:
            # Fallback for unknown errors
            error_config = self._create_generic_error_config(original_error)
        
        # Build the actionable error
        actionable_error = ActionableError(
            title=error_config["title"],
            message=self._build_contextualized_message(error_config, context, component_info),
            category=error_config["category"],
            severity=error_config["severity"],
            user_actions=self._customize_actions(error_config["actions"], context, component_info),
            technical_details=self._format_technical_details(original_error, context),
            help_links=self.HELP_LINKS.get(error_config["category"], []),
            recovery_options=self.RECOVERY_OPTIONS.get(error_config["category"], []),
            progress_info=self._create_progress_info(context),
            example_fix=self._create_example_fix(error_config, component_info)
        )
        
        return actionable_error
    
    def _match_error_pattern(self, error_message: str) -> Optional[Dict[str, Any]]:
        """Find the best matching error pattern."""
        error_lower = error_message.lower()
        
        for pattern, config in self.ERROR_PATTERNS.items():
            if re.search(pattern, error_lower, re.IGNORECASE):
                return config
        
        return None
    
    def _create_generic_error_config(self, error_message: str) -> Dict[str, Any]:
        """Create generic error configuration for unknown errors."""
        return {
            "category": ErrorCategory.SYSTEM,
            "severity": ErrorSeverity.MEDIUM,
            "title": "Unexpected Error Occurred",
            "message_template": "An unexpected error occurred during processing",
            "actions": [
                "Try refreshing the page and starting over",
                "Check that your BOM file is properly formatted",
                "Use manual mode to bypass automatic processing",
                "Contact support if the issue persists"
            ]
        }
    
    def _build_contextualized_message(
        self,
        error_config: Dict[str, Any],
        context: Optional[Dict[str, Any]],
        component_info: Optional[Dict[str, Any]]
    ) -> str:
        """Build a contextualized error message."""
        
        base_message = error_config["message_template"]
        
        # Add context-specific information
        if context:
            if context.get("component_count"):
                base_message += f" (affecting {context['component_count']} components)"
            
            if context.get("session_id"):
                base_message += f" in session {context['session_id'][:8]}..."
        
        # Add component-specific information
        if component_info:
            if component_info.get("failed_components"):
                failed = component_info["failed_components"][:3]  # Show first 3
                components_str = ", ".join(failed)
                if len(component_info["failed_components"]) > 3:
                    components_str += f" and {len(component_info['failed_components']) - 3} more"
                base_message += f". Components with issues: {components_str}"
        
        return base_message
    
    def _customize_actions(
        self,
        base_actions: List[str],
        context: Optional[Dict[str, Any]],
        component_info: Optional[Dict[str, Any]]
    ) -> List[str]:
        """Customize actions based on context."""
        
        customized_actions = base_actions.copy()
        
        # Add context-specific actions
        if context:
            if context.get("has_ai_service"):
                customized_actions.append("Try AI-assisted mode for automatic fixes")
            else:
                customized_actions.append("AI features unavailable - use manual mode")
        
        # Add component-specific actions
        if component_info:
            if component_info.get("missing_references"):
                customized_actions.insert(0, "Add missing component references (R1, C1, U1, etc.)")
            
            if component_info.get("missing_values"):
                customized_actions.insert(0, "Add missing component values (1K, 100nF, LED, etc.)")
        
        return customized_actions
    
    def _format_technical_details(
        self,
        original_error: str,
        context: Optional[Dict[str, Any]]
    ) -> str:
        """Format technical details for advanced users."""
        
        details = f"Technical Error: {original_error}"
        
        if context:
            if context.get("traceback"):
                details += f"\n\nStack Trace: {context['traceback']}"
            
            if context.get("request_id"):
                details += f"\n\nRequest ID: {context['request_id']}"
        
        return details
    
    def _create_progress_info(self, context: Optional[Dict[str, Any]]) -> Optional[str]:
        """Create progress information if available."""
        
        if not context:
            return None
        
        progress_parts = []
        
        if context.get("components_processed") is not None and context.get("total_components"):
            processed = context["components_processed"]
            total = context["total_components"] 
            progress_parts.append(f"{processed}/{total} components processed")
        
        if context.get("validation_passed") is not None and context.get("total_validations"):
            passed = context["validation_passed"]
            total = context["total_validations"]
            progress_parts.append(f"{passed}/{total} validations passed")
        
        if progress_parts:
            return " • ".join(progress_parts)
        
        return None
    
    def _create_example_fix(
        self,
        error_config: Dict[str, Any],
        component_info: Optional[Dict[str, Any]]
    ) -> Optional[str]:
        """Create an example fix based on the error type."""
        
        if error_config["category"] == ErrorCategory.DATA_QUALITY:
            if component_info and component_info.get("failed_components"):
                component = component_info["failed_components"][0]
                if "reference" in error_config.get("message_template", "").lower():
                    return f'Example: Change "{component}" to "R1" (for resistor) or "C1" (for capacitor)'
                elif "value" in error_config.get("message_template", "").lower():
                    return f'Example: Change "Unknown" to "1K" (for resistor) or "100nF" (for capacitor)'
            else:
                return 'Example: R1: "1K resistor", C1: "100nF ceramic capacitor", U1: "ATmega328P microcontroller"'
        
        return None
    
    def format_for_api_response(self, actionable_error: ActionableError) -> Dict[str, Any]:
        """Format actionable error for API response."""
        
        return {
            "error": {
                "title": actionable_error.title,
                "message": actionable_error.message,
                "category": actionable_error.category.value,
                "severity": actionable_error.severity.value,
                "technical_details": actionable_error.technical_details
            },
            "user_guidance": {
                "actions": actionable_error.user_actions,
                "recovery_options": actionable_error.recovery_options,
                "help_links": actionable_error.help_links,
                "example_fix": actionable_error.example_fix
            },
            "progress": actionable_error.progress_info,
            "support": {
                "category": actionable_error.category.value,
                "severity": actionable_error.severity.value,
                "can_continue": actionable_error.severity in [ErrorSeverity.LOW, ErrorSeverity.MEDIUM]
            }
        }
    
    def create_validation_summary(
        self,
        total_components: int,
        failed_components: List[str],
        issues: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Create a comprehensive validation summary."""
        
        passed_components = total_components - len(failed_components)
        
        # Categorize issues
        issue_categories = {}
        for issue in issues:
            category = issue.get("category", "unknown")
            if category not in issue_categories:
                issue_categories[category] = []
            issue_categories[category].append(issue)
        
        # Create actionable summary
        summary = {
            "overview": {
                "total_components": total_components,
                "passed": passed_components,
                "failed": len(failed_components),
                "success_rate": (passed_components / total_components * 100) if total_components > 0 else 0
            },
            "issues_by_category": {},
            "recommendations": [],
            "next_steps": []
        }
        
        # Process each issue category
        for category, category_issues in issue_categories.items():
            summary["issues_by_category"][category] = {
                "count": len(category_issues),
                "examples": category_issues[:3],  # Show first 3 examples
                "fix_suggestions": self._get_category_fix_suggestions(category)
            }
        
        # Generate recommendations
        if len(failed_components) == 0:
            summary["recommendations"].append("✅ All components passed validation!")
        elif len(failed_components) < total_components * 0.2:  # Less than 20% failed
            summary["recommendations"].append("Most components are valid - minor fixes needed")
            summary["next_steps"].append("Fix the few remaining issues or use manual mode")
        elif len(failed_components) < total_components * 0.5:  # Less than 50% failed
            summary["recommendations"].append("Moderate data quality issues detected")
            summary["next_steps"].append("Use data repair tool or partial initialization")
        else:  # More than 50% failed
            summary["recommendations"].append("Significant data quality issues - major repairs needed")
            summary["next_steps"].append("Use progressive initialization with data repair")
        
        return summary
    
    def _get_category_fix_suggestions(self, category: str) -> List[str]:
        """Get fix suggestions for a specific issue category."""
        
        suggestions_map = {
            "missing_reference": [
                "Add component references like R1, C1, U1",
                "Check BOM file has Reference or Ref column",
                "Use auto-repair to generate missing references"
            ],
            "missing_value": [
                "Add component values like 1K, 100nF, ATmega328P", 
                "Extract values from description fields",
                "Use 'Unknown' as placeholder if value unavailable"
            ],
            "invalid_format": [
                "Check file format (CSV, Excel, JSON)",
                "Verify column headers are correct",
                "Remove special characters that cause issues"
            ],
            "validation_error": [
                "Use manual mode to bypass strict validation",
                "Fix data issues and retry",
                "Use partial initialization for incomplete data"
            ]
        }
        
        return suggestions_map.get(category, [
            "Review component data for issues",
            "Use data repair tool for automatic fixes",
            "Contact support for assistance"
        ])