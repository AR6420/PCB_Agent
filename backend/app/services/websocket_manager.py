"""
WebSocket Manager for Real-time Routing Progress Updates

This service provides comprehensive WebSocket management for real-time communication
between the backend routing engine and frontend clients including:
- Connection lifecycle management
- Real-time routing progress updates
- Multi-client broadcast capabilities
- Event-driven update system
- Connection health monitoring
- Message queuing and delivery guarantees
- Performance metrics and analytics
"""

import asyncio
import json
import logging
import time
from typing import Dict, List, Optional, Set, Any, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, asdict
from enum import Enum
from collections import defaultdict, deque

from fastapi import WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from ..models.routing import RoutingJob, RoutingStatus, RoutingProgress, RoutingMetrics

logger = logging.getLogger(__name__)


class MessageType(str, Enum):
    """WebSocket message types"""
    ROUTING_PROGRESS = "routing_progress"
    ROUTING_COMPLETE = "routing_complete"
    ROUTING_FAILED = "routing_failed"
    ROUTING_CANCELLED = "routing_cancelled"
    CONNECTION_ACK = "connection_ack"
    HEARTBEAT = "heartbeat"
    ERROR = "error"
    OPTIMIZATION_UPDATE = "optimization_update"
    BATCH_UPDATE = "batch_update"
    ANALYTICS_UPDATE = "analytics_update"


class Priority(int, Enum):
    """Message priority levels"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class WebSocketMessage:
    """WebSocket message structure"""
    type: MessageType
    data: Dict[str, Any]
    timestamp: float
    priority: Priority = Priority.NORMAL
    retry_count: int = 0
    max_retries: int = 3
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert message to dictionary for JSON serialization"""
        return {
            "type": self.type.value,
            "data": self.data,
            "timestamp": self.timestamp,
            "priority": self.priority.value
        }


@dataclass
class ConnectionInfo:
    """Information about a WebSocket connection"""
    websocket: WebSocket
    job_id: str
    client_id: str
    connected_at: datetime
    last_ping: datetime
    subscription_types: Set[MessageType]
    message_count: int = 0
    error_count: int = 0
    is_active: bool = True
    
    def update_activity(self):
        """Update last activity timestamp"""
        self.last_ping = datetime.now()
    
    def increment_message_count(self):
        """Increment message counter"""
        self.message_count += 1
    
    def increment_error_count(self):
        """Increment error counter"""
        self.error_count += 1


class ConnectionManager:
    """Manages individual WebSocket connections"""
    
    def __init__(self):
        self.connections: Dict[str, ConnectionInfo] = {}
        self.job_connections: Dict[str, Set[str]] = defaultdict(set)
        self.message_queues: Dict[str, deque] = defaultdict(deque)
        self.heartbeat_interval = 30  # seconds
        self.max_queue_size = 1000
        
    async def connect(self, websocket: WebSocket, job_id: str, client_id: str) -> bool:
        """Accept and register a new WebSocket connection"""
        try:
            await websocket.accept()
            
            connection_info = ConnectionInfo(
                websocket=websocket,
                job_id=job_id,
                client_id=client_id,
                connected_at=datetime.now(),
                last_ping=datetime.now(),
                subscription_types={MessageType.ROUTING_PROGRESS, MessageType.ROUTING_COMPLETE}
            )
            
            self.connections[client_id] = connection_info
            self.job_connections[job_id].add(client_id)
            
            # Send connection acknowledgment
            ack_message = WebSocketMessage(
                type=MessageType.CONNECTION_ACK,
                data={
                    "client_id": client_id,
                    "job_id": job_id,
                    "server_time": datetime.now().isoformat(),
                    "heartbeat_interval": self.heartbeat_interval
                },
                timestamp=time.time(),
                priority=Priority.HIGH
            )
            
            await self._send_message_to_connection(client_id, ack_message)
            
            logger.info(f"WebSocket connected: client_id={client_id}, job_id={job_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect WebSocket: {e}")
            return False
    
    async def disconnect(self, client_id: str):
        """Disconnect and clean up a WebSocket connection"""
        if client_id in self.connections:
            connection_info = self.connections[client_id]
            job_id = connection_info.job_id
            
            # Mark as inactive
            connection_info.is_active = False
            
            # Remove from job connections
            if job_id in self.job_connections:
                self.job_connections[job_id].discard(client_id)
                if not self.job_connections[job_id]:
                    del self.job_connections[job_id]
            
            # Clear message queue
            if client_id in self.message_queues:
                del self.message_queues[client_id]
            
            # Remove connection
            del self.connections[client_id]
            
            logger.info(f"WebSocket disconnected: client_id={client_id}, job_id={job_id}")
    
    async def send_to_job(self, job_id: str, message: WebSocketMessage):
        """Send message to all connections for a specific job"""
        if job_id not in self.job_connections:
            logger.debug(f"No connections found for job_id={job_id}")
            return
        
        client_ids = list(self.job_connections[job_id])
        tasks = []
        
        for client_id in client_ids:
            if client_id in self.connections:
                task = self._send_message_to_connection(client_id, message)
                tasks.append(task)
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    async def send_to_client(self, client_id: str, message: WebSocketMessage):
        """Send message to a specific client"""
        await self._send_message_to_connection(client_id, message)
    
    async def broadcast_to_all(self, message: WebSocketMessage, 
                              filter_types: Optional[Set[MessageType]] = None):
        """Broadcast message to all active connections"""
        tasks = []
        
        for client_id, connection_info in self.connections.items():
            if not connection_info.is_active:
                continue
                
            # Check if client is subscribed to this message type
            if (filter_types and 
                not any(msg_type in connection_info.subscription_types for msg_type in filter_types)):
                continue
            
            task = self._send_message_to_connection(client_id, message)
            tasks.append(task)
        
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
    
    async def _send_message_to_connection(self, client_id: str, message: WebSocketMessage):
        """Send message to a specific connection with error handling"""
        if client_id not in self.connections:
            return
        
        connection_info = self.connections[client_id]
        
        try:
            # Add to queue if connection is busy
            if len(self.message_queues[client_id]) >= self.max_queue_size:
                # Remove oldest message if queue is full
                self.message_queues[client_id].popleft()
                logger.warning(f"Message queue full for client {client_id}, dropping oldest message")
            
            self.message_queues[client_id].append(message)
            
            # Process queue
            await self._process_message_queue(client_id)
            
        except WebSocketDisconnect:
            logger.info(f"Client {client_id} disconnected during message send")
            await self.disconnect(client_id)
        except Exception as e:
            logger.error(f"Error sending message to client {client_id}: {e}")
            connection_info.increment_error_count()
            
            # Disconnect if too many errors
            if connection_info.error_count > 10:
                logger.warning(f"Too many errors for client {client_id}, disconnecting")
                await self.disconnect(client_id)
    
    async def _process_message_queue(self, client_id: str):
        """Process queued messages for a connection"""
        if client_id not in self.connections or client_id not in self.message_queues:
            return
        
        connection_info = self.connections[client_id]
        queue = self.message_queues[client_id]
        
        while queue and connection_info.is_active:
            message = queue.popleft()
            
            try:
                message_dict = message.to_dict()
                await connection_info.websocket.send_text(json.dumps(message_dict))
                connection_info.increment_message_count()
                connection_info.update_activity()
                
            except WebSocketDisconnect:
                logger.info(f"Client {client_id} disconnected during queue processing")
                await self.disconnect(client_id)
                break
            except Exception as e:
                logger.error(f"Error processing message queue for client {client_id}: {e}")
                message.retry_count += 1
                
                if message.retry_count < message.max_retries:
                    # Re-queue message for retry
                    queue.appendleft(message)
                    await asyncio.sleep(0.1)  # Brief delay before retry
                else:
                    logger.error(f"Max retries exceeded for message to client {client_id}")
                    connection_info.increment_error_count()
                break
    
    def get_connection_stats(self) -> Dict[str, Any]:
        """Get connection statistics"""
        total_connections = len(self.connections)
        active_connections = sum(1 for conn in self.connections.values() if conn.is_active)
        total_messages = sum(conn.message_count for conn in self.connections.values())
        total_errors = sum(conn.error_count for conn in self.connections.values())
        
        job_stats = {
            job_id: len(client_ids) 
            for job_id, client_ids in self.job_connections.items()
        }
        
        return {
            "total_connections": total_connections,
            "active_connections": active_connections,
            "total_messages_sent": total_messages,
            "total_errors": total_errors,
            "connections_per_job": job_stats,
            "average_queue_size": sum(len(queue) for queue in self.message_queues.values()) / max(1, len(self.message_queues))
        }
    
    async def cleanup_inactive_connections(self):
        """Clean up inactive connections"""
        timeout_threshold = datetime.now() - timedelta(seconds=self.heartbeat_interval * 3)
        inactive_clients = []
        
        for client_id, connection_info in self.connections.items():
            if connection_info.last_ping < timeout_threshold:
                inactive_clients.append(client_id)
        
        for client_id in inactive_clients:
            logger.info(f"Cleaning up inactive connection: {client_id}")
            await self.disconnect(client_id)


class ProgressTracker:
    """Tracks and formats routing progress for WebSocket updates"""
    
    def __init__(self):
        self.job_progress: Dict[str, Dict[str, Any]] = {}
        self.progress_history: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.max_history_size = 100
    
    def update_job_progress(self, job_id: str, progress_data: Dict[str, Any]):
        """Update progress for a job"""
        self.job_progress[job_id] = {
            **progress_data,
            "last_updated": datetime.now().isoformat(),
            "timestamp": time.time()
        }
        
        # Add to history
        self.progress_history[job_id].append(self.job_progress[job_id].copy())
        
        # Limit history size
        if len(self.progress_history[job_id]) > self.max_history_size:
            self.progress_history[job_id] = self.progress_history[job_id][-self.max_history_size:]
    
    def get_job_progress(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get current progress for a job"""
        return self.job_progress.get(job_id)
    
    def get_progress_history(self, job_id: str, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get progress history for a job"""
        history = self.progress_history.get(job_id, [])
        if limit:
            return history[-limit:]
        return history
    
    def clear_job_progress(self, job_id: str):
        """Clear progress data for completed job"""
        self.job_progress.pop(job_id, None)
        self.progress_history.pop(job_id, None)


class WebSocketManager:
    """Main WebSocket manager coordinating all real-time communication"""
    
    def __init__(self):
        self.connection_manager = ConnectionManager()
        self.progress_tracker = ProgressTracker()
        self.event_handlers: Dict[str, List[Callable]] = defaultdict(list)
        self.is_running = False
        self.background_tasks: Set[asyncio.Task] = set()
        
    async def start(self):
        """Start the WebSocket manager"""
        if self.is_running:
            return
        
        self.is_running = True
        logger.info("WebSocket manager started")
        
        # Start background tasks
        heartbeat_task = asyncio.create_task(self._heartbeat_loop())
        cleanup_task = asyncio.create_task(self._cleanup_loop())
        
        self.background_tasks.add(heartbeat_task)
        self.background_tasks.add(cleanup_task)
        
        # Remove completed tasks
        heartbeat_task.add_done_callback(self.background_tasks.discard)
        cleanup_task.add_done_callback(self.background_tasks.discard)
    
    async def stop(self):
        """Stop the WebSocket manager"""
        if not self.is_running:
            return
        
        self.is_running = False
        
        # Cancel background tasks
        for task in self.background_tasks:
            task.cancel()
        
        # Wait for tasks to complete
        if self.background_tasks:
            await asyncio.gather(*self.background_tasks, return_exceptions=True)
        
        logger.info("WebSocket manager stopped")
    
    async def connect_client(self, websocket: WebSocket, job_id: str, 
                           client_id: Optional[str] = None) -> str:
        """Connect a new client"""
        if client_id is None:
            client_id = f"client_{int(time.time() * 1000)}_{id(websocket)}"
        
        success = await self.connection_manager.connect(websocket, job_id, client_id)
        if success:
            await self._trigger_event("client_connected", {
                "client_id": client_id,
                "job_id": job_id,
                "timestamp": datetime.now().isoformat()
            })
        
        return client_id if success else None
    
    async def disconnect_client(self, client_id: str):
        """Disconnect a client"""
        await self.connection_manager.disconnect(client_id)
        await self._trigger_event("client_disconnected", {
            "client_id": client_id,
            "timestamp": datetime.now().isoformat()
        })
    
    async def send_routing_progress(self, job_id: str, job: RoutingJob):
        """Send routing progress update"""
        progress_data = {
            "job_id": job_id,
            "status": job.status.value,
            "progress": job.progress,
            "timestamp": datetime.now().isoformat()
        }
        
        # Add detailed progress if available
        if job.detailed_progress:
            progress_data.update({
                "current_net": job.detailed_progress.current_net,
                "completed_nets": job.detailed_progress.completed_nets,
                "total_nets": job.detailed_progress.total_nets,
                "current_phase": job.detailed_progress.current_phase,
                "phase_progress": job.detailed_progress.phase_progress,
                "estimated_time_remaining": job.detailed_progress.estimated_time_remaining
            })
        
        # Track progress
        self.progress_tracker.update_job_progress(job_id, progress_data)
        
        # Send to clients
        message = WebSocketMessage(
            type=MessageType.ROUTING_PROGRESS,
            data=progress_data,
            timestamp=time.time(),
            priority=Priority.NORMAL
        )
        
        await self.connection_manager.send_to_job(job_id, message)
        
        # Trigger event
        await self._trigger_event("routing_progress", progress_data)
    
    async def send_routing_complete(self, job_id: str, job: RoutingJob):
        """Send routing completion notification"""
        completion_data = {
            "job_id": job_id,
            "status": job.status.value,
            "progress": 1.0,
            "completed_at": job.completed_at,
            "route_count": len(job.routes),
            "timestamp": datetime.now().isoformat()
        }
        
        # Add metrics if available
        if job.metrics:
            completion_data["metrics"] = {
                "total_length": job.metrics.total_length,
                "via_count": job.metrics.via_count,
                "routing_efficiency": job.metrics.routing_efficiency,
                "completion_rate": job.metrics.completion_rate,
                "routing_time": job.metrics.routing_time,
                "design_rule_violations": job.metrics.design_rule_violations
            }
        
        message = WebSocketMessage(
            type=MessageType.ROUTING_COMPLETE,
            data=completion_data,
            timestamp=time.time(),
            priority=Priority.HIGH
        )
        
        await self.connection_manager.send_to_job(job_id, message)
        
        # Clear progress tracking
        self.progress_tracker.clear_job_progress(job_id)
        
        # Trigger event
        await self._trigger_event("routing_complete", completion_data)
    
    async def send_routing_failed(self, job_id: str, job: RoutingJob):
        """Send routing failure notification"""
        failure_data = {
            "job_id": job_id,
            "status": job.status.value,
            "error_message": job.error_message,
            "completed_at": job.completed_at,
            "timestamp": datetime.now().isoformat()
        }
        
        message = WebSocketMessage(
            type=MessageType.ROUTING_FAILED,
            data=failure_data,
            timestamp=time.time(),
            priority=Priority.HIGH
        )
        
        await self.connection_manager.send_to_job(job_id, message)
        
        # Clear progress tracking
        self.progress_tracker.clear_job_progress(job_id)
        
        # Trigger event
        await self._trigger_event("routing_failed", failure_data)
    
    async def send_optimization_update(self, job_id: str, optimization_data: Dict[str, Any]):
        """Send optimization algorithm progress update"""
        message = WebSocketMessage(
            type=MessageType.OPTIMIZATION_UPDATE,
            data={
                "job_id": job_id,
                "timestamp": datetime.now().isoformat(),
                **optimization_data
            },
            timestamp=time.time(),
            priority=Priority.NORMAL
        )
        
        await self.connection_manager.send_to_job(job_id, message)
    
    async def send_batch_update(self, batch_id: str, batch_data: Dict[str, Any]):
        """Send batch processing update"""
        message = WebSocketMessage(
            type=MessageType.BATCH_UPDATE,
            data={
                "batch_id": batch_id,
                "timestamp": datetime.now().isoformat(),
                **batch_data
            },
            timestamp=time.time(),
            priority=Priority.NORMAL
        )
        
        await self.connection_manager.broadcast_to_all(message)
    
    async def send_analytics_update(self, analytics_data: Dict[str, Any]):
        """Send system analytics update"""
        message = WebSocketMessage(
            type=MessageType.ANALYTICS_UPDATE,
            data={
                "timestamp": datetime.now().isoformat(),
                **analytics_data
            },
            timestamp=time.time(),
            priority=Priority.LOW
        )
        
        await self.connection_manager.broadcast_to_all(
            message, 
            filter_types={MessageType.ANALYTICS_UPDATE}
        )
    
    async def send_error(self, job_id: str, error_message: str, error_code: Optional[str] = None):
        """Send error notification"""
        error_data = {
            "job_id": job_id,
            "error_message": error_message,
            "error_code": error_code,
            "timestamp": datetime.now().isoformat()
        }
        
        message = WebSocketMessage(
            type=MessageType.ERROR,
            data=error_data,
            timestamp=time.time(),
            priority=Priority.HIGH
        )
        
        await self.connection_manager.send_to_job(job_id, message)
    
    def add_event_handler(self, event_type: str, handler: Callable):
        """Add event handler for WebSocket events"""
        self.event_handlers[event_type].append(handler)
    
    def remove_event_handler(self, event_type: str, handler: Callable):
        """Remove event handler"""
        if event_type in self.event_handlers:
            self.event_handlers[event_type].remove(handler)
    
    async def _trigger_event(self, event_type: str, data: Dict[str, Any]):
        """Trigger event handlers"""
        if event_type in self.event_handlers:
            for handler in self.event_handlers[event_type]:
                try:
                    await handler(data)
                except Exception as e:
                    logger.error(f"Error in event handler for {event_type}: {e}")
    
    async def _heartbeat_loop(self):
        """Background heartbeat loop"""
        while self.is_running:
            try:
                heartbeat_message = WebSocketMessage(
                    type=MessageType.HEARTBEAT,
                    data={"server_time": datetime.now().isoformat()},
                    timestamp=time.time(),
                    priority=Priority.LOW
                )
                
                await self.connection_manager.broadcast_to_all(heartbeat_message)
                await asyncio.sleep(self.connection_manager.heartbeat_interval)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in heartbeat loop: {e}")
                await asyncio.sleep(5)
    
    async def _cleanup_loop(self):
        """Background cleanup loop"""
        while self.is_running:
            try:
                await self.connection_manager.cleanup_inactive_connections()
                await asyncio.sleep(60)  # Run cleanup every minute
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {e}")
                await asyncio.sleep(10)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get comprehensive WebSocket statistics"""
        connection_stats = self.connection_manager.get_connection_stats()
        
        return {
            "websocket_manager": {
                "is_running": self.is_running,
                "background_tasks": len(self.background_tasks),
                "event_handlers": {
                    event_type: len(handlers) 
                    for event_type, handlers in self.event_handlers.items()
                }
            },
            "connections": connection_stats,
            "progress_tracking": {
                "active_jobs": len(self.progress_tracker.job_progress),
                "total_history_entries": sum(
                    len(history) for history in self.progress_tracker.progress_history.values()
                )
            }
        }


# Global WebSocket manager instance
websocket_manager = WebSocketManager()