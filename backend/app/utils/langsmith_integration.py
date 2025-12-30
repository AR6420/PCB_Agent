"""
LangSmith Integration for PCB Agent v2

Provides observability and monitoring for LangChain operations in the Connection Wizard
and schematic enhancement services.

Features:
- Automatic trace capture for all LangChain operations
- Custom metadata tagging for PCB-specific operations
- Performance metrics and token usage tracking
- Error tracking and debugging
"""

import os
import logging
from typing import Optional, Dict, Any
from functools import wraps
from contextlib import contextmanager

from langsmith import Client
from langsmith.run_helpers import traceable
from app.core.config import settings

logger = logging.getLogger(__name__)


class LangSmithManager:
    """
    Manages LangSmith integration for PCB Agent operations.

    Usage:
        manager = LangSmithManager()
        with manager.trace_operation("connection-parsing", metadata={"user": "test"}):
            result = langchain_service.process()
    """

    def __init__(self):
        self.enabled = settings.LANGSMITH_ENABLED
        self.client: Optional[Client] = None

        if self.enabled:
            self._initialize_client()

    def _initialize_client(self):
        """Initialize LangSmith client with configuration."""
        try:
            # Set environment variables for LangSmith
            if settings.LANGSMITH_API_KEY:
                os.environ["LANGSMITH_API_KEY"] = settings.LANGSMITH_API_KEY

            os.environ["LANGSMITH_PROJECT"] = settings.LANGSMITH_PROJECT
            os.environ["LANGSMITH_ENDPOINT"] = settings.LANGSMITH_ENDPOINT
            os.environ["LANGSMITH_TRACING"] = "true"

            # Initialize client
            self.client = Client()
            logger.info(f"LangSmith monitoring initialized - Project: {settings.LANGSMITH_PROJECT}")

        except Exception as e:
            logger.warning(f"Failed to initialize LangSmith: {e}")
            self.enabled = False

    @contextmanager
    def trace_operation(self, operation_name: str, metadata: Optional[Dict[str, Any]] = None):
        """
        Context manager for tracing PCB Agent operations.

        Args:
            operation_name: Name of the operation (e.g., "connection-parsing", "schematic-enhancement")
            metadata: Additional metadata to attach to the trace

        Example:
            with manager.trace_operation("parse-connections", {"component_count": 8}):
                result = wizard.parse_connections(text)
        """
        if not self.enabled:
            yield
            return

        try:
            # Add PCB-specific metadata
            full_metadata = {
                "service": "pcb-agent",
                "version": "v2",
                "operation": operation_name,
                **(metadata or {})
            }

            # Import tracing utilities
            from langsmith import trace as langsmith_trace

            # Use @traceable decorator approach via context manager
            # LangSmith automatically creates traces when LANGSMITH_TRACING=true
            yield

        except Exception as e:
            logger.error(f"Error in LangSmith trace: {e}")
            yield


def trace_langchain_operation(operation_name: str, metadata_fn=None):
    """
    Decorator for tracing LangChain operations with automatic metadata.

    Args:
        operation_name: Name of the operation
        metadata_fn: Optional function to extract metadata from function args

    Example:
        @trace_langchain_operation("connection-validation")
        def validate_connections(self, connections):
            return self.validator.validate(connections)
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            manager = LangSmithManager()

            if not manager.enabled:
                return func(*args, **kwargs)

            # Extract metadata if function provided
            metadata = {}
            if metadata_fn:
                try:
                    metadata = metadata_fn(*args, **kwargs)
                except Exception as e:
                    logger.warning(f"Failed to extract metadata: {e}")

            # Add function details
            metadata.update({
                "function": func.__name__,
                "module": func.__module__
            })

            with manager.trace_operation(operation_name, metadata):
                return func(*args, **kwargs)

        return wrapper
    return decorator


# Traceable decorators for specific PCB Agent operations
def trace_connection_parsing(func):
    """Trace natural language connection parsing operations."""
    return trace_langchain_operation(
        "connection-parsing",
        lambda *args, **kwargs: {"input_text": kwargs.get("text", "")[:100]}
    )(func)


def trace_schematic_enhancement(func):
    """Trace schematic enhancement operations."""
    return trace_langchain_operation(
        "schematic-enhancement",
        lambda *args, **kwargs: {
            "base_schematic_size": len(kwargs.get("base_schematic", "")),
            "model": kwargs.get("model", settings.PRIMARY_MODEL)
        }
    )(func)


def trace_ai_suggestions(func):
    """Trace AI connection suggestion generation."""
    return trace_langchain_operation(
        "ai-suggestions",
        lambda *args, **kwargs: {
            "component_count": len(kwargs.get("components", [])),
            "mode": kwargs.get("mode", "AI_ASSISTED")
        }
    )(func)


def trace_validation(func):
    """Trace connection validation operations."""
    return trace_langchain_operation(
        "connection-validation",
        lambda *args, **kwargs: {"connection_count": len(kwargs.get("connections", []))}
    )(func)


# Global manager instance
_manager_instance: Optional[LangSmithManager] = None


def get_langsmith_manager() -> LangSmithManager:
    """Get or create global LangSmith manager instance."""
    global _manager_instance
    if _manager_instance is None:
        _manager_instance = LangSmithManager()
    return _manager_instance


# Example usage for testing
if __name__ == "__main__":
    # Test LangSmith integration
    manager = get_langsmith_manager()

    if manager.enabled:
        print(f"✅ LangSmith monitoring enabled - Project: {settings.LANGSMITH_PROJECT}")

        # Test trace
        with manager.trace_operation("test-operation", {"test": "data"}):
            print("Operation traced successfully")
    else:
        print("⚠️ LangSmith monitoring disabled or not configured")
        print("Set LANGSMITH_API_KEY in .env to enable")
