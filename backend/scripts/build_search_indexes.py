#!/usr/bin/env python3
"""
Search Index Builder Script

Builds and optimizes search indexes for fast component discovery.
Creates full-text search indexes, parameter indexes, and categorization data.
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
import time

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    SQLALCHEMY_AVAILABLE = True
except ImportError:
    SQLALCHEMY_AVAILABLE = False
    print("Warning: SQLAlchemy not available")

# Import our services
from app.services.search_indexer import SearchIndexer, SearchDocument, CategoryClassifier
from app.services.library_cache import LibraryCacheManager
from app.services.parametric_search import ParametricSearchEngine
from app.database.library_schema import Base, Library, Symbol, Footprint, Component

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('search_index_build.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class SearchIndexBuilder:
    """Builds and manages search indexes for component libraries"""
    
    def __init__(self, database_url: str = None, index_dir: str = None, cache_dir: str = None):
        self.database_url = database_url or "sqlite:///./kicad_libraries.db"
        self.index_dir = Path(index_dir) if index_dir else Path.home() / '.kicad_search'
        self.cache_dir = Path(cache_dir) if cache_dir else Path.home() / '.kicad_cache'
        
        # Initialize database connection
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
        
        # Initialize services
        self.search_indexer = SearchIndexer(str(self.index_dir))
        self.cache_manager = LibraryCacheManager(str(self.cache_dir))
        self.parametric_search = ParametricSearchEngine()
        self.classifier = CategoryClassifier()
        
        # Statistics
        self.stats = {
            'symbols_indexed': 0,
            'footprints_indexed': 0,
            'components_indexed': 0,
            'parameters_indexed': 0,
            'categories_classified': 0,
            'search_documents_created': 0,
            'errors': 0,
            'start_time': None,
            'end_time': None,
            'index_optimization_time': 0,
            'total_processing_time': 0
        }
    
    async def load_data_from_database(self) -> Tuple[List[Dict], List[Dict], List[Dict]]:
        """Load symbols, footprints, and components from database"""
        symbols = []
        footprints = []
        components = []
        
        if not self.SessionLocal:
            logger.warning("No database connection available")
            return symbols, footprints, components
        
        try:
            session = self.SessionLocal()
            
            # Load symbols
            symbol_records = session.query(Symbol).all()
            for symbol in symbol_records:
                symbols.append({
                    'id': str(symbol.id),
                    'name': symbol.name,
                    'display_name': symbol.display_name or symbol.name,
                    'description': symbol.description or '',
                    'category': symbol.category or 'unknown',
                    'subcategory': symbol.subcategory or '',
                    'library_name': symbol.library.name if symbol.library else 'unknown',
                    'reference': symbol.reference or '',
                    'value': symbol.value or '',
                    'footprint': symbol.footprint or '',
                    'manufacturer': symbol.manufacturer or '',
                    'manufacturer_part_number': symbol.manufacturer_part_number or '',
                    'datasheet': symbol.datasheet or '',
                    'keywords': (symbol.keywords_text or '').split() if symbol.keywords_text else [],
                    'pin_count': symbol.pin_count or 0,
                    'pins': symbol.pins or [],
                    'properties': symbol.properties or [],
                    'created_at': symbol.created_at,
                    'updated_at': symbol.updated_at
                })
            
            # Load footprints
            footprint_records = session.query(Footprint).all()
            for footprint in footprint_records:
                footprints.append({
                    'id': str(footprint.id),
                    'name': footprint.name,
                    'display_name': footprint.display_name or footprint.name,
                    'description': footprint.description or '',
                    'category': footprint.category or 'unknown',
                    'subcategory': footprint.subcategory or '',
                    'library_name': footprint.library.name if footprint.library else 'unknown',
                    'package_type': footprint.package_type or '',
                    'mounting_type': footprint.mounting_type or '',
                    'manufacturer': footprint.manufacturer or '',
                    'keywords': (footprint.keywords_text or '').split() if footprint.keywords_text else [],
                    'pad_count': footprint.pad_count or 0,
                    'pads': footprint.pads or [],
                    'dimensions': {
                        'length': footprint.length or 0,
                        'width': footprint.width or 0,
                        'height': footprint.height or 0
                    },
                    'models_3d': footprint.models_3d or [],
                    'created_at': footprint.created_at,
                    'updated_at': footprint.updated_at
                })
            
            # Load components (if any)
            component_records = session.query(Component).all()
            for component in component_records:
                components.append({
                    'id': str(component.id),
                    'name': component.name,
                    'display_name': component.display_name or component.name,
                    'description': component.description or '',
                    'category': component.category or 'unknown',
                    'subcategory': component.subcategory or '',
                    'library_name': component.library.name if component.library else 'unknown',
                    'manufacturer': component.manufacturer or '',
                    'manufacturer_part_number': component.manufacturer_part_number or '',
                    'datasheet': component.datasheet or '',
                    'value': component.value or '',
                    'symbol_id': str(component.symbol_id) if component.symbol_id else None,
                    'footprint_id': str(component.footprint_id) if component.footprint_id else None,
                    'created_at': component.created_at,
                    'updated_at': component.updated_at
                })
            
            session.close()
            
            logger.info(f"Loaded {len(symbols)} symbols, {len(footprints)} footprints, {len(components)} components from database")
            
        except Exception as e:
            logger.error(f"Failed to load data from database: {e}")
            if 'session' in locals():
                session.close()
        
        return symbols, footprints, components
    
    async def load_data_from_cache(self) -> Tuple[List[Dict], List[Dict]]:
        """Load data from cache files as fallback"""
        symbols = []
        footprints = []
        
        try:
            # This would require integration with actual cache structure
            # For now, return empty lists
            logger.info("Cache-based data loading not implemented yet")
        except Exception as e:
            logger.error(f"Failed to load data from cache: {e}")
        
        return symbols, footprints
    
    async def build_symbol_indexes(self, symbols: List[Dict]) -> int:
        """Build search indexes for symbols"""
        indexed_count = 0
        
        logger.info(f"Building indexes for {len(symbols)} symbols...")
        
        for symbol in symbols:
            try:
                # Extract parameters
                parameters = self.parametric_search.extract_parameters_from_symbol(symbol)
                
                # Create search document
                doc = SearchDocument(
                    id=f"symbol:{symbol['library_name']}:{symbol['name']}",
                    type='symbol',
                    library_name=symbol['library_name'],
                    name=symbol['name'],
                    display_name=symbol['display_name'],
                    description=symbol['description'],
                    category=symbol['category'],
                    subcategory=symbol['subcategory'],
                    keywords=symbol['keywords'],
                    manufacturer=symbol['manufacturer'],
                    part_number=symbol['manufacturer_part_number'],
                    datasheet=symbol['datasheet'],
                    parameters={param.name: param.value for param in parameters},
                    created_at=symbol.get('created_at'),
                    updated_at=symbol.get('updated_at')
                )
                
                # Auto-classify if needed
                if not doc.category or doc.category == 'unknown':
                    category, subcategory, confidence = self.classifier.classify(doc)
                    if confidence > 0.5:
                        doc.category = category
                        doc.subcategory = subcategory
                        self.stats['categories_classified'] += 1
                
                # Index the document
                self.search_indexer.search_index.add_document(doc)
                
                indexed_count += 1
                self.stats['symbols_indexed'] += 1
                
                if len(parameters) > 0:
                    self.stats['parameters_indexed'] += len(parameters)
                
                # Log progress
                if indexed_count % 100 == 0:
                    logger.info(f"Indexed {indexed_count}/{len(symbols)} symbols...")
            
            except Exception as e:
                logger.warning(f"Failed to index symbol {symbol.get('name', 'unknown')}: {e}")
                self.stats['errors'] += 1
        
        logger.info(f"Successfully indexed {indexed_count} symbols")
        return indexed_count
    
    async def build_footprint_indexes(self, footprints: List[Dict]) -> int:
        """Build search indexes for footprints"""
        indexed_count = 0
        
        logger.info(f"Building indexes for {len(footprints)} footprints...")
        
        for footprint in footprints:
            try:
                # Extract parameters
                parameters = self.parametric_search.extract_parameters_from_footprint(footprint)
                
                # Create search document
                doc = SearchDocument(
                    id=f"footprint:{footprint['library_name']}:{footprint['name']}",
                    type='footprint',
                    library_name=footprint['library_name'],
                    name=footprint['name'],
                    display_name=footprint['display_name'],
                    description=footprint['description'],
                    category=footprint['category'],
                    subcategory=footprint['subcategory'],
                    keywords=footprint['keywords'],
                    manufacturer=footprint['manufacturer'],
                    parameters={
                        'package_type': footprint['package_type'],
                        'mounting_type': footprint['mounting_type'],
                        'pad_count': footprint['pad_count'],
                        'length': footprint['dimensions']['length'],
                        'width': footprint['dimensions']['width'],
                        'height': footprint['dimensions']['height']
                    },
                    created_at=footprint.get('created_at'),
                    updated_at=footprint.get('updated_at')
                )
                
                # Index the document
                self.search_indexer.search_index.add_document(doc)
                
                indexed_count += 1
                self.stats['footprints_indexed'] += 1
                
                if len(parameters) > 0:
                    self.stats['parameters_indexed'] += len(parameters)
                
                # Log progress
                if indexed_count % 100 == 0:
                    logger.info(f"Indexed {indexed_count}/{len(footprints)} footprints...")
            
            except Exception as e:
                logger.warning(f"Failed to index footprint {footprint.get('name', 'unknown')}: {e}")
                self.stats['errors'] += 1
        
        logger.info(f"Successfully indexed {indexed_count} footprints")
        return indexed_count
    
    async def build_component_indexes(self, components: List[Dict]) -> int:
        """Build search indexes for complete components"""
        indexed_count = 0
        
        logger.info(f"Building indexes for {len(components)} components...")
        
        for component in components:
            try:
                # Create search document
                doc = SearchDocument(
                    id=f"component:{component['library_name']}:{component['name']}",
                    type='component',
                    library_name=component['library_name'],
                    name=component['name'],
                    display_name=component['display_name'],
                    description=component['description'],
                    category=component['category'],
                    subcategory=component['subcategory'],
                    manufacturer=component['manufacturer'],
                    part_number=component['manufacturer_part_number'],
                    datasheet=component['datasheet'],
                    parameters={'value': component['value']},
                    created_at=component.get('created_at'),
                    updated_at=component.get('updated_at')
                )
                
                # Auto-classify if needed
                if not doc.category or doc.category == 'unknown':
                    category, subcategory, confidence = self.classifier.classify(doc)
                    if confidence > 0.5:
                        doc.category = category
                        doc.subcategory = subcategory
                        self.stats['categories_classified'] += 1
                
                # Index the document
                self.search_indexer.search_index.add_document(doc)
                
                indexed_count += 1
                self.stats['components_indexed'] += 1
                
                # Log progress
                if indexed_count % 100 == 0:
                    logger.info(f"Indexed {indexed_count}/{len(components)} components...")
            
            except Exception as e:
                logger.warning(f"Failed to index component {component.get('name', 'unknown')}: {e}")
                self.stats['errors'] += 1
        
        logger.info(f"Successfully indexed {indexed_count} components")
        return indexed_count
    
    async def create_category_statistics(self, symbols: List[Dict], footprints: List[Dict], components: List[Dict]):
        """Create category-based statistics and metadata"""
        try:
            logger.info("Creating category statistics...")
            
            # Count by category
            symbol_categories = {}
            footprint_categories = {}
            component_categories = {}
            
            for symbol in symbols:
                category = symbol.get('category', 'unknown')
                symbol_categories[category] = symbol_categories.get(category, 0) + 1
            
            for footprint in footprints:
                category = footprint.get('category', 'unknown')
                footprint_categories[category] = footprint_categories.get(category, 0) + 1
            
            for component in components:
                category = component.get('category', 'unknown')
                component_categories[category] = component_categories.get(category, 0) + 1
            
            # Create statistics file
            stats_data = {
                'generated_at': datetime.now().isoformat(),
                'total_symbols': len(symbols),
                'total_footprints': len(footprints),
                'total_components': len(components),
                'symbol_categories': symbol_categories,
                'footprint_categories': footprint_categories,
                'component_categories': component_categories,
                'top_categories': {
                    'symbols': sorted(symbol_categories.items(), key=lambda x: x[1], reverse=True)[:10],
                    'footprints': sorted(footprint_categories.items(), key=lambda x: x[1], reverse=True)[:10],
                    'components': sorted(component_categories.items(), key=lambda x: x[1], reverse=True)[:10]
                }
            }
            
            # Save statistics
            stats_file = self.index_dir / 'category_statistics.json'
            with open(stats_file, 'w') as f:
                json.dump(stats_data, f, indent=2)
            
            logger.info(f"Category statistics saved to {stats_file}")
            
        except Exception as e:
            logger.error(f"Failed to create category statistics: {e}")
    
    async def create_keyword_index(self, symbols: List[Dict], footprints: List[Dict]):
        """Create keyword-based search index"""
        try:
            logger.info("Creating keyword index...")
            
            keyword_index = {}
            
            # Process symbols
            for symbol in symbols:
                for keyword in symbol.get('keywords', []):
                    if keyword not in keyword_index:
                        keyword_index[keyword] = {'symbols': [], 'footprints': []}
                    
                    keyword_index[keyword]['symbols'].append({
                        'name': symbol['name'],
                        'library': symbol['library_name'],
                        'category': symbol['category']
                    })
            
            # Process footprints
            for footprint in footprints:
                for keyword in footprint.get('keywords', []):
                    if keyword not in keyword_index:
                        keyword_index[keyword] = {'symbols': [], 'footprints': []}
                    
                    keyword_index[keyword]['footprints'].append({
                        'name': footprint['name'],
                        'library': footprint['library_name'],
                        'category': footprint['category']
                    })
            
            # Save keyword index
            keyword_file = self.index_dir / 'keyword_index.json'
            with open(keyword_file, 'w') as f:
                json.dump(keyword_index, f, indent=2)
            
            logger.info(f"Keyword index with {len(keyword_index)} keywords saved to {keyword_file}")
            
        except Exception as e:
            logger.error(f"Failed to create keyword index: {e}")
    
    async def optimize_indexes(self):
        """Optimize search indexes for better performance"""
        try:
            logger.info("Optimizing search indexes...")
            start_time = time.time()
            
            # Optimize main search index
            await self.search_indexer.optimize_index()
            
            optimization_time = time.time() - start_time
            self.stats['index_optimization_time'] = optimization_time
            
            logger.info(f"Index optimization completed in {optimization_time:.2f} seconds")
            
        except Exception as e:
            logger.error(f"Failed to optimize indexes: {e}")
    
    async def test_search_performance(self):
        """Test search performance with sample queries"""
        try:
            logger.info("Testing search performance...")
            
            test_queries = [
                "resistor",
                "capacitor 100nF",
                "microcontroller",
                "LED",
                "connector",
                "transistor MOSFET",
                "amplifier op-amp",
                "crystal oscillator"
            ]
            
            total_time = 0
            successful_queries = 0
            
            for query in test_queries:
                try:
                    start_time = time.time()
                    results = await self.search_indexer.search(query, max_results=10)
                    query_time = time.time() - start_time
                    
                    total_time += query_time
                    successful_queries += 1
                    
                    logger.info(f"Query '{query}': {len(results)} results in {query_time:.3f}s")
                
                except Exception as e:
                    logger.warning(f"Test query '{query}' failed: {e}")
            
            if successful_queries > 0:
                avg_time = total_time / successful_queries
                logger.info(f"Average search time: {avg_time:.3f}s per query")
            
        except Exception as e:
            logger.error(f"Search performance test failed: {e}")
    
    async def build_all_indexes(self) -> Dict[str, int]:
        """Build all search indexes"""
        self.stats['start_time'] = datetime.now()
        
        try:
            logger.info("Starting search index build process...")
            
            # Load data
            start_time = time.time()
            symbols, footprints, components = await self.load_data_from_database()
            
            if not symbols and not footprints and not components:
                # Fallback to cache
                symbols, footprints = await self.load_data_from_cache()
            
            if not symbols and not footprints and not components:
                logger.error("No data found to index")
                return self.stats
            
            load_time = time.time() - start_time
            logger.info(f"Data loaded in {load_time:.2f} seconds")
            
            # Build indexes
            start_time = time.time()
            
            if symbols:
                await self.build_symbol_indexes(symbols)
            
            if footprints:
                await self.build_footprint_indexes(footprints)
            
            if components:
                await self.build_component_indexes(components)
            
            index_time = time.time() - start_time
            self.stats['total_processing_time'] = index_time
            logger.info(f"Indexes built in {index_time:.2f} seconds")
            
            # Create additional indexes
            await self.create_category_statistics(symbols, footprints, components)
            await self.create_keyword_index(symbols, footprints)
            
            # Optimize indexes
            await self.optimize_indexes()
            
            # Test performance
            await self.test_search_performance()
            
            self.stats['end_time'] = datetime.now()
            self.stats['search_documents_created'] = (
                self.stats['symbols_indexed'] + 
                self.stats['footprints_indexed'] + 
                self.stats['components_indexed']
            )
            
            # Print summary
            self._print_summary()
            
            return self.stats
        
        except Exception as e:
            logger.error(f"Index build failed: {e}")
            self.stats['errors'] += 1
            raise
    
    def _print_summary(self):
        """Print build summary"""
        duration = (self.stats['end_time'] - self.stats['start_time']).total_seconds()
        
        print("\n" + "="*60)
        print("SEARCH INDEX BUILD SUMMARY")
        print("="*60)
        print(f"Symbols indexed: {self.stats['symbols_indexed']:,}")
        print(f"Footprints indexed: {self.stats['footprints_indexed']:,}")
        print(f"Components indexed: {self.stats['components_indexed']:,}")
        print(f"Total search documents: {self.stats['search_documents_created']:,}")
        print(f"Parameters indexed: {self.stats['parameters_indexed']:,}")
        print(f"Categories classified: {self.stats['categories_classified']:,}")
        print(f"Errors: {self.stats['errors']}")
        print(f"Total time: {duration:.1f} seconds")
        print(f"Processing time: {self.stats['total_processing_time']:.1f} seconds")
        print(f"Optimization time: {self.stats['index_optimization_time']:.1f} seconds")
        print(f"Indexing rate: {self.stats['search_documents_created'] / max(duration, 1):.1f} docs/second")
        print(f"Index directory: {self.index_dir}")
        print("="*60)


def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Build search indexes for KiCad libraries')
    parser.add_argument('--database-url', type=str,
                       default="sqlite:///./kicad_libraries.db",
                       help='Database URL (default: SQLite file)')
    parser.add_argument('--index-dir', type=str,
                       help='Directory to store search indexes')
    parser.add_argument('--cache-dir', type=str,
                       help='Directory containing cached library data')
    parser.add_argument('--rebuild', action='store_true',
                       help='Rebuild indexes from scratch')
    parser.add_argument('--test-only', action='store_true',
                       help='Only run search performance tests')
    
    args = parser.parse_args()
    
    async def run_build():
        builder = SearchIndexBuilder(
            database_url=args.database_url,
            index_dir=args.index_dir,
            cache_dir=args.cache_dir
        )
        
        if args.test_only:
            await builder.test_search_performance()
        else:
            if args.rebuild and builder.index_dir.exists():
                import shutil
                shutil.rmtree(builder.index_dir)
                builder.index_dir.mkdir(parents=True, exist_ok=True)
            
            stats = await builder.build_all_indexes()
            
            # Exit with error code if there were significant errors
            total_items = stats['symbols_indexed'] + stats['footprints_indexed'] + stats['components_indexed']
            if total_items == 0:
                logger.error("No items were indexed")
                sys.exit(1)
            
            error_rate = stats['errors'] / max(total_items, 1)
            if error_rate > 0.1:  # More than 10% errors
                logger.warning(f"High error rate: {error_rate:.1%}")
                sys.exit(1)
    
    try:
        asyncio.run(run_build())
    except KeyboardInterrupt:
        logger.info("Index build interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Index build failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()