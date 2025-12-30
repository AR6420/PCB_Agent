"""
Ollama LLM Integration Service for PCB Design Assistance

This service provides intelligent PCB design assistance using Ollama models, 
with gpt-oss:120b as the primary high-performance model for advanced PCB analysis:

- Component recommendations and selection with advanced analysis
- Routing optimization suggestions with signal integrity considerations
- Design rule compliance checking with manufacturing constraints
- Layout optimization advice with thermal and EMI considerations  
- Technical documentation generation with industry standards

Primary Model: gpt-oss:120b - 120 billion parameter model optimized for technical and engineering tasks
"""

import asyncio
import json
import logging
import re
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
from enum import Enum

import httpx
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class QueryType(str, Enum):
    """Types of PCB design queries"""
    COMPONENT_RECOMMENDATION = "component_recommendation"
    ROUTING_OPTIMIZATION = "routing_optimization"
    DESIGN_RULE_CHECK = "design_rule_check"
    LAYOUT_OPTIMIZATION = "layout_optimization"
    TECHNICAL_DOCUMENTATION = "technical_documentation"
    GENERAL_ASSISTANCE = "general_assistance"


class LLMModel(str, Enum):
    """Available Ollama models for different tasks"""
    GPT_OSS_120B = "gpt-oss:120b"
    LLAMA3_1 = "llama3.1"
    MISTRAL = "mistral"
    CODELLAMA = "codellama"
    GEMMA = "gemma"
    QWEN = "qwen"


@dataclass
class PCBDesignContext:
    """Context information for PCB design queries"""
    project_name: str
    board_dimensions: Dict[str, float]
    layer_count: int
    component_count: int
    net_count: int
    design_rules: Dict[str, Any]
    frequency_range: Optional[str] = None
    power_requirements: Optional[Dict[str, Any]] = None
    environmental_constraints: Optional[Dict[str, Any]] = None


class LLMQuery(BaseModel):
    """LLM query request model"""
    query_type: QueryType
    user_query: str
    context: Optional[Dict[str, Any]] = None
    model: LLMModel = LLMModel.GPT_OSS_120B  # Primary high-performance model for advanced PCB analysis
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    max_tokens: int = Field(default=1000, ge=100, le=4000)


class LLMResponse(BaseModel):
    """LLM response model"""
    response: str
    confidence: float
    suggestions: List[str]
    references: List[str]
    follow_up_questions: List[str]
    estimated_time: Optional[str] = None
    complexity_rating: Optional[str] = None


class OllamaLLMService:
    """Service for interacting with Ollama LLM models with gpt-oss:120b as primary model.
    
    Provides advanced PCB design assistance using the gpt-oss:120b model (120 billion parameters)
    optimized for technical analysis, component selection, and engineering recommendations.
    """
    
    def __init__(self, base_url: str = "http://localhost:11434"):
        self.base_url = base_url.rstrip('/')
        self.client = httpx.AsyncClient(timeout=60.0)
        self.available_models: List[str] = []
        
    async def __aenter__(self):
        await self.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()
    
    async def initialize(self):
        """Initialize the service and check available models"""
        try:
            await self.check_ollama_connection()
            await self.load_available_models()
        except Exception as e:
            logger.error(f"Failed to initialize Ollama service: {e}")
            raise
    
    async def check_ollama_connection(self) -> bool:
        """Check if Ollama is running and accessible"""
        try:
            response = await self.client.get(f"{self.base_url}/api/version")
            response.raise_for_status()
            logger.info("Successfully connected to Ollama")
            return True
        except httpx.RequestError as e:
            logger.error(f"Failed to connect to Ollama at {self.base_url}: {e}")
            raise ConnectionError(f"Ollama not accessible at {self.base_url}")
        except httpx.HTTPStatusError as e:
            logger.error(f"Ollama returned error: {e}")
            raise
    
    async def load_available_models(self):
        """Load list of available models from Ollama"""
        try:
            response = await self.client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            
            data = response.json()
            self.available_models = [model['name'] for model in data.get('models', [])]
            logger.info(f"Available models: {self.available_models}")
            
        except Exception as e:
            logger.warning(f"Failed to load available models: {e}")
            self.available_models = []
    
    def _build_pcb_prompt(self, query: LLMQuery, context: Optional[PCBDesignContext] = None) -> str:
        """Build a specialized prompt for PCB design queries"""
        
        # Base system prompt for PCB design
        system_prompt = """You are an expert PCB design engineer with extensive knowledge of:
- Electronic component selection and specifications
- PCB layout optimization and routing strategies
- Design rule checking and compliance
- Signal integrity and power distribution
- Manufacturing considerations and constraints
- Industry standards (IPC, IEEE, etc.)

Provide detailed, practical advice with specific recommendations and explanations."""
        
        # Context-specific prompts
        context_prompts = {
            QueryType.COMPONENT_RECOMMENDATION: """
Focus on:
- Component specifications and compatibility
- Alternative part recommendations
- Supply chain considerations
- Cost-performance trade-offs
- Footprint and package considerations
""",
            QueryType.ROUTING_OPTIMIZATION: """
Focus on:
- Signal integrity considerations
- Minimizing crosstalk and interference
- Optimal trace routing strategies
- Via placement and layer transitions
- Impedance control and matching
""",
            QueryType.DESIGN_RULE_CHECK: """
Focus on:
- Manufacturing constraints and capabilities
- Minimum trace width and spacing
- Via size and drill requirements
- Component placement rules
- Electrical and thermal considerations
""",
            QueryType.LAYOUT_OPTIMIZATION: """
Focus on:
- Component placement strategies
- Thermal management considerations
- EMI/EMC compliance
- Assembly and testing accessibility
- Board space optimization
""",
            QueryType.TECHNICAL_DOCUMENTATION: """
Focus on:
- Clear technical specifications
- Assembly instructions and notes
- Testing and validation procedures
- Troubleshooting guidance
- Compliance certifications
"""
        }
        
        # Build context information
        context_info = ""
        if context:
            context_info = f"""
Current PCB Design Context:
- Project: {context.project_name}
- Board Size: {context.board_dimensions.get('width', 'N/A')} x {context.board_dimensions.get('height', 'N/A')} mm
- Layers: {context.layer_count}
- Components: {context.component_count}
- Nets: {context.net_count}
"""
            if context.frequency_range:
                context_info += f"- Frequency Range: {context.frequency_range}\n"
            if context.power_requirements:
                context_info += f"- Power Requirements: {context.power_requirements}\n"
        
        # Additional context from query
        query_context = ""
        if query.context:
            query_context = f"\nAdditional Context: {json.dumps(query.context, indent=2)}"
        
        # Combine all parts
        full_prompt = f"""{system_prompt}

{context_prompts.get(query.query_type, "")}

{context_info}

{query_context}

User Query: {query.user_query}

Please provide a detailed response with:
1. Direct answer to the query
2. Specific recommendations and suggestions
3. Potential risks or considerations
4. Follow-up questions for clarification
5. Estimated implementation time/complexity if applicable

Format your response clearly with sections and bullet points where appropriate."""
        
        return full_prompt
    
    async def generate_response(self, query: LLMQuery, context: Optional[PCBDesignContext] = None) -> LLMResponse:
        """Generate a response using the specified LLM model"""
        try:
            # Check if model is available
            if query.model.value not in self.available_models:
                # Try to pull the model
                await self.pull_model(query.model.value)
            
            # Build the prompt
            prompt = self._build_pcb_prompt(query, context)
            
            # Prepare the request
            request_data = {
                "model": query.model.value,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": query.temperature,
                    "num_predict": query.max_tokens,
                    "top_k": 40,
                    "top_p": 0.9,
                    "repeat_penalty": 1.1
                }
            }
            
            # Make the request
            response = await self.client.post(
                f"{self.base_url}/api/generate",
                json=request_data,
                timeout=120.0
            )
            response.raise_for_status()
            
            # Parse the response
            result = response.json()
            generated_text = result.get("response", "")
            
            # Extract structured information from the response
            return self._parse_llm_response(generated_text, query.query_type)
            
        except Exception as e:
            logger.error(f"Failed to generate LLM response: {e}")
            raise
    
    async def pull_model(self, model_name: str):
        """Pull a model from Ollama if not available locally"""
        try:
            logger.info(f"Pulling model: {model_name}")
            
            request_data = {"name": model_name}
            
            response = await self.client.post(
                f"{self.base_url}/api/pull",
                json=request_data,
                timeout=300.0  # 5 minutes for model download
            )
            response.raise_for_status()
            
            # Update available models
            await self.load_available_models()
            
        except Exception as e:
            logger.error(f"Failed to pull model {model_name}: {e}")
            raise
    
    def _parse_llm_response(self, response_text: str, query_type: QueryType) -> LLMResponse:
        """Parse and structure the LLM response"""
        
        # Extract suggestions (lines starting with bullet points, numbers, or "Recommendation:")
        suggestions = []
        lines = response_text.split('\n')
        
        for line in lines:
            line = line.strip()
            if (line.startswith('•') or line.startswith('-') or 
                line.startswith('*') or re.match(r'^\d+\.', line) or
                'recommend' in line.lower() or 'suggest' in line.lower()):
                suggestions.append(line)
        
        # Extract follow-up questions
        follow_up_questions = []
        for line in lines:
            line = line.strip()
            if line.endswith('?') and len(line) > 10:
                follow_up_questions.append(line)
        
        # Extract references (URLs, standards, part numbers)
        references = []
        for line in lines:
            if any(ref in line.lower() for ref in ['ipc-', 'ieee', 'http', 'www', 'spec', 'standard']):
                references.append(line.strip())
        
        # Estimate confidence based on response characteristics
        confidence = 0.8  # Base confidence
        if len(suggestions) > 3:
            confidence += 0.1
        if len(references) > 0:
            confidence += 0.1
        if len(response_text) > 500:
            confidence += 0.05
        
        confidence = min(confidence, 1.0)
        
        # Extract time/complexity estimates
        estimated_time = None
        complexity_rating = None
        
        for line in lines:
            line_lower = line.lower()
            if 'time' in line_lower and any(unit in line_lower for unit in ['hour', 'day', 'week', 'minute']):
                estimated_time = line.strip()
            if any(complexity in line_lower for complexity in ['simple', 'complex', 'moderate', 'difficult', 'easy']):
                complexity_rating = line.strip()
        
        return LLMResponse(
            response=response_text,
            confidence=confidence,
            suggestions=suggestions[:10],  # Limit to top 10
            references=references[:5],     # Limit to top 5
            follow_up_questions=follow_up_questions[:3],  # Limit to top 3
            estimated_time=estimated_time,
            complexity_rating=complexity_rating
        )
    
    async def batch_query(self, queries: List[LLMQuery], context: Optional[PCBDesignContext] = None) -> List[LLMResponse]:
        """Process multiple queries in batch"""
        tasks = [self.generate_response(query, context) for query in queries]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle exceptions
        responses = []
        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Batch query failed: {result}")
                responses.append(LLMResponse(
                    response=f"Error processing query: {str(result)}",
                    confidence=0.0,
                    suggestions=[],
                    references=[],
                    follow_up_questions=[]
                ))
            else:
                responses.append(result)
        
        return responses
    
    async def get_component_recommendations(self, 
                                         component_type: str, 
                                         specifications: Dict[str, Any],
                                         context: Optional[PCBDesignContext] = None) -> LLMResponse:
        """Get component recommendations for specific requirements"""
        
        query = LLMQuery(
            query_type=QueryType.COMPONENT_RECOMMENDATION,
            user_query=f"Recommend suitable {component_type} components with specifications: {json.dumps(specifications, indent=2)}",
            context=specifications,
            model=LLMModel.GPT_OSS_120B
        )
        
        return await self.generate_response(query, context)
    
    async def get_routing_suggestions(self, 
                                    routing_constraints: Dict[str, Any],
                                    context: Optional[PCBDesignContext] = None) -> LLMResponse:
        """Get routing optimization suggestions"""
        
        query = LLMQuery(
            query_type=QueryType.ROUTING_OPTIMIZATION,
            user_query=f"Provide routing optimization suggestions for constraints: {json.dumps(routing_constraints, indent=2)}",
            context=routing_constraints,
            model=LLMModel.GPT_OSS_120B
        )
        
        return await self.generate_response(query, context)
    
    async def check_design_rules(self, 
                               design_data: Dict[str, Any],
                               context: Optional[PCBDesignContext] = None) -> LLMResponse:
        """Check design against manufacturing rules"""
        
        query = LLMQuery(
            query_type=QueryType.DESIGN_RULE_CHECK,
            user_query=f"Check this PCB design against manufacturing rules: {json.dumps(design_data, indent=2)}",
            context=design_data,
            model=LLMModel.GPT_OSS_120B
        )
        
        return await self.generate_response(query, context)
    
    async def optimize_layout(self, 
                            layout_data: Dict[str, Any],
                            context: Optional[PCBDesignContext] = None) -> LLMResponse:
        """Get layout optimization suggestions"""
        
        query = LLMQuery(
            query_type=QueryType.LAYOUT_OPTIMIZATION,
            user_query=f"Suggest layout optimizations for: {json.dumps(layout_data, indent=2)}",
            context=layout_data,
            model=LLMModel.GPT_OSS_120B
        )
        
        return await self.generate_response(query, context)
    
    async def generate_documentation(self, 
                                   design_data: Dict[str, Any],
                                   doc_type: str = "assembly_instructions",
                                   context: Optional[PCBDesignContext] = None) -> LLMResponse:
        """Generate technical documentation"""
        
        query = LLMQuery(
            query_type=QueryType.TECHNICAL_DOCUMENTATION,
            user_query=f"Generate {doc_type} documentation for: {json.dumps(design_data, indent=2)}",
            context={"doc_type": doc_type, "design_data": design_data},
            model=LLMModel.GPT_OSS_120B
        )
        
        return await self.generate_response(query, context)


# Utility functions for easy integration
async def create_llm_service() -> OllamaLLMService:
    """Create and initialize an LLM service instance"""
    service = OllamaLLMService()
    await service.initialize()
    return service


async def quick_pcb_query(user_query: str, 
                         query_type: QueryType = QueryType.GENERAL_ASSISTANCE,
                         context: Optional[Dict[str, Any]] = None) -> str:
    """Quick utility function for simple PCB queries"""
    async with OllamaLLMService() as service:
        query = LLMQuery(
            query_type=query_type,
            user_query=user_query,
            context=context
        )
        response = await service.generate_response(query)
        return response.response


# Example usage and testing
if __name__ == "__main__":
    import asyncio
    
    async def test_service():
        """Test the LLM service"""
        try:
            async with OllamaLLMService() as service:
                # Test component recommendation
                context = PCBDesignContext(
                    project_name="Test Board",
                    board_dimensions={"width": 100, "height": 80},
                    layer_count=4,
                    component_count=25,
                    net_count=50,
                    design_rules={"min_trace_width": 0.1, "min_clearance": 0.1}
                )
                
                response = await service.get_component_recommendations(
                    component_type="microcontroller",
                    specifications={
                        "voltage": "3.3V",
                        "frequency": "up to 100MHz",
                        "gpio_pins": "minimum 20",
                        "package": "QFN or LQFP"
                    },
                    context=context
                )
                
                print("Component Recommendations:")
                print(f"Response: {response.response}")
                print(f"Confidence: {response.confidence}")
                print(f"Suggestions: {response.suggestions}")
                
        except Exception as e:
            print(f"Test failed: {e}")
    
    # Run the test
    asyncio.run(test_service())