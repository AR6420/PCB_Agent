import asyncio
import logging
import json
from pathlib import Path
from typing import Dict, List, Optional, Callable
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
import threading
import time

from app.services.kicad_library_manager import KiCadLibraryManager
from app.models.kicad_library import LibraryStats, LibraryUpdateStatus, ComponentCategory

logger = logging.getLogger(__name__)


class LibraryInitializer:
    """Initialize and manage KiCad libraries on application startup"""
    
    def __init__(self, 
                 library_dir: str = "libraries",
                 cache_dir: str = "data/kicad_libraries",
                 auto_update_interval: int = 24):  # hours
        self.library_dir = Path(library_dir)
        self.cache_dir = Path(cache_dir)
        self.auto_update_interval = auto_update_interval
        
        # Create directories
        self.library_dir.mkdir(exist_ok=True)
        self.cache_dir.mkdir(exist_ok=True)
        
        # Initialize library manager
        self.library_manager = KiCadLibraryManager(str(self.cache_dir))
        
        # State tracking
        self.initialization_complete = False
        self.libraries_loaded = False
        self.last_update_check = None
        self.background_task = None
        self.update_callbacks = []
        
        # Thread safety
        self.lock = threading.Lock()
        
        # Status tracking
        self.initialization_status = {
            "status": "not_started",
            "started_at": None,
            "completed_at": None,
            "error": None,
            "progress": 0.0,
            "current_step": None,
            "libraries_loaded": 0,
            "total_libraries": 0
        }
    
    async def initialize(self, force_download: bool = False, 
                        background: bool = True) -> Dict[str, any]:
        """Initialize libraries on startup"""
        logger.info("Starting library initialization...")
        
        with self.lock:
            if self.initialization_complete and not force_download:
                logger.info("Libraries already initialized")
                return self.get_initialization_status()
            
            self.initialization_status.update({
                "status": "initializing",
                "started_at": datetime.now().isoformat(),
                "progress": 0.0,
                "current_step": "Starting initialization"
            })
        
        try:
            if background:
                # Start background initialization
                self.background_task = asyncio.create_task(
                    self._background_initialization(force_download)
                )
                return self.get_initialization_status()
            else:
                # Synchronous initialization
                return await self._perform_initialization(force_download)
                
        except Exception as e:
            logger.error(f"Error during library initialization: {e}")
            with self.lock:
                self.initialization_status.update({
                    "status": "error",
                    "error": str(e),
                    "completed_at": datetime.now().isoformat()
                })
            raise
    
    async def _background_initialization(self, force_download: bool = False):
        """Perform initialization in background"""
        try:
            await self._perform_initialization(force_download)
        except Exception as e:
            logger.error(f"Background initialization failed: {e}")
            with self.lock:
                self.initialization_status.update({
                    "status": "error",
                    "error": str(e),
                    "completed_at": datetime.now().isoformat()
                })
    
    async def _perform_initialization(self, force_download: bool = False) -> Dict[str, any]:
        """Perform the actual initialization steps"""
        steps = [
            ("Checking existing libraries", self._check_existing_libraries),
            ("Downloading/updating libraries", self._download_libraries),
            ("Building search indexes", self._build_search_indexes),
            ("Creating component mappings", self._create_component_mappings),
            ("Finalizing initialization", self._finalize_initialization)
        ]
        
        total_steps = len(steps)
        
        for i, (step_name, step_func) in enumerate(steps):
            try:
                with self.lock:
                    self.initialization_status.update({
                        "current_step": step_name,
                        "progress": (i / total_steps) * 100
                    })
                
                logger.info(f"Initialization step {i+1}/{total_steps}: {step_name}")
                await step_func(force_download if i == 1 else False)
                
                # Notify callbacks
                await self._notify_callbacks(step_name, i + 1, total_steps)
                
            except Exception as e:
                logger.error(f"Error in initialization step '{step_name}': {e}")
                with self.lock:
                    self.initialization_status.update({
                        "status": "error",
                        "error": f"Failed at step '{step_name}': {str(e)}",
                        "completed_at": datetime.now().isoformat()
                    })
                raise
        
        # Mark as complete
        with self.lock:
            self.initialization_complete = True
            self.libraries_loaded = True
            self.last_update_check = datetime.now()
            self.initialization_status.update({
                "status": "completed",
                "progress": 100.0,
                "current_step": "Initialization complete",
                "completed_at": datetime.now().isoformat()
            })
        
        logger.info("Library initialization completed successfully")
        return self.get_initialization_status()
    
    async def _check_existing_libraries(self, force_download: bool = False):
        """Check if libraries exist and are up to date"""
        metadata_file = self.library_dir / "metadata" / "library_metadata.json"
        
        if not metadata_file.exists():
            logger.info("No existing library metadata found")
            return
        
        try:
            with open(metadata_file, 'r') as f:
                metadata = json.load(f)
            
            # Check last update time
            download_time = datetime.fromisoformat(metadata['download_info']['downloaded_at'])
            age = datetime.now() - download_time
            
            if age > timedelta(days=7):
                logger.info(f"Libraries are {age.days} days old, may need updating")
            else:
                logger.info(f"Libraries are up to date (downloaded {age.days} days ago)")
                
                # Try to load existing libraries
                stats = self.library_manager.get_library_stats()
                if stats.total_symbols > 0 or stats.total_footprints > 0:
                    logger.info("Existing libraries loaded successfully")
                    with self.lock:
                        self.libraries_loaded = True
                        self.initialization_status["libraries_loaded"] = len(stats.libraries)
                        self.initialization_status["total_libraries"] = len(stats.libraries)
                    return
            
        except Exception as e:
            logger.error(f"Error checking existing libraries: {e}")
    
    async def _download_libraries(self, force_download: bool = False):
        """Download or update libraries"""
        # Check if we need to download
        if self.libraries_loaded and not force_download:
            logger.info("Libraries already loaded, skipping download")
            return
        
        logger.info("Downloading KiCad libraries...")
        
        # Use the library manager to download
        status = await self.library_manager.download_official_libraries(force_download)
        
        # Check results
        success_count = 0
        for lib_name, lib_status in status.items():
            if lib_status.status == 'completed':
                success_count += 1
                logger.info(f"Successfully downloaded {lib_name}")
            else:
                logger.error(f"Failed to download {lib_name}: {lib_status.error}")
        
        with self.lock:
            self.initialization_status.update({
                "libraries_loaded": success_count,
                "total_libraries": len(status)
            })
        
        if success_count == 0:
            raise Exception("No libraries were downloaded successfully")
        
        self.libraries_loaded = True
        logger.info(f"Downloaded {success_count}/{len(status)} libraries")
    
    async def _build_search_indexes(self, force_rebuild: bool = False):
        """Build search indexes for fast component lookup"""
        logger.info("Building search indexes...")
        
        # Check if indexes already exist
        index_file = self.library_dir / "indexes" / "master_index.json"
        if index_file.exists() and not force_rebuild:
            logger.info("Search indexes already exist")
            return
        
        try:
            # Create indexes directory
            (self.library_dir / "indexes").mkdir(exist_ok=True)
            
            # Get library statistics
            stats = self.library_manager.get_library_stats()
            
            # Build master index
            master_index = {
                "created_at": datetime.now().isoformat(),
                "total_symbols": stats.total_symbols,
                "total_footprints": stats.total_footprints,
                "categories": {cat.value: count for cat, count in stats.categories.items()},
                "libraries": {name: {
                    "name": info.name,
                    "type": info.type.value,
                    "version": info.version,
                    "last_updated": info.last_updated.isoformat()
                } for name, info in stats.libraries.items()}
            }
            
            with open(index_file, 'w') as f:
                json.dump(master_index, f, indent=2)
            
            # Build category indexes
            for category in ComponentCategory:
                category_index = {
                    "category": category.value,
                    "symbols": [],
                    "footprints": [],
                    "created_at": datetime.now().isoformat()
                }
                
                # Get symbols for this category
                symbols = self.library_manager.search_symbols("", category=category, max_results=1000)
                category_index["symbols"] = [
                    {
                        "name": s.name,
                        "library": s.library_name,
                        "reference": s.reference,
                        "keywords": s.keywords[:5]  # Limit keywords
                    } for s in symbols
                ]
                
                # Get footprints for this category
                footprints = self.library_manager.search_footprints("", category=category, max_results=1000)
                category_index["footprints"] = [
                    {
                        "name": f.name,
                        "library": f.library_name,
                        "description": f.description,
                        "tags": f.tags[:5]  # Limit tags
                    } for f in footprints
                ]
                
                # Save category index
                category_file = self.library_dir / "indexes" / f"{category.value}_index.json"
                with open(category_file, 'w') as f:
                    json.dump(category_index, f, indent=2)
            
            logger.info("Search indexes built successfully")
            
        except Exception as e:
            logger.error(f"Error building search indexes: {e}")
            raise
    
    async def _create_component_mappings(self, force_rebuild: bool = False):
        """Create intelligent component mappings"""
        logger.info("Creating component mappings...")
        
        try:
            # Get current mappings
            existing_mappings = self.library_manager.get_component_mappings()
            
            if existing_mappings and not force_rebuild:
                logger.info(f"Found {len(existing_mappings)} existing component mappings")
                return
            
            mappings_created = 0
            
            # Create basic mappings for common components
            common_mappings = [
                # Resistors
                ("R", "R_0805", 0.9, "standard"),
                ("R_Small", "R_0603", 0.9, "standard"),
                
                # Capacitors
                ("C", "C_0805", 0.9, "standard"),
                ("C_Small", "C_0603", 0.9, "standard"),
                
                # LEDs
                ("LED", "LED_0805", 0.9, "standard"),
                ("LED_Small", "LED_0603", 0.9, "standard"),
                
                # Basic ICs
                ("Microcontroller", "QFP-32", 0.8, "generic"),
                ("Amplifier", "SOIC-8", 0.8, "generic"),
            ]
            
            for symbol_name, footprint_name, confidence, mapping_type in common_mappings:
                success = self.library_manager.add_component_mapping(
                    symbol_name, footprint_name, confidence, mapping_type,
                    "Auto-generated standard mapping"
                )
                if success:
                    mappings_created += 1
            
            logger.info(f"Created {mappings_created} component mappings")
            
        except Exception as e:
            logger.error(f"Error creating component mappings: {e}")
            # Don't raise here, mappings are optional
    
    async def _finalize_initialization(self, unused_param: bool = False):
        """Finalize initialization and cleanup"""
        logger.info("Finalizing initialization...")
        
        try:
            # Create final status file
            status_file = self.library_dir / "metadata" / "initialization_status.json"
            status_data = {
                "initialized_at": datetime.now().isoformat(),
                "libraries_loaded": self.libraries_loaded,
                "initialization_complete": True,
                "next_update_check": (datetime.now() + timedelta(hours=self.auto_update_interval)).isoformat(),
                "stats": self.library_manager.get_library_stats().model_dump()
            }
            
            with open(status_file, 'w') as f:
                json.dump(status_data, f, indent=2)
            
            # Schedule next update check
            self.last_update_check = datetime.now()
            
            logger.info("Library initialization finalized")
            
        except Exception as e:
            logger.error(f"Error finalizing initialization: {e}")
            # Don't raise here, initialization is mostly complete
    
    async def _notify_callbacks(self, step_name: str, step_num: int, total_steps: int):
        """Notify registered callbacks about progress"""
        for callback in self.update_callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback(step_name, step_num, total_steps)
                else:
                    callback(step_name, step_num, total_steps)
            except Exception as e:
                logger.error(f"Error in update callback: {e}")
    
    def add_update_callback(self, callback: Callable):
        """Add a callback to be notified of initialization progress"""
        self.update_callbacks.append(callback)
    
    def get_initialization_status(self) -> Dict[str, any]:
        """Get current initialization status"""
        with self.lock:
            return self.initialization_status.copy()
    
    def is_initialized(self) -> bool:
        """Check if initialization is complete"""
        with self.lock:
            return self.initialization_complete
    
    def are_libraries_loaded(self) -> bool:
        """Check if libraries are loaded and ready"""
        with self.lock:
            return self.libraries_loaded
    
    async def check_for_updates(self, force_check: bool = False) -> bool:
        """Check if libraries need updating"""
        if not force_check and self.last_update_check:
            time_since_check = datetime.now() - self.last_update_check
            if time_since_check < timedelta(hours=self.auto_update_interval):
                return False
        
        # Check if libraries are outdated
        metadata_file = self.library_dir / "metadata" / "library_metadata.json"
        if not metadata_file.exists():
            return True
        
        try:
            with open(metadata_file, 'r') as f:
                metadata = json.load(f)
            
            download_time = datetime.fromisoformat(metadata['download_info']['downloaded_at'])
            age = datetime.now() - download_time
            
            # Update if older than 7 days
            return age > timedelta(days=7)
            
        except Exception as e:
            logger.error(f"Error checking for updates: {e}")
            return True
    
    async def update_libraries(self, force_update: bool = False) -> Dict[str, LibraryUpdateStatus]:
        """Update libraries if needed"""
        logger.info("Updating libraries...")
        
        try:
            # Download updates
            status = await self.library_manager.download_official_libraries(force_update)
            
            # Rebuild indexes if successful
            if all(s.status == 'completed' for s in status.values()):
                await self._build_search_indexes(force_rebuild=True)
                self.last_update_check = datetime.now()
                logger.info("Libraries updated successfully")
            
            return status
            
        except Exception as e:
            logger.error(f"Error updating libraries: {e}")
            raise
    
    def get_library_stats(self) -> LibraryStats:
        """Get current library statistics"""
        return self.library_manager.get_library_stats()
    
    def get_library_manager(self) -> KiCadLibraryManager:
        """Get the library manager instance"""
        return self.library_manager
    
    @asynccontextmanager
    async def startup_context(self):
        """Context manager for application startup"""
        try:
            logger.info("Starting library initialization context")
            await self.initialize(background=True)
            yield self
        finally:
            logger.info("Cleaning up library initialization context")
            if self.background_task and not self.background_task.done():
                self.background_task.cancel()
                try:
                    await self.background_task
                except asyncio.CancelledError:
                    pass


# Global instance
library_initializer = LibraryInitializer()


async def initialize_libraries(force_download: bool = False, background: bool = True) -> Dict[str, any]:
    """Initialize KiCad libraries (convenience function)"""
    return await library_initializer.initialize(force_download, background)


def get_library_manager() -> KiCadLibraryManager:
    """Get the library manager instance (convenience function)"""
    return library_initializer.get_library_manager()


def is_initialized() -> bool:
    """Check if libraries are initialized (convenience function)"""
    return library_initializer.is_initialized()


def get_initialization_status() -> Dict[str, any]:
    """Get initialization status (convenience function)"""
    return library_initializer.get_initialization_status()