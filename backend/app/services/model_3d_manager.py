"""
3D Model Manager Service

Handles 3D model extraction, caching, and integration for KiCad footprints.
Provides 3D preview generation and model management capabilities.
"""

import os
import json
import logging
import asyncio
import aiohttp
import hashlib
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import zipfile
from urllib.parse import urljoin, urlparse

logger = logging.getLogger(__name__)


class Model3DInfo:
    """Information about a 3D model"""
    def __init__(self, model_data: Dict[str, Any]):
        self.path = model_data.get('path', '')
        self.offset = model_data.get('offset', {'x': 0, 'y': 0, 'z': 0})
        self.scale = model_data.get('scale', {'x': 1, 'y': 1, 'z': 1})
        self.rotation = model_data.get('rotation', {'x': 0, 'y': 0, 'z': 0})
        self.opacity = model_data.get('opacity', 1.0)
        self.hide = model_data.get('hide', False)
        
    def to_dict(self) -> Dict[str, Any]:
        return {
            'path': self.path,
            'offset': self.offset,
            'scale': self.scale,
            'rotation': self.rotation,
            'opacity': self.opacity,
            'hide': self.hide
        }


class Model3DManager:
    """Manages 3D models for KiCad footprints"""
    
    def __init__(self, cache_dir: str = None):
        self.cache_dir = Path(cache_dir) if cache_dir else Path.home() / '.kicad_cache' / '3d_models'
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Model cache and metadata
        self.model_cache: Dict[str, Dict[str, Any]] = {}
        self.model_metadata: Dict[str, Dict[str, Any]] = {}
        
        # 3D model repositories
        self.model_repos = {
            'kicad_official': 'https://gitlab.com/kicad/libraries/kicad-packages3D/-/archive/master/kicad-packages3D-master.zip',
            'kicad_contrib': 'https://github.com/KiCad/kicad-packages3D/archive/refs/heads/master.zip'
        }
        
        # Supported 3D model formats
        self.supported_formats = {'.wrl', '.step', '.stp', '.x3d', '.3mf', '.stl'}
        
        # Load existing cache
        self._load_cache()
    
    def _load_cache(self):
        """Load 3D model cache from disk"""
        try:
            cache_file = self.cache_dir / 'model_cache.json'
            if cache_file.exists():
                with open(cache_file, 'r') as f:
                    cache_data = json.load(f)
                    self.model_cache = cache_data.get('models', {})
                    self.model_metadata = cache_data.get('metadata', {})
                    logger.info(f"Loaded {len(self.model_cache)} 3D models from cache")
        except Exception as e:
            logger.warning(f"Failed to load 3D model cache: {e}")
    
    def _save_cache(self):
        """Save 3D model cache to disk"""
        try:
            cache_file = self.cache_dir / 'model_cache.json'
            cache_data = {
                'models': self.model_cache,
                'metadata': self.model_metadata,
                'last_updated': datetime.now().isoformat()
            }
            with open(cache_file, 'w') as f:
                json.dump(cache_data, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save 3D model cache: {e}")
    
    async def extract_3d_models_from_footprint(self, footprint_data: Dict[str, Any]) -> List[Model3DInfo]:
        """Extract 3D model references from footprint data"""
        models = []
        
        try:
            # Parse footprint S-expression data for 3D models
            if 'models' in footprint_data:
                for model_data in footprint_data['models']:
                    model_info = Model3DInfo(model_data)
                    models.append(model_info)
            
            # Look for model references in footprint graphics
            elif 'graphics' in footprint_data:
                for graphic in footprint_data['graphics']:
                    if graphic.get('type') == 'model':
                        model_info = Model3DInfo(graphic)
                        models.append(model_info)
            
            # Parse from raw S-expression if available
            elif 'sexp_content' in footprint_data:
                models.extend(self._parse_models_from_sexp(footprint_data['sexp_content']))
                
        except Exception as e:
            logger.error(f"Failed to extract 3D models from footprint: {e}")
        
        return models
    
    def _parse_models_from_sexp(self, sexp_content: str) -> List[Model3DInfo]:
        """Parse 3D model references from S-expression content"""
        models = []
        
        try:
            # Simple S-expression parsing for model entries
            lines = sexp_content.split('\n')
            current_model = None
            
            for line in lines:
                line = line.strip()
                
                if line.startswith('(model '):
                    # Extract model path
                    path_start = line.find('"') + 1
                    path_end = line.rfind('"')
                    if path_start > 0 and path_end > path_start:
                        model_path = line[path_start:path_end]
                        current_model = {'path': model_path}
                
                elif current_model and line.startswith('(offset '):
                    # Parse offset values
                    offset_data = self._parse_xyz_values(line)
                    if offset_data:
                        current_model['offset'] = offset_data
                
                elif current_model and line.startswith('(scale '):
                    # Parse scale values
                    scale_data = self._parse_xyz_values(line)
                    if scale_data:
                        current_model['scale'] = scale_data
                
                elif current_model and line.startswith('(rotate '):
                    # Parse rotation values
                    rotation_data = self._parse_xyz_values(line)
                    if rotation_data:
                        current_model['rotation'] = rotation_data
                
                elif current_model and line == ')':
                    # End of model definition
                    models.append(Model3DInfo(current_model))
                    current_model = None
                    
        except Exception as e:
            logger.error(f"Failed to parse 3D models from S-expression: {e}")
        
        return models
    
    def _parse_xyz_values(self, line: str) -> Optional[Dict[str, float]]:
        """Parse XYZ coordinate values from S-expression line"""
        try:
            # Extract coordinate values
            coords = {}
            parts = line.split()
            
            for i, part in enumerate(parts):
                if part.startswith('(xyz'):
                    # Extract x, y, z values
                    if i + 3 < len(parts):
                        coords['x'] = float(parts[i + 1])
                        coords['y'] = float(parts[i + 2])
                        coords['z'] = float(parts[i + 3].rstrip(')'))
                        return coords
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to parse XYZ values: {e}")
            return None
    
    async def download_3d_model(self, model_path: str, force_download: bool = False) -> Optional[str]:
        """Download a 3D model file and return local path"""
        try:
            # Generate cache key
            cache_key = hashlib.md5(model_path.encode()).hexdigest()
            local_path = self.cache_dir / f"{cache_key}.{self._get_file_extension(model_path)}"
            
            # Check if already cached
            if not force_download and local_path.exists():
                return str(local_path)
            
            # Try to download from various sources
            downloaded = False
            
            # Try official KiCad repository
            for repo_name, repo_url in self.model_repos.items():
                try:
                    model_url = self._resolve_model_url(model_path, repo_url)
                    if model_url:
                        success = await self._download_file(model_url, local_path)
                        if success:
                            downloaded = True
                            break
                except Exception as e:
                    logger.debug(f"Failed to download from {repo_name}: {e}")
            
            # Try direct download if path looks like URL
            if not downloaded and model_path.startswith(('http://', 'https://')):
                try:
                    success = await self._download_file(model_path, local_path)
                    if success:
                        downloaded = True
                except Exception as e:
                    logger.debug(f"Failed direct download: {e}")
            
            if downloaded:
                # Update cache metadata
                self.model_cache[cache_key] = {
                    'original_path': model_path,
                    'local_path': str(local_path),
                    'downloaded_at': datetime.now().isoformat(),
                    'file_size': local_path.stat().st_size if local_path.exists() else 0
                }
                self._save_cache()
                return str(local_path)
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to download 3D model {model_path}: {e}")
            return None
    
    def _resolve_model_url(self, model_path: str, repo_url: str) -> Optional[str]:
        """Resolve model path to downloadable URL"""
        try:
            # Handle KiCad variable substitution
            if model_path.startswith('${KICAD'):
                # Replace KiCad variables with repository paths
                model_path = model_path.replace('${KICAD6_3DMODEL_DIR}', '')
                model_path = model_path.replace('${KICAD7_3DMODEL_DIR}', '')
                model_path = model_path.replace('${KISYS3DMOD}', '')
                model_path = model_path.lstrip('/')
            
            # Construct full URL
            if repo_url.endswith('.zip'):
                # For zip repositories, construct the path within the zip
                base_url = repo_url.replace('.zip', '/raw/master/')
                return urljoin(base_url, model_path)
            else:
                return urljoin(repo_url, model_path)
                
        except Exception as e:
            logger.error(f"Failed to resolve model URL: {e}")
            return None
    
    async def _download_file(self, url: str, local_path: Path) -> bool:
        """Download file from URL to local path"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as response:
                    if response.status == 200:
                        with open(local_path, 'wb') as f:
                            async for chunk in response.content.iter_chunked(8192):
                                f.write(chunk)
                        return True
                    else:
                        logger.debug(f"Download failed with status {response.status}: {url}")
                        return False
                        
        except Exception as e:
            logger.error(f"Failed to download {url}: {e}")
            return False
    
    def _get_file_extension(self, path: str) -> str:
        """Extract file extension from path"""
        return Path(path).suffix.lower() or '.wrl'
    
    async def generate_3d_preview(self, model_path: str, preview_size: Tuple[int, int] = (400, 300)) -> Optional[Dict[str, Any]]:
        """Generate 3D preview data for a model"""
        try:
            # Download model if not cached
            local_path = await self.download_3d_model(model_path)
            if not local_path:
                return None
            
            # Generate preview metadata
            preview_data = {
                'model_path': model_path,
                'local_path': local_path,
                'preview_size': preview_size,
                'generated_at': datetime.now().isoformat(),
                'file_size': Path(local_path).stat().st_size,
                'format': self._get_file_extension(model_path)
            }
            
            # Extract basic model information
            model_info = await self._extract_model_info(local_path)
            if model_info:
                preview_data.update(model_info)
            
            return preview_data
            
        except Exception as e:
            logger.error(f"Failed to generate 3D preview for {model_path}: {e}")
            return None
    
    async def _extract_model_info(self, local_path: str) -> Optional[Dict[str, Any]]:
        """Extract basic information from 3D model file"""
        try:
            path = Path(local_path)
            
            info = {
                'file_size': path.stat().st_size,
                'format': path.suffix.lower(),
                'last_modified': datetime.fromtimestamp(path.stat().st_mtime).isoformat()
            }
            
            # Format-specific information extraction
            if path.suffix.lower() == '.wrl':
                info.update(await self._extract_wrl_info(local_path))
            elif path.suffix.lower() in ['.step', '.stp']:
                info.update(await self._extract_step_info(local_path))
            elif path.suffix.lower() == '.stl':
                info.update(await self._extract_stl_info(local_path))
            
            return info
            
        except Exception as e:
            logger.error(f"Failed to extract model info: {e}")
            return None
    
    async def _extract_wrl_info(self, local_path: str) -> Dict[str, Any]:
        """Extract information from VRML (.wrl) file"""
        try:
            with open(local_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(1024)  # Read first 1KB
            
            info = {}
            
            # Look for VRML version
            if '#VRML' in content:
                version_line = next((line for line in content.split('\n') if '#VRML' in line), '')
                info['vrml_version'] = version_line.strip()
            
            # Look for title or description
            lines = content.split('\n')[:20]  # First 20 lines
            for line in lines:
                if 'title' in line.lower() or 'description' in line.lower():
                    info['description'] = line.strip()
                    break
            
            return info
            
        except Exception as e:
            logger.error(f"Failed to extract WRL info: {e}")
            return {}
    
    async def _extract_step_info(self, local_path: str) -> Dict[str, Any]:
        """Extract information from STEP (.step/.stp) file"""
        try:
            with open(local_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read(1024)  # Read first 1KB
            
            info = {}
            
            # Look for STEP format identifier
            if 'ISO-10303' in content:
                info['step_format'] = 'ISO-10303'
            
            # Extract basic header information
            lines = content.split('\n')[:10]
            for line in lines:
                if line.startswith('FILE_DESCRIPTION'):
                    info['description'] = line.strip()
                elif line.startswith('FILE_NAME'):
                    info['file_name'] = line.strip()
            
            return info
            
        except Exception as e:
            logger.error(f"Failed to extract STEP info: {e}")
            return {}
    
    async def _extract_stl_info(self, local_path: str) -> Dict[str, Any]:
        """Extract information from STL file"""
        try:
            with open(local_path, 'rb') as f:
                header = f.read(80)
            
            info = {}
            
            # Check if ASCII or binary STL
            if header.startswith(b'solid'):
                info['stl_format'] = 'ascii'
                try:
                    header_text = header.decode('utf-8', errors='ignore')
                    info['solid_name'] = header_text[5:].strip()
                except:
                    pass
            else:
                info['stl_format'] = 'binary'
                # Binary STL has triangle count at bytes 80-84
                try:
                    with open(local_path, 'rb') as f:
                        f.seek(80)
                        triangle_count = int.from_bytes(f.read(4), 'little')
                        info['triangle_count'] = triangle_count
                except:
                    pass
            
            return info
            
        except Exception as e:
            logger.error(f"Failed to extract STL info: {e}")
            return {}
    
    async def get_footprint_3d_models(self, footprint_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Get all 3D models for a footprint with preview data"""
        try:
            models = await self.extract_3d_models_from_footprint(footprint_data)
            
            model_data = []
            for model in models:
                model_info = model.to_dict()
                
                # Try to get preview data
                preview_data = await self.generate_3d_preview(model.path)
                if preview_data:
                    model_info['preview'] = preview_data
                
                model_data.append(model_info)
            
            return model_data
            
        except Exception as e:
            logger.error(f"Failed to get footprint 3D models: {e}")
            return []
    
    async def download_model_repository(self, repo_name: str, force_update: bool = False) -> bool:
        """Download and cache a complete 3D model repository"""
        try:
            if repo_name not in self.model_repos:
                logger.error(f"Unknown repository: {repo_name}")
                return False
            
            repo_url = self.model_repos[repo_name]
            repo_dir = self.cache_dir / repo_name
            
            # Check if already downloaded
            if not force_update and repo_dir.exists():
                logger.info(f"Repository {repo_name} already downloaded")
                return True
            
            # Create temporary directory for download
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir) / f"{repo_name}.zip"
                
                # Download repository
                logger.info(f"Downloading repository {repo_name}...")
                success = await self._download_file(repo_url, temp_path)
                
                if success:
                    # Extract zip file
                    with zipfile.ZipFile(temp_path, 'r') as zip_ref:
                        zip_ref.extractall(temp_dir)
                    
                    # Move extracted files to cache directory
                    extracted_dirs = [d for d in Path(temp_dir).iterdir() if d.is_dir()]
                    if extracted_dirs:
                        src_dir = extracted_dirs[0]
                        if repo_dir.exists():
                            # Remove existing directory
                            import shutil
                            shutil.rmtree(repo_dir)
                        
                        # Move to final location
                        import shutil
                        shutil.move(str(src_dir), str(repo_dir))
                        
                        logger.info(f"Repository {repo_name} downloaded successfully")
                        return True
                    else:
                        logger.error(f"No extracted directory found for {repo_name}")
                        return False
                else:
                    logger.error(f"Failed to download repository {repo_name}")
                    return False
                    
        except Exception as e:
            logger.error(f"Failed to download model repository {repo_name}: {e}")
            return False
    
    def get_cached_models(self) -> List[Dict[str, Any]]:
        """Get list of all cached 3D models"""
        return [
            {
                'cache_key': key,
                'original_path': info['original_path'],
                'local_path': info['local_path'],
                'downloaded_at': info['downloaded_at'],
                'file_size': info['file_size']
            }
            for key, info in self.model_cache.items()
        ]
    
    def clear_cache(self, older_than_days: int = None):
        """Clear 3D model cache"""
        try:
            if older_than_days is None:
                # Clear all cache
                import shutil
                shutil.rmtree(self.cache_dir)
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                self.model_cache.clear()
                self.model_metadata.clear()
                logger.info("Cleared all 3D model cache")
            else:
                # Clear old cache entries
                cutoff_date = datetime.now() - timedelta(days=older_than_days)
                
                keys_to_remove = []
                for key, info in self.model_cache.items():
                    try:
                        downloaded_at = datetime.fromisoformat(info['downloaded_at'])
                        if downloaded_at < cutoff_date:
                            # Remove local file
                            local_path = Path(info['local_path'])
                            if local_path.exists():
                                local_path.unlink()
                            keys_to_remove.append(key)
                    except Exception as e:
                        logger.warning(f"Failed to check cache entry {key}: {e}")
                
                # Remove from cache
                for key in keys_to_remove:
                    del self.model_cache[key]
                
                logger.info(f"Cleared {len(keys_to_remove)} old cache entries")
            
            self._save_cache()
            
        except Exception as e:
            logger.error(f"Failed to clear cache: {e}")
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get 3D model cache statistics"""
        try:
            total_size = sum(info['file_size'] for info in self.model_cache.values())
            
            return {
                'total_models': len(self.model_cache),
                'total_size_mb': total_size / (1024 * 1024),
                'cache_dir': str(self.cache_dir),
                'supported_formats': list(self.supported_formats),
                'repositories': list(self.model_repos.keys())
            }
            
        except Exception as e:
            logger.error(f"Failed to get cache stats: {e}")
            return {}