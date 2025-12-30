"""
Library Database Schema

Defines the database schema for KiCad library management including symbols,
footprints, components, mappings, search indexes, and metadata.
"""

from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean, DateTime, JSON,
    ForeignKey, Index, UniqueConstraint, CheckConstraint, Table
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, ARRAY, TSVECTOR
from sqlalchemy.sql import func
import uuid
from datetime import datetime
from typing import Dict, List, Any, Optional

Base = declarative_base()

# Association tables for many-to-many relationships
component_tags = Table(
    'component_tags',
    Base.metadata,
    Column('component_id', UUID(as_uuid=True), ForeignKey('components.id')),
    Column('tag_id', UUID(as_uuid=True), ForeignKey('tags.id'))
)

symbol_keywords = Table(
    'symbol_keywords',
    Base.metadata,
    Column('symbol_id', UUID(as_uuid=True), ForeignKey('symbols.id')),
    Column('keyword_id', UUID(as_uuid=True), ForeignKey('keywords.id'))
)

footprint_keywords = Table(
    'footprint_keywords',
    Base.metadata,
    Column('footprint_id', UUID(as_uuid=True), ForeignKey('footprints.id')),
    Column('keyword_id', UUID(as_uuid=True), ForeignKey('keywords.id'))
)


class Library(Base):
    """Library metadata and information"""
    __tablename__ = 'libraries'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), unique=True, nullable=False, index=True)
    display_name = Column(String(255), nullable=False)
    description = Column(Text)
    version = Column(String(50))
    author = Column(String(255))
    license = Column(String(100))
    url = Column(String(500))
    repository_url = Column(String(500))
    
    # Library status and metadata
    is_official = Column(Boolean, default=False, index=True)
    is_active = Column(Boolean, default=True, index=True)
    is_custom = Column(Boolean, default=False, index=True)
    download_url = Column(String(500))
    local_path = Column(String(500))
    file_hash = Column(String(64))  # SHA-256 hash
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    last_synced = Column(DateTime(timezone=True))
    last_modified = Column(DateTime(timezone=True))
    
    # Statistics
    symbol_count = Column(Integer, default=0)
    footprint_count = Column(Integer, default=0)
    component_count = Column(Integer, default=0)
    download_count = Column(Integer, default=0)
    
    # Configuration and metadata
    metadata = Column(JSON)
    config = Column(JSON)
    
    # Relationships
    symbols = relationship("Symbol", back_populates="library", cascade="all, delete-orphan")
    footprints = relationship("Footprint", back_populates="library", cascade="all, delete-orphan")
    components = relationship("Component", back_populates="library", cascade="all, delete-orphan")
    
    __table_args__ = (
        Index('idx_libraries_name_active', 'name', 'is_active'),
        Index('idx_libraries_type', 'is_official', 'is_custom', 'is_active'),
    )


class Symbol(Base):
    """KiCad symbol definitions"""
    __tablename__ = 'symbols'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    library_id = Column(UUID(as_uuid=True), ForeignKey('libraries.id'), nullable=False, index=True)
    
    # Basic symbol information
    name = Column(String(255), nullable=False, index=True)
    display_name = Column(String(255))
    description = Column(Text)
    category = Column(String(100), index=True)
    subcategory = Column(String(100), index=True)
    
    # Symbol properties
    reference = Column(String(10))  # R, C, U, etc.
    value = Column(String(255))
    footprint = Column(String(255))
    datasheet = Column(String(500))
    manufacturer = Column(String(255), index=True)
    manufacturer_part_number = Column(String(255), index=True)
    
    # Symbol structure
    pin_count = Column(Integer, index=True)
    unit_count = Column(Integer, default=1)
    power_symbol = Column(Boolean, default=False, index=True)
    
    # File information
    file_path = Column(String(500))
    file_hash = Column(String(64))
    file_size = Column(Integer)
    
    # Parsed data
    pins = Column(JSON)  # Pin definitions
    graphics = Column(JSON)  # Graphical elements
    properties = Column(JSON)  # Symbol properties
    aliases = Column(ARRAY(String))  # Symbol aliases
    
    # Search and indexing
    search_vector = Column(TSVECTOR)
    keywords_text = Column(Text)  # Concatenated keywords for search
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    library = relationship("Library", back_populates="symbols")
    keywords = relationship("Keyword", secondary=symbol_keywords, back_populates="symbols")
    components = relationship("Component", back_populates="symbol")
    parameters = relationship("ComponentParameter", foreign_keys="ComponentParameter.symbol_id")
    
    __table_args__ = (
        UniqueConstraint('library_id', 'name', name='uq_symbol_library_name'),
        Index('idx_symbols_name', 'name'),
        Index('idx_symbols_category', 'category', 'subcategory'),
        Index('idx_symbols_reference', 'reference'),
        Index('idx_symbols_manufacturer', 'manufacturer'),
        Index('idx_symbols_search', 'search_vector', postgresql_using='gin'),
        Index('idx_symbols_pins', 'pin_count'),
    )


class Footprint(Base):
    """KiCad footprint definitions"""
    __tablename__ = 'footprints'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    library_id = Column(UUID(as_uuid=True), ForeignKey('libraries.id'), nullable=False, index=True)
    
    # Basic footprint information
    name = Column(String(255), nullable=False, index=True)
    display_name = Column(String(255))
    description = Column(Text)
    category = Column(String(100), index=True)
    subcategory = Column(String(100), index=True)
    
    # Package information
    package_type = Column(String(100), index=True)  # SMD, Through-hole, etc.
    mounting_type = Column(String(50), index=True)  # Surface mount, through-hole
    
    # Physical dimensions (in mm)
    length = Column(Float)
    width = Column(Float)
    height = Column(Float)
    pad_count = Column(Integer, index=True)
    
    # Footprint properties
    manufacturer = Column(String(255), index=True)
    datasheet = Column(String(500))
    
    # File information
    file_path = Column(String(500))
    file_hash = Column(String(64))
    file_size = Column(Integer)
    
    # Parsed data
    pads = Column(JSON)  # Pad definitions
    graphics = Column(JSON)  # Graphical elements
    models_3d = Column(JSON)  # 3D model references
    courtyard = Column(JSON)  # Courtyard definition
    
    # Search and indexing
    search_vector = Column(TSVECTOR)
    keywords_text = Column(Text)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    library = relationship("Library", back_populates="footprints")
    keywords = relationship("Keyword", secondary=footprint_keywords, back_populates="footprints")
    components = relationship("Component", back_populates="footprint")
    parameters = relationship("ComponentParameter", foreign_keys="ComponentParameter.footprint_id")
    
    __table_args__ = (
        UniqueConstraint('library_id', 'name', name='uq_footprint_library_name'),
        Index('idx_footprints_name', 'name'),
        Index('idx_footprints_category', 'category', 'subcategory'),
        Index('idx_footprints_package', 'package_type', 'mounting_type'),
        Index('idx_footprints_dimensions', 'length', 'width', 'height'),
        Index('idx_footprints_search', 'search_vector', postgresql_using='gin'),
        Index('idx_footprints_pads', 'pad_count'),
    )


class Component(Base):
    """Combined component with symbol and footprint mapping"""
    __tablename__ = 'components'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    library_id = Column(UUID(as_uuid=True), ForeignKey('libraries.id'), nullable=False, index=True)
    symbol_id = Column(UUID(as_uuid=True), ForeignKey('symbols.id'), index=True)
    footprint_id = Column(UUID(as_uuid=True), ForeignKey('footprints.id'), index=True)
    
    # Component identification
    name = Column(String(255), nullable=False, index=True)
    display_name = Column(String(255))
    description = Column(Text)
    category = Column(String(100), index=True)
    subcategory = Column(String(100), index=True)
    
    # Manufacturer information
    manufacturer = Column(String(255), index=True)
    manufacturer_part_number = Column(String(255), index=True)
    supplier = Column(String(255))
    supplier_part_number = Column(String(255))
    
    # Component properties
    value = Column(String(255))
    tolerance = Column(Float)
    datasheet = Column(String(500))
    status = Column(String(50), default='active', index=True)  # active, obsolete, preview
    
    # Pricing and availability
    unit_price = Column(Float)
    currency = Column(String(3))
    minimum_order_quantity = Column(Integer)
    availability_status = Column(String(50))
    
    # Component metadata
    metadata = Column(JSON)
    custom_properties = Column(JSON)
    
    # Search and indexing
    search_vector = Column(TSVECTOR)
    
    # Usage statistics
    usage_count = Column(Integer, default=0)
    last_used = Column(DateTime(timezone=True))
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    library = relationship("Library", back_populates="components")
    symbol = relationship("Symbol", back_populates="components")
    footprint = relationship("Footprint", back_populates="components")
    tags = relationship("Tag", secondary=component_tags, back_populates="components")
    parameters = relationship("ComponentParameter", foreign_keys="ComponentParameter.component_id")
    mappings = relationship("ComponentMapping", back_populates="component")
    
    __table_args__ = (
        Index('idx_components_name', 'name'),
        Index('idx_components_category', 'category', 'subcategory'),
        Index('idx_components_manufacturer', 'manufacturer', 'manufacturer_part_number'),
        Index('idx_components_status', 'status'),
        Index('idx_components_search', 'search_vector', postgresql_using='gin'),
        Index('idx_components_usage', 'usage_count', 'last_used'),
    )


class ComponentParameter(Base):
    """Component electrical and physical parameters"""
    __tablename__ = 'component_parameters'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_id = Column(UUID(as_uuid=True), ForeignKey('components.id'), index=True)
    symbol_id = Column(UUID(as_uuid=True), ForeignKey('symbols.id'), index=True)
    footprint_id = Column(UUID(as_uuid=True), ForeignKey('footprints.id'), index=True)
    
    # Parameter definition
    parameter_name = Column(String(100), nullable=False, index=True)
    parameter_type = Column(String(50), nullable=False, index=True)  # resistance, capacitance, etc.
    
    # Parameter value
    value_numeric = Column(Float, index=True)
    value_text = Column(String(255))
    unit = Column(String(20))
    tolerance = Column(Float)
    
    # Parameter metadata
    confidence = Column(Float, default=1.0)  # Confidence in extracted value
    source = Column(String(100))  # How the parameter was extracted
    is_primary = Column(Boolean, default=False)  # Primary parameter for the component
    
    # Validation
    min_value = Column(Float)
    max_value = Column(Float)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    __table_args__ = (
        Index('idx_parameters_component', 'component_id', 'parameter_name'),
        Index('idx_parameters_type_value', 'parameter_type', 'value_numeric'),
        Index('idx_parameters_name_value', 'parameter_name', 'value_numeric'),
        CheckConstraint('value_numeric IS NOT NULL OR value_text IS NOT NULL', name='chk_parameter_value'),
    )


class ComponentMapping(Base):
    """BOM component to library component mappings"""
    __tablename__ = 'component_mappings'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    component_id = Column(UUID(as_uuid=True), ForeignKey('components.id'), nullable=False, index=True)
    
    # BOM component information
    bom_reference = Column(String(50), nullable=False, index=True)
    bom_value = Column(String(255))
    bom_footprint = Column(String(255))
    bom_description = Column(Text)
    bom_manufacturer = Column(String(255))
    bom_part_number = Column(String(255))
    
    # Mapping confidence and metadata
    confidence_score = Column(Float, nullable=False, index=True)
    mapping_method = Column(String(50))  # automatic, manual, verified
    match_reasons = Column(JSON)  # List of reasons for the match
    
    # Validation status
    is_validated = Column(Boolean, default=False, index=True)
    validated_by = Column(String(255))
    validated_at = Column(DateTime(timezone=True))
    
    # Alternative mappings
    alternatives = Column(JSON)  # Alternative component suggestions
    
    # Usage tracking
    usage_count = Column(Integer, default=0)
    last_used = Column(DateTime(timezone=True))
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    component = relationship("Component", back_populates="mappings")
    
    __table_args__ = (
        Index('idx_mappings_bom_ref', 'bom_reference'),
        Index('idx_mappings_confidence', 'confidence_score'),
        Index('idx_mappings_validation', 'is_validated', 'validated_at'),
        Index('idx_mappings_usage', 'usage_count', 'last_used'),
    )


class SearchIndex(Base):
    """Search index for full-text search optimization"""
    __tablename__ = 'search_indexes'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Index identification
    index_name = Column(String(100), unique=True, nullable=False, index=True)
    index_type = Column(String(50), nullable=False, index=True)  # symbol, footprint, component
    
    # Index content
    document_id = Column(UUID(as_uuid=True), nullable=False, index=True)  # Foreign key to indexed item
    content = Column(Text, nullable=False)  # Searchable content
    search_vector = Column(TSVECTOR)
    
    # Index metadata
    keywords = Column(ARRAY(String))
    categories = Column(ARRAY(String))
    weight = Column(Float, default=1.0)  # Search result weight
    
    # Index status
    is_active = Column(Boolean, default=True, index=True)
    last_indexed = Column(DateTime(timezone=True), server_default=func.now())
    
    __table_args__ = (
        Index('idx_search_name_type', 'index_name', 'index_type'),
        Index('idx_search_document', 'document_id', 'index_type'),
        Index('idx_search_vector', 'search_vector', postgresql_using='gin'),
        Index('idx_search_keywords', 'keywords', postgresql_using='gin'),
        Index('idx_search_categories', 'categories', postgresql_using='gin'),
    )


class Keyword(Base):
    """Keywords for categorization and search"""
    __tablename__ = 'keywords'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    keyword = Column(String(100), unique=True, nullable=False, index=True)
    category = Column(String(50), index=True)
    usage_count = Column(Integer, default=0, index=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    symbols = relationship("Symbol", secondary=symbol_keywords, back_populates="keywords")
    footprints = relationship("Footprint", secondary=footprint_keywords, back_populates="keywords")


class Tag(Base):
    """Tags for component organization"""
    __tablename__ = 'tags'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), unique=True, nullable=False, index=True)
    description = Column(Text)
    color = Column(String(7))  # Hex color code
    usage_count = Column(Integer, default=0, index=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    components = relationship("Component", secondary=component_tags, back_populates="tags")


class LibrarySync(Base):
    """Library synchronization tracking"""
    __tablename__ = 'library_syncs'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    library_id = Column(UUID(as_uuid=True), ForeignKey('libraries.id'), nullable=False, index=True)
    
    # Sync information
    sync_type = Column(String(50), nullable=False)  # download, update, verify
    sync_status = Column(String(50), nullable=False, index=True)  # pending, running, completed, failed
    
    # Sync details
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))
    error_message = Column(Text)
    
    # Sync statistics
    symbols_processed = Column(Integer, default=0)
    footprints_processed = Column(Integer, default=0)
    components_processed = Column(Integer, default=0)
    errors_count = Column(Integer, default=0)
    
    # Sync metadata
    metadata = Column(JSON)
    
    __table_args__ = (
        Index('idx_syncs_library_status', 'library_id', 'sync_status'),
        Index('idx_syncs_type_status', 'sync_type', 'sync_status'),
    )


class CacheEntry(Base):
    """Cache entries for parsed library data"""
    __tablename__ = 'cache_entries'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Cache identification
    cache_key = Column(String(255), unique=True, nullable=False, index=True)
    cache_type = Column(String(50), nullable=False, index=True)  # symbol, footprint, search_result
    
    # Cache content
    data = Column(JSON, nullable=False)
    metadata = Column(JSON)
    
    # Cache management
    size_bytes = Column(Integer)
    hit_count = Column(Integer, default=0)
    last_accessed = Column(DateTime(timezone=True), server_default=func.now())
    expires_at = Column(DateTime(timezone=True))
    
    # Cache validation
    source_hash = Column(String(64))  # Hash of source data
    is_valid = Column(Boolean, default=True, index=True)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    __table_args__ = (
        Index('idx_cache_type_key', 'cache_type', 'cache_key'),
        Index('idx_cache_expiry', 'expires_at', 'is_valid'),
        Index('idx_cache_access', 'last_accessed', 'hit_count'),
    )


class AuditLog(Base):
    """Audit log for library operations"""
    __tablename__ = 'audit_logs'
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Operation details
    operation = Column(String(100), nullable=False, index=True)
    entity_type = Column(String(50), nullable=False, index=True)
    entity_id = Column(UUID(as_uuid=True), index=True)
    
    # User and session
    user_id = Column(String(255), index=True)
    session_id = Column(String(255))
    ip_address = Column(String(45))
    
    # Operation data
    old_values = Column(JSON)
    new_values = Column(JSON)
    metadata = Column(JSON)
    
    # Status
    status = Column(String(50), nullable=False, index=True)  # success, failure, partial
    error_message = Column(Text)
    
    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    
    __table_args__ = (
        Index('idx_audit_operation', 'operation', 'entity_type'),
        Index('idx_audit_entity', 'entity_type', 'entity_id'),
        Index('idx_audit_user', 'user_id', 'created_at'),
        Index('idx_audit_status', 'status', 'created_at'),
    )


# Database functions and triggers (PostgreSQL specific)
def create_search_triggers():
    """Create database triggers for automatic search vector updates"""
    return [
        # Symbol search vector trigger
        """
        CREATE OR REPLACE FUNCTION update_symbol_search_vector()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.search_vector := 
                setweight(to_tsvector('english', COALESCE(NEW.name, '')), 'A') ||
                setweight(to_tsvector('english', COALESCE(NEW.display_name, '')), 'A') ||
                setweight(to_tsvector('english', COALESCE(NEW.description, '')), 'B') ||
                setweight(to_tsvector('english', COALESCE(NEW.keywords_text, '')), 'C') ||
                setweight(to_tsvector('english', COALESCE(NEW.manufacturer, '')), 'D');
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        
        CREATE TRIGGER symbols_search_vector_update
            BEFORE INSERT OR UPDATE ON symbols
            FOR EACH ROW EXECUTE FUNCTION update_symbol_search_vector();
        """,
        
        # Footprint search vector trigger
        """
        CREATE OR REPLACE FUNCTION update_footprint_search_vector()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.search_vector := 
                setweight(to_tsvector('english', COALESCE(NEW.name, '')), 'A') ||
                setweight(to_tsvector('english', COALESCE(NEW.display_name, '')), 'A') ||
                setweight(to_tsvector('english', COALESCE(NEW.description, '')), 'B') ||
                setweight(to_tsvector('english', COALESCE(NEW.keywords_text, '')), 'C') ||
                setweight(to_tsvector('english', COALESCE(NEW.package_type, '')), 'D');
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        
        CREATE TRIGGER footprints_search_vector_update
            BEFORE INSERT OR UPDATE ON footprints
            FOR EACH ROW EXECUTE FUNCTION update_footprint_search_vector();
        """,
        
        # Component search vector trigger
        """
        CREATE OR REPLACE FUNCTION update_component_search_vector()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.search_vector := 
                setweight(to_tsvector('english', COALESCE(NEW.name, '')), 'A') ||
                setweight(to_tsvector('english', COALESCE(NEW.display_name, '')), 'A') ||
                setweight(to_tsvector('english', COALESCE(NEW.description, '')), 'B') ||
                setweight(to_tsvector('english', COALESCE(NEW.manufacturer, '')), 'C') ||
                setweight(to_tsvector('english', COALESCE(NEW.manufacturer_part_number, '')), 'C');
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        
        CREATE TRIGGER components_search_vector_update
            BEFORE INSERT OR UPDATE ON components
            FOR EACH ROW EXECUTE FUNCTION update_component_search_vector();
        """
    ]


def create_indexes():
    """Create additional performance indexes"""
    return [
        # Composite indexes for common queries
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_symbols_lib_cat_name ON symbols(library_id, category, name);",
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_footprints_lib_cat_name ON footprints(library_id, category, name);",
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_components_lib_cat_name ON components(library_id, category, name);",
        
        # Parameter search indexes
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_parameters_type_range ON component_parameters(parameter_type, value_numeric) WHERE value_numeric IS NOT NULL;",
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_parameters_component_type ON component_parameters(component_id, parameter_type);",
        
        # Mapping performance indexes
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_mappings_bom_confidence ON component_mappings(bom_reference, confidence_score);",
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_mappings_component_validated ON component_mappings(component_id, is_validated);",
        
        # Cache performance indexes
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_cache_type_accessed ON cache_entries(cache_type, last_accessed);",
        "CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_cache_expiry_valid ON cache_entries(expires_at, is_valid) WHERE is_valid = true;",
    ]


# Database initialization and migration utilities
class DatabaseManager:
    """Database management utilities"""
    
    @staticmethod
    def create_all_tables(engine):
        """Create all tables in the database"""
        Base.metadata.create_all(engine)
    
    @staticmethod
    def create_search_functions(engine):
        """Create search-related database functions and triggers"""
        with engine.connect() as conn:
            for trigger_sql in create_search_triggers():
                conn.execute(trigger_sql)
            conn.commit()
    
    @staticmethod
    def create_performance_indexes(engine):
        """Create performance optimization indexes"""
        with engine.connect() as conn:
            for index_sql in create_indexes():
                try:
                    conn.execute(index_sql)
                except Exception as e:
                    print(f"Warning: Failed to create index: {e}")
            conn.commit()
    
    @staticmethod
    def get_table_stats(engine):
        """Get database table statistics"""
        stats_query = """
        SELECT 
            schemaname,
            tablename,
            n_tup_ins as inserts,
            n_tup_upd as updates,
            n_tup_del as deletes,
            n_live_tup as live_rows,
            n_dead_tup as dead_rows
        FROM pg_stat_user_tables
        WHERE schemaname = 'public'
        ORDER BY tablename;
        """
        
        with engine.connect() as conn:
            result = conn.execute(stats_query)
            return result.fetchall()