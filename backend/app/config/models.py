#!/usr/bin/env python3
"""
Model Configuration and Hierarchy for PCB Agent v2.

Defines the model hierarchy, capabilities, and configuration parameters
for the transition from llama4:scout to gpt-oss:120b.
"""

import os
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum
from dataclasses import dataclass


class ModelTier(str, Enum):
    """Model performance tiers"""
    PRIMARY = "primary"      # High-performance, resource-intensive models
    SECONDARY = "secondary"  # Good performance, moderate resources  
    FALLBACK = "fallback"    # Basic performance, low resources


class ModelCapability(str, Enum):
    """Model capability flags for different types of operations"""
    LARGE_CONTEXT = "large_context"           # Supports >8K context windows
    FUNCTION_CALLING = "function_calling"     # Supports structured function calls
    CODE_GENERATION = "code_generation"       # Good at generating code/structured data
    TECHNICAL_ANALYSIS = "technical_analysis" # Strong technical knowledge
    FAST_INFERENCE = "fast_inference"         # Quick response times
    HIGH_ACCURACY = "high_accuracy"           # High quality, accurate responses
    MULTILINGUAL = "multilingual"             # Multiple language support
    COMPLEX_REASONING = "complex_reasoning"   # Advanced reasoning capabilities


@dataclass
class ModelConfig:
    """Configuration for a specific model"""
    name: str
    tier: ModelTier
    capabilities: List[ModelCapability]
    max_context: int = 4096
    recommended_temp: float = 0.3
    temp_range: Tuple[float, float] = (0.0, 2.0)
    max_tokens: int = 2000
    timeout: int = 120  # seconds
    memory_requirement: str = "Unknown"
    description: str = ""
    use_cases: List[str] = None
    
    def __post_init__(self):
        if self.use_cases is None:
            self.use_cases = []


# Model hierarchy definition - ordered by preference
MODEL_HIERARCHY = [
    "gpt-oss:120b",      # Primary high-performance model
    "llama4:scout",      # Legacy primary model (for compatibility)
    "llama3.1:latest",   # Good general purpose fallback
    "llama3:latest",     # Standard general purpose
    "codellama:latest",  # Code-focused model
    "llama3.1:8b",       # Smaller but capable
    "codellama:7b",      # Code-focused fallback
    "llama3.2:1b",       # Lightweight fallback
    "llama2:latest",     # Stable legacy option
]

# Detailed model configurations
MODEL_CONFIGS = {
    "gpt-oss:120b": ModelConfig(
        name="gpt-oss:120b",
        tier=ModelTier.PRIMARY,
        capabilities=[
            ModelCapability.LARGE_CONTEXT,
            ModelCapability.TECHNICAL_ANALYSIS,
            ModelCapability.CODE_GENERATION,
            ModelCapability.HIGH_ACCURACY,
            ModelCapability.COMPLEX_REASONING,
            ModelCapability.FUNCTION_CALLING
        ],
        max_context=32768,
        recommended_temp=0.3,
        max_tokens=4000,
        timeout=300,
        memory_requirement="~64GB RAM recommended",
        description="Primary 120B parameter model optimized for technical analysis and PCB operations",
        use_cases=[
            "BOM analysis and component detection",
            "Advanced circuit pattern recognition", 
            "Complex schematic generation",
            "Technical documentation",
            "Multi-step reasoning tasks"
        ]
    ),
    
    "llama4:scout": ModelConfig(
        name="llama4:scout",
        tier=ModelTier.SECONDARY,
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
        description="Legacy primary model with good technical capabilities",
        use_cases=[
            "General PCB analysis",
            "Component recommendations",
            "Standard schematic generation"
        ]
    ),
    
    "llama3.1:latest": ModelConfig(
        name="llama3.1:latest",
        tier=ModelTier.SECONDARY,
        capabilities=[
            ModelCapability.TECHNICAL_ANALYSIS,
            ModelCapability.FAST_INFERENCE,
            ModelCapability.LARGE_CONTEXT
        ],
        max_context=8192,
        recommended_temp=0.4,
        max_tokens=3000,
        timeout=180,
        memory_requirement="~8GB RAM",
        description="Reliable general purpose model with good technical knowledge",
        use_cases=[
            "General queries",
            "Component analysis",
            "Documentation generation"
        ]
    ),
    
    "llama3:latest": ModelConfig(
        name="llama3:latest",
        tier=ModelTier.SECONDARY,
        capabilities=[
            ModelCapability.TECHNICAL_ANALYSIS,
            ModelCapability.FAST_INFERENCE
        ],
        max_context=4096,
        recommended_temp=0.4,
        max_tokens=2500,
        timeout=120,
        memory_requirement="~8GB RAM",
        description="Standard general purpose model",
        use_cases=[
            "Basic component analysis",
            "Simple queries",
            "General assistance"
        ]
    ),
    
    "codellama:latest": ModelConfig(
        name="codellama:latest",
        tier=ModelTier.SECONDARY,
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
        description="Code-focused model good for structured output",
        use_cases=[
            "S-expression generation",
            "Technical documentation",
            "Code review and analysis"
        ]
    ),
    
    "llama3.1:8b": ModelConfig(
        name="llama3.1:8b",
        tier=ModelTier.FALLBACK,
        capabilities=[
            ModelCapability.FAST_INFERENCE,
            ModelCapability.TECHNICAL_ANALYSIS
        ],
        max_context=8192,
        recommended_temp=0.5,
        max_tokens=1500,
        timeout=60,
        memory_requirement="~4GB RAM",
        description="Smaller but capable model for basic operations",
        use_cases=[
            "Quick queries",
            "Basic component lookup",
            "Simple analysis"
        ]
    ),
    
    "codellama:7b": ModelConfig(
        name="codellama:7b",
        tier=ModelTier.FALLBACK,
        capabilities=[
            ModelCapability.CODE_GENERATION,
            ModelCapability.FAST_INFERENCE
        ],
        max_context=4096,
        recommended_temp=0.3,
        max_tokens=1000,
        timeout=60,
        memory_requirement="~4GB RAM",
        description="Small code-focused model for basic tasks",
        use_cases=[
            "Simple code generation",
            "Basic technical queries",
            "Quick documentation"
        ]
    ),
    
    "llama3.2:1b": ModelConfig(
        name="llama3.2:1b",
        tier=ModelTier.FALLBACK,
        capabilities=[
            ModelCapability.FAST_INFERENCE
        ],
        max_context=2048,
        recommended_temp=0.5,
        max_tokens=1500,
        timeout=60,
        memory_requirement="~1GB RAM",
        description="Lightweight model for basic operations",
        use_cases=[
            "Very quick queries",
            "Basic responses",
            "Minimal resource usage"
        ]
    ),
    
    "llama2:latest": ModelConfig(
        name="llama2:latest",
        tier=ModelTier.FALLBACK,
        capabilities=[
            ModelCapability.TECHNICAL_ANALYSIS,
            ModelCapability.FAST_INFERENCE
        ],
        max_context=4096,
        recommended_temp=0.4,
        max_tokens=2000,
        timeout=120,
        memory_requirement="~8GB RAM",
        description="Stable legacy model for compatibility",
        use_cases=[
            "Compatibility fallback",
            "Stable operations",
            "Legacy support"
        ]
    )
}

# Operation-specific model preferences
OPERATION_MODEL_PREFERENCES = {
    "bom_analysis": ["gpt-oss:120b", "llama4:scout", "llama3.1:latest", "codellama:latest"],
    "component_detection": ["gpt-oss:120b", "llama4:scout", "llama3.1:latest", "llama3:latest"],
    "schematic_generation": ["gpt-oss:120b", "codellama:latest", "llama4:scout", "codellama:7b"],
    "circuit_optimization": ["gpt-oss:120b", "llama4:scout", "llama3.1:latest", "llama3:latest"],
    "documentation": ["codellama:latest", "gpt-oss:120b", "llama4:scout", "codellama:7b"],
    "quick_query": ["llama3.1:8b", "llama3.2:1b", "llama3:latest", "gpt-oss:120b"],
    "complex_reasoning": ["gpt-oss:120b", "llama4:scout", "llama3.1:latest"]
}

# Environment variable configuration
DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "gpt-oss:120b")
FALLBACK_MODEL = os.getenv("OLLAMA_FALLBACK_MODEL", "llama3.1:latest")
MODEL_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "180"))
MODEL_TEMPERATURE = float(os.getenv("OLLAMA_TEMPERATURE", "0.3"))
MAX_TOKENS = int(os.getenv("OLLAMA_MAX_TOKENS", "3000"))

# Compatibility mappings for migration
LEGACY_MODEL_MAPPINGS = {
    "llama4:scout": "gpt-oss:120b",  # Upgrade path
    "llama3.2:1b": "llama3.1:8b",   # Better alternative
    "codellama:13b": "codellama:latest",  # Standardize version
    "llama2:13b": "llama3:latest",   # Upgrade legacy
    "llama2:7b": "llama3.1:8b"      # Upgrade legacy
}

# Model feature flags
FEATURE_FLAGS = {
    "enable_model_migration": True,
    "prefer_gpt_oss_120b": True,
    "allow_legacy_models": True,
    "auto_model_switching": True,
    "log_model_selection": True,
    "cache_model_availability": True,
    "validate_model_capabilities": True
}

# Performance thresholds for different tiers
PERFORMANCE_THRESHOLDS = {
    ModelTier.PRIMARY: {
        "max_response_time": 300,  # seconds
        "min_accuracy": 0.9,
        "min_context": 8192
    },
    ModelTier.SECONDARY: {
        "max_response_time": 180,
        "min_accuracy": 0.8,
        "min_context": 4096
    },
    ModelTier.FALLBACK: {
        "max_response_time": 60,
        "min_accuracy": 0.7,
        "min_context": 2048
    }
}


def get_model_config(model_name: str) -> Optional[ModelConfig]:
    """
    Get configuration for a specific model.
    
    Args:
        model_name: Name of the model
        
    Returns:
        ModelConfig object or None if model not found
    """
    return MODEL_CONFIGS.get(model_name)


def get_models_by_tier(tier: ModelTier) -> List[str]:
    """
    Get all models in a specific tier.
    
    Args:
        tier: Model tier to filter by
        
    Returns:
        List of model names in the specified tier
    """
    return [
        name for name, config in MODEL_CONFIGS.items()
        if config.tier == tier
    ]


def get_models_with_capability(capability: ModelCapability) -> List[str]:
    """
    Get all models that have a specific capability.
    
    Args:
        capability: Capability to filter by
        
    Returns:
        List of model names with the specified capability
    """
    return [
        name for name, config in MODEL_CONFIGS.items()
        if capability in config.capabilities
    ]


def get_preferred_models_for_operation(operation: str) -> List[str]:
    """
    Get preferred models for a specific operation.
    
    Args:
        operation: Operation type (e.g., "bom_analysis")
        
    Returns:
        List of model names ordered by preference for the operation
    """
    return OPERATION_MODEL_PREFERENCES.get(operation, MODEL_HIERARCHY)


def get_migration_mapping(legacy_model: str) -> str:
    """
    Get the recommended upgrade for a legacy model.
    
    Args:
        legacy_model: Name of legacy model
        
    Returns:
        Name of recommended upgrade model
    """
    return LEGACY_MODEL_MAPPINGS.get(legacy_model, legacy_model)


def validate_model_for_operation(model_name: str, operation: str, 
                                required_capabilities: List[str] = None) -> Dict[str, Any]:
    """
    Validate if a model is suitable for a specific operation.
    
    Args:
        model_name: Name of the model to validate
        operation: Operation type
        required_capabilities: Optional list of required capabilities
        
    Returns:
        Dictionary with validation results
    """
    config = get_model_config(model_name)
    if not config:
        return {
            "valid": False,
            "reason": f"Unknown model: {model_name}",
            "recommendations": []
        }
    
    # Check if model is in preferred list for operation
    preferred = get_preferred_models_for_operation(operation)
    is_preferred = model_name in preferred
    preference_rank = preferred.index(model_name) + 1 if is_preferred else None
    
    # Check capabilities
    missing_capabilities = []
    if required_capabilities:
        model_caps = [cap.value for cap in config.capabilities]
        missing_capabilities = [cap for cap in required_capabilities if cap not in model_caps]
    
    # Generate recommendations
    recommendations = []
    if not is_preferred:
        best_alternative = preferred[0] if preferred else None
        if best_alternative:
            recommendations.append(f"Consider using {best_alternative} for better {operation} performance")
    
    if missing_capabilities:
        capable_models = []
        for cap in required_capabilities:
            cap_enum = None
            for c in ModelCapability:
                if c.value == cap:
                    cap_enum = c
                    break
            if cap_enum:
                capable_models.extend(get_models_with_capability(cap_enum))
        
        if capable_models:
            best_capable = next((m for m in preferred if m in capable_models), capable_models[0])
            recommendations.append(f"For {', '.join(missing_capabilities)} capability, consider {best_capable}")
    
    return {
        "valid": len(missing_capabilities) == 0,
        "is_preferred": is_preferred,
        "preference_rank": preference_rank,
        "total_preferred": len(preferred),
        "missing_capabilities": missing_capabilities,
        "model_tier": config.tier.value,
        "recommendations": recommendations,
        "performance_estimate": {
            "tier": config.tier.value,
            "expected_quality": "high" if config.tier == ModelTier.PRIMARY else "medium" if config.tier == ModelTier.SECONDARY else "basic",
            "expected_speed": "slow" if config.tier == ModelTier.PRIMARY else "medium" if config.tier == ModelTier.SECONDARY else "fast"
        }
    }


def get_environment_config() -> Dict[str, Any]:
    """
    Get model configuration from environment variables.
    
    Returns:
        Dictionary with environment-based configuration
    """
    return {
        "default_model": DEFAULT_MODEL,
        "fallback_model": FALLBACK_MODEL,
        "timeout": MODEL_TIMEOUT,
        "temperature": MODEL_TEMPERATURE,
        "max_tokens": MAX_TOKENS,
        "environment_override": DEFAULT_MODEL != "gpt-oss:120b",
        "available_overrides": {
            "OLLAMA_MODEL": "Override default model",
            "OLLAMA_FALLBACK_MODEL": "Override fallback model",
            "OLLAMA_TIMEOUT": "Override timeout (seconds)",
            "OLLAMA_TEMPERATURE": "Override temperature (0.0-2.0)",
            "OLLAMA_MAX_TOKENS": "Override max tokens"
        }
    }


def get_system_requirements() -> Dict[str, Any]:
    """
    Get system requirements for different model tiers.
    
    Returns:
        Dictionary with system requirements by tier
    """
    return {
        "primary_tier": {
            "models": get_models_by_tier(ModelTier.PRIMARY),
            "memory_recommendation": "64GB+ RAM",
            "performance": "High-end workstation or server",
            "use_case": "Production environments with demanding workloads"
        },
        "secondary_tier": {
            "models": get_models_by_tier(ModelTier.SECONDARY),
            "memory_recommendation": "8-16GB RAM",
            "performance": "Mid-range workstation",
            "use_case": "Development and moderate production use"
        },
        "fallback_tier": {
            "models": get_models_by_tier(ModelTier.FALLBACK),
            "memory_recommendation": "1-4GB RAM",
            "performance": "Any modern system",
            "use_case": "Testing, development, resource-constrained environments"
        }
    }


# Export all configurations
__all__ = [
    "ModelTier", "ModelCapability", "ModelConfig",
    "MODEL_HIERARCHY", "MODEL_CONFIGS", "OPERATION_MODEL_PREFERENCES",
    "DEFAULT_MODEL", "FALLBACK_MODEL", "LEGACY_MODEL_MAPPINGS", "FEATURE_FLAGS",
    "get_model_config", "get_models_by_tier", "get_models_with_capability",
    "get_preferred_models_for_operation", "get_migration_mapping",
    "validate_model_for_operation", "get_environment_config", "get_system_requirements"
]