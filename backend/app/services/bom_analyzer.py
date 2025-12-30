"""
LLM-Powered BOM Analysis Service

This service provides intelligent BOM (Bill of Materials) analysis using Ollama LLM:
- Component compatibility analysis
- Missing component detection
- Alternative part recommendations
- Design issue identification
- Intelligent component grouping and placement suggestions
- Cost optimization recommendations
- Supply chain risk assessment
"""

import asyncio
import json
import logging
from typing import Dict, List, Optional, Any, Tuple, Set
from dataclasses import dataclass
from enum import Enum
from datetime import datetime

from pydantic import BaseModel, Field

from .llm_service import OllamaLLMService, LLMQuery, QueryType, LLMModel, PCBDesignContext
from ..models.bom import BOMComponent, BOMProcessingResult

logger = logging.getLogger(__name__)


class AnalysisType(str, Enum):
    """Types of BOM analysis"""
    COMPATIBILITY_CHECK = "compatibility_check"
    MISSING_COMPONENTS = "missing_components"
    ALTERNATIVE_PARTS = "alternative_parts"
    DESIGN_ISSUES = "design_issues"
    PLACEMENT_OPTIMIZATION = "placement_optimization"
    COST_OPTIMIZATION = "cost_optimization"
    SUPPLY_CHAIN_RISK = "supply_chain_risk"
    COMPONENT_GROUPING = "component_grouping"


class RiskLevel(str, Enum):
    """Risk levels for analysis results"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class ComponentAnalysis:
    """Analysis result for a single component"""
    component_id: str
    component_name: str
    analysis_type: AnalysisType
    risk_level: RiskLevel
    issues: List[str]
    recommendations: List[str]
    alternative_parts: List[Dict[str, Any]]
    compatibility_score: float
    confidence: float


@dataclass
class BOMAnalysisResult:
    """Complete BOM analysis result"""
    analysis_id: str
    timestamp: datetime
    total_components: int
    analyzed_components: int
    overall_risk_level: RiskLevel
    overall_score: float
    component_analyses: List[ComponentAnalysis]
    summary: str
    recommendations: List[str]
    missing_components: List[Dict[str, Any]]
    cost_analysis: Optional[Dict[str, Any]] = None
    supply_chain_risks: List[Dict[str, Any]] = None


class BOMAnalysisRequest(BaseModel):
    """BOM analysis request model"""
    components: List[Dict[str, Any]]
    analysis_types: List[AnalysisType]
    pcb_context: Optional[Dict[str, Any]] = None
    target_cost: Optional[float] = None
    target_volume: Optional[int] = None
    lead_time_requirements: Optional[int] = None  # days
    quality_requirements: Optional[str] = None
    environmental_constraints: Optional[Dict[str, Any]] = None


class LLMBOMAnalyzer:
    """LLM-powered BOM analyzer"""
    
    def __init__(self, llm_service: Optional[OllamaLLMService] = None):
        self.llm_service = llm_service
        self.component_database = {}  # Cache for component information
        self.analysis_cache = {}  # Cache for analysis results
        
    async def __aenter__(self):
        if not self.llm_service:
            self.llm_service = OllamaLLMService()
            await self.llm_service.initialize()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.llm_service:
            await self.llm_service.client.aclose()
    
    async def analyze_bom(self, request: BOMAnalysisRequest) -> BOMAnalysisResult:
        """Perform comprehensive BOM analysis"""
        try:
            analysis_id = f"bom_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            # Initialize result
            result = BOMAnalysisResult(
                analysis_id=analysis_id,
                timestamp=datetime.now(),
                total_components=len(request.components),
                analyzed_components=0,
                overall_risk_level=RiskLevel.LOW,
                overall_score=0.0,
                component_analyses=[],
                summary="",
                recommendations=[],
                missing_components=[],
                supply_chain_risks=[]
            )
            
            # Process each analysis type
            for analysis_type in request.analysis_types:
                await self._perform_analysis_type(analysis_type, request, result)
            
            # Generate overall summary and recommendations
            await self._generate_overall_summary(result, request)
            
            # Calculate overall scores and risk levels
            self._calculate_overall_metrics(result)
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to analyze BOM: {e}")
            raise
    
    async def _perform_analysis_type(self, 
                                   analysis_type: AnalysisType, 
                                   request: BOMAnalysisRequest,
                                   result: BOMAnalysisResult):
        """Perform specific type of analysis"""
        
        if analysis_type == AnalysisType.COMPATIBILITY_CHECK:
            await self._analyze_compatibility(request, result)
        elif analysis_type == AnalysisType.MISSING_COMPONENTS:
            await self._detect_missing_components(request, result)
        elif analysis_type == AnalysisType.ALTERNATIVE_PARTS:
            await self._find_alternative_parts(request, result)
        elif analysis_type == AnalysisType.DESIGN_ISSUES:
            await self._identify_design_issues(request, result)
        elif analysis_type == AnalysisType.PLACEMENT_OPTIMIZATION:
            await self._optimize_placement(request, result)
        elif analysis_type == AnalysisType.COST_OPTIMIZATION:
            await self._optimize_cost(request, result)
        elif analysis_type == AnalysisType.SUPPLY_CHAIN_RISK:
            await self._assess_supply_chain_risk(request, result)
        elif analysis_type == AnalysisType.COMPONENT_GROUPING:
            await self._group_components(request, result)
    
    async def _analyze_compatibility(self, request: BOMAnalysisRequest, result: BOMAnalysisResult):
        """Analyze component compatibility"""
        
        # Build component compatibility query
        components_summary = self._build_components_summary(request.components)
        
        query = LLMQuery(
            query_type=QueryType.COMPONENT_RECOMMENDATION,
            user_query=f"""
Analyze the compatibility of these components in a PCB design:

{components_summary}

Check for:
1. Voltage level compatibility
2. Current requirements vs. supply capabilities
3. Signal integrity issues
4. Thermal considerations
5. Package and footprint conflicts
6. Interface compatibility (SPI, I2C, UART, etc.)
7. Power domain compatibility

Provide specific compatibility scores (0-1) and identify any potential issues.
""",
            context={"components": request.components, "pcb_context": request.pcb_context},
            model=LLMModel.LLAMA3_1
        )
        
        response = await self.llm_service.generate_response(query)
        
        # Parse compatibility analysis
        compatibility_analyses = self._parse_compatibility_response(response.response, request.components)
        
        for analysis in compatibility_analyses:
            result.component_analyses.append(analysis)
    
    async def _detect_missing_components(self, request: BOMAnalysisRequest, result: BOMAnalysisResult):
        """Detect potentially missing components"""
        
        components_summary = self._build_components_summary(request.components)
        
        query = LLMQuery(
            query_type=QueryType.COMPONENT_RECOMMENDATION,
            user_query=f"""
Analyze this BOM for potentially missing components:

{components_summary}

PCB Context: {json.dumps(request.pcb_context, indent=2) if request.pcb_context else 'Not provided'}

Check for commonly missing components:
1. Decoupling capacitors for each power pin
2. Pull-up/pull-down resistors for digital signals
3. Termination resistors for high-speed signals
4. ESD protection devices
5. Power supply filtering components
6. Crystal oscillators and load capacitors
7. Reset circuits and buttons
8. Power indicators (LEDs)
9. Test points and connectors
10. Bypass capacitors for analog circuits

Provide specific recommendations for missing components with part specifications.
""",
            context={"components": request.components, "pcb_context": request.pcb_context},
            model=LLMModel.LLAMA3_1
        )
        
        response = await self.llm_service.generate_response(query)
        
        # Parse missing components
        missing_components = self._parse_missing_components_response(response.response)
        result.missing_components.extend(missing_components)
    
    async def _find_alternative_parts(self, request: BOMAnalysisRequest, result: BOMAnalysisResult):
        """Find alternative parts for cost or availability optimization"""
        
        for component in request.components:
            if not component.get('part_number'):
                continue
                
            query = LLMQuery(
                query_type=QueryType.COMPONENT_RECOMMENDATION,
                user_query=f"""
Find alternative parts for: {component.get('part_number')} ({component.get('description', '')})

Component specifications:
- Value: {component.get('value', 'N/A')}
- Package: {component.get('package', 'N/A')}
- Tolerance: {component.get('tolerance', 'N/A')}
- Voltage Rating: {component.get('voltage_rating', 'N/A')}
- Current Rating: {component.get('current_rating', 'N/A')}

Requirements:
- Target cost: {request.target_cost if request.target_cost else 'No specific target'}
- Volume: {request.target_volume if request.target_volume else 'Not specified'}
- Lead time: {request.lead_time_requirements if request.lead_time_requirements else 'No requirement'}

Provide 3-5 alternative parts with:
1. Part number and manufacturer
2. Key specifications comparison
3. Cost comparison (if available)
4. Availability status
5. Compatibility notes
""",
                context={"component": component, "requirements": request.dict()},
                model=LLMModel.LLAMA3_1
            )
            
            response = await self.llm_service.generate_response(query)
            
            # Parse alternatives
            alternatives = self._parse_alternatives_response(response.response)
            
            # Add to component analysis
            analysis = ComponentAnalysis(
                component_id=component.get('id', ''),
                component_name=component.get('part_number', ''),
                analysis_type=AnalysisType.ALTERNATIVE_PARTS,
                risk_level=RiskLevel.LOW,
                issues=[],
                recommendations=[f"Found {len(alternatives)} alternative parts"],
                alternative_parts=alternatives,
                compatibility_score=1.0,
                confidence=response.confidence
            )
            
            result.component_analyses.append(analysis)
    
    async def _identify_design_issues(self, request: BOMAnalysisRequest, result: BOMAnalysisResult):
        """Identify potential design issues"""
        
        components_summary = self._build_components_summary(request.components)
        
        query = LLMQuery(
            query_type=QueryType.DESIGN_RULE_CHECK,
            user_query=f"""
Identify potential design issues in this BOM:

{components_summary}

PCB Context: {json.dumps(request.pcb_context, indent=2) if request.pcb_context else 'Not provided'}

Check for:
1. Power budget issues (supply vs. consumption)
2. Signal integrity problems
3. Thermal management concerns
4. EMI/EMC compliance issues
5. Component placement conflicts
6. Manufacturing and assembly challenges
7. Reliability concerns
8. Cost optimization opportunities
9. Obsolescence risks
10. Regulatory compliance issues

Provide specific issues with severity levels and recommendations.
""",
            context={"components": request.components, "pcb_context": request.pcb_context},
            model=LLMModel.LLAMA3_1
        )
        
        response = await self.llm_service.generate_response(query)
        
        # Parse design issues
        design_issues = self._parse_design_issues_response(response.response)
        
        for issue in design_issues:
            result.component_analyses.append(issue)
    
    async def _optimize_placement(self, request: BOMAnalysisRequest, result: BOMAnalysisResult):
        """Optimize component placement"""
        
        components_summary = self._build_components_summary(request.components)
        
        query = LLMQuery(
            query_type=QueryType.LAYOUT_OPTIMIZATION,
            user_query=f"""
Provide component placement optimization recommendations:

{components_summary}

PCB Context: {json.dumps(request.pcb_context, indent=2) if request.pcb_context else 'Not provided'}

Consider:
1. Signal flow and routing efficiency
2. Power distribution optimization
3. Thermal management
4. EMI/EMC considerations
5. Manufacturing and assembly constraints
6. Testing and debugging accessibility
7. Component interaction effects
8. Mechanical constraints

Provide specific placement recommendations with reasoning.
""",
            context={"components": request.components, "pcb_context": request.pcb_context},
            model=LLMModel.LLAMA3_1
        )
        
        response = await self.llm_service.generate_response(query)
        
        # Add placement recommendations
        result.recommendations.extend(response.suggestions)
    
    async def _optimize_cost(self, request: BOMAnalysisRequest, result: BOMAnalysisResult):
        """Optimize BOM cost"""
        
        if not request.target_cost:
            return
            
        components_summary = self._build_components_summary(request.components)
        
        query = LLMQuery(
            query_type=QueryType.COMPONENT_RECOMMENDATION,
            user_query=f"""
Optimize this BOM for cost reduction:

{components_summary}

Target cost: ${request.target_cost}
Volume: {request.target_volume if request.target_volume else 'Not specified'}

Provide cost optimization strategies:
1. Component consolidation opportunities
2. Alternative lower-cost parts
3. Value engineering suggestions
4. Volume pricing considerations
5. Make vs. buy analysis
6. Standard vs. custom parts
7. Supplier negotiation opportunities

Estimate potential cost savings for each recommendation.
""",
            context={"components": request.components, "target_cost": request.target_cost},
            model=LLMModel.LLAMA3_1
        )
        
        response = await self.llm_service.generate_response(query)
        
        # Parse cost optimization
        cost_analysis = self._parse_cost_optimization_response(response.response)
        result.cost_analysis = cost_analysis
    
    async def _assess_supply_chain_risk(self, request: BOMAnalysisRequest, result: BOMAnalysisResult):
        """Assess supply chain risks"""
        
        components_summary = self._build_components_summary(request.components)
        
        query = LLMQuery(
            query_type=QueryType.COMPONENT_RECOMMENDATION,
            user_query=f"""
Assess supply chain risks for this BOM:

{components_summary}

Lead time requirements: {request.lead_time_requirements if request.lead_time_requirements else 'Not specified'} days

Analyze:
1. Component availability and lead times
2. Single-source vs. multi-source components
3. Obsolescence risks
4. Geographical supply chain dependencies
5. Manufacturer stability and reputation
6. Alternative supplier options
7. Inventory and buffer stock recommendations
8. Risk mitigation strategies

Provide risk levels (Low/Medium/High/Critical) for each component.
""",
            context={"components": request.components, "lead_time": request.lead_time_requirements},
            model=LLMModel.LLAMA3_1
        )
        
        response = await self.llm_service.generate_response(query)
        
        # Parse supply chain risks
        supply_chain_risks = self._parse_supply_chain_risks_response(response.response)
        result.supply_chain_risks = supply_chain_risks
    
    async def _group_components(self, request: BOMAnalysisRequest, result: BOMAnalysisResult):
        """Group components intelligently"""
        
        components_summary = self._build_components_summary(request.components)
        
        query = LLMQuery(
            query_type=QueryType.LAYOUT_OPTIMIZATION,
            user_query=f"""
Group these components into logical functional blocks:

{components_summary}

Create groups based on:
1. Functional relationships (power, processing, I/O, etc.)
2. Signal paths and interfaces
3. Power domains
4. Placement proximity requirements
5. Assembly and testing considerations
6. Thermal zones
7. EMI/EMC considerations

Provide grouping recommendations with rationale.
""",
            context={"components": request.components},
            model=LLMModel.LLAMA3_1
        )
        
        response = await self.llm_service.generate_response(query)
        
        # Add grouping recommendations
        result.recommendations.extend(response.suggestions)
    
    async def _generate_overall_summary(self, result: BOMAnalysisResult, request: BOMAnalysisRequest):
        """Generate overall analysis summary"""
        
        # Compile all findings
        all_issues = []
        all_recommendations = []
        
        for analysis in result.component_analyses:
            all_issues.extend(analysis.issues)
            all_recommendations.extend(analysis.recommendations)
        
        all_recommendations.extend(result.recommendations)
        
        query = LLMQuery(
            query_type=QueryType.TECHNICAL_DOCUMENTATION,
            user_query=f"""
Generate a comprehensive BOM analysis summary:

Analysis Results:
- Total components analyzed: {result.total_components}
- Issues found: {len(all_issues)}
- Missing components: {len(result.missing_components)}
- Supply chain risks: {len(result.supply_chain_risks)}

Key Issues:
{chr(10).join(all_issues[:10])}

Recommendations:
{chr(10).join(all_recommendations[:10])}

Provide:
1. Executive summary
2. Key findings and risks
3. Priority recommendations
4. Action items
5. Next steps

Keep it concise but comprehensive.
""",
            context={"analysis_results": result.dict()},
            model=LLMModel.LLAMA3_1
        )
        
        response = await self.llm_service.generate_response(query)
        result.summary = response.response
    
    def _build_components_summary(self, components: List[Dict[str, Any]]) -> str:
        """Build a summary of components for LLM processing"""
        
        summary_lines = []
        for i, component in enumerate(components[:50]):  # Limit to first 50 components
            line = f"{i+1}. {component.get('part_number', 'N/A')} - {component.get('description', 'N/A')}"
            if component.get('value'):
                line += f" ({component['value']})"
            if component.get('package'):
                line += f" [{component['package']}]"
            summary_lines.append(line)
        
        return '\n'.join(summary_lines)
    
    def _parse_compatibility_response(self, response: str, components: List[Dict[str, Any]]) -> List[ComponentAnalysis]:
        """Parse compatibility analysis response"""
        
        analyses = []
        lines = response.split('\n')
        
        for component in components:
            # Extract compatibility information for this component
            # This is a simplified parser - in practice, you'd use more sophisticated NLP
            compatibility_score = 0.8  # Default score
            issues = []
            recommendations = []
            
            # Look for component-specific issues in the response
            component_name = component.get('part_number', '')
            for line in lines:
                if component_name.lower() in line.lower():
                    if any(keyword in line.lower() for keyword in ['issue', 'problem', 'conflict', 'incompatible']):
                        issues.append(line.strip())
                    elif any(keyword in line.lower() for keyword in ['recommend', 'suggest', 'should', 'consider']):
                        recommendations.append(line.strip())
            
            risk_level = RiskLevel.LOW
            if issues:
                risk_level = RiskLevel.MEDIUM if len(issues) <= 2 else RiskLevel.HIGH
            
            analysis = ComponentAnalysis(
                component_id=component.get('id', ''),
                component_name=component_name,
                analysis_type=AnalysisType.COMPATIBILITY_CHECK,
                risk_level=risk_level,
                issues=issues,
                recommendations=recommendations,
                alternative_parts=[],
                compatibility_score=compatibility_score,
                confidence=0.8
            )
            
            analyses.append(analysis)
        
        return analyses
    
    def _parse_missing_components_response(self, response: str) -> List[Dict[str, Any]]:
        """Parse missing components response"""
        
        missing_components = []
        lines = response.split('\n')
        
        for line in lines:
            line = line.strip()
            if any(keyword in line.lower() for keyword in ['missing', 'needed', 'required', 'add']):
                # Extract component information
                component_info = {
                    'type': 'unknown',
                    'description': line,
                    'priority': 'medium',
                    'reasoning': line
                }
                missing_components.append(component_info)
        
        return missing_components
    
    def _parse_alternatives_response(self, response: str) -> List[Dict[str, Any]]:
        """Parse alternative parts response"""
        
        alternatives = []
        lines = response.split('\n')
        
        for line in lines:
            line = line.strip()
            if any(keyword in line.lower() for keyword in ['alternative', 'substitute', 'replace']):
                # Extract alternative part information
                alternative_info = {
                    'part_number': 'Unknown',
                    'manufacturer': 'Unknown',
                    'description': line,
                    'cost_comparison': 'Unknown',
                    'availability': 'Unknown'
                }
                alternatives.append(alternative_info)
        
        return alternatives
    
    def _parse_design_issues_response(self, response: str) -> List[ComponentAnalysis]:
        """Parse design issues response"""
        
        issues = []
        lines = response.split('\n')
        
        for line in lines:
            line = line.strip()
            if any(keyword in line.lower() for keyword in ['issue', 'problem', 'concern', 'risk']):
                # Determine risk level
                risk_level = RiskLevel.LOW
                if any(keyword in line.lower() for keyword in ['critical', 'severe', 'major']):
                    risk_level = RiskLevel.HIGH
                elif any(keyword in line.lower() for keyword in ['medium', 'moderate']):
                    risk_level = RiskLevel.MEDIUM
                
                analysis = ComponentAnalysis(
                    component_id='design_issue',
                    component_name='Design Issue',
                    analysis_type=AnalysisType.DESIGN_ISSUES,
                    risk_level=risk_level,
                    issues=[line],
                    recommendations=[],
                    alternative_parts=[],
                    compatibility_score=0.5,
                    confidence=0.7
                )
                
                issues.append(analysis)
        
        return issues
    
    def _parse_cost_optimization_response(self, response: str) -> Dict[str, Any]:
        """Parse cost optimization response"""
        
        return {
            'total_estimated_savings': 0.0,
            'optimization_opportunities': [],
            'cost_breakdown': {},
            'recommendations': response.split('\n')
        }
    
    def _parse_supply_chain_risks_response(self, response: str) -> List[Dict[str, Any]]:
        """Parse supply chain risks response"""
        
        risks = []
        lines = response.split('\n')
        
        for line in lines:
            line = line.strip()
            if any(keyword in line.lower() for keyword in ['risk', 'shortage', 'obsolete', 'lead time']):
                risk_info = {
                    'component': 'Unknown',
                    'risk_type': 'Supply Chain',
                    'risk_level': 'Medium',
                    'description': line,
                    'mitigation': 'Review and monitor'
                }
                risks.append(risk_info)
        
        return risks
    
    def _calculate_overall_metrics(self, result: BOMAnalysisResult):
        """Calculate overall metrics and risk levels"""
        
        if not result.component_analyses:
            return
        
        # Calculate overall risk level
        risk_scores = {
            RiskLevel.LOW: 1,
            RiskLevel.MEDIUM: 2,
            RiskLevel.HIGH: 3,
            RiskLevel.CRITICAL: 4
        }
        
        total_risk_score = sum(risk_scores[analysis.risk_level] for analysis in result.component_analyses)
        avg_risk_score = total_risk_score / len(result.component_analyses)
        
        if avg_risk_score <= 1.5:
            result.overall_risk_level = RiskLevel.LOW
        elif avg_risk_score <= 2.5:
            result.overall_risk_level = RiskLevel.MEDIUM
        elif avg_risk_score <= 3.5:
            result.overall_risk_level = RiskLevel.HIGH
        else:
            result.overall_risk_level = RiskLevel.CRITICAL
        
        # Calculate overall score
        total_score = sum(analysis.compatibility_score for analysis in result.component_analyses)
        result.overall_score = total_score / len(result.component_analyses)
        
        result.analyzed_components = len(result.component_analyses)


# Utility functions
async def analyze_bom_with_llm(components: List[Dict[str, Any]], 
                              analysis_types: List[AnalysisType] = None,
                              pcb_context: Dict[str, Any] = None) -> BOMAnalysisResult:
    """Quick utility function to analyze BOM with LLM"""
    
    if analysis_types is None:
        analysis_types = [AnalysisType.COMPATIBILITY_CHECK, AnalysisType.MISSING_COMPONENTS]
    
    request = BOMAnalysisRequest(
        components=components,
        analysis_types=analysis_types,
        pcb_context=pcb_context
    )
    
    async with LLMBOMAnalyzer() as analyzer:
        return await analyzer.analyze_bom(request)


# Example usage
if __name__ == "__main__":
    import asyncio
    
    async def test_bom_analyzer():
        """Test the BOM analyzer"""
        
        # Sample BOM data
        sample_components = [
            {
                "id": "1",
                "part_number": "ATMEGA328P-PU",
                "description": "8-bit microcontroller",
                "value": "N/A",
                "package": "DIP-28",
                "quantity": 1
            },
            {
                "id": "2",
                "part_number": "16MHz",
                "description": "Crystal oscillator",
                "value": "16MHz",
                "package": "HC-49",
                "quantity": 1
            },
            {
                "id": "3",
                "part_number": "22pF",
                "description": "Ceramic capacitor",
                "value": "22pF",
                "package": "0805",
                "quantity": 2
            }
        ]
        
        try:
            result = await analyze_bom_with_llm(
                components=sample_components,
                analysis_types=[AnalysisType.COMPATIBILITY_CHECK, AnalysisType.MISSING_COMPONENTS],
                pcb_context={"board_type": "Arduino-compatible", "voltage": "5V"}
            )
            
            print(f"Analysis ID: {result.analysis_id}")
            print(f"Overall Risk Level: {result.overall_risk_level}")
            print(f"Overall Score: {result.overall_score:.2f}")
            print(f"Missing Components: {len(result.missing_components)}")
            print(f"Summary: {result.summary}")
            
        except Exception as e:
            print(f"Test failed: {e}")
    
    # Run the test
    asyncio.run(test_bom_analyzer())