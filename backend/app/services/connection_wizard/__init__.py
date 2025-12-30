"""
Connection Wizard Module for PCB Agent v2

This module provides AI-assisted connection definition for PCB components,
replacing the auto-connection system with intelligent user-guided workflows.
Supports three modes: AI_ASSISTED, MANUAL, and SKIP.

The module is completely isolated from existing PCB Agent services while
providing seamless integration points for enhanced functionality.

Primary Entry Point:
    WizardService - Main orchestrator for all connection wizard operations

Configuration:
    Settings are loaded from app.config.wizard_config with environment variable overrides.
    Use get_wizard_config() to access current configuration.

Usage Example:
    from app.services.connection_wizard import WizardService, ConnectionMode
    
    wizard = WizardService()
    session = await wizard.initialize_wizard(bom_data, ConnectionMode.AI_ASSISTED)
    intent = await wizard.process_natural_language(session.session_id, "Connect LED D1 to pin 5")
    suggestions = await wizard.get_ai_suggestions(session.session_id, intent)
    final_connections = await wizard.finalize_connections(session.session_id)

Module Initialization:
    The module automatically validates configuration on import and provides
    utilities for runtime configuration management.
"""

from .connection_models import (
    ConnectionMode,
    ConnectionAction, 
    ConnectionCategory,
    ConnectionType,
    ValidationStatus,
    PinType,
    ComponentType,
    PinReference,
    Connection,
    ConnectionIntent,
    ConnectionSuggestion,
    ConnectionRule,
    ValidationIssue,
    ValidationResult,
    WizardSession,
    ConnectionSet,
    WizardInitRequest,
    ConnectionRequest,
    WizardResponse
)

# Natural language parsing has been replaced by DirectLangChain processing
# The following classes are no longer available:
# - NaturalLanguageParser (use DirectLangChainConnectionService instead)
# - ParsingError, ComponentAmbiguityError, InvalidPinError, ConflictingInstructionsError

from .ai_connection_engine import (
    AIConnectionEngine,
    CircuitPattern,
    PatternConfidence,
    ElectricalRule as AIElectricalRule
)

from .connection_validator import (
    ConnectionValidator,
    ValidationLevel,
    ElectricalRule,
    ComponentInfo,
    ValidationRule
)

from .wizard_service import (
    WizardService,
    SessionTimeoutError,
    SessionNotFoundError
)

from .direct_langchain_service import (
    DirectLangChainConnectionService,
    DirectConnectionRequest,
    DirectConnectionResponse,
    process_direct_connection
)

from .integration_bridge import (
    IntegrationBridge,
    NetLabelInfo,
    IntegrationResult,
    create_integration_bridge,
    convert_wizard_connections_for_schematic,
    handle_wizard_skip,
    validate_bridge_compatibility
)

__all__ = [
    # Primary service (main entry point)
    'WizardService',
    
    # Core enums
    'ConnectionMode',
    'ConnectionAction', 
    'ConnectionCategory',
    'ConnectionType',
    'ValidationStatus',
    'PinType',
    'ComponentType',
    
    # Core models
    'PinReference',
    'Connection',
    'ConnectionIntent',
    'ConnectionSuggestion',
    
    # Validation models
    'ConnectionRule',
    'ValidationIssue', 
    'ValidationResult',
    
    # Session models
    'WizardSession',
    'ConnectionSet',
    
    # API models
    'WizardInitRequest',
    'ConnectionRequest',
    'WizardResponse',
    
    # Supporting services
    'NaturalLanguageParser',
    'AIConnectionEngine',
    'ConnectionValidator',
    
    # Service-specific models and exceptions
    'ParsingError',
    'ComponentAmbiguityError',
    'InvalidPinError',
    'ConflictingInstructionsError',
    'CircuitPattern',
    'PatternConfidence',
    'AIElectricalRule',
    'ValidationLevel',
    'ElectricalRule',
    'ComponentInfo',
    'ValidationRule',
    'SessionTimeoutError',
    'SessionNotFoundError',
    
    # Integration bridge
    'IntegrationBridge',
    'NetLabelInfo',
    'IntegrationResult',
    'create_integration_bridge',
    'convert_wizard_connections_for_schematic',
    'handle_wizard_skip',
    'validate_bridge_compatibility'
]

# Version information
__version__ = '1.0.0'
__author__ = 'PCB Agent v2 - Connection Wizard'

# Module metadata for integration
MODULE_INFO = {
    'name': 'connection_wizard',
    'version': __version__,
    'description': 'AI-Assisted Connection Wizard for PCB Agent v2',
    'supported_modes': ['AI_ASSISTED', 'MANUAL', 'SKIP'],
    'primary_entry_point': 'WizardService',
    'main_workflow_methods': [
        'initialize_wizard',
        'process_natural_language', 
        'get_ai_suggestions',
        'add_connection',
        'validate_all_connections',
        'finalize_connections',
        'skip_wizard'
    ],
    'integration_methods': [
        'convert_to_net_labels',
        'merge_with_auto_connections',
        'prepare_for_sexp_generator',
        'handle_empty_connections',
        'handle_partial_connections'
    ],
    'integration_services': [
        'component_type_detector',  # Enhances component analysis
        'circuit_pattern_detector', # Adds pattern recognition
        'ollama_service'           # Provides AI capabilities
    ],
    'output_compatibility': [
        'label_based_sexp_generator', # Primary schematic generator
        'net_label_generator'         # Net labeling system
    ],
    'isolation_level': 'complete',  # No breaking changes to existing services
    'session_management': True,     # Supports session-based workflows
    'undo_redo_support': True,     # Operation history tracking
    'validation_rules': 12,        # Comprehensive electrical validation
    'ai_integration': 'optional'   # AI enhanced with fallbacks
}

# ============================================================================
# Module Initialization and Configuration
# ============================================================================

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

# Global configuration cache
_config_cache: Optional[Dict[str, Any]] = None
_config_validation_result: Optional[Dict[str, Any]] = None

def _load_configuration() -> Dict[str, Any]:
    """
    Load wizard configuration with proper error handling.
    
    Returns:
        Configuration dictionary
    """
    global _config_cache, _config_validation_result
    
    if _config_cache is not None:
        return _config_cache
    
    try:
        from app.config.wizard_config import (
            validate_configuration,
            get_runtime_config,
            get_wizard_config_summary,
            ENABLE_CONNECTION_WIZARD
        )
        
        # Validate configuration
        _config_validation_result = validate_configuration()
        
        if not _config_validation_result['valid']:
            logger.error(f"Connection Wizard configuration errors: {_config_validation_result['errors']}")
            # Don't prevent import, but log errors
        
        if _config_validation_result['warnings']:
            logger.warning(f"Connection Wizard configuration warnings: {_config_validation_result['warnings']}")
        
        # Load runtime configuration
        _config_cache = get_runtime_config()
        
        # Log initialization status
        config_summary = get_wizard_config_summary()
        if ENABLE_CONNECTION_WIZARD:
            logger.info(f"Connection Wizard enabled - Mode: {config_summary['default_mode']}")
            logger.info(f"AI Model: {config_summary['ai_model']}, Validation Rules: {config_summary['enabled_validation_rules']}")
        else:
            logger.info("Connection Wizard disabled by configuration")
        
        return _config_cache
        
    except ImportError as e:
        logger.warning(f"Could not load wizard configuration: {e}")
        # Return minimal default configuration
        return {
            "session_timeout": 3600,
            "max_active_sessions": 100,
            "operation_timeout": 30,
            "llm_config": {
                "model": "gpt-oss:120b",
                "temperature": 0.3,
                "max_tokens": 2000,
                "fallback_models": ["codellama:7b"]
            }
        }
    except Exception as e:
        logger.error(f"Error loading wizard configuration: {e}")
        raise

def get_wizard_config() -> Dict[str, Any]:
    """
    Get current wizard configuration.
    
    Returns:
        Configuration dictionary
    """
    return _load_configuration()

def get_config_validation_result() -> Optional[Dict[str, Any]]:
    """
    Get configuration validation results.
    
    Returns:
        Validation result dictionary or None if not yet validated
    """
    # Ensure configuration is loaded
    _load_configuration()
    return _config_validation_result

def is_wizard_enabled() -> bool:
    """
    Check if connection wizard is enabled.
    
    Returns:
        True if wizard is enabled
    """
    try:
        from app.config.wizard_config import ENABLE_CONNECTION_WIZARD
        return ENABLE_CONNECTION_WIZARD
    except ImportError:
        logger.warning("Could not check wizard enabled status")
        return False

def reload_configuration() -> Dict[str, Any]:
    """
    Reload wizard configuration (useful for testing or runtime changes).
    
    Returns:
        Reloaded configuration dictionary
    """
    global _config_cache, _config_validation_result
    
    # Clear cache to force reload
    _config_cache = None
    _config_validation_result = None
    
    return _load_configuration()

def get_module_status() -> Dict[str, Any]:
    """
    Get comprehensive module status information.
    
    Returns:
        Module status dictionary
    """
    config_valid = True
    config_errors = []
    
    if _config_validation_result:
        config_valid = _config_validation_result['valid']
        config_errors = _config_validation_result.get('errors', [])
    
    return {
        'module_info': MODULE_INFO,
        'version': __version__,
        'configuration_loaded': _config_cache is not None,
        'configuration_valid': config_valid,
        'configuration_errors': config_errors,
        'wizard_enabled': is_wizard_enabled(),
        'services_available': {
            'WizardService': 'WizardService' in globals(),
            'NaturalLanguageParser': 'NaturalLanguageParser' in globals(),
            'AIConnectionEngine': 'AIConnectionEngine' in globals(),
            'ConnectionValidator': 'ConnectionValidator' in globals()
        }
    }

# ============================================================================
# Module Initialization
# ============================================================================

# Initialize configuration on module import
try:
    _load_configuration()
    logger.info(f"Connection Wizard module initialized successfully (v{__version__})")
except Exception as e:
    logger.error(f"Connection Wizard module initialization failed: {e}")
    # Don't prevent import, but ensure proper error handling

# Add configuration functions to __all__
__all__.extend([
    'get_wizard_config',
    'get_config_validation_result', 
    'is_wizard_enabled',
    'reload_configuration',
    'get_module_status',
    'MODULE_INFO'
])