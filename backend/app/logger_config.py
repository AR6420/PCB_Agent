"""
Comprehensive logging configuration for PCB Agent backend.
Logs all requests, errors, file uploads, processing steps, and responses.
Helps identify exactly where BOM processing is failing.
"""

import logging
import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict
import json

class ColoredFormatter(logging.Formatter):
    """Colored log formatter for console output."""
    
    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',    # Cyan
        'INFO': '\033[32m',     # Green
        'WARNING': '\033[33m',  # Yellow
        'ERROR': '\033[31m',    # Red
        'CRITICAL': '\033[35m', # Magenta
        'RESET': '\033[0m'      # Reset
    }
    
    def format(self, record):
        # Add color
        color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        reset = self.COLORS['RESET']
        
        # Format the message
        formatted = super().format(record)
        return f"{color}{formatted}{reset}"

class RequestLogger:
    """Request logging utility."""
    
    def __init__(self, logger_name: str = "pcb_agent"):
        self.logger = logging.getLogger(logger_name)
    
    def log_request(self, method: str, url: str, headers: Dict[str, Any] = None, 
                   body: Any = None, client_ip: str = None):
        """Log incoming request."""
        self.logger.info(f"REQUEST: {method} {url}")
        if client_ip:
            self.logger.info(f"  Client IP: {client_ip}")
        if headers:
            filtered_headers = {k: v for k, v in headers.items() 
                              if k.lower() not in ['authorization', 'cookie']}
            self.logger.debug(f"  Headers: {filtered_headers}")
        if body and method in ['POST', 'PUT', 'PATCH']:
            if isinstance(body, dict):
                self.logger.debug(f"  Body: {json.dumps(body, indent=2)}")
            else:
                self.logger.debug(f"  Body type: {type(body)}")
    
    def log_response(self, status_code: int, response_data: Any = None, 
                    processing_time: float = None):
        """Log outgoing response."""
        self.logger.info(f"RESPONSE: {status_code}")
        if processing_time:
            self.logger.info(f"  Processing time: {processing_time:.3f}s")
        if response_data and isinstance(response_data, dict):
            # Log key response fields
            if 'success' in response_data:
                self.logger.info(f"  Success: {response_data['success']}")
            if 'message' in response_data:
                self.logger.info(f"  Message: {response_data['message']}")
            if 'total_components' in response_data:
                self.logger.info(f"  Components: {response_data['total_components']}")
    
    def log_file_upload(self, filename: str, file_size: int, file_type: str):
        """Log file upload details."""
        self.logger.info(f"FILE UPLOAD: {filename}")
        self.logger.info(f"  Size: {file_size} bytes ({file_size/1024:.1f} KB)")
        self.logger.info(f"  Type: {file_type}")
    
    def log_parsing_start(self, filename: str, parser_type: str):
        """Log start of parsing process."""
        self.logger.info(f"PARSING START: {filename} with {parser_type}")
    
    def log_parsing_result(self, filename: str, success: bool, components_found: int, 
                          errors: list = None, warnings: list = None):
        """Log parsing results."""
        status = "SUCCESS" if success else "FAILED"
        self.logger.info(f"PARSING {status}: {filename}")
        self.logger.info(f"  Components found: {components_found}")
        
        if errors:
            for error in errors:
                self.logger.error(f"  Parse Error: {error}")
        
        if warnings:
            for warning in warnings:
                self.logger.warning(f"  Parse Warning: {warning}")
    
    def log_sexp_generation(self, components_count: int, success: bool, 
                           schematic_size: int = None, warnings: list = None):
        """Log S-expression generation."""
        status = "SUCCESS" if success else "FAILED"
        self.logger.info(f"S-EXPRESSION {status}")
        self.logger.info(f"  Input components: {components_count}")
        if schematic_size:
            self.logger.info(f"  Schematic size: {schematic_size} characters")
        
        if warnings:
            for warning in warnings:
                self.logger.warning(f"  Generation Warning: {warning}")
    
    def log_error(self, error: Exception, context: str = None):
        """Log error with context."""
        if context:
            self.logger.error(f"ERROR in {context}: {str(error)}")
        else:
            self.logger.error(f"ERROR: {str(error)}")
        
        # Log traceback in debug mode
        import traceback
        self.logger.debug(f"Traceback: {traceback.format_exc()}")

def setup_logging(log_level: str = "INFO", log_to_file: bool = True, 
                 log_dir: str = None) -> RequestLogger:
    """
    Setup comprehensive logging for PCB Agent backend.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_to_file: Whether to log to files
        log_dir: Directory for log files (defaults to backend/logs)
    
    Returns:
        RequestLogger instance
    """
    # Create log directory
    if log_dir is None:
        log_dir = Path(__file__).parent.parent / "logs"
    
    log_dir = Path(log_dir)
    log_dir.mkdir(exist_ok=True)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Console handler with colors
    console_handler = logging.StreamHandler(sys.stdout)
    console_formatter = ColoredFormatter(
        '%(asctime)s | %(levelname)-8s | %(name)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(console_formatter)
    console_handler.setLevel(getattr(logging, log_level.upper()))
    root_logger.addHandler(console_handler)
    
    if log_to_file:
        # File handler for all logs
        today = datetime.now().strftime('%Y-%m-%d')
        all_logs_file = log_dir / f"pcb_agent_{today}.log"
        
        file_handler = logging.FileHandler(all_logs_file)
        file_formatter = logging.Formatter(
            '%(asctime)s | %(levelname)-8s | %(name)s | %(funcName)s:%(lineno)d | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(file_formatter)
        file_handler.setLevel(logging.DEBUG)  # File gets all logs
        root_logger.addHandler(file_handler)
        
        # Error handler for errors only
        error_logs_file = log_dir / f"pcb_agent_errors_{today}.log"
        
        error_handler = logging.FileHandler(error_logs_file)
        error_handler.setFormatter(file_formatter)
        error_handler.setLevel(logging.ERROR)
        root_logger.addHandler(error_handler)
    
    # Configure specific loggers
    
    # FastAPI/Uvicorn loggers
    uvicorn_logger = logging.getLogger("uvicorn")
    uvicorn_logger.setLevel(logging.INFO)
    
    uvicorn_access_logger = logging.getLogger("uvicorn.access")
    uvicorn_access_logger.setLevel(logging.INFO)
    
    # PCB Agent logger
    pcb_logger = logging.getLogger("pcb_agent")
    pcb_logger.setLevel(getattr(logging, log_level.upper()))
    
    # Log startup
    pcb_logger.info("=" * 60)
    pcb_logger.info("PCB Agent Backend Logging Initialized")
    pcb_logger.info(f"Log Level: {log_level.upper()}")
    pcb_logger.info(f"Log to File: {log_to_file}")
    if log_to_file:
        pcb_logger.info(f"Log Directory: {log_dir}")
    pcb_logger.info("=" * 60)
    
    return RequestLogger("pcb_agent")

def log_system_info():
    """Log system information for debugging."""
    logger = logging.getLogger("pcb_agent")
    
    logger.info("System Information:")
    logger.info(f"  Python: {sys.version}")
    logger.info(f"  Platform: {sys.platform}")
    logger.info(f"  Working Directory: {os.getcwd()}")
    
    # Check dependencies
    deps = {
        "pandas": None,
        "fastapi": None,
        "uvicorn": None,
        "openpyxl": None
    }
    
    for dep in deps:
        try:
            module = __import__(dep)
            deps[dep] = getattr(module, '__version__', 'unknown')
        except ImportError:
            deps[dep] = "NOT INSTALLED"
    
    logger.info("Dependencies:")
    for dep, version in deps.items():
        logger.info(f"  {dep}: {version}")

class MiddlewareLogger:
    """Middleware for logging FastAPI requests/responses."""
    
    def __init__(self, request_logger: RequestLogger):
        self.request_logger = request_logger
    
    async def __call__(self, request, call_next):
        """Process request and log details."""
        import time
        from fastapi import Request
        
        start_time = time.time()
        
        # Log request
        client_ip = request.client.host if request.client else "unknown"
        self.request_logger.log_request(
            method=request.method,
            url=str(request.url),
            client_ip=client_ip,
            headers=dict(request.headers)
        )
        
        # Process request
        try:
            response = await call_next(request)
            processing_time = time.time() - start_time
            
            # Log response
            self.request_logger.log_response(
                status_code=response.status_code,
                processing_time=processing_time
            )
            
            return response
            
        except Exception as e:
            processing_time = time.time() - start_time
            self.request_logger.log_error(e, f"Request processing ({processing_time:.3f}s)")
            raise

def create_file_logger(name: str) -> logging.Logger:
    """Create a specific file logger."""
    logger = logging.getLogger(name)
    return logger

# Global request logger instance
_request_logger = None

def get_request_logger() -> RequestLogger:
    """Get global request logger instance."""
    global _request_logger
    if _request_logger is None:
        _request_logger = setup_logging()
    return _request_logger

# Convenience functions
def log_info(message: str):
    """Log info message."""
    get_request_logger().logger.info(message)

def log_error(message: str, error: Exception = None):
    """Log error message."""
    if error:
        get_request_logger().log_error(error, message)
    else:
        get_request_logger().logger.error(message)

def log_debug(message: str):
    """Log debug message."""
    get_request_logger().logger.debug(message)

def log_warning(message: str):
    """Log warning message."""
    get_request_logger().logger.warning(message)

if __name__ == "__main__":
    # Test logging setup
    request_logger = setup_logging("DEBUG", True)
    log_system_info()
    
    # Test logging functions
    request_logger.log_request("GET", "/test", {"user-agent": "test"})
    request_logger.log_file_upload("test.xlsx", 1024, "excel")
    request_logger.log_parsing_start("test.xlsx", "excel_parser")
    request_logger.log_parsing_result("test.xlsx", True, 5, [], ["Missing footprints"])
    request_logger.log_sexp_generation(5, True, 2048)
    
    print("Logging test completed. Check logs directory for output.")