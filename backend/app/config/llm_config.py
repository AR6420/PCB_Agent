"""
LLM Configuration for PCB Agent v2
Centralized configuration for AI/LLM integration with model-specific parameters.
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum


class ModelTier(str, Enum):
    """Model tiers based on capability and performance"""
    PRIMARY = "primary"
    SECONDARY = "secondary"
    FALLBACK = "fallback"


@dataclass
class ModelConfig:
    """Configuration for individual LLM models"""
    name: str
    tier: ModelTier
    temperature: float
    max_tokens: int
    timeout: int  # seconds
    description: str
    capabilities: List[str]
    recommended_for: List[str]


# Primary model configuration (can be overridden by environment)
try:
    from .environment import get_default_model, get_fallback_model
    DEFAULT_MODEL = get_default_model()
    FALLBACK_MODEL = get_fallback_model()
except ImportError:
    DEFAULT_MODEL = "gpt-oss:120b"
    FALLBACK_MODEL = "llama3.1:latest"

# Model hierarchy with fallback options
MODEL_HIERARCHY = [
    ModelConfig(
        name="gpt-oss:120b",
        tier=ModelTier.PRIMARY,
        temperature=0.3,
        max_tokens=4000,
        timeout=300,  # 5 minutes for large model
        description="Primary model for PCB operations - 120B parameter GPT variant",
        capabilities=[
            "Advanced component analysis",
            "Intelligent schematic generation",
            "Circuit pattern recognition",
            "Technical documentation",
            "Complex reasoning"
        ],
        recommended_for=[
            "BOM analysis",
            "Component recommendations",
            "Circuit optimization",
            "Technical explanations"
        ]
    ),
    ModelConfig(
        name="llama3.1:latest",
        tier=ModelTier.SECONDARY,
        temperature=0.4,
        max_tokens=3000,
        timeout=180,
        description="General purpose model with good technical knowledge",
        capabilities=[
            "General PCB knowledge",
            "Component analysis",
            "Basic schematic generation",
            "Documentation"
        ],
        recommended_for=[
            "General queries",
            "Component lookup",
            "Basic analysis"
        ]
    ),
    ModelConfig(
        name="llama3:latest",
        tier=ModelTier.SECONDARY,
        temperature=0.4,
        max_tokens=2500,
        timeout=120,
        description="Reliable fallback with solid technical understanding",
        capabilities=[
            "Component identification",
            "Basic PCB concepts",
            "Simple explanations"
        ],
        recommended_for=[
            "Component identification",
            "Basic queries",
            "Simple analysis"
        ]
    ),
    ModelConfig(
        name="codellama:latest",
        tier=ModelTier.SECONDARY,
        temperature=0.2,
        max_tokens=2000,
        timeout=120,
        description="Code-focused model good for technical documentation",
        capabilities=[
            "Technical documentation",
            "Code generation",
            "S-expression validation"
        ],
        recommended_for=[
            "Documentation generation",
            "Code review",
            "Technical writing"
        ]
    ),
    ModelConfig(
        name="llama3.1:8b",
        tier=ModelTier.FALLBACK,
        temperature=0.5,
        max_tokens=1500,
        timeout=60,
        description="Lightweight model for basic operations",
        capabilities=[
            "Basic component recognition",
            "Simple queries",
            "Fast responses"
        ],
        recommended_for=[
            "Quick queries",
            "Basic component lookup",
            "Status checks"
        ]
    ),
    ModelConfig(
        name="codellama:7b",
        tier=ModelTier.FALLBACK,
        temperature=0.3,
        max_tokens=1000,
        timeout=60,
        description="Small code model for basic technical tasks",
        capabilities=[
            "Basic code generation",
            "Simple technical queries"
        ],
        recommended_for=[
            "Simple code tasks",
            "Basic documentation"
        ]
    )
]

# Service configuration
OLLAMA_CONFIG = {
    "host": "localhost",
    "port": 11434,
    "base_url": "http://localhost:11434",
    "timeout": 300,  # Default timeout in seconds
    "max_retries": 3,
    "retry_delay": 1.0,  # seconds between retries
}

# Performance thresholds
PERFORMANCE_THRESHOLDS = {
    "response_time_warning": 30.0,  # seconds
    "response_time_error": 120.0,   # seconds
    "model_load_timeout": 60.0,     # seconds
    "generation_timeout": 300.0,    # seconds
}

# Task-specific configurations
TASK_CONFIGS = {
    "bom_analysis": {
        "preferred_models": ["gpt-oss:120b", "llama3.1:latest"],
        "temperature": 0.3,
        "max_tokens": 3000,
        "timeout": 180,
    },
    "component_recommendation": {
        "preferred_models": ["gpt-oss:120b", "llama3.1:latest"],
        "temperature": 0.2,
        "max_tokens": 2000,
        "timeout": 120,
    },
    "schematic_generation": {
        "preferred_models": ["gpt-oss:120b", "codellama:latest"],
        "temperature": 0.1,
        "max_tokens": 4000,
        "timeout": 300,
    },
    "circuit_analysis": {
        "preferred_models": ["gpt-oss:120b", "llama3.1:latest"],
        "temperature": 0.3,
        "max_tokens": 3500,
        "timeout": 240,
    },
    "documentation": {
        "preferred_models": ["codellama:latest", "gpt-oss:120b"],
        "temperature": 0.4,
        "max_tokens": 2500,
        "timeout": 120,
    },
    "quick_query": {
        "preferred_models": ["llama3.1:8b", "gpt-oss:120b"],
        "temperature": 0.5,
        "max_tokens": 1000,
        "timeout": 60,
    }
}

# Model validation and health check settings
HEALTH_CHECK_CONFIG = {
    "test_prompt": "What is a resistor in electronics?",
    "expected_response_length": 50,  # minimum characters
    "test_timeout": 30,  # seconds
    "health_check_interval": 300,  # seconds (5 minutes)
}

# Feature flags
FEATURE_FLAGS = {
    "enable_model_fallback": True,
    "enable_caching": True,
    "enable_performance_monitoring": True,
    "enable_auto_model_selection": True,
    "enable_model_switching": True,
    "log_all_interactions": False,  # Set to True for debugging
    "validate_responses": True,
}

# Response validation
RESPONSE_VALIDATION = {
    "min_response_length": 10,
    "max_response_length": 50000,
    "forbidden_patterns": [
        "I cannot", "I don't know", "I'm not sure",
        "As an AI", "I'm sorry", "I cannot help"
    ],
    "required_confidence": 0.7,  # Minimum confidence score
}

# Prompt templates
PROMPT_TEMPLATES = {
    "component_analysis": """You are an expert PCB design engineer. Analyze the following component:
{component_data}

Provide:
1. Component type classification
2. Key specifications
3. Recommended alternatives
4. Design considerations
5. Potential issues

Focus on technical accuracy and practical recommendations.""",

    "bom_validation": """You are a PCB design expert reviewing a Bill of Materials. 
Analyze this BOM for completeness, compatibility, and potential issues:

{bom_data}

Check for:
- Missing components
- Incompatible parts  
- Supply chain risks
- Cost optimization opportunities
- Design rule violations

Provide specific recommendations.""",

    "circuit_optimization": """As a senior PCB engineer, optimize this circuit design:
{circuit_data}

Consider:
- Signal integrity
- Power distribution  
- EMI/EMC compliance
- Manufacturing constraints
- Cost optimization

Provide detailed optimization recommendations.""",

    "schematic_review": """Review this KiCad schematic as an expert PCB designer:
{schematic_data}

Evaluate:
- Circuit correctness
- Component selection
- Net connectivity
- Design rule compliance
- Potential improvements

Provide constructive feedback with specific suggestions."""
}


def get_model_config(model_name: str) -> Optional[ModelConfig]:
    """Get configuration for a specific model"""
    for config in MODEL_HIERARCHY:
        if config.name == model_name:
            return config
    return None


def get_preferred_models_for_task(task: str) -> List[str]:
    """Get preferred models for a specific task"""
    return TASK_CONFIGS.get(task, {}).get("preferred_models", [DEFAULT_MODEL])


def get_task_config(task: str) -> Dict[str, Any]:
    """Get configuration for a specific task"""
    return TASK_CONFIGS.get(task, TASK_CONFIGS["quick_query"])


def get_primary_models() -> List[str]:
    """Get list of primary tier models"""
    return [config.name for config in MODEL_HIERARCHY if config.tier == ModelTier.PRIMARY]


def get_fallback_models() -> List[str]:
    """Get list of fallback tier models"""
    return [config.name for config in MODEL_HIERARCHY if config.tier == ModelTier.FALLBACK]


def validate_model_response(response: str, task: str = "quick_query") -> Dict[str, Any]:
    """Validate model response against quality criteria"""
    validation_result = {
        "valid": True,
        "issues": [],
        "confidence": 1.0
    }
    
    # Length validation
    if len(response) < RESPONSE_VALIDATION["min_response_length"]:
        validation_result["valid"] = False
        validation_result["issues"].append("Response too short")
        validation_result["confidence"] *= 0.5
        
    if len(response) > RESPONSE_VALIDATION["max_response_length"]:
        validation_result["valid"] = False
        validation_result["issues"].append("Response too long")
        validation_result["confidence"] *= 0.8
    
    # Pattern validation
    for pattern in RESPONSE_VALIDATION["forbidden_patterns"]:
        if pattern.lower() in response.lower():
            validation_result["confidence"] *= 0.7
            validation_result["issues"].append(f"Contains uncertain language: {pattern}")
    
    # Set final validity based on confidence
    if validation_result["confidence"] < RESPONSE_VALIDATION["required_confidence"]:
        validation_result["valid"] = False
    
    return validation_result


# Export all configurations
__all__ = [
    "DEFAULT_MODEL", "MODEL_HIERARCHY", "OLLAMA_CONFIG", 
    "PERFORMANCE_THRESHOLDS", "TASK_CONFIGS", "HEALTH_CHECK_CONFIG",
    "FEATURE_FLAGS", "RESPONSE_VALIDATION", "PROMPT_TEMPLATES",
    "ModelConfig", "ModelTier", "get_model_config", 
    "get_preferred_models_for_task", "get_task_config",
    "get_primary_models", "get_fallback_models", "validate_model_response"
]