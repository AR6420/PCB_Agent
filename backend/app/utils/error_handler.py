"""
Comprehensive Error Handling System

This module provides robust error handling capabilities for the PCB Routing AI Agent:
- User-friendly error messages and categorization
- Comprehensive logging with context
- Recovery suggestions and automated retry mechanisms
- Performance monitoring and alerting
- Error aggregation and reporting
"""

import logging
import traceback
import time
import json
import uuid
from typing import Dict, List, Optional, Any, Union, Callable
from enum import Enum
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from pathlib import Path
import sys
import os
from functools import wraps
import asyncio
import psutil
import threading
from collections import defaultdict, deque

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


class ErrorCategory(str, Enum):
    """Error categories for better organization and handling."""
    VALIDATION = "validation"
    NETWORK = "network"
    FILE_IO = "file_io"
    ALGORITHM = "algorithm"
    MEMORY = "memory"
    TIMEOUT = "timeout"
    AUTHENTICATION = "authentication"
    PERMISSION = "permission"
    RESOURCE = "resource"
    CONFIGURATION = "configuration"
    DATABASE = "database"
    EXTERNAL_API = "external_api"
    PARSING = "parsing"
    RENDERING = "rendering"
    EXPORT = "export"
    IMPORT = "import"
    ROUTING = "routing"
    NETLIST = "netlist"
    COMPONENT = "component"
    LAYER = "layer"
    UNKNOWN = "unknown"


class ErrorSeverity(str, Enum):
    """Error severity levels."""
    LOW = "low"           # Minor issues, system continues normally
    MEDIUM = "medium"     # Recoverable errors, degraded functionality
    HIGH = "high"         # Major errors, significant impact
    CRITICAL = "critical" # System-breaking errors, immediate attention needed


class RecoveryStrategy(str, Enum):
    """Available recovery strategies."""
    RETRY = "retry"
    FALLBACK = "fallback"
    RESTART = "restart"
    IGNORE = "ignore"
    USER_ACTION = "user_action"
    ADMIN_ACTION = "admin_action"


@dataclass
class ErrorContext:
    """Context information for errors."""
    user_id: Optional[str] = None
    session_id: Optional[str] = None
    request_id: Optional[str] = None
    component: Optional[str] = None
    operation: Optional[str] = None
    netlist_id: Optional[str] = None
    routing_job_id: Optional[str] = None
    file_path: Optional[str] = None
    layer_id: Optional[int] = None
    algorithm: Optional[str] = None
    timestamp: Optional[str] = None
    system_info: Optional[Dict[str, Any]] = None


@dataclass
class RecoverySuggestion:
    """Recovery suggestion for an error."""
    strategy: RecoveryStrategy
    description: str
    automated: bool = False
    estimated_time: Optional[int] = None  # seconds
    success_rate: Optional[float] = None  # 0.0 to 1.0
    dependencies: List[str] = None


@dataclass
class ErrorInfo:
    """Comprehensive error information."""
    error_id: str
    category: ErrorCategory
    severity: ErrorSeverity
    title: str
    message: str
    technical_details: str
    context: ErrorContext
    recovery_suggestions: List[RecoverySuggestion]
    timestamp: str
    stack_trace: Optional[str] = None
    related_errors: List[str] = None
    resolution_time: Optional[int] = None
    user_impact: Optional[str] = None
    system_impact: Optional[str] = None


class ErrorMetrics:
    """Error metrics and monitoring."""
    
    def __init__(self, retention_hours: int = 24):
        self.retention_hours = retention_hours
        self.errors = deque()
        self.error_counts = defaultdict(int)
        self.category_counts = defaultdict(int)
        self.severity_counts = defaultdict(int)
        self.resolution_times = deque()
        self.lock = threading.Lock()
    
    def add_error(self, error_info: ErrorInfo):
        """Add an error to metrics."""
        with self.lock:
            self.errors.append(error_info)
            self.error_counts[error_info.error_id] += 1
            self.category_counts[error_info.category] += 1
            self.severity_counts[error_info.severity] += 1
            self._cleanup_old_errors()
    
    def add_resolution_time(self, resolution_time: int):
        """Add resolution time to metrics."""
        with self.lock:
            self.resolution_times.append(resolution_time)
            if len(self.resolution_times) > 1000:
                self.resolution_times.popleft()
    
    def _cleanup_old_errors(self):
        """Remove old errors based on retention policy."""
        cutoff_time = datetime.now() - timedelta(hours=self.retention_hours)
        while self.errors and datetime.fromisoformat(self.errors[0].timestamp) < cutoff_time:
            old_error = self.errors.popleft()
            self.error_counts[old_error.error_id] = max(0, self.error_counts[old_error.error_id] - 1)
            self.category_counts[old_error.category] = max(0, self.category_counts[old_error.category] - 1)
            self.severity_counts[old_error.severity] = max(0, self.severity_counts[old_error.severity] - 1)
    
    def get_summary(self) -> Dict[str, Any]:
        """Get error metrics summary."""
        with self.lock:
            total_errors = len(self.errors)
            avg_resolution_time = sum(self.resolution_times) / len(self.resolution_times) if self.resolution_times else 0
            
            return {
                "total_errors": total_errors,
                "errors_by_category": dict(self.category_counts),
                "errors_by_severity": dict(self.severity_counts),
                "average_resolution_time": avg_resolution_time,
                "error_rate_per_hour": total_errors / self.retention_hours if self.retention_hours > 0 else 0,
                "most_common_category": max(self.category_counts.items(), key=lambda x: x[1])[0] if self.category_counts else None,
                "critical_errors": self.severity_counts[ErrorSeverity.CRITICAL],
                "high_severity_errors": self.severity_counts[ErrorSeverity.HIGH]
            }


class ErrorHandler:
    """Comprehensive error handler with logging, metrics, and recovery."""
    
    def __init__(self, 
                 log_file: Optional[str] = None,
                 enable_metrics: bool = True,
                 enable_auto_recovery: bool = True,
                 max_retries: int = 3,
                 retry_delay: float = 1.0):
        
        self.logger = logging.getLogger(__name__)
        self.enable_metrics = enable_metrics
        self.enable_auto_recovery = enable_auto_recovery
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        
        # Setup file logging if specified
        if log_file:
            file_handler = logging.FileHandler(log_file)
            file_handler.setFormatter(logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            ))
            self.logger.addHandler(file_handler)
        
        # Initialize metrics
        if enable_metrics:
            self.metrics = ErrorMetrics()
        
        # Error mappings for user-friendly messages
        self.error_mappings = self._initialize_error_mappings()
        
        # Recovery strategies
        self.recovery_strategies = self._initialize_recovery_strategies()
        
        # Active recovery operations
        self.active_recoveries = {}
    
    def _initialize_error_mappings(self) -> Dict[str, Dict[str, Any]]:
        """Initialize error mappings for user-friendly messages."""
        return {
            "FileNotFoundError": {
                "category": ErrorCategory.FILE_IO,
                "severity": ErrorSeverity.MEDIUM,
                "title": "File Not Found",
                "message": "The requested file could not be found.",
                "recovery": [RecoveryStrategy.USER_ACTION, RecoveryStrategy.FALLBACK]
            },
            "PermissionError": {
                "category": ErrorCategory.PERMISSION,
                "severity": ErrorSeverity.HIGH,
                "title": "Permission Denied",
                "message": "Insufficient permissions to access the resource.",
                "recovery": [RecoveryStrategy.USER_ACTION, RecoveryStrategy.ADMIN_ACTION]
            },
            "MemoryError": {
                "category": ErrorCategory.MEMORY,
                "severity": ErrorSeverity.CRITICAL,
                "title": "Out of Memory",
                "message": "The system has run out of available memory.",
                "recovery": [RecoveryStrategy.RESTART, RecoveryStrategy.FALLBACK]
            },
            "TimeoutError": {
                "category": ErrorCategory.TIMEOUT,
                "severity": ErrorSeverity.HIGH,
                "title": "Operation Timeout",
                "message": "The operation took too long to complete.",
                "recovery": [RecoveryStrategy.RETRY, RecoveryStrategy.FALLBACK]
            },
            "ConnectionError": {
                "category": ErrorCategory.NETWORK,
                "severity": ErrorSeverity.HIGH,
                "title": "Connection Failed",
                "message": "Unable to establish network connection.",
                "recovery": [RecoveryStrategy.RETRY, RecoveryStrategy.FALLBACK]
            },
            "ValueError": {
                "category": ErrorCategory.VALIDATION,
                "severity": ErrorSeverity.MEDIUM,
                "title": "Invalid Value",
                "message": "The provided value is not valid for this operation.",
                "recovery": [RecoveryStrategy.USER_ACTION, RecoveryStrategy.FALLBACK]
            },
            "KeyError": {
                "category": ErrorCategory.VALIDATION,
                "severity": ErrorSeverity.MEDIUM,
                "title": "Missing Data",
                "message": "Required data is missing or incorrectly formatted.",
                "recovery": [RecoveryStrategy.USER_ACTION, RecoveryStrategy.FALLBACK]
            },
            "TypeError": {
                "category": ErrorCategory.VALIDATION,
                "severity": ErrorSeverity.MEDIUM,
                "title": "Type Mismatch",
                "message": "The data type is incompatible with the operation.",
                "recovery": [RecoveryStrategy.FALLBACK, RecoveryStrategy.USER_ACTION]
            }
        }
    
    def _initialize_recovery_strategies(self) -> Dict[RecoveryStrategy, Callable]:
        """Initialize recovery strategy implementations."""
        return {
            RecoveryStrategy.RETRY: self._retry_operation,
            RecoveryStrategy.FALLBACK: self._fallback_operation,
            RecoveryStrategy.RESTART: self._restart_operation,
            RecoveryStrategy.IGNORE: self._ignore_operation
        }
    
    def _get_system_info(self) -> Dict[str, Any]:
        """Get current system information."""
        try:
            return {
                "cpu_percent": psutil.cpu_percent(),
                "memory_percent": psutil.virtual_memory().percent,
                "disk_percent": psutil.disk_usage('/').percent,
                "load_average": os.getloadavg() if hasattr(os, 'getloadavg') else None,
                "python_version": sys.version,
                "platform": sys.platform
            }
        except Exception:
            return {"error": "Failed to get system info"}
    
    def _create_error_context(self, **kwargs) -> ErrorContext:
        """Create error context with system information."""
        return ErrorContext(
            timestamp=datetime.now().isoformat(),
            system_info=self._get_system_info(),
            **kwargs
        )
    
    def _get_error_mapping(self, exception: Exception) -> Dict[str, Any]:
        """Get error mapping for an exception."""
        exception_name = type(exception).__name__
        return self.error_mappings.get(exception_name, {
            "category": ErrorCategory.UNKNOWN,
            "severity": ErrorSeverity.MEDIUM,
            "title": "Unexpected Error",
            "message": "An unexpected error occurred.",
            "recovery": [RecoveryStrategy.RETRY, RecoveryStrategy.USER_ACTION]
        })
    
    def _generate_recovery_suggestions(self, 
                                     exception: Exception, 
                                     context: ErrorContext,
                                     mapping: Dict[str, Any]) -> List[RecoverySuggestion]:
        """Generate recovery suggestions based on error type and context."""
        suggestions = []
        
        for strategy in mapping.get("recovery", []):
            if strategy == RecoveryStrategy.RETRY:
                suggestions.append(RecoverySuggestion(
                    strategy=RecoveryStrategy.RETRY,
                    description="Retry the operation after a brief delay",
                    automated=True,
                    estimated_time=self.retry_delay,
                    success_rate=0.7
                ))
            elif strategy == RecoveryStrategy.FALLBACK:
                suggestions.append(RecoverySuggestion(
                    strategy=RecoveryStrategy.FALLBACK,
                    description="Use alternative method or reduced functionality",
                    automated=True,
                    estimated_time=5,
                    success_rate=0.8
                ))
            elif strategy == RecoveryStrategy.USER_ACTION:
                suggestions.append(RecoverySuggestion(
                    strategy=RecoveryStrategy.USER_ACTION,
                    description="User intervention required - check input data and permissions",
                    automated=False,
                    success_rate=0.9
                ))
            elif strategy == RecoveryStrategy.ADMIN_ACTION:
                suggestions.append(RecoverySuggestion(
                    strategy=RecoveryStrategy.ADMIN_ACTION,
                    description="Administrator intervention required - check system configuration",
                    automated=False,
                    success_rate=0.95
                ))
            elif strategy == RecoveryStrategy.RESTART:
                suggestions.append(RecoverySuggestion(
                    strategy=RecoveryStrategy.RESTART,
                    description="Restart the affected component or service",
                    automated=False,
                    estimated_time=30,
                    success_rate=0.85
                ))
        
        return suggestions
    
    def _get_user_impact(self, severity: ErrorSeverity, context: ErrorContext) -> str:
        """Determine user impact based on error severity and context."""
        if severity == ErrorSeverity.CRITICAL:
            return "Service unavailable - all operations blocked"
        elif severity == ErrorSeverity.HIGH:
            return "Major functionality impacted - some operations may fail"
        elif severity == ErrorSeverity.MEDIUM:
            return "Limited functionality affected - degraded performance expected"
        else:
            return "Minor impact - most operations continue normally"
    
    def _get_system_impact(self, severity: ErrorSeverity, context: ErrorContext) -> str:
        """Determine system impact based on error severity and context."""
        if severity == ErrorSeverity.CRITICAL:
            return "System-wide failure - immediate attention required"
        elif severity == ErrorSeverity.HIGH:
            return "Subsystem failure - performance degradation likely"
        elif severity == ErrorSeverity.MEDIUM:
            return "Component malfunction - isolated impact"
        else:
            return "Minimal system impact - monitoring recommended"
    
    def handle_error(self, 
                     exception: Exception,
                     context: Optional[ErrorContext] = None,
                     custom_message: Optional[str] = None,
                     **context_kwargs) -> ErrorInfo:
        """
        Handle an error comprehensively.
        
        Args:
            exception: The exception that occurred
            context: Error context information
            custom_message: Custom user-friendly message
            **context_kwargs: Additional context as keyword arguments
            
        Returns:
            ErrorInfo: Comprehensive error information
        """
        try:
            # Create error context
            if context is None:
                context = self._create_error_context(**context_kwargs)
            
            # Get error mapping
            mapping = self._get_error_mapping(exception)
            
            # Generate error info
            error_info = ErrorInfo(
                error_id=str(uuid.uuid4()),
                category=mapping["category"],
                severity=mapping["severity"],
                title=mapping["title"],
                message=custom_message or mapping["message"],
                technical_details=str(exception),
                context=context,
                recovery_suggestions=self._generate_recovery_suggestions(exception, context, mapping),
                timestamp=datetime.now().isoformat(),
                stack_trace=traceback.format_exc(),
                user_impact=self._get_user_impact(mapping["severity"], context),
                system_impact=self._get_system_impact(mapping["severity"], context)
            )
            
            # Log the error
            self._log_error(error_info)
            
            # Add to metrics
            if self.enable_metrics:
                self.metrics.add_error(error_info)
            
            # Attempt automatic recovery if enabled
            if self.enable_auto_recovery:
                self._attempt_auto_recovery(error_info)
            
            return error_info
            
        except Exception as handler_error:
            # Fallback error handling
            self.logger.critical(f"Error handler failed: {handler_error}")
            return self._create_fallback_error_info(exception, handler_error)
    
    def _log_error(self, error_info: ErrorInfo):
        """Log error information with appropriate level."""
        log_data = {
            "error_id": error_info.error_id,
            "category": error_info.category,
            "severity": error_info.severity,
            "title": error_info.title,
            "context": asdict(error_info.context),
            "technical_details": error_info.technical_details
        }
        
        log_message = f"[{error_info.error_id}] {error_info.title}: {error_info.message}"
        
        if error_info.severity == ErrorSeverity.CRITICAL:
            self.logger.critical(log_message, extra=log_data)
        elif error_info.severity == ErrorSeverity.HIGH:
            self.logger.error(log_message, extra=log_data)
        elif error_info.severity == ErrorSeverity.MEDIUM:
            self.logger.warning(log_message, extra=log_data)
        else:
            self.logger.info(log_message, extra=log_data)
    
    def _create_fallback_error_info(self, original_exception: Exception, handler_error: Exception) -> ErrorInfo:
        """Create fallback error info when error handler fails."""
        return ErrorInfo(
            error_id=str(uuid.uuid4()),
            category=ErrorCategory.UNKNOWN,
            severity=ErrorSeverity.CRITICAL,
            title="Error Handler Failure",
            message="The error handling system encountered an internal error",
            technical_details=f"Original: {original_exception}, Handler Error: {handler_error}",
            context=ErrorContext(timestamp=datetime.now().isoformat()),
            recovery_suggestions=[
                RecoverySuggestion(
                    strategy=RecoveryStrategy.ADMIN_ACTION,
                    description="Contact system administrator - error handling system malfunction",
                    automated=False
                )
            ],
            timestamp=datetime.now().isoformat(),
            stack_trace=traceback.format_exc(),
            user_impact="Service may be unstable",
            system_impact="Error handling compromised"
        )
    
    def _attempt_auto_recovery(self, error_info: ErrorInfo):
        """Attempt automatic recovery based on error info."""
        for suggestion in error_info.recovery_suggestions:
            if suggestion.automated and suggestion.strategy in self.recovery_strategies:
                recovery_id = str(uuid.uuid4())
                self.active_recoveries[recovery_id] = {
                    "error_id": error_info.error_id,
                    "strategy": suggestion.strategy,
                    "started_at": datetime.now(),
                    "status": "in_progress"
                }
                
                try:
                    self.logger.info(f"Attempting auto-recovery for error {error_info.error_id} using {suggestion.strategy}")
                    recovery_func = self.recovery_strategies[suggestion.strategy]
                    success = recovery_func(error_info, suggestion)
                    
                    if success:
                        self.active_recoveries[recovery_id]["status"] = "success"
                        self.logger.info(f"Auto-recovery successful for error {error_info.error_id}")
                        break
                    else:
                        self.active_recoveries[recovery_id]["status"] = "failed"
                        
                except Exception as recovery_error:
                    self.active_recoveries[recovery_id]["status"] = "error"
                    self.logger.error(f"Auto-recovery failed for error {error_info.error_id}: {recovery_error}")
    
    def _retry_operation(self, error_info: ErrorInfo, suggestion: RecoverySuggestion) -> bool:
        """Retry the failed operation."""
        # This is a placeholder - actual implementation would need context about the operation
        time.sleep(suggestion.estimated_time or self.retry_delay)
        return False  # Would return actual retry result
    
    def _fallback_operation(self, error_info: ErrorInfo, suggestion: RecoverySuggestion) -> bool:
        """Use fallback operation."""
        # This is a placeholder - actual implementation would use alternative methods
        return False  # Would return actual fallback result
    
    def _restart_operation(self, error_info: ErrorInfo, suggestion: RecoverySuggestion) -> bool:
        """Restart the affected component."""
        # This is a placeholder - actual implementation would restart specific components
        return False  # Would return actual restart result
    
    def _ignore_operation(self, error_info: ErrorInfo, suggestion: RecoverySuggestion) -> bool:
        """Ignore the error and continue."""
        return True
    
    def get_metrics_summary(self) -> Dict[str, Any]:
        """Get error metrics summary."""
        if not self.enable_metrics:
            return {"error": "Metrics not enabled"}
        
        return self.metrics.get_summary()
    
    def get_active_recoveries(self) -> Dict[str, Any]:
        """Get information about active recovery operations."""
        return dict(self.active_recoveries)
    
    def clear_old_recoveries(self, max_age_hours: int = 24):
        """Clear old recovery records."""
        cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
        to_remove = []
        
        for recovery_id, recovery_info in self.active_recoveries.items():
            if recovery_info["started_at"] < cutoff_time:
                to_remove.append(recovery_id)
        
        for recovery_id in to_remove:
            del self.active_recoveries[recovery_id]


# Decorator for automatic error handling
def handle_errors(error_handler: Optional[ErrorHandler] = None,
                  category: Optional[ErrorCategory] = None,
                  custom_message: Optional[str] = None,
                  reraise: bool = False):
    """
    Decorator for automatic error handling.
    
    Args:
        error_handler: ErrorHandler instance to use
        category: Override error category
        custom_message: Custom error message
        reraise: Whether to reraise the exception after handling
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                handler = error_handler or get_default_error_handler()
                
                # Create context from function info
                context = ErrorContext(
                    component=func.__module__,
                    operation=func.__name__,
                    timestamp=datetime.now().isoformat()
                )
                
                error_info = handler.handle_error(
                    exception=e,
                    context=context,
                    custom_message=custom_message
                )
                
                if reraise:
                    raise
                
                return error_info
                
        return wrapper
    return decorator


# Async version of the error handling decorator
def handle_async_errors(error_handler: Optional[ErrorHandler] = None,
                       category: Optional[ErrorCategory] = None,
                       custom_message: Optional[str] = None,
                       reraise: bool = False):
    """
    Decorator for automatic async error handling.
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                handler = error_handler or get_default_error_handler()
                
                context = ErrorContext(
                    component=func.__module__,
                    operation=func.__name__,
                    timestamp=datetime.now().isoformat()
                )
                
                error_info = handler.handle_error(
                    exception=e,
                    context=context,
                    custom_message=custom_message
                )
                
                if reraise:
                    raise
                
                return error_info
                
        return wrapper
    return decorator


# Global error handler instance
_default_error_handler = None


def get_default_error_handler() -> ErrorHandler:
    """Get the default global error handler."""
    global _default_error_handler
    if _default_error_handler is None:
        _default_error_handler = ErrorHandler(
            log_file="logs/error_handler.log",
            enable_metrics=True,
            enable_auto_recovery=True
        )
    return _default_error_handler


def set_default_error_handler(error_handler: ErrorHandler):
    """Set the default global error handler."""
    global _default_error_handler
    _default_error_handler = error_handler


# Context manager for error handling
class ErrorHandlingContext:
    """Context manager for comprehensive error handling."""
    
    def __init__(self, 
                 error_handler: Optional[ErrorHandler] = None,
                 operation: Optional[str] = None,
                 **context_kwargs):
        self.error_handler = error_handler or get_default_error_handler()
        self.operation = operation
        self.context_kwargs = context_kwargs
        self.start_time = None
        
    def __enter__(self):
        self.start_time = time.time()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            execution_time = time.time() - self.start_time if self.start_time else 0
            
            context = ErrorContext(
                operation=self.operation,
                timestamp=datetime.now().isoformat(),
                **self.context_kwargs
            )
            
            error_info = self.error_handler.handle_error(
                exception=exc_val,
                context=context
            )
            
            self.error_handler.logger.info(f"Operation '{self.operation}' completed with error in {execution_time:.2f}s")
            
            # Don't suppress the exception
            return False


# Utility functions for common error scenarios
def handle_file_operation_error(file_path: str, operation: str, exception: Exception) -> ErrorInfo:
    """Handle file operation errors with specific context."""
    handler = get_default_error_handler()
    context = ErrorContext(
        operation=f"file_{operation}",
        file_path=file_path,
        component="file_system"
    )
    
    return handler.handle_error(
        exception=exception,
        context=context,
        custom_message=f"Failed to {operation} file: {file_path}"
    )


def handle_network_error(url: str, operation: str, exception: Exception) -> ErrorInfo:
    """Handle network errors with specific context."""
    handler = get_default_error_handler()
    context = ErrorContext(
        operation=f"network_{operation}",
        component="network",
        # Store URL in system_info to avoid adding new field
        system_info={"target_url": url}
    )
    
    return handler.handle_error(
        exception=exception,
        context=context,
        custom_message=f"Network {operation} failed for {url}"
    )


def handle_algorithm_error(algorithm: str, 
                          netlist_id: str, 
                          exception: Exception,
                          step: Optional[str] = None) -> ErrorInfo:
    """Handle routing algorithm errors with specific context."""
    handler = get_default_error_handler()
    context = ErrorContext(
        operation=f"algorithm_{algorithm}",
        component="routing_engine",
        algorithm=algorithm,
        netlist_id=netlist_id
    )
    
    message = f"Routing algorithm '{algorithm}' failed"
    if step:
        message += f" at step '{step}'"
    
    return handler.handle_error(
        exception=exception,
        context=context,
        custom_message=message
    )


def handle_validation_error(component: str, 
                           field: str, 
                           value: Any, 
                           exception: Exception) -> ErrorInfo:
    """Handle validation errors with specific context."""
    handler = get_default_error_handler()
    context = ErrorContext(
        operation="validation",
        component=component,
        system_info={"field": field, "value": str(value)}
    )
    
    return handler.handle_error(
        exception=exception,
        context=context,
        custom_message=f"Validation failed for {field} in {component}"
    )


# Export key classes and functions
__all__ = [
    'ErrorCategory',
    'ErrorSeverity', 
    'RecoveryStrategy',
    'ErrorContext',
    'RecoverySuggestion',
    'ErrorInfo',
    'ErrorHandler',
    'ErrorHandlingContext',
    'handle_errors',
    'handle_async_errors',
    'get_default_error_handler',
    'set_default_error_handler',
    'handle_file_operation_error',
    'handle_network_error',
    'handle_algorithm_error',
    'handle_validation_error'
]