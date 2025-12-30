"""
Connection Wizard Logging and Monitoring System

This module provides comprehensive logging and monitoring capabilities for the 
Connection Wizard, enabling detailed debugging, usage analytics, and performance tracking.

Features:
- Dedicated logger with rotation and structured formatting
- Performance metrics collection and analysis
- Session tracking and user behavior analysis
- Error monitoring and alerting
- Debug mode support with verbose logging
- Log analysis utilities and reporting
"""

import logging
import logging.handlers
import json
import time
import traceback
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional, Union, Set
from dataclasses import dataclass
from collections import defaultdict, Counter
import threading
import os

from .connection_models import (
    WizardSession, Connection, ConnectionSuggestion, ValidationResult,
    ConnectionMode, ConnectionCategory, ValidationStatus
)


# ============================================================================
# Data Structures for Metrics and Analytics
# ============================================================================

@dataclass
class SessionMetrics:
    """Metrics for a single wizard session"""
    session_id: str
    mode: str
    start_time: datetime
    end_time: Optional[datetime] = None
    component_count: int = 0
    connections_added: int = 0
    connections_removed: int = 0
    ai_suggestions_generated: int = 0
    ai_suggestions_applied: int = 0
    nl_requests_processed: int = 0
    validation_runs: int = 0
    validation_errors: int = 0
    validation_warnings: int = 0
    finalized: bool = False
    error_count: int = 0
    
    @property
    def duration_seconds(self) -> float:
        """Calculate session duration in seconds"""
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return (datetime.now() - self.start_time).total_seconds()


@dataclass
class AIPerformanceMetrics:
    """AI performance tracking"""
    request_count: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    total_response_time: float = 0.0
    average_response_time: float = 0.0
    suggestions_generated: int = 0
    high_confidence_suggestions: int = 0
    applied_suggestions: int = 0
    
    def update_request(self, success: bool, response_time: float, suggestion_count: int = 0, high_confidence_count: int = 0):
        """Update AI performance metrics"""
        self.request_count += 1
        self.total_response_time += response_time
        self.average_response_time = self.total_response_time / self.request_count
        
        if success:
            self.successful_requests += 1
            self.suggestions_generated += suggestion_count
            self.high_confidence_suggestions += high_confidence_count
        else:
            self.failed_requests += 1


@dataclass
class ValidationMetrics:
    """Validation performance tracking"""
    validation_runs: int = 0
    passed_validations: int = 0
    failed_validations: int = 0
    total_errors: int = 0
    total_warnings: int = 0
    error_categories: Dict[str, int] = None
    
    def __post_init__(self):
        if self.error_categories is None:
            self.error_categories = defaultdict(int)


# ============================================================================
# Wizard Logger Class
# ============================================================================

class WizardLogger:
    """
    Comprehensive logging system for Connection Wizard operations
    
    Provides structured logging with rotation, performance tracking,
    and debug mode support for all wizard operations.
    """
    
    def __init__(self, 
                 log_dir: str = "logs",
                 log_file: str = "connection_wizard.log",
                 debug_mode: bool = False,
                 max_log_size: int = 50 * 1024 * 1024,  # 50MB
                 backup_count: int = 5):
        """
        Initialize the wizard logger
        
        Args:
            log_dir: Directory for log files
            log_file: Main log file name
            debug_mode: Enable debug logging
            max_log_size: Maximum log file size before rotation
            backup_count: Number of backup files to keep
        """
        self.log_dir = Path(log_dir)
        self.log_file = log_file
        self.debug_mode = debug_mode
        self.logger = self._setup_logger(max_log_size, backup_count)
        
        # Initialize logging session
        self.logger.info("="*70)
        self.logger.info("CONNECTION WIZARD LOGGING SYSTEM INITIALIZED")
        self.logger.info(f"Debug mode: {debug_mode}")
        self.logger.info(f"Log directory: {self.log_dir.absolute()}")
        self.logger.info("="*70)
    
    def _setup_logger(self, max_log_size: int, backup_count: int) -> logging.Logger:
        """Set up the logger with proper formatting and rotation"""
        
        # Ensure log directory exists
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # Create logger
        logger = logging.getLogger('connection_wizard')
        logger.setLevel(logging.DEBUG if self.debug_mode else logging.INFO)
        
        # Clear existing handlers to avoid duplicates
        logger.handlers.clear()
        
        # Create rotating file handler
        log_path = self.log_dir / self.log_file
        file_handler = logging.handlers.RotatingFileHandler(
            log_path,
            maxBytes=max_log_size,
            backupCount=backup_count,
            encoding='utf-8'
        )
        
        # Create console handler for important messages
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.WARNING)
        
        # Create detailed formatter
        detailed_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)8s - %(name)s - %(funcName)s:%(lineno)d - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # Create simple console formatter
        console_formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - CW - %(message)s',
            datefmt='%H:%M:%S'
        )
        
        # Apply formatters
        file_handler.setFormatter(detailed_formatter)
        console_handler.setFormatter(console_formatter)
        
        # Add handlers
        logger.addHandler(file_handler)
        logger.addHandler(console_handler)
        
        return logger
    
    def _sanitize_data(self, data: Any) -> Any:
        """Sanitize sensitive information from logging data"""
        if isinstance(data, dict):
            sanitized = {}
            for key, value in data.items():
                # Sanitize known sensitive keys
                if key.lower() in ['password', 'token', 'api_key', 'secret']:
                    sanitized[key] = "[REDACTED]"
                elif isinstance(value, str) and len(value) > 500:
                    # Truncate very long strings
                    sanitized[key] = value[:500] + "...[TRUNCATED]"
                else:
                    sanitized[key] = self._sanitize_data(value)
            return sanitized
        elif isinstance(data, list):
            return [self._sanitize_data(item) for item in data]
        elif isinstance(data, str) and len(data) > 1000:
            return data[:1000] + "...[TRUNCATED]"
        else:
            return data
    
    def _format_duration(self, seconds: float) -> str:
        """Format duration for logging"""
        if seconds < 1:
            return f"{seconds*1000:.1f}ms"
        elif seconds < 60:
            return f"{seconds:.2f}s"
        else:
            minutes = int(seconds // 60)
            remaining_seconds = seconds % 60
            return f"{minutes}m {remaining_seconds:.1f}s"
    
    # ========================================================================
    # Session Logging Methods
    # ========================================================================
    
    def log_session_created(self, session: WizardSession, component_count: int, mode: ConnectionMode):
        """Log new session creation"""
        self.logger.info(
            f"🧙 SESSION CREATED - ID: {session.session_id[:8]}... | "
            f"Mode: {mode.value} | Components: {component_count} | "
            f"Created: {session.created_at.strftime('%H:%M:%S')}"
        )
        
        if self.debug_mode:
            self.logger.debug(f"Full session data: {self._sanitize_data(session.model_dump())}")
    
    def log_session_timeout(self, session_id: str, duration: float):
        """Log session timeout"""
        self.logger.warning(
            f"⏰ SESSION TIMEOUT - ID: {session_id[:8]}... | "
            f"Duration: {self._format_duration(duration)}"
        )
    
    def log_session_cleanup(self, session_id: str, duration: float, connections_count: int):
        """Log session cleanup"""
        self.logger.info(
            f"🧹 SESSION CLEANUP - ID: {session_id[:8]}... | "
            f"Duration: {self._format_duration(duration)} | "
            f"Connections: {connections_count}"
        )
    
    # ========================================================================
    # Natural Language Processing Logging
    # ========================================================================
    
    def log_nl_request(self, session_id: str, request: str, response_time: float, success: bool, result: Any = None):
        """Log natural language parsing requests and results"""
        status = "✅ SUCCESS" if success else "❌ FAILED"
        
        self.logger.info(
            f"💬 NL PARSE {status} - ID: {session_id[:8]}... | "
            f"Time: {self._format_duration(response_time)} | "
            f"Request: '{request[:100]}{'...' if len(request) > 100 else ''}'"
        )
        
        if self.debug_mode:
            self.logger.debug(f"NL Request full text: {self._sanitize_data(request)}")
            if result:
                self.logger.debug(f"NL Parse result: {self._sanitize_data(result)}")
    
    def log_nl_fallback(self, session_id: str, reason: str):
        """Log natural language fallback to hardcoded parsing"""
        self.logger.warning(
            f"🔄 NL FALLBACK - ID: {session_id[:8]}... | "
            f"Reason: {reason}"
        )
    
    # ========================================================================
    # Connection Management Logging
    # ========================================================================
    
    def log_connection_added(self, session_id: str, connection: Connection, source: str = "manual"):
        """Log connection addition"""
        self.logger.info(
            f"🔗 CONNECTION ADDED - ID: {session_id[:8]}... | "
            f"From: {connection.from_pin.component_ref}:{connection.from_pin.pin_number} | "
            f"To: {connection.to_pin.component_ref}:{connection.to_pin.pin_number} | "
            f"Type: {connection.connection_type.value} | Source: {source}"
        )
        
        if self.debug_mode:
            self.logger.debug(f"Connection details: {self._sanitize_data(connection.model_dump())}")
    
    def log_connection_removed(self, session_id: str, connection_id: str, reason: str = "user_request"):
        """Log connection removal"""
        self.logger.info(
            f"❌ CONNECTION REMOVED - ID: {session_id[:8]}... | "
            f"Connection: {connection_id} | Reason: {reason}"
        )
    
    def log_connection_modified(self, session_id: str, connection_id: str, changes: Dict[str, Any]):
        """Log connection modification"""
        change_summary = ", ".join([f"{k}:{v}" for k, v in changes.items()])
        self.logger.info(
            f"🔄 CONNECTION MODIFIED - ID: {session_id[:8]}... | "
            f"Connection: {connection_id} | Changes: {change_summary}"
        )
    
    # ========================================================================
    # AI Suggestion Logging
    # ========================================================================
    
    def log_ai_suggestion_generation(self, session_id: str, component_count: int, 
                                   suggestions: List[ConnectionSuggestion], response_time: float):
        """Log AI suggestion generation performance and results"""
        high_confidence = len([s for s in suggestions if hasattr(s, 'confidence') and s.confidence and s.confidence > 0.8])
        
        self.logger.info(
            f"🤖 AI SUGGESTIONS - ID: {session_id[:8]}... | "
            f"Components: {component_count} | Suggestions: {len(suggestions)} | "
            f"High-confidence: {high_confidence} | Time: {self._format_duration(response_time)}"
        )
        
        if self.debug_mode and suggestions:
            for i, suggestion in enumerate(suggestions[:5]):  # Log first 5 suggestions
                self.logger.debug(f"AI Suggestion {i+1}: {self._sanitize_data(suggestion.model_dump())}")
    
    def log_ai_suggestion_applied(self, session_id: str, suggestion_id: str, confidence: float):
        """Log AI suggestion application"""
        self.logger.info(
            f"✅ AI SUGGESTION APPLIED - ID: {session_id[:8]}... | "
            f"Suggestion: {suggestion_id} | Confidence: {confidence:.2f}"
        )
    
    def log_ai_suggestion_rejected(self, session_id: str, suggestion_id: str, reason: str):
        """Log AI suggestion rejection"""
        self.logger.info(
            f"❌ AI SUGGESTION REJECTED - ID: {session_id[:8]}... | "
            f"Suggestion: {suggestion_id} | Reason: {reason}"
        )
    
    def log_ai_service_failure(self, session_id: str, error: str, fallback_used: bool):
        """Log AI service failures and fallback usage"""
        fallback_msg = "Fallback used" if fallback_used else "No fallback available"
        self.logger.error(
            f"💥 AI SERVICE FAILURE - ID: {session_id[:8]}... | "
            f"Error: {error} | {fallback_msg}"
        )
    
    # ========================================================================
    # Validation Logging
    # ========================================================================
    
    def log_validation_result(self, session_id: str, result: ValidationResult, duration: float):
        """Log validation outcomes with error and warning counts"""
        status = "✅ PASSED" if result.is_valid else "❌ FAILED"
        error_count = len([issue for issue in result.issues if issue.status == ValidationStatus.ERROR])
        warning_count = len([issue for issue in result.issues if issue.status == ValidationStatus.WARNING])
        
        self.logger.info(
            f"🔍 VALIDATION {status} - ID: {session_id[:8]}... | "
            f"Errors: {error_count} | Warnings: {warning_count} | "
            f"Time: {self._format_duration(duration)}"
        )
        
        # Log each error and warning
        for issue in result.issues:
            level = logging.ERROR if issue.status == ValidationStatus.ERROR else logging.WARNING
            self.logger.log(level, f"   {issue.status.value.upper()}: {issue.description}")
        
        if self.debug_mode:
            self.logger.debug(f"Full validation result: {self._sanitize_data(result.model_dump())}")
    
    def log_validation_rule_triggered(self, session_id: str, rule_name: str, details: str):
        """Log specific validation rule triggers"""
        self.logger.debug(
            f"⚖️ VALIDATION RULE - ID: {session_id[:8]}... | "
            f"Rule: {rule_name} | Details: {details}"
        )
    
    # ========================================================================
    # Session Finalization Logging
    # ========================================================================
    
    def log_finalization(self, session_id: str, statistics: Dict[str, Any], duration: float):
        """Log session finalization with comprehensive statistics"""
        self.logger.info(
            f"🏁 SESSION FINALIZED - ID: {session_id[:8]}... | "
            f"Duration: {self._format_duration(duration)} | "
            f"Connections: {statistics.get('total_connections', 0)} | "
            f"Components: {statistics.get('component_count', 0)}"
        )
        
        # Log detailed statistics
        for key, value in statistics.items():
            self.logger.info(f"   📊 {key}: {value}")
        
        if self.debug_mode:
            self.logger.debug(f"Finalization statistics: {self._sanitize_data(statistics)}")
    
    def log_integration_bridge_usage(self, session_id: str, components: int, connections: int, 
                                   conversion_time: float, success: bool):
        """Log integration bridge usage for schematic generation"""
        status = "✅ SUCCESS" if success else "❌ FAILED"
        self.logger.info(
            f"🌉 INTEGRATION BRIDGE {status} - ID: {session_id[:8]}... | "
            f"Components: {components} | Connections: {connections} | "
            f"Time: {self._format_duration(conversion_time)}"
        )
    
    # ========================================================================
    # Error and Performance Logging
    # ========================================================================
    
    def log_error(self, operation: str, error: Exception, session_id: Optional[str] = None, 
                  context: Optional[Dict[str, Any]] = None, include_traceback: bool = True):
        """Comprehensive error logging with context and stack traces"""
        session_info = f"ID: {session_id[:8]}..." if session_id else "No session"
        
        self.logger.error(
            f"💥 ERROR in {operation} - {session_info} | "
            f"Error: {type(error).__name__}: {str(error)}"
        )
        
        if context:
            self.logger.error(f"   Context: {self._sanitize_data(context)}")
        
        if include_traceback:
            self.logger.error(f"   Traceback:\n{traceback.format_exc()}")
    
    def log_performance_warning(self, operation: str, duration: float, threshold: float, 
                              session_id: Optional[str] = None):
        """Log performance warnings for slow operations"""
        session_info = f"ID: {session_id[:8]}..." if session_id else "No session"
        self.logger.warning(
            f"🐌 SLOW OPERATION - {operation} | {session_info} | "
            f"Duration: {self._format_duration(duration)} | "
            f"Threshold: {self._format_duration(threshold)}"
        )
    
    def log_memory_usage(self, operation: str, memory_mb: float, session_id: Optional[str] = None):
        """Log memory usage for monitoring"""
        session_info = f"ID: {session_id[:8]}..." if session_id else "No session"
        self.logger.debug(
            f"💾 MEMORY USAGE - {operation} | {session_info} | "
            f"Memory: {memory_mb:.1f}MB"
        )
    
    # ========================================================================
    # System Health Logging
    # ========================================================================
    
    def log_system_startup(self, config: Dict[str, Any]):
        """Log system startup with configuration"""
        self.logger.info("🚀 CONNECTION WIZARD SYSTEM STARTUP")
        for key, value in config.items():
            self.logger.info(f"   Config: {key} = {self._sanitize_data(value)}")
    
    def log_service_health_check(self, service: str, healthy: bool, response_time: float, details: str = ""):
        """Log service health check results"""
        status = "✅ HEALTHY" if healthy else "❌ UNHEALTHY"
        self.logger.info(
            f"🏥 HEALTH CHECK {status} - Service: {service} | "
            f"Time: {self._format_duration(response_time)}"
        )
        if details:
            self.logger.info(f"   Details: {details}")
    
    def log_alert(self, alert_type: str, message: str, severity: str = "warning"):
        """Log monitoring alerts"""
        severity_emoji = {"info": "ℹ️", "warning": "⚠️", "error": "🚨", "critical": "💀"}
        emoji = severity_emoji.get(severity.lower(), "📢")
        
        log_level = {
            "info": logging.INFO,
            "warning": logging.WARNING, 
            "error": logging.ERROR,
            "critical": logging.CRITICAL
        }.get(severity.lower(), logging.WARNING)
        
        self.logger.log(log_level, f"{emoji} ALERT [{alert_type.upper()}]: {message}")


# ============================================================================
# Wizard Metrics Class
# ============================================================================

class WizardMetrics:
    """
    Comprehensive metrics collection and analysis for Connection Wizard
    
    Tracks performance, usage patterns, and system health across all
    wizard operations with detailed analytics capabilities.
    """
    
    def __init__(self, logger: WizardLogger):
        """Initialize metrics collection"""
        self.logger = logger
        self.start_time = datetime.now()
        self.lock = threading.Lock()
        
        # Session tracking
        self.sessions: Dict[str, SessionMetrics] = {}
        self.completed_sessions: List[SessionMetrics] = []
        
        # Global metrics
        self.total_sessions = 0
        self.ai_performance = AIPerformanceMetrics()
        self.validation_metrics = ValidationMetrics()
        
        # Usage patterns
        self.mode_usage = Counter()
        self.connection_categories = Counter()
        self.error_patterns = Counter()
        self.user_patterns = defaultdict(list)
        
        # Performance tracking
        self.operation_times: Dict[str, List[float]] = defaultdict(list)
        self.memory_usage: List[float] = []
        
        self.logger.log_system_startup({"metrics_start_time": self.start_time.isoformat()})
    
    # ========================================================================
    # Session Metrics
    # ========================================================================
    
    def track_session_start(self, session_id: str, mode: ConnectionMode, component_count: int) -> SessionMetrics:
        """Start tracking a new session"""
        with self.lock:
            self.total_sessions += 1
            self.mode_usage[mode.value] += 1
            
            session_metrics = SessionMetrics(
                session_id=session_id,
                mode=mode.value,
                start_time=datetime.now(),
                component_count=component_count
            )
            
            self.sessions[session_id] = session_metrics
            return session_metrics
    
    def track_session_end(self, session_id: str, finalized: bool = True):
        """End session tracking and move to completed sessions"""
        with self.lock:
            if session_id in self.sessions:
                session = self.sessions[session_id]
                session.end_time = datetime.now()
                session.finalized = finalized
                
                # Move to completed sessions
                self.completed_sessions.append(session)
                del self.sessions[session_id]
                
                # Log session completion
                self.logger.logger.info(
                    f"📊 SESSION METRICS - ID: {session_id[:8]}... | "
                    f"Duration: {self.logger._format_duration(session.duration_seconds)} | "
                    f"Connections: {session.connections_added} | "
                    f"AI Suggestions: {session.ai_suggestions_generated}"
                )
    
    def update_session_metric(self, session_id: str, metric: str, value: Union[int, float, bool] = 1):
        """Update a specific session metric"""
        with self.lock:
            if session_id in self.sessions:
                session = self.sessions[session_id]
                if hasattr(session, metric):
                    current = getattr(session, metric)
                    if isinstance(current, (int, float)):
                        setattr(session, metric, current + value)
                    else:
                        setattr(session, metric, value)
    
    # ========================================================================
    # AI Performance Metrics
    # ========================================================================
    
    def track_ai_request(self, session_id: str, success: bool, response_time: float, 
                        suggestion_count: int = 0, high_confidence_count: int = 0):
        """Track AI request performance"""
        with self.lock:
            self.ai_performance.update_request(success, response_time, suggestion_count, high_confidence_count)
            self.update_session_metric(session_id, 'ai_suggestions_generated', suggestion_count)
            self.operation_times['ai_request'].append(response_time)
    
    def track_ai_suggestion_applied(self, session_id: str):
        """Track applied AI suggestions"""
        with self.lock:
            self.ai_performance.applied_suggestions += 1
            self.update_session_metric(session_id, 'ai_suggestions_applied')
    
    # ========================================================================
    # Validation Metrics
    # ========================================================================
    
    def track_validation(self, session_id: str, result: ValidationResult, duration: float):
        """Track validation performance and results"""
        with self.lock:
            self.validation_metrics.validation_runs += 1
            self.update_session_metric(session_id, 'validation_runs')
            self.operation_times['validation'].append(duration)
            
            if result.is_valid:
                self.validation_metrics.passed_validations += 1
            else:
                self.validation_metrics.failed_validations += 1
            
            # Track errors and warnings
            for issue in result.issues:
                if issue.status == ValidationStatus.ERROR:
                    self.validation_metrics.total_errors += 1
                    self.update_session_metric(session_id, 'validation_errors')
                    # Categorize error types
                    if hasattr(issue, 'category'):
                        self.validation_metrics.error_categories[issue.category] += 1
                elif issue.status == ValidationStatus.WARNING:
                    self.validation_metrics.total_warnings += 1
                    self.update_session_metric(session_id, 'validation_warnings')
    
    # ========================================================================
    # Usage Pattern Analysis
    # ========================================================================
    
    def track_connection_pattern(self, connection: Connection):
        """Track connection patterns for analysis"""
        with self.lock:
            self.connection_categories[connection.category.value] += 1
    
    def track_user_behavior(self, session_id: str, action: str, details: Dict[str, Any] = None):
        """Track user behavior patterns"""
        with self.lock:
            behavior_entry = {
                'timestamp': datetime.now().isoformat(),
                'action': action,
                'details': details or {}
            }
            self.user_patterns[session_id].append(behavior_entry)
    
    def track_error_pattern(self, error_type: str, operation: str):
        """Track error patterns for analysis"""
        with self.lock:
            pattern_key = f"{operation}:{error_type}"
            self.error_patterns[pattern_key] += 1
    
    # ========================================================================
    # Performance Monitoring
    # ========================================================================
    
    def track_operation_time(self, operation: str, duration: float):
        """Track operation performance"""
        with self.lock:
            self.operation_times[operation].append(duration)
    
    def track_memory_usage(self, memory_mb: float):
        """Track memory usage"""
        with self.lock:
            self.memory_usage.append(memory_mb)
            # Keep only recent memory measurements (last 1000)
            if len(self.memory_usage) > 1000:
                self.memory_usage = self.memory_usage[-1000:]
    
    # ========================================================================
    # Metrics Analysis and Reporting
    # ========================================================================
    
    def get_session_statistics(self) -> Dict[str, Any]:
        """Get comprehensive session statistics"""
        with self.lock:
            completed = self.completed_sessions
            active = list(self.sessions.values())
            
            if not completed:
                return {"message": "No completed sessions yet"}
            
            # Calculate averages
            avg_duration = sum(s.duration_seconds for s in completed) / len(completed)
            avg_connections = sum(s.connections_added for s in completed) / len(completed)
            avg_components = sum(s.component_count for s in completed) / len(completed)
            
            # Calculate success rates
            finalized_sessions = sum(1 for s in completed if s.finalized)
            finalization_rate = finalized_sessions / len(completed) if completed else 0
            
            return {
                'total_sessions': self.total_sessions,
                'completed_sessions': len(completed),
                'active_sessions': len(active),
                'average_duration_seconds': avg_duration,
                'average_connections_per_session': avg_connections,
                'average_components_per_session': avg_components,
                'finalization_rate': finalization_rate,
                'mode_distribution': dict(self.mode_usage),
                'uptime_hours': (datetime.now() - self.start_time).total_seconds() / 3600
            }
    
    def get_ai_performance_stats(self) -> Dict[str, Any]:
        """Get AI performance statistics"""
        with self.lock:
            perf = self.ai_performance
            success_rate = perf.successful_requests / perf.request_count if perf.request_count > 0 else 0
            application_rate = perf.applied_suggestions / perf.suggestions_generated if perf.suggestions_generated > 0 else 0
            
            return {
                'total_requests': perf.request_count,
                'success_rate': success_rate,
                'average_response_time_seconds': perf.average_response_time,
                'total_suggestions_generated': perf.suggestions_generated,
                'high_confidence_suggestions': perf.high_confidence_suggestions,
                'applied_suggestions': perf.applied_suggestions,
                'application_rate': application_rate
            }
    
    def get_validation_stats(self) -> Dict[str, Any]:
        """Get validation performance statistics"""
        with self.lock:
            val = self.validation_metrics
            pass_rate = val.passed_validations / val.validation_runs if val.validation_runs > 0 else 0
            avg_errors_per_run = val.total_errors / val.validation_runs if val.validation_runs > 0 else 0
            
            return {
                'total_validation_runs': val.validation_runs,
                'pass_rate': pass_rate,
                'total_errors': val.total_errors,
                'total_warnings': val.total_warnings,
                'average_errors_per_run': avg_errors_per_run,
                'error_categories': dict(val.error_categories)
            }
    
    def get_performance_stats(self) -> Dict[str, Any]:
        """Get system performance statistics"""
        with self.lock:
            stats = {}
            
            # Calculate operation time statistics
            for operation, times in self.operation_times.items():
                if times:
                    stats[f'{operation}_avg_time'] = sum(times) / len(times)
                    stats[f'{operation}_max_time'] = max(times)
                    stats[f'{operation}_min_time'] = min(times)
                    stats[f'{operation}_count'] = len(times)
            
            # Memory statistics
            if self.memory_usage:
                stats['avg_memory_mb'] = sum(self.memory_usage) / len(self.memory_usage)
                stats['max_memory_mb'] = max(self.memory_usage)
                stats['current_memory_mb'] = self.memory_usage[-1] if self.memory_usage else 0
            
            return stats
    
    def export_metrics(self, include_raw_data: bool = False) -> Dict[str, Any]:
        """Export comprehensive metrics report"""
        report = {
            'export_timestamp': datetime.now().isoformat(),
            'system_uptime_hours': (datetime.now() - self.start_time).total_seconds() / 3600,
            'session_statistics': self.get_session_statistics(),
            'ai_performance': self.get_ai_performance_stats(),
            'validation_statistics': self.get_validation_stats(),
            'performance_statistics': self.get_performance_stats(),
            'usage_patterns': {
                'connection_categories': dict(self.connection_categories),
                'error_patterns': dict(self.error_patterns)
            }
        }
        
        if include_raw_data:
            with self.lock:
                report['raw_data'] = {
                    'completed_sessions': [s.model_dump() if hasattr(s, 'model_dump') else s for s in self.completed_sessions[-100:]],  # Last 100
                    'active_sessions': [s.model_dump() if hasattr(s, 'model_dump') else s for s in self.sessions.values()],
                    'recent_operation_times': {
                        op: times[-50:] for op, times in self.operation_times.items()  # Last 50 per operation
                    }
                }
        
        return report
    
    def generate_daily_summary(self, date: Optional[datetime] = None) -> Dict[str, Any]:
        """Generate daily summary report"""
        if date is None:
            date = datetime.now()
        
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = start_of_day + timedelta(days=1)
        
        with self.lock:
            # Filter sessions from the specified day
            daily_sessions = [
                s for s in self.completed_sessions 
                if start_of_day <= s.start_time < end_of_day
            ]
            
            if not daily_sessions:
                return {'date': date.strftime('%Y-%m-%d'), 'message': 'No sessions found for this date'}
            
            # Calculate daily statistics
            total_duration = sum(s.duration_seconds for s in daily_sessions)
            total_connections = sum(s.connections_added for s in daily_sessions)
            total_ai_suggestions = sum(s.ai_suggestions_generated for s in daily_sessions)
            
            return {
                'date': date.strftime('%Y-%m-%d'),
                'total_sessions': len(daily_sessions),
                'total_duration_hours': total_duration / 3600,
                'total_connections_created': total_connections,
                'total_ai_suggestions': total_ai_suggestions,
                'average_session_duration_minutes': (total_duration / len(daily_sessions)) / 60,
                'modes_used': Counter(s.mode for s in daily_sessions),
                'finalization_rate': sum(1 for s in daily_sessions if s.finalized) / len(daily_sessions)
            }
    
    # ========================================================================
    # Monitoring and Alerts
    # ========================================================================
    
    def check_performance_alerts(self) -> List[Dict[str, Any]]:
        """Check for performance issues and generate alerts"""
        alerts = []
        
        with self.lock:
            # Check AI performance
            if self.ai_performance.request_count > 10:
                success_rate = self.ai_performance.successful_requests / self.ai_performance.request_count
                if success_rate < 0.8:
                    alerts.append({
                        'type': 'ai_performance',
                        'severity': 'warning',
                        'message': f'AI success rate low: {success_rate:.1%}',
                        'data': {'success_rate': success_rate}
                    })
            
            # Check validation failure rate
            if self.validation_metrics.validation_runs > 10:
                pass_rate = self.validation_metrics.passed_validations / self.validation_metrics.validation_runs
                if pass_rate < 0.7:
                    alerts.append({
                        'type': 'validation_performance',
                        'severity': 'warning',
                        'message': f'Validation pass rate low: {pass_rate:.1%}',
                        'data': {'pass_rate': pass_rate}
                    })
            
            # Check for slow operations
            for operation, times in self.operation_times.items():
                if len(times) > 5:
                    avg_time = sum(times[-10:]) / len(times[-10:])  # Last 10 operations
                    if avg_time > 30:  # 30 seconds threshold
                        alerts.append({
                            'type': 'slow_operation',
                            'severity': 'warning',
                            'message': f'Slow operation detected: {operation} ({avg_time:.1f}s avg)',
                            'data': {'operation': operation, 'avg_time': avg_time}
                        })
            
            # Check memory usage
            if self.memory_usage:
                current_memory = self.memory_usage[-1]
                if current_memory > 500:  # 500MB threshold
                    alerts.append({
                        'type': 'high_memory',
                        'severity': 'warning',
                        'message': f'High memory usage: {current_memory:.1f}MB',
                        'data': {'memory_mb': current_memory}
                    })
        
        # Log alerts
        for alert in alerts:
            self.logger.log_alert(alert['type'], alert['message'], alert['severity'])
        
        return alerts


# ============================================================================
# Global Logger Instance
# ============================================================================

# Global logger instance for easy access across the wizard system
_wizard_logger: Optional[WizardLogger] = None
_wizard_metrics: Optional[WizardMetrics] = None


def get_wizard_logger(debug_mode: bool = False) -> WizardLogger:
    """Get or create global wizard logger instance"""
    global _wizard_logger
    
    if _wizard_logger is None:
        _wizard_logger = WizardLogger(debug_mode=debug_mode)
    
    return _wizard_logger


def get_wizard_metrics() -> WizardMetrics:
    """Get or create global wizard metrics instance"""
    global _wizard_metrics, _wizard_logger
    
    if _wizard_metrics is None:
        if _wizard_logger is None:
            _wizard_logger = get_wizard_logger()
        _wizard_metrics = WizardMetrics(_wizard_logger)
    
    return _wizard_metrics


def reset_logging_system():
    """Reset logging system (useful for testing)"""
    global _wizard_logger, _wizard_metrics
    _wizard_logger = None
    _wizard_metrics = None


# ============================================================================
# Utility Functions
# ============================================================================

def log_operation_time(operation_name: str):
    """Decorator to automatically log operation timing"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                
                logger = get_wizard_logger()
                metrics = get_wizard_metrics()
                
                logger.logger.debug(f"⏱️ {operation_name} completed in {logger._format_duration(duration)}")
                metrics.track_operation_time(operation_name, duration)
                
                # Check for slow operations
                if duration > 10:  # 10 second threshold
                    logger.log_performance_warning(operation_name, duration, 10.0)
                
                return result
            except Exception as e:
                duration = time.time() - start_time
                logger = get_wizard_logger()
                logger.log_error(operation_name, e, include_traceback=True)
                raise
        return wrapper
    return decorator


def sanitize_for_logging(data: Any) -> Any:
    """Utility function to sanitize data for logging"""
    logger = get_wizard_logger()
    return logger._sanitize_data(data)


if __name__ == "__main__":
    # Test the logging system
    logger = get_wizard_logger(debug_mode=True)
    metrics = get_wizard_metrics()
    
    logger.logger.info("Connection Wizard Logging System Test")
    
    # Test metrics export
    report = metrics.export_metrics()
    print(json.dumps(report, indent=2))