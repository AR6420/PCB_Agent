#!/usr/bin/env python3
"""
Library Database Initialization Script

Initializes the library database with tables, triggers, indexes, and initial data.
Parses downloaded KiCad libraries and populates the database with symbols and footprints.
"""

import os
import sys
import asyncio
import logging
import json
import argparse
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import re

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    SQLALCHEMY_AVAILABLE = True
except ImportError:
    SQLALCHEMY_AVAILABLE = False
    print("Warning: SQLAlchemy not available - using file-based storage")

# Import our library services
from app.database.library_schema import (
    Base, DatabaseManager, Library, Symbol, Footprint, Component,
    ComponentParameter, Keyword, Tag, SearchIndex
)
from app.services.library_cache import LibraryCacheManager
from app.services.search_indexer import SearchIndexer
from app.services.parametric_search import ParametricSearchEngine

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('library_initialization.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class KiCadSymbolParser:
    """Parser for KiCad symbol files (.kicad_sym)"""
    
    def __init__(self):
        self.symbol_count = 0
        self.parse_errors = 0
    
    def parse_symbol_file(self, file_path: Path) -> List[Dict]:
        """Parse a KiCad symbol file and return symbol definitions"""
        symbols = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extract symbol definitions using regex
            symbol_pattern = r'\(symbol\s+"([^"]+)"[^)]*?\((?:[^)(]++|\((?:[^)(]++|\([^)(]*+\))*+\))*+\)'
            symbol_matches = re.finditer(symbol_pattern, content, re.DOTALL)
            
            for match in symbol_matches:
                try:
                    symbol_name = match.group(1)
                    symbol_content = match.group(0)
                    
                    # Parse symbol details
                    symbol_data = self._parse_symbol_content(symbol_name, symbol_content)
                    if symbol_data:
                        symbols.append(symbol_data)
                        self.symbol_count += 1
                
                except Exception as e:
                    logger.warning(f"Failed to parse symbol in {file_path}: {e}")
                    self.parse_errors += 1
        
        except Exception as e:
            logger.error(f"Failed to read symbol file {file_path}: {e}")
            self.parse_errors += 1
        
        return symbols
    
    def _parse_symbol_content(self, name: str, content: str) -> Optional[Dict]:
        """Parse individual symbol content"""
        try:
            symbol_data = {
                'name': name,
                'description': '',
                'keywords': [],
                'reference': '',
                'value': '',
                'footprint': '',
                'datasheet': '',
                'pins': [],
                'properties': [],
                'graphics': []
            }
            
            # Extract properties
            property_pattern = r'\(property\s+"([^"]+)"\s+"([^"]*)"'
            properties = re.findall(property_pattern, content)
            
            for prop_name, prop_value in properties:
                if prop_name == 'Reference':
                    symbol_data['reference'] = prop_value
                elif prop_name == 'Value':
                    symbol_data['value'] = prop_value
                elif prop_name == 'Footprint':
                    symbol_data['footprint'] = prop_value
                elif prop_name == 'Datasheet':
                    symbol_data['datasheet'] = prop_value
                elif prop_name == 'Description':
                    symbol_data['description'] = prop_value
                elif prop_name == 'Keywords':
                    symbol_data['keywords'] = [k.strip() for k in prop_value.split(',') if k.strip()]
                
                symbol_data['properties'].append({
                    'name': prop_name,
                    'value': prop_value
                })
            
            # Extract pins
            pin_pattern = r'\(pin\s+([^)]+)\)'
            pins = re.findall(pin_pattern, content)
            
            for i, pin_def in enumerate(pins):
                # Simple pin parsing - would need more sophisticated parsing for production
                symbol_data['pins'].append({
                    'number': str(i + 1),
                    'name': f'Pin{i + 1}',
                    'type': 'unspecified'
                })
            
            # Determine category from name or reference
            symbol_data['category'] = self._determine_category(symbol_data)
            
            return symbol_data
            
        except Exception as e:
            logger.warning(f"Failed to parse symbol content for {name}: {e}")
            return None
    
    def _determine_category(self, symbol_data: Dict) -> str:
        """Determine component category from symbol data"""
        name = symbol_data['name'].lower()
        reference = symbol_data['reference'].lower()
        
        # Simple category mapping
        if any(term in name for term in ['resistor', 'res', 'r_']):
            return 'resistor'
        elif any(term in name for term in ['capacitor', 'cap', 'c_']):
            return 'capacitor'
        elif any(term in name for term in ['inductor', 'ind', 'l_']):
            return 'inductor'
        elif any(term in name for term in ['diode', 'led']):
            return 'diode'
        elif any(term in name for term in ['transistor', 'mosfet', 'bjt']):
            return 'transistor'
        elif any(term in name for term in ['ic', 'mcu', 'cpu', 'amplifier']):
            return 'ic'
        elif any(term in name for term in ['connector', 'header', 'socket']):
            return 'connector'
        elif any(term in name for term in ['switch', 'button']):
            return 'switch'
        elif reference.startswith('r'):
            return 'resistor'
        elif reference.startswith('c'):
            return 'capacitor'
        elif reference.startswith('l'):
            return 'inductor'
        elif reference.startswith('d'):
            return 'diode'
        elif reference.startswith('q'):
            return 'transistor'
        elif reference.startswith('u'):
            return 'ic'
        elif reference.startswith('j'):
            return 'connector'
        elif reference.startswith('s'):
            return 'switch'
        else:
            return 'unknown'


class KiCadFootprintParser:
    """Parser for KiCad footprint files (.kicad_mod)"""
    
    def __init__(self):
        self.footprint_count = 0
        self.parse_errors = 0
    
    def parse_footprint_file(self, file_path: Path) -> Optional[Dict]:
        """Parse a KiCad footprint file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Extract footprint name from filename
            footprint_name = file_path.stem
            
            footprint_data = self._parse_footprint_content(footprint_name, content)
            if footprint_data:
                self.footprint_count += 1
                return footprint_data
        
        except Exception as e:
            logger.warning(f"Failed to parse footprint file {file_path}: {e}")
            self.parse_errors += 1
        
        return None
    
    def _parse_footprint_content(self, name: str, content: str) -> Optional[Dict]:
        """Parse footprint content"""
        try:
            footprint_data = {
                'name': name,
                'description': '',
                'keywords': [],
                'pads': [],
                'graphics': [],
                'models_3d': [],
                'dimensions': {}
            }
            
            # Extract description
            desc_match = re.search(r'\(descr\s+"([^"]*)"', content)
            if desc_match:
                footprint_data['description'] = desc_match.group(1)
            
            # Extract keywords/tags
            tags_match = re.search(r'\(tags\s+"([^"]*)"', content)
            if tags_match:
                footprint_data['keywords'] = [k.strip() for k in tags_match.group(1).split() if k.strip()]
            
            # Extract pads
            pad_pattern = r'\(pad\s+"([^"]*)"[^)]*?\)'
            pads = re.findall(pad_pattern, content)
            
            for pad_num in pads:
                footprint_data['pads'].append({
                    'number': pad_num,
                    'type': 'smd',  # Default assumption
                    'shape': 'rect'  # Default assumption
                })
            
            # Extract 3D models
            model_pattern = r'\(model\s+"([^"]*)"'
            models = re.findall(model_pattern, content)
            
            for model_path in models:
                footprint_data['models_3d'].append({
                    'path': model_path
                })
            
            # Determine package type and mounting type
            footprint_data['package_type'] = self._determine_package_type(name)
            footprint_data['mounting_type'] = self._determine_mounting_type(name, footprint_data['pads'])
            
            # Determine category
            footprint_data['category'] = self._determine_category(footprint_data)
            
            return footprint_data
            
        except Exception as e:
            logger.warning(f"Failed to parse footprint content for {name}: {e}")
            return None
    
    def _determine_package_type(self, name: str) -> str:
        """Determine package type from footprint name"""
        name_lower = name.lower()
        
        if any(term in name_lower for term in ['0402', '0603', '0805', '1206']):
            return 'smd_passive'
        elif any(term in name_lower for term in ['soic', 'sop']):
            return 'soic'
        elif any(term in name_lower for term in ['qfp', 'tqfp']):
            return 'qfp'
        elif any(term in name_lower for term in ['bga']):
            return 'bga'
        elif any(term in name_lower for term in ['dip']):
            return 'dip'
        elif any(term in name_lower for term in ['sot']):
            return 'sot'
        else:
            return 'unknown'
    
    def _determine_mounting_type(self, name: str, pads: List[Dict]) -> str:
        """Determine mounting type"""
        name_lower = name.lower()
        
        if any(term in name_lower for term in ['smd', 'smt', '0402', '0603', '0805', '1206', 'soic', 'qfp', 'bga']):
            return 'smd'
        elif any(term in name_lower for term in ['dip', 'through', 'th']):
            return 'through_hole'
        else:
            # Guess based on pad count
            if len(pads) <= 4:
                return 'smd'
            else:
                return 'through_hole'
    
    def _determine_category(self, footprint_data: Dict) -> str:
        """Determine category from footprint data"""
        name = footprint_data['name'].lower()
        
        if any(term in name for term in ['r_', 'resistor']):
            return 'resistor'
        elif any(term in name for term in ['c_', 'capacitor']):
            return 'capacitor'
        elif any(term in name for term in ['l_', 'inductor']):
            return 'inductor'
        elif any(term in name for term in ['d_', 'diode', 'led']):
            return 'diode'
        elif any(term in name for term in ['sot', 'to-']):
            return 'transistor'
        elif any(term in name for term in ['soic', 'qfp', 'bga', 'lga']):
            return 'ic'
        elif any(term in name for term in ['connector', 'header', 'socket']):
            return 'connector'
        else:
            return 'unknown'


class LibraryInitializer:
    """Main library initialization class"""
    
    def __init__(self, database_url: str = None, libraries_dir: str = None):
        self.database_url = database_url or "sqlite:///./kicad_libraries.db"
        self.libraries_dir = Path(libraries_dir) if libraries_dir else Path.home() / '.kicad_libraries'
        
        # Initialize database
        if SQLALCHEMY_AVAILABLE:
            self.engine = create_engine(
                self.database_url,
                poolclass=StaticPool if 'sqlite' in self.database_url else None,
                echo=False
            )
            self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        else:
            self.engine = None
            self.SessionLocal = None
        
        # Initialize parsers
        self.symbol_parser = KiCadSymbolParser()
        self.footprint_parser = KiCadFootprintParser()
        
        # Initialize services
        self.cache_manager = LibraryCacheManager()
        self.search_indexer = SearchIndexer()
        self.parametric_search = ParametricSearchEngine()
        
        # Statistics
        self.stats = {
            'libraries_processed': 0,
            'symbols_processed': 0,
            'footprints_processed': 0,
            'components_created': 0,
            'parameters_extracted': 0,
            'errors': 0,
            'start_time': None,
            'end_time': None
        }
    
    def create_database_schema(self):
        """Create database tables and indexes"""
        if not SQLALCHEMY_AVAILABLE:
            logger.warning("SQLAlchemy not available - skipping database schema creation")
            return
        
        try:
            logger.info("Creating database schema...")
            
            # Create all tables
            Base.metadata.create_all(bind=self.engine)
            
            # Create database functions and triggers
            db_manager = DatabaseManager()
            db_manager.create_search_functions(self.engine)
            db_manager.create_performance_indexes(self.engine)
            
            logger.info("Database schema created successfully")
            
        except Exception as e:
            logger.error(f"Failed to create database schema: {e}")
            raise
    
    def discover_libraries(self) -> List[Tuple[str, Path]]:
        """Discover available KiCad libraries in the libraries directory"""
        libraries = []
        
        if not self.libraries_dir.exists():
            logger.warning(f"Libraries directory does not exist: {self.libraries_dir}")
            return libraries
        
        # Look for symbol libraries
        symbols_dir = self.libraries_dir / 'symbols'
        if symbols_dir.exists():
            for lib_file in symbols_dir.rglob('*.kicad_sym'):
                lib_name = lib_file.stem
                libraries.append(('symbol', lib_file))
        
        # Look for footprint libraries
        footprints_dir = self.libraries_dir / 'footprints'
        if footprints_dir.exists():
            for pretty_dir in footprints_dir.rglob('*.pretty'):
                if pretty_dir.is_dir():
                    lib_name = pretty_dir.stem
                    libraries.append(('footprint_collection', pretty_dir))
        
        logger.info(f"Discovered {len(libraries)} libraries")
        return libraries
    
    async def process_symbol_library(self, lib_file: Path) -> Tuple[int, int]:
        """Process a symbol library file"""
        symbols_processed = 0
        errors = 0
        
        try:
            logger.info(f"Processing symbol library: {lib_file.name}")
            
            # Parse symbols from file
            symbols = self.symbol_parser.parse_symbol_file(lib_file)
            
            # Process each symbol
            for symbol_data in symbols:
                try:
                    # Extract parameters
                    parameters = self.parametric_search.extract_parameters_from_symbol(symbol_data)
                    
                    # Index symbol for search
                    await self.search_indexer.index_symbol(symbol_data, lib_file.stem)
                    
                    # Cache symbol data
                    await self.cache_manager.put_symbol(lib_file.stem, symbol_data['name'], symbol_data)
                    
                    # Store in database if available
                    if self.SessionLocal:
                        await self._store_symbol_in_db(lib_file.stem, symbol_data, parameters)
                    
                    symbols_processed += 1
                    self.stats['symbols_processed'] += 1
                    
                    if len(parameters) > 0:
                        self.stats['parameters_extracted'] += len(parameters)
                
                except Exception as e:
                    logger.warning(f"Failed to process symbol {symbol_data.get('name', 'unknown')}: {e}")
                    errors += 1
                    self.stats['errors'] += 1
        
        except Exception as e:
            logger.error(f"Failed to process symbol library {lib_file}: {e}")
            errors += 1
            self.stats['errors'] += 1
        
        return symbols_processed, errors
    
    async def process_footprint_collection(self, pretty_dir: Path) -> Tuple[int, int]:
        """Process a footprint collection (.pretty directory)"""
        footprints_processed = 0
        errors = 0
        
        try:
            logger.info(f"Processing footprint collection: {pretty_dir.name}")
            
            # Process each .kicad_mod file
            for mod_file in pretty_dir.glob('*.kicad_mod'):
                try:
                    footprint_data = self.footprint_parser.parse_footprint_file(mod_file)
                    
                    if footprint_data:
                        # Index footprint for search
                        await self.search_indexer.index_footprint(footprint_data, pretty_dir.stem)
                        
                        # Cache footprint data
                        await self.cache_manager.put_footprint(pretty_dir.stem, footprint_data['name'], footprint_data)
                        
                        # Store in database if available
                        if self.SessionLocal:
                            await self._store_footprint_in_db(pretty_dir.stem, footprint_data)
                        
                        footprints_processed += 1
                        self.stats['footprints_processed'] += 1
                
                except Exception as e:
                    logger.warning(f"Failed to process footprint {mod_file.name}: {e}")
                    errors += 1
                    self.stats['errors'] += 1
        
        except Exception as e:
            logger.error(f"Failed to process footprint collection {pretty_dir}: {e}")
            errors += 1
            self.stats['errors'] += 1
        
        return footprints_processed, errors
    
    async def _store_symbol_in_db(self, library_name: str, symbol_data: Dict, parameters: List):
        """Store symbol in database"""
        if not self.SessionLocal:
            return
        
        try:
            session = self.SessionLocal()
            
            # Get or create library
            library = session.query(Library).filter_by(name=library_name).first()
            if not library:
                library = Library(
                    name=library_name,
                    display_name=library_name,
                    description=f"KiCad symbol library: {library_name}",
                    is_official=True,
                    is_active=True
                )
                session.add(library)
                session.flush()
            
            # Create symbol
            symbol = Symbol(
                library_id=library.id,
                name=symbol_data['name'],
                description=symbol_data.get('description', ''),
                category=symbol_data.get('category', 'unknown'),
                reference=symbol_data.get('reference', ''),
                value=symbol_data.get('value', ''),
                footprint=symbol_data.get('footprint', ''),
                datasheet=symbol_data.get('datasheet', ''),
                pin_count=len(symbol_data.get('pins', [])),
                pins=symbol_data.get('pins', []),
                properties=symbol_data.get('properties', []),
                keywords_text=' '.join(symbol_data.get('keywords', []))
            )
            
            session.add(symbol)
            session.flush()
            
            # Add parameters
            for param in parameters:
                db_param = ComponentParameter(
                    symbol_id=symbol.id,
                    parameter_name=param.name,
                    parameter_type=param.name,
                    value_numeric=param.value if isinstance(param.value, (int, float)) else None,
                    value_text=str(param.value),
                    unit=param.unit,
                    confidence=param.confidence,
                    source=param.source
                )
                session.add(db_param)
            
            session.commit()
            session.close()
        
        except Exception as e:
            logger.error(f"Failed to store symbol in database: {e}")
            if session:
                session.rollback()
                session.close()
    
    async def _store_footprint_in_db(self, library_name: str, footprint_data: Dict):
        """Store footprint in database"""
        if not self.SessionLocal:
            return
        
        try:
            session = self.SessionLocal()
            
            # Get or create library
            library = session.query(Library).filter_by(name=library_name).first()
            if not library:
                library = Library(
                    name=library_name,
                    display_name=library_name,
                    description=f"KiCad footprint library: {library_name}",
                    is_official=True,
                    is_active=True
                )
                session.add(library)
                session.flush()
            
            # Create footprint
            footprint = Footprint(
                library_id=library.id,
                name=footprint_data['name'],
                description=footprint_data.get('description', ''),
                category=footprint_data.get('category', 'unknown'),
                package_type=footprint_data.get('package_type', ''),
                mounting_type=footprint_data.get('mounting_type', ''),
                pad_count=len(footprint_data.get('pads', [])),
                pads=footprint_data.get('pads', []),
                models_3d=footprint_data.get('models_3d', []),
                keywords_text=' '.join(footprint_data.get('keywords', []))
            )
            
            session.add(footprint)
            session.commit()
            session.close()
        
        except Exception as e:
            logger.error(f"Failed to store footprint in database: {e}")
            if session:
                session.rollback()
                session.close()
    
    async def initialize_libraries(self) -> Dict[str, int]:
        """Main library initialization process"""
        self.stats['start_time'] = datetime.now()
        
        logger.info("Starting library initialization...")
        
        try:
            # Create database schema
            self.create_database_schema()
            
            # Discover libraries
            libraries = self.discover_libraries()
            
            if not libraries:
                logger.warning("No libraries found to process")
                return self.stats
            
            # Process libraries
            for lib_type, lib_path in libraries:
                try:
                    if lib_type == 'symbol':
                        symbols, errors = await self.process_symbol_library(lib_path)
                        logger.info(f"Processed {symbols} symbols from {lib_path.name} ({errors} errors)")
                    elif lib_type == 'footprint_collection':
                        footprints, errors = await self.process_footprint_collection(lib_path)
                        logger.info(f"Processed {footprints} footprints from {lib_path.name} ({errors} errors)")
                    
                    self.stats['libraries_processed'] += 1
                
                except Exception as e:
                    logger.error(f"Failed to process library {lib_path}: {e}")
                    self.stats['errors'] += 1
            
            # Optimize search indexes
            await self.search_indexer.optimize_index()
            
            self.stats['end_time'] = datetime.now()
            
            # Print summary
            self._print_summary()
            
            return self.stats
        
        except Exception as e:
            logger.error(f"Library initialization failed: {e}")
            self.stats['errors'] += 1
            raise
    
    def _print_summary(self):
        """Print initialization summary"""
        duration = (self.stats['end_time'] - self.stats['start_time']).total_seconds()
        
        print("\n" + "="*60)
        print("LIBRARY INITIALIZATION SUMMARY")
        print("="*60)
        print(f"Libraries processed: {self.stats['libraries_processed']}")
        print(f"Symbols processed: {self.stats['symbols_processed']}")
        print(f"Footprints processed: {self.stats['footprints_processed']}")
        print(f"Parameters extracted: {self.stats['parameters_extracted']}")
        print(f"Errors encountered: {self.stats['errors']}")
        print(f"Total time: {duration:.1f} seconds")
        print(f"Processing rate: {(self.stats['symbols_processed'] + self.stats['footprints_processed']) / duration:.1f} items/second")
        print("="*60)


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Initialize KiCad library database')
    parser.add_argument('--database-url', type=str,
                       default="sqlite:///./kicad_libraries.db",
                       help='Database URL (default: SQLite file)')
    parser.add_argument('--libraries-dir', type=str,
                       help='Directory containing downloaded libraries')
    parser.add_argument('--create-schema-only', action='store_true',
                       help='Only create database schema, do not process libraries')
    
    args = parser.parse_args()
    
    async def run_initialization():
        initializer = LibraryInitializer(
            database_url=args.database_url,
            libraries_dir=args.libraries_dir
        )
        
        if args.create_schema_only:
            initializer.create_database_schema()
            logger.info("Database schema created successfully")
        else:
            stats = await initializer.initialize_libraries()
            
            # Exit with error code if there were significant errors
            error_rate = stats['errors'] / max(stats['symbols_processed'] + stats['footprints_processed'], 1)
            if error_rate > 0.1:  # More than 10% errors
                logger.warning(f"High error rate: {error_rate:.1%}")
                sys.exit(1)
    
    try:
        asyncio.run(run_initialization())
    except KeyboardInterrupt:
        logger.info("Initialization interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Initialization failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()