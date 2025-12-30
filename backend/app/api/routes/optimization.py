from fastapi import APIRouter, HTTPException
from typing import Dict, List, Optional
from app.models.routing import OptimizationSettings, RoutingConstraints
from app.api.routes.netlist import netlists_db
from app.api.routes.routing import routing_jobs_db

router = APIRouter()

@router.get("/presets")
async def get_optimization_presets():
    """Get predefined optimization presets"""
    presets = {
        "fast": OptimizationSettings(
            algorithm="astar",
            max_iterations=500,
            population_size=30,
            mutation_rate=0.15,
            via_penalty=5.0,
            length_weight=1.0,
            congestion_weight=1.5,
            enable_multi_threading=True,
            max_threads=4
        ),
        "balanced": OptimizationSettings(
            algorithm="astar",
            max_iterations=1000,
            population_size=50,
            mutation_rate=0.1,
            via_penalty=10.0,
            length_weight=1.0,
            congestion_weight=2.0,
            enable_multi_threading=True,
            max_threads=4
        ),
        "quality": OptimizationSettings(
            algorithm="genetic",
            max_iterations=2000,
            population_size=100,
            mutation_rate=0.08,
            via_penalty=15.0,
            length_weight=1.2,
            congestion_weight=2.5,
            enable_multi_threading=True,
            max_threads=6
        )
    }
    
    return {
        "presets": presets,
        "descriptions": {
            "fast": "Quick routing with good results for simple designs",
            "balanced": "Good balance between speed and quality",
            "quality": "Best quality results for complex designs (slower)"
        }
    }

@router.post("/recommend/{netlist_id}")
async def recommend_settings(netlist_id: str):
    """Recommend optimization settings based on netlist complexity"""
    if netlist_id not in netlists_db:
        raise HTTPException(status_code=404, detail="Netlist not found")
    
    netlist = netlists_db[netlist_id]
    
    # Analyze netlist complexity
    total_pins = sum(len(comp.pins) for comp in netlist.components)
    avg_pins_per_net = sum(len(net.pins) for net in netlist.nets) / len(netlist.nets) if netlist.nets else 0
    component_density = len(netlist.components) / (netlist.board_dimensions.width * netlist.board_dimensions.height)
    
    # Determine complexity level
    complexity_score = 0
    if total_pins > 1000: complexity_score += 2
    elif total_pins > 500: complexity_score += 1
    
    if avg_pins_per_net > 10: complexity_score += 2
    elif avg_pins_per_net > 5: complexity_score += 1
    
    if component_density > 0.1: complexity_score += 2
    elif component_density > 0.05: complexity_score += 1
    
    if netlist.layer_count > 4: complexity_score += 1
    
    # Recommend settings based on complexity
    if complexity_score >= 5:
        recommended_preset = "quality"
        recommended_settings = OptimizationSettings(
            algorithm="genetic",
            max_iterations=3000,
            population_size=120,
            mutation_rate=0.05,
            via_penalty=20.0,
            length_weight=1.5,
            congestion_weight=3.0,
            enable_multi_threading=True,
            max_threads=8
        )
    elif complexity_score >= 3:
        recommended_preset = "balanced"
        recommended_settings = OptimizationSettings(
            algorithm="genetic",
            max_iterations=1500,
            population_size=75,
            mutation_rate=0.08,
            via_penalty=12.0,
            length_weight=1.2,
            congestion_weight=2.5,
            enable_multi_threading=True,
            max_threads=6
        )
    else:
        recommended_preset = "fast"
        recommended_settings = OptimizationSettings(
            algorithm="astar",
            max_iterations=800,
            population_size=40,
            mutation_rate=0.12,
            via_penalty=8.0,
            length_weight=1.0,
            congestion_weight=2.0,
            enable_multi_threading=True,
            max_threads=4
        )
    
    return {
        "complexity_analysis": {
            "total_pins": total_pins,
            "avg_pins_per_net": round(avg_pins_per_net, 2),
            "component_density": round(component_density, 4),
            "complexity_score": complexity_score,
            "complexity_level": "high" if complexity_score >= 5 else "medium" if complexity_score >= 3 else "low"
        },
        "recommended_preset": recommended_preset,
        "recommended_settings": recommended_settings,
        "estimated_time": {
            "fast": "1-5 minutes",
            "balanced": "5-15 minutes", 
            "quality": "15-45 minutes"
        }[recommended_preset]
    }

@router.get("/metrics/{job_id}")
async def get_detailed_metrics(job_id: str):
    """Get detailed routing metrics for a completed job"""
    if job_id not in routing_jobs_db:
        raise HTTPException(status_code=404, detail="Routing job not found")
    
    job = routing_jobs_db[job_id]
    if not job.metrics:
        raise HTTPException(status_code=400, detail="Job metrics not available")
    
    # Calculate additional metrics
    metrics = job.metrics
    
    # Route length distribution
    route_lengths = [route.total_length for route in job.routes]
    length_distribution = {
        "min": min(route_lengths) if route_lengths else 0,
        "max": max(route_lengths) if route_lengths else 0,
        "mean": sum(route_lengths) / len(route_lengths) if route_lengths else 0,
        "median": sorted(route_lengths)[len(route_lengths)//2] if route_lengths else 0
    }
    
    # Via distribution
    via_counts = [route.via_count for route in job.routes]
    via_distribution = {
        "total": sum(via_counts),
        "max_per_route": max(via_counts) if via_counts else 0,
        "avg_per_route": sum(via_counts) / len(via_counts) if via_counts else 0,
        "routes_with_vias": len([v for v in via_counts if v > 0])
    }
    
    # Layer usage analysis
    layer_usage = {}
    for route in job.routes:
        for segment in route.segments:
            layer_id = segment.layer
            if layer_id not in layer_usage:
                layer_usage[layer_id] = {"length": 0, "segments": 0}
            layer_usage[layer_id]["length"] += segment.length
            layer_usage[layer_id]["segments"] += 1
    
    return {
        "basic_metrics": metrics,
        "length_distribution": length_distribution,
        "via_analysis": via_distribution,
        "layer_usage": layer_usage,
        "quality_indicators": {
            "routes_per_net": len(job.routes) / len(netlists_db[job.netlist_id].nets) if job.netlist_id in netlists_db else 0,
            "avg_efficiency": metrics.routing_efficiency,
            "congestion_level": "high" if metrics.congestion_score > 0.7 else "medium" if metrics.congestion_score > 0.4 else "low"
        }
    }
