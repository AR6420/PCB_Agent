"""
Configuration package for PCB Agent v2
"""

from .llm_config import (
    DEFAULT_MODEL, MODEL_HIERARCHY, OLLAMA_CONFIG,
    TASK_CONFIGS, get_model_config, get_preferred_models_for_task
)

__all__ = [
    "DEFAULT_MODEL", "MODEL_HIERARCHY", "OLLAMA_CONFIG", 
    "TASK_CONFIGS", "get_model_config", "get_preferred_models_for_task"
]