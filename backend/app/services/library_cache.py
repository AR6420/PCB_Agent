"""
Library Caching System

High-performance caching system for parsed symbols, footprints, and search data.
Handles incremental updates and optimizes library loading performance.
"""

import asyncio
import json
import logging
import hashlib
import pickle
import gzip
from typing import Dict, List, Optional, Any, Union, Tuple
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
from dataclasses import dataclass, asdict
from collections import OrderedDict
import threading
import weakref

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Cache entry with metadata"""
    key: str
    data: Any
    size: int
    created_at: datetime
    last_accessed: datetime
    access_count: int
    expiry: Optional[datetime] = None
    version: str = "1.0"
    source_hash: Optional[str] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class CacheStats:
    """Cache statistics"""
    total_entries: int
    total_size: int
    hit_count: int
    miss_count: int
    eviction_count: int
    memory_usage: int
    disk_usage: int
    hit_rate: float
    average_access_time: float


class LRUCache:
    """Thread-safe LRU cache implementation"""
    
    def __init__(self, max_size: int = 1000):
        self.max_size = max_size
        self.cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self.lock = threading.RLock()
        self.stats = {
            'hits': 0,
            'misses': 0,
            'evictions': 0,
            'total_access_time': 0.0,
            'access_count': 0
        }
    
    def get(self, key: str) -> Optional[Any]:
        """Get item from cache"""
        start_time = datetime.now()
        
        with self.lock:
            if key in self.cache:
                # Move to end (most recently used)
                entry = self.cache.pop(key)
                entry.last_accessed = datetime.now()
                entry.access_count += 1
                self.cache[key] = entry
                
                self.stats['hits'] += 1
                access_time = (datetime.now() - start_time).total_seconds()
                self.stats['total_access_time'] += access_time
                self.stats['access_count'] += 1
                
                return entry.data
            else:
                self.stats['misses'] += 1
                return None
    
    def put(self, key: str, data: Any, **kwargs) -> None:
        """Put item in cache"""
        with self.lock:
            # Calculate size
            try:
                size = len(pickle.dumps(data))
            except:
                size = len(str(data))
            
            # Create cache entry
            entry = CacheEntry(
                key=key,
                data=data,
                size=size,
                created_at=datetime.now(),
                last_accessed=datetime.now(),
                access_count=0,
                **kwargs
            )
            
            # Remove existing entry if present
            if key in self.cache:
                del self.cache[key]
            
            # Add new entry
            self.cache[key] = entry
            
            # Evict if necessary
            while len(self.cache) > self.max_size:
                oldest_key = next(iter(self.cache))
                del self.cache[oldest_key]
                self.stats['evictions'] += 1
    
    def remove(self, key: str) -> bool:
        """Remove item from cache"""
        with self.lock:
            if key in self.cache:
                del self.cache[key]
                return True
            return False
    
    def clear(self) -> None:
        """Clear all cache entries"""
        with self.lock:
            self.cache.clear()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        with self.lock:
            total_requests = self.stats['hits'] + self.stats['misses']
            hit_rate = (self.stats['hits'] / total_requests) if total_requests > 0 else 0.0
            avg_access_time = (self.stats['total_access_time'] / self.stats['access_count']) if self.stats['access_count'] > 0 else 0.0
            
            return {
                'size': len(self.cache),
                'max_size': self.max_size,
                'hits': self.stats['hits'],
                'misses': self.stats['misses'],
                'evictions': self.stats['evictions'],
                'hit_rate': hit_rate,
                'average_access_time': avg_access_time,
                'total_size': sum(entry.size for entry in self.cache.values())
            }


class DiskCache:
    """Persistent disk-based cache"""
    
    def __init__(self, cache_dir: Path, max_size_mb: int = 1000):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.max_size_bytes = max_size_mb * 1024 * 1024
        
        # Index file for cache metadata
        self.index_file = self.cache_dir / 'cache_index.json'
        self.index: Dict[str, Dict[str, Any]] = {}
        self._load_index()
    
    def _load_index(self):
        """Load cache index from disk"""
        try:
            if self.index_file.exists():
                with open(self.index_file, 'r') as f:
                    self.index = json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load cache index: {e}")
            self.index = {}
    
    def _save_index(self):
        """Save cache index to disk"""
        try:
            with open(self.index_file, 'w') as f:
                json.dump(self.index, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save cache index: {e}")
    
    def _get_cache_file(self, key: str) -> Path:
        """Get cache file path for key"""
        # Use hash to avoid filesystem issues
        key_hash = hashlib.md5(key.encode()).hexdigest()
        return self.cache_dir / f"{key_hash}.cache"
    
    async def get(self, key: str) -> Optional[Any]:
        """Get item from disk cache"""
        try:
            if key not in self.index:
                return None
            
            cache_file = self._get_cache_file(key)
            if not cache_file.exists():
                # Clean up stale index entry
                del self.index[key]
                self._save_index()
                return None
            
            # Check expiry
            entry_info = self.index[key]
            if entry_info.get('expiry'):
                expiry = datetime.fromisoformat(entry_info['expiry'])
                if datetime.now() > expiry:
                    await self.remove(key)
                    return None
            
            # Load data
            with gzip.open(cache_file, 'rb') as f:
                data = pickle.load(f)
            
            # Update access info
            self.index[key]['last_accessed'] = datetime.now().isoformat()
            self.index[key]['access_count'] = entry_info.get('access_count', 0) + 1
            self._save_index()
            
            return data
            
        except Exception as e:
            logger.error(f"Failed to get from disk cache: {e}")
            return None
    
    async def put(self, key: str, data: Any, expiry: Optional[datetime] = None, metadata: Dict[str, Any] = None) -> bool:
        """Put item in disk cache"""
        try:
            cache_file = self._get_cache_file(key)
            
            # Serialize and compress data
            with gzip.open(cache_file, 'wb') as f:
                pickle.dump(data, f)
            
            # Update index
            file_size = cache_file.stat().st_size
            self.index[key] = {
                'file_path': str(cache_file),
                'size': file_size,
                'created_at': datetime.now().isoformat(),
                'last_accessed': datetime.now().isoformat(),
                'access_count': 0,
                'expiry': expiry.isoformat() if expiry else None,
                'metadata': metadata or {}
            }
            
            self._save_index()
            
            # Check if we need to evict old entries
            await self._cleanup_if_needed()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to put in disk cache: {e}")
            return False
    
    async def remove(self, key: str) -> bool:
        """Remove item from disk cache"""
        try:
            if key not in self.index:
                return False
            
            cache_file = self._get_cache_file(key)
            if cache_file.exists():
                cache_file.unlink()
            
            del self.index[key]
            self._save_index()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to remove from disk cache: {e}")
            return False
    
    async def _cleanup_if_needed(self):
        """Cleanup old cache entries if size limit exceeded"""
        try:
            total_size = sum(entry['size'] for entry in self.index.values())
            
            if total_size > self.max_size_bytes:
                # Sort by last accessed time and remove oldest
                sorted_entries = sorted(
                    self.index.items(),
                    key=lambda x: x[1]['last_accessed']
                )
                
                for key, entry in sorted_entries:
                    await self.remove(key)
                    total_size -= entry['size']
                    
                    if total_size <= self.max_size_bytes * 0.8:  # Leave some headroom
                        break
                        
        except Exception as e:
            logger.error(f"Cache cleanup failed: {e}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get disk cache statistics"""
        total_size = sum(entry['size'] for entry in self.index.values())
        total_files = len(self.index)
        
        return {
            'total_entries': total_files,
            'total_size_bytes': total_size,
            'total_size_mb': total_size / (1024 * 1024),
            'max_size_mb': self.max_size_bytes / (1024 * 1024),
            'cache_dir': str(self.cache_dir)
        }


class LibraryCacheManager:
    """Main library cache manager"""
    
    def __init__(self, cache_dir: str = None, memory_cache_size: int = 1000, disk_cache_size_mb: int = 1000):
        self.cache_dir = Path(cache_dir) if cache_dir else Path.home() / '.kicad_cache'
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize caches
        self.memory_cache = LRUCache(max_size=memory_cache_size)
        self.disk_cache = DiskCache(self.cache_dir / 'disk', max_size_mb=disk_cache_size_mb)
        
        # Cache categories
        self.symbol_cache = LRUCache(max_size=memory_cache_size // 4)
        self.footprint_cache = LRUCache(max_size=memory_cache_size // 4)
        self.search_cache = LRUCache(max_size=memory_cache_size // 4)
        self.parameter_cache = LRUCache(max_size=memory_cache_size // 4)
        
        # Cache statistics
        self.stats = {
            'cache_hits': 0,
            'cache_misses': 0,
            'cache_writes': 0,
            'cache_evictions': 0,
            'last_cleanup': datetime.now()
        }
        
        # Background cleanup task
        self._cleanup_task = None
        self._start_cleanup_task()
    
    def _start_cleanup_task(self):
        """Start background cleanup task"""
        async def cleanup_loop():
            while True:
                try:
                    await asyncio.sleep(3600)  # Run every hour
                    await self.cleanup_expired()
                except asyncio.CancelledError:
                    break
                except Exception as e:
                    logger.error(f"Cache cleanup error: {e}")
        
        self._cleanup_task = asyncio.create_task(cleanup_loop())
    
    async def get_symbol(self, library_name: str, symbol_name: str) -> Optional[Dict[str, Any]]:
        """Get cached symbol"""
        cache_key = f"symbol:{library_name}:{symbol_name}"
        
        # Try memory cache first
        data = self.symbol_cache.get(cache_key)
        if data is not None:
            self.stats['cache_hits'] += 1
            return data
        
        # Try disk cache
        data = await self.disk_cache.get(cache_key)
        if data is not None:
            # Promote to memory cache
            self.symbol_cache.put(cache_key, data)
            self.stats['cache_hits'] += 1
            return data
        
        self.stats['cache_misses'] += 1
        return None
    
    async def put_symbol(self, library_name: str, symbol_name: str, symbol_data: Dict[str, Any], 
                        expiry: Optional[datetime] = None) -> bool:
        """Cache symbol data"""
        cache_key = f"symbol:{library_name}:{symbol_name}"
        
        # Add to memory cache
        self.symbol_cache.put(cache_key, symbol_data, expiry=expiry)
        
        # Add to disk cache for persistence
        success = await self.disk_cache.put(cache_key, symbol_data, expiry=expiry)
        
        if success:
            self.stats['cache_writes'] += 1
        
        return success
    
    async def get_footprint(self, library_name: str, footprint_name: str) -> Optional[Dict[str, Any]]:
        """Get cached footprint"""
        cache_key = f"footprint:{library_name}:{footprint_name}"
        
        # Try memory cache first
        data = self.footprint_cache.get(cache_key)
        if data is not None:
            self.stats['cache_hits'] += 1
            return data
        
        # Try disk cache
        data = await self.disk_cache.get(cache_key)
        if data is not None:
            # Promote to memory cache
            self.footprint_cache.put(cache_key, data)
            self.stats['cache_hits'] += 1
            return data
        
        self.stats['cache_misses'] += 1
        return None
    
    async def put_footprint(self, library_name: str, footprint_name: str, footprint_data: Dict[str, Any],
                           expiry: Optional[datetime] = None) -> bool:
        """Cache footprint data"""
        cache_key = f"footprint:{library_name}:{footprint_name}"
        
        # Add to memory cache
        self.footprint_cache.put(cache_key, footprint_data, expiry=expiry)
        
        # Add to disk cache for persistence
        success = await self.disk_cache.put(cache_key, footprint_data, expiry=expiry)
        
        if success:
            self.stats['cache_writes'] += 1
        
        return success
    
    async def get_search_results(self, query: str, filters: Dict[str, Any] = None) -> Optional[List[Dict[str, Any]]]:
        """Get cached search results"""
        # Create cache key from query and filters
        cache_data = {'query': query, 'filters': filters or {}}
        cache_key = f"search:{hashlib.md5(json.dumps(cache_data, sort_keys=True).encode()).hexdigest()}"
        
        # Try memory cache first
        data = self.search_cache.get(cache_key)
        if data is not None:
            self.stats['cache_hits'] += 1
            return data
        
        # Try disk cache with shorter expiry for search results
        data = await self.disk_cache.get(cache_key)
        if data is not None:
            # Promote to memory cache
            self.search_cache.put(cache_key, data)
            self.stats['cache_hits'] += 1
            return data
        
        self.stats['cache_misses'] += 1
        return None
    
    async def put_search_results(self, query: str, results: List[Dict[str, Any]], 
                                filters: Dict[str, Any] = None, ttl_minutes: int = 60) -> bool:
        """Cache search results with TTL"""
        cache_data = {'query': query, 'filters': filters or {}}
        cache_key = f"search:{hashlib.md5(json.dumps(cache_data, sort_keys=True).encode()).hexdigest()}"
        
        # Search results expire faster
        expiry = datetime.now() + timedelta(minutes=ttl_minutes)
        
        # Add to memory cache
        self.search_cache.put(cache_key, results, expiry=expiry)
        
        # Add to disk cache
        success = await self.disk_cache.put(cache_key, results, expiry=expiry)
        
        if success:
            self.stats['cache_writes'] += 1
        
        return success
    
    async def get_component_parameters(self, component_id: str) -> Optional[List[Dict[str, Any]]]:
        """Get cached component parameters"""
        cache_key = f"parameters:{component_id}"
        
        # Try memory cache first
        data = self.parameter_cache.get(cache_key)
        if data is not None:
            self.stats['cache_hits'] += 1
            return data
        
        # Try disk cache
        data = await self.disk_cache.get(cache_key)
        if data is not None:
            # Promote to memory cache
            self.parameter_cache.put(cache_key, data)
            self.stats['cache_hits'] += 1
            return data
        
        self.stats['cache_misses'] += 1
        return None
    
    async def put_component_parameters(self, component_id: str, parameters: List[Dict[str, Any]],
                                      expiry: Optional[datetime] = None) -> bool:
        """Cache component parameters"""
        cache_key = f"parameters:{component_id}"
        
        # Add to memory cache
        self.parameter_cache.put(cache_key, parameters, expiry=expiry)
        
        # Add to disk cache
        success = await self.disk_cache.put(cache_key, parameters, expiry=expiry)
        
        if success:
            self.stats['cache_writes'] += 1
        
        return success
    
    async def invalidate_library(self, library_name: str) -> int:
        """Invalidate all cached data for a library"""
        invalidated_count = 0
        
        # Get all cache keys that start with library name
        symbol_prefix = f"symbol:{library_name}:"
        footprint_prefix = f"footprint:{library_name}:"
        
        # Remove from memory caches
        symbol_keys = [key for key in self.symbol_cache.cache.keys() if key.startswith(symbol_prefix)]
        footprint_keys = [key for key in self.footprint_cache.cache.keys() if key.startswith(footprint_prefix)]
        
        for key in symbol_keys:
            self.symbol_cache.remove(key)
            invalidated_count += 1
        
        for key in footprint_keys:
            self.footprint_cache.remove(key)
            invalidated_count += 1
        
        # Remove from disk cache
        disk_keys = [key for key in self.disk_cache.index.keys() 
                    if key.startswith(symbol_prefix) or key.startswith(footprint_prefix)]
        
        for key in disk_keys:
            await self.disk_cache.remove(key)
            invalidated_count += 1
        
        logger.info(f"Invalidated {invalidated_count} cache entries for library {library_name}")
        return invalidated_count
    
    async def invalidate_search_cache(self) -> int:
        """Invalidate all search cache entries"""
        invalidated_count = 0
        
        # Clear memory search cache
        search_keys = list(self.search_cache.cache.keys())
        for key in search_keys:
            self.search_cache.remove(key)
            invalidated_count += 1
        
        # Remove search entries from disk cache
        disk_search_keys = [key for key in self.disk_cache.index.keys() if key.startswith('search:')]
        for key in disk_search_keys:
            await self.disk_cache.remove(key)
            invalidated_count += 1
        
        logger.info(f"Invalidated {invalidated_count} search cache entries")
        return invalidated_count
    
    async def cleanup_expired(self) -> int:
        """Clean up expired cache entries"""
        cleaned_count = 0
        current_time = datetime.now()
        
        # Clean memory caches
        for cache in [self.symbol_cache, self.footprint_cache, self.search_cache, self.parameter_cache]:
            expired_keys = []
            with cache.lock:
                for key, entry in cache.cache.items():
                    if entry.expiry and current_time > entry.expiry:
                        expired_keys.append(key)
            
            for key in expired_keys:
                cache.remove(key)
                cleaned_count += 1
        
        # Disk cache cleanup happens automatically in _cleanup_if_needed
        
        self.stats['last_cleanup'] = current_time
        if cleaned_count > 0:
            logger.info(f"Cleaned up {cleaned_count} expired cache entries")
        
        return cleaned_count
    
    async def preload_library(self, library_name: str, symbols: List[Dict[str, Any]], 
                             footprints: List[Dict[str, Any]]) -> Tuple[int, int]:
        """Preload library data into cache"""
        symbols_cached = 0
        footprints_cached = 0
        
        # Cache symbols
        for symbol in symbols:
            symbol_name = symbol.get('name')
            if symbol_name:
                success = await self.put_symbol(library_name, symbol_name, symbol)
                if success:
                    symbols_cached += 1
        
        # Cache footprints
        for footprint in footprints:
            footprint_name = footprint.get('name')
            if footprint_name:
                success = await self.put_footprint(library_name, footprint_name, footprint)
                if success:
                    footprints_cached += 1
        
        logger.info(f"Preloaded {symbols_cached} symbols and {footprints_cached} footprints for library {library_name}")
        return symbols_cached, footprints_cached
    
    def get_cache_stats(self) -> CacheStats:
        """Get comprehensive cache statistics"""
        memory_stats = self.memory_cache.get_stats()
        disk_stats = self.disk_cache.get_stats()
        
        total_hits = self.stats['cache_hits']
        total_misses = self.stats['cache_misses']
        total_requests = total_hits + total_misses
        hit_rate = (total_hits / total_requests) if total_requests > 0 else 0.0
        
        return CacheStats(
            total_entries=memory_stats['size'] + disk_stats['total_entries'],
            total_size=memory_stats['total_size'] + disk_stats['total_size_bytes'],
            hit_count=total_hits,
            miss_count=total_misses,
            eviction_count=self.stats['cache_evictions'],
            memory_usage=memory_stats['total_size'],
            disk_usage=disk_stats['total_size_bytes'],
            hit_rate=hit_rate,
            average_access_time=memory_stats.get('average_access_time', 0.0)
        )
    
    async def shutdown(self):
        """Shutdown cache manager"""
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        
        # Final cleanup
        await self.cleanup_expired()
        
        logger.info("Cache manager shutdown complete")


# Cache warming utilities
class CacheWarmer:
    """Utilities for warming up the cache"""
    
    def __init__(self, cache_manager: LibraryCacheManager):
        self.cache_manager = cache_manager
    
    async def warm_popular_components(self, component_usage_stats: List[Dict[str, Any]]) -> int:
        """Warm cache with most popular components"""
        warmed_count = 0
        
        # Sort by usage and warm top N components
        sorted_components = sorted(component_usage_stats, key=lambda x: x.get('usage_count', 0), reverse=True)
        
        for component in sorted_components[:100]:  # Top 100 components
            library_name = component.get('library_name')
            symbol_name = component.get('symbol_name')
            footprint_name = component.get('footprint_name')
            
            # This would integrate with actual library loading
            # For now, just mark as an area for implementation
            warmed_count += 1
        
        return warmed_count
    
    async def warm_search_queries(self, popular_queries: List[str]) -> int:
        """Warm cache with popular search queries"""
        warmed_count = 0
        
        for query in popular_queries:
            # This would run actual searches and cache results
            # Implementation would depend on search engine integration
            warmed_count += 1
        
        return warmed_count