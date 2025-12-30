"""
Debug middleware for comprehensive request/response logging.
Captures all incoming requests, request bodies, response status, and processing steps.
"""

import logging
import time
import json
import traceback
from typing import Any, Dict, Optional
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from datetime import datetime
import asyncio

# Configure debug logger
debug_logger = logging.getLogger('debug_middleware')
debug_logger.setLevel(logging.DEBUG)

# Create file handler for debug logs
debug_handler = logging.FileHandler('logs/debug_requests.log', mode='a')
debug_handler.setLevel(logging.DEBUG)

# Create console handler for debug logs
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)

# Create formatters
debug_formatter = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
debug_handler.setFormatter(debug_formatter)
console_handler.setFormatter(debug_formatter)

# Add handlers to logger
if not debug_logger.handlers:
    debug_logger.addHandler(debug_handler)
    debug_logger.addHandler(console_handler)

class DebugMiddleware:
    """Comprehensive debug middleware to track all requests and responses."""
    
    def __init__(self):
        self.request_counter = 0
        self.active_requests: Dict[str, Dict[str, Any]] = {}
    
    async def __call__(self, request: Request, call_next):
        """Process request with comprehensive debugging."""
        start_time = time.time()
        self.request_counter += 1
        request_id = f"req_{self.request_counter}_{int(start_time)}"
        
        # Extract request details
        request_details = await self._extract_request_details(request, request_id)
        
        # Log incoming request
        debug_logger.info(f"🔍 [DEBUG-{request_id}] INCOMING REQUEST: {request.method} {request.url.path}")
        debug_logger.debug(f"[DEBUG-{request_id}] Request details: {json.dumps(request_details, indent=2)}")
        
        # Store active request
        self.active_requests[request_id] = {
            'start_time': start_time,
            'details': request_details,
            'status': 'processing'
        }
        
        # Check if this is a BOM-related request
        is_bom_request = self._is_bom_request(request.url.path)
        if is_bom_request:
            debug_logger.info(f"🧬 [BOM-DEBUG-{request_id}] BOM endpoint detected: {request.url.path}")
            await self._log_bom_request_specifics(request, request_id)
        
        response = None
        error_occurred = False
        
        try:
            # Process the request
            response = await call_next(request)
            
            # Log response details
            process_time = time.time() - start_time
            response_details = await self._extract_response_details(response, process_time)
            
            debug_logger.info(f"📤 [DEBUG-{request_id}] RESPONSE: {response.status_code} in {process_time:.3f}s")
            debug_logger.debug(f"[DEBUG-{request_id}] Response details: {json.dumps(response_details, indent=2)}")
            
            # Log BOM-specific response details
            if is_bom_request:
                await self._log_bom_response_specifics(response, request_id, process_time)
            
            # Update active request
            if request_id in self.active_requests:
                self.active_requests[request_id].update({
                    'status': 'completed',
                    'response': response_details,
                    'duration': process_time
                })
            
        except Exception as e:
            error_occurred = True
            process_time = time.time() - start_time
            
            # Log error details
            error_details = {
                'error_type': type(e).__name__,
                'error_message': str(e),
                'traceback': traceback.format_exc(),
                'process_time': process_time
            }
            
            debug_logger.error(f"❌ [DEBUG-{request_id}] ERROR: {type(e).__name__}: {str(e)}")
            debug_logger.debug(f"[DEBUG-{request_id}] Error details: {json.dumps(error_details, indent=2)}")
            
            # Log BOM-specific error details
            if is_bom_request:
                debug_logger.error(f"🧬❌ [BOM-ERROR-{request_id}] BOM endpoint failed: {request.url.path}")
                await self._log_bom_error_specifics(e, request_id)
            
            # Update active request
            if request_id in self.active_requests:
                self.active_requests[request_id].update({
                    'status': 'error',
                    'error': error_details,
                    'duration': process_time
                })
            
            # Return error response
            response = JSONResponse(
                status_code=500,
                content={
                    'success': False,
                    'error': 'Internal server error',
                    'message': f'Request failed: {str(e)}',
                    'request_id': request_id,
                    'debug': True,
                    'timestamp': datetime.now().isoformat()
                }
            )
        
        finally:
            # Clean up old requests (keep last 100)
            if len(self.active_requests) > 100:
                oldest_keys = list(self.active_requests.keys())[:50]
                for key in oldest_keys:
                    del self.active_requests[key]
        
        return response
    
    async def _extract_request_details(self, request: Request, request_id: str) -> Dict[str, Any]:
        """Extract comprehensive request details."""
        details = {
            'request_id': request_id,
            'timestamp': datetime.now().isoformat(),
            'method': request.method,
            'url': {
                'path': request.url.path,
                'query': dict(request.query_params),
                'scheme': request.url.scheme,
                'hostname': request.url.hostname,
                'port': request.url.port,
                'full_url': str(request.url)
            },
            'headers': dict(request.headers),
            'client': {
                'host': request.client.host if request.client else None,
                'port': request.client.port if request.client else None
            },
            'path_params': dict(request.path_params),
            'cookies': dict(request.cookies)
        }
        
        # Extract request body for non-file uploads
        try:
            content_type = request.headers.get('content-type', '')
            if 'multipart/form-data' not in content_type:
                body = await request.body()
                if body:
                    if len(body) < 10000:  # Only log small bodies
                        try:
                            if 'application/json' in content_type:
                                details['body'] = json.loads(body.decode())
                            else:
                                details['body'] = body.decode('utf-8', errors='ignore')
                        except Exception as e:
                            details['body'] = f"Could not decode body: {str(e)}"
                    else:
                        details['body_info'] = f"Large body ({len(body)} bytes) - not logged"
                else:
                    details['body'] = None
            else:
                details['body_info'] = "Multipart form data - not logged for security"
        except Exception as e:
            details['body_error'] = f"Error reading body: {str(e)}"
        
        return details
    
    async def _extract_response_details(self, response: Response, process_time: float) -> Dict[str, Any]:
        """Extract response details."""
        details = {
            'status_code': response.status_code,
            'headers': dict(response.headers),
            'process_time': process_time,
            'media_type': getattr(response, 'media_type', None)
        }
        
        # Try to extract response body for JSON responses
        if hasattr(response, 'body') and response.headers.get('content-type', '').startswith('application/json'):
            try:
                body = response.body
                if isinstance(body, bytes) and len(body) < 10000:  # Only log small responses
                    details['body'] = json.loads(body.decode())
                elif isinstance(body, bytes):
                    details['body_info'] = f"Large response ({len(body)} bytes) - not logged"
            except Exception as e:
                details['body_error'] = f"Could not extract response body: {str(e)}"
        
        return details
    
    def _is_bom_request(self, path: str) -> bool:
        """Check if request is BOM-related."""
        bom_patterns = [
            '/api/v1/bom/',
            '/api/v1/test/bom/',
            '/bom/',
            'convert',
            'parse',
            'upload'
        ]
        return any(pattern in path.lower() for pattern in bom_patterns)
    
    async def _log_bom_request_specifics(self, request: Request, request_id: str):
        """Log BOM-specific request details."""
        try:
            content_type = request.headers.get('content-type', '')
            
            debug_logger.info(f"🧬 [BOM-DETAILS-{request_id}] BOM Request Analysis:")
            debug_logger.info(f"   • Endpoint: {request.url.path}")
            debug_logger.info(f"   • Method: {request.method}")
            debug_logger.info(f"   • Content-Type: {content_type}")
            debug_logger.info(f"   • User-Agent: {request.headers.get('user-agent', 'Unknown')}")
            debug_logger.info(f"   • Origin: {request.headers.get('origin', 'Unknown')}")
            debug_logger.info(f"   • Referer: {request.headers.get('referer', 'Unknown')}")
            
            # Check for expected BOM conversion parameters
            if 'convert' in request.url.path:
                debug_logger.info(f"🧬 [BOM-CONVERT-{request_id}] BOM conversion request detected")
                if 'multipart/form-data' in content_type:
                    debug_logger.info(f"   • Form data upload detected (likely file upload)")
                elif 'application/json' in content_type:
                    debug_logger.info(f"   • JSON request detected")
                else:
                    debug_logger.warning(f"   • Unexpected content type for BOM conversion: {content_type}")
            
        except Exception as e:
            debug_logger.error(f"🧬❌ [BOM-ANALYSIS-{request_id}] Error analyzing BOM request: {str(e)}")
    
    async def _log_bom_response_specifics(self, response: Response, request_id: str, process_time: float):
        """Log BOM-specific response details."""
        try:
            debug_logger.info(f"🧬📤 [BOM-RESPONSE-{request_id}] BOM Response Analysis:")
            debug_logger.info(f"   • Status: {response.status_code}")
            debug_logger.info(f"   • Process Time: {process_time:.3f}s")
            debug_logger.info(f"   • Content-Type: {response.headers.get('content-type', 'Unknown')}")
            
            # Analyze response status
            if response.status_code == 200:
                debug_logger.info(f"   • ✅ Successful BOM processing")
            elif response.status_code == 400:
                debug_logger.warning(f"   • ⚠️ Bad Request - likely input validation error")
            elif response.status_code == 404:
                debug_logger.error(f"   • ❌ Not Found - endpoint may not exist")
            elif response.status_code == 500:
                debug_logger.error(f"   • ❌ Internal Server Error - backend processing failed")
            else:
                debug_logger.warning(f"   • ⚠️ Unexpected status code: {response.status_code}")
            
            # Log slow responses
            if process_time > 10.0:
                debug_logger.warning(f"🧬⏰ [BOM-SLOW-{request_id}] Slow BOM processing: {process_time:.3f}s")
            elif process_time > 30.0:
                debug_logger.error(f"🧬⏰ [BOM-TIMEOUT-{request_id}] Very slow BOM processing: {process_time:.3f}s")
            
        except Exception as e:
            debug_logger.error(f"🧬❌ [BOM-RESPONSE-ANALYSIS-{request_id}] Error analyzing BOM response: {str(e)}")
    
    async def _log_bom_error_specifics(self, error: Exception, request_id: str):
        """Log BOM-specific error details."""
        try:
            debug_logger.error(f"🧬💥 [BOM-ERROR-ANALYSIS-{request_id}] BOM Error Details:")
            debug_logger.error(f"   • Error Type: {type(error).__name__}")
            debug_logger.error(f"   • Error Message: {str(error)}")
            
            # Check for common BOM processing errors
            error_message = str(error).lower()
            
            if 'not found' in error_message or '404' in error_message:
                debug_logger.error(f"   • 🔍 Likely Issue: BOM endpoint not found or not registered")
            elif 'timeout' in error_message or 'connection' in error_message:
                debug_logger.error(f"   • ⏰ Likely Issue: BOM processing timeout or connection issue")
            elif 'validation' in error_message or 'invalid' in error_message:
                debug_logger.error(f"   • ✏️ Likely Issue: BOM input validation error")
            elif 'file' in error_message or 'upload' in error_message:
                debug_logger.error(f"   • 📁 Likely Issue: BOM file upload or parsing error")
            elif 'permission' in error_message or 'forbidden' in error_message:
                debug_logger.error(f"   • 🔒 Likely Issue: BOM processing permission error")
            else:
                debug_logger.error(f"   • ❓ Unknown BOM processing error")
            
            # Log suggestion
            debug_logger.info(f"🧬💡 [BOM-SUGGESTION-{request_id}] Check:")
            debug_logger.info(f"   • BOM router registration in main.py")
            debug_logger.info(f"   • BOM service initialization")
            debug_logger.info(f"   • File upload permissions and size limits")
            debug_logger.info(f"   • BOM parser and S-expression generator availability")
            
        except Exception as e:
            debug_logger.error(f"🧬❌ [BOM-ERROR-LOG-{request_id}] Error logging BOM error: {str(e)}")
    
    def get_active_requests(self) -> Dict[str, Dict[str, Any]]:
        """Get currently active requests for debugging."""
        return self.active_requests.copy()
    
    def get_request_stats(self) -> Dict[str, Any]:
        """Get request statistics."""
        total_requests = self.request_counter
        active_count = len([r for r in self.active_requests.values() if r['status'] == 'processing'])
        completed_count = len([r for r in self.active_requests.values() if r['status'] == 'completed'])
        error_count = len([r for r in self.active_requests.values() if r['status'] == 'error'])
        
        return {
            'total_requests': total_requests,
            'active_requests': active_count,
            'completed_requests': completed_count,
            'error_requests': error_count,
            'success_rate': (completed_count / max(1, completed_count + error_count)) * 100
        }

# Global debug middleware instance
debug_middleware = DebugMiddleware()