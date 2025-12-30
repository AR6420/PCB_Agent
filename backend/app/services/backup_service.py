"""
Comprehensive Backup and Auto-Save Service

This service provides robust data protection and version management for PCB projects:
- Automatic backup creation with configurable intervals
- Version history with branching and merging capabilities
- Project snapshots with metadata and change tracking
- Compression and storage optimization
- Recovery and restore functionality
- Conflict detection and resolution
- Data integrity verification
"""

import os
import json
import gzip
import shutil
import hashlib
import tempfile
import threading
import asyncio
from typing import Dict, List, Optional, Any, Tuple, Union
from dataclasses import dataclass, asdict, field
from datetime import datetime, timedelta
from pathlib import Path
from enum import Enum
import uuid
import sqlite3
from contextlib import contextmanager
import logging
from concurrent.futures import ThreadPoolExecutor
import pickle
import base64
import time

# Setup logging
logger = logging.getLogger(__name__)


class BackupType(str, Enum):
    """Types of backups."""
    AUTO_SAVE = "auto_save"
    MANUAL = "manual"
    MILESTONE = "milestone"
    BRANCH = "branch"
    RECOVERY = "recovery"


class BackupStatus(str, Enum):
    """Backup operation status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CORRUPTED = "corrupted"


class ConflictType(str, Enum):
    """Types of conflicts that can occur."""
    CONCURRENT_EDIT = "concurrent_edit"
    VERSION_MISMATCH = "version_mismatch"
    DATA_CORRUPTION = "data_corruption"
    MISSING_DEPENDENCY = "missing_dependency"


@dataclass
class BackupMetadata:
    """Metadata for a backup entry."""
    backup_id: str
    project_id: str
    backup_type: BackupType
    created_at: str
    created_by: Optional[str] = None
    description: Optional[str] = None
    parent_backup_id: Optional[str] = None
    branch_name: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    file_size: int = 0
    compressed_size: int = 0
    checksum: Optional[str] = None
    status: BackupStatus = BackupStatus.PENDING
    error_message: Optional[str] = None
    changes_summary: Optional[Dict[str, Any]] = None
    session_id: Optional[str] = None


@dataclass
class ProjectSnapshot:
    """Complete project snapshot."""
    snapshot_id: str
    project_id: str
    timestamp: str
    netlist: Dict[str, Any]
    routing_results: Optional[Dict[str, Any]] = None
    component_positions: Optional[Dict[str, Any]] = None
    layer_settings: Optional[Dict[str, Any]] = None
    design_rules: Optional[Dict[str, Any]] = None
    user_preferences: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class ConflictInfo:
    """Information about a conflict."""
    conflict_id: str
    conflict_type: ConflictType
    project_id: str
    conflicting_backups: List[str]
    description: str
    auto_resolvable: bool
    resolution_strategy: Optional[str] = None
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())


@dataclass
class BackupConfig:
    """Configuration for backup service."""
    backup_root_dir: str = "backups"
    auto_save_interval: int = 30  # seconds
    max_auto_saves: int = 10
    max_versions_per_project: int = 100
    compression_enabled: bool = True
    compression_level: int = 6
    enable_integrity_checks: bool = True
    backup_retention_days: int = 30
    enable_concurrent_backups: bool = True
    max_concurrent_backups: int = 5
    database_path: str = "backup_metadata.db"


class BackupDatabase:
    """SQLite database for backup metadata."""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_database()
    
    def _init_database(self):
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS backups (
                    backup_id TEXT PRIMARY KEY,
                    project_id TEXT NOT NULL,
                    backup_type TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    created_by TEXT,
                    description TEXT,
                    parent_backup_id TEXT,
                    branch_name TEXT,
                    tags TEXT,  -- JSON array
                    file_size INTEGER,
                    compressed_size INTEGER,
                    checksum TEXT,
                    status TEXT,
                    error_message TEXT,
                    changes_summary TEXT,  -- JSON object
                    session_id TEXT,
                    FOREIGN KEY (parent_backup_id) REFERENCES backups (backup_id)
                );
                
                CREATE TABLE IF NOT EXISTS conflicts (
                    conflict_id TEXT PRIMARY KEY,
                    conflict_type TEXT NOT NULL,
                    project_id TEXT NOT NULL,
                    conflicting_backups TEXT NOT NULL,  -- JSON array
                    description TEXT NOT NULL,
                    auto_resolvable BOOLEAN NOT NULL,
                    resolution_strategy TEXT,
                    created_at TEXT NOT NULL,
                    resolved_at TEXT,
                    resolved_by TEXT
                );
                
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    project_name TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    last_backup_at TEXT,
                    active_branch TEXT DEFAULT 'main',
                    metadata TEXT  -- JSON object
                );
                
                CREATE INDEX IF NOT EXISTS idx_backups_project_id ON backups (project_id);
                CREATE INDEX IF NOT EXISTS idx_backups_created_at ON backups (created_at);
                CREATE INDEX IF NOT EXISTS idx_backups_type ON backups (backup_type);
                CREATE INDEX IF NOT EXISTS idx_conflicts_project_id ON conflicts (project_id);
            """)
    
    @contextmanager
    def get_connection(self):
        """Get database connection with proper error handling."""
        conn = None
        try:
            conn = sqlite3.connect(self.db_path, timeout=30.0)
            conn.row_factory = sqlite3.Row
            yield conn
        except Exception as e:
            if conn:
                conn.rollback()
            raise
        finally:
            if conn:
                conn.close()
    
    def insert_backup(self, backup: BackupMetadata) -> bool:
        """Insert backup metadata."""
        try:
            with self.get_connection() as conn:
                conn.execute("""
                    INSERT INTO backups (
                        backup_id, project_id, backup_type, created_at, created_by,
                        description, parent_backup_id, branch_name, tags, file_size,
                        compressed_size, checksum, status, error_message, changes_summary, session_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    backup.backup_id, backup.project_id, backup.backup_type, backup.created_at,
                    backup.created_by, backup.description, backup.parent_backup_id, backup.branch_name,
                    json.dumps(backup.tags), backup.file_size, backup.compressed_size, backup.checksum,
                    backup.status, backup.error_message, json.dumps(backup.changes_summary), backup.session_id
                ))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Failed to insert backup metadata: {e}")
            return False
    
    def update_backup_status(self, backup_id: str, status: BackupStatus, error_message: Optional[str] = None) -> bool:
        """Update backup status."""
        try:
            with self.get_connection() as conn:
                conn.execute("""
                    UPDATE backups SET status = ?, error_message = ? WHERE backup_id = ?
                """, (status, error_message, backup_id))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Failed to update backup status: {e}")
            return False
    
    def get_backups_for_project(self, project_id: str, limit: Optional[int] = None) -> List[BackupMetadata]:
        """Get backups for a project."""
        try:
            with self.get_connection() as conn:
                query = """
                    SELECT * FROM backups WHERE project_id = ? 
                    ORDER BY created_at DESC
                """
                if limit:
                    query += f" LIMIT {limit}"
                
                cursor = conn.execute(query, (project_id,))
                rows = cursor.fetchall()
                
                backups = []
                for row in rows:
                    backup = BackupMetadata(
                        backup_id=row['backup_id'],
                        project_id=row['project_id'],
                        backup_type=BackupType(row['backup_type']),
                        created_at=row['created_at'],
                        created_by=row['created_by'],
                        description=row['description'],
                        parent_backup_id=row['parent_backup_id'],
                        branch_name=row['branch_name'],
                        tags=json.loads(row['tags'] or '[]'),
                        file_size=row['file_size'] or 0,
                        compressed_size=row['compressed_size'] or 0,
                        checksum=row['checksum'],
                        status=BackupStatus(row['status']),
                        error_message=row['error_message'],
                        changes_summary=json.loads(row['changes_summary'] or '{}'),
                        session_id=row['session_id']
                    )
                    backups.append(backup)
                
                return backups
        except Exception as e:
            logger.error(f"Failed to get backups for project: {e}")
            return []
    
    def get_backup(self, backup_id: str) -> Optional[BackupMetadata]:
        """Get specific backup."""
        try:
            with self.get_connection() as conn:
                cursor = conn.execute("SELECT * FROM backups WHERE backup_id = ?", (backup_id,))
                row = cursor.fetchone()
                
                if not row:
                    return None
                
                return BackupMetadata(
                    backup_id=row['backup_id'],
                    project_id=row['project_id'],
                    backup_type=BackupType(row['backup_type']),
                    created_at=row['created_at'],
                    created_by=row['created_by'],
                    description=row['description'],
                    parent_backup_id=row['parent_backup_id'],
                    branch_name=row['branch_name'],
                    tags=json.loads(row['tags'] or '[]'),
                    file_size=row['file_size'] or 0,
                    compressed_size=row['compressed_size'] or 0,
                    checksum=row['checksum'],
                    status=BackupStatus(row['status']),
                    error_message=row['error_message'],
                    changes_summary=json.loads(row['changes_summary'] or '{}'),
                    session_id=row['session_id']
                )
        except Exception as e:
            logger.error(f"Failed to get backup: {e}")
            return None
    
    def insert_conflict(self, conflict: ConflictInfo) -> bool:
        """Insert conflict information."""
        try:
            with self.get_connection() as conn:
                conn.execute("""
                    INSERT INTO conflicts (
                        conflict_id, conflict_type, project_id, conflicting_backups,
                        description, auto_resolvable, resolution_strategy, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    conflict.conflict_id, conflict.conflict_type, conflict.project_id,
                    json.dumps(conflict.conflicting_backups), conflict.description,
                    conflict.auto_resolvable, conflict.resolution_strategy, conflict.created_at
                ))
                conn.commit()
                return True
        except Exception as e:
            logger.error(f"Failed to insert conflict: {e}")
            return False
    
    def cleanup_old_backups(self, retention_days: int) -> int:
        """Clean up old backups."""
        try:
            cutoff_date = (datetime.now() - timedelta(days=retention_days)).isoformat()
            with self.get_connection() as conn:
                cursor = conn.execute("""
                    DELETE FROM backups 
                    WHERE created_at < ? AND backup_type = ?
                """, (cutoff_date, BackupType.AUTO_SAVE))
                deleted_count = cursor.rowcount
                conn.commit()
                return deleted_count
        except Exception as e:
            logger.error(f"Failed to cleanup old backups: {e}")
            return 0


class BackupService:
    """Main backup service for PCB projects."""
    
    def __init__(self, config: Optional[BackupConfig] = None):
        self.config = config or BackupConfig()
        self.database = BackupDatabase(self.config.database_path)
        self.backup_root = Path(self.config.backup_root_dir)
        self.backup_root.mkdir(parents=True, exist_ok=True)
        
        # Auto-save management
        self.auto_save_active = {}  # project_id -> bool
        self.auto_save_tasks = {}   # project_id -> asyncio.Task
        self.auto_save_lock = threading.Lock()
        
        # Concurrent backup management
        self.backup_semaphore = asyncio.Semaphore(self.config.max_concurrent_backups)
        self.active_backups = {}  # backup_id -> asyncio.Task
        
        logger.info("Backup service initialized")
    
    def _get_project_backup_dir(self, project_id: str) -> Path:
        """Get backup directory for a project."""
        project_dir = self.backup_root / project_id
        project_dir.mkdir(parents=True, exist_ok=True)
        return project_dir
    
    def _calculate_checksum(self, data: bytes) -> str:
        """Calculate SHA256 checksum of data."""
        return hashlib.sha256(data).hexdigest()
    
    def _compress_data(self, data: bytes) -> bytes:
        """Compress data using gzip."""
        if not self.config.compression_enabled:
            return data
        
        return gzip.compress(data, compresslevel=self.config.compression_level)
    
    def _decompress_data(self, data: bytes) -> bytes:
        """Decompress gzip data."""
        if not self.config.compression_enabled:
            return data
        
        try:
            return gzip.decompress(data)
        except gzip.BadGzipFile:
            # Data might not be compressed
            return data
    
    def _detect_changes(self, old_snapshot: Dict[str, Any], new_snapshot: Dict[str, Any]) -> Dict[str, Any]:
        """Detect changes between snapshots."""
        changes = {
            "components_added": [],
            "components_removed": [],
            "components_modified": [],
            "nets_added": [],
            "nets_removed": [],
            "nets_modified": [],
            "layers_modified": [],
            "design_rules_modified": False,
            "routing_modified": False
        }
        
        # Compare components
        old_components = {c['component_id']: c for c in old_snapshot.get('netlist', {}).get('components', [])}
        new_components = {c['component_id']: c for c in new_snapshot.get('netlist', {}).get('components', [])}
        
        changes['components_added'] = list(set(new_components.keys()) - set(old_components.keys()))
        changes['components_removed'] = list(set(old_components.keys()) - set(new_components.keys()))
        
        for comp_id in set(old_components.keys()) & set(new_components.keys()):
            if old_components[comp_id] != new_components[comp_id]:
                changes['components_modified'].append(comp_id)
        
        # Compare nets
        old_nets = {n['net_id']: n for n in old_snapshot.get('netlist', {}).get('nets', [])}
        new_nets = {n['net_id']: n for n in new_snapshot.get('netlist', {}).get('nets', [])}
        
        changes['nets_added'] = list(set(new_nets.keys()) - set(old_nets.keys()))
        changes['nets_removed'] = list(set(old_nets.keys()) - set(new_nets.keys()))
        
        for net_id in set(old_nets.keys()) & set(new_nets.keys()):
            if old_nets[net_id] != new_nets[net_id]:
                changes['nets_modified'].append(net_id)
        
        # Check routing changes
        if old_snapshot.get('routing_results') != new_snapshot.get('routing_results'):
            changes['routing_modified'] = True
        
        # Check design rules changes
        if old_snapshot.get('design_rules') != new_snapshot.get('design_rules'):
            changes['design_rules_modified'] = True
        
        return changes
    
    async def create_backup(self, 
                           snapshot: ProjectSnapshot,
                           backup_type: BackupType = BackupType.MANUAL,
                           description: Optional[str] = None,
                           created_by: Optional[str] = None,
                           branch_name: Optional[str] = "main",
                           tags: Optional[List[str]] = None,
                           session_id: Optional[str] = None) -> Optional[BackupMetadata]:
        """Create a new backup."""
        async with self.backup_semaphore:
            backup_id = str(uuid.uuid4())
            
            try:
                # Create backup metadata
                backup_metadata = BackupMetadata(
                    backup_id=backup_id,
                    project_id=snapshot.project_id,
                    backup_type=backup_type,
                    created_at=datetime.now().isoformat(),
                    created_by=created_by,
                    description=description,
                    branch_name=branch_name,
                    tags=tags or [],
                    status=BackupStatus.IN_PROGRESS,
                    session_id=session_id
                )
                
                # Get previous backup for change detection
                previous_backups = self.database.get_backups_for_project(snapshot.project_id, limit=1)
                if previous_backups:
                    previous_snapshot = await self.restore_backup(previous_backups[0].backup_id)
                    if previous_snapshot:
                        changes = self._detect_changes(asdict(previous_snapshot), asdict(snapshot))
                        backup_metadata.changes_summary = changes
                        backup_metadata.parent_backup_id = previous_backups[0].backup_id
                
                # Insert initial metadata
                self.database.insert_backup(backup_metadata)
                
                # Serialize and compress backup data
                backup_data = pickle.dumps(asdict(snapshot))
                compressed_data = self._compress_data(backup_data)
                
                # Calculate checksums
                checksum = self._calculate_checksum(compressed_data)
                backup_metadata.checksum = checksum
                backup_metadata.file_size = len(backup_data)
                backup_metadata.compressed_size = len(compressed_data)
                
                # Save backup file
                project_dir = self._get_project_backup_dir(snapshot.project_id)
                backup_file = project_dir / f"{backup_id}.backup"
                
                backup_file.write_bytes(compressed_data)
                
                # Verify integrity if enabled
                if self.config.enable_integrity_checks:
                    verified_data = backup_file.read_bytes()
                    if self._calculate_checksum(verified_data) != checksum:
                        raise ValueError("Backup integrity check failed")
                
                # Update status to completed
                backup_metadata.status = BackupStatus.COMPLETED
                self.database.update_backup_status(backup_id, BackupStatus.COMPLETED)
                
                logger.info(f"Backup created successfully: {backup_id}")
                return backup_metadata
                
            except Exception as e:
                logger.error(f"Failed to create backup: {e}")
                self.database.update_backup_status(backup_id, BackupStatus.FAILED, str(e))
                return None
    
    async def restore_backup(self, backup_id: str) -> Optional[ProjectSnapshot]:
        """Restore a backup."""
        try:
            # Get backup metadata
            backup_metadata = self.database.get_backup(backup_id)
            if not backup_metadata:
                logger.error(f"Backup not found: {backup_id}")
                return None
            
            if backup_metadata.status != BackupStatus.COMPLETED:
                logger.error(f"Backup not in completed state: {backup_id}")
                return None
            
            # Read backup file
            project_dir = self._get_project_backup_dir(backup_metadata.project_id)
            backup_file = project_dir / f"{backup_id}.backup"
            
            if not backup_file.exists():
                logger.error(f"Backup file not found: {backup_file}")
                return None
            
            compressed_data = backup_file.read_bytes()
            
            # Verify integrity if enabled
            if self.config.enable_integrity_checks and backup_metadata.checksum:
                if self._calculate_checksum(compressed_data) != backup_metadata.checksum:
                    logger.error(f"Backup integrity check failed: {backup_id}")
                    return None
            
            # Decompress and deserialize
            backup_data = self._decompress_data(compressed_data)
            snapshot_dict = pickle.loads(backup_data)
            
            # Convert back to ProjectSnapshot
            snapshot = ProjectSnapshot(**snapshot_dict)
            
            logger.info(f"Backup restored successfully: {backup_id}")
            return snapshot
            
        except Exception as e:
            logger.error(f"Failed to restore backup: {e}")
            return None
    
    async def start_auto_save(self, project_id: str, get_snapshot_func, user_id: Optional[str] = None):
        """Start auto-save for a project."""
        with self.auto_save_lock:
            if project_id in self.auto_save_active and self.auto_save_active[project_id]:
                logger.warning(f"Auto-save already active for project: {project_id}")
                return
            
            self.auto_save_active[project_id] = True
        
        async def auto_save_loop():
            """Auto-save loop."""
            logger.info(f"Auto-save started for project: {project_id}")
            
            while self.auto_save_active.get(project_id, False):
                try:
                    # Get current snapshot
                    snapshot = await get_snapshot_func()
                    if snapshot:
                        # Create auto-save backup
                        await self.create_backup(
                            snapshot=snapshot,
                            backup_type=BackupType.AUTO_SAVE,
                            description="Automatic save",
                            created_by=user_id,
                            session_id=f"auto_save_{project_id}"
                        )
                        
                        # Clean up old auto-saves
                        await self._cleanup_auto_saves(project_id)
                    
                    # Wait for next interval
                    await asyncio.sleep(self.config.auto_save_interval)
                    
                except Exception as e:
                    logger.error(f"Auto-save error for project {project_id}: {e}")
                    await asyncio.sleep(self.config.auto_save_interval)
        
        # Start auto-save task
        task = asyncio.create_task(auto_save_loop())
        self.auto_save_tasks[project_id] = task
        
        logger.info(f"Auto-save enabled for project: {project_id}")
    
    async def stop_auto_save(self, project_id: str):
        """Stop auto-save for a project."""
        with self.auto_save_lock:
            self.auto_save_active[project_id] = False
        
        # Cancel auto-save task
        if project_id in self.auto_save_tasks:
            task = self.auto_save_tasks[project_id]
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            del self.auto_save_tasks[project_id]
        
        logger.info(f"Auto-save stopped for project: {project_id}")
    
    async def _cleanup_auto_saves(self, project_id: str):
        """Clean up old auto-save backups."""
        try:
            backups = self.database.get_backups_for_project(project_id)
            auto_saves = [b for b in backups if b.backup_type == BackupType.AUTO_SAVE]
            
            if len(auto_saves) > self.config.max_auto_saves:
                # Remove oldest auto-saves
                to_remove = auto_saves[self.config.max_auto_saves:]
                for backup in to_remove:
                    await self.delete_backup(backup.backup_id)
                    
        except Exception as e:
            logger.error(f"Failed to cleanup auto-saves: {e}")
    
    async def delete_backup(self, backup_id: str) -> bool:
        """Delete a backup."""
        try:
            backup_metadata = self.database.get_backup(backup_id)
            if not backup_metadata:
                return False
            
            # Delete backup file
            project_dir = self._get_project_backup_dir(backup_metadata.project_id)
            backup_file = project_dir / f"{backup_id}.backup"
            
            if backup_file.exists():
                backup_file.unlink()
            
            # Remove from database
            with self.database.get_connection() as conn:
                conn.execute("DELETE FROM backups WHERE backup_id = ?", (backup_id,))
                conn.commit()
            
            logger.info(f"Backup deleted: {backup_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete backup: {e}")
            return False
    
    def get_project_backups(self, project_id: str, limit: Optional[int] = None) -> List[BackupMetadata]:
        """Get all backups for a project."""
        return self.database.get_backups_for_project(project_id, limit)
    
    def get_backup_info(self, backup_id: str) -> Optional[BackupMetadata]:
        """Get backup information."""
        return self.database.get_backup(backup_id)
    
    async def detect_conflicts(self, project_id: str, current_snapshot: ProjectSnapshot) -> List[ConflictInfo]:
        """Detect conflicts in concurrent editing."""
        conflicts = []
        
        try:
            # Get recent backups
            recent_backups = self.database.get_backups_for_project(project_id, limit=5)
            
            for backup in recent_backups:
                if backup.session_id and backup.session_id != current_snapshot.snapshot_id:
                    # Different session - potential conflict
                    backup_snapshot = await self.restore_backup(backup.backup_id)
                    if backup_snapshot:
                        # Check for concurrent modifications
                        conflict = self._check_concurrent_conflict(current_snapshot, backup_snapshot, backup)
                        if conflict:
                            conflicts.append(conflict)
            
        except Exception as e:
            logger.error(f"Failed to detect conflicts: {e}")
        
        return conflicts
    
    def _check_concurrent_conflict(self, 
                                  current: ProjectSnapshot, 
                                  other: ProjectSnapshot,
                                  other_backup: BackupMetadata) -> Optional[ConflictInfo]:
        """Check for concurrent editing conflicts."""
        # Check if both snapshots modified the same components/nets recently
        current_time = datetime.fromisoformat(current.timestamp)
        other_time = datetime.fromisoformat(other.timestamp)
        
        # If snapshots are within a short time window, check for conflicts
        if abs((current_time - other_time).total_seconds()) < 300:  # 5 minutes
            # Simple conflict detection - check if same components were modified
            current_components = {c['component_id'] for c in current.netlist.get('components', [])}
            other_components = {c['component_id'] for c in other.netlist.get('components', [])}
            
            if current_components & other_components:  # Intersection exists
                return ConflictInfo(
                    conflict_id=str(uuid.uuid4()),
                    conflict_type=ConflictType.CONCURRENT_EDIT,
                    project_id=current.project_id,
                    conflicting_backups=[other_backup.backup_id],
                    description=f"Concurrent modifications detected with session {other_backup.session_id}",
                    auto_resolvable=True,
                    resolution_strategy="merge_latest"
                )
        
        return None
    
    async def resolve_conflict(self, conflict_id: str, resolution_strategy: str) -> bool:
        """Resolve a detected conflict."""
        try:
            # Implementation would depend on specific conflict resolution strategies
            # For now, just mark as resolved
            with self.database.get_connection() as conn:
                conn.execute("""
                    UPDATE conflicts 
                    SET resolved_at = ?, resolution_strategy = ?
                    WHERE conflict_id = ?
                """, (datetime.now().isoformat(), resolution_strategy, conflict_id))
                conn.commit()
            
            logger.info(f"Conflict resolved: {conflict_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to resolve conflict: {e}")
            return False
    
    async def create_branch(self, project_id: str, branch_name: str, from_backup_id: str) -> Optional[str]:
        """Create a new branch from a backup."""
        try:
            # Restore the backup to create branch point
            snapshot = await self.restore_backup(from_backup_id)
            if not snapshot:
                return None
            
            # Create new snapshot with branch info
            branch_snapshot = ProjectSnapshot(
                snapshot_id=str(uuid.uuid4()),
                project_id=project_id,
                timestamp=datetime.now().isoformat(),
                netlist=snapshot.netlist,
                routing_results=snapshot.routing_results,
                component_positions=snapshot.component_positions,
                layer_settings=snapshot.layer_settings,
                design_rules=snapshot.design_rules,
                user_preferences=snapshot.user_preferences,
                metadata={
                    **(snapshot.metadata or {}),
                    'branch': branch_name,
                    'branch_point': from_backup_id
                }
            )
            
            # Create branch backup
            backup_metadata = await self.create_backup(
                snapshot=branch_snapshot,
                backup_type=BackupType.BRANCH,
                description=f"Branch created: {branch_name}",
                branch_name=branch_name,
                tags=[f"branch:{branch_name}"]
            )
            
            if backup_metadata:
                logger.info(f"Branch created: {branch_name} from {from_backup_id}")
                return backup_metadata.backup_id
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to create branch: {e}")
            return None
    
    async def cleanup_old_backups(self) -> Dict[str, int]:
        """Clean up old backups based on retention policy."""
        try:
            # Clean up auto-saves
            auto_save_deleted = self.database.cleanup_old_backups(self.config.backup_retention_days)
            
            # Clean up backup files that no longer have database entries
            file_cleaned = 0
            for project_dir in self.backup_root.iterdir():
                if project_dir.is_dir():
                    for backup_file in project_dir.glob("*.backup"):
                        backup_id = backup_file.stem
                        if not self.database.get_backup(backup_id):
                            backup_file.unlink()
                            file_cleaned += 1
            
            logger.info(f"Cleanup completed: {auto_save_deleted} auto-saves, {file_cleaned} orphaned files")
            return {
                "auto_saves_deleted": auto_save_deleted,
                "orphaned_files_deleted": file_cleaned
            }
            
        except Exception as e:
            logger.error(f"Failed to cleanup old backups: {e}")
            return {"auto_saves_deleted": 0, "orphaned_files_deleted": 0}
    
    async def get_project_statistics(self, project_id: str) -> Dict[str, Any]:
        """Get backup statistics for a project."""
        try:
            backups = self.database.get_backups_for_project(project_id)
            
            total_size = sum(b.file_size for b in backups)
            compressed_size = sum(b.compressed_size for b in backups)
            
            by_type = {}
            for backup in backups:
                backup_type = backup.backup_type
                if backup_type not in by_type:
                    by_type[backup_type] = 0
                by_type[backup_type] += 1
            
            return {
                "total_backups": len(backups),
                "total_size_bytes": total_size,
                "compressed_size_bytes": compressed_size,
                "compression_ratio": compressed_size / total_size if total_size > 0 else 0,
                "backups_by_type": by_type,
                "latest_backup": backups[0].created_at if backups else None,
                "auto_save_active": self.auto_save_active.get(project_id, False)
            }
            
        except Exception as e:
            logger.error(f"Failed to get project statistics: {e}")
            return {}


# Global backup service instance
_backup_service = None


def get_backup_service(config: Optional[BackupConfig] = None) -> BackupService:
    """Get the global backup service instance."""
    global _backup_service
    if _backup_service is None:
        _backup_service = BackupService(config)
    return _backup_service


def set_backup_service(service: BackupService):
    """Set the global backup service instance."""
    global _backup_service
    _backup_service = service


# Utility functions for easy integration
async def create_project_backup(project_id: str, 
                               netlist: Dict[str, Any],
                               description: Optional[str] = None,
                               user_id: Optional[str] = None) -> Optional[str]:
    """Create a backup for a project."""
    service = get_backup_service()
    
    snapshot = ProjectSnapshot(
        snapshot_id=str(uuid.uuid4()),
        project_id=project_id,
        timestamp=datetime.now().isoformat(),
        netlist=netlist
    )
    
    backup_metadata = await service.create_backup(
        snapshot=snapshot,
        backup_type=BackupType.MANUAL,
        description=description,
        created_by=user_id
    )
    
    return backup_metadata.backup_id if backup_metadata else None


async def restore_project_backup(backup_id: str) -> Optional[Dict[str, Any]]:
    """Restore a project backup."""
    service = get_backup_service()
    snapshot = await service.restore_backup(backup_id)
    
    return snapshot.netlist if snapshot else None


# Export key classes and functions
__all__ = [
    'BackupService',
    'BackupConfig',
    'BackupMetadata',
    'ProjectSnapshot',
    'ConflictInfo',
    'BackupType',
    'BackupStatus',
    'ConflictType',
    'get_backup_service',
    'set_backup_service',
    'create_project_backup',
    'restore_project_backup'
]