#!/usr/bin/env python3
"""
Ollama service for LLM integration with PCB Agent v2.
Handles connection to localhost:11434, model availability checking,
and provides robust error handling for LLM operations.
"""

import logging
import time
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta

try:
    import ollama
except ImportError:
    ollama = None

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class OllamaService:
    """Service for managing Ollama LLM connections and operations with model fallback support.
    
    Primary model: gpt-oss:120b - A 120 billion parameter model optimized for
    advanced PCB component analysis, circuit pattern recognition, and KiCad schematic generation.
    Includes automatic fallback hierarchy for reliability.
    """
    
    def __init__(self, host: str = "localhost", port: int = 11434):
        """Initialize Ollama service.
        
        Args:
            host: Ollama server hostname (default: localhost)
            port: Ollama server port (default: 11434)
        """
        self.host = host
        self.port = port
        self.base_url = f"http://{host}:{port}"
        self.client = None
        self._last_status_check = None
        self._cached_status = None
        self._cache_duration = timedelta(seconds=30)  # Cache status for 30 seconds
        
        # Model fallback hierarchy (preferred to least preferred)
        # gpt-oss:120b is the primary high-performance model for PCB Agent v2
        self.preferred_models = [
            "gpt-oss:120b",      # Primary 120B parameter model for advanced PCB analysis and schematic generation
            "llama3.1:latest",   # Good general purpose model fallback
            "llama3:latest",     # General purpose fallback
            "llama3.1:8b",       # Smaller 8B parameter model
            "llama3:8b",         # Smaller fallback
            "codellama:latest",  # Code-focused model (good for technical content)
            "codellama:13b",     # Medium codellama
            "codellama:7b",      # Smallest codellama
            "llama2:latest",     # Older but stable
            "llama2:13b",        # Medium llama2
            "llama2:7b"          # Smallest fallback
        ]
        
        self._current_model = None
        self._model_performance_cache = {}
        
        # Initialize migration manager (lazy loading to avoid circular imports)
        self._migration_manager = None
        
        # Initialize client using the fixed client approach
        if ollama:
            try:
                # Use the singleton FixedOllamaClient to prevent multiple instances
                from .fixed_ollama_client import get_global_ollama_client
                self.fixed_client = get_global_ollama_client()
                self.client = self.fixed_client.client
                logger.info(f"Ollama client initialized using singleton FixedOllamaClient for {self.base_url}")
            except Exception as e:
                logger.error(f"Failed to initialize Ollama client: {e}")
                # Fallback to original method
                try:
                    self.client = ollama.Client(host=self.base_url)
                    logger.info(f"Fallback: Ollama client initialized for {self.base_url}")
                except Exception as e2:
                    logger.error(f"Fallback initialization also failed: {e2}")
                    self.client = None
                self.fixed_client = None
        else:
            logger.warning("Ollama package not installed - LLM features unavailable")
            self.fixed_client = None
    
    @property
    def migration_manager(self):
        """Lazy initialization of migration manager to avoid circular imports."""
        if self._migration_manager is None:
            try:
                from .model_migration import ModelMigrationManager
                self._migration_manager = ModelMigrationManager(self)
                logger.info("🔄 Migration manager initialized")
            except ImportError as e:
                logger.warning(f"Migration manager not available: {e}")
                self._migration_manager = None
        return self._migration_manager
    
    def is_available(self) -> bool:
        """Check if Ollama service is available."""
        # Use fixed client if available for more reliable checking
        if hasattr(self, 'fixed_client') and self.fixed_client:
            return self.fixed_client.is_available()
        
        # Fallback to original method
        if not self.client:
            return False
        
        try:
            # Try to list models to verify connection
            models = self.client.list()
            return models is not None
        except Exception as e:
            logger.debug(f"Ollama availability check failed: {e}")
            return False
    
    def get_available_models(self) -> List[Dict[str, Any]]:
        """Get list of available models from Ollama.
        
        Returns:
            List of model information dictionaries
        """
        # Use fixed client if available for more reliable model retrieval
        if hasattr(self, 'fixed_client') and self.fixed_client:
            return self.fixed_client.get_available_models()
        
        # Fallback to original method
        if not self.client:
            return []
        
        try:
            response = self.client.list()
            if response and 'models' in response:
                return [
                    {
                        'name': model['name'],
                        'size': model.get('size', 0),
                        'modified_at': model.get('modified_at', ''),
                        'parameter_size': model.get('details', {}).get('parameter_size', 'Unknown'),
                        'quantization': model.get('details', {}).get('quantization_level', 'Unknown')
                    }
                    for model in response['models']
                ]
            return []
        except Exception as e:
            logger.error(f"Failed to get available models: {e}")
            return []
    
    def is_model_available(self, model_name: str) -> bool:
        """Check if a specific model is available.
        
        Args:
            model_name: Name of the model to check
            
        Returns:
            True if model is available, False otherwise
        """
        available_models = self.get_available_models()
        return any(model['name'] == model_name for model in available_models)
    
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
    
    def test_model_generation(self, model_name: str, test_prompt: str = "Hello") -> Tuple[bool, str, float]:
        """Test if a model can generate responses.
        
        Args:
            model_name: Name of the model to test
            test_prompt: Simple prompt for testing
            
        Returns:
            Tuple of (success, response_text, generation_time)
        """
        if not self.client:
            return False, "Ollama client not available", 0.0
        
        try:
            start_time = time.time()
            
            response = self.client.generate(
                model=model_name,
                prompt=test_prompt,
                stream=False,
                options={'timeout': 300}  # 5 minutes timeout for model test
            )
            
            generation_time = time.time() - start_time
            
            if response and 'response' in response:
                return True, response['response'], generation_time
            else:
                return False, "No response from model", generation_time
                
        except Exception as e:
            logger.error(f"Model generation test failed for {model_name}: {e}")
            return False, str(e), 0.0
    
    def generate_response(
        self,
        model_name: str,
        prompt: str,
        temperature: float = 0.3,
        max_tokens: Optional[int] = None,
        stream: bool = False,
        timeout: int = 120
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """Generate response using specified model.
        
        Args:
            model_name: Name of the model to use
            prompt: Input prompt for generation
            temperature: Sampling temperature (0.0-1.0)
            max_tokens: Maximum tokens to generate
            stream: Whether to stream the response
            timeout: Request timeout in seconds (default: 120 for AI operations)
            
        Returns:
            Tuple of (success, response_text, metadata)
        """
        # Use fixed client if available for more reliable generation with configurable timeout
        if hasattr(self, 'fixed_client') and self.fixed_client:
            try:
                result = self.fixed_client.generate_response(
                    model_name=model_name,
                    prompt=prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout=timeout
                )
                return result
            except Exception as e:
                logger.error(f"Fixed client generation failed: {e}")
                # Continue to fallback methods
        
        # Fallback to original method
        if not self.client:
            return False, "Ollama client not available", {}
        
        if not self.is_model_available(model_name):
            return False, f"Model {model_name} not available", {}
        
        try:
            start_time = time.time()
            
            # Prepare generation options
            options = {}
            if temperature is not None:
                options['temperature'] = temperature
            if max_tokens is not None:
                options['num_predict'] = max_tokens
            
            response = self.client.generate(
                model=model_name,
                prompt=prompt,
                stream=stream,
                options={
                    **(options if options else {}),
                    'timeout': 300  # 5 minutes timeout for LLM generation
                }
            )
            
            generation_time = time.time() - start_time
            
            if response and 'response' in response:
                metadata = {
                    'generation_time': generation_time,
                    'model': model_name,
                    'prompt_length': len(prompt),
                    'response_length': len(response['response']),
                    'temperature': temperature,
                    'max_tokens': max_tokens,
                    'total_duration': response.get('total_duration', 0),
                    'load_duration': response.get('load_duration', 0),
                    'prompt_eval_count': response.get('prompt_eval_count', 0),
                    'eval_count': response.get('eval_count', 0),
                    'method': 'original_client'
                }
                
                return True, response['response'], metadata
            else:
                return False, "No response from model", {
                    'generation_time': generation_time,
                    'model': model_name,
                    'error': 'Empty response'
                }
                
        except Exception as e:
            logger.error(f"Response generation failed for {model_name}: {e}")
            return False, str(e), {
                'model': model_name,
                'error': str(e)
            }
    
    def get_service_status(self, include_model_test: bool = True) -> Dict[str, Any]:
        """Get comprehensive service status.
        
        Args:
            include_model_test: Whether to test model generation (slower)
            
        Returns:
            Status information dictionary
        """
        # Check cache first
        now = datetime.now()
        if (self._last_status_check and self._cached_status and 
            now - self._last_status_check < self._cache_duration):
            return self._cached_status
        
        status = {
            'service_available': False,
            'client_initialized': self.client is not None,
            'host': self.host,
            'port': self.port,
            'base_url': self.base_url,
            'models': [],
            'gpt_oss_120b_available': False,
            'gpt_oss_120b_info': None,
            'test_results': {},
            'last_updated': now.isoformat(),
            'error': None
        }
        
        try:
            # Check if service is available
            status['service_available'] = self.is_available()
            
            if status['service_available']:
                # Get available models
                status['models'] = self.get_available_models()
                
                # Check for gpt-oss:120b specifically
                status['gpt_oss_120b_available'] = self.is_model_available('gpt-oss:120b')
                
                if status['gpt_oss_120b_available']:
                    status['gpt_oss_120b_info'] = self.get_model_info('gpt-oss:120b')
                    
                    # Test gpt-oss:120b model generation if requested
                    if include_model_test:
                        success, response, gen_time = self.test_model_generation(
                            'gpt-oss:120b', 
                            "Test prompt for advanced PCB component analysis and KiCad schematic generation"
                        )
                        status['test_results'] = {
                            'success': success,
                            'response_preview': response[:100] + '...' if len(response) > 100 else response,
                            'generation_time': gen_time
                        }
            
        except Exception as e:
            logger.error(f"Status check failed: {e}")
            status['error'] = str(e)
        
        # Cache the result
        self._cached_status = status
        self._last_status_check = now
        
        return status
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get simplified health status for API endpoints.
        
        Returns:
            Health status dictionary
        """
        try:
            full_status = self.get_service_status(include_model_test=False)
            
            return {
                'healthy': full_status['service_available'] and full_status['gpt_oss_120b_available'],
                'service_available': full_status['service_available'],
                'model_available': full_status['gpt_oss_120b_available'],
                'model_count': len(full_status['models']),
                'error': full_status.get('error')
            }
            
        except Exception as e:
            return {
                'healthy': False,
                'service_available': False,
                'model_available': False,
                'model_count': 0,
                'error': str(e)
            }
    
    def clear_cache(self):
        """Clear cached status information."""
        self._cached_status = None
        self._last_status_check = None
        logger.info("Ollama service status cache cleared")
    
    def get_best_available_model(self) -> Optional[str]:
        """Get the best available model from the preference hierarchy.
        
        Returns:
            Name of the best available model, or None if none available
        """
        if not self.client:
            return None
        
        available_models = [model['name'] for model in self.get_available_models()]
        
        # Find the first preferred model that's available
        for preferred_model in self.preferred_models:
            if preferred_model in available_models:
                logger.info(f"Selected model: {preferred_model}")
                self._current_model = preferred_model
                return preferred_model
        
        # If no preferred models available, use any available model
        if available_models:
            fallback_model = available_models[0]
            logger.warning(f"No preferred models available, using fallback: {fallback_model}")
            self._current_model = fallback_model
            return fallback_model
        
        logger.error("No models available")
        return None
    
    def get_best_model_for_operation(self, operation: str, required_capabilities: List[str] = None) -> Optional[str]:
        """
        Get the best available model for a specific operation using migration manager.
        
        Args:
            operation: Type of operation (e.g., "bom_analysis", "schematic_generation")
            required_capabilities: Optional list of required model capabilities
            
        Returns:
            Name of the best available model for the operation, or None if none available
        """
        if not self.migration_manager:
            # Fallback to legacy method if migration manager not available
            logger.warning("Migration manager not available, using legacy model selection")
            return self.get_best_available_model()
        
        try:
            from .model_migration import OperationType, ModelCapability
            
            # Convert string operation to enum
            operation_type = None
            for op_type in OperationType:
                if op_type.value == operation:
                    operation_type = op_type
                    break
            
            if not operation_type:
                logger.warning(f"Unknown operation type: {operation}, using BOM_ANALYSIS")
                operation_type = OperationType.BOM_ANALYSIS
            
            # Convert capabilities if provided
            capabilities = []
            if required_capabilities:
                for cap_str in required_capabilities:
                    for cap in ModelCapability:
                        if cap.value == cap_str:
                            capabilities.append(cap)
                            break
            
            # Get best model from migration manager
            selected_model = self.migration_manager.get_best_model_for_operation(
                operation_type, capabilities if capabilities else None
            )
            
            if selected_model:
                self._current_model = selected_model
                logger.info(f"🎯 Selected model for {operation}: {selected_model}")
                return selected_model
            else:
                logger.warning(f"No suitable model found for {operation}")
                return self.get_best_available_model()  # Fallback
                
        except Exception as e:
            logger.error(f"Error in operation-specific model selection: {e}")
            return self.get_best_available_model()  # Fallback
    
    def get_migration_status(self) -> Dict[str, Any]:
        """
        Get comprehensive migration status from the migration manager.
        
        Returns:
            Dictionary with migration status and recommendations
        """
        if not self.migration_manager:
            return {
                "migration_manager_available": False,
                "error": "Migration manager not initialized"
            }
        
        try:
            status = self.migration_manager.get_migration_status()
            status["migration_manager_available"] = True
            status["service_url"] = self.base_url
            return status
        except Exception as e:
            logger.error(f"Error getting migration status: {e}")
            return {
                "migration_manager_available": False,
                "error": str(e)
            }
    
    def suggest_optimal_model(self, system_resources: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Get model suggestion based on system resources and availability.
        
        Args:
            system_resources: Optional dict with system resource information
            
        Returns:
            Dictionary with model suggestion and reasoning
        """
        if not self.migration_manager:
            return {
                "suggested_model": self.get_best_available_model(),
                "reason": "Migration manager not available, using legacy selection",
                "performance_tier": "unknown"
            }
        
        try:
            suggestion = self.migration_manager.suggest_model_for_system(system_resources)
            logger.info(f"💡 Model suggestion: {suggestion.get('suggested_model')} - {suggestion.get('reason')}")
            return suggestion
        except Exception as e:
            logger.error(f"Error getting model suggestion: {e}")
            return {
                "suggested_model": self.get_best_available_model(),
                "reason": f"Error in migration manager: {str(e)}",
                "performance_tier": "fallback"
            }
    
    def get_model_fallback_info(self) -> Dict[str, Any]:
        """Get information about model fallback status.
        
        Returns:
            Dictionary containing fallback information
        """
        available_models = [model['name'] for model in self.get_available_models()]
        best_model = self.get_best_available_model()
        
        # Determine the position of the selected model in preference hierarchy
        model_rank = None
        is_preferred = False
        if best_model:
            try:
                model_rank = self.preferred_models.index(best_model) + 1
                is_preferred = model_rank == 1  # First choice is preferred
            except ValueError:
                model_rank = len(self.preferred_models) + 1  # Not in preferred list
        
        # Get unavailable preferred models
        unavailable_preferred = []
        for model in self.preferred_models:
            if model not in available_models:
                unavailable_preferred.append(model)
                if model == "gpt-oss:120b":  # Stop at first missing preferred model
                    break
        
        return {
            "selected_model": best_model,
            "is_preferred_model": is_preferred,
            "model_rank": model_rank,
            "total_preferred_models": len(self.preferred_models),
            "available_models_count": len(available_models),
            "unavailable_preferred_models": unavailable_preferred,
            "fallback_reason": "preferred_unavailable" if unavailable_preferred else "optimal",
            "model_quality": {
                "excellent": model_rank == 1 if model_rank else False,
                "good": 1 < model_rank <= 3 if model_rank else False,
                "acceptable": 3 < model_rank <= 6 if model_rank else False,
                "fallback": model_rank > 6 if model_rank else True
            }
        }
    
    def generate_with_fallback(
        self,
        prompt: str,
        preferred_model: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: Optional[int] = None,
        retry_count: int = 2,
        timeout: int = 120
    ) -> Dict[str, Any]:
        """Generate response with automatic model fallback.
        
        Args:
            prompt: Input prompt for generation
            preferred_model: Specific model to try first (optional)
            temperature: Sampling temperature (0.0-1.0)
            max_tokens: Maximum tokens to generate
            retry_count: Number of fallback attempts
            timeout: Request timeout in seconds (default: 120 for AI operations)
            
        Returns:
            Dictionary with generation results and model information
        """
        if not self.client:
            return {
                "success": False,
                "error": "Ollama client not available",
                "model_used": None,
                "fallback_info": {"available": False}
            }
        
        # Build list of models to try
        models_to_try = []
        
        # Add preferred model first if specified
        if preferred_model and self.is_model_available(preferred_model):
            models_to_try.append(preferred_model)
        
        # Add models from preference hierarchy
        available_models = [model['name'] for model in self.get_available_models()]
        for model in self.preferred_models:
            if model in available_models and model not in models_to_try:
                models_to_try.append(model)
                if len(models_to_try) >= retry_count + 1:  # Limit attempts
                    break
        
        # Add any other available models as last resort
        for model in available_models:
            if model not in models_to_try:
                models_to_try.append(model)
                if len(models_to_try) >= retry_count + 2:  # Extra fallbacks
                    break
        
        if not models_to_try:
            return {
                "success": False,
                "error": "No models available",
                "model_used": None,
                "fallback_info": {"available": False, "attempted_models": []}
            }
        
        # Try each model in order
        last_error = ""
        attempted_models = []
        
        for i, model_name in enumerate(models_to_try):
            logger.info(f"Attempting generation with model: {model_name} (attempt {i+1}/{len(models_to_try)})")
            attempted_models.append(model_name)
            
            try:
                success, response, metadata = self.generate_response(
                    model_name=model_name,
                    prompt=prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout=timeout
                )
                
                if success:
                    # Success! Update current model and return
                    self._current_model = model_name
                    
                    fallback_info = self.get_model_fallback_info()
                    fallback_info["attempted_models"] = attempted_models
                    fallback_info["attempts_required"] = i + 1
                    
                    logger.info(f"Generation successful with {model_name} after {i+1} attempts")
                    
                    return {
                        "success": True,
                        "response": response,
                        "model_used": model_name,
                        "generation_time": metadata.get("generation_time", 0),
                        "metadata": metadata,
                        "fallback_info": fallback_info
                    }
                else:
                    last_error = response
                    logger.warning(f"Generation failed with {model_name}: {response}")
                    
            except Exception as e:
                last_error = str(e)
                logger.error(f"Exception during generation with {model_name}: {e}")
        
        # All models failed
        logger.error(f"All {len(attempted_models)} models failed. Last error: {last_error}")
        
        return {
            "success": False,
            "error": f"All models failed. Last error: {last_error}",
            "model_used": None,
            "fallback_info": {
                "available": True,
                "attempted_models": attempted_models,
                "attempts_required": len(attempted_models),
                "all_failed": True
            }
        }
    
    def get_current_model_status(self) -> Dict[str, Any]:
        """Get status of the currently selected model.
        
        Returns:
            Dictionary with current model information
        """
        current_model = self._current_model or self.get_best_available_model()
        fallback_info = self.get_model_fallback_info()
        
        return {
            "current_model": current_model,
            "model_available": current_model is not None,
            "fallback_info": fallback_info,
            "service_available": self.is_available(),
            "total_models": len(self.get_available_models())
        }


# Singleton pattern for OllamaService
_ollama_service_instance = None

def get_ollama_service() -> 'OllamaService':
    """Get the singleton OllamaService instance.
    
    Returns:
        The singleton OllamaService instance
    """
    global _ollama_service_instance
    if _ollama_service_instance is None:
        _ollama_service_instance = OllamaService()
    return _ollama_service_instance

# Backward compatibility
ollama_service = get_ollama_service()