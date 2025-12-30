"""
Search Indexing Service

Builds and maintains full-text search indexes for KiCad library components.
Provides fast search, categorization, and parameter indexing capabilities.
"""

import asyncio
import logging
import json
import re
from typing import Dict, List, Optional, Any, Set, Tuple, Union
from datetime import datetime, timedelta
from pathlib import Path
from dataclasses import dataclass, asdict
from collections import defaultdict, Counter
import hashlib
import pickle
import math

# Optional dependencies for advanced search
try:
    import whoosh
    from whoosh.index import create_index, open_dir, exists_in
    from whoosh.fields import Schema, TEXT, ID, NUMERIC, DATETIME, BOOLEAN, KEYWORD
    from whoosh.qparser import QueryParser, MultifieldParser
    from whoosh.query import Term, And, Or, Range, FuzzyTerm
    from whoosh.analysis import StandardAnalyzer, StemmingAnalyzer
    from whoosh.scoring import TF_IDF, BM25F
    WHOOSH_AVAILABLE = True
except ImportError:
    WHOOSH_AVAILABLE = False
    logger.warning("Whoosh not available - using simple search implementation")

logger = logging.getLogger(__name__)


@dataclass
class SearchDocument:
    """Document for search indexing"""
    id: str
    type: str  # symbol, footprint, component
    library_name: str
    name: str
    display_name: str = ""
    description: str = ""
    category: str = ""
    subcategory: str = ""
    keywords: List[str] = None
    parameters: Dict[str, Any] = None
    manufacturer: str = ""
    part_number: str = ""
    datasheet: str = ""
    created_at: datetime = None
    updated_at: datetime = None
    
    def __post_init__(self):
        if self.keywords is None:
            self.keywords = []
        if self.parameters is None:
            self.parameters = {}
        if self.created_at is None:
            self.created_at = datetime.now()
        if self.updated_at is None:
            self.updated_at = self.created_at


@dataclass
class SearchResult:
    """Search result with relevance scoring"""
    document: SearchDocument
    score: float
    highlights: Dict[str, str] = None
    match_reasons: List[str] = None
    
    def __post_init__(self):
        if self.highlights is None:
            self.highlights = {}
        if self.match_reasons is None:
            self.match_reasons = []


@dataclass
class IndexStats:
    """Search index statistics"""
    total_documents: int
    documents_by_type: Dict[str, int]
    documents_by_library: Dict[str, int]
    documents_by_category: Dict[str, int]
    last_update: datetime
    index_size_mb: float
    average_doc_size: float


class SimpleSearchIndex:
    """Simple in-memory search index for when Whoosh is not available"""
    
    def __init__(self):
        self.documents: Dict[str, SearchDocument] = {}
        self.word_index: Dict[str, Set[str]] = defaultdict(set)
        self.category_index: Dict[str, Set[str]] = defaultdict(set)
        self.parameter_index: Dict[str, Dict[str, Set[str]]] = defaultdict(lambda: defaultdict(set))
        
    def _tokenize(self, text: str) -> List[str]:
        """Simple tokenization"""
        if not text:
            return []
        
        # Convert to lowercase and split on non-alphanumeric
        tokens = re.findall(r'\b\w+\b', text.lower())
        return tokens
    
    def add_document(self, doc: SearchDocument):
        """Add document to index"""
        self.documents[doc.id] = doc
        
        # Index all text fields
        all_text = f"{doc.name} {doc.display_name} {doc.description} {' '.join(doc.keywords)} {doc.manufacturer} {doc.part_number}"
        tokens = self._tokenize(all_text)
        
        for token in tokens:
            self.word_index[token].add(doc.id)
        
        # Index category
        if doc.category:
            self.category_index[doc.category.lower()].add(doc.id)
        if doc.subcategory:
            self.category_index[doc.subcategory.lower()].add(doc.id)
        
        # Index parameters
        for param_name, param_value in doc.parameters.items():
            if isinstance(param_value, (int, float)):
                # Numeric parameter - create range buckets
                ranges = self._create_numeric_ranges(param_value)
                for range_key in ranges:
                    self.parameter_index[param_name][range_key].add(doc.id)
            else:
                # Text parameter
                param_tokens = self._tokenize(str(param_value))
                for token in param_tokens:
                    self.parameter_index[param_name][token].add(doc.id)
    
    def _create_numeric_ranges(self, value: float) -> List[str]:
        """Create range buckets for numeric values"""
        ranges = []
        
        # Order of magnitude ranges
        if value > 0:
            magnitude = math.floor(math.log10(value))
            ranges.append(f"magnitude_{magnitude}")
            
            # Decade ranges (1-10, 10-100, etc.)
            decade_start = 10 ** magnitude
            ranges.append(f"decade_{decade_start}")
            
            # Specific value ranges
            if value < 1000:
                ranges.append(f"range_0_1000")
            elif value < 10000:
                ranges.append(f"range_1000_10000")
            elif value < 100000:
                ranges.append(f"range_10000_100000")
            else:
                ranges.append(f"range_100000_plus")
        
        return ranges
    
    def search(self, query: str, filters: Dict[str, Any] = None, max_results: int = 50) -> List[SearchResult]:
        """Simple search implementation"""
        if not query and not filters:
            return []
        
        result_scores: Dict[str, float] = defaultdict(float)
        
        if query:
            query_tokens = self._tokenize(query)
            
            for token in query_tokens:
                # Exact matches
                if token in self.word_index:
                    for doc_id in self.word_index[token]:
                        result_scores[doc_id] += 1.0
                
                # Fuzzy matches (simple prefix matching)
                for indexed_token in self.word_index:
                    if indexed_token.startswith(token) and indexed_token != token:
                        for doc_id in self.word_index[indexed_token]:
                            result_scores[doc_id] += 0.5
        
        # Apply filters
        filtered_docs = set(self.documents.keys())
        
        if filters:
            for filter_name, filter_value in filters.items():
                if filter_name == 'category':
                    if filter_value.lower() in self.category_index:
                        filtered_docs &= self.category_index[filter_value.lower()]
                    else:
                        filtered_docs = set()  # No matches
                elif filter_name == 'library':
                    library_docs = {doc_id for doc_id, doc in self.documents.items() 
                                  if doc.library_name == filter_value}
                    filtered_docs &= library_docs
                elif filter_name in self.parameter_index:
                    # Parameter filter
                    param_docs = set()
                    if isinstance(filter_value, (int, float)):
                        ranges = self._create_numeric_ranges(filter_value)
                        for range_key in ranges:
                            if range_key in self.parameter_index[filter_name]:
                                param_docs |= self.parameter_index[filter_name][range_key]
                    else:
                        filter_tokens = self._tokenize(str(filter_value))
                        for token in filter_tokens:
                            if token in self.parameter_index[filter_name]:
                                param_docs |= self.parameter_index[filter_name][token]
                    filtered_docs &= param_docs
        
        # Combine query results with filters
        if query:
            final_results = {doc_id: score for doc_id, score in result_scores.items() if doc_id in filtered_docs}
        else:
            final_results = {doc_id: 1.0 for doc_id in filtered_docs}
        
        # Sort by score and limit results
        sorted_results = sorted(final_results.items(), key=lambda x: x[1], reverse=True)[:max_results]
        
        # Create SearchResult objects
        results = []
        for doc_id, score in sorted_results:
            doc = self.documents[doc_id]
            result = SearchResult(document=doc, score=score)
            results.append(result)
        
        return results
    
    def get_suggestions(self, partial_query: str, max_suggestions: int = 10) -> List[str]:
        """Get search suggestions for partial query"""
        if not partial_query:
            return []
        
        partial_lower = partial_query.lower()
        suggestions = []
        
        # Find matching tokens
        for token in self.word_index:
            if token.startswith(partial_lower):
                suggestions.append(token)
        
        # Sort by frequency (number of documents containing the token)
        suggestions.sort(key=lambda x: len(self.word_index[x]), reverse=True)
        
        return suggestions[:max_suggestions]


class WhooshSearchIndex:
    """Advanced search index using Whoosh"""
    
    def __init__(self, index_dir: Path):
        if not WHOOSH_AVAILABLE:
            raise ImportError("Whoosh is required for advanced search features")
        
        self.index_dir = index_dir
        self.index_dir.mkdir(parents=True, exist_ok=True)
        
        # Define schema
        self.schema = Schema(
            id=ID(stored=True, unique=True),
            type=ID(stored=True),
            library_name=ID(stored=True),
            name=TEXT(stored=True, analyzer=StandardAnalyzer()),
            display_name=TEXT(stored=True, analyzer=StandardAnalyzer()),
            description=TEXT(stored=True, analyzer=StemmingAnalyzer()),
            category=KEYWORD(stored=True, commas=True),
            subcategory=KEYWORD(stored=True),
            keywords=KEYWORD(stored=True, commas=True),
            manufacturer=TEXT(stored=True),
            part_number=ID(stored=True),
            datasheet=ID(stored=True),
            
            # Numeric parameters (example set)
            resistance=NUMERIC(stored=True),
            capacitance=NUMERIC(stored=True),
            voltage=NUMERIC(stored=True),
            current=NUMERIC(stored=True),
            power=NUMERIC(stored=True),
            frequency=NUMERIC(stored=True),
            
            # Metadata
            created_at=DATETIME(stored=True),
            updated_at=DATETIME(stored=True),
            
            # Full text content
            content=TEXT(analyzer=StemmingAnalyzer())
        )
        
        # Create or open index
        if not exists_in(str(self.index_dir)):
            self.index = create_index(self.schema, str(self.index_dir))
        else:
            self.index = open_dir(str(self.index_dir))
        
        # Set up searcher and parser
        self.searcher = self.index.searcher()
        self.parser = MultifieldParser(
            ["name", "display_name", "description", "keywords", "manufacturer", "content"],
            schema=self.schema
        )
    
    def add_document(self, doc: SearchDocument):
        """Add document to Whoosh index"""
        writer = self.index.writer()
        
        # Prepare document for indexing
        doc_dict = {
            'id': doc.id,
            'type': doc.type,
            'library_name': doc.library_name,
            'name': doc.name,
            'display_name': doc.display_name,
            'description': doc.description,
            'category': doc.category,
            'subcategory': doc.subcategory,
            'keywords': ', '.join(doc.keywords),
            'manufacturer': doc.manufacturer,
            'part_number': doc.part_number,
            'datasheet': doc.datasheet,
            'created_at': doc.created_at,
            'updated_at': doc.updated_at,
        }
        
        # Add parameters
        for param_name, param_value in doc.parameters.items():
            if param_name in self.schema and isinstance(param_value, (int, float)):
                doc_dict[param_name] = param_value
        
        # Create searchable content
        content_parts = [
            doc.name, doc.display_name, doc.description,
            doc.manufacturer, doc.part_number,
            ' '.join(doc.keywords)
        ]
        doc_dict['content'] = ' '.join(filter(None, content_parts))
        
        writer.add_document(**doc_dict)
        writer.commit()
    
    def search(self, query: str, filters: Dict[str, Any] = None, max_results: int = 50) -> List[SearchResult]:
        """Advanced search with Whoosh"""
        if not query and not filters:
            return []
        
        # Build query
        query_obj = None
        
        if query:
            # Parse main query
            query_obj = self.parser.parse(query)
        
        # Add filters
        filter_queries = []
        if filters:
            for filter_name, filter_value in filters.items():
                if filter_name == 'category':
                    filter_queries.append(Term('category', filter_value))
                elif filter_name == 'library':
                    filter_queries.append(Term('library_name', filter_value))
                elif filter_name == 'type':
                    filter_queries.append(Term('type', filter_value))
                elif filter_name in ['resistance', 'capacitance', 'voltage', 'current', 'power']:
                    # Numeric range filter
                    if isinstance(filter_value, dict):
                        min_val = filter_value.get('min')
                        max_val = filter_value.get('max')
                        if min_val is not None or max_val is not None:
                            filter_queries.append(Range(filter_name, min_val, max_val))
                    elif isinstance(filter_value, (int, float)):
                        # Exact value or tolerance range
                        tolerance = 0.1  # 10% tolerance
                        min_val = filter_value * (1 - tolerance)
                        max_val = filter_value * (1 + tolerance)
                        filter_queries.append(Range(filter_name, min_val, max_val))
        
        # Combine query and filters
        if query_obj and filter_queries:
            final_query = And([query_obj] + filter_queries)
        elif query_obj:
            final_query = query_obj
        elif filter_queries:
            final_query = And(filter_queries) if len(filter_queries) > 1 else filter_queries[0]
        else:
            return []
        
        # Execute search
        results = self.searcher.search(final_query, limit=max_results)
        
        # Convert to SearchResult objects
        search_results = []
        for hit in results:
            # Reconstruct document
            doc = SearchDocument(
                id=hit['id'],
                type=hit['type'],
                library_name=hit['library_name'],
                name=hit['name'],
                display_name=hit['display_name'],
                description=hit['description'],
                category=hit['category'],
                subcategory=hit.get('subcategory', ''),
                keywords=hit['keywords'].split(', ') if hit['keywords'] else [],
                manufacturer=hit.get('manufacturer', ''),
                part_number=hit.get('part_number', ''),
                datasheet=hit.get('datasheet', ''),
                created_at=hit.get('created_at'),
                updated_at=hit.get('updated_at')
            )
            
            # Extract highlights
            highlights = {}
            if hasattr(hit, 'highlights'):
                for field in ['name', 'description', 'content']:
                    highlight = hit.highlights(field)
                    if highlight:
                        highlights[field] = highlight
            
            result = SearchResult(
                document=doc,
                score=hit.score,
                highlights=highlights
            )
            search_results.append(result)
        
        return search_results
    
    def get_suggestions(self, partial_query: str, max_suggestions: int = 10) -> List[str]:
        """Get search suggestions using Whoosh"""
        if not partial_query:
            return []
        
        # Use fuzzy matching for suggestions
        fuzzy_query = FuzzyTerm('content', partial_query, maxdist=2)
        results = self.searcher.search(fuzzy_query, limit=max_suggestions)
        
        suggestions = []
        for hit in results:
            # Extract relevant terms from the hit
            name = hit.get('name', '')
            if name and name not in suggestions:
                suggestions.append(name)
        
        return suggestions


class CategoryClassifier:
    """Automatic component categorization"""
    
    def __init__(self):
        # Category patterns and keywords
        self.category_patterns = {
            'resistor': {
                'keywords': ['resistor', 'resistance', 'ohm', 'ohms'],
                'patterns': [r'\bR\d+\b', r'\d+[kKmM]?[oΩ]', r'\d+[kKmM]?ohm'],
                'reference_prefixes': ['R', 'RV', 'RT', 'RN']
            },
            'capacitor': {
                'keywords': ['capacitor', 'capacitance', 'farad', 'cap'],
                'patterns': [r'\bC\d+\b', r'\d+[pnuμm]?F', r'\d+[pnuμm]?farad'],
                'reference_prefixes': ['C', 'CP', 'CV']
            },
            'inductor': {
                'keywords': ['inductor', 'inductance', 'henry', 'coil'],
                'patterns': [r'\bL\d+\b', r'\d+[munμ]?H', r'\d+[munμ]?henry'],
                'reference_prefixes': ['L', 'LF', 'LC']
            },
            'diode': {
                'keywords': ['diode', 'led', 'zener', 'schottky'],
                'patterns': [r'\bD\d+\b', r'\bLED\d+\b'],
                'reference_prefixes': ['D', 'LED', 'Z']
            },
            'transistor': {
                'keywords': ['transistor', 'mosfet', 'bjt', 'fet'],
                'patterns': [r'\bQ\d+\b', r'\bT\d+\b'],
                'reference_prefixes': ['Q', 'T']
            },
            'ic': {
                'keywords': ['integrated', 'circuit', 'microcontroller', 'processor', 'amplifier'],
                'patterns': [r'\bU\d+\b', r'\bIC\d+\b'],
                'reference_prefixes': ['U', 'IC']
            },
            'connector': {
                'keywords': ['connector', 'header', 'socket', 'plug'],
                'patterns': [r'\bJ\d+\b', r'\bP\d+\b', r'\bCON\d+\b'],
                'reference_prefixes': ['J', 'P', 'CON']
            },
            'switch': {
                'keywords': ['switch', 'button', 'tactile'],
                'patterns': [r'\bS\d+\b', r'\bSW\d+\b'],
                'reference_prefixes': ['S', 'SW']
            },
            'crystal': {
                'keywords': ['crystal', 'oscillator', 'resonator'],
                'patterns': [r'\bY\d+\b', r'\bX\d+\b', r'\bXTAL\d+\b'],
                'reference_prefixes': ['Y', 'X', 'XTAL']
            },
            'fuse': {
                'keywords': ['fuse', 'protection'],
                'patterns': [r'\bF\d+\b', r'\bFU\d+\b'],
                'reference_prefixes': ['F', 'FU']
            }
        }
    
    def classify(self, doc: SearchDocument) -> Tuple[str, str, float]:
        """Classify component and return category, subcategory, confidence"""
        scores = defaultdict(float)
        
        # Combine all text for analysis
        text_fields = [
            doc.name, doc.display_name, doc.description,
            ' '.join(doc.keywords), doc.part_number
        ]
        combined_text = ' '.join(filter(None, text_fields)).lower()
        
        # Score each category
        for category, rules in self.category_patterns.items():
            score = 0.0
            
            # Keyword matching
            for keyword in rules['keywords']:
                if keyword in combined_text:
                    score += 1.0
            
            # Pattern matching
            for pattern in rules['patterns']:
                matches = re.findall(pattern, combined_text, re.IGNORECASE)
                score += len(matches) * 0.5
            
            # Reference prefix matching (if available)
            # This would need integration with symbol reference data
            
            scores[category] = score
        
        # Find best match
        if scores:
            best_category = max(scores, key=scores.get)
            confidence = min(scores[best_category] / 3.0, 1.0)  # Normalize confidence
            
            # Determine subcategory (simplified)
            subcategory = self._determine_subcategory(best_category, combined_text)
            
            return best_category, subcategory, confidence
        
        return 'unknown', '', 0.0
    
    def _determine_subcategory(self, category: str, text: str) -> str:
        """Determine subcategory based on category and text analysis"""
        subcategory_rules = {
            'resistor': {
                'precision': ['precision', 'low noise', '0.1%', '0.05%'],
                'power': ['power', 'high power', 'watt'],
                'variable': ['variable', 'potentiometer', 'trim']
            },
            'capacitor': {
                'ceramic': ['ceramic', 'mlcc', 'x7r', 'c0g'],
                'electrolytic': ['electrolytic', 'aluminum', 'tantalum'],
                'film': ['film', 'polyester', 'polypropylene']
            },
            'ic': {
                'microcontroller': ['microcontroller', 'mcu', 'arduino', 'pic'],
                'amplifier': ['amplifier', 'op-amp', 'opamp'],
                'memory': ['memory', 'ram', 'flash', 'eeprom'],
                'logic': ['logic', 'gate', 'buffer', 'driver']
            }
        }
        
        if category in subcategory_rules:
            for subcategory, keywords in subcategory_rules[category].items():
                if any(keyword in text for keyword in keywords):
                    return subcategory
        
        return ''


class SearchIndexer:
    """Main search indexing service"""
    
    def __init__(self, index_dir: str = None, use_whoosh: bool = None):
        self.index_dir = Path(index_dir) if index_dir else Path.home() / '.kicad_search'
        self.index_dir.mkdir(parents=True, exist_ok=True)
        
        # Determine which search backend to use
        if use_whoosh is None:
            use_whoosh = WHOOSH_AVAILABLE
        
        if use_whoosh and WHOOSH_AVAILABLE:
            self.search_index = WhooshSearchIndex(self.index_dir / 'whoosh')
            self.backend = 'whoosh'
        else:
            self.search_index = SimpleSearchIndex()
            self.backend = 'simple'
        
        self.classifier = CategoryClassifier()
        
        # Indexing statistics
        self.stats = {
            'documents_indexed': 0,
            'last_update': None,
            'indexing_errors': 0,
            'categories_classified': 0
        }
        
        logger.info(f"Search indexer initialized with {self.backend} backend")
    
    async def index_symbol(self, symbol_data: Dict[str, Any], library_name: str) -> bool:
        """Index a symbol"""
        try:
            # Create search document
            doc = SearchDocument(
                id=f"symbol:{library_name}:{symbol_data['name']}",
                type='symbol',
                library_name=library_name,
                name=symbol_data['name'],
                display_name=symbol_data.get('display_name', ''),
                description=symbol_data.get('description', ''),
                category=symbol_data.get('category', ''),
                subcategory=symbol_data.get('subcategory', ''),
                keywords=symbol_data.get('keywords', []),
                manufacturer=symbol_data.get('manufacturer', ''),
                part_number=symbol_data.get('manufacturer_part_number', ''),
                datasheet=symbol_data.get('datasheet', ''),
                parameters=symbol_data.get('parameters', {})
            )
            
            # Auto-classify if no category
            if not doc.category:
                category, subcategory, confidence = self.classifier.classify(doc)
                if confidence > 0.5:
                    doc.category = category
                    doc.subcategory = subcategory
                    self.stats['categories_classified'] += 1
            
            # Add to index
            self.search_index.add_document(doc)
            self.stats['documents_indexed'] += 1
            self.stats['last_update'] = datetime.now()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to index symbol {symbol_data.get('name', 'unknown')}: {e}")
            self.stats['indexing_errors'] += 1
            return False
    
    async def index_footprint(self, footprint_data: Dict[str, Any], library_name: str) -> bool:
        """Index a footprint"""
        try:
            # Create search document
            doc = SearchDocument(
                id=f"footprint:{library_name}:{footprint_data['name']}",
                type='footprint',
                library_name=library_name,
                name=footprint_data['name'],
                display_name=footprint_data.get('display_name', ''),
                description=footprint_data.get('description', ''),
                category=footprint_data.get('category', ''),
                subcategory=footprint_data.get('subcategory', ''),
                keywords=footprint_data.get('keywords', []),
                manufacturer=footprint_data.get('manufacturer', ''),
                parameters={
                    'package_type': footprint_data.get('package_type', ''),
                    'mounting_type': footprint_data.get('mounting_type', ''),
                    'pad_count': footprint_data.get('pad_count', 0),
                    'length': footprint_data.get('length', 0),
                    'width': footprint_data.get('width', 0),
                    'height': footprint_data.get('height', 0)
                }
            )
            
            # Add to index
            self.search_index.add_document(doc)
            self.stats['documents_indexed'] += 1
            self.stats['last_update'] = datetime.now()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to index footprint {footprint_data.get('name', 'unknown')}: {e}")
            self.stats['indexing_errors'] += 1
            return False
    
    async def index_component(self, component_data: Dict[str, Any], library_name: str) -> bool:
        """Index a complete component"""
        try:
            # Extract parameters from component data
            parameters = {}
            if 'parameters' in component_data:
                parameters = component_data['parameters']
            
            # Create search document
            doc = SearchDocument(
                id=f"component:{library_name}:{component_data['name']}",
                type='component',
                library_name=library_name,
                name=component_data['name'],
                display_name=component_data.get('display_name', ''),
                description=component_data.get('description', ''),
                category=component_data.get('category', ''),
                subcategory=component_data.get('subcategory', ''),
                keywords=component_data.get('keywords', []),
                manufacturer=component_data.get('manufacturer', ''),
                part_number=component_data.get('manufacturer_part_number', ''),
                datasheet=component_data.get('datasheet', ''),
                parameters=parameters
            )
            
            # Auto-classify if no category
            if not doc.category:
                category, subcategory, confidence = self.classifier.classify(doc)
                if confidence > 0.5:
                    doc.category = category
                    doc.subcategory = subcategory
                    self.stats['categories_classified'] += 1
            
            # Add to index
            self.search_index.add_document(doc)
            self.stats['documents_indexed'] += 1
            self.stats['last_update'] = datetime.now()
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to index component {component_data.get('name', 'unknown')}: {e}")
            self.stats['indexing_errors'] += 1
            return False
    
    async def search(self, query: str, filters: Dict[str, Any] = None, max_results: int = 50) -> List[SearchResult]:
        """Search the index"""
        try:
            return self.search_index.search(query, filters, max_results)
        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []
    
    async def get_suggestions(self, partial_query: str, max_suggestions: int = 10) -> List[str]:
        """Get search suggestions"""
        try:
            return self.search_index.get_suggestions(partial_query, max_suggestions)
        except Exception as e:
            logger.error(f"Failed to get suggestions: {e}")
            return []
    
    async def bulk_index_library(self, library_data: Dict[str, Any]) -> Tuple[int, int, int]:
        """Bulk index an entire library"""
        library_name = library_data.get('name', 'unknown')
        symbols_indexed = 0
        footprints_indexed = 0
        errors = 0
        
        # Index symbols
        for symbol in library_data.get('symbols', []):
            success = await self.index_symbol(symbol, library_name)
            if success:
                symbols_indexed += 1
            else:
                errors += 1
        
        # Index footprints
        for footprint in library_data.get('footprints', []):
            success = await self.index_footprint(footprint, library_name)
            if success:
                footprints_indexed += 1
            else:
                errors += 1
        
        # Index components if available
        components_indexed = 0
        for component in library_data.get('components', []):
            success = await self.index_component(component, library_name)
            if success:
                components_indexed += 1
            else:
                errors += 1
        
        logger.info(f"Indexed library {library_name}: {symbols_indexed} symbols, {footprints_indexed} footprints, {components_indexed} components, {errors} errors")
        
        return symbols_indexed, footprints_indexed, components_indexed
    
    def get_index_stats(self) -> IndexStats:
        """Get indexing statistics"""
        # This is a simplified implementation
        # Would need to integrate with actual index to get real statistics
        
        return IndexStats(
            total_documents=self.stats['documents_indexed'],
            documents_by_type={'symbol': 0, 'footprint': 0, 'component': 0},
            documents_by_library={},
            documents_by_category={},
            last_update=self.stats['last_update'] or datetime.now(),
            index_size_mb=0.0,
            average_doc_size=0.0
        )
    
    async def optimize_index(self) -> bool:
        """Optimize search index for better performance"""
        try:
            if self.backend == 'whoosh':
                # Whoosh index optimization
                writer = self.search_index.index.writer()
                writer.commit(optimize=True)
            
            logger.info("Search index optimization completed")
            return True
            
        except Exception as e:
            logger.error(f"Index optimization failed: {e}")
            return False
    
    async def rebuild_index(self) -> bool:
        """Rebuild the entire search index"""
        try:
            # This would need to integrate with library manager
            # to reload all library data and reindex everything
            logger.info("Index rebuild would require library manager integration")
            return True
            
        except Exception as e:
            logger.error(f"Index rebuild failed: {e}")
            return False