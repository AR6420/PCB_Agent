"""
Export Manager Service

Manages all generated file exports including S-expression files, KiCad schematics,
batch exports, file cleanup, and download link management with expiration.
"""

import os
import uuid
import tempfile
import shutil
import zipfile
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any, Union, BinaryIO
from pathlib import Path
import logging
from dataclasses import dataclass, asdict
from enum import Enum
import json
import time
from concurrent.futures import ThreadPoolExecutor
import hashlib

from app.utils.kicad_templates import SExpressionValidator, format_sexpression_content
from app.models.bom import BOMComponent
from app.models.sexpression import KiCadSchematic, SchematicMetadata

logger = logging.getLogger(__name__)


class ExportFormat(Enum):
    """Supported export formats."""
    S_EXPRESSION_TXT = "s_expression_txt"
    KICAD_SCHEMATIC = "kicad_sch"
    JSON_REPORT = "json"
    CSV_BOM = "csv"
    EXCEL_BOM = "xlsx"
    ZIP_BUNDLE = "zip"


class ExportStatus(Enum):
    """Export job status."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    EXPIRED = "expired"


@dataclass
class ExportConfig:
    """Export configuration settings."""
    format: ExportFormat
    filename: str
    include_metadata: bool = True
    include_validation: bool = True
    compression_level: int = 6
    file_extension: Optional[str] = None
    custom_template: Optional[str] = None
    
    def __post_init__(self):
        if not self.file_extension:
            extension_map = {
                ExportFormat.S_EXPRESSION_TXT: ".txt",
                ExportFormat.KICAD_SCHEMATIC: ".kicad_sch",
                ExportFormat.JSON_REPORT: ".json",
                ExportFormat.CSV_BOM: ".csv",
                ExportFormat.EXCEL_BOM: ".xlsx",
                ExportFormat.ZIP_BUNDLE: ".zip"
            }
            self.file_extension = extension_map.get(self.format, ".txt")


@dataclass
class ExportJob:
    """Export job tracking."""
    job_id: str
    config: ExportConfig
    status: ExportStatus
    created_at: datetime
    expires_at: datetime
    file_path: Optional[str] = None
    file_size: Optional[int] = None
    download_count: int = 0
    max_downloads: int = 10
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
    
    @property
    def is_expired(self) -> bool:
        return datetime.now() > self.expires_at
    
    @property
    def is_download_limit_reached(self) -> bool:
        return self.download_count >= self.max_downloads
    
    @property
    def is_available(self) -> bool:
        return (self.status == ExportStatus.COMPLETED and 
                not self.is_expired and 
                not self.is_download_limit_reached and
                self.file_path and 
                os.path.exists(self.file_path))


@dataclass
class ExportResult:
    """Export operation result."""
    success: bool
    job_id: Optional[str] = None
    file_path: Optional[str] = None
    download_url: Optional[str] = None
    file_size: Optional[int] = None
    expires_at: Optional[datetime] = None
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class FileManager:
    """Manages temporary file storage and cleanup."""
    
    def __init__(self, base_dir: str = None, max_storage_mb: int = 500):
        self.base_dir = Path(base_dir) if base_dir else Path(tempfile.gettempdir()) / "pcb_exports"
        self.max_storage_bytes = max_storage_mb * 1024 * 1024
        self.base_dir.mkdir(exist_ok=True, parents=True)
        
    def create_temp_file(self, content: Union[str, bytes], suffix: str = ".txt") -> str:
        """Create temporary file with content."""
        temp_file = tempfile.NamedTemporaryFile(
            delete=False,
            suffix=suffix,
            dir=self.base_dir
        )
        
        try:
            if isinstance(content, str):
                temp_file.write(content.encode('utf-8'))
            else:
                temp_file.write(content)
            temp_file.flush()
            return temp_file.name
        finally:
            temp_file.close()
    
    def create_zip_archive(self, files: Dict[str, Union[str, bytes]], 
                          archive_name: str = None) -> str:
        """Create ZIP archive from multiple files."""
        if not archive_name:
            archive_name = f"export_{int(time.time())}.zip"
        
        archive_path = self.base_dir / archive_name
        
        with zipfile.ZipFile(archive_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for filename, content in files.items():
                if isinstance(content, str):
                    zipf.writestr(filename, content.encode('utf-8'))
                else:
                    zipf.writestr(filename, content)
        
        return str(archive_path)
    
    def get_file_size(self, file_path: str) -> int:
        """Get file size in bytes."""
        try:
            return os.path.getsize(file_path)
        except OSError:
            return 0
    
    def get_total_storage_usage(self) -> int:
        """Get total storage usage in bytes."""
        total = 0
        try:
            for file_path in self.base_dir.rglob("*"):
                if file_path.is_file():
                    total += file_path.stat().st_size
        except OSError:
            pass
        return total
    
    def cleanup_expired_files(self, jobs: Dict[str, ExportJob]):
        """Clean up expired and invalid files."""
        current_time = datetime.now()
        cleaned_count = 0
        
        for job in jobs.values():
            if (job.is_expired or job.status == ExportStatus.FAILED) and job.file_path:
                try:
                    if os.path.exists(job.file_path):
                        os.unlink(job.file_path)
                        cleaned_count += 1
                        logger.info(f"Cleaned up expired file: {job.file_path}")
                except OSError as e:
                    logger.warning(f"Failed to clean up file {job.file_path}: {e}")
        
        # Clean up orphaned files
        try:
            valid_paths = {job.file_path for job in jobs.values() if job.file_path}
            for file_path in self.base_dir.rglob("*"):
                if (file_path.is_file() and 
                    str(file_path) not in valid_paths and
                    current_time - datetime.fromtimestamp(file_path.stat().st_mtime) > timedelta(hours=24)):
                    file_path.unlink()
                    cleaned_count += 1
                    logger.info(f"Cleaned up orphaned file: {file_path}")
        except OSError as e:
            logger.warning(f"Error during orphaned file cleanup: {e}")
        
        return cleaned_count
    
    def ensure_storage_limit(self):
        """Ensure storage usage is within limits."""
        current_usage = self.get_total_storage_usage()
        if current_usage > self.max_storage_bytes:
            # Clean up oldest files
            files_with_time = []
            try:
                for file_path in self.base_dir.rglob("*"):
                    if file_path.is_file():
                        files_with_time.append((file_path.stat().st_mtime, file_path))
            except OSError:
                return
            
            # Sort by modification time (oldest first)
            files_with_time.sort()
            
            bytes_to_free = current_usage - (self.max_storage_bytes * 0.8)  # Free to 80% capacity
            freed_bytes = 0
            
            for mtime, file_path in files_with_time:
                if freed_bytes >= bytes_to_free:
                    break
                try:
                    file_size = file_path.stat().st_size
                    file_path.unlink()
                    freed_bytes += file_size
                    logger.info(f"Freed {file_size} bytes by deleting {file_path}")
                except OSError:
                    continue


class SExpressionExporter:
    """Handles S-expression format exports."""
    
    @staticmethod
    def export_to_txt(content: str, metadata: Dict[str, Any] = None) -> str:
        """Export S-expression to .txt format."""
        header = f"""# KiCad S-Expression Export
# Generated: {datetime.now().isoformat()}
# Format: S-Expression Text File
"""
        
        if metadata:
            header += f"# Metadata: {json.dumps(metadata, indent=2)}\n"
        
        header += "\n"
        
        # Validate and format content
        is_valid, errors = SExpressionValidator.validate_syntax(content)
        if not is_valid:
            logger.warning(f"S-expression validation errors: {errors}")
        
        formatted_content = format_sexpression_content(content)
        return header + formatted_content
    
    @staticmethod
    def export_to_kicad_sch(content: str, metadata: Dict[str, Any] = None) -> str:
        """Export S-expression to .kicad_sch format."""
        # Ensure proper KiCad schematic format
        if not content.strip().startswith("(kicad_sch"):
            # Wrap content in kicad_sch if not already wrapped
            formatted_content = f"""(kicad_sch (version 20230121) (generator pcb_agent)
  
  {content.strip()}
  
)"""
        else:
            formatted_content = format_sexpression_content(content)
        
        # Add metadata as comments if provided
        if metadata:
            comment_header = f"""(comment 1 "Generated by PCB Agent")
  (comment 2 "Created: {datetime.now().isoformat()}")
"""
            if "component_count" in metadata:
                comment_header += f'  (comment 3 "Components: {metadata["component_count"]}")\n'
            
            # Insert comments after the opening
            lines = formatted_content.split('\n')
            if len(lines) > 1:
                lines.insert(1, comment_header)
                formatted_content = '\n'.join(lines)
        
        return formatted_content


class ReportGenerator:
    """Generates various report formats."""
    
    @staticmethod
    def generate_json_report(components: List[BOMComponent], 
                           s_expression: str,
                           validation_results: Dict[str, Any] = None) -> str:
        """Generate comprehensive JSON report."""
        report = {
            "export_info": {
                "generated_at": datetime.now().isoformat(),
                "generator": "PCB Agent - BOM to S-Expression Converter",
                "version": "1.0"
            },
            "summary": {
                "total_components": len(components),
                "component_types": {},
                "footprint_types": {},
                "manufacturer_summary": {}
            },
            "components": [],
            "s_expression_info": {
                "length": len(s_expression),
                "line_count": len(s_expression.split('\n')),
                "valid": True
            }
        }
        
        # Process components
        for comp in components:
            comp_dict = asdict(comp)
            report["components"].append(comp_dict)
            
            # Update summary statistics
            comp_type = comp.component_type or "unknown"
            report["summary"]["component_types"][comp_type] = (
                report["summary"]["component_types"].get(comp_type, 0) + 1
            )
            
            if comp.footprint:
                footprint_family = comp.footprint.split('_')[0] if '_' in comp.footprint else comp.footprint
                report["summary"]["footprint_types"][footprint_family] = (
                    report["summary"]["footprint_types"].get(footprint_family, 0) + 1
                )
            
            if comp.manufacturer:
                report["summary"]["manufacturer_summary"][comp.manufacturer] = (
                    report["summary"]["manufacturer_summary"].get(comp.manufacturer, 0) + 1
                )
        
        # Add validation results if provided
        if validation_results:
            report["validation"] = validation_results
        
        # Validate S-expression
        is_valid, errors = SExpressionValidator.validate_syntax(s_expression)
        report["s_expression_info"]["valid"] = is_valid
        if errors:
            report["s_expression_info"]["validation_errors"] = errors
        
        return json.dumps(report, indent=2, default=str)
    
    @staticmethod
    def generate_csv_bom(components: List[BOMComponent]) -> str:
        """Generate CSV BOM report."""
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        headers = [
            "Reference", "Value", "Footprint", "Quantity", "Manufacturer", 
            "MPN", "Description", "Component Type", "Datasheet"
        ]
        writer.writerow(headers)
        
        # Write component data
        for comp in components:
            row = [
                comp.reference or "",
                comp.value or "",
                comp.footprint or "",
                comp.quantity or 1,
                comp.manufacturer or "",
                comp.part_number or "",
                comp.description or "",
                comp.component_type or "",
                comp.datasheet or ""
            ]
            writer.writerow(row)
        
        return output.getvalue()


class ExportManager:
    """Main export manager service."""
    
    def __init__(self, base_dir: str = None, cleanup_interval_hours: int = 6):
        self.file_manager = FileManager(base_dir)
        self.jobs: Dict[str, ExportJob] = {}
        self.executor = ThreadPoolExecutor(max_workers=4)
        self.cleanup_interval = cleanup_interval_hours
        self.last_cleanup = datetime.now()
        
        # Start background cleanup task
        asyncio.create_task(self._periodic_cleanup())
    
    async def _periodic_cleanup(self):
        """Periodic cleanup of expired files."""
        while True:
            try:
                await asyncio.sleep(self.cleanup_interval * 3600)  # Convert hours to seconds
                await self.cleanup_expired_files()
            except Exception as e:
                logger.error(f"Error in periodic cleanup: {e}")
    
    def generate_job_id(self) -> str:
        """Generate unique job ID."""
        return str(uuid.uuid4())
    
    def calculate_content_hash(self, content: str) -> str:
        """Calculate content hash for deduplication."""
        return hashlib.sha256(content.encode('utf-8')).hexdigest()[:16]
    
    async def export_s_expression_txt(self, content: str, filename: str = None,
                                    metadata: Dict[str, Any] = None) -> ExportResult:
        """Export S-expression as .txt file."""
        config = ExportConfig(
            format=ExportFormat.S_EXPRESSION_TXT,
            filename=filename or f"s_expression_{int(time.time())}.txt"
        )
        return await self._create_export_job(content, config, metadata)
    
    async def export_kicad_schematic(self, content: str, filename: str = None,
                                   metadata: Dict[str, Any] = None) -> ExportResult:
        """Export as KiCad .kicad_sch file."""
        config = ExportConfig(
            format=ExportFormat.KICAD_SCHEMATIC,
            filename=filename or f"schematic_{int(time.time())}.kicad_sch"
        )
        return await self._create_export_job(content, config, metadata)
    
    async def export_json_report(self, components: List[BOMComponent], 
                                s_expression: str,
                                validation_results: Dict[str, Any] = None,
                                filename: str = None) -> ExportResult:
        """Export comprehensive JSON report."""
        content = ReportGenerator.generate_json_report(
            components, s_expression, validation_results
        )
        
        config = ExportConfig(
            format=ExportFormat.JSON_REPORT,
            filename=filename or f"bom_report_{int(time.time())}.json"
        )
        
        metadata = {
            "component_count": len(components),
            "report_type": "comprehensive_bom_analysis"
        }
        
        return await self._create_export_job(content, config, metadata)
    
    async def export_csv_bom(self, components: List[BOMComponent],
                           filename: str = None) -> ExportResult:
        """Export BOM as CSV."""
        content = ReportGenerator.generate_csv_bom(components)
        
        config = ExportConfig(
            format=ExportFormat.CSV_BOM,
            filename=filename or f"bom_{int(time.time())}.csv"
        )
        
        metadata = {"component_count": len(components)}
        return await self._create_export_job(content, config, metadata)
    
    async def export_batch_bundle(self, components: List[BOMComponent],
                                 s_expression: str,
                                 include_formats: List[ExportFormat] = None,
                                 bundle_name: str = None) -> ExportResult:
        """Export multiple formats as ZIP bundle."""
        if include_formats is None:
            include_formats = [
                ExportFormat.S_EXPRESSION_TXT,
                ExportFormat.KICAD_SCHEMATIC,
                ExportFormat.JSON_REPORT,
                ExportFormat.CSV_BOM
            ]
        
        files_to_bundle = {}
        
        for format_type in include_formats:
            try:
                if format_type == ExportFormat.S_EXPRESSION_TXT:
                    content = SExpressionExporter.export_to_txt(s_expression)
                    files_to_bundle["s_expression.txt"] = content
                
                elif format_type == ExportFormat.KICAD_SCHEMATIC:
                    content = SExpressionExporter.export_to_kicad_sch(s_expression)
                    files_to_bundle["schematic.kicad_sch"] = content
                
                elif format_type == ExportFormat.JSON_REPORT:
                    content = ReportGenerator.generate_json_report(components, s_expression)
                    files_to_bundle["report.json"] = content
                
                elif format_type == ExportFormat.CSV_BOM:
                    content = ReportGenerator.generate_csv_bom(components)
                    files_to_bundle["bom.csv"] = content
                    
            except Exception as e:
                logger.error(f"Failed to generate {format_type}: {e}")
                continue
        
        if not files_to_bundle:
            return ExportResult(
                success=False,
                error_message="No files could be generated for bundle"
            )
        
        # Create ZIP archive
        bundle_filename = bundle_name or f"pcb_export_bundle_{int(time.time())}.zip"
        archive_path = self.file_manager.create_zip_archive(files_to_bundle, bundle_filename)
        
        # Create job
        job_id = self.generate_job_id()
        config = ExportConfig(
            format=ExportFormat.ZIP_BUNDLE,
            filename=bundle_filename
        )
        
        job = ExportJob(
            job_id=job_id,
            config=config,
            status=ExportStatus.COMPLETED,
            created_at=datetime.now(),
            expires_at=datetime.now() + timedelta(hours=24),
            file_path=archive_path,
            file_size=self.file_manager.get_file_size(archive_path),
            metadata={
                "component_count": len(components),
                "included_formats": [f.value for f in include_formats],
                "file_count": len(files_to_bundle)
            }
        )
        
        self.jobs[job_id] = job
        
        return ExportResult(
            success=True,
            job_id=job_id,
            file_path=archive_path,
            download_url=f"/api/v1/exports/{job_id}/download",
            file_size=job.file_size,
            expires_at=job.expires_at,
            metadata=job.metadata
        )
    
    async def _create_export_job(self, content: str, config: ExportConfig,
                               metadata: Dict[str, Any] = None) -> ExportResult:
        """Create export job with content processing."""
        job_id = self.generate_job_id()
        
        try:
            # Check for storage limits
            self.file_manager.ensure_storage_limit()
            
            # Process content based on format
            if config.format == ExportFormat.S_EXPRESSION_TXT:
                processed_content = SExpressionExporter.export_to_txt(content, metadata)
            elif config.format == ExportFormat.KICAD_SCHEMATIC:
                processed_content = SExpressionExporter.export_to_kicad_sch(content, metadata)
            else:
                processed_content = content
            
            # Create file
            file_path = self.file_manager.create_temp_file(
                processed_content, 
                config.file_extension
            )
            
            # Create job
            job = ExportJob(
                job_id=job_id,
                config=config,
                status=ExportStatus.COMPLETED,
                created_at=datetime.now(),
                expires_at=datetime.now() + timedelta(hours=24),
                file_path=file_path,
                file_size=self.file_manager.get_file_size(file_path),
                metadata=metadata or {}
            )
            
            self.jobs[job_id] = job
            
            return ExportResult(
                success=True,
                job_id=job_id,
                file_path=file_path,
                download_url=f"/api/v1/exports/{job_id}/download",
                file_size=job.file_size,
                expires_at=job.expires_at,
                metadata=job.metadata
            )
            
        except Exception as e:
            logger.error(f"Export job creation failed: {e}")
            
            # Create failed job for tracking
            job = ExportJob(
                job_id=job_id,
                config=config,
                status=ExportStatus.FAILED,
                created_at=datetime.now(),
                expires_at=datetime.now() + timedelta(hours=1),
                error_message=str(e),
                metadata=metadata or {}
            )
            
            self.jobs[job_id] = job
            
            return ExportResult(
                success=False,
                job_id=job_id,
                error_message=str(e)
            )
    
    def get_job_status(self, job_id: str) -> Optional[Dict[str, Any]]:
        """Get job status and details."""
        job = self.jobs.get(job_id)
        if not job:
            return None
        
        return {
            "job_id": job.job_id,
            "status": job.status.value,
            "created_at": job.created_at.isoformat(),
            "expires_at": job.expires_at.isoformat(),
            "file_size": job.file_size,
            "download_count": job.download_count,
            "max_downloads": job.max_downloads,
            "is_available": job.is_available,
            "error_message": job.error_message,
            "metadata": job.metadata
        }
    
    def get_download_info(self, job_id: str) -> Optional[Tuple[str, str, int]]:
        """Get download file path, filename, and size."""
        job = self.jobs.get(job_id)
        if not job or not job.is_available:
            return None
        
        # Increment download count
        job.download_count += 1
        
        return job.file_path, job.config.filename, job.file_size
    
    def list_active_jobs(self, limit: int = 50) -> List[Dict[str, Any]]:
        """List active export jobs."""
        active_jobs = []
        
        for job in sorted(self.jobs.values(), key=lambda j: j.created_at, reverse=True):
            if len(active_jobs) >= limit:
                break
            
            if job.status != ExportStatus.EXPIRED:
                active_jobs.append({
                    "job_id": job.job_id,
                    "filename": job.config.filename,
                    "format": job.config.format.value,
                    "status": job.status.value,
                    "created_at": job.created_at.isoformat(),
                    "expires_at": job.expires_at.isoformat(),
                    "file_size": job.file_size,
                    "download_count": job.download_count,
                    "is_available": job.is_available
                })
        
        return active_jobs
    
    async def cleanup_expired_files(self) -> Dict[str, int]:
        """Clean up expired files and jobs."""
        loop = asyncio.get_event_loop()
        
        # Run cleanup in thread pool to avoid blocking
        def _cleanup():
            cleaned_files = self.file_manager.cleanup_expired_files(self.jobs)
            
            # Remove expired jobs
            expired_jobs = []
            for job_id, job in list(self.jobs.items()):
                if job.is_expired or job.status == ExportStatus.FAILED:
                    expired_jobs.append(job_id)
            
            for job_id in expired_jobs:
                del self.jobs[job_id]
            
            return {
                "cleaned_files": cleaned_files,
                "removed_jobs": len(expired_jobs),
                "active_jobs": len(self.jobs)
            }
        
        result = await loop.run_in_executor(self.executor, _cleanup)
        self.last_cleanup = datetime.now()
        
        logger.info(f"Cleanup completed: {result}")
        return result
    
    def get_storage_stats(self) -> Dict[str, Any]:
        """Get storage usage statistics."""
        total_usage = self.file_manager.get_total_storage_usage()
        max_storage = self.file_manager.max_storage_bytes
        
        return {
            "total_usage_bytes": total_usage,
            "total_usage_mb": round(total_usage / (1024 * 1024), 2),
            "max_storage_mb": round(max_storage / (1024 * 1024), 2),
            "usage_percentage": round((total_usage / max_storage) * 100, 2),
            "active_jobs": len(self.jobs),
            "last_cleanup": self.last_cleanup.isoformat()
        }


# Global export manager instance
_export_manager: Optional[ExportManager] = None


def get_export_manager() -> ExportManager:
    """Get the global export manager instance."""
    global _export_manager
    if _export_manager is None:
        _export_manager = ExportManager()
    return _export_manager