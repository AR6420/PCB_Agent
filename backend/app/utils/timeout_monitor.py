#!/usr/bin/env python3
"""
Timeout monitoring utility for AI generation in PCB Agent v2.
Tracks LLM processing time, logs slow requests, provides timeout warnings,
and helps optimize timeout settings for AI generation workflows.
"""

import time
import logging
import json
import threading
from typing import Dict, List, Optional, Callable, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from pathlib import Path
from contextlib import contextmanager
from collections import defaultdict, deque

logger = logging.getLogger(__name__)

@dataclass
class TimeoutEvent:
    """Represents a timeout or performance event."""
    event_id: str
    operation: str
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    timeout_seconds: float = 0.0
    timed_out: bool = False
    success: bool = False
    warning_threshold: float = 0.0
    slow_request: bool = False
    metadata: Dict[str, Any] = None
    error_message: Optional[str] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
    
    def finish(self, success: bool = True, error_message: Optional[str] = None):
        """Mark the event as finished."""
        self.end_time = datetime.now()
        self.duration_seconds = (self.end_time - self.start_time).total_seconds()
        self.success = success
        self.error_message = error_message
        self.timed_out = self.duration_seconds >= self.timeout_seconds
        self.slow_request = self.duration_seconds >= self.warning_threshold
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        # Convert datetime objects to ISO format
        data['start_time'] = self.start_time.isoformat() if self.start_time else None
        data['end_time'] = self.end_time.isoformat() if self.end_time else None
        return data


class TimeoutMonitor:
    """Monitor and track timeout events for AI generation operations."""
    
    def __init__(self, 
                 log_file: Optional[str] = None,
                 max_events: int = 1000,
                 warning_callback: Optional[Callable[[TimeoutEvent], None]] = None):
        """
        Initialize timeout monitor.
        
        Args:
            log_file: Optional log file path for persistent storage
            max_events: Maximum number of events to keep in memory
            warning_callback: Optional callback for timeout warnings
        """
        self.log_file = Path(log_file) if log_file else None
        self.max_events = max_events
        self.warning_callback = warning_callback
        
        # Event storage
        self.events: deque[TimeoutEvent] = deque(maxlen=max_events)
        self.active_events: Dict[str, TimeoutEvent] = {}
        
        # Statistics
        self.stats = {
            'total_operations': 0,
            'successful_operations': 0,
            'timed_out_operations': 0,
            'slow_operations': 0,
            'error_operations': 0,
            'average_duration': 0.0,
            'longest_duration': 0.0,
            'shortest_duration': float('inf')
        }
        
        # Performance tracking by operation type
        self.operation_stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            'count': 0,
            'successes': 0,
            'timeouts': 0,
            'errors': 0,
            'total_duration': 0.0,
            'avg_duration': 0.0,
            'max_duration': 0.0,
            'min_duration': float('inf')
        })
        
        # Thread safety
        self.lock = threading.RLock()
        
        logger.info(f"TimeoutMonitor initialized with max_events={max_events}")
        if self.log_file:
            logger.info(f"Logging to file: {self.log_file}")
    
    def start_operation(self, 
                       operation: str,
                       timeout_seconds: float,
                       warning_threshold: Optional[float] = None,
                       metadata: Optional[Dict[str, Any]] = None) -> str:
        """
        Start monitoring an operation.
        
        Args:
            operation: Name/type of the operation
            timeout_seconds: Configured timeout for the operation
            warning_threshold: Threshold for slow request warnings (default: 80% of timeout)
            metadata: Additional metadata to track
            
        Returns:
            Event ID for tracking this operation
        """
        if warning_threshold is None:
            warning_threshold = timeout_seconds * 0.8  # 80% of timeout
        
        event_id = f"{operation}_{int(time.time() * 1000)}"
        
        event = TimeoutEvent(
            event_id=event_id,
            operation=operation,
            start_time=datetime.now(),
            timeout_seconds=timeout_seconds,
            warning_threshold=warning_threshold,
            metadata=metadata or {}
        )
        
        with self.lock:
            self.active_events[event_id] = event
        
        logger.debug(f"Started monitoring operation '{operation}' (ID: {event_id}, timeout: {timeout_seconds}s)")
        return event_id
    
    def finish_operation(self, 
                        event_id: str,
                        success: bool = True,
                        error_message: Optional[str] = None,
                        additional_metadata: Optional[Dict[str, Any]] = None) -> Optional[TimeoutEvent]:
        """
        Finish monitoring an operation.
        
        Args:
            event_id: Event ID from start_operation
            success: Whether the operation succeeded
            error_message: Error message if operation failed
            additional_metadata: Additional metadata to add
            
        Returns:
            The completed TimeoutEvent or None if not found
        """
        with self.lock:
            event = self.active_events.pop(event_id, None)
            
            if event is None:
                logger.warning(f"Attempted to finish unknown operation: {event_id}")
                return None
            
            # Add additional metadata
            if additional_metadata:
                event.metadata.update(additional_metadata)
            
            # Finish the event
            event.finish(success=success, error_message=error_message)
            
            # Store in history
            self.events.append(event)
            
            # Update statistics
            self._update_stats(event)
            
            # Check for warnings/timeouts
            self._check_warnings(event)
            
            # Log to file if configured
            if self.log_file:
                self._log_to_file(event)
            
            logger.debug(f"Finished monitoring operation '{event.operation}' "
                        f"(ID: {event_id}, duration: {event.duration_seconds:.2f}s, "
                        f"success: {success})")
            
            return event
    
    @contextmanager
    def monitor_operation(self,
                         operation: str,
                         timeout_seconds: float,
                         warning_threshold: Optional[float] = None,
                         metadata: Optional[Dict[str, Any]] = None):
        """
        Context manager for monitoring an operation.
        
        Usage:
            with monitor.monitor_operation("llm_generation", 300) as event_id:
                # Perform operation
                result = some_long_operation()
        """
        event_id = self.start_operation(operation, timeout_seconds, warning_threshold, metadata)
        error_message = None
        success = True
        
        try:
            yield event_id
        except Exception as e:
            success = False
            error_message = str(e)
            raise
        finally:
            self.finish_operation(event_id, success=success, error_message=error_message)
    
    def _update_stats(self, event: TimeoutEvent):
        """Update global and operation-specific statistics."""
        if event.duration_seconds is None:
            return
        
        # Global stats
        self.stats['total_operations'] += 1
        
        if event.success:
            self.stats['successful_operations'] += 1
        else:
            self.stats['error_operations'] += 1
        
        if event.timed_out:
            self.stats['timed_out_operations'] += 1
        
        if event.slow_request:
            self.stats['slow_operations'] += 1
        
        # Duration stats
        duration = event.duration_seconds
        
        # Update average
        total_ops = self.stats['total_operations']
        prev_avg = self.stats['average_duration']
        self.stats['average_duration'] = (prev_avg * (total_ops - 1) + duration) / total_ops
        
        # Update min/max
        self.stats['longest_duration'] = max(self.stats['longest_duration'], duration)
        self.stats['shortest_duration'] = min(self.stats['shortest_duration'], duration)
        
        # Operation-specific stats
        op_stats = self.operation_stats[event.operation]
        op_stats['count'] += 1
        op_stats['total_duration'] += duration
        op_stats['avg_duration'] = op_stats['total_duration'] / op_stats['count']
        op_stats['max_duration'] = max(op_stats['max_duration'], duration)
        op_stats['min_duration'] = min(op_stats['min_duration'], duration)
        
        if event.success:
            op_stats['successes'] += 1
        else:
            op_stats['errors'] += 1
        
        if event.timed_out:
            op_stats['timeouts'] += 1
    
    def _check_warnings(self, event: TimeoutEvent):
        """Check for warnings and call callback if configured."""
        if event.timed_out:
            logger.warning(f"Operation '{event.operation}' timed out after {event.duration_seconds:.2f}s "
                          f"(timeout: {event.timeout_seconds}s)")
        elif event.slow_request:
            logger.warning(f"Operation '{event.operation}' is running slowly: {event.duration_seconds:.2f}s "
                          f"(warning threshold: {event.warning_threshold:.2f}s)")
        
        if self.warning_callback and (event.timed_out or event.slow_request):
            try:
                self.warning_callback(event)
            except Exception as e:
                logger.error(f"Warning callback failed: {e}")
    
    def _log_to_file(self, event: TimeoutEvent):
        """Log event to file if configured."""
        if not self.log_file:
            return
        
        try:
            # Ensure directory exists
            self.log_file.parent.mkdir(parents=True, exist_ok=True)
            
            # Append event to log file
            with open(self.log_file, 'a') as f:
                json.dump(event.to_dict(), f)
                f.write('\n')
        except Exception as e:
            logger.error(f"Failed to log event to file: {e}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get comprehensive statistics."""
        with self.lock:
            stats = self.stats.copy()
            
            # Convert inf to None for JSON serialization
            if stats['shortest_duration'] == float('inf'):
                stats['shortest_duration'] = None
            
            # Add operation-specific stats
            op_stats = {}
            for operation, data in self.operation_stats.items():
                op_data = data.copy()
                if op_data['min_duration'] == float('inf'):
                    op_data['min_duration'] = None
                op_stats[operation] = op_data
            
            stats['operation_statistics'] = op_stats
            stats['active_operations'] = len(self.active_events)
            stats['total_events'] = len(self.events)
            
            return stats
    
    def get_recent_events(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent events."""
        with self.lock:
            recent = list(self.events)[-limit:]
            return [event.to_dict() for event in reversed(recent)]
    
    def get_slow_operations(self, min_duration: float = 60.0) -> List[Dict[str, Any]]:
        """Get operations that took longer than specified duration."""
        with self.lock:
            slow_ops = [
                event.to_dict() for event in self.events
                if event.duration_seconds and event.duration_seconds >= min_duration
            ]
            return sorted(slow_ops, key=lambda x: x['duration_seconds'], reverse=True)
    
    def get_timeout_events(self) -> List[Dict[str, Any]]:
        """Get events that timed out."""
        with self.lock:
            return [event.to_dict() for event in self.events if event.timed_out]
    
    def get_operation_summary(self, operation: str) -> Dict[str, Any]:
        """Get summary for specific operation type."""
        with self.lock:
            if operation not in self.operation_stats:
                return {'error': f'No data for operation: {operation}'}
            
            op_stats = self.operation_stats[operation].copy()
            if op_stats['min_duration'] == float('inf'):
                op_stats['min_duration'] = None
            
            # Add recent events for this operation
            recent_events = [
                event.to_dict() for event in self.events
                if event.operation == operation
            ][-10:]  # Last 10 events
            
            op_stats['recent_events'] = list(reversed(recent_events))
            
            return op_stats
    
    def reset_statistics(self):
        """Reset all statistics and clear events."""
        with self.lock:
            self.events.clear()
            self.stats = {
                'total_operations': 0,
                'successful_operations': 0,
                'timed_out_operations': 0,
                'slow_operations': 0,
                'error_operations': 0,
                'average_duration': 0.0,
                'longest_duration': 0.0,
                'shortest_duration': float('inf')
            }
            self.operation_stats.clear()
        
        logger.info("TimeoutMonitor statistics reset")
    
    def export_events(self, output_file: str, format: str = 'json') -> bool:
        """
        Export events to file.
        
        Args:
            output_file: Output file path
            format: Export format ('json' or 'csv')
            
        Returns:
            True if successful, False otherwise
        """
        try:
            output_path = Path(output_file)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with self.lock:
                events_data = [event.to_dict() for event in self.events]
            
            if format.lower() == 'json':
                with open(output_path, 'w') as f:
                    json.dump({
                        'metadata': {
                            'export_time': datetime.now().isoformat(),
                            'total_events': len(events_data),
                            'monitor_config': {
                                'max_events': self.max_events,
                                'log_file': str(self.log_file) if self.log_file else None
                            }
                        },
                        'statistics': self.get_statistics(),
                        'events': events_data
                    }, f, indent=2)
            
            elif format.lower() == 'csv':
                import csv
                
                if not events_data:
                    logger.warning("No events to export")
                    return False
                
                # Get all possible field names
                fieldnames = set()
                for event in events_data:
                    fieldnames.update(event.keys())
                    if event.get('metadata'):
                        for key in event['metadata'].keys():
                            fieldnames.add(f"metadata_{key}")
                
                fieldnames = sorted(fieldnames)
                
                with open(output_path, 'w', newline='') as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                    
                    for event in events_data:
                        row = event.copy()
                        # Flatten metadata
                        if row.get('metadata'):
                            for key, value in row['metadata'].items():
                                row[f"metadata_{key}"] = value
                            del row['metadata']
                        
                        writer.writerow(row)
            
            else:
                logger.error(f"Unsupported export format: {format}")
                return False
            
            logger.info(f"Exported {len(events_data)} events to {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to export events: {e}")
            return False
    
    def create_performance_report(self) -> Dict[str, Any]:
        """Create a comprehensive performance report."""
        stats = self.get_statistics()
        
        report = {
            'report_time': datetime.now().isoformat(),
            'summary': {
                'total_operations': stats['total_operations'],
                'success_rate': (stats['successful_operations'] / stats['total_operations'] * 100) 
                               if stats['total_operations'] > 0 else 0,
                'timeout_rate': (stats['timed_out_operations'] / stats['total_operations'] * 100)
                               if stats['total_operations'] > 0 else 0,
                'slow_request_rate': (stats['slow_operations'] / stats['total_operations'] * 100)
                                    if stats['total_operations'] > 0 else 0,
                'average_duration': stats['average_duration'],
                'longest_duration': stats['longest_duration'],
                'shortest_duration': stats['shortest_duration']
            },
            'operation_breakdown': stats['operation_statistics'],
            'recommendations': []
        }
        
        # Add recommendations based on statistics
        if report['summary']['timeout_rate'] > 5:
            report['recommendations'].append({
                'type': 'high_timeout_rate',
                'message': f"High timeout rate ({report['summary']['timeout_rate']:.1f}%). Consider increasing timeout limits.",
                'severity': 'high'
            })
        
        if report['summary']['slow_request_rate'] > 20:
            report['recommendations'].append({
                'type': 'high_slow_rate',
                'message': f"High slow request rate ({report['summary']['slow_request_rate']:.1f}%). Consider optimizing operations.",
                'severity': 'medium'
            })
        
        # Check individual operations
        for op_name, op_stats in stats['operation_statistics'].items():
            if op_stats['count'] > 0:
                op_timeout_rate = (op_stats['timeouts'] / op_stats['count'] * 100)
                if op_timeout_rate > 10:
                    report['recommendations'].append({
                        'type': 'operation_timeout',
                        'message': f"Operation '{op_name}' has high timeout rate ({op_timeout_rate:.1f}%)",
                        'operation': op_name,
                        'severity': 'high'
                    })
        
        return report


# Global instance for use across the application
timeout_monitor = TimeoutMonitor(
    log_file="logs/timeout_monitor.log",
    max_events=1000
)


# Convenience functions for easy integration
def start_monitoring(operation: str, timeout_seconds: float, **kwargs) -> str:
    """Start monitoring an operation."""
    return timeout_monitor.start_operation(operation, timeout_seconds, **kwargs)


def finish_monitoring(event_id: str, success: bool = True, **kwargs) -> Optional[TimeoutEvent]:
    """Finish monitoring an operation."""
    return timeout_monitor.finish_operation(event_id, success, **kwargs)


def monitor_operation(operation: str, timeout_seconds: float, **kwargs):
    """Context manager for monitoring an operation."""
    return timeout_monitor.monitor_operation(operation, timeout_seconds, **kwargs)


def get_timeout_statistics() -> Dict[str, Any]:
    """Get timeout monitoring statistics."""
    return timeout_monitor.get_statistics()


def create_timeout_report() -> Dict[str, Any]:
    """Create a timeout performance report."""
    return timeout_monitor.create_performance_report()


if __name__ == "__main__":
    # Example usage and testing
    import asyncio
    import random
    
    def test_timeout_monitor():
        """Test the timeout monitor with sample operations."""
        print("Testing TimeoutMonitor...")
        
        monitor = TimeoutMonitor(max_events=100)
        
        # Test normal operation
        with monitor.monitor_operation("test_operation", 30.0, metadata={"test": True}):
            time.sleep(random.uniform(1, 3))
            print("Normal operation completed")
        
        # Test slow operation
        with monitor.monitor_operation("slow_operation", 10.0, warning_threshold=5.0):
            time.sleep(8)  # Will trigger slow warning
            print("Slow operation completed")
        
        # Test timeout (simulated)
        event_id = monitor.start_operation("timeout_test", 5.0)
        time.sleep(7)  # Exceed timeout
        monitor.finish_operation(event_id, success=False, error_message="Simulated timeout")
        
        # Print statistics
        stats = monitor.get_statistics()
        print(f"\nStatistics:")
        print(f"Total operations: {stats['total_operations']}")
        print(f"Successful: {stats['successful_operations']}")
        print(f"Timeouts: {stats['timed_out_operations']}")
        print(f"Slow requests: {stats['slow_operations']}")
        print(f"Average duration: {stats['average_duration']:.2f}s")
        
        # Export results
        monitor.export_events("test_timeout_results.json")
        
        # Generate report
        report = monitor.create_performance_report()
        print(f"\nRecommendations: {len(report['recommendations'])}")
        for rec in report['recommendations']:
            print(f"  - {rec['message']} (Severity: {rec['severity']})")
    
    test_timeout_monitor()