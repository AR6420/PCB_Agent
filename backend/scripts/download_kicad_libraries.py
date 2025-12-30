#!/usr/bin/env python3
"""
KiCad Library Downloader

Downloads official KiCad libraries and 3D models from GitLab repositories.
Supports incremental updates and parallel downloads for better performance.
"""

import os
import sys
import asyncio
import aiohttp
import aiofiles
import logging
import json
import zipfile
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import hashlib
import tempfile
from concurrent.futures import ThreadPoolExecutor
import argparse

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    import git
    from git import Repo
    GIT_AVAILABLE = True
except ImportError:
    GIT_AVAILABLE = False
    print("Warning: GitPython not available - using direct download")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('library_download.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class KiCadLibraryDownloader:
    """Downloads and manages KiCad libraries"""
    
    def __init__(self, download_dir: str = None):
        self.download_dir = Path(download_dir) if download_dir else Path.home() / '.kicad_libraries'
        self.download_dir.mkdir(parents=True, exist_ok=True)
        
        # KiCad official repositories
        self.repositories = {
            'symbols': {
                'url': 'https://gitlab.com/kicad/libraries/kicad-symbols.git',
                'zip_url': 'https://gitlab.com/kicad/libraries/kicad-symbols/-/archive/master/kicad-symbols-master.zip',
                'description': 'Official KiCad schematic symbols',
                'size_estimate_mb': 50
            },
            'footprints': {
                'url': 'https://gitlab.com/kicad/libraries/kicad-footprints.git',
                'zip_url': 'https://gitlab.com/kicad/libraries/kicad-footprints/-/archive/master/kicad-footprints-master.zip',
                'description': 'Official KiCad PCB footprints',
                'size_estimate_mb': 150
            },
            'packages3d': {
                'url': 'https://gitlab.com/kicad/libraries/kicad-packages3D.git',
                'zip_url': 'https://gitlab.com/kicad/libraries/kicad-packages3D/-/archive/master/kicad-packages3D-master.zip',
                'description': 'Official KiCad 3D models',
                'size_estimate_mb': 800
            },
            'templates': {
                'url': 'https://gitlab.com/kicad/libraries/kicad-templates.git',
                'zip_url': 'https://gitlab.com/kicad/libraries/kicad-templates/-/archive/master/kicad-templates-master.zip',
                'description': 'KiCad project templates',
                'size_estimate_mb': 10
            }
        }
        
        # Download status tracking
        self.download_status = {}
        self.session = None
        
        # Statistics
        self.stats = {
            'downloads_started': 0,
            'downloads_completed': 0,
            'downloads_failed': 0,
            'total_bytes_downloaded': 0,
            'start_time': None,
            'end_time': None
        }
    
    async def __aenter__(self):
        """Async context manager entry"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=3600),  # 1 hour timeout
            connector=aiohttp.TCPConnector(limit=10)
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
    
    def _get_repo_dir(self, repo_name: str) -> Path:
        """Get repository directory path"""
        return self.download_dir / repo_name
    
    def _get_info_file(self, repo_name: str) -> Path:
        """Get repository info file path"""
        return self.download_dir / f"{repo_name}_info.json"
    
    def _load_repo_info(self, repo_name: str) -> Dict:
        """Load repository information"""
        info_file = self._get_info_file(repo_name)
        if info_file.exists():
            try:
                with open(info_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to load repo info for {repo_name}: {e}")
        return {}
    
    def _save_repo_info(self, repo_name: str, info: Dict):
        """Save repository information"""
        info_file = self._get_info_file(repo_name)
        try:
            with open(info_file, 'w') as f:
                json.dump(info, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Failed to save repo info for {repo_name}: {e}")
    
    def _calculate_dir_hash(self, directory: Path) -> str:
        """Calculate hash of directory contents"""
        hasher = hashlib.sha256()
        
        try:
            for file_path in sorted(directory.rglob('*')):
                if file_path.is_file():
                    hasher.update(str(file_path.relative_to(directory)).encode())
                    with open(file_path, 'rb') as f:
                        for chunk in iter(lambda: f.read(4096), b''):
                            hasher.update(chunk)
        except Exception as e:
            logger.warning(f"Failed to calculate directory hash: {e}")
            return ''
        
        return hasher.hexdigest()
    
    async def check_repository_status(self, repo_name: str) -> Dict:
        """Check if repository needs updating"""
        repo_dir = self._get_repo_dir(repo_name)
        repo_info = self._load_repo_info(repo_name)
        
        status = {
            'exists': repo_dir.exists(),
            'has_content': False,
            'last_updated': repo_info.get('last_updated'),
            'current_hash': repo_info.get('content_hash'),
            'needs_update': True,
            'size_mb': 0
        }
        
        if repo_dir.exists():
            # Check if directory has content
            content_files = list(repo_dir.rglob('*'))
            status['has_content'] = len(content_files) > 10  # Arbitrary threshold
            
            # Calculate size
            total_size = sum(f.stat().st_size for f in content_files if f.is_file())
            status['size_mb'] = total_size / (1024 * 1024)
            
            # Check if update is needed (if last updated more than 7 days ago)
            if status['last_updated']:
                try:
                    last_updated = datetime.fromisoformat(status['last_updated'])
                    days_old = (datetime.now() - last_updated).days
                    status['needs_update'] = days_old > 7
                except:
                    status['needs_update'] = True
        
        return status
    
    async def download_with_git(self, repo_name: str, force: bool = False) -> bool:
        """Download repository using Git"""
        if not GIT_AVAILABLE:
            return False
        
        repo_config = self.repositories[repo_name]
        repo_dir = self._get_repo_dir(repo_name)
        
        try:
            if repo_dir.exists() and not force:
                # Try to update existing repository
                logger.info(f"Updating {repo_name} repository...")
                repo = Repo(repo_dir)
                origin = repo.remotes.origin
                origin.pull()
                logger.info(f"Successfully updated {repo_name}")
            else:
                # Clone new repository
                if repo_dir.exists():
                    shutil.rmtree(repo_dir)
                
                logger.info(f"Cloning {repo_name} repository...")
                Repo.clone_from(repo_config['url'], repo_dir, depth=1)
                logger.info(f"Successfully cloned {repo_name}")
            
            # Update repository info
            repo_info = {
                'method': 'git',
                'url': repo_config['url'],
                'last_updated': datetime.now().isoformat(),
                'content_hash': self._calculate_dir_hash(repo_dir),
                'description': repo_config['description']
            }
            self._save_repo_info(repo_name, repo_info)
            
            return True
            
        except Exception as e:
            logger.error(f"Git download failed for {repo_name}: {e}")
            return False
    
    async def download_with_zip(self, repo_name: str, force: bool = False) -> bool:
        """Download repository as ZIP file"""
        repo_config = self.repositories[repo_name]
        repo_dir = self._get_repo_dir(repo_name)
        
        try:
            # Check if we need to download
            if repo_dir.exists() and not force:
                status = await self.check_repository_status(repo_name)
                if status['has_content'] and not status['needs_update']:
                    logger.info(f"{repo_name} is up to date, skipping download")
                    return True
            
            logger.info(f"Downloading {repo_name} as ZIP...")
            
            # Download ZIP file
            async with self.session.get(repo_config['zip_url']) as response:
                if response.status != 200:
                    raise Exception(f"HTTP {response.status}: {response.reason}")
                
                # Create temporary file
                with tempfile.NamedTemporaryFile(suffix='.zip', delete=False) as temp_file:
                    temp_path = temp_file.name
                    
                    # Download with progress tracking
                    total_size = int(response.headers.get('content-length', 0))
                    downloaded = 0
                    
                    async for chunk in response.content.iter_chunked(8192):
                        temp_file.write(chunk)
                        downloaded += len(chunk)
                        
                        if total_size > 0:
                            progress = (downloaded / total_size) * 100
                            if downloaded % (1024 * 1024) == 0:  # Log every MB
                                logger.info(f"Downloaded {downloaded / (1024*1024):.1f}MB of {total_size / (1024*1024):.1f}MB ({progress:.1f}%)")
            
            # Extract ZIP file
            logger.info(f"Extracting {repo_name}...")
            
            if repo_dir.exists():
                shutil.rmtree(repo_dir)
            
            with zipfile.ZipFile(temp_path, 'r') as zip_ref:
                # Extract to temporary directory first
                with tempfile.TemporaryDirectory() as extract_dir:
                    zip_ref.extractall(extract_dir)
                    
                    # Find the extracted directory (usually has -master suffix)
                    extracted_dirs = [d for d in Path(extract_dir).iterdir() if d.is_dir()]
                    if extracted_dirs:
                        shutil.move(str(extracted_dirs[0]), str(repo_dir))
                    else:
                        raise Exception("No directory found in extracted ZIP")
            
            # Clean up temporary file
            os.unlink(temp_path)
            
            # Update repository info
            repo_info = {
                'method': 'zip',
                'url': repo_config['zip_url'],
                'last_updated': datetime.now().isoformat(),
                'content_hash': self._calculate_dir_hash(repo_dir),
                'description': repo_config['description'],
                'size_bytes': downloaded
            }
            self._save_repo_info(repo_name, repo_info)
            
            self.stats['total_bytes_downloaded'] += downloaded
            logger.info(f"Successfully downloaded and extracted {repo_name}")
            
            return True
            
        except Exception as e:
            logger.error(f"ZIP download failed for {repo_name}: {e}")
            return False
    
    async def download_repository(self, repo_name: str, force: bool = False, use_git: bool = True) -> bool:
        """Download a single repository"""
        if repo_name not in self.repositories:
            logger.error(f"Unknown repository: {repo_name}")
            return False
        
        self.stats['downloads_started'] += 1
        self.download_status[repo_name] = 'downloading'
        
        try:
            # Try Git first if available and requested
            if use_git and GIT_AVAILABLE:
                success = await self.download_with_git(repo_name, force)
                if success:
                    self.download_status[repo_name] = 'completed'
                    self.stats['downloads_completed'] += 1
                    return True
                else:
                    logger.warning(f"Git download failed for {repo_name}, trying ZIP...")
            
            # Fall back to ZIP download
            success = await self.download_with_zip(repo_name, force)
            
            if success:
                self.download_status[repo_name] = 'completed'
                self.stats['downloads_completed'] += 1
            else:
                self.download_status[repo_name] = 'failed'
                self.stats['downloads_failed'] += 1
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to download {repo_name}: {e}")
            self.download_status[repo_name] = 'failed'
            self.stats['downloads_failed'] += 1
            return False
    
    async def download_all_repositories(self, force: bool = False, use_git: bool = True, 
                                     repos: List[str] = None) -> Dict[str, bool]:
        """Download all or specified repositories"""
        self.stats['start_time'] = datetime.now()
        
        # Determine which repositories to download
        repos_to_download = repos if repos else list(self.repositories.keys())
        
        # Validate repository names
        invalid_repos = [r for r in repos_to_download if r not in self.repositories]
        if invalid_repos:
            logger.error(f"Invalid repository names: {invalid_repos}")
            return {}
        
        logger.info(f"Starting download of {len(repos_to_download)} repositories: {repos_to_download}")
        
        # Download repositories in parallel (limit concurrent downloads)
        semaphore = asyncio.Semaphore(3)  # Max 3 concurrent downloads
        
        async def download_with_semaphore(repo_name):
            async with semaphore:
                return await self.download_repository(repo_name, force, use_git)
        
        # Execute downloads
        tasks = [download_with_semaphore(repo) for repo in repos_to_download]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Compile results
        download_results = {}
        for repo_name, result in zip(repos_to_download, results):
            if isinstance(result, Exception):
                logger.error(f"Download task failed for {repo_name}: {result}")
                download_results[repo_name] = False
            else:
                download_results[repo_name] = result
        
        self.stats['end_time'] = datetime.now()
        
        # Print summary
        self._print_download_summary(download_results)
        
        return download_results
    
    def _print_download_summary(self, results: Dict[str, bool]):
        """Print download summary"""
        total_time = (self.stats['end_time'] - self.stats['start_time']).total_seconds()
        
        print("\n" + "="*60)
        print("DOWNLOAD SUMMARY")
        print("="*60)
        
        for repo_name, success in results.items():
            status = "✅ SUCCESS" if success else "❌ FAILED"
            repo_dir = self._get_repo_dir(repo_name)
            
            if repo_dir.exists():
                file_count = len(list(repo_dir.rglob('*')))
                size_mb = sum(f.stat().st_size for f in repo_dir.rglob('*') if f.is_file()) / (1024 * 1024)
                print(f"{status} {repo_name:<15} ({file_count:>5} files, {size_mb:>6.1f} MB)")
            else:
                print(f"{status} {repo_name:<15} (not downloaded)")
        
        print("-"*60)
        print(f"Total repositories: {len(results)}")
        print(f"Successful: {sum(results.values())}")
        print(f"Failed: {len(results) - sum(results.values())}")
        print(f"Total time: {total_time:.1f} seconds")
        print(f"Data downloaded: {self.stats['total_bytes_downloaded'] / (1024*1024):.1f} MB")
        print("="*60)
    
    def get_library_status(self) -> Dict[str, Dict]:
        """Get status of all libraries"""
        status = {}
        
        for repo_name in self.repositories.keys():
            repo_dir = self._get_repo_dir(repo_name)
            repo_info = self._load_repo_info(repo_name)
            
            if repo_dir.exists():
                file_count = len(list(repo_dir.rglob('*')))
                total_size = sum(f.stat().st_size for f in repo_dir.rglob('*') if f.is_file())
                
                # Count specific file types
                symbol_files = len(list(repo_dir.glob('**/*.kicad_sym')))
                footprint_files = len(list(repo_dir.glob('**/*.kicad_mod')))
                model_files = len(list(repo_dir.glob('**/*.wrl'))) + len(list(repo_dir.glob('**/*.step')))
                
                status[repo_name] = {
                    'exists': True,
                    'path': str(repo_dir),
                    'last_updated': repo_info.get('last_updated'),
                    'method': repo_info.get('method'),
                    'file_count': file_count,
                    'size_mb': total_size / (1024 * 1024),
                    'symbol_files': symbol_files,
                    'footprint_files': footprint_files,
                    'model_files': model_files,
                    'description': self.repositories[repo_name]['description']
                }
            else:
                status[repo_name] = {
                    'exists': False,
                    'description': self.repositories[repo_name]['description']
                }
        
        return status


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Download KiCad libraries')
    parser.add_argument('--repos', nargs='+', 
                       choices=list(KiCadLibraryDownloader({}).repositories.keys()) + ['all'],
                       default=['all'],
                       help='Repositories to download (default: all)')
    parser.add_argument('--force', action='store_true',
                       help='Force re-download even if libraries exist')
    parser.add_argument('--no-git', action='store_true',
                       help='Disable Git and use ZIP downloads only')
    parser.add_argument('--download-dir', type=str,
                       help='Directory to download libraries to')
    parser.add_argument('--status', action='store_true',
                       help='Show library status and exit')
    
    args = parser.parse_args()
    
    # Resolve repository list
    if 'all' in args.repos:
        repos_to_download = None  # Download all
    else:
        repos_to_download = args.repos
    
    async def run_download():
        async with KiCadLibraryDownloader(args.download_dir) as downloader:
            if args.status:
                # Show status and exit
                status = downloader.get_library_status()
                print("\nLIBRARY STATUS")
                print("="*60)
                for repo_name, info in status.items():
                    if info['exists']:
                        print(f"✅ {repo_name:<15} {info['size_mb']:>6.1f} MB ({info['file_count']} files)")
                        print(f"   Last updated: {info.get('last_updated', 'Unknown')}")
                        if repo_name == 'symbols':
                            print(f"   Symbol files: {info['symbol_files']}")
                        elif repo_name == 'footprints':
                            print(f"   Footprint files: {info['footprint_files']}")
                        elif repo_name == 'packages3d':
                            print(f"   3D model files: {info['model_files']}")
                    else:
                        print(f"❌ {repo_name:<15} Not downloaded")
                return
            
            # Download repositories
            results = await downloader.download_all_repositories(
                force=args.force,
                use_git=not args.no_git,
                repos=repos_to_download
            )
            
            # Exit with error code if any downloads failed
            if not all(results.values()):
                sys.exit(1)
    
    # Run the download
    try:
        asyncio.run(run_download())
    except KeyboardInterrupt:
        logger.info("Download interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Download failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()