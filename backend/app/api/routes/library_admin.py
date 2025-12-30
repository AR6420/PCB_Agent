"""
Library Management API Routes

Administrative endpoints for KiCad library management including updates,
synchronization, index rebuilding, and library status monitoring.
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any
import logging
from datetime import datetime
import asyncio

from app.services.kicad_library_manager import KiCadLibraryManager
from app.services.library_search import LibrarySearchEngine
from app.services.library_initializer import LibraryInitializer

logger = logging.getLogger(__name__)

router = APIRouter()

# Global instances - would be dependency injected in a real application
library_manager = KiCadLibraryManager()
search_engine = LibrarySearchEngine(library_manager)
library_initializer = LibraryInitializer()


# Request/Response Models
class LibraryUpdateRequest(BaseModel):
    libraries: List[str] = Field(default=[], description="Specific libraries to update (empty = all)")
    force_update: bool = Field(default=False, description="Force update even if recent")
    rebuild_indexes: bool = Field(default=True, description="Rebuild search indexes after update")


class LibraryStatusResponse(BaseModel):
    library_name: str
    status: str
    last_updated: Optional[str]
    symbol_count: int
    footprint_count: int
    size_mb: float
    health_status: str


class SystemStatusResponse(BaseModel):
    total_libraries: int
    total_symbols: int
    total_footprints: int
    total_size_mb: float
    last_update: Optional[str]
    health_status: str
    libraries: List[LibraryStatusResponse]


# Library Status and Information
@router.get("/status", response_model=SystemStatusResponse)
async def get_library_system_status():
    """Get comprehensive library system status"""
    try:
        status = await library_manager.get_status()
        
        # Get individual library statuses
        library_statuses = []
        for lib_name, lib_info in status.get("libraries", {}).items():
            library_statuses.append(LibraryStatusResponse(
                library_name=lib_name,
                status=lib_info.get("status", "unknown"),
                last_updated=lib_info.get("last_updated"),
                symbol_count=lib_info.get("symbol_count", 0),
                footprint_count=lib_info.get("footprint_count", 0),
                size_mb=lib_info.get("size_mb", 0.0),
                health_status=lib_info.get("health_status", "unknown")
            ))
        
        return SystemStatusResponse(
            total_libraries=len(library_statuses),
            total_symbols=status.get("total_symbols", 0),
            total_footprints=status.get("total_footprints", 0),
            total_size_mb=status.get("total_size_mb", 0.0),
            last_update=status.get("last_updated"),
            health_status="healthy" if all(lib.health_status == "healthy" for lib in library_statuses) else "warning",
            libraries=library_statuses
        )
        
    except Exception as e:
        logger.error(f"Error getting library system status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get library system status")


@router.get("/libraries/{library_name}/status")
async def get_library_status(library_name: str):
    """Get status of a specific library"""
    try:
        status = await library_manager.get_library_status(library_name)
        
        if not status:
            raise HTTPException(status_code=404, detail=f"Library '{library_name}' not found")
        
        return {
            "library_name": library_name,
            "status": status.get("status", "unknown"),
            "last_updated": status.get("last_updated"),
            "symbol_count": status.get("symbol_count", 0),
            "footprint_count": status.get("footprint_count", 0),
            "size_mb": status.get("size_mb", 0.0),
            "health_status": status.get("health_status", "unknown"),
            "metadata": status.get("metadata", {}),
            "files": status.get("files", [])
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting library status for {library_name}: {e}")
        raise HTTPException(status_code=500, detail="Failed to get library status")


# Library Updates and Synchronization
@router.post("/update")
async def update_libraries(request: LibraryUpdateRequest, background_tasks: BackgroundTasks):
    """Update KiCad libraries from official repositories"""
    try:
        # Start update in background
        background_tasks.add_task(
            _update_libraries_background,
            request.libraries,
            request.force_update,
            request.rebuild_indexes
        )
        
        return {
            "message": "Library update started",
            "libraries": request.libraries if request.libraries else "all",
            "force_update": request.force_update,
            "rebuild_indexes": request.rebuild_indexes,
            "status": "started"
        }
        
    except Exception as e:
        logger.error(f"Error starting library update: {e}")
        raise HTTPException(status_code=500, detail="Failed to start library update")


@router.post("/libraries/{library_name}/update")
async def update_single_library(
    library_name: str,
    background_tasks: BackgroundTasks,
    force_update: bool = Query(default=False, description="Force update even if recent")
):
    """Update a single library"""
    try:
        background_tasks.add_task(
            _update_single_library_background,
            library_name,
            force_update
        )
        
        return {
            "message": f"Library '{library_name}' update started",
            "library_name": library_name,
            "force_update": force_update,
            "status": "started"
        }
        
    except Exception as e:
        logger.error(f"Error updating library {library_name}: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to update library '{library_name}'")


async def _update_libraries_background(libraries: List[str], force_update: bool, rebuild_indexes: bool):
    """Background task to update libraries"""
    try:
        if libraries:
            # Update specific libraries
            for library_name in libraries:
                await library_manager.update_library(library_name, force_update)
        else:
            # Update all libraries
            await library_manager.download_official_libraries(force_update)
        
        if rebuild_indexes:
            await library_manager.rebuild_search_indexes()
            
        logger.info("Library update completed successfully")
        
    except Exception as e:
        logger.error(f"Background library update failed: {e}")


async def _update_single_library_background(library_name: str, force_update: bool):
    """Background task to update a single library"""
    try:
        await library_manager.update_library(library_name, force_update)
        logger.info(f"Library '{library_name}' update completed successfully")
        
    except Exception as e:
        logger.error(f"Background update failed for library '{library_name}': {e}")


# Index Management
@router.post("/indexes/rebuild")
async def rebuild_search_indexes(background_tasks: BackgroundTasks):
    """Rebuild search indexes for all libraries"""
    try:
        background_tasks.add_task(_rebuild_indexes_background)
        
        return {
            "message": "Search index rebuild started",
            "status": "started"
        }
        
    except Exception as e:
        logger.error(f"Error starting index rebuild: {e}")
        raise HTTPException(status_code=500, detail="Failed to start index rebuild")


async def _rebuild_indexes_background():
    """Background task to rebuild search indexes"""
    try:
        await library_manager.rebuild_search_indexes()
        logger.info("Search index rebuild completed successfully")
        
    except Exception as e:
        logger.error(f"Background index rebuild failed: {e}")


@router.get("/indexes/status")
async def get_index_status():
    """Get status of search indexes"""
    try:
        status = await library_manager.get_index_status()
        
        return {
            "indexes": status.get("indexes", {}),
            "total_indexed_symbols": status.get("total_indexed_symbols", 0),
            "total_indexed_footprints": status.get("total_indexed_footprints", 0),
            "last_rebuild": status.get("last_rebuild"),
            "index_health": status.get("index_health", "unknown")
        }
        
    except Exception as e:
        logger.error(f"Error getting index status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get index status")


# Library Initialization
@router.post("/initialize")
async def initialize_library_system(
    force_download: bool = Query(default=False, description="Force download even if libraries exist"),
    background: bool = Query(default=True, description="Run initialization in background")
):
    """Initialize the library system with KiCad libraries"""
    try:
        if background:
            # Run in background
            result = await library_initializer.initialize(force_download, background=True)
            return {
                "message": "Library initialization started",
                "status": "started",
                "force_download": force_download,
                "expected_libraries": result.get("expected_libraries", [])
            }
        else:
            # Run synchronously
            result = await library_initializer.initialize(force_download, background=False)
            return {
                "message": "Library initialization completed",
                "status": "completed",
                "force_download": force_download,
                "libraries_downloaded": result.get("libraries_downloaded", []),
                "symbols_loaded": result.get("symbols_loaded", 0),
                "footprints_loaded": result.get("footprints_loaded", 0),
                "initialization_time": result.get("initialization_time", 0)
            }
        
    except Exception as e:
        logger.error(f"Error initializing library system: {e}")
        raise HTTPException(status_code=500, detail="Failed to initialize library system")


# Health Checks and Diagnostics
@router.get("/health")
async def check_library_health():
    """Comprehensive library health check"""
    try:
        health_results = await library_manager.health_check()
        
        issues = []
        overall_health = "healthy"
        
        # Check for common issues
        if health_results.get("missing_libraries"):
            issues.append("Some libraries are missing")
            overall_health = "warning"
        
        if health_results.get("outdated_libraries"):
            issues.append("Some libraries are outdated")
            if overall_health == "healthy":
                overall_health = "warning"
        
        if health_results.get("corrupt_libraries"):
            issues.append("Some libraries are corrupted")
            overall_health = "unhealthy"
        
        if health_results.get("index_errors"):
            issues.append("Search index errors detected")
            if overall_health == "healthy":
                overall_health = "warning"
        
        return {
            "overall_health": overall_health,
            "issues": issues,
            "library_count": health_results.get("library_count", 0),
            "symbol_count": health_results.get("symbol_count", 0),
            "footprint_count": health_results.get("footprint_count", 0),
            "missing_libraries": health_results.get("missing_libraries", []),
            "outdated_libraries": health_results.get("outdated_libraries", []),
            "corrupt_libraries": health_results.get("corrupt_libraries", []),
            "index_status": health_results.get("index_status", "unknown"),
            "recommendations": _generate_health_recommendations(health_results)
        }
        
    except Exception as e:
        logger.error(f"Error checking library health: {e}")
        return {
            "overall_health": "unhealthy",
            "issues": [f"Health check failed: {str(e)}"],
            "recommendations": ["Check system logs for detailed error information"]
        }


def _generate_health_recommendations(health_results: Dict[str, Any]) -> List[str]:
    """Generate health recommendations based on health check results"""
    recommendations = []
    
    if health_results.get("missing_libraries"):
        recommendations.append("Run library initialization to download missing libraries")
    
    if health_results.get("outdated_libraries"):
        recommendations.append("Update outdated libraries using the update endpoint")
    
    if health_results.get("corrupt_libraries"):
        recommendations.append("Force update corrupted libraries")
    
    if health_results.get("index_errors"):
        recommendations.append("Rebuild search indexes to fix index errors")
    
    if not recommendations:
        recommendations.append("Library system is healthy - no action needed")
    
    return recommendations


# Configuration Management
@router.get("/config")
async def get_library_config():
    """Get library system configuration"""
    try:
        config = await library_manager.get_config()
        
        return {
            "library_path": config.get("library_path"),
            "cache_path": config.get("cache_path"),
            "auto_update": config.get("auto_update", False),
            "update_interval_days": config.get("update_interval_days", 7),
            "max_cache_size_mb": config.get("max_cache_size_mb", 1000),
            "enabled_libraries": config.get("enabled_libraries", []),
            "search_config": config.get("search_config", {}),
            "download_config": config.get("download_config", {})
        }
        
    except Exception as e:
        logger.error(f"Error getting library config: {e}")
        raise HTTPException(status_code=500, detail="Failed to get library configuration")


@router.post("/config")
async def update_library_config(config: Dict[str, Any]):
    """Update library system configuration"""
    try:
        await library_manager.update_config(config)
        
        return {
            "message": "Configuration updated successfully",
            "config": config
        }
        
    except Exception as e:
        logger.error(f"Error updating library config: {e}")
        raise HTTPException(status_code=500, detail="Failed to update library configuration")


# Cache Management
@router.get("/cache/status")
async def get_cache_status():
    """Get cache status and statistics"""
    try:
        cache_status = await library_manager.get_cache_status()
        
        return {
            "cache_size_mb": cache_status.get("cache_size_mb", 0),
            "cache_entries": cache_status.get("cache_entries", 0),
            "hit_rate": cache_status.get("hit_rate", 0),
            "last_cleanup": cache_status.get("last_cleanup"),
            "cache_health": cache_status.get("cache_health", "unknown")
        }
        
    except Exception as e:
        logger.error(f"Error getting cache status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get cache status")


@router.post("/cache/clear")
async def clear_cache():
    """Clear library cache"""
    try:
        await library_manager.clear_cache()
        
        return {
            "message": "Cache cleared successfully",
            "cleared_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error clearing cache: {e}")
        raise HTTPException(status_code=500, detail="Failed to clear cache")


# Statistics and Analytics
@router.get("/statistics")
async def get_library_statistics():
    """Get comprehensive library statistics"""
    try:
        stats = await library_manager.get_statistics()
        
        return {
            "overview": {
                "total_libraries": stats.get("total_libraries", 0),
                "total_symbols": stats.get("total_symbols", 0),
                "total_footprints": stats.get("total_footprints", 0),
                "total_size_mb": stats.get("total_size_mb", 0)
            },
            "categories": stats.get("categories", {}),
            "manufacturers": stats.get("manufacturers", {}),
            "popular_components": stats.get("popular_components", []),
            "recent_updates": stats.get("recent_updates", []),
            "usage_statistics": stats.get("usage_statistics", {})
        }
        
    except Exception as e:
        logger.error(f"Error getting library statistics: {e}")
        raise HTTPException(status_code=500, detail="Failed to get library statistics")