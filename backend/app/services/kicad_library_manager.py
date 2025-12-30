import asyncio
import aiohttp
import os
import json
import sqlite3
import hashlib
from pathlib import Path
from typing import List, Dict, Optional, Any, Tuple
from datetime import datetime, timedelta
import logging
import zipfile
import tempfile
import shutil
from urllib.parse import urljoin, urlparse
import time

from app.models.kicad_library import (
    Symbol, Footprint, LibraryInfo, LibraryStats, LibrarySearchResult,
    BOMComponentMatch, ComponentMapping, LibraryUpdateStatus,
    ComponentCategory, LibraryType
)
from app.services.symbol_library_parser import SymbolLibraryParser
from app.services.footprint_library_parser import FootprintLibraryParser

logger = logging.getLogger(__name__)


class KiCadLibraryManager:
    """Manages KiCad symbol and footprint libraries"""
    
    def __init__(self, cache_dir: str = "data/kicad_libraries"):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.db_path = self.cache_dir / "libraries.db"
        self.symbol_parser = SymbolLibraryParser()
        self.footprint_parser = FootprintLibraryParser()
        
        # KiCad official library URLs
        self.kicad_symbols_url = "https://gitlab.com/kicad/libraries/kicad-symbols"
        self.kicad_footprints_url = "https://gitlab.com/kicad/libraries/kicad-footprints"
        
        # Initialize database
        self._init_database()
        
        # Update status tracking
        self.update_status = {}
    
    def _init_database(self):
        """Initialize SQLite database for caching library data"""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Create tables
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS libraries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    type TEXT NOT NULL,
                    version TEXT,
                    url TEXT,
                    description TEXT,
                    last_updated TIMESTAMP,
                    symbol_count INTEGER DEFAULT 0,
                    footprint_count INTEGER DEFAULT 0,
                    file_path TEXT,
                    git_hash TEXT
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS symbols (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    library_id INTEGER,
                    name TEXT NOT NULL,
                    reference TEXT,
                    value TEXT,
                    footprint TEXT,
                    datasheet TEXT,
                    description TEXT,
                    keywords TEXT,
                    category TEXT,
                    pin_count INTEGER,
                    data TEXT,
                    FOREIGN KEY (library_id) REFERENCES libraries (id)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS footprints (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    library_id INTEGER,
                    name TEXT NOT NULL,
                    description TEXT,
                    keywords TEXT,
                    category TEXT,
                    pad_count INTEGER,
                    tags TEXT,
                    data TEXT,
                    FOREIGN KEY (library_id) REFERENCES libraries (id)
                )
            ''')
            
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS component_mappings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol_name TEXT NOT NULL,
                    footprint_name TEXT NOT NULL,
                    confidence REAL DEFAULT 1.0,
                    mapping_type TEXT DEFAULT 'exact',
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Create indexes
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_symbols_name ON symbols(name)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_symbols_category ON symbols(category)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_symbols_keywords ON symbols(keywords)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_footprints_name ON footprints(name)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_footprints_category ON footprints(category)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_footprints_keywords ON footprints(keywords)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_mappings_symbol ON component_mappings(symbol_name)')
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_mappings_footprint ON component_mappings(footprint_name)')
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"Error initializing database: {e}")
    
    async def download_official_libraries(self, force_update: bool = False) -> Dict[str, LibraryUpdateStatus]:
        """Download official KiCad libraries from GitLab"""
        status = {
            'symbols': LibraryUpdateStatus(
                library_name='kicad-symbols',
                status='starting',
                started_at=datetime.now()
            ),
            'footprints': LibraryUpdateStatus(
                library_name='kicad-footprints',
                status='starting',
                started_at=datetime.now()
            )
        }
        
        self.update_status.update(status)
        
        # Download symbols and footprints concurrently
        tasks = [
            self._download_library_from_gitlab(
                self.kicad_symbols_url, 
                'kicad-symbols', 
                LibraryType.SYMBOL,
                force_update
            ),
            self._download_library_from_gitlab(
                self.kicad_footprints_url,
                'kicad-footprints',
                LibraryType.FOOTPRINT,
                force_update
            )
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Update status
        for i, result in enumerate(results):
            lib_name = ['kicad-symbols', 'kicad-footprints'][i]
            if isinstance(result, Exception):
                status[lib_name].status = 'failed'
                status[lib_name].error = str(result)
            else:
                status[lib_name].status = 'completed'
                status[lib_name].completed_at = datetime.now()
        
        return status
    
    async def _download_library_from_gitlab(self, repo_url: str, library_name: str, 
                                          library_type: LibraryType, force_update: bool = False) -> bool:
        """Download a library from GitLab repository"""
        try:
            library_dir = self.cache_dir / library_name
            
            # Check if library already exists and is recent
            if not force_update and library_dir.exists():
                info_file = library_dir / "library_info.json"
                if info_file.exists():
                    with open(info_file, 'r') as f:
                        info = json.load(f)
                    
                    last_update = datetime.fromisoformat(info.get('last_updated', '2000-01-01'))
                    if datetime.now() - last_update < timedelta(days=1):
                        logger.info(f"Library {library_name} is up to date")
                        return True
            
            # Download repository as zip
            archive_url = f"{repo_url}/-/archive/master/{library_name}-master.zip"
            
            async with aiohttp.ClientSession() as session:
                logger.info(f"Downloading {library_name} from {archive_url}")
                async with session.get(archive_url) as response:
                    if response.status != 200:
                        raise Exception(f"Failed to download {library_name}: HTTP {response.status}")
                    
                    # Save to temporary file
                    with tempfile.NamedTemporaryFile(delete=False, suffix='.zip') as tmp_file:
                        async for chunk in response.content.iter_chunked(8192):
                            tmp_file.write(chunk)
                        tmp_file_path = tmp_file.name
            
            # Extract archive
            if library_dir.exists():
                shutil.rmtree(library_dir)
            
            with zipfile.ZipFile(tmp_file_path, 'r') as zip_ref:
                zip_ref.extractall(self.cache_dir)
            
            # Move extracted folder to correct location
            extracted_dir = self.cache_dir / f"{library_name}-master"
            if extracted_dir.exists():
                extracted_dir.rename(library_dir)
            
            # Clean up temporary file
            os.unlink(tmp_file_path)
            
            # Parse and store library data
            if library_type == LibraryType.SYMBOL:
                await self._parse_and_store_symbols(library_dir, library_name)
            else:
                await self._parse_and_store_footprints(library_dir, library_name)
            
            # Save library info
            library_info = {
                'name': library_name,
                'type': library_type.value,
                'url': repo_url,
                'last_updated': datetime.now().isoformat(),
                'version': 'master'
            }
            
            info_file = library_dir / "library_info.json"
            with open(info_file, 'w') as f:
                json.dump(library_info, f, indent=2)
            
            logger.info(f"Successfully downloaded and parsed {library_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error downloading library {library_name}: {e}")
            raise
    
    async def _parse_and_store_symbols(self, library_dir: Path, library_name: str):
        """Parse symbol library files and store in database"""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Insert or update library record
            cursor.execute('''
                INSERT OR REPLACE INTO libraries 
                (name, type, version, url, last_updated, file_path)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (library_name, 'symbol', 'master', self.kicad_symbols_url, 
                  datetime.now(), str(library_dir)))
            
            library_id = cursor.lastrowid
            
            # Clear existing symbols for this library
            cursor.execute('DELETE FROM symbols WHERE library_id = ?', (library_id,))
            
            symbol_count = 0
            
            # Parse all .kicad_sym files
            for sym_file in library_dir.glob("*.kicad_sym"):
                try:
                    symbols = self.symbol_parser.parse_library_file(str(sym_file))
                    
                    for symbol in symbols:
                        cursor.execute('''
                            INSERT INTO symbols 
                            (library_id, name, reference, value, footprint, datasheet, 
                             description, keywords, category, pin_count, data)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ''', (
                            library_id, symbol.name, symbol.reference, symbol.value,
                            symbol.footprint, symbol.datasheet, symbol.description,
                            ','.join(symbol.keywords), symbol.category.value,
                            len(symbol.pins), symbol.model_dump_json()
                        ))
                        symbol_count += 1
                        
                        # Update status
                        if library_name in self.update_status:
                            self.update_status[library_name].symbols_processed = symbol_count
                        
                except Exception as e:
                    logger.error(f"Error parsing symbol file {sym_file}: {e}")
                    continue
            
            # Update library with symbol count
            cursor.execute('''
                UPDATE libraries SET symbol_count = ? WHERE id = ?
            ''', (symbol_count, library_id))
            
            conn.commit()
            conn.close()
            
            logger.info(f"Stored {symbol_count} symbols from {library_name}")
            
        except Exception as e:
            logger.error(f"Error storing symbols from {library_name}: {e}")
            raise
    
    async def _parse_and_store_footprints(self, library_dir: Path, library_name: str):
        """Parse footprint library files and store in database"""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Insert or update library record
            cursor.execute('''
                INSERT OR REPLACE INTO libraries 
                (name, type, version, url, last_updated, file_path)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (library_name, 'footprint', 'master', self.kicad_footprints_url,
                  datetime.now(), str(library_dir)))
            
            library_id = cursor.lastrowid
            
            # Clear existing footprints for this library
            cursor.execute('DELETE FROM footprints WHERE library_id = ?', (library_id,))
            
            footprint_count = 0
            
            # Parse all .pretty directories containing .kicad_mod files
            for pretty_dir in library_dir.glob("*.pretty"):
                try:
                    footprints = self.footprint_parser.parse_footprint_library(str(pretty_dir))
                    
                    for footprint in footprints:
                        cursor.execute('''
                            INSERT INTO footprints 
                            (library_id, name, description, keywords, category, 
                             pad_count, tags, data)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        ''', (
                            library_id, footprint.name, footprint.description,
                            ','.join(footprint.keywords), footprint.category.value,
                            len(footprint.pads), ','.join(footprint.tags),
                            footprint.model_dump_json()
                        ))
                        footprint_count += 1
                        
                        # Update status
                        if library_name in self.update_status:
                            self.update_status[library_name].footprints_processed = footprint_count
                        
                except Exception as e:
                    logger.error(f"Error parsing footprint library {pretty_dir}: {e}")
                    continue
            
            # Update library with footprint count
            cursor.execute('''
                UPDATE libraries SET footprint_count = ? WHERE id = ?
            ''', (footprint_count, library_id))
            
            conn.commit()
            conn.close()
            
            logger.info(f"Stored {footprint_count} footprints from {library_name}")
            
        except Exception as e:
            logger.error(f"Error storing footprints from {library_name}: {e}")
            raise
    
    def search_symbols(self, query: str, category: Optional[ComponentCategory] = None,
                      max_results: int = 50) -> List[Symbol]:
        """Search symbols in the database"""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Build search query
            sql = '''
                SELECT data FROM symbols 
                WHERE (name LIKE ? OR description LIKE ? OR keywords LIKE ?)
            '''
            params = [f'%{query}%', f'%{query}%', f'%{query}%']
            
            if category:
                sql += ' AND category = ?'
                params.append(category.value)
            
            sql += ' ORDER BY name LIMIT ?'
            params.append(max_results)
            
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            
            symbols = []
            for row in rows:
                try:
                    symbol_data = json.loads(row[0])
                    symbol = Symbol.model_validate(symbol_data)
                    symbols.append(symbol)
                except Exception as e:
                    logger.error(f"Error parsing symbol data: {e}")
                    continue
            
            conn.close()
            return symbols
            
        except Exception as e:
            logger.error(f"Error searching symbols: {e}")
            return []
    
    def search_footprints(self, query: str, category: Optional[ComponentCategory] = None,
                         max_results: int = 50) -> List[Footprint]:
        """Search footprints in the database"""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Build search query
            sql = '''
                SELECT data FROM footprints 
                WHERE (name LIKE ? OR description LIKE ? OR keywords LIKE ? OR tags LIKE ?)
            '''
            params = [f'%{query}%', f'%{query}%', f'%{query}%', f'%{query}%']
            
            if category:
                sql += ' AND category = ?'
                params.append(category.value)
            
            sql += ' ORDER BY name LIMIT ?'
            params.append(max_results)
            
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            
            footprints = []
            for row in rows:
                try:
                    footprint_data = json.loads(row[0])
                    footprint = Footprint.model_validate(footprint_data)
                    footprints.append(footprint)
                except Exception as e:
                    logger.error(f"Error parsing footprint data: {e}")
                    continue
            
            conn.close()
            return footprints
            
        except Exception as e:
            logger.error(f"Error searching footprints: {e}")
            return []
    
    def get_library_stats(self) -> LibraryStats:
        """Get statistics about loaded libraries"""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Get library counts
            cursor.execute('SELECT COUNT(*) FROM symbols')
            total_symbols = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM footprints')
            total_footprints = cursor.fetchone()[0]
            
            cursor.execute('SELECT COUNT(*) FROM component_mappings')
            total_mappings = cursor.fetchone()[0]
            
            # Get category distribution
            cursor.execute('SELECT category, COUNT(*) FROM symbols GROUP BY category')
            symbol_categories = dict(cursor.fetchall())
            
            cursor.execute('SELECT category, COUNT(*) FROM footprints GROUP BY category')
            footprint_categories = dict(cursor.fetchall())
            
            # Combine categories
            all_categories = {}
            for cat, count in symbol_categories.items():
                try:
                    category = ComponentCategory(cat)
                    all_categories[category] = all_categories.get(category, 0) + count
                except ValueError:
                    continue
            
            for cat, count in footprint_categories.items():
                try:
                    category = ComponentCategory(cat)
                    all_categories[category] = all_categories.get(category, 0) + count
                except ValueError:
                    continue
            
            # Get library info
            cursor.execute('SELECT name, type, version, url, last_updated FROM libraries')
            libraries = {}
            for row in cursor.fetchall():
                name, lib_type, version, url, last_updated = row
                libraries[name] = LibraryInfo(
                    name=name,
                    type=LibraryType(lib_type),
                    version=version or 'unknown',
                    url=url,
                    last_updated=datetime.fromisoformat(last_updated) if last_updated else datetime.now()
                )
            
            conn.close()
            
            return LibraryStats(
                total_symbols=total_symbols,
                total_footprints=total_footprints,
                total_mappings=total_mappings,
                categories=all_categories,
                libraries=libraries,
                last_update=datetime.now()
            )
            
        except Exception as e:
            logger.error(f"Error getting library stats: {e}")
            return LibraryStats()
    
    def find_component_matches(self, component_name: str, 
                              description: Optional[str] = None,
                              value: Optional[str] = None) -> BOMComponentMatch:
        """Find matching symbols and footprints for a BOM component"""
        try:
            # Search for symbols
            symbols = self.search_symbols(component_name, max_results=10)
            
            # Search for footprints
            footprints = self.search_footprints(component_name, max_results=10)
            
            # Find best matches
            best_symbol = None
            best_footprint = None
            confidence = 0.0
            match_reasons = []
            
            if symbols:
                best_symbol = symbols[0]
                confidence += 0.5
                match_reasons.append("Found matching symbol")
            
            if footprints:
                best_footprint = footprints[0]
                confidence += 0.5
                match_reasons.append("Found matching footprint")
            
            # Check for exact name match
            if best_symbol and component_name.lower() == best_symbol.name.lower():
                confidence += 0.3
                match_reasons.append("Exact symbol name match")
            
            if best_footprint and component_name.lower() == best_footprint.name.lower():
                confidence += 0.3
                match_reasons.append("Exact footprint name match")
            
            # Prepare alternatives
            alternatives = []
            for symbol in symbols[1:5]:  # Top 4 alternatives
                alternatives.append({
                    'type': 'symbol',
                    'name': symbol.name,
                    'description': symbol.description
                })
            
            for footprint in footprints[1:5]:  # Top 4 alternatives
                alternatives.append({
                    'type': 'footprint',
                    'name': footprint.name,
                    'description': footprint.description
                })
            
            return BOMComponentMatch(
                component_name=component_name,
                matched_symbol=best_symbol,
                matched_footprint=best_footprint,
                confidence=min(confidence, 1.0),
                match_reasons=match_reasons,
                alternatives=alternatives
            )
            
        except Exception as e:
            logger.error(f"Error finding component matches for {component_name}: {e}")
            return BOMComponentMatch(
                component_name=component_name,
                confidence=0.0,
                match_reasons=["Error during search"]
            )
    
    def get_update_status(self, library_name: str) -> Optional[LibraryUpdateStatus]:
        """Get the update status for a library"""
        return self.update_status.get(library_name)
    
    def add_component_mapping(self, symbol_name: str, footprint_name: str,
                             confidence: float = 1.0, mapping_type: str = "manual",
                             notes: Optional[str] = None) -> bool:
        """Add a component mapping between symbol and footprint"""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT OR REPLACE INTO component_mappings 
                (symbol_name, footprint_name, confidence, mapping_type, notes)
                VALUES (?, ?, ?, ?, ?)
            ''', (symbol_name, footprint_name, confidence, mapping_type, notes))
            
            conn.commit()
            conn.close()
            return True
            
        except Exception as e:
            logger.error(f"Error adding component mapping: {e}")
            return False
    
    def get_component_mappings(self, symbol_name: Optional[str] = None,
                              footprint_name: Optional[str] = None) -> List[ComponentMapping]:
        """Get component mappings"""
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            sql = 'SELECT symbol_name, footprint_name, confidence, mapping_type, notes FROM component_mappings'
            params = []
            
            if symbol_name:
                sql += ' WHERE symbol_name = ?'
                params.append(symbol_name)
            elif footprint_name:
                sql += ' WHERE footprint_name = ?'
                params.append(footprint_name)
            
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            
            mappings = []
            for row in rows:
                mapping = ComponentMapping(
                    symbol_name=row[0],
                    footprint_name=row[1],
                    confidence=row[2],
                    mapping_type=row[3],
                    notes=row[4]
                )
                mappings.append(mapping)
            
            conn.close()
            return mappings
            
        except Exception as e:
            logger.error(f"Error getting component mappings: {e}")
            return []