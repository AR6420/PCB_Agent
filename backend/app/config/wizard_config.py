"""
Connection Wizard Configuration for PCB Agent v2

This configuration file contains all settings for the AI-Assisted Connection Wizard,
maintaining complete isolation from existing PCB Agent configurations while providing
comprehensive control over wizard behavior.
"""

import os
from typing import Dict, Any, List
from enum import Enum

# ============================================================================
# Core Wizard Settings
# ============================================================================

class WizardMode(str, Enum):
    """Available wizard modes"""
    AI_ASSISTED = "AI_ASSISTED"
    SKIP = "SKIP"

# Feature toggles
ENABLE_CONNECTION_WIZARD = os.getenv("ENABLE_CONNECTION_WIZARD", "true").lower() == "true"
WIZARD_MODE_DEFAULT = os.getenv("WIZARD_MODE_DEFAULT", WizardMode.AI_ASSISTED.value)

# Session management
WIZARD_SESSION_TIMEOUT = int(os.getenv("WIZARD_SESSION_TIMEOUT", "21600"))  # 6 hours in seconds (was 1 hour)
WIZARD_SESSION_CLEANUP_INTERVAL = int(os.getenv("WIZARD_SESSION_CLEANUP_INTERVAL", "300"))  # 5 minutes
MAX_ACTIVE_SESSIONS = int(os.getenv("MAX_ACTIVE_SESSIONS", "100"))

# Connection limits
MAX_CONNECTIONS_PER_PROJECT = int(os.getenv("MAX_CONNECTIONS_PER_PROJECT", "1000"))
MAX_CONNECTIONS_PER_NET = int(os.getenv("MAX_CONNECTIONS_PER_NET", "50"))
MAX_PINS_PER_CONNECTION = int(os.getenv("MAX_PINS_PER_CONNECTION", "20"))

# Performance settings
WIZARD_OPERATION_TIMEOUT = int(os.getenv("WIZARD_OPERATION_TIMEOUT", "30"))  # seconds
WIZARD_MAX_PARALLEL_OPERATIONS = int(os.getenv("WIZARD_MAX_PARALLEL_OPERATIONS", "5"))

# ============================================================================
# AI/LLM Integration Settings
# ============================================================================

# Model configuration
WIZARD_LLM_MODEL = os.getenv("WIZARD_LLM_MODEL", "gpt-oss:120b")
WIZARD_LLM_FALLBACK_MODELS = [
    "codellama:7b",
    "llama3.1:latest",
    "deepseek-coder:6.7b"
]

# LLM parameters
WIZARD_LLM_TEMPERATURE = float(os.getenv("WIZARD_LLM_TEMPERATURE", "0.3"))
WIZARD_LLM_MAX_TOKENS = int(os.getenv("WIZARD_LLM_MAX_TOKENS", "2000"))
WIZARD_LLM_TOP_P = float(os.getenv("WIZARD_LLM_TOP_P", "0.9"))
WIZARD_LLM_TOP_K = int(os.getenv("WIZARD_LLM_TOP_K", "40"))

# AI service settings
AI_SERVICE_TIMEOUT = int(os.getenv("AI_SERVICE_TIMEOUT", "10"))  # seconds
AI_SERVICE_MAX_RETRIES = int(os.getenv("AI_SERVICE_MAX_RETRIES", "3"))
AI_SERVICE_RETRY_DELAY = float(os.getenv("AI_SERVICE_RETRY_DELAY", "1.0"))  # seconds

# AI suggestion settings
AI_SUGGESTION_CONFIDENCE_THRESHOLD = float(os.getenv("AI_SUGGESTION_CONFIDENCE_THRESHOLD", "0.7"))
AI_SUGGESTION_MAX_COUNT = int(os.getenv("AI_SUGGESTION_MAX_COUNT", "10"))
AI_SUGGESTION_ENABLE_REASONING = os.getenv("AI_SUGGESTION_ENABLE_REASONING", "true").lower() == "true"

# Natural language processing
NL_PARSING_CONFIDENCE_THRESHOLD = float(os.getenv("NL_PARSING_CONFIDENCE_THRESHOLD", "0.6"))
NL_PARSING_MAX_RETRIES = int(os.getenv("NL_PARSING_MAX_RETRIES", "2"))
ENABLE_NL_FALLBACK_PATTERNS = os.getenv("ENABLE_NL_FALLBACK_PATTERNS", "true").lower() == "true"

# ============================================================================
# Validation Configuration
# ============================================================================

# Validation enforcement levels
ENFORCE_STRICT_VALIDATION = os.getenv("ENFORCE_STRICT_VALIDATION", "false").lower() == "true"
ALLOW_WARNING_OVERRIDE = os.getenv("ALLOW_WARNING_OVERRIDE", "true").lower() == "true"
VALIDATION_FAIL_ON_ERRORS = os.getenv("VALIDATION_FAIL_ON_ERRORS", "true").lower() == "true"

# Electrical design rules
REQUIRE_POWER_CONNECTIONS = os.getenv("REQUIRE_POWER_CONNECTIONS", "true").lower() == "true"
REQUIRE_GROUND_CONNECTIONS = os.getenv("REQUIRE_GROUND_CONNECTIONS", "true").lower() == "true"
ENFORCE_CURRENT_LIMITING = os.getenv("ENFORCE_CURRENT_LIMITING", "true").lower() == "true"
ENFORCE_VOLTAGE_COMPATIBILITY = os.getenv("ENFORCE_VOLTAGE_COMPATIBILITY", "true").lower() == "true"

# Validation tolerances
VOLTAGE_TOLERANCE_PERCENT = float(os.getenv("VOLTAGE_TOLERANCE_PERCENT", "10.0"))
CURRENT_SAFETY_FACTOR = float(os.getenv("CURRENT_SAFETY_FACTOR", "0.8"))
POWER_DERATING_FACTOR = float(os.getenv("POWER_DERATING_FACTOR", "0.7"))

# Validation rule configuration
VALIDATION_RULES_ENABLED = {
    "short_circuit": os.getenv("VALIDATION_RULE_SHORT_CIRCUIT", "true").lower() == "true",
    "voltage_compatibility": os.getenv("VALIDATION_RULE_VOLTAGE_COMPAT", "true").lower() == "true",
    "current_limits": os.getenv("VALIDATION_RULE_CURRENT_LIMITS", "true").lower() == "true",
    "multiple_drivers": os.getenv("VALIDATION_RULE_MULTIPLE_DRIVERS", "true").lower() == "true",
    "floating_inputs": os.getenv("VALIDATION_RULE_FLOATING_INPUTS", "true").lower() == "true",
    "missing_power": os.getenv("VALIDATION_RULE_MISSING_POWER", "true").lower() == "true",
    "missing_ground": os.getenv("VALIDATION_RULE_MISSING_GROUND", "true").lower() == "true",
    "led_current_limiting": os.getenv("VALIDATION_RULE_LED_CURRENT", "true").lower() == "true",
    "i2c_pullups": os.getenv("VALIDATION_RULE_I2C_PULLUPS", "true").lower() == "true",
    "net_naming": os.getenv("VALIDATION_RULE_NET_NAMING", "true").lower() == "true",
    "pin_compatibility": os.getenv("VALIDATION_RULE_PIN_COMPAT", "true").lower() == "true",
    "communication_completeness": os.getenv("VALIDATION_RULE_COMM_COMPLETE", "true").lower() == "true"
}

# ============================================================================
# Circuit Pattern Recognition
# ============================================================================

# Pattern detection settings
ENABLE_CIRCUIT_PATTERN_DETECTION = os.getenv("ENABLE_CIRCUIT_PATTERN_DETECTION", "true").lower() == "true"
PATTERN_DETECTION_CONFIDENCE_THRESHOLD = float(os.getenv("PATTERN_DETECTION_CONFIDENCE", "0.6"))

# Supported circuit patterns
SUPPORTED_CIRCUIT_PATTERNS = [
    "led_driver",
    "power_distribution", 
    "ground_plane",
    "i2c_bus",
    "spi_bus",
    "uart_communication",
    "crystal_oscillator",
    "rc_filter",
    "voltage_divider",
    "pull_up_resistor"
]

# Pattern-specific settings
PATTERN_SETTINGS = {
    "led_driver": {
        "default_current_limit": 0.020,  # 20mA
        "voltage_levels": [3.3, 5.0],
        "resistor_values": [220, 330, 470, 1000]  # ohms
    },
    "i2c_bus": {
        "default_pullup_value": 4700,  # 4.7kΩ
        "supported_voltages": [1.8, 3.3, 5.0],
        "required_signals": ["SDA", "SCL"]
    },
    "spi_bus": {
        "required_signals": ["MOSI", "MISO", "SCLK", "CS"],
        "optional_signals": ["RST", "INT"]
    },
    "crystal_oscillator": {
        "typical_frequencies": [8000000, 16000000, 32768],
        "load_capacitor_values": [22e-12, 18e-12, 15e-12]  # pF
    }
}

# ============================================================================
# Integration Settings
# ============================================================================

# Service integration
ENABLE_COMPONENT_TYPE_DETECTOR = os.getenv("ENABLE_COMPONENT_TYPE_DETECTOR", "true").lower() == "true"
ENABLE_CIRCUIT_PATTERN_DETECTOR = os.getenv("ENABLE_CIRCUIT_PATTERN_DETECTOR", "true").lower() == "true"
ENABLE_OLLAMA_INTEGRATION = os.getenv("ENABLE_OLLAMA_INTEGRATION", "true").lower() == "true"

# Output format compatibility
OUTPUT_FORMAT_COMPATIBILITY = {
    "label_based_sexp_generator": True,
    "net_label_generator": True,
    "dynamic_sexp_generator": False,  # Legacy compatibility
    "sexpression_generator": False    # Basic compatibility
}

# Component enhancement settings
COMPONENT_ENHANCEMENT = {
    "add_type_analysis": True,
    "add_pattern_detection": True,
    "add_electrical_specs": True,
    "add_pin_definitions": True
}

# ============================================================================
# Logging and Debugging
# ============================================================================

# Logging configuration
WIZARD_LOG_LEVEL = os.getenv("WIZARD_LOG_LEVEL", "INFO").upper()
WIZARD_LOG_TO_FILE = os.getenv("WIZARD_LOG_TO_FILE", "true").lower() == "true"
WIZARD_LOG_FILE_PATH = os.getenv("WIZARD_LOG_FILE_PATH", "logs/wizard.log")
WIZARD_LOG_MAX_SIZE = int(os.getenv("WIZARD_LOG_MAX_SIZE", "10485760"))  # 10MB
WIZARD_LOG_BACKUP_COUNT = int(os.getenv("WIZARD_LOG_BACKUP_COUNT", "5"))

# Debug settings
ENABLE_WIZARD_DEBUG = os.getenv("ENABLE_WIZARD_DEBUG", "false").lower() == "true"
WIZARD_DEBUG_SAVE_SESSIONS = os.getenv("WIZARD_DEBUG_SAVE_SESSIONS", "false").lower() == "true"
WIZARD_DEBUG_LOG_OPERATIONS = os.getenv("WIZARD_DEBUG_LOG_OPERATIONS", "true").lower() == "true"

# Performance monitoring
ENABLE_PERFORMANCE_MONITORING = os.getenv("ENABLE_PERFORMANCE_MONITORING", "true").lower() == "true"
PERFORMANCE_LOG_SLOW_OPERATIONS = os.getenv("PERFORMANCE_LOG_SLOW_OPERATIONS", "true").lower() == "true"
SLOW_OPERATION_THRESHOLD = float(os.getenv("SLOW_OPERATION_THRESHOLD", "1.0"))  # seconds

# ============================================================================
# Advanced Settings
# ============================================================================

# Memory management
WIZARD_MAX_MEMORY_USAGE = int(os.getenv("WIZARD_MAX_MEMORY_USAGE", "268435456"))  # 256MB
WIZARD_GARBAGE_COLLECTION_INTERVAL = int(os.getenv("WIZARD_GC_INTERVAL", "600"))  # 10 minutes

# Caching settings
ENABLE_WIZARD_CACHING = os.getenv("ENABLE_WIZARD_CACHING", "true").lower() == "true"
WIZARD_CACHE_SIZE = int(os.getenv("WIZARD_CACHE_SIZE", "100"))
WIZARD_CACHE_TTL = int(os.getenv("WIZARD_CACHE_TTL", "1800"))  # 30 minutes

# API settings
WIZARD_API_RATE_LIMIT = int(os.getenv("WIZARD_API_RATE_LIMIT", "100"))  # requests per minute
WIZARD_API_TIMEOUT = int(os.getenv("WIZARD_API_TIMEOUT", "30"))  # seconds

# ============================================================================
# Configuration Validation and Utilities
# ============================================================================

def validate_configuration() -> Dict[str, Any]:
    """
    Validate wizard configuration settings.
    
    Returns:
        Dict containing validation results and any errors
    """
    errors = []
    warnings = []
    
    # Validate numeric ranges
    if not 0.0 <= WIZARD_LLM_TEMPERATURE <= 2.0:
        errors.append("WIZARD_LLM_TEMPERATURE must be between 0.0 and 2.0")
    
    if not 0.1 <= AI_SUGGESTION_CONFIDENCE_THRESHOLD <= 1.0:
        errors.append("AI_SUGGESTION_CONFIDENCE_THRESHOLD must be between 0.1 and 1.0")
    
    if WIZARD_SESSION_TIMEOUT < 60:
        warnings.append("WIZARD_SESSION_TIMEOUT less than 60 seconds may cause frequent timeouts")
    
    if MAX_CONNECTIONS_PER_PROJECT > 5000:
        warnings.append("MAX_CONNECTIONS_PER_PROJECT > 5000 may impact performance")
    
    # Validate model availability
    if ENABLE_CONNECTION_WIZARD and not WIZARD_LLM_MODEL:
        errors.append("WIZARD_LLM_MODEL must be specified when wizard is enabled")
    
    return {
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings
    }

def get_wizard_config_summary() -> Dict[str, Any]:
    """
    Get summary of current wizard configuration.
    
    Returns:
        Dict containing configuration summary
    """
    return {
        "wizard_enabled": ENABLE_CONNECTION_WIZARD,
        "default_mode": WIZARD_MODE_DEFAULT,
        "session_timeout_hours": WIZARD_SESSION_TIMEOUT / 3600,
        "max_connections": MAX_CONNECTIONS_PER_PROJECT,
        "ai_model": WIZARD_LLM_MODEL,
        "ai_confidence_threshold": AI_SUGGESTION_CONFIDENCE_THRESHOLD,
        "strict_validation": ENFORCE_STRICT_VALIDATION,
        "enabled_validation_rules": sum(1 for enabled in VALIDATION_RULES_ENABLED.values() if enabled),
        "supported_patterns": len(SUPPORTED_CIRCUIT_PATTERNS),
        "integration_services": {
            "component_detector": ENABLE_COMPONENT_TYPE_DETECTOR,
            "pattern_detector": ENABLE_CIRCUIT_PATTERN_DETECTOR,
            "ollama": ENABLE_OLLAMA_INTEGRATION
        }
    }

def get_runtime_config() -> Dict[str, Any]:
    """
    Get runtime configuration for wizard services.
    
    Returns:
        Dict containing runtime configuration
    """
    return {
        "session_timeout": WIZARD_SESSION_TIMEOUT,
        "max_active_sessions": MAX_ACTIVE_SESSIONS,
        "operation_timeout": WIZARD_OPERATION_TIMEOUT,
        "llm_config": {
            "model": WIZARD_LLM_MODEL,
            "temperature": WIZARD_LLM_TEMPERATURE,
            "max_tokens": WIZARD_LLM_MAX_TOKENS,
            "fallback_models": WIZARD_LLM_FALLBACK_MODELS
        },
        "validation_config": {
            "strict_mode": ENFORCE_STRICT_VALIDATION,
            "allow_warnings": ALLOW_WARNING_OVERRIDE,
            "enabled_rules": [rule for rule, enabled in VALIDATION_RULES_ENABLED.items() if enabled]
        },
        "pattern_config": {
            "detection_enabled": ENABLE_CIRCUIT_PATTERN_DETECTION,
            "confidence_threshold": PATTERN_DETECTION_CONFIDENCE_THRESHOLD,
            "supported_patterns": SUPPORTED_CIRCUIT_PATTERNS
        }
    }

# ============================================================================
# Environment-Specific Overrides
# ============================================================================

# Development environment overrides
if os.getenv("ENVIRONMENT", "production").lower() == "development":
    ENABLE_WIZARD_DEBUG = True
    WIZARD_DEBUG_LOG_OPERATIONS = True
    WIZARD_LOG_LEVEL = "DEBUG"

# Testing environment overrides
if os.getenv("ENVIRONMENT", "production").lower() == "testing":
    WIZARD_SESSION_TIMEOUT = 300  # 5 minutes for tests
    MAX_ACTIVE_SESSIONS = 10
    AI_SERVICE_TIMEOUT = 5  # Faster timeout for tests

# Production environment security
if os.getenv("ENVIRONMENT", "production").lower() == "production":
    ENFORCE_STRICT_VALIDATION = True
    ENABLE_WIZARD_DEBUG = False
    WIZARD_DEBUG_SAVE_SESSIONS = False