"""
Library API Routes

Provides REST endpoints for KiCad library operations including symbol search, 
footprint search, component matching, and BOM component mapping.
"""

from fastapi import APIRouter, HTTPException, Depends, Query, Body
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import logging

from app.models.kicad_library import ComponentCategory, LibrarySearchResult
from app.services.kicad_library_manager import KiCadLibraryManager
from app.services.library_search import LibrarySearchEngine, SearchQuery, SearchType, SortBy
from app.services.component_matcher import ComponentMatcher
from app.services.component_recommender import ComponentRecommender, RecommendationContext
from app.services.library_component_mapper import LibraryComponentMapper
from app.utils.symbol_validator import SymbolValidator

logger = logging.getLogger(__name__)

router = APIRouter()

# Global instances - would be dependency injected in a real application
library_manager = KiCadLibraryManager()
search_engine = LibrarySearchEngine(library_manager)
component_matcher = ComponentMatcher(library_manager)
component_recommender = ComponentRecommender(library_manager, search_engine)
component_mapper = LibraryComponentMapper(library_manager)
symbol_validator = SymbolValidator()


# Request/Response Models
class SymbolSearchRequest(BaseModel):
    query: str = Field(..., description="Search query")
    categories: List[str] = Field(default=[], description="Filter by categories")
    max_results: int = Field(default=50, ge=1, le=200, description="Maximum results")
    sort_by: str = Field(default="relevance", description="Sort by: relevance, name, category, popularity")
    fuzzy_match: bool = Field(default=True, description="Enable fuzzy matching")
    exact_match: bool = Field(default=False, description="Require exact match")


class FootprintSearchRequest(BaseModel):
    query: str = Field(..., description="Search query")
    categories: List[str] = Field(default=[], description="Filter by categories")
    max_results: int = Field(default=50, ge=1, le=200, description="Maximum results")
    sort_by: str = Field(default="relevance", description="Sort by: relevance, name, category, popularity")
    fuzzy_match: bool = Field(default=True, description="Enable fuzzy matching")
    exact_match: bool = Field(default=False, description="Require exact match")


class ComponentMatchRequest(BaseModel):
    component_name: str = Field(..., description="Component name")
    reference: Optional[str] = Field(None, description="Reference designator")
    value: Optional[str] = Field(None, description="Component value")
    description: Optional[str] = Field(None, description="Component description")
    package: Optional[str] = Field(None, description="Package/footprint")
    manufacturer: Optional[str] = Field(None, description="Manufacturer")
    part_number: Optional[str] = Field(None, description="Part number")


class BOMComponentMatchRequest(BaseModel):
    components: List[Dict[str, Any]] = Field(..., description="List of BOM components")


class RecommendationRequest(BaseModel):
    reference_designator: Optional[str] = Field(None, description="Reference designator")
    component_value: Optional[str] = Field(None, description="Component value")
    package_preference: Optional[str] = Field(None, description="Package preference")
    voltage_rating: Optional[str] = Field(None, description="Voltage rating")
    power_rating: Optional[str] = Field(None, description="Power rating")
    existing_components: List[str] = Field(default=[], description="Existing components")


# Library Status and Health
@router.get("/status")
async def get_library_status():
    """Get library status and statistics"""
    try:
        status = await library_manager.get_status()
        return {
            "status": "healthy",
            "libraries": status.get("libraries", {}),
            "symbol_count": status.get("total_symbols", 0),
            "footprint_count": status.get("total_footprints", 0),
            "last_updated": status.get("last_updated"),
            "library_count": status.get("library_count", 0)
        }
    except Exception as e:
        logger.error(f"Error getting library status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get library status")


@router.get("/health")
async def check_library_health():
    """Check library health"""
    try:
        # Check if libraries are available
        status = await library_manager.get_status()
        
        if not status.get("libraries"):
            return {
                "status": "unhealthy",
                "message": "No libraries loaded",
                "suggestions": ["Download KiCad libraries using the admin API"]
            }
        
        return {
            "status": "healthy",
            "message": "All libraries operational",
            "library_count": status.get("library_count", 0)
        }
    except Exception as e:
        logger.error(f"Error checking library health: {e}")
        return {
            "status": "unhealthy",
            "message": f"Library health check failed: {str(e)}"
        }


# Symbol Search
@router.get("/symbols")
async def search_symbols(
    q: str = Query(..., description="Search query"),
    categories: List[str] = Query(default=[], description="Filter by categories"),
    max_results: int = Query(default=50, ge=1, le=200, description="Maximum results"),
    sort_by: str = Query(default="relevance", description="Sort by: relevance, name, category, popularity"),
    fuzzy_match: bool = Query(default=True, description="Enable fuzzy matching"),
    exact_match: bool = Query(default=False, description="Require exact match")
):
    """Search for symbols in KiCad libraries"""
    try:
        # Convert category strings to enums
        category_enums = []
        for cat in categories:
            try:
                category_enums.append(ComponentCategory(cat))
            except ValueError:
                logger.warning(f"Invalid category: {cat}")
        
        # Convert sort_by string to enum
        sort_enum = SortBy.RELEVANCE
        try:
            sort_enum = SortBy(sort_by)
        except ValueError:
            logger.warning(f"Invalid sort_by: {sort_by}")
        
        # Create search query
        query = SearchQuery(
            query=q,
            search_type=SearchType.SYMBOLS,
            categories=category_enums,
            max_results=max_results,
            sort_by=sort_enum,
            fuzzy_match=fuzzy_match,
            exact_match=exact_match
        )
        
        # Execute search
        results = search_engine.search(query)
        
        return {
            "symbols": [symbol.model_dump() for symbol in results.symbols],
            "total_count": results.total_count,
            "query": results.query,
            "filters": results.filters,
            "suggestions": results.suggestions
        }
        
    except Exception as e:
        logger.error(f"Error searching symbols: {e}")
        raise HTTPException(status_code=500, detail="Symbol search failed")


@router.post("/symbols/search")
async def search_symbols_post(request: SymbolSearchRequest):
    """Search for symbols using POST request"""
    try:
        # Convert to search query
        category_enums = []
        for cat in request.categories:
            try:
                category_enums.append(ComponentCategory(cat))
            except ValueError:
                logger.warning(f"Invalid category: {cat}")
        
        sort_enum = SortBy.RELEVANCE
        try:
            sort_enum = SortBy(request.sort_by)
        except ValueError:
            logger.warning(f"Invalid sort_by: {request.sort_by}")
        
        query = SearchQuery(
            query=request.query,
            search_type=SearchType.SYMBOLS,
            categories=category_enums,
            max_results=request.max_results,
            sort_by=sort_enum,
            fuzzy_match=request.fuzzy_match,
            exact_match=request.exact_match
        )
        
        results = search_engine.search(query)
        
        return {
            "symbols": [symbol.model_dump() for symbol in results.symbols],
            "total_count": results.total_count,
            "query": results.query,
            "filters": results.filters,
            "suggestions": results.suggestions
        }
        
    except Exception as e:
        logger.error(f"Error searching symbols: {e}")
        raise HTTPException(status_code=500, detail="Symbol search failed")


# Footprint Search
@router.get("/footprints")
async def search_footprints(
    q: str = Query(..., description="Search query"),
    categories: List[str] = Query(default=[], description="Filter by categories"),
    max_results: int = Query(default=50, ge=1, le=200, description="Maximum results"),
    sort_by: str = Query(default="relevance", description="Sort by: relevance, name, category, popularity"),
    fuzzy_match: bool = Query(default=True, description="Enable fuzzy matching"),
    exact_match: bool = Query(default=False, description="Require exact match")
):
    """Search for footprints in KiCad libraries"""
    try:
        # Convert category strings to enums
        category_enums = []
        for cat in categories:
            try:
                category_enums.append(ComponentCategory(cat))
            except ValueError:
                logger.warning(f"Invalid category: {cat}")
        
        # Convert sort_by string to enum
        sort_enum = SortBy.RELEVANCE
        try:
            sort_enum = SortBy(sort_by)
        except ValueError:
            logger.warning(f"Invalid sort_by: {sort_by}")
        
        # Create search query
        query = SearchQuery(
            query=q,
            search_type=SearchType.FOOTPRINTS,
            categories=category_enums,
            max_results=max_results,
            sort_by=sort_enum,
            fuzzy_match=fuzzy_match,
            exact_match=exact_match
        )
        
        # Execute search
        results = search_engine.search(query)
        
        return {
            "footprints": [footprint.model_dump() for footprint in results.footprints],
            "total_count": results.total_count,
            "query": results.query,
            "filters": results.filters,
            "suggestions": results.suggestions
        }
        
    except Exception as e:
        logger.error(f"Error searching footprints: {e}")
        raise HTTPException(status_code=500, detail="Footprint search failed")


@router.post("/footprints/search")
async def search_footprints_post(request: FootprintSearchRequest):
    """Search for footprints using POST request"""
    try:
        # Convert to search query
        category_enums = []
        for cat in request.categories:
            try:
                category_enums.append(ComponentCategory(cat))
            except ValueError:
                logger.warning(f"Invalid category: {cat}")
        
        sort_enum = SortBy.RELEVANCE
        try:
            sort_enum = SortBy(request.sort_by)
        except ValueError:
            logger.warning(f"Invalid sort_by: {request.sort_by}")
        
        query = SearchQuery(
            query=request.query,
            search_type=SearchType.FOOTPRINTS,
            categories=category_enums,
            max_results=request.max_results,
            sort_by=sort_enum,
            fuzzy_match=request.fuzzy_match,
            exact_match=request.exact_match
        )
        
        results = search_engine.search(query)
        
        return {
            "footprints": [footprint.model_dump() for footprint in results.footprints],
            "total_count": results.total_count,
            "query": results.query,
            "filters": results.filters,
            "suggestions": results.suggestions
        }
        
    except Exception as e:
        logger.error(f"Error searching footprints: {e}")
        raise HTTPException(status_code=500, detail="Footprint search failed")


# Component Matching
@router.post("/components/match")
async def match_component(request: ComponentMatchRequest):
    """Match a component to library symbols and footprints"""
    try:
        match_result = component_matcher.match_component(
            component_name=request.component_name,
            reference=request.reference,
            value=request.value,
            description=request.description,
            package=request.package,
            manufacturer=request.manufacturer,
            part_number=request.part_number
        )
        
        return {
            "symbol": match_result.symbol.model_dump() if match_result.symbol else None,
            "footprint": match_result.footprint.model_dump() if match_result.footprint else None,
            "confidence": match_result.confidence,
            "match_reasons": match_result.match_reasons,
            "alternatives": {
                "symbols": [alt.model_dump() for alt in match_result.alternative_symbols],
                "footprints": [alt.model_dump() for alt in match_result.alternative_footprints]
            }
        }
        
    except Exception as e:
        logger.error(f"Error matching component: {e}")
        raise HTTPException(status_code=500, detail="Component matching failed")


# BOM Component Matching
@router.post("/bom/match")
async def match_bom_components(request: BOMComponentMatchRequest):
    """Match BOM components to library symbols and footprints"""
    try:
        mappings = component_mapper.map_components_batch(request.components)
        
        results = []
        for mapping in mappings:
            results.append({
                "bom_component": mapping.bom_component,
                "symbol": mapping.symbol.model_dump() if mapping.symbol else None,
                "footprint": mapping.footprint.model_dump() if mapping.footprint else None,
                "confidence": {
                    "symbol": mapping.symbol_confidence,
                    "footprint": mapping.footprint_confidence,
                    "overall": mapping.overall_confidence,
                    "level": mapping.confidence_level.value
                },
                "match_reasons": {
                    "symbol": mapping.symbol_match_reasons,
                    "footprint": mapping.footprint_match_reasons
                },
                "alternatives": {
                    "symbols": [alt.model_dump() for alt in mapping.symbol_alternatives],
                    "footprints": [alt.model_dump() for alt in mapping.footprint_alternatives]
                },
                "validation": {
                    "is_valid": mapping.is_valid,
                    "errors": mapping.validation_errors,
                    "warnings": mapping.validation_warnings
                },
                "compatibility_notes": mapping.compatibility_notes
            })
        
        # Generate summary
        summary = component_mapper.get_mapping_summary(mappings)
        
        return {
            "mappings": results,
            "summary": summary
        }
        
    except Exception as e:
        logger.error(f"Error matching BOM components: {e}")
        raise HTTPException(status_code=500, detail="BOM component matching failed")


# Component Recommendations
@router.post("/components/recommend")
async def recommend_components(request: RecommendationRequest):
    """Get component recommendations based on context"""
    try:
        context = RecommendationContext(
            reference_designator=request.reference_designator,
            component_value=request.component_value,
            package_preference=request.package_preference,
            voltage_rating=request.voltage_rating,
            power_rating=request.power_rating,
            existing_components=request.existing_components
        )
        
        symbol_recommendations = component_recommender.recommend_symbol(context)
        footprint_recommendations = component_recommender.recommend_footprint(context)
        
        return {
            "symbols": [
                {
                    "item": rec.item.model_dump(),
                    "type": rec.recommendation_type.value,
                    "confidence": rec.confidence,
                    "reasons": rec.reasons,
                    "compatibility_notes": rec.compatibility_notes,
                    "popularity_score": rec.popularity_score
                }
                for rec in symbol_recommendations
            ],
            "footprints": [
                {
                    "item": rec.item.model_dump(),
                    "type": rec.recommendation_type.value,
                    "confidence": rec.confidence,
                    "reasons": rec.reasons,
                    "compatibility_notes": rec.compatibility_notes,
                    "popularity_score": rec.popularity_score
                }
                for rec in footprint_recommendations
            ]
        }
        
    except Exception as e:
        logger.error(f"Error generating recommendations: {e}")
        raise HTTPException(status_code=500, detail="Component recommendation failed")


# Autocomplete
@router.get("/autocomplete")
async def autocomplete(
    q: str = Query(..., description="Partial query for autocomplete"),
    max_suggestions: int = Query(default=10, ge=1, le=20, description="Maximum suggestions")
):
    """Get autocomplete suggestions for search queries"""
    try:
        suggestions = search_engine.autocomplete(q, max_suggestions)
        return {
            "suggestions": suggestions,
            "query": q
        }
        
    except Exception as e:
        logger.error(f"Error generating autocomplete suggestions: {e}")
        raise HTTPException(status_code=500, detail="Autocomplete failed")


# Popular Searches
@router.get("/popular")
async def get_popular_searches(
    limit: int = Query(default=10, ge=1, le=20, description="Number of popular searches")
):
    """Get popular search terms"""
    try:
        popular_terms = search_engine.get_popular_searches(limit)
        return {
            "popular_searches": popular_terms
        }
        
    except Exception as e:
        logger.error(f"Error getting popular searches: {e}")
        raise HTTPException(status_code=500, detail="Failed to get popular searches")


# Category Search
@router.get("/categories/{category}")
async def search_by_category(
    category: str,
    search_type: str = Query(default="both", description="Search type: symbols, footprints, both"),
    limit: int = Query(default=50, ge=1, le=200, description="Maximum results")
):
    """Search components by category"""
    try:
        # Convert category string to enum
        try:
            category_enum = ComponentCategory(category)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid category: {category}")
        
        # Convert search type
        search_type_enum = SearchType.BOTH
        try:
            search_type_enum = SearchType(search_type)
        except ValueError:
            logger.warning(f"Invalid search_type: {search_type}")
        
        results = search_engine.search_by_category(category_enum, search_type_enum, limit)
        
        return {
            "symbols": [symbol.model_dump() for symbol in results.symbols],
            "footprints": [footprint.model_dump() for footprint in results.footprints],
            "total_count": results.total_count,
            "category": category,
            "search_type": search_type
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error searching by category: {e}")
        raise HTTPException(status_code=500, detail="Category search failed")


# Symbol Validation
@router.post("/symbols/validate")
async def validate_symbol(symbol_data: Dict[str, Any]):
    """Validate a symbol against KiCad standards"""
    try:
        # This would need to convert the symbol_data to a Symbol object
        # For now, return a placeholder response
        return {
            "is_valid": True,
            "validation_result": {
                "errors": [],
                "warnings": [],
                "info": ["Symbol validation not fully implemented"]
            }
        }
        
    except Exception as e:
        logger.error(f"Error validating symbol: {e}")
        raise HTTPException(status_code=500, detail="Symbol validation failed")