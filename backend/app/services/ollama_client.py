"""
Ollama client manager for connecting to llama4:scout model.
Handles communication with Ollama server at localhost:11434.
"""

import logging
import time
import json
from typing import Dict, Any, Optional, List
import requests
import ollama
from requests.exceptions import ConnectionError, Timeout, RequestException

logger = logging.getLogger(__name__)

class OllamaClient:
    """
    Client for communicating with Ollama server and llama4:scout model.
    Handles connection management, prompt formatting, and response parsing.
    """
    
    def __init__(self, 
                 host: str = "localhost", 
                 port: int = 11434, 
                 model: str = "llama4:scout",
                 timeout: int = 180):
        """
        Initialize Ollama client.
        
        Args:
            host: Ollama server host
            port: Ollama server port
            model: Model name to use
            timeout: Request timeout in seconds (default 180 for slow LLM generation)
        """
        self.host = host
        self.port = port
        self.model = model
        self.timeout = timeout
        self.base_url = f"http://{host}:{port}"
        self.api_url = f"{self.base_url}/api"
        
        # Connection status
        self._is_connected = False
        self._model_available = False
        self._last_check = 0
        self._check_interval = 30  # Check every 30 seconds
        
        # Initialize connection
        self._check_connection()
        self._check_model_availability()
    
    def is_available(self) -> bool:
        """
        Check if Ollama and the model are available.
        
        Returns:
            True if both server and model are available
        """
        current_time = time.time()
        
        # Re-check periodically
        if current_time - self._last_check > self._check_interval:
            self._check_connection()
            if self._is_connected:
                self._check_model_availability()
            self._last_check = current_time
        
        return self._is_connected and self._model_available
    
    def _check_connection(self) -> bool:
        """Check connection to Ollama server."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            self._is_connected = response.status_code == 200
            
            if self._is_connected:
                logger.info(f"✅ Connected to Ollama at {self.base_url}")
            else:
                logger.warning(f"⚠️ Ollama server responded with status {response.status_code}")
                
        except ConnectionError:
            self._is_connected = False
            logger.warning(f"⚠️ Cannot connect to Ollama at {self.base_url}")
        except Timeout:
            self._is_connected = False
            logger.warning(f"⚠️ Timeout connecting to Ollama at {self.base_url}")
        except Exception as e:
            self._is_connected = False
            logger.warning(f"⚠️ Error connecting to Ollama: {e}")
        
        return self._is_connected
    
    def _check_model_availability(self) -> bool:
        """Check if the specified model is available."""
        if not self._is_connected:
            self._model_available = False
            return False
        
        try:
            # Get list of available models
            response = requests.get(f"{self.api_url}/tags", timeout=10)
            
            if response.status_code == 200:
                models_data = response.json()
                available_models = [model['name'] for model in models_data.get('models', [])]
                
                self._model_available = self.model in available_models
                
                if self._model_available:
                    logger.info(f"✅ Model {self.model} is available")
                else:
                    logger.warning(f"⚠️ Model {self.model} not found. Available models: {available_models}")
                    
                    # Try to pull the model if it's not available
                    if not self._model_available:
                        logger.info(f"🔄 Attempting to pull model {self.model}")
                        self._pull_model()
            else:
                self._model_available = False
                logger.warning(f"⚠️ Failed to get model list: {response.status_code}")
                
        except Exception as e:
            self._model_available = False
            logger.warning(f"⚠️ Error checking model availability: {e}")
        
        return self._model_available
    
    def _pull_model(self) -> bool:
        """Attempt to pull the model from Ollama registry."""
        try:
            logger.info(f"📥 Pulling model {self.model}...")
            
            # Use Ollama Python client for pulling
            ollama.pull(self.model)
            
            # Re-check model availability
            time.sleep(2)  # Give it a moment
            self._check_model_availability()
            
            if self._model_available:
                logger.info(f"✅ Successfully pulled model {self.model}")
                return True
            else:
                logger.warning(f"⚠️ Model pull completed but {self.model} still not available")
                return False
                
        except Exception as e:
            logger.error(f"❌ Failed to pull model {self.model}: {e}")
            return False
    
    def generate_response(self, 
                         prompt: str, 
                         temperature: float = 0.7,
                         max_tokens: Optional[int] = None,
                         stream: bool = False) -> str:
        """
        Generate response from the model.
        
        Args:
            prompt: Input prompt for the model
            temperature: Sampling temperature (0.0-1.0)
            max_tokens: Maximum tokens to generate
            stream: Whether to stream the response
            
        Returns:
            Generated response text
            
        Raises:
            Exception: If generation fails
        """
        if not self.is_available():
            raise Exception(f"Ollama server or model {self.model} not available")
        
        try:
            logger.info(f"🤖 Generating response with {self.model}")
            logger.debug(f"Prompt length: {len(prompt)} characters")
            
            # Prepare request data
            request_data = {
                'model': self.model,
                'prompt': prompt,
                'stream': stream,
                'options': {
                    'temperature': temperature
                }
            }
            
            if max_tokens:
                request_data['options']['num_predict'] = max_tokens
            
            # Make request to Ollama
            start_time = time.time()
            
            if stream:
                return self._generate_streaming(request_data)
            else:
                return self._generate_non_streaming(request_data)
                
        except Exception as e:
            logger.error(f"❌ Response generation failed: {e}")
            raise Exception(f"Failed to generate response: {str(e)}")
    
    def _generate_non_streaming(self, request_data: Dict[str, Any]) -> str:
        """Generate non-streaming response."""
        try:
            response = requests.post(
                f"{self.api_url}/generate",
                json=request_data,
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                response_data = response.json()
                generated_text = response_data.get('response', '')
                
                generation_time = time.time() - time.time()
                logger.info(f"✅ Response generated in {generation_time:.2f}s, length: {len(generated_text)}")
                
                return generated_text
            else:
                raise Exception(f"API returned status {response.status_code}: {response.text}")
                
        except Timeout:
            raise Exception(f"Request timed out after {self.timeout} seconds")
        except RequestException as e:
            raise Exception(f"Request failed: {str(e)}")
    
    def _generate_streaming(self, request_data: Dict[str, Any]) -> str:
        """Generate streaming response."""
        try:
            response = requests.post(
                f"{self.api_url}/generate",
                json=request_data,
                stream=True,
                timeout=self.timeout
            )
            
            if response.status_code == 200:
                full_response = ""
                
                for line in response.iter_lines():
                    if line:
                        try:
                            chunk_data = json.loads(line.decode('utf-8'))
                            chunk_text = chunk_data.get('response', '')
                            full_response += chunk_text
                            
                            # Check if done
                            if chunk_data.get('done', False):
                                break
                                
                        except json.JSONDecodeError:
                            logger.warning(f"⚠️ Failed to parse streaming chunk: {line}")
                            continue
                
                logger.info(f"✅ Streaming response completed, length: {len(full_response)}")
                return full_response
            else:
                raise Exception(f"Streaming API returned status {response.status_code}")
                
        except Exception as e:
            raise Exception(f"Streaming generation failed: {str(e)}")
    
    def list_models(self) -> List[str]:
        """
        Get list of available models.
        
        Returns:
            List of model names
        """
        if not self._is_connected:
            return []
        
        try:
            response = requests.get(f"{self.api_url}/tags", timeout=10)
            
            if response.status_code == 200:
                models_data = response.json()
                return [model['name'] for model in models_data.get('models', [])]
            else:
                logger.warning(f"⚠️ Failed to get model list: {response.status_code}")
                return []
                
        except Exception as e:
            logger.warning(f"⚠️ Error getting model list: {e}")
            return []
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        Get information about the current model.
        
        Returns:
            Model information dictionary
        """
        info = {
            'model_name': self.model,
            'host': self.host,
            'port': self.port,
            'connected': self._is_connected,
            'model_available': self._model_available,
            'base_url': self.base_url
        }
        
        if self._is_connected:
            try:
                response = requests.get(f"{self.api_url}/show", 
                                      json={'name': self.model}, 
                                      timeout=10)
                
                if response.status_code == 200:
                    model_data = response.json()
                    info.update({
                        'model_details': model_data.get('details', {}),
                        'model_size': model_data.get('size', 'Unknown'),
                        'model_family': model_data.get('details', {}).get('family', 'Unknown')
                    })
                    
            except Exception as e:
                logger.warning(f"⚠️ Could not get detailed model info: {e}")
        
        return info
    
    def test_connection(self) -> Dict[str, Any]:
        """
        Test connection and return comprehensive status.
        
        Returns:
            Test results dictionary
        """
        test_results = {
            'timestamp': time.time(),
            'server_reachable': False,
            'model_available': False,
            'test_generation': False,
            'available_models': [],
            'errors': []
        }
        
        # Test server connection
        try:
            self._check_connection()
            test_results['server_reachable'] = self._is_connected
            
            if self._is_connected:
                test_results['available_models'] = self.list_models()
                
                # Test model availability
                self._check_model_availability()
                test_results['model_available'] = self._model_available
                
                # Test generation if model is available
                if self._model_available:
                    try:
                        test_prompt = "Hello, this is a test. Please respond with 'Test successful.'"
                        response = self.generate_response(test_prompt, temperature=0.1)
                        
                        if response and len(response) > 0:
                            test_results['test_generation'] = True
                            test_results['test_response'] = response[:100]  # First 100 chars
                        else:
                            test_results['errors'].append("Generated response was empty")
                            
                    except Exception as e:
                        test_results['errors'].append(f"Generation test failed: {str(e)}")
                        
            else:
                test_results['errors'].append(f"Cannot connect to Ollama at {self.base_url}")
                
        except Exception as e:
            test_results['errors'].append(f"Connection test failed: {str(e)}")
        
        return test_results
    
    def optimize_prompt_for_model(self, prompt: str) -> str:
        """
        Optimize prompt for the specific model being used.
        
        Args:
            prompt: Original prompt
            
        Returns:
            Optimized prompt
        """
        # Add model-specific optimizations
        optimized_prompt = prompt
        
        # For llama4:scout, add clear instructions and formatting
        if "llama4" in self.model.lower() or "scout" in self.model.lower():
            optimized_prompt = f"""You are an expert assistant specializing in KiCad S-expression generation. 
Please provide detailed, accurate responses following the exact format requested.

{prompt}

Please ensure your response is:
1. Technically accurate for KiCad format
2. Complete and properly formatted
3. Following IEEE/IEC standards where applicable
4. Ready for direct use in KiCad software

Response:"""
        
        return optimized_prompt


if __name__ == "__main__":
    # Test the Ollama client
    client = OllamaClient(model="llama4:scout")
    
    print("🔧 Testing Ollama Client")
    print("=" * 50)
    
    # Test connection
    test_results = client.test_connection()
    
    print(f"Server reachable: {'✅' if test_results['server_reachable'] else '❌'}")
    print(f"Model available: {'✅' if test_results['model_available'] else '❌'}")
    print(f"Test generation: {'✅' if test_results['test_generation'] else '❌'}")
    
    if test_results['available_models']:
        print(f"Available models: {', '.join(test_results['available_models'])}")
    
    if test_results['errors']:
        print("Errors:")
        for error in test_results['errors']:
            print(f"  ❌ {error}")
    
    # Show model info
    model_info = client.get_model_info()
    print(f"\nModel Info:")
    print(f"  Name: {model_info['model_name']}")
    print(f"  Host: {model_info['host']}:{model_info['port']}")
    print(f"  Connected: {'✅' if model_info['connected'] else '❌'}")
    print(f"  Available: {'✅' if model_info['model_available'] else '❌'}")
    
    # Test simple generation if available
    if client.is_available():
        print(f"\n🤖 Testing simple generation...")
        try:
            response = client.generate_response(
                "What is a resistor in electronics? Answer in one sentence.",
                temperature=0.3
            )
            print(f"Response: {response[:200]}{'...' if len(response) > 200 else ''}")
        except Exception as e:
            print(f"❌ Generation failed: {e}")
    else:
        print(f"\n⚠️ Skipping generation test - client not available")