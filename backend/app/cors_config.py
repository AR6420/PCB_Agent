"""
Proper CORS configuration for BOM file uploads and API access.
Handles frontend integration, file uploads, and cross-origin requests.
"""

from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from typing import List, Union

class CORSConfig:
    """CORS configuration class for PCB Agent backend."""
    
    def __init__(self):
        # Define allowed origins - include all development and production URLs
        self.allowed_origins = [
            # React development server
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            
            # Alternative frontend ports
            "http://localhost:3001",
            "http://127.0.0.1:3001",
            
            # Backend API ports
            "http://localhost:3010",
            "http://127.0.0.1:3010",
            
            # Backend alternative ports
            "http://localhost:8000",
            "http://127.0.0.1:8000",
            
            # Docker development
            "http://localhost:80",
            "http://127.0.0.1:80",
            
            # HTTPS variants for production
            "https://localhost:3000",
            "https://127.0.0.1:3000",
            
            # Allow all for emergency mode (can be restricted later)
            "*"
        ]
        
        # HTTP methods needed for BOM processing
        self.allowed_methods = [
            "GET",      # Health checks, status endpoints
            "POST",     # File uploads, BOM processing
            "PUT",      # Updates
            "DELETE",   # Cleanup operations
            "OPTIONS",  # CORS preflight
            "HEAD",     # HEAD requests
            "PATCH"     # Partial updates
        ]
        
        # Headers needed for file uploads and API operations
        self.allowed_headers = [
            "*",  # Allow all headers for maximum compatibility
            
            # Specific headers for file uploads
            "accept",
            "accept-encoding",
            "authorization",
            "content-type",
            "dnt",
            "origin",
            "user-agent",
            "x-csrftoken",
            "x-requested-with",
            
            # Custom headers for BOM processing
            "x-file-type",
            "x-file-size",
            "x-upload-id",
            "x-processing-mode",
            
            # Content headers for multipart form data
            "content-disposition",
            "content-length",
            
            # CORS headers
            "access-control-allow-origin",
            "access-control-allow-methods",
            "access-control-allow-headers",
            "access-control-allow-credentials"
        ]
        
        # Headers to expose to frontend
        self.exposed_headers = [
            "*",  # Expose all headers
            
            # Custom response headers
            "x-total-components",
            "x-processing-time",
            "x-file-format",
            "x-generation-status",
            "x-job-id",
            
            # Content headers
            "content-type",
            "content-length",
            "content-disposition",
            
            # CORS headers
            "access-control-allow-origin",
            "access-control-allow-credentials"
        ]
        
        # Enable credentials for authenticated requests
        self.allow_credentials = True
        
        # Cache preflight requests for 1 hour
        self.max_age = 3600

    def get_middleware_config(self) -> dict:
        """Get CORS middleware configuration dictionary."""
        return {
            "allow_origins": self.allowed_origins,
            "allow_credentials": self.allow_credentials,
            "allow_methods": self.allowed_methods,
            "allow_headers": self.allowed_headers,
            "expose_headers": self.exposed_headers,
            "max_age": self.max_age
        }

    def apply_to_app(self, app: FastAPI) -> None:
        """Apply CORS configuration to FastAPI app."""
        app.add_middleware(
            CORSMiddleware,
            **self.get_middleware_config()
        )

    def get_production_config(self) -> dict:
        """Get production CORS configuration (more restrictive)."""
        return {
            "allow_origins": [
                "http://localhost:3000",
                "http://127.0.0.1:3000",
                "http://localhost:3010",
                "http://127.0.0.1:3010"
                # Add production domains here
            ],
            "allow_credentials": True,
            "allow_methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            "allow_headers": self.allowed_headers,
            "expose_headers": self.exposed_headers,
            "max_age": self.max_age
        }

    def get_development_config(self) -> dict:
        """Get development CORS configuration (more permissive)."""
        return {
            "allow_origins": ["*"],  # Allow all origins in development
            "allow_credentials": False,  # Can't use credentials with wildcard origin
            "allow_methods": self.allowed_methods,
            "allow_headers": ["*"],
            "expose_headers": ["*"],
            "max_age": self.max_age
        }

class BOMCORSConfig(CORSConfig):
    """Specialized CORS configuration for BOM file upload endpoints."""
    
    def __init__(self):
        super().__init__()
        
        # Add specific headers for BOM file uploads
        self.bom_specific_headers = [
            "x-bom-format",
            "x-component-count",
            "x-parsing-mode",
            "x-validation-level",
            "x-schematic-title",
            "x-schematic-company",
            "x-schematic-revision"
        ]
        
        # Add to allowed headers
        self.allowed_headers.extend(self.bom_specific_headers)
        self.exposed_headers.extend(self.bom_specific_headers)

def setup_cors_for_app(app: FastAPI, mode: str = "development") -> None:
    """
    Setup CORS for FastAPI app with specified mode.
    
    Args:
        app: FastAPI application instance
        mode: "development", "production", or "emergency"
    """
    cors_config = BOMCORSConfig()
    
    if mode == "production":
        config = cors_config.get_production_config()
    elif mode == "emergency":
        config = cors_config.get_development_config()
    else:  # development
        config = cors_config.get_middleware_config()
    
    app.add_middleware(CORSMiddleware, **config)

def get_cors_headers_for_response() -> dict:
    """Get CORS headers to add to manual responses."""
    return {
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS, HEAD",
        "Access-Control-Allow-Headers": "*",
        "Access-Control-Expose-Headers": "*",
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Max-Age": "3600"
    }

def create_cors_response_headers(origin: str = "*") -> dict:
    """Create CORS response headers for specific origin."""
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Expose-Headers": "Content-Type, Content-Length, X-Total-Components, X-Job-ID"
    }

def validate_cors_origin(origin: str, allowed_origins: List[str]) -> bool:
    """Validate if origin is allowed."""
    if not origin:
        return True  # Allow requests without origin (same-origin)
    
    if "*" in allowed_origins:
        return True
    
    return origin in allowed_origins

def handle_preflight_request():
    """Handle CORS preflight OPTIONS request."""
    from fastapi.responses import Response
    
    headers = get_cors_headers_for_response()
    return Response(status_code=200, headers=headers)

# Middleware for manual CORS handling (if needed)
async def cors_middleware(request, call_next):
    """Custom CORS middleware for fine-grained control."""
    # Handle preflight requests
    if request.method == "OPTIONS":
        return handle_preflight_request()
    
    # Process the request
    response = await call_next(request)
    
    # Add CORS headers to response
    origin = request.headers.get("origin")
    cors_headers = create_cors_response_headers(origin or "*")
    
    for key, value in cors_headers.items():
        response.headers[key] = value
    
    return response

# Configuration presets
CORS_PRESETS = {
    "emergency": {
        "allow_origins": ["*"],
        "allow_credentials": False,
        "allow_methods": ["*"],
        "allow_headers": ["*"],
        "expose_headers": ["*"]
    },
    
    "development": {
        "allow_origins": [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3010",
            "http://127.0.0.1:3010"
        ],
        "allow_credentials": True,
        "allow_methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"],
        "allow_headers": ["*"],
        "expose_headers": ["*"]
    },
    
    "production": {
        "allow_origins": [
            # Add your production domain here
            "https://your-domain.com",
            "https://www.your-domain.com"
        ],
        "allow_credentials": True,
        "allow_methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "allow_headers": [
            "accept",
            "accept-encoding",
            "authorization",
            "content-type",
            "origin",
            "user-agent",
            "x-requested-with"
        ],
        "expose_headers": [
            "content-type",
            "content-length",
            "x-total-components",
            "x-job-id"
        ]
    }
}

def apply_cors_preset(app: FastAPI, preset: str = "development") -> None:
    """Apply CORS preset to FastAPI app."""
    if preset not in CORS_PRESETS:
        raise ValueError(f"Unknown CORS preset: {preset}")
    
    config = CORS_PRESETS[preset]
    app.add_middleware(CORSMiddleware, **config)

# Testing and debugging utilities
def test_cors_config():
    """Test CORS configuration setup."""
    config = BOMCORSConfig()
    
    print("CORS Configuration Test:")
    print(f"Allowed Origins: {len(config.allowed_origins)} origins")
    print(f"Allowed Methods: {config.allowed_methods}")
    print(f"Allowed Headers: {len(config.allowed_headers)} headers")
    print(f"Exposed Headers: {len(config.exposed_headers)} headers")
    print(f"Allow Credentials: {config.allow_credentials}")
    print(f"Max Age: {config.max_age} seconds")
    
    return config

def debug_cors_request(request_headers: dict) -> dict:
    """Debug CORS request headers."""
    debug_info = {
        "origin": request_headers.get("origin"),
        "method": request_headers.get("access-control-request-method"),
        "headers": request_headers.get("access-control-request-headers"),
        "content_type": request_headers.get("content-type"),
        "user_agent": request_headers.get("user-agent")
    }
    
    return {k: v for k, v in debug_info.items() if v is not None}

if __name__ == "__main__":
    # Test the configuration
    test_cors_config()