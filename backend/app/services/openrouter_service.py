"""
OpenRouter API Service - Cloud-based LLM Integration

Provides easy access to OpenRouter API for cloud-based LLM models without local Ollama.
Supports Kimi-K2 and other OpenRouter models with proper error handling.
"""

import logging
import os
from typing import Dict, Any, Optional, List
from datetime import datetime

# Import configuration
from app.core.config import settings

# LangSmith monitoring (optional)
try:
    from langsmith import traceable
    LANGSMITH_AVAILABLE = True
except ImportError:
    # Decorator no-op if LangSmith not available
    def traceable(*args, **kwargs):
        def decorator(func):
            return func
        return decorator
    LANGSMITH_AVAILABLE = False

# LangChain OpenAI package for API-based LLMs
try:
    from langchain_openai import ChatOpenAI
    LANGCHAIN_OPENAI_AVAILABLE = True
except ImportError:
    LANGCHAIN_OPENAI_AVAILABLE = False
    ChatOpenAI = None
    logging.warning("langchain-openai not available. Install with: pip install langchain-openai")

logger = logging.getLogger(__name__)


class OpenRouterService:
    """
    OpenRouter API Service for cloud-based LLM access.

    Features:
    - No local Ollama required
    - Cloud-based model access (Kimi-K2, GPT-4, etc.)
    - Automatic error handling and retry logic
    - Configurable timeout and token limits

    Usage:
        service = OpenRouterService()
        response = service.generate(prompt="Your prompt here")
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[int] = None,
        max_tokens: Optional[int] = None
    ):
        """
        Initialize OpenRouter service.

        Args:
            api_key: OpenRouter API key (defaults to settings.OPENROUTER_API_KEY)
            model: Model name (defaults to settings.OPENROUTER_DEFAULT_MODEL)
            timeout: Request timeout in seconds (defaults to settings.OPENROUTER_TIMEOUT)
            max_tokens: Maximum tokens in response (defaults to settings.OPENROUTER_MAX_TOKENS)
        """
        if not LANGCHAIN_OPENAI_AVAILABLE:
            raise ImportError(
                "langchain-openai is required for OpenRouter service. "
                "Install with: pip install langchain-openai"
            )

        # Load configuration from settings or parameters
        self.api_key = api_key or settings.OPENROUTER_API_KEY
        self.model = model or settings.OPENROUTER_DEFAULT_MODEL
        self.base_url = settings.OPENROUTER_BASE_URL
        self.timeout = timeout or settings.OPENROUTER_TIMEOUT
        self.max_tokens = max_tokens or settings.OPENROUTER_MAX_TOKENS

        # Validate API key
        if not self.api_key:
            raise ValueError(
                "OpenRouter API key not found. Set OPENROUTER_API_KEY in .env file or pass api_key parameter."
            )

        # Initialize LLM client
        self.llm = self._initialize_client()

        logger.info(f"OpenRouter service initialized: model={self.model}, timeout={self.timeout}s")

    def _initialize_client(self) -> ChatOpenAI:
        """Initialize ChatOpenAI client for OpenRouter."""
        try:
            client = ChatOpenAI(
                model=self.model,
                api_key=self.api_key,
                base_url=self.base_url,
                temperature=0.1,  # Low temperature for consistent technical responses
                timeout=self.timeout,
                max_tokens=self.max_tokens,
                default_headers={
                    "HTTP-Referer": "https://pcb-agent.local",  # Required by OpenRouter
                    "X-Title": "PCB Agent v2"  # Optional but recommended
                }
            )
            logger.info(f"✓ OpenRouter client initialized: {self.model}")
            return client
        except Exception as e:
            logger.error(f"Failed to initialize OpenRouter client: {e}")
            raise

    @traceable(
        name="openrouter-generate",
        tags=["openrouter", "cloud-llm", "generation"],
        metadata={"provider": "openrouter"}
    )
    def generate(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        temperature: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Generate response from OpenRouter API.

        Args:
            prompt: User prompt/question
            system_prompt: Optional system prompt for context
            temperature: Override default temperature (0.1)

        Returns:
            Dict with:
                - success: bool
                - response: str (generated text)
                - model: str (model used)
                - tokens: dict (usage statistics)
                - error: str (if failed)
        """
        try:
            logger.info(f"Generating response via OpenRouter ({self.model})")
            logger.debug(f"Prompt length: {len(prompt)} chars")

            # Prepare messages
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            # Override temperature if provided
            if temperature is not None:
                original_temp = self.llm.temperature
                self.llm.temperature = temperature

            # Generate response
            start_time = datetime.now()
            response = self.llm.invoke(messages)
            elapsed = (datetime.now() - start_time).total_seconds()

            # Restore original temperature
            if temperature is not None:
                self.llm.temperature = original_temp

            # Extract response content
            response_text = response.content if hasattr(response, 'content') else str(response)

            # Extract token usage if available
            tokens = {}
            if hasattr(response, 'response_metadata') and response.response_metadata:
                usage = response.response_metadata.get('token_usage', {})
                tokens = {
                    'prompt_tokens': usage.get('prompt_tokens', 0),
                    'completion_tokens': usage.get('completion_tokens', 0),
                    'total_tokens': usage.get('total_tokens', 0)
                }

            logger.info(f"✓ Response generated: {len(response_text)} chars in {elapsed:.2f}s")
            if tokens:
                logger.info(f"  Token usage: {tokens.get('total_tokens', 0)} total "
                          f"({tokens.get('prompt_tokens', 0)} prompt + {tokens.get('completion_tokens', 0)} completion)")

            return {
                'success': True,
                'response': response_text,
                'model': self.model,
                'tokens': tokens,
                'elapsed_seconds': elapsed
            }

        except Exception as e:
            logger.error(f"OpenRouter generation failed: {e}")
            return {
                'success': False,
                'response': None,
                'model': self.model,
                'error': str(e)
            }

    @traceable(
        name="openrouter-batch-generate",
        tags=["openrouter", "cloud-llm", "batch"],
        metadata={"provider": "openrouter"}
    )
    def batch_generate(
        self,
        prompts: List[str],
        system_prompt: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate responses for multiple prompts.

        Args:
            prompts: List of user prompts
            system_prompt: Optional system prompt for all requests

        Returns:
            List of response dictionaries
        """
        logger.info(f"Processing {len(prompts)} prompts in batch")
        results = []

        for i, prompt in enumerate(prompts):
            logger.debug(f"Processing prompt {i+1}/{len(prompts)}")
            result = self.generate(prompt, system_prompt)
            results.append(result)

        success_count = sum(1 for r in results if r['success'])
        logger.info(f"Batch complete: {success_count}/{len(prompts)} successful")

        return results

    def is_available(self) -> bool:
        """
        Check if OpenRouter service is available.

        Returns:
            True if service is available, False otherwise
        """
        try:
            # Simple test request
            test_result = self.generate("Test", temperature=0.0)
            return test_result['success']
        except Exception as e:
            logger.warning(f"OpenRouter availability check failed: {e}")
            return False

    def get_status(self) -> Dict[str, Any]:
        """
        Get service status and configuration.

        Returns:
            Dict with service status information
        """
        return {
            'available': LANGCHAIN_OPENAI_AVAILABLE,
            'model': self.model,
            'base_url': self.base_url,
            'timeout': self.timeout,
            'max_tokens': self.max_tokens,
            'api_key_configured': bool(self.api_key),
            'service_ready': self.is_available()
        }


def get_openrouter_service(
    api_key: Optional[str] = None,
    model: Optional[str] = None
) -> OpenRouterService:
    """
    Factory function to create OpenRouter service instance.

    Args:
        api_key: Optional API key override
        model: Optional model override

    Returns:
        OpenRouterService instance
    """
    return OpenRouterService(api_key=api_key, model=model)


# Module-level singleton for convenience
_openrouter_service_instance: Optional[OpenRouterService] = None

def get_default_openrouter_service() -> OpenRouterService:
    """
    Get or create default OpenRouter service instance (singleton).

    Returns:
        Default OpenRouterService instance
    """
    global _openrouter_service_instance

    if _openrouter_service_instance is None:
        _openrouter_service_instance = OpenRouterService()

    return _openrouter_service_instance
