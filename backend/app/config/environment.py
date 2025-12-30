#!/usr/bin/env python3
"""
Environment Configuration for PCB Agent v2.

Handles environment variables for model configuration, service settings,
and deployment-specific parameters.
"""

import os
import logging
from typing import Dict, Any, Optional, List
from pathlib import Path

logger = logging.getLogger(__name__)


class EnvironmentConfig:
    """
    Centralized environment configuration for PCB Agent v2.
    
    Handles model selection, service configuration, and deployment settings
    through environment variables with sensible defaults.
    """
    
    def __init__(self):
        """Initialize environment configuration with validation."""
        self._load_config()
        self._validate_config()
        self._log_config()
    
    def _load_config(self):
        """Load all configuration from environment variables."""
        
        # Model Configuration
        self.OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gpt-oss:120b")
        self.OLLAMA_FALLBACK_MODEL = os.getenv("OLLAMA_FALLBACK_MODEL", "llama3.1:latest")
        self.OLLAMA_HOST = os.getenv("OLLAMA_HOST", "localhost")
        self.OLLAMA_PORT = int(os.getenv("OLLAMA_PORT", "11434"))
        self.OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "180"))
        self.OLLAMA_TEMPERATURE = float(os.getenv("OLLAMA_TEMPERATURE", "0.3"))
        self.OLLAMA_MAX_TOKENS = int(os.getenv("OLLAMA_MAX_TOKENS", "3000"))
        self.OLLAMA_RETRIES = int(os.getenv("OLLAMA_RETRIES", "3"))
        self.OLLAMA_RETRY_DELAY = float(os.getenv("OLLAMA_RETRY_DELAY", "1.0"))
        
        # Service Configuration
        self.BACKEND_HOST = os.getenv("BACKEND_HOST", "0.0.0.0")
        self.BACKEND_PORT = int(os.getenv("BACKEND_PORT", "3010"))
        self.FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000")
        self.API_PREFIX = os.getenv("API_PREFIX", "/api/v1")
        
        # Feature Flags
        self.ENABLE_LLM = os.getenv("ENABLE_LLM", "true").lower() == "true"
        self.ENABLE_MODEL_MIGRATION = os.getenv("ENABLE_MODEL_MIGRATION", "true").lower() == "true"
        self.ENABLE_AUTO_FALLBACK = os.getenv("ENABLE_AUTO_FALLBACK", "true").lower() == "true"
        self.ENABLE_MODEL_CACHING = os.getenv("ENABLE_MODEL_CACHING", "true").lower() == "true"
        self.ENABLE_PERFORMANCE_MONITORING = os.getenv("ENABLE_PERFORMANCE_MONITORING", "true").lower() == "true"
        
        # Logging Configuration
        self.LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
        self.LOG_MODEL_SELECTION = os.getenv("LOG_MODEL_SELECTION", "true").lower() == "true"
        self.LOG_LLM_REQUESTS = os.getenv("LOG_LLM_REQUESTS", "false").lower() == "true"
        self.LOG_PERFORMANCE_METRICS = os.getenv("LOG_PERFORMANCE_METRICS", "true").lower() == "true"
        
        # Development/Debug Settings
        self.DEBUG_MODE = os.getenv("DEBUG", "false").lower() == "true"
        self.DEVELOPMENT_MODE = os.getenv("DEVELOPMENT", "false").lower() == "true"
        self.SKIP_MODEL_VALIDATION = os.getenv("SKIP_MODEL_VALIDATION", "false").lower() == "true"
        self.FORCE_MODEL_REFRESH = os.getenv("FORCE_MODEL_REFRESH", "false").lower() == "true"
        
        # Resource Limits
        self.MAX_CONCURRENT_REQUESTS = int(os.getenv("MAX_CONCURRENT_REQUESTS", "10"))
        self.MODEL_CACHE_TTL = int(os.getenv("MODEL_CACHE_TTL", "600"))  # seconds
        self.REQUEST_TIMEOUT = int(os.getenv("REQUEST_TIMEOUT", "300"))  # seconds
        
        # Database/Storage (if applicable)
        self.DATABASE_URL = os.getenv("DATABASE_URL", "")
        self.REDIS_URL = os.getenv("REDIS_URL", "")
        self.STORAGE_PATH = Path(os.getenv("STORAGE_PATH", "./storage"))
        self.TEMP_PATH = Path(os.getenv("TEMP_PATH", "./temp"))
        
        # Security Settings
        self.API_KEY = os.getenv("API_KEY", "")
        self.CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*").split(",")
        self.ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "*").split(",")
        
        # Monitoring and Observability
        self.METRICS_ENABLED = os.getenv("METRICS_ENABLED", "true").lower() == "true"
        self.HEALTH_CHECK_INTERVAL = int(os.getenv("HEALTH_CHECK_INTERVAL", "300"))  # seconds
        self.PROMETHEUS_PORT = int(os.getenv("PROMETHEUS_PORT", "8000"))
        
        # Model-specific Overrides
        self.MODEL_SPECIFIC_CONFIG = self._load_model_specific_config()
        
        # Deployment Environment
        self.ENVIRONMENT = os.getenv("ENVIRONMENT", "development")  # development, staging, production
        self.DEPLOYMENT_TYPE = os.getenv("DEPLOYMENT_TYPE", "standalone")  # standalone, docker, kubernetes
    
    def _load_model_specific_config(self) -> Dict[str, Dict[str, Any]]:
        """Load model-specific configuration from environment variables."""
        model_configs = {}
        
        # Pattern: MODEL_{MODEL_NAME}_{PARAM} = value
        # Example: MODEL_GPT_OSS_120B_TIMEOUT = 300
        for key, value in os.environ.items():
            if key.startswith("MODEL_"):
                parts = key.split("_", 2)  # MODEL, model_name, param
                if len(parts) >= 3:
                    model_name_parts = parts[1:-1]  # Everything between MODEL and param
                    param = parts[-1].lower()
                    model_name = "_".join(model_name_parts).lower().replace("_", "-")
                    
                    # Convert model name format (GPT_OSS_120B -> gpt-oss:120b)
                    if ":" not in model_name:
                        # Add colon before numbers at the end
                        import re
                        model_name = re.sub(r'(\d+)([a-z]*)$', r':\1\2', model_name)
                    
                    if model_name not in model_configs:
                        model_configs[model_name] = {}
                    
                    # Convert value to appropriate type
                    try:
                        if param in ['timeout', 'max_tokens', 'retries']:
                            model_configs[model_name][param] = int(value)
                        elif param in ['temperature', 'retry_delay']:
                            model_configs[model_name][param] = float(value)
                        else:
                            model_configs[model_name][param] = value
                    except ValueError:
                        model_configs[model_name][param] = value
        
        return model_configs
    
    def _validate_config(self):
        """Validate configuration values."""
        
        # Validate numeric ranges
        if not 0 <= self.OLLAMA_TEMPERATURE <= 2.0:
            logger.warning(f"OLLAMA_TEMPERATURE {self.OLLAMA_TEMPERATURE} outside range [0.0, 2.0], using 0.3")
            self.OLLAMA_TEMPERATURE = 0.3
        
        if self.OLLAMA_TIMEOUT <= 0:
            logger.warning(f"OLLAMA_TIMEOUT {self.OLLAMA_TIMEOUT} invalid, using 180")
            self.OLLAMA_TIMEOUT = 180
        
        if self.OLLAMA_MAX_TOKENS <= 0:
            logger.warning(f"OLLAMA_MAX_TOKENS {self.OLLAMA_MAX_TOKENS} invalid, using 3000")
            self.OLLAMA_MAX_TOKENS = 3000
        
        if self.OLLAMA_PORT <= 0 or self.OLLAMA_PORT > 65535:
            logger.warning(f"OLLAMA_PORT {self.OLLAMA_PORT} invalid, using 11434")
            self.OLLAMA_PORT = 11434
        
        # Validate paths
        if not self.STORAGE_PATH.parent.exists():
            logger.warning(f"Storage path parent {self.STORAGE_PATH.parent} does not exist")
        
        if not self.TEMP_PATH.parent.exists():
            logger.warning(f"Temp path parent {self.TEMP_PATH.parent} does not exist")
        
        # Validate environment
        if self.ENVIRONMENT not in ["development", "staging", "production"]:
            logger.warning(f"Unknown ENVIRONMENT {self.ENVIRONMENT}, using development")
            self.ENVIRONMENT = "development"
    
    def _log_config(self):
        """Log the current configuration (excluding sensitive data)."""
        if self.LOG_LEVEL == "DEBUG" or self.DEVELOPMENT_MODE:
            config_summary = {
                "model": self.OLLAMA_MODEL,
                "fallback_model": self.OLLAMA_FALLBACK_MODEL,
                "host": f"{self.OLLAMA_HOST}:{self.OLLAMA_PORT}",
                "timeout": self.OLLAMA_TIMEOUT,
                "environment": self.ENVIRONMENT,
                "llm_enabled": self.ENABLE_LLM,
                "migration_enabled": self.ENABLE_MODEL_MIGRATION,
                "debug_mode": self.DEBUG_MODE
            }
            logger.info(f"🔧 Environment configuration loaded: {config_summary}")
            
            if self.MODEL_SPECIFIC_CONFIG:
                logger.debug(f"📋 Model-specific config: {self.MODEL_SPECIFIC_CONFIG}")
    
    def get_model_config(self, model_name: str) -> Dict[str, Any]:
        """
        Get configuration for a specific model, including environment overrides.
        
        Args:
            model_name: Name of the model
            
        Returns:
            Dictionary with model-specific configuration
        """
        base_config = {
            "temperature": self.OLLAMA_TEMPERATURE,
            "max_tokens": self.OLLAMA_MAX_TOKENS,
            "timeout": self.OLLAMA_TIMEOUT,
            "retries": self.OLLAMA_RETRIES,
            "retry_delay": self.OLLAMA_RETRY_DELAY
        }
        
        # Apply model-specific overrides
        if model_name in self.MODEL_SPECIFIC_CONFIG:
            base_config.update(self.MODEL_SPECIFIC_CONFIG[model_name])
            logger.debug(f"🎛️ Applied model-specific config for {model_name}: {self.MODEL_SPECIFIC_CONFIG[model_name]}")
        
        return base_config
    
    def get_ollama_connection_config(self) -> Dict[str, Any]:
        """Get Ollama service connection configuration."""
        return {
            "host": self.OLLAMA_HOST,
            "port": self.OLLAMA_PORT,
            "base_url": f"http://{self.OLLAMA_HOST}:{self.OLLAMA_PORT}",
            "timeout": self.OLLAMA_TIMEOUT,
            "retries": self.OLLAMA_RETRIES,
            "retry_delay": self.OLLAMA_RETRY_DELAY
        }
    
    def get_service_config(self) -> Dict[str, Any]:
        """Get backend service configuration."""
        return {
            "host": self.BACKEND_HOST,
            "port": self.BACKEND_PORT,
            "api_prefix": self.API_PREFIX,
            "frontend_url": self.FRONTEND_URL,
            "cors_origins": self.CORS_ORIGINS,
            "allowed_hosts": self.ALLOWED_HOSTS,
            "max_concurrent_requests": self.MAX_CONCURRENT_REQUESTS,
            "request_timeout": self.REQUEST_TIMEOUT
        }
    
    def get_feature_flags(self) -> Dict[str, bool]:
        """Get all feature flags."""
        return {
            "enable_llm": self.ENABLE_LLM,
            "enable_model_migration": self.ENABLE_MODEL_MIGRATION,
            "enable_auto_fallback": self.ENABLE_AUTO_FALLBACK,
            "enable_model_caching": self.ENABLE_MODEL_CACHING,
            "enable_performance_monitoring": self.ENABLE_PERFORMANCE_MONITORING,
            "log_model_selection": self.LOG_MODEL_SELECTION,
            "log_llm_requests": self.LOG_LLM_REQUESTS,
            "log_performance_metrics": self.LOG_PERFORMANCE_METRICS,
            "debug_mode": self.DEBUG_MODE,
            "development_mode": self.DEVELOPMENT_MODE,
            "skip_model_validation": self.SKIP_MODEL_VALIDATION,
            "force_model_refresh": self.FORCE_MODEL_REFRESH,
            "metrics_enabled": self.METRICS_ENABLED
        }
    
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.ENVIRONMENT == "production"
    
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.ENVIRONMENT == "development" or self.DEVELOPMENT_MODE
    
    def get_environment_summary(self) -> Dict[str, Any]:
        """Get a summary of the current environment configuration."""
        return {
            "environment": self.ENVIRONMENT,
            "deployment_type": self.DEPLOYMENT_TYPE,
            "debug_mode": self.DEBUG_MODE,
            "development_mode": self.DEVELOPMENT_MODE,
            "primary_model": self.OLLAMA_MODEL,
            "fallback_model": self.OLLAMA_FALLBACK_MODEL,
            "service_url": f"http://{self.BACKEND_HOST}:{self.BACKEND_PORT}",
            "ollama_url": f"http://{self.OLLAMA_HOST}:{self.OLLAMA_PORT}",
            "features_enabled": sum(1 for flag in self.get_feature_flags().values() if flag),
            "model_overrides": len(self.MODEL_SPECIFIC_CONFIG),
            "log_level": self.LOG_LEVEL
        }
    
    def get_model_override_examples(self) -> Dict[str, str]:
        """Get examples of model-specific environment variable overrides."""
        return {
            "MODEL_GPT_OSS_120B_TIMEOUT": "300",
            "MODEL_GPT_OSS_120B_TEMPERATURE": "0.2",
            "MODEL_GPT_OSS_120B_MAX_TOKENS": "4000",
            "MODEL_LLAMA3_1_LATEST_TIMEOUT": "120",
            "MODEL_LLAMA3_1_LATEST_TEMPERATURE": "0.4",
            "MODEL_CODELLAMA_LATEST_TEMPERATURE": "0.1"
        }


# Global configuration instance
env_config = EnvironmentConfig()


# Convenience functions
def get_default_model() -> str:
    """Get the default model from environment."""
    return env_config.OLLAMA_MODEL


def get_fallback_model() -> str:
    """Get the fallback model from environment."""
    return env_config.OLLAMA_FALLBACK_MODEL


def is_llm_enabled() -> bool:
    """Check if LLM features are enabled."""
    return env_config.ENABLE_LLM


def is_model_migration_enabled() -> bool:
    """Check if model migration is enabled."""
    return env_config.ENABLE_MODEL_MIGRATION


def get_ollama_url() -> str:
    """Get the Ollama service URL."""
    return f"http://{env_config.OLLAMA_HOST}:{env_config.OLLAMA_PORT}"


def should_log_model_selection() -> bool:
    """Check if model selection should be logged."""
    return env_config.LOG_MODEL_SELECTION


def get_model_timeout() -> int:
    """Get the default model timeout."""
    return env_config.OLLAMA_TIMEOUT


def get_model_temperature() -> float:
    """Get the default model temperature."""
    return env_config.OLLAMA_TEMPERATURE


# Export main configuration
__all__ = [
    "EnvironmentConfig", "env_config",
    "get_default_model", "get_fallback_model", "is_llm_enabled",
    "is_model_migration_enabled", "get_ollama_url", "should_log_model_selection",
    "get_model_timeout", "get_model_temperature"
]