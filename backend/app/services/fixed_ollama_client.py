#!/usr/bin/env python3
"""
Fixed Ollama Client for PCB Agent v2
Properly initializes and manages Ollama connections with robust error handling.
"""

import logging
import time
import requests
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

try:
    import ollama
    OLLAMA_PACKAGE_AVAILABLE = True
except ImportError:
    OLLAMA_PACKAGE_AVAILABLE = False
    ollama = None

logger = logging.getLogger(__name__)

class FixedOllamaClient:
    """Fixed Ollama client with proper initialization and connection handling."""
    
    _instance = None
    _initialized = False
    _lock = False  # Simple lock mechanism
    
    def __new__(cls, host: str = "localhost", port: int = 11434):
        """Singleton pattern to prevent multiple instances."""
        if cls._instance is None:
            cls._instance = super(FixedOllamaClient, cls).__new__(cls)
        return cls._instance
    
    def __init__(self, host: str = "localhost", port: int = 11434):
        """Initialize fixed Ollama client.
        
        Args:
            host: Ollama server hostname
            port: Ollama server port
        """
        # Prevent re-initialization of singleton
        if self._initialized:
            logger.debug(f"FixedOllamaClient already initialized for {getattr(self, 'base_url', 'unknown')}")
            return
            
        # Prevent concurrent initialization
        if self._lock:
            logger.debug("FixedOllamaClient initialization in progress, waiting...")
            return
            
        self._lock = True
        
        try:
            self.host = host
            self.port = port
            self.base_url = f"http://{host}:{port}"
            self.client = None
            self._connection_verified = False
            
            logger.info(f"Initializing FixedOllamaClient singleton for {self.base_url}")
            
            # Initialize client with proper error handling
            self._initialize_client()
            self._initialized = True
            
        finally:
            self._lock = False
    
    def _initialize_client(self) -> bool:
        """Initialize the Ollama client with proper error handling.
        
        Returns:
            True if client initialized successfully, False otherwise
        """
        if not OLLAMA_PACKAGE_AVAILABLE:
            logger.error("Ollama package not available - cannot initialize client")
            return False
        
        try:
            # Method 1: Try default initialization
            self.client = ollama.Client()
            logger.info("Ollama client initialized with default settings")
            
            # Verify connection with a simple API call
            if self._verify_connection():
                self._connection_verified = True
                logger.info("✅ Ollama client connection verified")
                return True
            else:
                logger.warning("Default client initialization failed verification")
        except Exception as e:
            logger.warning(f"Default client initialization failed: {e}")
        
        try:
            # Method 2: Try explicit host configuration
            self.client = ollama.Client(host=self.base_url)
            logger.info(f"Ollama client initialized with explicit host: {self.base_url}")
            
            # Verify connection
            if self._verify_connection():
                self._connection_verified = True
                logger.info("✅ Ollama client connection verified with explicit host")
                return True
            else:
                logger.warning("Explicit host client initialization failed verification")
        except Exception as e:
            logger.warning(f"Explicit host client initialization failed: {e}")
        
        try:
            # Method 3: Try with different host format
            simple_host = f"{self.host}:{self.port}"
            self.client = ollama.Client(host=simple_host)
            logger.info(f"Ollama client initialized with simple host format: {simple_host}")
            
            # Verify connection
            if self._verify_connection():
                self._connection_verified = True
                logger.info("✅ Ollama client connection verified with simple host format")
                return True
            else:
                logger.warning("Simple host format client initialization failed verification")
        except Exception as e:
            logger.warning(f"Simple host format client initialization failed: {e}")
        
        # All methods failed
        logger.error("❌ All Ollama client initialization methods failed")
        self.client = None
        self._connection_verified = False
        return False
    
    def _verify_connection(self) -> bool:
        """Verify that the client can connect to Ollama service.
        
        Returns:
            True if connection is working, False otherwise
        """
        if not self.client:
            return False
        
        try:
            # Try to list models - this is a simple API call that should work
            response = self.client.list()
            return response is not None and 'models' in response
        except Exception as e:
            logger.debug(f"Connection verification failed: {e}")
            return False
    
    def is_available(self) -> bool:
        """Check if Ollama service is available via HTTP first, then client.
        
        Returns:
            True if service is available, False otherwise
        """
        # First check direct HTTP connectivity (more reliable)
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                logger.debug("✅ Direct HTTP connection to Ollama successful")
                
                # If HTTP works but client doesn't, try to reinitialize client
                if not self._connection_verified and self.client is None:
                    logger.info("HTTP works but client not initialized - attempting reinit")
                    self._initialize_client()
                
                return True
            else:
                logger.debug(f"HTTP connection failed with status: {response.status_code}")
                return False
        except requests.RequestException as e:
            logger.debug(f"HTTP connection failed: {e}")
        
        # Fallback to client check if available
        if self.client and self._connection_verified:
            return self._verify_connection()
        
        return False
    
    def get_available_models(self) -> List[Dict[str, Any]]:
        """Get list of available models using the most reliable method.
        
        Returns:
            List of model information dictionaries
        """
        # Method 1: Try direct HTTP API call (most reliable)
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=10)
            if response.status_code == 200:
                data = response.json()
                if 'models' in data:
                    models = []
                    for model in data['models']:
                        models.append({
                            'name': model['name'],
                            'size': model.get('size', 0),
                            'modified_at': model.get('modified_at', ''),
                            'parameter_size': model.get('details', {}).get('parameter_size', 'Unknown'),
                            'quantization': model.get('details', {}).get('quantization_level', 'Unknown')
                        })
                    logger.debug(f"✅ Retrieved {len(models)} models via HTTP API")
                    return models
        except Exception as e:
            logger.warning(f"HTTP API model retrieval failed: {e}")
        
        # Method 2: Try client API if available
        if self.client:
            try:
                response = self.client.list()
                if response and 'models' in response:
                    models = []
                    for model in response['models']:
                        models.append({
                            'name': model['name'],
                            'size': model.get('size', 0),
                            'modified_at': model.get('modified_at', ''),
                            'parameter_size': model.get('details', {}).get('parameter_size', 'Unknown'),
                            'quantization': model.get('details', {}).get('quantization_level', 'Unknown')
                        })
                    logger.debug(f"✅ Retrieved {len(models)} models via client API")
                    return models
            except Exception as e:
                logger.warning(f"Client API model retrieval failed: {e}")
        
        logger.warning("❌ All model retrieval methods failed")
        return []
    
    def is_model_available(self, model_name: str) -> bool:
        """Check if a specific model is available.
        
        Args:
            model_name: Name of the model to check
            
        Returns:
            True if model is available, False otherwise
        """
        available_models = self.get_available_models()
        is_available = any(model['name'] == model_name for model in available_models)
        logger.debug(f"Model '{model_name}' availability: {is_available}")
        return is_available
    
    def get_model_info(self, model_name: str) -> Optional[Dict[str, Any]]:
        """Get detailed information about a specific model.
        
        Args:
            model_name: Name of the model
            
        Returns:
            Model information dictionary or None if not found
        """
        available_models = self.get_available_models()
        for model in available_models:
            if model['name'] == model_name:
                return model
        return None
    
    def generate_response(
        self, 
        model_name: str, 
        prompt: str, 
        temperature: float = 0.3,
        max_tokens: Optional[int] = None,
        timeout: int = 120
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Generate response using the most reliable method.
        
        Args:
            model_name: Name of the model to use
            prompt: Input prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            timeout: Request timeout in seconds (default: 120 for AI operations)
            
        Returns:
            Tuple of (success, response_text, metadata)
        """
        if not self.is_model_available(model_name):
            return False, f"Model {model_name} not available", {}
        
        # Method 1: Try HTTP API directly
        try:
            payload = {
                "model": model_name,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": temperature
                }
            }
            
            if max_tokens:
                payload["options"]["num_predict"] = max_tokens
            
            start_time = time.time()
            # Use configurable timeout - 120 seconds for wizard operations, 60 seconds for others
            request_timeout = timeout if timeout else 120  # Default to 120 seconds for wizard operations
            
            response = requests.post(
                f"{self.base_url}/api/generate", 
                json=payload, 
                timeout=request_timeout
            )
            generation_time = time.time() - start_time
            
            if response.status_code == 200:
                data = response.json()
                if 'response' in data:
                    metadata = {
                        'generation_time': generation_time,
                        'model': model_name,
                        'method': 'http_api',
                        'response_length': len(data['response'])
                    }
                    logger.debug(f"✅ HTTP API generation successful for {model_name}")
                    return True, data['response'], metadata
        except Exception as e:
            logger.warning(f"HTTP API generation failed: {e}")
        
        # Method 2: Try client API if available
        if self.client:
            try:
                start_time = time.time()
                
                options = {"temperature": temperature}
                if max_tokens:
                    options["num_predict"] = max_tokens
                
                response = self.client.generate(
                    model=model_name,
                    prompt=prompt,
                    stream=False,
                    options=options
                )
                
                generation_time = time.time() - start_time
                
                if response and 'response' in response:
                    metadata = {
                        'generation_time': generation_time,
                        'model': model_name,
                        'method': 'client_api',
                        'response_length': len(response['response'])
                    }
                    logger.debug(f"✅ Client API generation successful for {model_name}")
                    return True, response['response'], metadata
            except Exception as e:
                logger.warning(f"Client API generation failed: {e}")
        
        return False, "All generation methods failed", {}
    
    def get_service_status(self) -> Dict[str, Any]:
        """Get comprehensive service status.
        
        Returns:
            Status information dictionary
        """
        status = {
            'service_available': False,
            'client_initialized': self.client is not None,
            'connection_verified': self._connection_verified,
            'host': self.host,
            'port': self.port,
            'base_url': self.base_url,
            'models': [],
            'gpt_oss_120b_available': False,
            'gpt_oss_120b_info': None,
            'last_updated': datetime.now().isoformat(),
            'error': None,
            'initialization_method': 'unknown'
        }
        
        try:
            # Check service availability
            status['service_available'] = self.is_available()
            
            if status['service_available']:
                # Get models
                models = self.get_available_models()
                status['models'] = models
                
                # Check for gpt-oss:120b
                status['gpt_oss_120b_available'] = self.is_model_available('gpt-oss:120b')
                
                if status['gpt_oss_120b_available']:
                    status['gpt_oss_120b_info'] = self.get_model_info('gpt-oss:120b')
                
                # Determine initialization method
                if self._connection_verified and self.client:
                    status['initialization_method'] = 'client_verified'
                elif self.client:
                    status['initialization_method'] = 'client_unverified'
                else:
                    status['initialization_method'] = 'http_only'
            
        except Exception as e:
            logger.error(f"Status check failed: {e}")
            status['error'] = str(e)
        
        return status
    
    def test_model_generation(self, model_name: str = "gpt-oss:120b", timeout: int = 120) -> Dict[str, Any]:
        """Test model generation capability.
        
        Args:
            model_name: Model to test
            timeout: Request timeout in seconds
            
        Returns:
            Test results dictionary
        """
        if not self.is_model_available(model_name):
            return {
                "success": False,
                "error": f"Model {model_name} not available",
                "model": model_name
            }
        
        test_prompt = "What is a resistor in electronics?"
        
        try:
            success, response, metadata = self.generate_response(
                model_name=model_name,
                prompt=test_prompt,
                temperature=0.3,
                max_tokens=100,
                timeout=timeout
            )
            
            return {
                "success": success,
                "model": model_name,
                "prompt": test_prompt,
                "response_preview": response[:100] + "..." if len(response) > 100 else response,
                "response_length": len(response) if success else 0,
                "generation_time": metadata.get("generation_time", 0),
                "method": metadata.get("method", "unknown"),
                "error": response if not success else None
            }
            
        except Exception as e:
            return {
                "success": False,
                "model": model_name,
                "error": str(e)
            }


def get_ollama_client() -> FixedOllamaClient:
    """Get the singleton FixedOllamaClient instance.
    
    Returns:
        The singleton FixedOllamaClient instance
    """
    return FixedOllamaClient()

# Global instance - lazily initialized
_global_client = None

def get_global_ollama_client() -> FixedOllamaClient:
    """Get the global FixedOllamaClient instance with lazy initialization.
    
    Returns:
        The global FixedOllamaClient instance
    """
    global _global_client
    if _global_client is None:
        _global_client = FixedOllamaClient()
    return _global_client

# Backward compatibility
fixed_ollama_client = get_global_ollama_client()