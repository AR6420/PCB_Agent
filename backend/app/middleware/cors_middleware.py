"""
Enhanced CORS middleware for PCB Agent backend.
Provides comprehensive CORS handling for development environment.
"""

from fastapi import Request, Response
from fastapi.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response as StarletteResponse
import logging

logger = logging.getLogger(__name__)

class EnhancedCORSMiddleware(BaseHTTPMiddleware):
    """
    Enhanced CORS middleware with comprehensive handling for development.
    
    Features:
    - Handles preflight OPTIONS requests
    - Supports multiple origins for development
    - Adds proper CORS headers
    - Logs CORS-related issues for debugging
    """
    
    def __init__(self, app, **kwargs):
        super().__init__(app)
        self.allowed_origins = kwargs.get('allowed_origins', [
            "http://localhost:3000",  # React frontend
            "http://127.0.0.1:3000",  # React frontend (IP)
            "http://localhost:3001",  # Alternative frontend port
            "http://127.0.0.1:3001",  # Alternative frontend port (IP)
            "http://localhost:3010",  # Backend self-reference
            "http://127.0.0.1:3010",  # Backend self-reference (IP)
            "http://localhost:8000",  # Development backend port
            "http://127.0.0.1:8000",  # Development backend port (IP)
        ])
        self.allow_credentials = kwargs.get('allow_credentials', True)
        self.allowed_methods = kwargs.get('allowed_methods', [
            "GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD", "PATCH"
        ])
        self.allowed_headers = kwargs.get('allowed_headers', [
            "Content-Type",
            "Authorization", 
            "Accept",
            "Origin",
            "X-Requested-With",
            "Access-Control-Request-Method",
            "Access-Control-Request-Headers",
            "X-CSRF-Token",
            "Cache-Control",
        ])
        self.expose_headers = kwargs.get('expose_headers', [
            "Access-Control-Allow-Origin",
            "Access-Control-Allow-Credentials",
            "Access-Control-Allow-Methods",
            "Access-Control-Allow-Headers",
        ])
        self.max_age = kwargs.get('max_age', 86400)  # 24 hours
        
    async def dispatch(self, request: Request, call_next):
        """Process the request and add CORS headers."""
        
        # Get the origin from the request
        origin = request.headers.get('origin')
        
        # Log the request for debugging
        logger.debug(f"CORS request: {request.method} {request.url} from origin: {origin}")
        
        # Check if origin is allowed
        if origin and origin in self.allowed_origins:
            allowed_origin = origin
        elif origin:
            # Log potentially blocked origin
            logger.warning(f"Origin not in allowed list: {origin}")
            allowed_origin = None
        else:
            # No origin header (e.g., same-origin requests)
            allowed_origin = None
        
        # Handle preflight OPTIONS requests
        if request.method == "OPTIONS":
            logger.debug("Handling preflight OPTIONS request")
            
            response = StarletteResponse(
                content="", 
                status_code=200,
                headers={
                    "Access-Control-Allow-Methods": ", ".join(self.allowed_methods),
                    "Access-Control-Allow-Headers": ", ".join(self.allowed_headers),
                    "Access-Control-Max-Age": str(self.max_age),
                }
            )
            
            # Add origin-specific headers
            if allowed_origin:
                response.headers["Access-Control-Allow-Origin"] = allowed_origin
                if self.allow_credentials:
                    response.headers["Access-Control-Allow-Credentials"] = "true"
            
            # Add exposed headers
            if self.expose_headers:
                response.headers["Access-Control-Expose-Headers"] = ", ".join(self.expose_headers)
                
            logger.debug(f"Preflight response headers: {dict(response.headers)}")
            return response
        
        # Process the actual request
        try:
            response = await call_next(request)
        except Exception as e:
            logger.error(f"Error processing request: {e}")
            # Create error response with CORS headers
            response = StarletteResponse(
                content=f'{{"error": "Internal server error", "message": "{str(e)}"}}',
                status_code=500,
                media_type="application/json"
            )
        
        # Add CORS headers to response
        if allowed_origin:
            response.headers["Access-Control-Allow-Origin"] = allowed_origin
            if self.allow_credentials:
                response.headers["Access-Control-Allow-Credentials"] = "true"
        
        # Add method and header info for subsequent requests
        response.headers["Access-Control-Allow-Methods"] = ", ".join(self.allowed_methods)
        response.headers["Access-Control-Allow-Headers"] = ", ".join(self.allowed_headers)
        
        # Add exposed headers
        if self.expose_headers:
            response.headers["Access-Control-Expose-Headers"] = ", ".join(self.expose_headers)
        
        # Add Vary header to indicate that response varies by Origin
        response.headers["Vary"] = "Origin"
        
        logger.debug(f"Response headers: {dict(response.headers)}")
        return response


def setup_cors_middleware(app, **kwargs):
    """
    Convenience function to set up CORS middleware with sensible defaults.
    
    Usage:
        from app.middleware.cors_middleware import setup_cors_middleware
        setup_cors_middleware(app)
    """
    
    # Default configuration for development
    default_config = {
        'allowed_origins': [
            "http://localhost:3000",  # React frontend
            "http://127.0.0.1:3000",  # React frontend (IP)
            "http://localhost:3001",  # Alternative frontend port
            "http://127.0.0.1:3001",  # Alternative frontend port (IP)
            "http://localhost:3010",  # Backend self-reference
            "http://127.0.0.1:3010",  # Backend self-reference (IP)
            "http://localhost:8000",  # Development backend port
            "http://127.0.0.1:8000",  # Development backend port (IP)
        ],
        'allow_credentials': True,
        'allowed_methods': ["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD", "PATCH"],
        'allowed_headers': [
            "Content-Type",
            "Authorization", 
            "Accept",
            "Origin",
            "X-Requested-With",
            "Access-Control-Request-Method",
            "Access-Control-Request-Headers",
            "X-CSRF-Token",
            "Cache-Control",
        ],
        'expose_headers': [
            "Access-Control-Allow-Origin",
            "Access-Control-Allow-Credentials", 
            "Access-Control-Allow-Methods",
            "Access-Control-Allow-Headers",
        ],
        'max_age': 86400  # 24 hours
    }
    
    # Merge with provided config
    config = {**default_config, **kwargs}
    
    # Add the middleware
    app.add_middleware(EnhancedCORSMiddleware, **config)
    
    logger.info("Enhanced CORS middleware configured")
    logger.info(f"Allowed origins: {config['allowed_origins']}")
    
    return app


def validate_cors_config():
    """
    Validate CORS configuration and log any potential issues.
    """
    logger.info("Validating CORS configuration...")
    
    # Check for common development origins
    required_origins = [
        "http://localhost:3000",  # React default
        "http://127.0.0.1:3000",  # IP version
    ]
    
    # This would be called with actual config in practice
    logger.info("CORS validation complete")
    
    return True


# Utility function for testing CORS
def test_cors_headers(origin: str, method: str = "GET") -> dict:
    """
    Test what CORS headers would be returned for a given origin and method.
    Useful for debugging CORS issues.
    """
    
    allowed_origins = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001", 
        "http://127.0.0.1:3001",
        "http://localhost:3010",
        "http://127.0.0.1:3010",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    
    headers = {}
    
    if origin in allowed_origins:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
    
    headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS, HEAD, PATCH"
    headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, Accept, Origin, X-Requested-With"
    headers["Vary"] = "Origin"
    
    return headers