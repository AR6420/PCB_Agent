#!/usr/bin/env python3
"""
Model Migration Service for PCB Agent v2.

Handles the transition from llama4:scout to gpt-oss:120b with intelligent
fallback logic and compatibility layers for different operations.
"""

import logging
import os
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
from dataclasses import dataclass
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class OperationType(str, Enum):
    """Types of operations that require different model capabilities"""
    BOM_ANALYSIS = "bom_analysis"
    COMPONENT_DETECTION = "component_detection"
    SCHEMATIC_GENERATION = "schematic_generation"
    CIRCUIT_OPTIMIZATION = "circuit_optimization"
    DOCUMENTATION = "documentation"
    QUICK_QUERY = "quick_query"
    COMPLEX_REASONING = "complex_reasoning"


class ModelCapability(str, Enum):
    """Model capability flags"""
    LARGE_CONTEXT = "large_context"
    FUNCTION_CALLING = "function_calling"
    CODE_GENERATION = "code_generation"
    TECHNICAL_ANALYSIS = "technical_analysis"
    FAST_INFERENCE = "fast_inference"
    HIGH_ACCURACY = "high_accuracy"
    MULTILINGUAL = "multilingual"
    COMPLEX_REASONING = "complex_reasoning"


@dataclass
class ModelInfo:
    """Information about a specific model"""
    name: str
    available: bool = False
    capabilities: List[ModelCapability] = None
    max_context: int = 4096
    temperature_range: Tuple[float, float] = (0.0, 2.0)
    recommended_temp: float = 0.3
    max_tokens: int = 4000
    timeout: int = 180  # seconds
    memory_requirement: str = "Unknown"
    performance_tier: str = "unknown"  # primary, secondary, fallback
    last_checked: Optional[datetime] = None
    
    def __post_init__(self):
        if self.capabilities is None:
            self.capabilities = []


class ModelMigrationManager:
    """
    Manages model migration and compatibility for PCB Agent v2.
    
    Handles the transition from legacy models (llama4:scout) to new models (gpt-oss:120b)
    with intelligent fallback logic and operation-specific model selection.
    """
    
    def __init__(self, ollama_service=None):
        """Initialize the migration manager with optional ollama service."""
        self.ollama_service = ollama_service
        self._model_cache = {}
        self._cache_expiry = timedelta(minutes=10)
        
        # Define model hierarchy and capabilities
        self._init_model_definitions()
        
        # Environment variable override
        self.override_model = os.getenv('OLLAMA_MODEL', None)
        if self.override_model:
            logger.info(f"🔧 Model override from environment: {self.override_model}")
    
    def _init_model_definitions(self):
        """Initialize model definitions with capabilities and configurations."""
        self.model_definitions = {
            "gpt-oss:120b": ModelInfo(
                name="gpt-oss:120b",
                capabilities=[
                    ModelCapability.LARGE_CONTEXT,
                    ModelCapability.TECHNICAL_ANALYSIS,
                    ModelCapability.CODE_GENERATION,
                    ModelCapability.HIGH_ACCURACY,
                    ModelCapability.COMPLEX_REASONING
                ],
                max_context=32768,
                recommended_temp=0.3,
                max_tokens=4000,
                timeout=300,
                memory_requirement="~64GB RAM",
                performance_tier="primary"
            ),
            "llama4:scout": ModelInfo(
                name="llama4:scout",
                capabilities=[
                    ModelCapability.TECHNICAL_ANALYSIS,
                    ModelCapability.CODE_GENERATION,
                    ModelCapability.HIGH_ACCURACY
                ],
                max_context=8192,
                recommended_temp=0.3,
                max_tokens=3000,
                timeout=240,
                memory_requirement="~16GB RAM",
                performance_tier="secondary"
            ),
            "llama3.1:latest": ModelInfo(
                name="llama3.1:latest",
                capabilities=[
                    ModelCapability.TECHNICAL_ANALYSIS,
                    ModelCapability.FAST_INFERENCE
                ],
                max_context=8192,
                recommended_temp=0.4,
                max_tokens=3000,
                timeout=180,
                memory_requirement="~8GB RAM",
                performance_tier="secondary"
            ),
            "llama3:latest": ModelInfo(
                name="llama3:latest",
                capabilities=[
                    ModelCapability.TECHNICAL_ANALYSIS,
                    ModelCapability.FAST_INFERENCE
                ],
                max_context=4096,
                recommended_temp=0.4,
                max_tokens=2500,
                timeout=120,
                memory_requirement="~8GB RAM",
                performance_tier="secondary"
            ),
            "codellama:latest": ModelInfo(
                name="codellama:latest",
                capabilities=[
                    ModelCapability.CODE_GENERATION,
                    ModelCapability.TECHNICAL_ANALYSIS,
                    ModelCapability.FAST_INFERENCE
                ],
                max_context=4096,
                recommended_temp=0.2,
                max_tokens=2000,
                timeout=120,
                memory_requirement="~8GB RAM",
                performance_tier="secondary"
            ),
            "codellama:7b": ModelInfo(
                name="codellama:7b",
                capabilities=[
                    ModelCapability.CODE_GENERATION,
                    ModelCapability.FAST_INFERENCE
                ],
                max_context=4096,
                recommended_temp=0.3,
                max_tokens=1000,
                timeout=60,
                memory_requirement="~4GB RAM",
                performance_tier="fallback"
            ),
            "llama3.2:1b": ModelInfo(
                name="llama3.2:1b",
                capabilities=[
                    ModelCapability.FAST_INFERENCE
                ],
                max_context=2048,
                recommended_temp=0.5,
                max_tokens=1500,
                timeout=60,
                memory_requirement="~1GB RAM",
                performance_tier="fallback"
            ),
            "llama3.1:8b": ModelInfo(
                name="llama3.1:8b",
                capabilities=[
                    ModelCapability.TECHNICAL_ANALYSIS,
                    ModelCapability.FAST_INFERENCE
                ],
                max_context=8192,
                recommended_temp=0.5,
                max_tokens=1500,
                timeout=60,
                memory_requirement="~4GB RAM",
                performance_tier="fallback"
            )
        }
        
        # Operation-specific model preferences
        self.operation_preferences = {
            OperationType.BOM_ANALYSIS: [
                "gpt-oss:120b", "llama4:scout", "llama3.1:latest", "codellama:latest"
            ],
            OperationType.COMPONENT_DETECTION: [
                "gpt-oss:120b", "llama4:scout", "llama3.1:latest", "llama3:latest"
            ],
            OperationType.SCHEMATIC_GENERATION: [
                "gpt-oss:120b", "codellama:latest", "llama4:scout", "codellama:7b"
            ],
            OperationType.CIRCUIT_OPTIMIZATION: [
                "gpt-oss:120b", "llama4:scout", "llama3.1:latest", "llama3:latest"
            ],
            OperationType.DOCUMENTATION: [
                "codellama:latest", "gpt-oss:120b", "llama4:scout", "codellama:7b"
            ],
            OperationType.QUICK_QUERY: [
                "llama3.1:8b", "llama3.2:1b", "llama3:latest", "gpt-oss:120b"
            ],
            OperationType.COMPLEX_REASONING: [
                "gpt-oss:120b", "llama4:scout", "llama3.1:latest"
            ]
        }
    
    def check_model_availability(self, model_name: str, force_refresh: bool = False) -> bool:
        """
        Check if a specific model is available in Ollama.
        
        Args:
            model_name: Name of the model to check
            force_refresh: Force refresh of cached availability
            
        Returns:
            True if model is available, False otherwise
        """
        # Check cache first
        if not force_refresh and model_name in self._model_cache:
            cached_info = self._model_cache[model_name]
            if cached_info.last_checked and datetime.now() - cached_info.last_checked < self._cache_expiry:
                return cached_info.available
        
        # Check actual availability
        available = False
        if self.ollama_service:
            try:
                available = self.ollama_service.is_model_available(model_name)
                logger.debug(f"🔍 Model availability check: {model_name} = {available}")
            except Exception as e:
                logger.warning(f"Failed to check model availability for {model_name}: {e}")
                available = False
        
        # Update cache
        if model_name in self.model_definitions:
            model_info = self.model_definitions[model_name]
            model_info.available = available
            model_info.last_checked = datetime.now()
            self._model_cache[model_name] = model_info
        
        return available
    
    def get_available_models(self, force_refresh: bool = False) -> List[str]:
        """
        Get list of all available models.
        
        Args:
            force_refresh: Force refresh of availability cache
            
        Returns:
            List of available model names
        """
        available_models = []
        
        for model_name in self.model_definitions.keys():
            if self.check_model_availability(model_name, force_refresh):
                available_models.append(model_name)
        
        logger.info(f"📋 Available models: {available_models}")
        return available_models
    
    def get_best_model_for_operation(self, operation: OperationType, 
                                   required_capabilities: List[ModelCapability] = None) -> Optional[str]:
        """
        Get the best available model for a specific operation.
        
        Args:
            operation: Type of operation to perform
            required_capabilities: Optional list of required capabilities
            
        Returns:
            Best available model name or None if no suitable model found
        """
        # Check for environment override first
        if self.override_model:
            if self.check_model_availability(self.override_model):
                logger.info(f"🔧 Using environment override model: {self.override_model}")
                return self.override_model
            else:
                logger.warning(f"⚠️ Environment override model {self.override_model} not available, falling back")
        
        # Get preferred models for this operation
        preferred_models = self.operation_preferences.get(operation, [])
        
        # Check each preferred model in order
        for model_name in preferred_models:
            if self.check_model_availability(model_name):
                # Check capabilities if specified
                if required_capabilities:
                    model_info = self.model_definitions.get(model_name)
                    if model_info and all(cap in model_info.capabilities for cap in required_capabilities):
                        logger.info(f"✅ Selected model for {operation.value}: {model_name} (with required capabilities)")
                        return model_name
                else:
                    logger.info(f"✅ Selected model for {operation.value}: {model_name}")
                    return model_name
        
        # Fallback: try any available model
        available_models = self.get_available_models()
        if available_models:
            fallback_model = available_models[0]
            logger.warning(f"⚠️ Using fallback model for {operation.value}: {fallback_model}")
            return fallback_model
        
        logger.error(f"❌ No models available for {operation.value}")
        return None
    
    def get_model_config(self, model_name: str, operation: OperationType = None) -> Dict[str, Any]:
        """
        Get configuration parameters for a specific model.
        
        Args:
            model_name: Name of the model
            operation: Optional operation type for context-specific config
            
        Returns:
            Dictionary with model configuration parameters
        """
        model_info = self.model_definitions.get(model_name)
        if not model_info:
            logger.warning(f"Unknown model: {model_name}, using default config")
            return {
                "temperature": 0.3,
                "max_tokens": 2000,
                "timeout": 120
            }
        
        base_config = {
            "temperature": model_info.recommended_temp,
            "max_tokens": model_info.max_tokens,
            "timeout": model_info.timeout,
            "max_context": model_info.max_context,
            "capabilities": [cap.value for cap in model_info.capabilities],
            "memory_requirement": model_info.memory_requirement,
            "performance_tier": model_info.performance_tier
        }
        
        # Operation-specific adjustments
        if operation:
            operation_adjustments = self._get_operation_adjustments(operation, model_name)
            base_config.update(operation_adjustments)
        
        return base_config
    
    def _get_operation_adjustments(self, operation: OperationType, model_name: str) -> Dict[str, Any]:
        """Get operation-specific configuration adjustments."""
        adjustments = {}
        
        # Adjust parameters based on operation type
        if operation == OperationType.SCHEMATIC_GENERATION:
            adjustments["temperature"] = 0.1  # More deterministic for code generation
            adjustments["max_tokens"] = 4000  # Longer output for schematics
            adjustments["timeout"] = 300  # Longer timeout for complex generation
            
        elif operation == OperationType.QUICK_QUERY:
            adjustments["temperature"] = 0.5  # Allow more creativity for quick responses
            adjustments["max_tokens"] = 1000  # Shorter responses
            adjustments["timeout"] = 60  # Faster timeout
            
        elif operation == OperationType.BOM_ANALYSIS:
            adjustments["temperature"] = 0.3  # Balanced for analysis
            adjustments["max_tokens"] = 3000  # Medium length analysis
            adjustments["timeout"] = 180  # Standard timeout
            
        elif operation == OperationType.DOCUMENTATION:
            adjustments["temperature"] = 0.4  # Slightly more creative for documentation
            adjustments["max_tokens"] = 2500  # Medium length documentation
            
        return adjustments
    
    def get_migration_status(self) -> Dict[str, Any]:
        """
        Get comprehensive migration status information.
        
        Returns:
            Dictionary with migration status and recommendations
        """
        available_models = self.get_available_models(force_refresh=True)
        
        # Check primary model availability
        primary_available = "gpt-oss:120b" in available_models
        legacy_available = "llama4:scout" in available_models
        
        # Get model tier distribution
        tier_counts = {"primary": 0, "secondary": 0, "fallback": 0}
        for model_name in available_models:
            model_info = self.model_definitions.get(model_name)
            if model_info:
                tier_counts[model_info.performance_tier] += 1
        
        # Generate recommendations
        recommendations = []
        if not primary_available:
            recommendations.append("Install gpt-oss:120b for optimal performance: ollama pull gpt-oss:120b")
        if not available_models:
            recommendations.append("No models available - install Ollama and pull at least one model")
        if tier_counts["primary"] == 0 and tier_counts["secondary"] == 0:
            recommendations.append("Only fallback models available - consider installing higher-tier models")
        
        return {
            "migration_complete": primary_available,
            "primary_model_available": primary_available,
            "legacy_model_available": legacy_available,
            "total_models_available": len(available_models),
            "available_models": available_models,
            "tier_distribution": tier_counts,
            "environment_override": self.override_model,
            "recommendations": recommendations,
            "model_details": {
                name: {
                    "available": self.check_model_availability(name),
                    "tier": info.performance_tier,
                    "memory": info.memory_requirement,
                    "capabilities": [cap.value for cap in info.capabilities]
                } for name, info in self.model_definitions.items()
            },
            "last_updated": datetime.now().isoformat()
        }
    
    def suggest_model_for_system(self, system_resources: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Suggest the best model based on system resources and requirements.
        
        Args:
            system_resources: Optional dict with memory, cpu, etc. information
            
        Returns:
            Dictionary with model suggestion and reasoning
        """
        available_models = self.get_available_models()
        
        if not available_models:
            return {
                "suggested_model": None,
                "reason": "No models available",
                "action": "Install Ollama and pull a model"
            }
        
        # If gpt-oss:120b is available and system has enough resources
        if "gpt-oss:120b" in available_models:
            if system_resources and system_resources.get("memory_gb", 0) >= 32:
                return {
                    "suggested_model": "gpt-oss:120b",
                    "reason": "Primary model available with sufficient system resources",
                    "performance_tier": "optimal"
                }
            else:
                return {
                    "suggested_model": "gpt-oss:120b",
                    "reason": "Primary model available (may require significant memory)",
                    "performance_tier": "optimal",
                    "warning": "Model requires ~64GB RAM for optimal performance"
                }
        
        # Fallback suggestions
        tier_preferences = ["secondary", "fallback"]
        for tier in tier_preferences:
            for model_name in available_models:
                model_info = self.model_definitions.get(model_name)
                if model_info and model_info.performance_tier == tier:
                    return {
                        "suggested_model": model_name,
                        "reason": f"Best available {tier} model",
                        "performance_tier": tier
                    }
        
        # Last resort - any available model
        return {
            "suggested_model": available_models[0],
            "reason": "Only available model",
            "performance_tier": "unknown"
        }


# Global instance for use across the application
def create_migration_manager(ollama_service=None) -> ModelMigrationManager:
    """Create and return a model migration manager instance."""
    return ModelMigrationManager(ollama_service)


# Convenience functions for quick access
def check_gpt_oss_120b_available(ollama_service=None) -> bool:
    """Quick check if gpt-oss:120b is available."""
    manager = ModelMigrationManager(ollama_service)
    return manager.check_model_availability("gpt-oss:120b")


def get_best_model_for_bom_analysis(ollama_service=None) -> Optional[str]:
    """Quick function to get best model for BOM analysis."""
    manager = ModelMigrationManager(ollama_service)
    return manager.get_best_model_for_operation(OperationType.BOM_ANALYSIS)


def get_fallback_model_chain(ollama_service=None) -> List[str]:
    """Get the fallback chain of available models."""
    manager = ModelMigrationManager(ollama_service)
    available = manager.get_available_models()
    
    # Return in preference order
    preference_order = [
        "gpt-oss:120b", "llama4:scout", "llama3.1:latest", "llama3:latest", 
        "codellama:latest", "llama3.1:8b", "codellama:7b", "llama3.2:1b"
    ]
    
    return [model for model in preference_order if model in available]