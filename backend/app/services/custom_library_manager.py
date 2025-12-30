"""
Custom Library Manager Service

Manages user-defined custom libraries, symbols, and footprints.
Provides functionality for creating, importing, and synchronizing custom components.
"""

import os
import json
import logging
import asyncio
import aiofiles
import shutil
from typing import Dict, List, Optional, Any, Union
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, asdict
import tempfile
import zipfile
from urllib.parse import urlparse
import hashlib

logger = logging.getLogger(__name__)


@dataclass
class CustomSymbol:
    """Custom symbol definition"""
    name: str
    library_name: str
    category: str
    description: str = ""
    reference: str = ""
    value: str = ""
    footprint: str = ""
    keywords: List[str] = None
    pins: List[Dict[str, Any]] = None
    graphics: List[Dict[str, Any]] = None
    properties: List[Dict[str, Any]] = None
    custom_properties: Dict[str, Any] = None
    created_by: str = ""
    created_at: str = ""
    modified_at: str = ""
    version: str = "1.0"
    
    def __post_init__(self):
        if self.keywords is None:
            self.keywords = []
        if self.pins is None:
            self.pins = []
        if self.graphics is None:
            self.graphics = []
        if self.properties is None:
            self.properties = []
        if self.custom_properties is None:
            self.custom_properties = {}
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if not self.modified_at:
            self.modified_at = self.created_at


@dataclass
class CustomFootprint:
    """Custom footprint definition"""
    name: str
    library_name: str
    category: str
    description: str = ""
    keywords: List[str] = None
    tags: List[str] = None
    pads: List[Dict[str, Any]] = None
    graphics: List[Dict[str, Any]] = None
    dimensions: Dict[str, float] = None
    custom_properties: Dict[str, Any] = None
    created_by: str = ""
    created_at: str = ""
    modified_at: str = ""
    version: str = "1.0"
    
    def __post_init__(self):
        if self.keywords is None:
            self.keywords = []
        if self.tags is None:
            self.tags = []
        if self.pads is None:
            self.pads = []
        if self.graphics is None:
            self.graphics = []
        if self.dimensions is None:
            self.dimensions = {}
        if self.custom_properties is None:
            self.custom_properties = {}
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if not self.modified_at:
            self.modified_at = self.created_at


@dataclass
class CustomLibrary:
    """Custom library definition"""
    name: str
    description: str = ""
    version: str = "1.0"
    author: str = ""
    created_at: str = ""
    modified_at: str = ""
    symbol_count: int = 0
    footprint_count: int = 0
    is_private: bool = True
    sync_url: Optional[str] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
        if not self.created_at:
            self.created_at = datetime.now().isoformat()
        if not self.modified_at:
            self.modified_at = self.created_at


class CustomLibraryManager:
    """Manages custom component libraries and user-defined components"""
    
    def __init__(self, base_path: str = None):
        self.base_path = Path(base_path) if base_path else Path.home() / '.kicad_custom'
        self.base_path.mkdir(parents=True, exist_ok=True)
        
        # Directory structure
        self.libraries_dir = self.base_path / 'libraries'
        self.symbols_dir = self.base_path / 'symbols'
        self.footprints_dir = self.base_path / 'footprints'
        self.templates_dir = self.base_path / 'templates'
        self.backup_dir = self.base_path / 'backups'
        
        # Create directories
        for directory in [self.libraries_dir, self.symbols_dir, self.footprints_dir, 
                         self.templates_dir, self.backup_dir]:
            directory.mkdir(parents=True, exist_ok=True)
        
        # In-memory storage
        self.custom_libraries: Dict[str, CustomLibrary] = {}
        self.custom_symbols: Dict[str, Dict[str, CustomSymbol]] = {}  # library_name -> symbols
        self.custom_footprints: Dict[str, Dict[str, CustomFootprint]] = {}  # library_name -> footprints
        
        # Load existing custom libraries
        self._load_custom_libraries()
    
    def _load_custom_libraries(self):
        """Load custom libraries from disk"""
        try:
            # Load library definitions
            for lib_file in self.libraries_dir.glob('*.json'):
                try:
                    with open(lib_file, 'r') as f:
                        lib_data = json.load(f)
                        library = CustomLibrary(**lib_data)
                        self.custom_libraries[library.name] = library
                except Exception as e:
                    logger.warning(f"Failed to load library {lib_file}: {e}")
            
            # Load symbols
            for symbol_file in self.symbols_dir.glob('*/*.json'):
                try:
                    with open(symbol_file, 'r') as f:
                        symbol_data = json.load(f)
                        symbol = CustomSymbol(**symbol_data)
                        
                        if symbol.library_name not in self.custom_symbols:
                            self.custom_symbols[symbol.library_name] = {}
                        
                        self.custom_symbols[symbol.library_name][symbol.name] = symbol
                except Exception as e:
                    logger.warning(f"Failed to load symbol {symbol_file}: {e}")
            
            # Load footprints
            for footprint_file in self.footprints_dir.glob('*/*.json'):
                try:
                    with open(footprint_file, 'r') as f:
                        footprint_data = json.load(f)
                        footprint = CustomFootprint(**footprint_data)
                        
                        if footprint.library_name not in self.custom_footprints:
                            self.custom_footprints[footprint.library_name] = {}
                        
                        self.custom_footprints[footprint.library_name][footprint.name] = footprint
                except Exception as e:
                    logger.warning(f"Failed to load footprint {footprint_file}: {e}")
            
            logger.info(f"Loaded {len(self.custom_libraries)} custom libraries")
            
        except Exception as e:
            logger.error(f"Failed to load custom libraries: {e}")
    
    async def create_custom_library(self, library: CustomLibrary) -> bool:
        """Create a new custom library"""
        try:
            # Check if library already exists
            if library.name in self.custom_libraries:
                raise ValueError(f"Library '{library.name}' already exists")
            
            # Validate library name
            if not self._validate_name(library.name):
                raise ValueError(f"Invalid library name: {library.name}")
            
            # Create library directory structure
            lib_symbol_dir = self.symbols_dir / library.name
            lib_footprint_dir = self.footprints_dir / library.name
            
            lib_symbol_dir.mkdir(parents=True, exist_ok=True)
            lib_footprint_dir.mkdir(parents=True, exist_ok=True)
            
            # Save library definition
            library_file = self.libraries_dir / f"{library.name}.json"
            async with aiofiles.open(library_file, 'w') as f:
                await f.write(json.dumps(asdict(library), indent=2))
            
            # Add to memory
            self.custom_libraries[library.name] = library
            self.custom_symbols[library.name] = {}
            self.custom_footprints[library.name] = {}
            
            logger.info(f"Created custom library: {library.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create custom library: {e}")
            return False
    
    async def create_custom_symbol(self, symbol: CustomSymbol) -> bool:
        """Create a new custom symbol"""
        try:
            # Check if library exists
            if symbol.library_name not in self.custom_libraries:
                raise ValueError(f"Library '{symbol.library_name}' does not exist")
            
            # Validate symbol name
            if not self._validate_name(symbol.name):
                raise ValueError(f"Invalid symbol name: {symbol.name}")
            
            # Update timestamps
            symbol.modified_at = datetime.now().isoformat()
            
            # Save symbol to file
            symbol_dir = self.symbols_dir / symbol.library_name
            symbol_file = symbol_dir / f"{symbol.name}.json"
            
            async with aiofiles.open(symbol_file, 'w') as f:
                await f.write(json.dumps(asdict(symbol), indent=2))
            
            # Add to memory
            if symbol.library_name not in self.custom_symbols:
                self.custom_symbols[symbol.library_name] = {}
            
            self.custom_symbols[symbol.library_name][symbol.name] = symbol
            
            # Update library symbol count
            if symbol.library_name in self.custom_libraries:
                self.custom_libraries[symbol.library_name].symbol_count = len(
                    self.custom_symbols[symbol.library_name]
                )
                await self._save_library(self.custom_libraries[symbol.library_name])
            
            logger.info(f"Created custom symbol: {symbol.library_name}:{symbol.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create custom symbol: {e}")
            return False
    
    async def create_custom_footprint(self, footprint: CustomFootprint) -> bool:
        """Create a new custom footprint"""
        try:
            # Check if library exists
            if footprint.library_name not in self.custom_libraries:
                raise ValueError(f"Library '{footprint.library_name}' does not exist")
            
            # Validate footprint name
            if not self._validate_name(footprint.name):
                raise ValueError(f"Invalid footprint name: {footprint.name}")
            
            # Update timestamps
            footprint.modified_at = datetime.now().isoformat()
            
            # Save footprint to file
            footprint_dir = self.footprints_dir / footprint.library_name
            footprint_file = footprint_dir / f"{footprint.name}.json"
            
            async with aiofiles.open(footprint_file, 'w') as f:
                await f.write(json.dumps(asdict(footprint), indent=2))
            
            # Add to memory
            if footprint.library_name not in self.custom_footprints:
                self.custom_footprints[footprint.library_name] = {}
            
            self.custom_footprints[footprint.library_name][footprint.name] = footprint
            
            # Update library footprint count
            if footprint.library_name in self.custom_libraries:
                self.custom_libraries[footprint.library_name].footprint_count = len(
                    self.custom_footprints[footprint.library_name]
                )
                await self._save_library(self.custom_libraries[footprint.library_name])
            
            logger.info(f"Created custom footprint: {footprint.library_name}:{footprint.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create custom footprint: {e}")
            return False
    
    async def update_custom_symbol(self, symbol: CustomSymbol) -> bool:
        """Update an existing custom symbol"""
        try:
            # Check if symbol exists
            if (symbol.library_name not in self.custom_symbols or 
                symbol.name not in self.custom_symbols[symbol.library_name]):
                raise ValueError(f"Symbol '{symbol.library_name}:{symbol.name}' does not exist")
            
            # Update timestamp and version
            symbol.modified_at = datetime.now().isoformat()
            current_version = float(symbol.version)
            symbol.version = str(current_version + 0.1)
            
            # Create backup
            await self._backup_component('symbol', symbol.library_name, symbol.name)
            
            # Save updated symbol
            symbol_dir = self.symbols_dir / symbol.library_name
            symbol_file = symbol_dir / f"{symbol.name}.json"
            
            async with aiofiles.open(symbol_file, 'w') as f:
                await f.write(json.dumps(asdict(symbol), indent=2))
            
            # Update memory
            self.custom_symbols[symbol.library_name][symbol.name] = symbol
            
            logger.info(f"Updated custom symbol: {symbol.library_name}:{symbol.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update custom symbol: {e}")
            return False
    
    async def update_custom_footprint(self, footprint: CustomFootprint) -> bool:
        """Update an existing custom footprint"""
        try:
            # Check if footprint exists
            if (footprint.library_name not in self.custom_footprints or 
                footprint.name not in self.custom_footprints[footprint.library_name]):
                raise ValueError(f"Footprint '{footprint.library_name}:{footprint.name}' does not exist")
            
            # Update timestamp and version
            footprint.modified_at = datetime.now().isoformat()
            current_version = float(footprint.version)
            footprint.version = str(current_version + 0.1)
            
            # Create backup
            await self._backup_component('footprint', footprint.library_name, footprint.name)
            
            # Save updated footprint
            footprint_dir = self.footprints_dir / footprint.library_name
            footprint_file = footprint_dir / f"{footprint.name}.json"
            
            async with aiofiles.open(footprint_file, 'w') as f:
                await f.write(json.dumps(asdict(footprint), indent=2))
            
            # Update memory
            self.custom_footprints[footprint.library_name][footprint.name] = footprint
            
            logger.info(f"Updated custom footprint: {footprint.library_name}:{footprint.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update custom footprint: {e}")
            return False
    
    async def import_external_library(self, source: Union[str, Path], library_name: str = None) -> bool:
        """Import external library from file or URL"""
        try:
            # Determine source type
            if isinstance(source, str) and source.startswith(('http://', 'https://')):
                # Download from URL
                import aiohttp
                
                async with aiohttp.ClientSession() as session:
                    async with session.get(source) as response:
                        if response.status != 200:
                            raise ValueError(f"Failed to download library: HTTP {response.status}")
                        
                        # Save to temporary file
                        with tempfile.NamedTemporaryFile(delete=False, suffix='.zip') as temp_file:
                            temp_file.write(await response.read())
                            temp_path = temp_file.name
            else:
                # Local file
                temp_path = str(source)
            
            # Extract and process library
            with tempfile.TemporaryDirectory() as extract_dir:
                extract_path = Path(extract_dir)
                
                # Extract if zip file
                if temp_path.endswith('.zip'):
                    with zipfile.ZipFile(temp_path, 'r') as zip_ref:
                        zip_ref.extractall(extract_path)
                else:
                    # Copy single file
                    shutil.copy2(temp_path, extract_path / Path(temp_path).name)
                
                # Process extracted files
                success = await self._process_imported_library(extract_path, library_name)
                
                # Clean up temporary file if downloaded
                if isinstance(source, str) and source.startswith(('http://', 'https://')):
                    os.unlink(temp_path)
                
                return success
                
        except Exception as e:
            logger.error(f"Failed to import external library: {e}")
            return False
    
    async def _process_imported_library(self, source_path: Path, library_name: str = None) -> bool:
        """Process imported library files"""
        try:
            # Look for KiCad library files
            symbol_files = list(source_path.glob('**/*.kicad_sym'))
            footprint_files = list(source_path.glob('**/*.kicad_mod'))
            
            if not symbol_files and not footprint_files:
                # Look for other formats
                symbol_files = list(source_path.glob('**/*.lib'))
                footprint_files = list(source_path.glob('**/*.pretty'))
            
            if not symbol_files and not footprint_files:
                raise ValueError("No recognizable library files found")
            
            # Generate library name if not provided
            if not library_name:
                library_name = f"imported_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            # Create custom library
            custom_lib = CustomLibrary(
                name=library_name,
                description=f"Imported library from {source_path.name}",
                author="imported",
                created_at=datetime.now().isoformat()
            )
            
            await self.create_custom_library(custom_lib)
            
            # Process symbol files
            for symbol_file in symbol_files:
                await self._import_symbol_file(symbol_file, library_name)
            
            # Process footprint files
            for footprint_file in footprint_files:
                await self._import_footprint_file(footprint_file, library_name)
            
            logger.info(f"Successfully imported library: {library_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to process imported library: {e}")
            return False
    
    async def _import_symbol_file(self, symbol_file: Path, library_name: str):
        """Import symbols from KiCad symbol file"""
        try:
            # Basic S-expression parsing for symbols
            # This is a simplified implementation - would need full parser for production
            with open(symbol_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extract symbol definitions (simplified)
            import re
            symbol_blocks = re.findall(r'\(symbol\s+"([^"]+)"[^)]+\)', content, re.DOTALL)
            
            for i, symbol_name in enumerate(symbol_blocks):
                custom_symbol = CustomSymbol(
                    name=symbol_name,
                    library_name=library_name,
                    category="imported",
                    description=f"Imported from {symbol_file.name}",
                    created_by="import",
                    created_at=datetime.now().isoformat()
                )
                
                await self.create_custom_symbol(custom_symbol)
                
        except Exception as e:
            logger.warning(f"Failed to import symbol file {symbol_file}: {e}")
    
    async def _import_footprint_file(self, footprint_file: Path, library_name: str):
        """Import footprints from KiCad footprint file"""
        try:
            # For .pretty directories, process individual .kicad_mod files
            if footprint_file.is_dir() and footprint_file.suffix == '.pretty':
                for mod_file in footprint_file.glob('*.kicad_mod'):
                    await self._import_single_footprint(mod_file, library_name)
            else:
                await self._import_single_footprint(footprint_file, library_name)
                
        except Exception as e:
            logger.warning(f"Failed to import footprint file {footprint_file}: {e}")
    
    async def _import_single_footprint(self, footprint_file: Path, library_name: str):
        """Import single footprint file"""
        try:
            footprint_name = footprint_file.stem
            
            custom_footprint = CustomFootprint(
                name=footprint_name,
                library_name=library_name,
                category="imported",
                description=f"Imported from {footprint_file.name}",
                created_by="import",
                created_at=datetime.now().isoformat()
            )
            
            await self.create_custom_footprint(custom_footprint)
            
        except Exception as e:
            logger.warning(f"Failed to import footprint {footprint_file}: {e}")
    
    async def sync_with_remote(self, library_name: str, sync_url: str) -> bool:
        """Synchronize library with remote repository"""
        try:
            if library_name not in self.custom_libraries:
                raise ValueError(f"Library '{library_name}' does not exist")
            
            # Basic sync implementation - download and merge
            temp_success = await self.import_external_library(sync_url, f"{library_name}_sync")
            
            if temp_success:
                # Update sync URL
                self.custom_libraries[library_name].sync_url = sync_url
                self.custom_libraries[library_name].modified_at = datetime.now().isoformat()
                await self._save_library(self.custom_libraries[library_name])
                
                logger.info(f"Synced library {library_name} with {sync_url}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Failed to sync library {library_name}: {e}")
            return False
    
    async def export_library(self, library_name: str, export_path: Path, format: str = 'json') -> bool:
        """Export custom library to file"""
        try:
            if library_name not in self.custom_libraries:
                raise ValueError(f"Library '{library_name}' does not exist")
            
            export_data = {
                'library': asdict(self.custom_libraries[library_name]),
                'symbols': {},
                'footprints': {}
            }
            
            # Add symbols
            if library_name in self.custom_symbols:
                export_data['symbols'] = {
                    name: asdict(symbol) 
                    for name, symbol in self.custom_symbols[library_name].items()
                }
            
            # Add footprints
            if library_name in self.custom_footprints:
                export_data['footprints'] = {
                    name: asdict(footprint) 
                    for name, footprint in self.custom_footprints[library_name].items()
                }
            
            # Save to file
            if format == 'json':
                async with aiofiles.open(export_path, 'w') as f:
                    await f.write(json.dumps(export_data, indent=2))
            elif format == 'zip':
                # Create zip archive
                with zipfile.ZipFile(export_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                    # Add library definition
                    zipf.writestr(f"{library_name}.json", json.dumps(export_data, indent=2))
                    
                    # Add individual component files
                    for symbol_name, symbol in export_data['symbols'].items():
                        zipf.writestr(f"symbols/{symbol_name}.json", json.dumps(symbol, indent=2))
                    
                    for footprint_name, footprint in export_data['footprints'].items():
                        zipf.writestr(f"footprints/{footprint_name}.json", json.dumps(footprint, indent=2))
            
            logger.info(f"Exported library {library_name} to {export_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to export library {library_name}: {e}")
            return False
    
    async def _backup_component(self, component_type: str, library_name: str, component_name: str):
        """Create backup of component before modification"""
        try:
            backup_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            backup_subdir = self.backup_dir / component_type / library_name
            backup_subdir.mkdir(parents=True, exist_ok=True)
            
            if component_type == 'symbol':
                source_file = self.symbols_dir / library_name / f"{component_name}.json"
            else:
                source_file = self.footprints_dir / library_name / f"{component_name}.json"
            
            if source_file.exists():
                backup_file = backup_subdir / f"{component_name}_{backup_timestamp}.json"
                shutil.copy2(source_file, backup_file)
                
        except Exception as e:
            logger.warning(f"Failed to create backup: {e}")
    
    async def _save_library(self, library: CustomLibrary):
        """Save library definition to disk"""
        try:
            library_file = self.libraries_dir / f"{library.name}.json"
            async with aiofiles.open(library_file, 'w') as f:
                await f.write(json.dumps(asdict(library), indent=2))
                
        except Exception as e:
            logger.error(f"Failed to save library {library.name}: {e}")
    
    def _validate_name(self, name: str) -> bool:
        """Validate component/library name"""
        if not name:
            return False
        
        # Check for valid characters
        import re
        if not re.match(r'^[a-zA-Z0-9_\-\.]+$', name):
            return False
        
        # Check length
        if len(name) > 100:
            return False
        
        return True
    
    def get_custom_libraries(self) -> List[Dict[str, Any]]:
        """Get list of all custom libraries"""
        return [asdict(lib) for lib in self.custom_libraries.values()]
    
    def get_custom_symbols(self, library_name: str = None) -> List[Dict[str, Any]]:
        """Get custom symbols, optionally filtered by library"""
        if library_name:
            if library_name in self.custom_symbols:
                return [asdict(symbol) for symbol in self.custom_symbols[library_name].values()]
            return []
        
        # Return all symbols
        all_symbols = []
        for lib_symbols in self.custom_symbols.values():
            all_symbols.extend([asdict(symbol) for symbol in lib_symbols.values()])
        return all_symbols
    
    def get_custom_footprints(self, library_name: str = None) -> List[Dict[str, Any]]:
        """Get custom footprints, optionally filtered by library"""
        if library_name:
            if library_name in self.custom_footprints:
                return [asdict(footprint) for footprint in self.custom_footprints[library_name].values()]
            return []
        
        # Return all footprints
        all_footprints = []
        for lib_footprints in self.custom_footprints.values():
            all_footprints.extend([asdict(footprint) for footprint in lib_footprints.values()])
        return all_footprints
    
    async def delete_custom_library(self, library_name: str) -> bool:
        """Delete a custom library and all its components"""
        try:
            if library_name not in self.custom_libraries:
                raise ValueError(f"Library '{library_name}' does not exist")
            
            # Create full backup
            backup_path = self.backup_dir / f"library_{library_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
            await self.export_library(library_name, backup_path, format='zip')
            
            # Remove files
            library_file = self.libraries_dir / f"{library_name}.json"
            symbol_dir = self.symbols_dir / library_name
            footprint_dir = self.footprints_dir / library_name
            
            if library_file.exists():
                library_file.unlink()
            
            if symbol_dir.exists():
                shutil.rmtree(symbol_dir)
            
            if footprint_dir.exists():
                shutil.rmtree(footprint_dir)
            
            # Remove from memory
            del self.custom_libraries[library_name]
            if library_name in self.custom_symbols:
                del self.custom_symbols[library_name]
            if library_name in self.custom_footprints:
                del self.custom_footprints[library_name]
            
            logger.info(f"Deleted custom library: {library_name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete custom library {library_name}: {e}")
            return False
    
    def get_library_statistics(self) -> Dict[str, Any]:
        """Get statistics about custom libraries"""
        total_symbols = sum(len(symbols) for symbols in self.custom_symbols.values())
        total_footprints = sum(len(footprints) for footprints in self.custom_footprints.values())
        
        return {
            'total_libraries': len(self.custom_libraries),
            'total_symbols': total_symbols,
            'total_footprints': total_footprints,
            'storage_path': str(self.base_path),
            'library_breakdown': {
                lib_name: {
                    'symbols': len(self.custom_symbols.get(lib_name, {})),
                    'footprints': len(self.custom_footprints.get(lib_name, {})),
                    'created_at': lib.created_at,
                    'modified_at': lib.modified_at
                }
                for lib_name, lib in self.custom_libraries.items()
            }
        }