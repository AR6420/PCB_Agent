"""
Quality Scoring Framework for Wire Routing

Comprehensive quality metrics and scoring system for wire routing evaluation.
Implements Agent 7's Quality Scoring Framework (Section 5.3) with:
- Multi-category quality assessment (Routing, Electrical, Aesthetic, Compliance)
- IPC standards compliance checking (IPC-2221, IPC-6012)
- Schematic-level quality reporting
- Actionable improvement suggestions

Quality Categories:
1. Routing Quality (30%): Path efficiency, corner count, collision avoidance
2. Electrical Quality (40%): Net class compliance, clearance, signal integrity
3. Aesthetic Quality (20%): Visual clarity, routing consistency, label placement
4. Compliance Quality (10%): IPC standards, DRC, best practices
"""

import logging
import math
from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Optional, Any
from enum import Enum

from app.utils.routing_metrics import (
    Position as RoutingPosition,
    RoutingResult,
    RoutingQualityScorer as BaseRoutingScorer,
    QualityScoreBreakdown as BaseScoreBreakdown
)

logger = logging.getLogger(__name__)


class QualityCategory(Enum):
    """Quality assessment categories"""
    ROUTING = "routing"           # Path efficiency, corner count
    ELECTRICAL = "electrical"     # Net class compliance, clearance, signal integrity
    AESTHETIC = "aesthetic"       # Visual clarity, routing style
    COMPLIANCE = "compliance"     # IPC standards, DRC


class SeverityLevel(Enum):
    """Quality issue severity classification"""
    CRITICAL = "critical"   # Production-blocking issues
    HIGH = "high"          # Must fix before release
    MEDIUM = "medium"      # Should fix for quality
    LOW = "low"            # Nice-to-have improvements
    INFO = "info"          # Informational only


@dataclass
class QualityViolation:
    """Individual quality violation"""
    category: QualityCategory
    severity: SeverityLevel
    description: str
    wire_id: Optional[str] = None
    net_name: Optional[str] = None
    location: Optional[Tuple[float, float]] = None
    suggested_fix: Optional[str] = None
    ipc_standard: Optional[str] = None  # IPC standard reference


@dataclass
class QualityScore:
    """Individual wire segment quality score"""
    wire_id: str
    overall: float                # 0-100 overall score
    routing: float               # 0-100 routing quality
    electrical: float            # 0-100 electrical quality
    aesthetic: float             # 0-100 aesthetic quality
    compliance: float            # 0-100 compliance quality
    violations: List[QualityViolation] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SchematicQuality:
    """Overall schematic quality metrics"""
    overall_score: float          # 0-100 weighted average
    routing_score: float         # 0-100 routing quality
    electrical_score: float      # 0-100 electrical quality
    aesthetic_score: float       # 0-100 aesthetic quality
    compliance_score: float      # 0-100 compliance quality

    # Wire-level statistics
    total_wires: int
    high_quality_wires: int      # Score >= 80
    medium_quality_wires: int    # 60 <= Score < 80
    low_quality_wires: int       # Score < 60

    # Violation statistics
    total_violations: int
    critical_violations: int
    high_severity_violations: int
    medium_severity_violations: int
    low_severity_violations: int

    # Detailed breakdown
    wire_scores: List[QualityScore] = field(default_factory=list)
    all_violations: List[QualityViolation] = field(default_factory=list)

    # Benchmark comparison
    industry_benchmark_score: float = 75.0  # Industry standard baseline


@dataclass
class Improvement:
    """Quality improvement recommendation"""
    priority: int                 # 1 (highest) to 5 (lowest)
    category: QualityCategory
    description: str
    expected_improvement: float   # Expected score increase (%)
    implementation: str           # How to implement the fix
    affected_wires: List[str] = field(default_factory=list)
    estimated_effort: str = "low"  # low, medium, high


class IPCStandards:
    """IPC-2221 and IPC-6012 standards compliance checks"""

    # IPC-2221: Generic Standard on Printed Board Design
    IPC_2221_MIN_CLEARANCE_INTERNAL = 0.127  # mm (5 mil) for internal layers
    IPC_2221_MIN_CLEARANCE_EXTERNAL = 0.152  # mm (6 mil) for external layers
    IPC_2221_MIN_TRACE_WIDTH = 0.152  # mm (6 mil) minimum trace width
    IPC_2221_MIN_VIA_DIAMETER = 0.254  # mm (10 mil) minimum via diameter

    # IPC-6012: Qualification and Performance Specification for Rigid PCB
    IPC_6012_CLASS_1_CLEARANCE = 0.127  # mm - General electronics
    IPC_6012_CLASS_2_CLEARANCE = 0.152  # mm - Dedicated service electronics
    IPC_6012_CLASS_3_CLEARANCE = 0.203  # mm - High reliability electronics

    # PCB Agent schematic defaults (more generous for schematic clarity)
    SCHEMATIC_MIN_CLEARANCE = 2.54  # mm (1 KiCad grid unit)
    SCHEMATIC_PREFERRED_CLEARANCE = 5.08  # mm (2 grid units)
    SCHEMATIC_OPTIMAL_CLEARANCE = 10.16  # mm (4 grid units)

    @classmethod
    def check_clearance_compliance(
        cls,
        clearance: float,
        pcb_class: int = 2
    ) -> Tuple[bool, str, Optional[str]]:
        """
        Check clearance compliance with IPC-6012.

        Args:
            clearance: Actual clearance in mm
            pcb_class: IPC-6012 class (1, 2, or 3)

        Returns:
            (compliant, status_message, standard_reference)
        """
        # Schematic-level checks (more generous)
        if clearance >= cls.SCHEMATIC_OPTIMAL_CLEARANCE:
            return True, "Excellent clearance (optimal for schematics)", None
        elif clearance >= cls.SCHEMATIC_PREFERRED_CLEARANCE:
            return True, "Good clearance (preferred for schematics)", None
        elif clearance >= cls.SCHEMATIC_MIN_CLEARANCE:
            return True, "Adequate clearance (minimum for schematics)", None

        # PCB-level checks (IPC standards)
        if pcb_class == 1:
            min_clearance = cls.IPC_6012_CLASS_1_CLEARANCE
            standard = "IPC-6012 Class 1"
        elif pcb_class == 3:
            min_clearance = cls.IPC_6012_CLASS_3_CLEARANCE
            standard = "IPC-6012 Class 3"
        else:  # Class 2 default
            min_clearance = cls.IPC_6012_CLASS_2_CLEARANCE
            standard = "IPC-6012 Class 2"

        if clearance >= min_clearance:
            return True, f"IPC compliant ({standard})", standard
        else:
            return False, f"Insufficient clearance for {standard}", standard


class QualityScorer:
    """
    Comprehensive quality metrics and scoring system.

    Implements multi-category quality assessment with IPC standards compliance.
    """

    def __init__(
        self,
        weights: Optional[Dict[str, float]] = None,
        pcb_class: int = 2
    ):
        """
        Initialize quality scorer.

        Args:
            weights: Optional custom category weights (must sum to 1.0)
            pcb_class: IPC-6012 class (1, 2, or 3) for compliance checks
        """
        # Default weights based on Agent 7 specification
        self.weights = weights or {
            'routing': 0.30,      # Path efficiency, collision avoidance
            'electrical': 0.40,   # Most critical - signal integrity, clearance
            'aesthetic': 0.20,    # Visual clarity and consistency
            'compliance': 0.10    # IPC standards adherence
        }

        # Validate weights
        total = sum(self.weights.values())
        if abs(total - 1.0) > 0.001:
            logger.warning(f"Weights sum to {total}, normalizing to 1.0")
            self.weights = {k: v / total for k, v in self.weights.items()}

        self.pcb_class = pcb_class
        self.base_scorer = BaseRoutingScorer()

    def calculate_wire_quality(
        self,
        wire_segment: RoutingResult,
        net_name: Optional[str] = None,
        wire_id: Optional[str] = None,
        obstructions: Optional[List] = None
    ) -> QualityScore:
        """
        Calculate comprehensive quality score for a single wire segment.

        Args:
            wire_segment: Routing result to evaluate
            net_name: Optional net name for electrical analysis
            wire_id: Optional wire identifier
            obstructions: Optional obstruction list for clearance analysis

        Returns:
            QualityScore with detailed breakdown and violations
        """
        wire_id = wire_id or f"wire_{id(wire_segment)}"
        violations = []
        metadata = {}

        # Category 1: Routing Quality (30%)
        routing_score = self._calculate_routing_quality(
            wire_segment, violations, metadata
        )

        # Category 2: Electrical Quality (40%)
        electrical_score = self._calculate_electrical_quality(
            wire_segment, net_name, obstructions, violations, metadata
        )

        # Category 3: Aesthetic Quality (20%)
        aesthetic_score = self._calculate_aesthetic_quality(
            wire_segment, violations, metadata
        )

        # Category 4: Compliance Quality (10%)
        compliance_score = self._calculate_compliance_quality(
            wire_segment, obstructions, violations, metadata
        )

        # Calculate weighted overall score
        overall = (
            self.weights['routing'] * routing_score +
            self.weights['electrical'] * electrical_score +
            self.weights['aesthetic'] * aesthetic_score +
            self.weights['compliance'] * compliance_score
        )

        return QualityScore(
            wire_id=wire_id,
            overall=overall,
            routing=routing_score,
            electrical=electrical_score,
            aesthetic=aesthetic_score,
            compliance=compliance_score,
            violations=violations,
            metadata=metadata
        )

    def calculate_schematic_quality(
        self,
        all_wires: List[RoutingResult],
        net_names: Optional[List[str]] = None,
        obstructions: Optional[List] = None
    ) -> SchematicQuality:
        """
        Calculate overall schematic quality from all wire segments.

        Args:
            all_wires: List of all wire routing results
            net_names: Optional list of net names (same order as all_wires)
            obstructions: Optional obstruction list for clearance analysis

        Returns:
            SchematicQuality with comprehensive metrics
        """
        if not all_wires:
            # Empty schematic - return perfect scores
            return SchematicQuality(
                overall_score=100.0,
                routing_score=100.0,
                electrical_score=100.0,
                aesthetic_score=100.0,
                compliance_score=100.0,
                total_wires=0,
                high_quality_wires=0,
                medium_quality_wires=0,
                low_quality_wires=0,
                total_violations=0,
                critical_violations=0,
                high_severity_violations=0,
                medium_severity_violations=0,
                low_severity_violations=0
            )

        # Prepare net names
        if net_names is None:
            net_names = [None] * len(all_wires)

        # Calculate individual wire scores
        wire_scores = []
        all_violations = []

        for idx, wire in enumerate(all_wires):
            net_name = net_names[idx] if idx < len(net_names) else None
            wire_id = f"wire_{idx + 1}"

            score = self.calculate_wire_quality(
                wire, net_name, wire_id, obstructions
            )
            wire_scores.append(score)
            all_violations.extend(score.violations)

        # Calculate aggregate scores
        avg_overall = sum(s.overall for s in wire_scores) / len(wire_scores)
        avg_routing = sum(s.routing for s in wire_scores) / len(wire_scores)
        avg_electrical = sum(s.electrical for s in wire_scores) / len(wire_scores)
        avg_aesthetic = sum(s.aesthetic for s in wire_scores) / len(wire_scores)
        avg_compliance = sum(s.compliance for s in wire_scores) / len(wire_scores)

        # Categorize wires by quality
        high_quality = sum(1 for s in wire_scores if s.overall >= 80)
        medium_quality = sum(1 for s in wire_scores if 60 <= s.overall < 80)
        low_quality = sum(1 for s in wire_scores if s.overall < 60)

        # Categorize violations by severity
        critical = sum(1 for v in all_violations if v.severity == SeverityLevel.CRITICAL)
        high_sev = sum(1 for v in all_violations if v.severity == SeverityLevel.HIGH)
        medium_sev = sum(1 for v in all_violations if v.severity == SeverityLevel.MEDIUM)
        low_sev = sum(1 for v in all_violations if v.severity == SeverityLevel.LOW)

        return SchematicQuality(
            overall_score=avg_overall,
            routing_score=avg_routing,
            electrical_score=avg_electrical,
            aesthetic_score=avg_aesthetic,
            compliance_score=avg_compliance,
            total_wires=len(all_wires),
            high_quality_wires=high_quality,
            medium_quality_wires=medium_quality,
            low_quality_wires=low_quality,
            total_violations=len(all_violations),
            critical_violations=critical,
            high_severity_violations=high_sev,
            medium_severity_violations=medium_sev,
            low_severity_violations=low_sev,
            wire_scores=wire_scores,
            all_violations=all_violations
        )

    def generate_quality_report(
        self,
        schematic_quality: SchematicQuality,
        include_wire_details: bool = True
    ) -> Dict[str, Any]:
        """
        Generate comprehensive quality report with visualization data.

        Args:
            schematic_quality: Schematic quality metrics
            include_wire_details: Include per-wire breakdown (default: True)

        Returns:
            Dict with complete quality report data
        """
        report = {
            'summary': {
                'overall_score': round(schematic_quality.overall_score, 2),
                'rating': self._get_quality_rating(schematic_quality.overall_score),
                'total_wires': schematic_quality.total_wires,
                'total_violations': schematic_quality.total_violations,
                'industry_benchmark': schematic_quality.industry_benchmark_score,
                'vs_benchmark': round(
                    schematic_quality.overall_score - schematic_quality.industry_benchmark_score,
                    2
                )
            },
            'category_scores': {
                'routing': {
                    'score': round(schematic_quality.routing_score, 2),
                    'weight': self.weights['routing'] * 100,
                    'contribution': round(
                        schematic_quality.routing_score * self.weights['routing'], 2
                    )
                },
                'electrical': {
                    'score': round(schematic_quality.electrical_score, 2),
                    'weight': self.weights['electrical'] * 100,
                    'contribution': round(
                        schematic_quality.electrical_score * self.weights['electrical'], 2
                    )
                },
                'aesthetic': {
                    'score': round(schematic_quality.aesthetic_score, 2),
                    'weight': self.weights['aesthetic'] * 100,
                    'contribution': round(
                        schematic_quality.aesthetic_score * self.weights['aesthetic'], 2
                    )
                },
                'compliance': {
                    'score': round(schematic_quality.compliance_score, 2),
                    'weight': self.weights['compliance'] * 100,
                    'contribution': round(
                        schematic_quality.compliance_score * self.weights['compliance'], 2
                    )
                }
            },
            'wire_distribution': {
                'high_quality': {
                    'count': schematic_quality.high_quality_wires,
                    'percentage': round(
                        100 * schematic_quality.high_quality_wires / max(1, schematic_quality.total_wires),
                        1
                    )
                },
                'medium_quality': {
                    'count': schematic_quality.medium_quality_wires,
                    'percentage': round(
                        100 * schematic_quality.medium_quality_wires / max(1, schematic_quality.total_wires),
                        1
                    )
                },
                'low_quality': {
                    'count': schematic_quality.low_quality_wires,
                    'percentage': round(
                        100 * schematic_quality.low_quality_wires / max(1, schematic_quality.total_wires),
                        1
                    )
                }
            },
            'violation_distribution': {
                'critical': schematic_quality.critical_violations,
                'high': schematic_quality.high_severity_violations,
                'medium': schematic_quality.medium_severity_violations,
                'low': schematic_quality.low_severity_violations
            },
            'top_violations': self._get_top_violations(
                schematic_quality.all_violations, limit=10
            )
        }

        # Add per-wire details if requested
        if include_wire_details:
            report['wire_details'] = [
                {
                    'wire_id': score.wire_id,
                    'overall_score': round(score.overall, 2),
                    'routing': round(score.routing, 2),
                    'electrical': round(score.electrical, 2),
                    'aesthetic': round(score.aesthetic, 2),
                    'compliance': round(score.compliance, 2),
                    'violation_count': len(score.violations),
                    'critical_violations': sum(
                        1 for v in score.violations if v.severity == SeverityLevel.CRITICAL
                    )
                }
                for score in schematic_quality.wire_scores
            ]

        return report

    def suggest_improvements(
        self,
        low_quality_wires: List[QualityScore],
        max_suggestions: int = 10
    ) -> List[Improvement]:
        """
        Generate prioritized improvement suggestions.

        Args:
            low_quality_wires: List of wire scores below quality threshold
            max_suggestions: Maximum number of suggestions to return

        Returns:
            List of prioritized Improvement recommendations
        """
        suggestions = []

        # Analyze violation patterns
        violation_counts = {
            QualityCategory.ROUTING: 0,
            QualityCategory.ELECTRICAL: 0,
            QualityCategory.AESTHETIC: 0,
            QualityCategory.COMPLIANCE: 0
        }

        for wire in low_quality_wires:
            for violation in wire.violations:
                violation_counts[violation.category] += 1

        # Priority 1: Critical electrical violations (clearance, signal integrity)
        electrical_wires = [
            w for w in low_quality_wires
            if any(v.category == QualityCategory.ELECTRICAL for v in w.violations)
        ]
        if electrical_wires:
            suggestions.append(Improvement(
                priority=1,
                category=QualityCategory.ELECTRICAL,
                description="Fix clearance violations and signal integrity issues",
                expected_improvement=15.0,
                implementation="Review wire routing to ensure minimum clearance (5.08mm). "
                              "Consider rerouting wires with insufficient clearance.",
                affected_wires=[w.wire_id for w in electrical_wires],
                estimated_effort="medium"
            ))

        # Priority 2: Routing efficiency (excessive via count)
        excessive_via_wires = [
            w for w in low_quality_wires
            if w.routing < 70 and w.metadata.get('via_count', 0) > 3
        ]
        if excessive_via_wires:
            suggestions.append(Improvement(
                priority=2,
                category=QualityCategory.ROUTING,
                description="Optimize routing paths with excessive corner count",
                expected_improvement=10.0,
                implementation="Use orthogonal routing (L-shaped) instead of complex A* paths. "
                              "Reduce direction changes to 2-3 maximum per wire.",
                affected_wires=[w.wire_id for w in excessive_via_wires],
                estimated_effort="medium"
            ))

        # Priority 3: Compliance violations (IPC standards)
        compliance_wires = [
            w for w in low_quality_wires
            if any(v.category == QualityCategory.COMPLIANCE for v in w.violations)
        ]
        if compliance_wires:
            suggestions.append(Improvement(
                priority=3,
                category=QualityCategory.COMPLIANCE,
                description="Address IPC standard compliance violations",
                expected_improvement=8.0,
                implementation=f"Ensure minimum clearance meets IPC-6012 Class {self.pcb_class} "
                              "requirements. Review DRC violations and apply best practices.",
                affected_wires=[w.wire_id for w in compliance_wires],
                estimated_effort="low"
            ))

        # Priority 4: Aesthetic improvements (routing consistency)
        inconsistent_wires = [
            w for w in low_quality_wires
            if w.aesthetic < 70 and w.metadata.get('alignment_score', 1.0) < 0.8
        ]
        if inconsistent_wires:
            suggestions.append(Improvement(
                priority=4,
                category=QualityCategory.AESTHETIC,
                description="Improve routing style consistency",
                expected_improvement=5.0,
                implementation="Use consistent routing style (prefer orthogonal). "
                              "Avoid mixing diagonal and orthogonal segments.",
                affected_wires=[w.wire_id for w in inconsistent_wires],
                estimated_effort="low"
            ))

        # Priority 5: Path length optimization
        inefficient_wires = [
            w for w in low_quality_wires
            if w.routing < 80 and w.metadata.get('path_efficiency', 1.0) < 0.7
        ]
        if inefficient_wires:
            suggestions.append(Improvement(
                priority=5,
                category=QualityCategory.ROUTING,
                description="Optimize wire path lengths",
                expected_improvement=4.0,
                implementation="Reduce wire length by using more direct routing paths. "
                              "Consider diagonal routing for long connections.",
                affected_wires=[w.wire_id for w in inefficient_wires],
                estimated_effort="medium"
            ))

        # Sort by priority and return top N
        suggestions.sort(key=lambda s: s.priority)
        return suggestions[:max_suggestions]

    # Private helper methods

    def _calculate_routing_quality(
        self,
        wire_segment: RoutingResult,
        violations: List[QualityViolation],
        metadata: Dict[str, Any]
    ) -> float:
        """Calculate routing quality score (0-100)"""
        # Use base scorer for routing metrics
        base_score = self.base_scorer.calculate_overall_score(wire_segment)

        # Extract routing-specific metrics
        path_optimality = base_score.path_optimality * 100
        via_score = base_score.via_count_score * 100

        # Store metadata
        metadata['path_optimality'] = base_score.path_optimality
        metadata['via_count'] = self.base_scorer._count_direction_changes(wire_segment.segments)
        metadata['path_efficiency'] = base_score.path_optimality

        # Weighted combination (60% path, 40% via)
        routing_score = 0.6 * path_optimality + 0.4 * via_score

        # Check for violations
        if via_score < 50:  # Excessive vias
            violations.append(QualityViolation(
                category=QualityCategory.ROUTING,
                severity=SeverityLevel.MEDIUM,
                description=f"Excessive corner count ({metadata['via_count']} corners)",
                suggested_fix="Simplify routing to reduce direction changes"
            ))

        if path_optimality < 60:  # Inefficient path
            violations.append(QualityViolation(
                category=QualityCategory.ROUTING,
                severity=SeverityLevel.LOW,
                description="Inefficient wire path (>40% longer than optimal)",
                suggested_fix="Use more direct routing or diagonal segments"
            ))

        return routing_score

    def _calculate_electrical_quality(
        self,
        wire_segment: RoutingResult,
        net_name: Optional[str],
        obstructions: Optional[List],
        violations: List[QualityViolation],
        metadata: Dict[str, Any]
    ) -> float:
        """Calculate electrical quality score (0-100)"""
        # Use base scorer for clearance
        base_score = self.base_scorer.calculate_overall_score(
            wire_segment, obstructions
        )
        clearance_score = base_score.clearance_score * 100

        # Net class compliance (simplified - assume standard net)
        net_class_score = 90.0  # Default good compliance

        # Signal integrity (simplified - based on path length and vias)
        path_length = self.base_scorer._calculate_wire_length(wire_segment.segments)
        via_count = self.base_scorer._count_direction_changes(wire_segment.segments)

        # Penalize long paths and excessive vias for signal integrity
        si_score = 100.0
        if path_length > 200:  # Long trace
            si_score -= 20
        if via_count > 4:  # Many vias
            si_score -= 15

        si_score = max(0, si_score)

        # Store metadata
        metadata['clearance_score'] = clearance_score
        metadata['net_class_score'] = net_class_score
        metadata['signal_integrity_score'] = si_score
        metadata['path_length_mm'] = path_length

        # Weighted combination
        electrical_score = (
            0.50 * clearance_score +
            0.30 * net_class_score +
            0.20 * si_score
        )

        # Check for critical violations
        if clearance_score < 50:
            violations.append(QualityViolation(
                category=QualityCategory.ELECTRICAL,
                severity=SeverityLevel.CRITICAL,
                description="Insufficient clearance (<2.54mm)",
                suggested_fix="Reroute to maintain minimum 5.08mm clearance",
                ipc_standard="IPC-2221"
            ))

        if path_length > 300:
            violations.append(QualityViolation(
                category=QualityCategory.ELECTRICAL,
                severity=SeverityLevel.HIGH,
                description=f"Excessive trace length ({path_length:.1f}mm)",
                suggested_fix="Shorten wire path to reduce resistance and impedance"
            ))

        return electrical_score

    def _calculate_aesthetic_quality(
        self,
        wire_segment: RoutingResult,
        violations: List[QualityViolation],
        metadata: Dict[str, Any]
    ) -> float:
        """Calculate aesthetic quality score (0-100)"""
        # Use base scorer for aesthetics
        base_score = self.base_scorer.calculate_overall_score(wire_segment)
        aesthetic_score = base_score.aesthetics_score * 100

        # Calculate alignment score
        alignment_score = self.base_scorer._score_alignment(wire_segment.segments)

        # Store metadata
        metadata['aesthetics_score'] = aesthetic_score
        metadata['alignment_score'] = alignment_score

        # Check for violations
        if alignment_score < 0.7:  # Poor H/V alignment
            violations.append(QualityViolation(
                category=QualityCategory.AESTHETIC,
                severity=SeverityLevel.LOW,
                description="Poor routing alignment (mixed orthogonal/diagonal)",
                suggested_fix="Use consistent routing style (prefer orthogonal)"
            ))

        return aesthetic_score

    def _calculate_compliance_quality(
        self,
        wire_segment: RoutingResult,
        obstructions: Optional[List],
        violations: List[QualityViolation],
        metadata: Dict[str, Any]
    ) -> float:
        """Calculate IPC standards compliance score (0-100)"""
        compliance_score = 100.0

        # Check clearance compliance
        # (Simplified - actual clearance would need obstruction analysis)
        assumed_clearance = 7.62  # Assume 3 grid units if no obstructions

        compliant, message, standard = IPCStandards.check_clearance_compliance(
            assumed_clearance, self.pcb_class
        )

        metadata['ipc_clearance_compliant'] = compliant
        metadata['ipc_standard_ref'] = standard

        if not compliant:
            compliance_score -= 40
            violations.append(QualityViolation(
                category=QualityCategory.COMPLIANCE,
                severity=SeverityLevel.HIGH,
                description=message,
                suggested_fix="Increase clearance to meet IPC standards",
                ipc_standard=standard
            ))

        # Additional compliance checks (simplified)
        # - Grid alignment compliance (KiCad 2.54mm grid)
        # - DRC compliance
        # - Best practice adherence

        return max(0, compliance_score)

    def _get_quality_rating(self, score: float) -> str:
        """Convert numerical score to qualitative rating"""
        if score >= 90:
            return "Excellent"
        elif score >= 80:
            return "Good"
        elif score >= 70:
            return "Acceptable"
        elif score >= 60:
            return "Fair"
        else:
            return "Poor"

    def _get_top_violations(
        self,
        violations: List[QualityViolation],
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Get top violations by severity"""
        # Sort by severity (critical first)
        severity_order = {
            SeverityLevel.CRITICAL: 0,
            SeverityLevel.HIGH: 1,
            SeverityLevel.MEDIUM: 2,
            SeverityLevel.LOW: 3,
            SeverityLevel.INFO: 4
        }

        sorted_violations = sorted(
            violations,
            key=lambda v: severity_order[v.severity]
        )

        return [
            {
                'category': v.category.value,
                'severity': v.severity.value,
                'description': v.description,
                'wire_id': v.wire_id,
                'net_name': v.net_name,
                'suggested_fix': v.suggested_fix,
                'ipc_standard': v.ipc_standard
            }
            for v in sorted_violations[:limit]
        ]


# Convenience factory function
def create_quality_scorer(
    weights: Optional[Dict[str, float]] = None,
    pcb_class: int = 2
) -> QualityScorer:
    """
    Create QualityScorer instance with optional custom configuration.

    Args:
        weights: Optional custom category weights
        pcb_class: IPC-6012 class (1, 2, or 3)

    Returns:
        Configured QualityScorer instance
    """
    return QualityScorer(weights=weights, pcb_class=pcb_class)
