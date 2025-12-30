"""
LLM Model Manager for Ollama integration
Manages available models, handles model switching, and provides fallback models
"""

import logging
import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from dataclasses import dataclass, field

try:
    from .ollama_service import OllamaService
    OLLAMA_SERVICE_AVAILABLE = True
except ImportError:
    OLLAMA_SERVICE_AVAILABLE = False

logger = logging.getLogger(__name__)

@dataclass
class ModelInfo:
    """Information about an available model"""
    name: str
    size: int
    parameter_size: str
    quantization: str
    modified_at: str
    available: bool = True
    tested: bool = False
    test_result: Optional[Dict[str, Any]] = None
    performance_score: float = 0.0

@dataclass
class ModelManagerStatus:
    """Status of the model manager"""
    ollama_connected: bool
    total_models: int
    available_models: int
    preferred_model: Optional[str]
    fallback_models: List[str]
    last_update: datetime
    models: Dict[str, ModelInfo] = field(default_factory=dict)

class LLMModelManager:
    """
    Manages Ollama models for PCB Agent v2 LLM integration.
    
    Features:
    - Model discovery and availability checking
    - Automatic fallback model selection
    - Performance testing and scoring
    - Model health monitoring
    - Preferred model management
    """
    
    def __init__(self, preferred_models: List[str] = None):
        self.ollama_service: Optional[OllamaService] = None
        self.preferred_models = preferred_models or [
            "llama4:scout",
            "llama3.1:latest", 
            "llama3:latest",
            "codellama:latest",
            "mistral:latest"
        ]
        self.models: Dict[str, ModelInfo] = {}
        self.last_discovery = None
        self.discovery_interval = timedelta(minutes=5)
        self._lock = asyncio.Lock()
    
    async def initialize(self) -> bool:
        """Initialize the model manager"""
        try:
            if not OLLAMA_SERVICE_AVAILABLE:
                logger.warning("Ollama service not available - model manager disabled")
                return False
                
            self.ollama_service = OllamaService()
            await self.discover_models()
            return True
        except Exception as e:
            logger.error(f"Failed to initialize model manager: {e}")
            return False
    
    async def discover_models(self, force: bool = False) -> Dict[str, ModelInfo]:
        """
        Discover available models from Ollama.
        
        Args:
            force: Force rediscovery even if cache is fresh
            
        Returns:
            Dictionary of discovered models
        """
        async with self._lock:
            # Check if we need to rediscover
            if (not force and 
                self.last_discovery and 
                datetime.now() - self.last_discovery < self.discovery_interval):
                return self.models
            
            try:
                if not self.ollama_service:
                    raise Exception("Ollama service not initialized")
                
                # Check connection first
                connection_status = await self.ollama_service.check_connection()
                if not connection_status["available"]:
                    logger.warning("Ollama service not available for model discovery")
                    return {}
                
                # Get model list
                raw_models = await self.ollama_service.list_models()
                
                # Convert to ModelInfo objects
                discovered_models = {}
                for model_data in raw_models:
                    model_info = ModelInfo(
                        name=model_data["name"],
                        size=model_data["size"],
                        parameter_size=model_data.get("parameter_size", "unknown"),
                        quantization=model_data.get("quantization", "unknown"),
                        modified_at=model_data.get("modified_at", ""),
                        available=True
                    )
                    discovered_models[model_data["name"]] = model_info
                
                self.models = discovered_models
                self.last_discovery = datetime.now()
                
                logger.info(f"Discovered {len(discovered_models)} models: {list(discovered_models.keys())}")
                return discovered_models
                
            except Exception as e:
                logger.error(f"Model discovery failed: {e}")
                return {}
    
    async def test_model_performance(self, model_name: str) -> Dict[str, Any]:
        """
        Test a model's performance with a sample PCB-related query.
        
        Args:
            model_name: Name of the model to test
            
        Returns:
            Performance test results
        """
        try:
            if not self.ollama_service:
                raise Exception("Ollama service not initialized")
            
            # Test prompt focused on PCB design
            test_prompt = """What is a resistor and how is it used in PCB design? 
            Provide a brief technical explanation suitable for circuit design."""
            
            start_time = datetime.now()
            
            response = await self.ollama_service.generate(
                model=model_name,
                prompt=test_prompt,
                temperature=0.3,
                max_tokens=150
            )
            
            end_time = datetime.now()
            generation_time = (end_time - start_time).total_seconds()
            
            if response["success"]:
                # Score based on response quality and speed
                response_length = len(response["response"])
                
                # Basic scoring (can be enhanced with more sophisticated metrics)
                length_score = min(response_length / 200, 1.0)  # Prefer 200+ char responses
                speed_score = max(0, 1.0 - (generation_time / 10.0))  # Prefer < 10s responses
                
                # Check for technical content
                technical_keywords = ["resistor", "circuit", "pcb", "current", "voltage", "electronic"]
                keyword_score = sum(1 for keyword in technical_keywords 
                                  if keyword.lower() in response["response"].lower()) / len(technical_keywords)
                
                overall_score = (length_score * 0.3 + speed_score * 0.4 + keyword_score * 0.3)
                
                test_result = {
                    "success": True,
                    "generation_time": generation_time,
                    "response_length": response_length,
                    "overall_score": overall_score,
                    "length_score": length_score,
                    "speed_score": speed_score,
                    "keyword_score": keyword_score,
                    "response_preview": response["response"][:100] + "..." if response_length > 100 else response["response"]
                }
                
                # Update model info
                if model_name in self.models:
                    self.models[model_name].tested = True
                    self.models[model_name].test_result = test_result
                    self.models[model_name].performance_score = overall_score
                
                logger.info(f"Model {model_name} performance test: score={overall_score:.2f}, time={generation_time:.1f}s")
                return test_result
            else:
                test_result = {
                    "success": False,
                    "error": response.get("error", "Unknown error"),
                    "generation_time": generation_time
                }
                
                if model_name in self.models:
                    self.models[model_name].tested = True
                    self.models[model_name].test_result = test_result
                    self.models[model_name].performance_score = 0.0
                
                return test_result
                
        except Exception as e:
            logger.error(f"Performance test failed for {model_name}: {e}")
            test_result = {
                "success": False,
                "error": str(e),
                "generation_time": 0
            }
            
            if model_name in self.models:
                self.models[model_name].tested = True
                self.models[model_name].test_result = test_result
                self.models[model_name].performance_score = 0.0
            
            return test_result
    
    async def get_best_available_model(self) -> Optional[str]:
        """
        Get the best available model based on preferences and performance.
        
        Returns:
            Name of the best available model, or None if none available
        """
        await self.discover_models()
        
        if not self.models:
            return None
        
        # First, try preferred models in order
        for preferred in self.preferred_models:
            if preferred in self.models and self.models[preferred].available:
                logger.info(f"Using preferred model: {preferred}")
                return preferred
        
        # If no preferred models, find the best performing tested model
        tested_models = [(name, info) for name, info in self.models.items() 
                        if info.tested and info.available and info.performance_score > 0]
        
        if tested_models:
            best_model = max(tested_models, key=lambda x: x[1].performance_score)
            logger.info(f"Using best performing model: {best_model[0]} (score: {best_model[1].performance_score:.2f})")
            return best_model[0]
        
        # Fall back to any available model
        available_models = [name for name, info in self.models.items() if info.available]
        if available_models:
            fallback = available_models[0]
            logger.info(f"Using fallback model: {fallback}")
            return fallback
        
        return None
    
    async def get_fallback_models(self, exclude: List[str] = None) -> List[str]:
        """
        Get a list of fallback models excluding specified ones.
        
        Args:
            exclude: Models to exclude from fallback list
            
        Returns:
            List of fallback model names
        """
        await self.discover_models()
        exclude = exclude or []
        
        fallbacks = []
        
        # Add preferred models first (excluding specified ones)
        for preferred in self.preferred_models:
            if (preferred in self.models and 
                self.models[preferred].available and 
                preferred not in exclude):
                fallbacks.append(preferred)
        
        # Add other available models
        for name, info in self.models.items():
            if (info.available and 
                name not in exclude and 
                name not in fallbacks):
                fallbacks.append(name)
        
        return fallbacks
    
    async def test_all_models(self) -> Dict[str, Dict[str, Any]]:
        """
        Test performance of all available models.
        
        Returns:
            Dictionary of model names to test results
        """
        await self.discover_models()
        
        results = {}
        for model_name in self.models.keys():
            logger.info(f"Testing model performance: {model_name}")
            results[model_name] = await self.test_model_performance(model_name)
            
            # Add small delay between tests to avoid overwhelming the service
            await asyncio.sleep(1)
        
        return results
    
    async def get_status(self) -> ModelManagerStatus:
        """
        Get comprehensive status of the model manager.
        
        Returns:
            ModelManagerStatus object with current state
        """
        await self.discover_models()
        
        # Check Ollama connection
        ollama_connected = False
        if self.ollama_service:
            try:
                connection_status = await self.ollama_service.check_connection()
                ollama_connected = connection_status["available"]
            except Exception:
                pass
        
        available_models = [name for name, info in self.models.items() if info.available]
        best_model = await self.get_best_available_model()
        fallback_models = await self.get_fallback_models(exclude=[best_model] if best_model else [])
        
        return ModelManagerStatus(
            ollama_connected=ollama_connected,
            total_models=len(self.models),
            available_models=len(available_models),
            preferred_model=best_model,
            fallback_models=fallback_models[:5],  # Limit to top 5 fallbacks
            last_update=self.last_discovery or datetime.now(),
            models=self.models.copy()
        )
    
    async def cleanup(self):
        """Clean up resources"""
        if self.ollama_service:
            try:
                await self.ollama_service.cleanup()
            except Exception as e:
                logger.warning(f"Error during cleanup: {e}")

# Global model manager instance
_model_manager: Optional[LLMModelManager] = None

async def get_model_manager() -> LLMModelManager:
    """Get or create the global model manager instance"""
    global _model_manager
    if _model_manager is None:
        _model_manager = LLMModelManager()
        await _model_manager.initialize()
    return _model_manager

async def get_best_model() -> Optional[str]:
    """Convenience function to get the best available model"""
    manager = await get_model_manager()
    return await manager.get_best_available_model()

async def test_model_connectivity() -> Dict[str, Any]:
    """Test connectivity and get model status"""
    try:
        manager = await get_model_manager()
        status = await manager.get_status()
        
        return {
            "success": status.ollama_connected,
            "total_models": status.total_models,
            "available_models": status.available_models,
            "preferred_model": status.preferred_model,
            "fallback_models": status.fallback_models,
            "last_update": status.last_update.isoformat(),
            "models": {
                name: {
                    "available": info.available,
                    "tested": info.tested,
                    "performance_score": info.performance_score,
                    "size": info.size
                }
                for name, info in status.models.items()
            }
        }
    except Exception as e:
        logger.error(f"Model connectivity test failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "total_models": 0,
            "available_models": 0,
            "preferred_model": None,
            "fallback_models": []
        }