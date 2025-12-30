"""
LLM Error Handler

Capture specific Ollama errors, timeout issues, model loading problems,
and provide detailed error reporting for frontend debugging.
"""

import logging
import traceback
import time
from typing import Dict, Any, Optional, Tuple
from enum import Enum
from dataclasses import dataclass

logger = logging.getLogger(__name__)

class LLMErrorType(Enum):
    """Types of LLM errors that can occur."""
    CONNECTION_ERROR = "connection_error"
    MODEL_NOT_FOUND = "model_not_found"
    TIMEOUT_ERROR = "timeout_error"
    MEMORY_ERROR = "memory_error"
    GENERATION_ERROR = "generation_error"
    PARSING_ERROR = "parsing_error"
    AUTHENTICATION_ERROR = "authentication_error"
    RATE_LIMIT_ERROR = "rate_limit_error"
    UNKNOWN_ERROR = "unknown_error"

@dataclass
class LLMErrorDetails:
    """Detailed error information for LLM failures."""
    error_type: LLMErrorType
    error_message: str
    original_exception: str
    timestamp: float
    model_name: str
    prompt_length: int
    context: Dict[str, Any]
    recovery_suggestions: list
    retry_recommended: bool
    user_friendly_message: str

class LLMErrorHandler:
    """
    Comprehensive error handler for LLM operations.
    
    Captures, categorizes, and provides detailed reporting for LLM failures
    with specific guidance for troubleshooting and recovery.
    """
    
    def __init__(self):
        self.error_history = []
        self.error_stats = {
            error_type.value: 0 for error_type in LLMErrorType
        }
    
    def capture_error(
        self,
        exception: Exception,
        model_name: str = "unknown",
        prompt_length: int = 0,
        context: Optional[Dict[str, Any]] = None
    ) -> LLMErrorDetails:
        """
        Capture and categorize an LLM error with detailed analysis.
        
        Args:
            exception: The exception that occurred
            model_name: Name of the LLM model being used
            prompt_length: Length of the prompt that caused the error
            context: Additional context information
            
        Returns:
            LLMErrorDetails: Detailed error information
        """
        if context is None:
            context = {}
        
        # Analyze the exception to determine error type
        error_type = self._categorize_error(exception)
        
        # Create detailed error information
        error_details = LLMErrorDetails(
            error_type=error_type,
            error_message=str(exception),
            original_exception=traceback.format_exc(),
            timestamp=time.time(),
            model_name=model_name,
            prompt_length=prompt_length,
            context=context,
            recovery_suggestions=self._get_recovery_suggestions(error_type, exception),
            retry_recommended=self._should_retry(error_type, exception),
            user_friendly_message=self._get_user_friendly_message(error_type, exception)
        )
        
        # Log the error
        self._log_error(error_details)
        
        # Update statistics
        self.error_stats[error_type.value] += 1
        
        # Store in history (keep last 100 errors)
        self.error_history.append(error_details)
        if len(self.error_history) > 100:
            self.error_history.pop(0)
        
        return error_details
    
    def _categorize_error(self, exception: Exception) -> LLMErrorType:
        """Categorize the error based on exception type and message."""
        error_msg = str(exception).lower()
        exception_type = type(exception).__name__
        
        # Connection-related errors
        if any(term in error_msg for term in ['connection', 'refused', 'unreachable', 'network']):
            return LLMErrorType.CONNECTION_ERROR
        
        if any(term in error_msg for term in ['connect', 'host', 'timeout', 'socket']):
            return LLMErrorType.CONNECTION_ERROR
        
        # Model-related errors
        if any(term in error_msg for term in ['model not found', 'model does not exist', 'no such model']):
            return LLMErrorType.MODEL_NOT_FOUND
        
        if 'llama4:scout' in error_msg and 'not found' in error_msg:
            return LLMErrorType.MODEL_NOT_FOUND
        
        # Timeout errors
        if any(term in error_msg for term in ['timeout', 'timed out', 'deadline exceeded']):
            return LLMErrorType.TIMEOUT_ERROR
        
        # Memory errors
        if any(term in error_msg for term in ['memory', 'oom', 'out of memory', 'resource']):
            return LLMErrorType.MEMORY_ERROR
        
        # Generation errors
        if any(term in error_msg for term in ['generation failed', 'invalid response', 'empty response']):
            return LLMErrorType.GENERATION_ERROR
        
        # Parsing errors
        if any(term in error_msg for term in ['json', 'parse', 'decode', 'format']):
            return LLMErrorType.PARSING_ERROR
        
        # Authentication errors
        if any(term in error_msg for term in ['auth', 'unauthorized', 'forbidden', 'access denied']):
            return LLMErrorType.AUTHENTICATION_ERROR
        
        # Rate limiting
        if any(term in error_msg for term in ['rate limit', 'too many requests', 'quota exceeded']):
            return LLMErrorType.RATE_LIMIT_ERROR
        
        # HTTP errors
        if 'HTTPError' in exception_type or 'RequestException' in exception_type:
            return LLMErrorType.CONNECTION_ERROR
        
        return LLMErrorType.UNKNOWN_ERROR
    
    def _get_recovery_suggestions(self, error_type: LLMErrorType, exception: Exception) -> list:
        """Get specific recovery suggestions based on error type."""
        suggestions = []
        
        if error_type == LLMErrorType.CONNECTION_ERROR:
            suggestions.extend([
                "Check if Ollama service is running: 'ollama serve'",
                "Verify Ollama is accessible at http://localhost:11434",
                "Check network connectivity and firewall settings",
                "Restart Ollama service if necessary"
            ])
        
        elif error_type == LLMErrorType.MODEL_NOT_FOUND:
            suggestions.extend([
                "Install llama4:scout model: 'ollama pull llama4:scout'",
                "Check available models: 'ollama list'",
                "Verify model name spelling and availability",
                "Try using a different available model as fallback"
            ])
        
        elif error_type == LLMErrorType.TIMEOUT_ERROR:
            suggestions.extend([
                "Increase timeout value in LLM settings",
                "Reduce prompt complexity or length",
                "Check if model is overloaded",
                "Consider using a faster model variant"
            ])
        
        elif error_type == LLMErrorType.MEMORY_ERROR:
            suggestions.extend([
                "Free up system memory",
                "Reduce batch size or prompt length",
                "Check available RAM and GPU memory",
                "Consider using a smaller model variant"
            ])
        
        elif error_type == LLMErrorType.GENERATION_ERROR:
            suggestions.extend([
                "Check prompt format and content",
                "Verify model supports the requested operation",
                "Try simplifying the generation request",
                "Use fallback generation method"
            ])
        
        elif error_type == LLMErrorType.PARSING_ERROR:
            suggestions.extend([
                "Check LLM response format",
                "Improve prompt instructions for structured output",
                "Add response validation and sanitization",
                "Use fallback parsing methods"
            ])
        
        else:
            suggestions.extend([
                "Check Ollama service status and logs",
                "Verify system resources and configuration",
                "Try restarting the LLM service",
                "Use traditional generation as fallback"
            ])
        
        return suggestions
    
    def _should_retry(self, error_type: LLMErrorType, exception: Exception) -> bool:
        """Determine if the operation should be retried."""
        # Don't retry for these error types
        no_retry_errors = {
            LLMErrorType.MODEL_NOT_FOUND,
            LLMErrorType.AUTHENTICATION_ERROR,
            LLMErrorType.PARSING_ERROR
        }
        
        # Retry for these error types (with limits)
        retry_errors = {
            LLMErrorType.CONNECTION_ERROR,
            LLMErrorType.TIMEOUT_ERROR,
            LLMErrorType.GENERATION_ERROR,
            LLMErrorType.RATE_LIMIT_ERROR
        }
        
        return error_type in retry_errors
    
    def _get_user_friendly_message(self, error_type: LLMErrorType, exception: Exception) -> str:
        """Get user-friendly error message for frontend display."""
        messages = {
            LLMErrorType.CONNECTION_ERROR: "Cannot connect to AI service. Please check if Ollama is running.",
            LLMErrorType.MODEL_NOT_FOUND: "AI model 'llama4:scout' not found. Please install the required model.",
            LLMErrorType.TIMEOUT_ERROR: "AI generation is taking too long. The model may be busy or overloaded.",
            LLMErrorType.MEMORY_ERROR: "AI service ran out of memory. Try simplifying your request.",
            LLMErrorType.GENERATION_ERROR: "AI failed to generate the schematic. Using traditional generation instead.",
            LLMErrorType.PARSING_ERROR: "AI response could not be processed. Using fallback generation.",
            LLMErrorType.AUTHENTICATION_ERROR: "Authentication failed for AI service.",
            LLMErrorType.RATE_LIMIT_ERROR: "AI service rate limit exceeded. Please try again later.",
            LLMErrorType.UNKNOWN_ERROR: "An unexpected AI error occurred. Using traditional generation."
        }
        
        return messages.get(error_type, "AI generation encountered an error.")
    
    def _log_error(self, error_details: LLMErrorDetails):
        """Log the error with appropriate level and detail."""
        log_level = logging.ERROR
        
        # Use WARNING for less critical errors
        if error_details.error_type in {LLMErrorType.TIMEOUT_ERROR, LLMErrorType.GENERATION_ERROR}:
            log_level = logging.WARNING
        
        logger.log(
            log_level,
            f"LLM Error [{error_details.error_type.value}]: {error_details.error_message}",
            extra={
                "error_type": error_details.error_type.value,
                "model_name": error_details.model_name,
                "prompt_length": error_details.prompt_length,
                "context": error_details.context,
                "retry_recommended": error_details.retry_recommended,
                "recovery_suggestions": error_details.recovery_suggestions
            }
        )
    
    def get_error_summary(self) -> Dict[str, Any]:
        """Get summary of error statistics and recent errors."""
        recent_errors = self.error_history[-10:] if self.error_history else []
        
        return {
            "error_statistics": self.error_stats.copy(),
            "total_errors": len(self.error_history),
            "recent_errors": [
                {
                    "type": error.error_type.value,
                    "message": error.error_message,
                    "timestamp": error.timestamp,
                    "model": error.model_name,
                    "retry_recommended": error.retry_recommended
                }
                for error in recent_errors
            ],
            "most_common_error": max(self.error_stats.items(), key=lambda x: x[1])[0] if any(self.error_stats.values()) else None
        }
    
    def clear_history(self):
        """Clear error history and reset statistics."""
        self.error_history.clear()
        self.error_stats = {
            error_type.value: 0 for error_type in LLMErrorType
        }

# Global error handler instance
llm_error_handler = LLMErrorHandler()

def handle_llm_error(
    exception: Exception,
    model_name: str = "llama4:scout",
    prompt_length: int = 0,
    context: Optional[Dict[str, Any]] = None
) -> LLMErrorDetails:
    """
    Convenience function to handle LLM errors.
    
    Args:
        exception: The exception that occurred
        model_name: Name of the LLM model
        prompt_length: Length of the prompt
        context: Additional context
        
    Returns:
        LLMErrorDetails: Detailed error information
    """
    return llm_error_handler.capture_error(exception, model_name, prompt_length, context)

def get_llm_error_summary() -> Dict[str, Any]:
    """Get LLM error summary for monitoring."""
    return llm_error_handler.get_error_summary()