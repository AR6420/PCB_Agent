from fastapi import APIRouter, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect, Query, Depends
from fastapi.responses import StreamingResponse
from typing import Dict, List, Optional, Union
import asyncio
import uuid
import json
import time
from datetime import datetime, timedelta
from io import BytesIO
import logging

from ..models.routing import (
    RoutingRequest, RoutingResponse, RoutingJob, RoutingStatus, 
    OptimizationSettings, RoutingConstraints, Route, RoutingMetrics,
    RoutingBatchRequest, RoutingBatchResponse, RoutingResultExport,
    RoutingProgress, RoutingAlgorithm
)
from ..services.routing_engine import routing_engine, PCBRoutingEngine
from .netlist import netlists_db

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/routing", tags=["routing"])

# In-memory storage for routing jobs (replace with database in production)
routing_jobs_db: Dict[str, RoutingJob] = {}
active_websockets: Dict[str, List[WebSocket]] = {}

# Queue management
job_queue: List[str] = []
max_concurrent_jobs = 3
running_jobs: set = set()


def get_queue_position(job_id: str) -> Optional[int]:
    """Get position of job in queue"""
    try:
        return job_queue.index(job_id) + 1
    except ValueError:
        return None


def estimate_completion_time(job_id: str) -> Optional[float]:
    """Estimate completion time based on queue position and historical data"""
    position = get_queue_position(job_id)
    if position is None:
        return None
    
    # Simple estimation: 2 minutes per job ahead in queue
    return position * 120.0


@router.post("/start", response_model=RoutingResponse, summary="Start Routing Job")
async def start_routing(
    request: RoutingRequest,
    background_tasks: BackgroundTasks
):
    """
    Start a new AI-powered PCB routing job.
    
    - **netlist_id**: ID of the uploaded netlist to route
    - **settings**: Optimization algorithm settings
    - **constraints**: Routing constraints and preferences
    - **priority**: Job priority (1=low, 10=high)
    """
    try:
        # Validate netlist exists
        if request.netlist_id not in netlists_db:
            raise HTTPException(
                status_code=404, 
                detail=f"Netlist '{request.netlist_id}' not found"
            )
        
        netlist = netlists_db[request.netlist_id]
        
        # Validate netlist has components and nets
        if not netlist.components:
            raise HTTPException(
                status_code=400,
                detail="Netlist has no components to route"
            )
        
        if not netlist.nets:
            raise HTTPException(
                status_code=400,
                detail="Netlist has no nets to route"
            )
        
        # Create routing job using the advanced AI engine
        job = await routing_engine.create_routing_job(
            netlist=netlist,
            settings=request.settings,
            constraints=request.constraints
        )
        
        # Add additional metadata
        job.priority = request.priority
        job.user_id = request.user_id
        
        # Store job
        routing_jobs_db[job.job_id] = job
        
        # Add to queue
        job_queue.append(job.job_id)
        
        # Start processing if under concurrent limit
        if len(running_jobs) < max_concurrent_jobs:
            background_tasks.add_task(process_next_job)
        
        logger.info(f"Created routing job {job.job_id} for netlist {request.netlist_id}")
        
        return RoutingResponse(
            job_id=job.job_id,
            status=job.status,
            message="Routing job created successfully",
            estimated_completion_time=estimate_completion_time(job.job_id),
            queue_position=get_queue_position(job.job_id)
        )
        
    except Exception as e:
        logger.error(f"Failed to start routing job: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to start routing: {str(e)}")

@router.get("/status/{job_id}", summary="Get Routing Status")
async def get_routing_status(job_id: str):
    """
    Get detailed status and progress information for a routing job.
    
    Returns real-time progress, current phase, estimated time remaining,
    and detailed metrics if completed.
    """
    if job_id not in routing_jobs_db:
        raise HTTPException(status_code=404, detail="Routing job not found")
    
    job = routing_jobs_db[job_id]
    
    # Get current status from the routing engine
    engine_status = routing_engine.get_job_status(job_id)
    if engine_status:
        job = engine_status
    
    response = {
        "job_id": job_id,
        "status": job.status,
        "progress": job.progress,
        "detailed_progress": job.detailed_progress,
        "created_at": job.created_at,
        "started_at": job.started_at,
        "completed_at": job.completed_at,
        "priority": job.priority,
        "user_id": job.user_id,
        "queue_position": get_queue_position(job_id),
        "estimated_time_remaining": estimate_completion_time(job_id)
    }
    
    if job.status == RoutingStatus.COMPLETED:
        response["metrics"] = job.metrics
        response["route_count"] = len(job.routes)
        response["summary"] = {
            "total_length_mm": job.metrics.total_length if job.metrics else 0,
            "via_count": job.metrics.via_count if job.metrics else 0,
            "routing_efficiency": job.metrics.routing_efficiency if job.metrics else 0,
            "completion_rate": job.metrics.completion_rate if job.metrics else 0,
            "algorithm_used": job.metrics.algorithm_used if job.metrics else "unknown"
        }
    elif job.status == RoutingStatus.FAILED:
        response["error_message"] = job.error_message
    elif job.status == RoutingStatus.IN_PROGRESS:
        response["current_phase"] = job.detailed_progress.current_phase if job.detailed_progress else "processing"
        response["current_net"] = job.detailed_progress.current_net if job.detailed_progress else None
    
    return response


@router.websocket("/ws/{job_id}")
async def websocket_routing_progress(websocket: WebSocket, job_id: str):
    """
    WebSocket endpoint for real-time routing progress updates.
    
    Sends live updates including progress percentage, current phase,
    current net being routed, and completion status.
    """
    await websocket.accept()
    
    if job_id not in routing_jobs_db:
        await websocket.send_json({"error": "Routing job not found"})
        await websocket.close()
        return
    
    # Add websocket to active connections
    if job_id not in active_websockets:
        active_websockets[job_id] = []
    active_websockets[job_id].append(websocket)
    
    try:
        last_progress = -1
        
        while True:
            # Get current job status
            if job_id in routing_jobs_db:
                job = routing_jobs_db[job_id]
                
                # Get live status from routing engine
                engine_status = routing_engine.get_job_status(job_id)
                if engine_status:
                    job = engine_status
                
                # Send update if progress changed
                if job.progress != last_progress or job.status in [RoutingStatus.COMPLETED, RoutingStatus.FAILED]:
                    update = {
                        "job_id": job_id,
                        "status": job.status,
                        "progress": job.progress,
                        "timestamp": datetime.now().isoformat()
                    }
                    
                    if job.detailed_progress:
                        update["current_phase"] = job.detailed_progress.current_phase
                        update["current_net"] = job.detailed_progress.current_net
                        update["completed_nets"] = job.detailed_progress.completed_nets
                        update["total_nets"] = job.detailed_progress.total_nets
                    
                    if job.status == RoutingStatus.COMPLETED:
                        update["metrics"] = {
                            "total_length": job.metrics.total_length if job.metrics else 0,
                            "via_count": job.metrics.via_count if job.metrics else 0,
                            "routing_time": job.metrics.routing_time if job.metrics else 0,
                            "completion_rate": job.metrics.completion_rate if job.metrics else 0
                        }
                        await websocket.send_json(update)
                        break
                    elif job.status == RoutingStatus.FAILED:
                        update["error"] = job.error_message
                        await websocket.send_json(update)
                        break
                    
                    await websocket.send_json(update)
                    last_progress = job.progress
            
            # Wait before next update
            await asyncio.sleep(1.0)
            
    except WebSocketDisconnect:
        pass
    finally:
        # Remove websocket from active connections
        if job_id in active_websockets:
            try:
                active_websockets[job_id].remove(websocket)
                if not active_websockets[job_id]:
                    del active_websockets[job_id]
            except ValueError:
                pass


@router.get("/results/{job_id}", summary="Get Routing Results")
async def get_routing_results(
    job_id: str,
    include_routes: bool = Query(True, description="Include detailed route data"),
    include_metrics: bool = Query(True, description="Include performance metrics"),
    layer_filter: Optional[List[int]] = Query(None, description="Filter routes by layers")
):
    """
    Get complete routing results with optional filtering.
    
    - **include_routes**: Whether to include detailed route geometry
    - **include_metrics**: Whether to include performance metrics
    - **layer_filter**: Only return routes on specified layers
    """
    if job_id not in routing_jobs_db:
        raise HTTPException(status_code=404, detail="Routing job not found")
    
    job = routing_jobs_db[job_id]
    
    if job.status != RoutingStatus.COMPLETED:
        raise HTTPException(
            status_code=400, 
            detail=f"Routing job is not completed. Current status: {job.status}"
        )
    
    result = {
        "job_id": job_id,
        "netlist_id": job.netlist_id,
        "status": job.status,
        "completed_at": job.completed_at,
        "algorithm_used": job.metrics.algorithm_used if job.metrics else "unknown"
    }
    
    if include_routes:
        routes = job.routes
        if layer_filter:
            # Filter routes by specified layers
            filtered_routes = []
            for route in routes:
                route_layers = set(seg.layer for seg in route.segments)
                if any(layer in layer_filter for layer in route_layers):
                    filtered_routes.append(route)
            routes = filtered_routes
        result["routes"] = routes
        result["route_count"] = len(routes)
    
    if include_metrics and job.metrics:
        result["metrics"] = job.metrics
        result["summary"] = {
            "total_length_mm": job.metrics.total_length,
            "via_count": job.metrics.via_count,
            "routing_efficiency": job.metrics.routing_efficiency,
            "completion_rate": job.metrics.completion_rate,
            "design_rule_violations": job.metrics.design_rule_violations,
            "routing_time_seconds": job.metrics.routing_time
        }
    
    result["settings"] = job.settings
    result["constraints"] = job.constraints
    
    return result


@router.get("/export/{job_id}", summary="Export Routing Results")
async def export_routing_results(
    job_id: str,
    format: str = Query("json", pattern="^(json|gerber|kicad|altium)$"),
    include_metrics: bool = Query(True),
    include_logs: bool = Query(False)
):
    """
    Export routing results in various formats.
    
    - **format**: Export format (json, gerber, kicad, altium)
    - **include_metrics**: Include performance metrics
    - **include_logs**: Include routing logs
    """
    if job_id not in routing_jobs_db:
        raise HTTPException(status_code=404, detail="Routing job not found")
    
    job = routing_jobs_db[job_id]
    
    if job.status != RoutingStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail="Can only export completed routing jobs"
        )
    
    if format == "json":
        export_data = {
            "job_id": job_id,
            "netlist_id": job.netlist_id,
            "export_timestamp": datetime.now().isoformat(),
            "routes": job.routes,
            "algorithm": job.settings.algorithm
        }
        
        if include_metrics and job.metrics:
            export_data["metrics"] = job.metrics
        
        if include_logs:
            export_data["logs"] = job.logs
        
        # Create streaming response
        def generate():
            yield json.dumps(export_data, indent=2, default=str)
        
        return StreamingResponse(
            generate(),
            media_type="application/json",
            headers={"Content-Disposition": f"attachment; filename=routing_{job_id}.json"}
        )
    
    else:
        # Other formats would be implemented here
        raise HTTPException(
            status_code=501,
            detail=f"Export format '{format}' not yet implemented"
        )


@router.post("/batch", response_model=RoutingBatchResponse, summary="Start Batch Routing")
async def start_batch_routing(
    request: RoutingBatchRequest,
    background_tasks: BackgroundTasks
):
    """
    Start batch routing for multiple netlists with the same settings.
    
    Useful for comparing different netlists or running parameter sweeps.
    """
    # Validate all netlists exist
    for netlist_id in request.netlist_ids:
        if netlist_id not in netlists_db:
            raise HTTPException(
                status_code=404,
                detail=f"Netlist '{netlist_id}' not found"
            )
    
    batch_id = str(uuid.uuid4())
    job_ids = []
    
    # Create individual routing jobs
    for netlist_id in request.netlist_ids:
        netlist = netlists_db[netlist_id]
        
        job = await routing_engine.create_routing_job(
            netlist=netlist,
            settings=request.settings,
            constraints=request.constraints
        )
        
        job.priority = request.priority
        job_ids.append(job.job_id)
        routing_jobs_db[job.job_id] = job
        job_queue.append(job.job_id)
    
    # Start processing jobs
    for _ in range(min(len(job_ids), max_concurrent_jobs - len(running_jobs))):
        background_tasks.add_task(process_next_job)
    
    logger.info(f"Created batch routing {batch_id} with {len(job_ids)} jobs")
    
    return RoutingBatchResponse(
        batch_id=batch_id,
        job_ids=job_ids,
        status=RoutingStatus.PENDING,
        message=f"Batch routing started with {len(job_ids)} jobs"
    )


@router.get("/logs/{job_id}", summary="Get Routing Logs")
async def get_routing_logs(
    job_id: str,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
):
    """
    Get routing job logs with pagination.
    
    - **limit**: Maximum number of log entries to return
    - **offset**: Number of log entries to skip
    """
    if job_id not in routing_jobs_db:
        raise HTTPException(status_code=404, detail="Routing job not found")
    
    job = routing_jobs_db[job_id]
    
    total_logs = len(job.logs)
    paginated_logs = job.logs[offset:offset + limit]
    
    return {
        "job_id": job_id,
        "logs": paginated_logs,
        "pagination": {
            "total": total_logs,
            "limit": limit,
            "offset": offset,
            "has_more": offset + limit < total_logs
        },
        "last_updated": job.completed_at or job.started_at or job.created_at
    }


@router.delete("/cancel/{job_id}", summary="Cancel Routing Job")
async def cancel_routing_job(job_id: str):
    """
    Cancel a pending or running routing job.
    
    Jobs that are already completed or failed cannot be cancelled.
    """
    if job_id not in routing_jobs_db:
        raise HTTPException(status_code=404, detail="Routing job not found")
    
    job = routing_jobs_db[job_id]
    
    if job.status in [RoutingStatus.COMPLETED, RoutingStatus.FAILED, RoutingStatus.CANCELLED]:
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot cancel job with status: {job.status}"
        )
    
    # Cancel in the routing engine
    success = routing_engine.cancel_job(job_id)
    
    if success or job.status == RoutingStatus.PENDING:
        job.status = RoutingStatus.CANCELLED
        job.error_message = "Job cancelled by user"
        job.completed_at = datetime.now().isoformat()
        
        # Remove from queue if pending
        if job_id in job_queue:
            job_queue.remove(job_id)
        
        # Remove from running jobs
        running_jobs.discard(job_id)
        
        logger.info(f"Cancelled routing job {job_id}")
        
        return {
            "message": f"Routing job {job_id} cancelled successfully",
            "job_id": job_id,
            "status": job.status
        }
    else:
        raise HTTPException(
            status_code=500,
            detail="Failed to cancel job"
        )


@router.get("/", summary="List Routing Jobs")
async def list_routing_jobs(
    status: Optional[RoutingStatus] = Query(None, description="Filter by status"),
    netlist_id: Optional[str] = Query(None, description="Filter by netlist ID"),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    algorithm: Optional[RoutingAlgorithm] = Query(None, description="Filter by algorithm"),
    limit: int = Query(50, ge=1, le=200, description="Maximum number of jobs to return"),
    offset: int = Query(0, ge=0, description="Number of jobs to skip"),
    sort_by: str = Query("created_at", pattern="^(created_at|priority|status|progress)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$")
):
    """
    List routing jobs with filtering, pagination, and sorting.
    
    Supports filtering by status, netlist, user, and algorithm.
    Results are paginated and can be sorted by various fields.
    """
    jobs = list(routing_jobs_db.values())
    
    # Apply filters
    if status:
        jobs = [job for job in jobs if job.status == status]
    
    if netlist_id:
        jobs = [job for job in jobs if job.netlist_id == netlist_id]
    
    if user_id:
        jobs = [job for job in jobs if job.user_id == user_id]
    
    if algorithm:
        jobs = [job for job in jobs if job.settings.algorithm == algorithm]
    
    # Sort jobs
    reverse_sort = sort_order == "desc"
    if sort_by == "created_at":
        jobs.sort(key=lambda x: x.created_at or "", reverse=reverse_sort)
    elif sort_by == "priority":
        jobs.sort(key=lambda x: x.priority, reverse=reverse_sort)
    elif sort_by == "status":
        jobs.sort(key=lambda x: x.status, reverse=reverse_sort)
    elif sort_by == "progress":
        jobs.sort(key=lambda x: x.progress, reverse=reverse_sort)
    
    # Apply pagination
    total_jobs = len(jobs)
    paginated_jobs = jobs[offset:offset + limit]
    
    # Create job summaries
    job_summaries = []
    for job in paginated_jobs:
        summary = {
            "job_id": job.job_id,
            "netlist_id": job.netlist_id,
            "status": job.status,
            "progress": job.progress,
            "priority": job.priority,
            "user_id": job.user_id,
            "created_at": job.created_at,
            "algorithm": job.settings.algorithm,
            "queue_position": get_queue_position(job.job_id)
        }
        
        if job.status == RoutingStatus.COMPLETED and job.metrics:
            summary["results_summary"] = {
                "route_count": len(job.routes),
                "total_length": job.metrics.total_length,
                "via_count": job.metrics.via_count,
                "routing_time": job.metrics.routing_time,
                "completion_rate": job.metrics.completion_rate
            }
        elif job.status == RoutingStatus.FAILED:
            summary["error"] = job.error_message
        
        job_summaries.append(summary)
    
    return {
        "jobs": job_summaries,
        "pagination": {
            "total": total_jobs,
            "limit": limit,
            "offset": offset,
            "has_more": offset + limit < total_jobs
        },
        "filters_applied": {
            "status": status,
            "netlist_id": netlist_id,
            "user_id": user_id,
            "algorithm": algorithm
        },
        "sorting": {
            "sort_by": sort_by,
            "sort_order": sort_order
        }
    }


@router.get("/compare/{job_id1}/{job_id2}", summary="Compare Routing Results")
async def compare_routing_results(job_id1: str, job_id2: str):
    """
    Compare two routing results with detailed analysis.
    
    Provides side-by-side comparison of metrics, improvements,
    and determines which result is better overall.
    """
    if job_id1 not in routing_jobs_db or job_id2 not in routing_jobs_db:
        raise HTTPException(status_code=404, detail="One or both routing jobs not found")
    
    job1 = routing_jobs_db[job_id1]
    job2 = routing_jobs_db[job_id2]
    
    if job1.status != RoutingStatus.COMPLETED or job2.status != RoutingStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail="Both jobs must be completed for comparison"
        )
    
    if job1.netlist_id != job2.netlist_id:
        raise HTTPException(
            status_code=400,
            detail="Can only compare jobs with the same netlist"
        )
    
    metrics1 = job1.metrics
    metrics2 = job2.metrics
    
    # Calculate detailed improvements
    def safe_percentage(new_val, old_val):
        if old_val == 0:
            return 0 if new_val == 0 else float('inf')
        return ((new_val - old_val) / old_val) * 100
    
    comparison = {
        "job1": {
            "job_id": job_id1,
            "algorithm": job1.settings.algorithm,
            "completed_at": job1.completed_at,
            "metrics": metrics1
        },
        "job2": {
            "job_id": job_id2,
            "algorithm": job2.settings.algorithm,
            "completed_at": job2.completed_at,
            "metrics": metrics2
        },
        "improvements": {
            "total_length": {
                "job1_value": metrics1.total_length,
                "job2_value": metrics2.total_length,
                "difference": metrics2.total_length - metrics1.total_length,
                "percentage": safe_percentage(metrics2.total_length, metrics1.total_length),
                "better": "job1" if metrics1.total_length < metrics2.total_length else "job2"
            },
            "via_count": {
                "job1_value": metrics1.via_count,
                "job2_value": metrics2.via_count,
                "difference": metrics2.via_count - metrics1.via_count,
                "percentage": safe_percentage(metrics2.via_count, metrics1.via_count),
                "better": "job1" if metrics1.via_count < metrics2.via_count else "job2"
            },
            "routing_efficiency": {
                "job1_value": metrics1.routing_efficiency,
                "job2_value": metrics2.routing_efficiency,
                "difference": metrics2.routing_efficiency - metrics1.routing_efficiency,
                "percentage": safe_percentage(metrics2.routing_efficiency, metrics1.routing_efficiency),
                "better": "job1" if metrics1.routing_efficiency > metrics2.routing_efficiency else "job2"
            },
            "completion_rate": {
                "job1_value": metrics1.completion_rate,
                "job2_value": metrics2.completion_rate,
                "difference": metrics2.completion_rate - metrics1.completion_rate,
                "percentage": safe_percentage(metrics2.completion_rate, metrics1.completion_rate),
                "better": "job1" if metrics1.completion_rate > metrics2.completion_rate else "job2"
            },
            "routing_time": {
                "job1_value": metrics1.routing_time,
                "job2_value": metrics2.routing_time,
                "difference": metrics2.routing_time - metrics1.routing_time,
                "percentage": safe_percentage(metrics2.routing_time, metrics1.routing_time),
                "better": "job1" if metrics1.routing_time < metrics2.routing_time else "job2"
            }
        },
        "overall_winner": _determine_winner(metrics1, metrics2),
        "recommendation": _generate_recommendation(job1, job2, metrics1, metrics2)
    }
    
    return comparison


@router.get("/analytics/summary", summary="Get Routing Analytics")
async def get_routing_analytics(
    time_range: int = Query(24, description="Time range in hours"),
    algorithm: Optional[RoutingAlgorithm] = Query(None)
):
    """
    Get routing analytics and statistics over a time period.
    
    Provides insights into routing performance, algorithm comparison,
    and system utilization.
    """
    cutoff_time = datetime.now() - timedelta(hours=time_range)
    
    # Filter jobs by time range
    recent_jobs = [
        job for job in routing_jobs_db.values()
        if job.created_at and datetime.fromisoformat(job.created_at.replace('Z', '+00:00')) > cutoff_time
    ]
    
    if algorithm:
        recent_jobs = [job for job in recent_jobs if job.settings.algorithm == algorithm]
    
    # Calculate statistics
    total_jobs = len(recent_jobs)
    completed_jobs = [job for job in recent_jobs if job.status == RoutingStatus.COMPLETED]
    failed_jobs = [job for job in recent_jobs if job.status == RoutingStatus.FAILED]
    
    analytics = {
        "time_range_hours": time_range,
        "algorithm_filter": algorithm,
        "job_statistics": {
            "total_jobs": total_jobs,
            "completed_jobs": len(completed_jobs),
            "failed_jobs": len(failed_jobs),
            "success_rate": len(completed_jobs) / total_jobs if total_jobs > 0 else 0
        },
        "performance_metrics": {},
        "algorithm_comparison": {},
        "system_utilization": {
            "current_queue_length": len(job_queue),
            "current_running_jobs": len(running_jobs),
            "max_concurrent_jobs": max_concurrent_jobs
        }
    }
    
    if completed_jobs:
        # Performance metrics for completed jobs
        total_lengths = [job.metrics.total_length for job in completed_jobs if job.metrics]
        via_counts = [job.metrics.via_count for job in completed_jobs if job.metrics]
        routing_times = [job.metrics.routing_time for job in completed_jobs if job.metrics]
        
        if total_lengths:
            analytics["performance_metrics"] = {
                "average_total_length": sum(total_lengths) / len(total_lengths),
                "average_via_count": sum(via_counts) / len(via_counts) if via_counts else 0,
                "average_routing_time": sum(routing_times) / len(routing_times) if routing_times else 0,
                "min_total_length": min(total_lengths),
                "max_total_length": max(total_lengths)
            }
        
        # Algorithm comparison
        algorithms = {}
        for job in completed_jobs:
            alg = job.settings.algorithm
            if alg not in algorithms:
                algorithms[alg] = {
                    "count": 0,
                    "total_length": [],
                    "routing_time": [],
                    "success_rate": 0
                }
            algorithms[alg]["count"] += 1
            if job.metrics:
                algorithms[alg]["total_length"].append(job.metrics.total_length)
                algorithms[alg]["routing_time"].append(job.metrics.routing_time)
        
        for alg_data in algorithms.values():
            if alg_data["total_length"]:
                alg_data["avg_total_length"] = sum(alg_data["total_length"]) / len(alg_data["total_length"])
                alg_data["avg_routing_time"] = sum(alg_data["routing_time"]) / len(alg_data["routing_time"])
            del alg_data["total_length"]
            del alg_data["routing_time"]
        
        analytics["algorithm_comparison"] = algorithms
    
    return analytics


# Background job processing
async def process_next_job():
    """Process the next job in the queue"""
    if not job_queue or len(running_jobs) >= max_concurrent_jobs:
        return
    
    job_id = job_queue.pop(0)
    if job_id not in routing_jobs_db:
        return
    
    running_jobs.add(job_id)
    
    try:
        job = routing_jobs_db[job_id]
        netlist = netlists_db[job.netlist_id]
        
        # Start the routing job
        success = await routing_engine.start_routing(job_id, netlist)
        
        if not success:
            job.status = RoutingStatus.FAILED
            job.error_message = "Failed to start routing"
            job.completed_at = datetime.now().isoformat()
    
    except Exception as e:
        logger.error(f"Error processing job {job_id}: {str(e)}")
        if job_id in routing_jobs_db:
            job = routing_jobs_db[job_id]
            job.status = RoutingStatus.FAILED
            job.error_message = str(e)
            job.completed_at = datetime.now().isoformat()
    
    finally:
        running_jobs.discard(job_id)
        
        # Process next job if queue is not empty
        if job_queue and len(running_jobs) < max_concurrent_jobs:
            asyncio.create_task(process_next_job())


def _determine_winner(metrics1: RoutingMetrics, metrics2: RoutingMetrics) -> str:
    """Determine which routing result is better using weighted scoring"""
    score1 = 0
    score2 = 0
    
    # Weights for different metrics (higher weight = more important)
    weights = {
        "completion_rate": 3.0,  # Most important
        "total_length": 2.0,
        "via_count": 1.5,
        "routing_efficiency": 1.0,
        "design_rule_violations": 2.5
    }
    
    # Completion rate (higher is better)
    if metrics1.completion_rate > metrics2.completion_rate:
        score1 += weights["completion_rate"]
    elif metrics2.completion_rate > metrics1.completion_rate:
        score2 += weights["completion_rate"]
    
    # Total length (lower is better)
    if metrics1.total_length < metrics2.total_length:
        score1 += weights["total_length"]
    elif metrics2.total_length < metrics1.total_length:
        score2 += weights["total_length"]
    
    # Via count (lower is better)
    if metrics1.via_count < metrics2.via_count:
        score1 += weights["via_count"]
    elif metrics2.via_count < metrics1.via_count:
        score2 += weights["via_count"]
    
    # Routing efficiency (higher is better)
    if metrics1.routing_efficiency > metrics2.routing_efficiency:
        score1 += weights["routing_efficiency"]
    elif metrics2.routing_efficiency > metrics1.routing_efficiency:
        score2 += weights["routing_efficiency"]
    
    # Design rule violations (lower is better)
    if metrics1.design_rule_violations < metrics2.design_rule_violations:
        score1 += weights["design_rule_violations"]
    elif metrics2.design_rule_violations < metrics1.design_rule_violations:
        score2 += weights["design_rule_violations"]
    
    if score1 > score2:
        return "job1"
    elif score2 > score1:
        return "job2"
    else:
        return "tie"


def _generate_recommendation(job1: RoutingJob, job2: RoutingJob, 
                           metrics1: RoutingMetrics, metrics2: RoutingMetrics) -> str:
    """Generate a recommendation based on the comparison"""
    winner = _determine_winner(metrics1, metrics2)
    
    if winner == "job1":
        return f"Job 1 ({job1.settings.algorithm}) is recommended. It achieves better overall performance with {metrics1.completion_rate:.1%} completion rate and {metrics1.total_length:.1f}mm total length."
    elif winner == "job2":
        return f"Job 2 ({job2.settings.algorithm}) is recommended. It achieves better overall performance with {metrics2.completion_rate:.1%} completion rate and {metrics2.total_length:.1f}mm total length."
    else:
        return f"Both algorithms ({job1.settings.algorithm} vs {job2.settings.algorithm}) performed similarly. Consider other factors like routing time or specific requirements."