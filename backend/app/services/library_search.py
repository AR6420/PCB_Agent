import re
import logging
from typing import Dict, List, Optional, Set, Tuple, Union
from dataclasses import dataclass
from difflib import SequenceMatcher
import sqlite3
import json
from pathlib import Path
from collections import defaultdict
import heapq
from enum import Enum

from app.models.kicad_library import (
    Symbol, Footprint, ComponentCategory, LibrarySearchResult
)
from app.services.kicad_library_manager import KiCadLibraryManager

logger = logging.getLogger(__name__)


class SearchType(Enum):
    SYMBOLS = "symbols"
    FOOTPRINTS = "footprints"
    BOTH = "both"


class SortBy(Enum):
    RELEVANCE = "relevance"
    NAME = "name"
    CATEGORY = "category"
    POPULARITY = "popularity"
    RECENT = "recent"


@dataclass
class SearchQuery:
    """Search query parameters"""
    query: str
    search_type: SearchType = SearchType.BOTH
    categories: List[ComponentCategory] = None
    max_results: int = 50
    sort_by: SortBy = SortBy.RELEVANCE
    fuzzy_match: bool = True
    exact_match: bool = False
    include_alternatives: bool = True
    
    def __post_init__(self):
        if self.categories is None:
            self.categories = []


@dataclass
class SearchResult:
    """Individual search result"""
    item: Union[Symbol, Footprint]
    score: float
    match_type: str
    match_reasons: List[str]
    highlight: str = ""
    
    def __post_init__(self):
        if not self.match_reasons:
            self.match_reasons = []


class LibrarySearchEngine:
    """Advanced search engine for KiCad libraries"""
    
    def __init__(self, library_manager: KiCadLibraryManager):
        self.library_manager = library_manager
        self.db_path = library_manager.db_path
        
        # Search index cache
        self.search_cache = {}
        self.popularity_cache = {}
        
        # Common search terms and their weights
        self.search_weights = {
            'name': 1.0,
            'value': 0.8,
            'description': 0.6,
            'keywords': 0.7,
            'reference': 0.5,
            'category': 0.4,
            'library': 0.3
        }
        
        # Common abbreviations and expansions
        self.term_expansions = {
            'r': ['resistor', 'resistance'],
            'c': ['capacitor', 'capacitance'],
            'l': ['inductor', 'inductance'],
            'd': ['diode'],
            'led': ['light_emitting_diode', 'diode'],
            'q': ['transistor', 'bjt', 'mosfet'],
            'u': ['ic', 'integrated_circuit'],
            'j': ['connector', 'jack'],
            'sw': ['switch', 'button'],
            'osc': ['oscillator', 'crystal'],
            'reg': ['regulator', 'voltage_regulator'],
            'amp': ['amplifier', 'operational_amplifier'],
            'mcu': ['microcontroller', 'microprocessor'],
            'smd': ['surface_mount', 'chip'],
            'th': ['through_hole', 'dip'],
            'sot': ['small_outline_transistor'],
            'qfp': ['quad_flat_package'],
            'bga': ['ball_grid_array'],
            'soic': ['small_outline_integrated_circuit'],
        }
        
        # Initialize search indexes
        self._build_search_indexes()
    
    def search(self, query: SearchQuery) -> LibrarySearchResult:
        """Perform advanced search across libraries"""
        
        try:
            # Normalize and expand query
            normalized_query = self._normalize_query(query.query)
            expanded_terms = self._expand_query_terms(normalized_query)
            
            # Search symbols and footprints
            symbol_results = []
            footprint_results = []
            
            if query.search_type in [SearchType.SYMBOLS, SearchType.BOTH]:
                symbol_results = self._search_symbols(query, expanded_terms)
            
            if query.search_type in [SearchType.FOOTPRINTS, SearchType.BOTH]:
                footprint_results = self._search_footprints(query, expanded_terms)
            
            # Sort and limit results
            all_results = symbol_results + footprint_results
            sorted_results = self._sort_results(all_results, query.sort_by)
            limited_results = sorted_results[:query.max_results]
            
            # Generate suggestions
            suggestions = self._generate_suggestions(query.query, limited_results)
            
            # Extract symbols and footprints from results
            symbols = [r.item for r in limited_results if isinstance(r.item, Symbol)]
            footprints = [r.item for r in limited_results if isinstance(r.item, Footprint)]
            
            return LibrarySearchResult(
                symbols=symbols,
                footprints=footprints,
                total_count=len(all_results),
                query=query.query,
                filters={'categories': [c.value for c in query.categories]},
                suggestions=suggestions
            )
            
        except Exception as e:
            logger.error(f"Error during library search: {e}")
            return LibrarySearchResult(
                symbols=[],
                footprints=[],
                total_count=0,
                query=query.query,
                suggestions=[]
            )
    
    def _normalize_query(self, query: str) -> str:
        """Normalize search query"""
        # Convert to lowercase
        query = query.lower().strip()
        
        # Remove special characters but keep spaces and common separators
        query = re.sub(r'[^\w\s\-_.]', ' ', query)
        
        # Replace multiple spaces with single space
        query = re.sub(r'\s+', ' ', query)
        
        return query
    
    def _expand_query_terms(self, query: str) -> List[str]:
        """Expand query terms with synonyms and abbreviations"""
        terms = query.split()
        expanded = set(terms)  # Include original terms
        
        for term in terms:
            if term in self.term_expansions:
                expanded.update(self.term_expansions[term])
        
        return list(expanded)
    
    def _search_symbols(self, query: SearchQuery, expanded_terms: List[str]) -> List[SearchResult]:
        """Search symbols with advanced scoring"""
        
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Build SQL query
            sql_conditions = []
            params = []
            
            # Text search conditions
            if expanded_terms:
                term_conditions = []
                for term in expanded_terms:
                    term_conditions.append("""
                        (name LIKE ? OR description LIKE ? OR keywords LIKE ? OR 
                         reference LIKE ? OR value LIKE ?)
                    """)
                    params.extend([f'%{term}%'] * 5)
                
                sql_conditions.append(f"({' OR '.join(term_conditions)})")
            
            # Category filter
            if query.categories:
                category_conditions = []
                for category in query.categories:
                    category_conditions.append("category = ?")
                    params.append(category.value)
                sql_conditions.append(f"({' OR '.join(category_conditions)})")
            
            # Build final query
            sql = "SELECT * FROM symbols"
            if sql_conditions:
                sql += " WHERE " + " AND ".join(sql_conditions)
            sql += " ORDER BY name LIMIT 1000"  # Get more results for scoring
            
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            
            results = []
            for row in rows:
                try:
                    # Parse symbol data
                    symbol_data = json.loads(row[10])  # data column
                    symbol = Symbol.model_validate(symbol_data)
                    
                    # Calculate relevance score
                    score = self._calculate_symbol_score(symbol, query.query, expanded_terms)
                    
                    # Determine match type and reasons
                    match_type, match_reasons = self._analyze_symbol_match(
                        symbol, query.query, expanded_terms
                    )
                    
                    results.append(SearchResult(
                        item=symbol,
                        score=score,
                        match_type=match_type,
                        match_reasons=match_reasons,
                        highlight=self._generate_highlight(symbol.name, query.query)
                    ))
                    
                except Exception as e:
                    logger.error(f"Error processing symbol row: {e}")
                    continue
            
            conn.close()
            return results
            
        except Exception as e:
            logger.error(f"Error searching symbols: {e}")
            return []
    
    def _search_footprints(self, query: SearchQuery, expanded_terms: List[str]) -> List[SearchResult]:
        """Search footprints with advanced scoring"""
        
        try:
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            # Build SQL query
            sql_conditions = []
            params = []
            
            # Text search conditions
            if expanded_terms:
                term_conditions = []
                for term in expanded_terms:
                    term_conditions.append("""
                        (name LIKE ? OR description LIKE ? OR keywords LIKE ? OR tags LIKE ?)
                    """)
                    params.extend([f'%{term}%'] * 4)
                
                sql_conditions.append(f"({' OR '.join(term_conditions)})")
            
            # Category filter
            if query.categories:
                category_conditions = []
                for category in query.categories:
                    category_conditions.append("category = ?")
                    params.append(category.value)
                sql_conditions.append(f"({' OR '.join(category_conditions)})")
            
            # Build final query
            sql = "SELECT * FROM footprints"
            if sql_conditions:
                sql += " WHERE " + " AND ".join(sql_conditions)
            sql += " ORDER BY name LIMIT 1000"  # Get more results for scoring
            
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            
            results = []
            for row in rows:
                try:
                    # Parse footprint data
                    footprint_data = json.loads(row[7])  # data column
                    footprint = Footprint.model_validate(footprint_data)
                    
                    # Calculate relevance score
                    score = self._calculate_footprint_score(footprint, query.query, expanded_terms)
                    
                    # Determine match type and reasons
                    match_type, match_reasons = self._analyze_footprint_match(
                        footprint, query.query, expanded_terms
                    )
                    
                    results.append(SearchResult(
                        item=footprint,
                        score=score,
                        match_type=match_type,
                        match_reasons=match_reasons,
                        highlight=self._generate_highlight(footprint.name, query.query)
                    ))
                    
                except Exception as e:
                    logger.error(f"Error processing footprint row: {e}")
                    continue
            
            conn.close()
            return results
            
        except Exception as e:
            logger.error(f"Error searching footprints: {e}")
            return []
    
    def _calculate_symbol_score(self, symbol: Symbol, query: str, expanded_terms: List[str]) -> float:
        """Calculate relevance score for a symbol"""
        
        score = 0.0
        
        # Name matching
        name_score = self._calculate_text_score(symbol.name, query, expanded_terms)
        score += name_score * self.search_weights['name']
        
        # Value matching
        if symbol.value:
            value_score = self._calculate_text_score(symbol.value, query, expanded_terms)
            score += value_score * self.search_weights['value']
        
        # Description matching
        if symbol.description:
            desc_score = self._calculate_text_score(symbol.description, query, expanded_terms)
            score += desc_score * self.search_weights['description']
        
        # Keywords matching
        if symbol.keywords:
            keyword_text = ' '.join(symbol.keywords)
            keyword_score = self._calculate_text_score(keyword_text, query, expanded_terms)
            score += keyword_score * self.search_weights['keywords']
        
        # Reference matching
        if symbol.reference:
            ref_score = self._calculate_text_score(symbol.reference, query, expanded_terms)
            score += ref_score * self.search_weights['reference']
        
        # Category matching
        category_score = self._calculate_text_score(symbol.category.value, query, expanded_terms)
        score += category_score * self.search_weights['category']
        
        # Library matching
        lib_score = self._calculate_text_score(symbol.library_name, query, expanded_terms)
        score += lib_score * self.search_weights['library']
        
        # Popularity bonus (more pins = more popular for ICs)
        if symbol.category == ComponentCategory.IC:
            popularity_bonus = min(0.2, len(symbol.pins) / 100)
            score += popularity_bonus
        
        return min(1.0, score)
    
    def _calculate_footprint_score(self, footprint: Footprint, query: str, expanded_terms: List[str]) -> float:
        """Calculate relevance score for a footprint"""
        
        score = 0.0
        
        # Name matching
        name_score = self._calculate_text_score(footprint.name, query, expanded_terms)
        score += name_score * self.search_weights['name']
        
        # Description matching
        if footprint.description:
            desc_score = self._calculate_text_score(footprint.description, query, expanded_terms)
            score += desc_score * self.search_weights['description']
        
        # Keywords matching
        if footprint.keywords:
            keyword_text = ' '.join(footprint.keywords)
            keyword_score = self._calculate_text_score(keyword_text, query, expanded_terms)
            score += keyword_score * self.search_weights['keywords']
        
        # Tags matching
        if footprint.tags:
            tag_text = ' '.join(footprint.tags)
            tag_score = self._calculate_text_score(tag_text, query, expanded_terms)
            score += tag_score * self.search_weights['keywords']
        
        # Category matching
        category_score = self._calculate_text_score(footprint.category.value, query, expanded_terms)
        score += category_score * self.search_weights['category']
        
        # Library matching
        lib_score = self._calculate_text_score(footprint.library_name, query, expanded_terms)
        score += lib_score * self.search_weights['library']
        
        # Popularity bonus (more pads = more complex/popular)
        if len(footprint.pads) > 0:
            popularity_bonus = min(0.2, len(footprint.pads) / 200)
            score += popularity_bonus
        
        return min(1.0, score)
    
    def _calculate_text_score(self, text: str, query: str, expanded_terms: List[str]) -> float:
        """Calculate text matching score"""
        
        if not text:
            return 0.0
        
        text_lower = text.lower()
        query_lower = query.lower()
        
        # Exact match
        if query_lower in text_lower:
            return 1.0
        
        # Word-level matching
        text_words = set(re.findall(r'\w+', text_lower))
        query_words = set(re.findall(r'\w+', query_lower))
        
        if text_words and query_words:
            word_overlap = len(text_words & query_words)
            word_score = word_overlap / len(query_words)
            
            if word_score > 0:
                return word_score
        
        # Fuzzy matching with expanded terms
        best_score = 0.0
        for term in expanded_terms:
            if term in text_lower:
                best_score = max(best_score, 0.8)
            else:
                # Sequence matching
                seq_score = SequenceMatcher(None, term, text_lower).ratio()
                best_score = max(best_score, seq_score * 0.6)
        
        return best_score
    
    def _analyze_symbol_match(self, symbol: Symbol, query: str, expanded_terms: List[str]) -> Tuple[str, List[str]]:
        """Analyze why a symbol matched and provide reasons"""
        
        match_reasons = []
        match_type = "fuzzy"
        
        query_lower = query.lower()
        
        # Check exact name match
        if query_lower == symbol.name.lower():
            match_type = "exact"
            match_reasons.append("Exact name match")
        elif query_lower in symbol.name.lower():
            match_type = "partial"
            match_reasons.append("Partial name match")
        
        # Check value match
        if symbol.value and query_lower in symbol.value.lower():
            match_reasons.append("Value matches")
        
        # Check description match
        if symbol.description and query_lower in symbol.description.lower():
            match_reasons.append("Description matches")
        
        # Check keywords match
        for keyword in symbol.keywords:
            if query_lower in keyword.lower():
                match_reasons.append(f"Keyword '{keyword}' matches")
                break
        
        # Check reference match
        if symbol.reference and query_lower in symbol.reference.lower():
            match_reasons.append("Reference designator matches")
        
        # Check category match
        if query_lower in symbol.category.value.lower():
            match_reasons.append("Category matches")
        
        # Check expanded terms
        for term in expanded_terms:
            if term != query_lower and term in symbol.name.lower():
                match_reasons.append(f"Synonym '{term}' matches")
                break
        
        return match_type, match_reasons
    
    def _analyze_footprint_match(self, footprint: Footprint, query: str, expanded_terms: List[str]) -> Tuple[str, List[str]]:
        """Analyze why a footprint matched and provide reasons"""
        
        match_reasons = []
        match_type = "fuzzy"
        
        query_lower = query.lower()
        
        # Check exact name match
        if query_lower == footprint.name.lower():
            match_type = "exact"
            match_reasons.append("Exact name match")
        elif query_lower in footprint.name.lower():
            match_type = "partial"
            match_reasons.append("Partial name match")
        
        # Check description match
        if footprint.description and query_lower in footprint.description.lower():
            match_reasons.append("Description matches")
        
        # Check keywords match
        for keyword in footprint.keywords:
            if query_lower in keyword.lower():
                match_reasons.append(f"Keyword '{keyword}' matches")
                break
        
        # Check tags match
        for tag in footprint.tags:
            if query_lower in tag.lower():
                match_reasons.append(f"Tag '{tag}' matches")
                break
        
        # Check category match
        if query_lower in footprint.category.value.lower():
            match_reasons.append("Category matches")
        
        # Check package information
        if any(term in footprint.name.lower() for term in ['sot', 'qfp', 'bga', 'soic', 'dip']):
            match_reasons.append("Package type identified")
        
        return match_type, match_reasons
    
    def _generate_highlight(self, text: str, query: str) -> str:
        """Generate highlighted text for search results"""
        
        if not query:
            return text
        
        # Simple highlighting - wrap matched terms in <mark> tags
        highlighted = text
        query_terms = query.lower().split()
        
        for term in query_terms:
            if len(term) > 2:  # Only highlight significant terms
                pattern = re.compile(re.escape(term), re.IGNORECASE)
                highlighted = pattern.sub(f'<mark>{term}</mark>', highlighted)
        
        return highlighted
    
    def _sort_results(self, results: List[SearchResult], sort_by: SortBy) -> List[SearchResult]:
        """Sort search results by specified criteria"""
        
        if sort_by == SortBy.RELEVANCE:
            return sorted(results, key=lambda x: x.score, reverse=True)
        elif sort_by == SortBy.NAME:
            return sorted(results, key=lambda x: x.item.name.lower())
        elif sort_by == SortBy.CATEGORY:
            return sorted(results, key=lambda x: (x.item.category.value, x.item.name.lower()))
        elif sort_by == SortBy.POPULARITY:
            # Sort by complexity (pins/pads count) as popularity proxy
            def popularity_key(result):
                if isinstance(result.item, Symbol):
                    return len(result.item.pins)
                else:
                    return len(result.item.pads)
            return sorted(results, key=popularity_key, reverse=True)
        else:
            return results
    
    def _generate_suggestions(self, query: str, results: List[SearchResult]) -> List[str]:
        """Generate search suggestions based on query and results"""
        
        suggestions = []
        
        # If no results, suggest similar terms
        if not results:
            # Suggest expansions
            query_lower = query.lower()
            for term, expansions in self.term_expansions.items():
                if term in query_lower:
                    suggestions.extend(expansions[:2])
            
            # Suggest categories
            for category in ComponentCategory:
                if category.value.startswith(query_lower):
                    suggestions.append(category.value)
        
        # If some results, suggest refinements
        else:
            # Suggest common categories from results
            categories = defaultdict(int)
            for result in results[:10]:  # Top 10 results
                categories[result.item.category.value] += 1
            
            # Add most common categories as suggestions
            for category, count in sorted(categories.items(), key=lambda x: x[1], reverse=True)[:3]:
                suggestions.append(f"{query} {category}")
        
        return suggestions[:5]  # Limit to 5 suggestions
    
    def _build_search_indexes(self):
        """Build search indexes for faster lookup"""
        
        try:
            # This could be expanded to create full-text search indexes
            # For now, we rely on the existing database structure
            logger.info("Search indexes initialized")
        except Exception as e:
            logger.error(f"Error building search indexes: {e}")
    
    def autocomplete(self, partial_query: str, max_suggestions: int = 10) -> List[str]:
        """Provide autocomplete suggestions"""
        
        try:
            if len(partial_query) < 2:
                return []
            
            conn = sqlite3.connect(str(self.db_path))
            cursor = conn.cursor()
            
            suggestions = set()
            
            # Get symbol names that start with or contain the partial query
            cursor.execute("""
                SELECT name FROM symbols 
                WHERE name LIKE ? OR name LIKE ?
                ORDER BY name LIMIT ?
            """, (f'{partial_query}%', f'%{partial_query}%', max_suggestions * 2))
            
            for row in cursor.fetchall():
                suggestions.add(row[0])
            
            # Get footprint names
            cursor.execute("""
                SELECT name FROM footprints 
                WHERE name LIKE ? OR name LIKE ?
                ORDER BY name LIMIT ?
            """, (f'{partial_query}%', f'%{partial_query}%', max_suggestions * 2))
            
            for row in cursor.fetchall():
                suggestions.add(row[0])
            
            conn.close()
            
            # Sort suggestions by relevance
            sorted_suggestions = sorted(suggestions, 
                                     key=lambda x: (not x.lower().startswith(partial_query.lower()), x.lower()))
            
            return sorted_suggestions[:max_suggestions]
            
        except Exception as e:
            logger.error(f"Error generating autocomplete suggestions: {e}")
            return []
    
    def get_popular_searches(self, limit: int = 10) -> List[str]:
        """Get list of popular search terms"""
        
        # This would typically be based on actual usage data
        # For now, return common component types
        return [
            "resistor", "capacitor", "led", "transistor", "ic", 
            "connector", "switch", "diode", "inductor", "crystal"
        ][:limit]
    
    def search_by_category(self, category: ComponentCategory, 
                          search_type: SearchType = SearchType.BOTH,
                          limit: int = 50) -> LibrarySearchResult:
        """Search components by category"""
        
        query = SearchQuery(
            query="",
            search_type=search_type,
            categories=[category],
            max_results=limit,
            sort_by=SortBy.NAME
        )
        
        return self.search(query)