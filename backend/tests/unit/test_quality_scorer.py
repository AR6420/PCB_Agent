"""
Unit Tests for Quality Scoring Framework

Comprehensive tests for QualityScorer service covering:
- Individual metric calculations
- Scoring algorithm accuracy
- Report generation
- Improvement suggestions
- Edge cases and error handling
"""

import pytest
import math
from app.services.quality_scorer import (
    QualityScorer,
    create_quality_scorer,
    QualityCategory,
    SeverityLevel,
    QualityViolation,
    QualityScore,
    SchematicQuality,
    Improvement,
    IPCStandards
)
from app.utils.routing_metrics import (
    Position as RoutingPosition,
    RoutingResult
)


class TestQualityScorerBasics:
    """Test basic QualityScorer initialization and configuration"""

    def test_scorer_initialization_default_weights(self):
        """Test scorer initializes with correct default weights"""
        scorer = QualityScorer()

        assert scorer.weights['routing'] == 0.30
        assert scorer.weights['electrical'] == 0.40
        assert scorer.weights['aesthetic'] == 0.20
        assert scorer.weights['compliance'] == 0.10

        # Weights should sum to 1.0
        assert abs(sum(scorer.weights.values()) - 1.0) < 0.001

    def test_scorer_initialization_custom_weights(self):
        """Test scorer accepts custom weights"""
        custom_weights = {
            'routing': 0.25,
            'electrical': 0.50,
            'aesthetic': 0.15,
            'compliance': 0.10
        }

        scorer = QualityScorer(weights=custom_weights)

        for key, value in custom_weights.items():
            assert scorer.weights[key] == value

    def test_scorer_normalizes_invalid_weights(self):
        """Test scorer normalizes weights that don't sum to 1.0"""
        invalid_weights = {
            'routing': 0.40,
            'electrical': 0.40,
            'aesthetic': 0.40,
            'compliance': 0.40
        }

        scorer = QualityScorer(weights=invalid_weights)

        # Should normalize to sum to 1.0
        assert abs(sum(scorer.weights.values()) - 1.0) < 0.001

        # Proportions should be preserved
        assert scorer.weights['routing'] == 0.25  # 0.40 / 1.60
        assert scorer.weights['electrical'] == 0.25

    def test_factory_function_creates_scorer(self):
        """Test factory function creates properly configured scorer"""
        scorer = create_quality_scorer()

        assert isinstance(scorer, QualityScorer)
        assert scorer.pcb_class == 2  # Default Class 2

    def test_factory_function_with_pcb_class(self):
        """Test factory function accepts PCB class parameter"""
        scorer = create_quality_scorer(pcb_class=3)

        assert scorer.pcb_class == 3


class TestIPCStandardsCompliance:
    """Test IPC standards compliance checking"""

    def test_ipc_clearance_compliance_excellent(self):
        """Test excellent clearance (>10.16mm)"""
        compliant, message, standard = IPCStandards.check_clearance_compliance(
            clearance=12.0,
            pcb_class=2
        )

        assert compliant is True
        assert "Excellent" in message or "optimal" in message
        assert standard is None  # Above IPC requirements

    def test_ipc_clearance_compliance_good(self):
        """Test good clearance (5.08mm)"""
        compliant, message, standard = IPCStandards.check_clearance_compliance(
            clearance=5.08,
            pcb_class=2
        )

        assert compliant is True
        assert "Good" in message or "preferred" in message

    def test_ipc_clearance_compliance_adequate(self):
        """Test adequate clearance (2.54mm)"""
        compliant, message, standard = IPCStandards.check_clearance_compliance(
            clearance=2.54,
            pcb_class=2
        )

        assert compliant is True
        assert "Adequate" in message or "minimum" in message

    def test_ipc_clearance_compliance_class_1(self):
        """Test IPC-6012 Class 1 compliance (0.127mm)"""
        compliant, message, standard = IPCStandards.check_clearance_compliance(
            clearance=0.15,
            pcb_class=1
        )

        assert compliant is True
        assert "IPC-6012 Class 1" in standard

    def test_ipc_clearance_compliance_class_3(self):
        """Test IPC-6012 Class 3 compliance (0.203mm)"""
        compliant, message, standard = IPCStandards.check_clearance_compliance(
            clearance=0.25,
            pcb_class=3
        )

        assert compliant is True
        assert "IPC-6012 Class 3" in standard

    def test_ipc_clearance_failure(self):
        """Test clearance failure below IPC standards"""
        compliant, message, standard = IPCStandards.check_clearance_compliance(
            clearance=0.10,
            pcb_class=2
        )

        assert compliant is False
        assert "Insufficient" in message
        assert standard is not None


class TestWireQualityCalculation:
    """Test individual wire quality calculation"""

    def test_calculate_wire_quality_simple_orthogonal(self):
        """Test quality calculation for simple orthogonal routing"""
        scorer = QualityScorer()

        # Simple L-shaped routing
        wire = RoutingResult(
            segments=[
                (RoutingPosition(0, 0), RoutingPosition(100, 0)),
                (RoutingPosition(100, 0), RoutingPosition(100, 100))
            ],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(100, 100),
            routing_strategy_used='orthogonal',
            processing_time_ms=1.0
        )

        quality = scorer.calculate_wire_quality(wire)

        # Should have high overall score
        assert quality.overall >= 70.0
        assert quality.overall <= 100.0

        # Routing should be good (simple L-shape)
        assert quality.routing >= 70.0

        # Electrical should be good (adequate clearance assumed)
        assert quality.electrical >= 70.0

        # Aesthetic should be excellent (100% orthogonal)
        assert quality.aesthetic >= 80.0

        # Compliance should be good
        assert quality.compliance >= 80.0

    def test_calculate_wire_quality_diagonal(self):
        """Test quality calculation for diagonal routing"""
        scorer = QualityScorer()

        # Direct diagonal routing
        wire = RoutingResult(
            segments=[(RoutingPosition(0, 0), RoutingPosition(100, 100))],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(100, 100),
            routing_strategy_used='direct',
            processing_time_ms=0.5
        )

        quality = scorer.calculate_wire_quality(wire)

        # Should have very high routing score (optimal path)
        assert quality.routing >= 85.0

        # Aesthetic might be lower (not orthogonal)
        assert quality.aesthetic < quality.routing

    def test_calculate_wire_quality_complex_astar(self):
        """Test quality calculation for complex A* routing"""
        scorer = QualityScorer()

        # Complex A* path with many vias
        wire = RoutingResult(
            segments=[
                (RoutingPosition(0, 0), RoutingPosition(25, 0)),
                (RoutingPosition(25, 0), RoutingPosition(25, 30)),
                (RoutingPosition(25, 30), RoutingPosition(60, 30)),
                (RoutingPosition(60, 30), RoutingPosition(60, 70)),
                (RoutingPosition(60, 70), RoutingPosition(100, 70)),
                (RoutingPosition(100, 70), RoutingPosition(100, 100))
            ],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(100, 100),
            routing_strategy_used='astar',
            processing_time_ms=3.5,
            obstructions_avoided=2
        )

        quality = scorer.calculate_wire_quality(wire)

        # Complex routing should have reasonable overall score
        assert 60 <= quality.overall <= 100

        # Routing score should reflect via count penalty
        assert quality.routing <= 90.0  # Not perfect due to 5 vias

        # Via count should be recorded in metadata
        assert quality.metadata.get('via_count', 0) >= 5

    def test_wire_quality_includes_violations(self):
        """Test that wire quality calculation includes violations"""
        scorer = QualityScorer()

        # Wire with potential issues (8 vias, long path)
        wire = RoutingResult(
            segments=[
                (RoutingPosition(0, 0), RoutingPosition(50, 0)),
                (RoutingPosition(50, 0), RoutingPosition(50, 50)),
                (RoutingPosition(50, 50), RoutingPosition(100, 50)),
                (RoutingPosition(100, 50), RoutingPosition(100, 100)),
                (RoutingPosition(100, 100), RoutingPosition(150, 100)),
                (RoutingPosition(150, 100), RoutingPosition(150, 150)),
                (RoutingPosition(150, 150), RoutingPosition(200, 150)),
                (RoutingPosition(200, 150), RoutingPosition(200, 200)),
                (RoutingPosition(200, 200), RoutingPosition(250, 200))
            ],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(250, 200),
            processing_time_ms=10.0
        )

        quality = scorer.calculate_wire_quality(wire)

        # Quality score should reflect issues
        assert quality.overall < 90  # Not perfect

        # Should track via count in metadata
        assert quality.metadata.get('via_count', 0) >= 8

        # If violations exist, they should have required fields
        for violation in quality.violations:
            assert isinstance(violation.category, QualityCategory)
            assert isinstance(violation.severity, SeverityLevel)
            assert len(violation.description) > 0


class TestSchematicQualityCalculation:
    """Test overall schematic quality calculation"""

    def test_calculate_schematic_quality_empty_wires(self):
        """Test schematic quality with no wires"""
        scorer = QualityScorer()

        quality = scorer.calculate_schematic_quality([])

        # Empty schematic should have perfect scores
        assert quality.overall_score == 100.0
        assert quality.total_wires == 0
        assert quality.total_violations == 0

    def test_calculate_schematic_quality_single_wire(self):
        """Test schematic quality with single wire"""
        scorer = QualityScorer()

        wire = RoutingResult(
            segments=[
                (RoutingPosition(0, 0), RoutingPosition(100, 0)),
                (RoutingPosition(100, 0), RoutingPosition(100, 100))
            ],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(100, 100),
            processing_time_ms=1.0
        )

        quality = scorer.calculate_schematic_quality([wire])

        assert quality.total_wires == 1
        assert quality.overall_score > 0
        assert len(quality.wire_scores) == 1

    def test_calculate_schematic_quality_multiple_wires(self):
        """Test schematic quality with multiple wires"""
        scorer = QualityScorer()

        wires = [
            # High quality wire (simple orthogonal)
            RoutingResult(
                segments=[
                    (RoutingPosition(0, 0), RoutingPosition(100, 0)),
                    (RoutingPosition(100, 0), RoutingPosition(100, 100))
                ],
                start=RoutingPosition(0, 0),
                end=RoutingPosition(100, 100),
                processing_time_ms=1.0
            ),
            # Medium quality wire (diagonal)
            RoutingResult(
                segments=[(RoutingPosition(0, 0), RoutingPosition(100, 100))],
                start=RoutingPosition(0, 0),
                end=RoutingPosition(100, 100),
                processing_time_ms=0.5
            ),
            # Low quality wire (complex A*)
            RoutingResult(
                segments=[
                    (RoutingPosition(0, 0), RoutingPosition(25, 0)),
                    (RoutingPosition(25, 0), RoutingPosition(25, 30)),
                    (RoutingPosition(25, 30), RoutingPosition(60, 30)),
                    (RoutingPosition(60, 30), RoutingPosition(60, 70)),
                    (RoutingPosition(60, 70), RoutingPosition(100, 70)),
                    (RoutingPosition(100, 70), RoutingPosition(100, 100))
                ],
                start=RoutingPosition(0, 0),
                end=RoutingPosition(100, 100),
                processing_time_ms=3.5
            )
        ]

        quality = scorer.calculate_schematic_quality(wires)

        assert quality.total_wires == 3
        assert len(quality.wire_scores) == 3

        # Should have distribution across quality levels
        assert quality.high_quality_wires + quality.medium_quality_wires + quality.low_quality_wires == 3

    def test_schematic_quality_wire_categorization(self):
        """Test that wires are correctly categorized by quality"""
        scorer = QualityScorer()

        # Create wires with known quality levels
        high_quality_wire = RoutingResult(
            segments=[(RoutingPosition(0, 0), RoutingPosition(100, 100))],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(100, 100),
            processing_time_ms=0.5
        )

        # Very poor quality wire (many vias, very long path)
        low_quality_wire = RoutingResult(
            segments=[
                (RoutingPosition(0, 0), RoutingPosition(10, 0)),
                (RoutingPosition(10, 0), RoutingPosition(10, 10)),
                (RoutingPosition(10, 10), RoutingPosition(20, 10)),
                (RoutingPosition(20, 10), RoutingPosition(20, 20)),
                (RoutingPosition(20, 20), RoutingPosition(30, 20)),
                (RoutingPosition(30, 20), RoutingPosition(30, 30)),
                (RoutingPosition(30, 30), RoutingPosition(40, 30)),
                (RoutingPosition(40, 30), RoutingPosition(40, 40)),
                (RoutingPosition(40, 40), RoutingPosition(50, 40)),
                (RoutingPosition(50, 40), RoutingPosition(50, 50)),
                (RoutingPosition(50, 50), RoutingPosition(400, 50)),  # Very long segment
                (RoutingPosition(400, 50), RoutingPosition(400, 400))  # Very long segment
            ],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(400, 400),
            processing_time_ms=20.0
        )

        quality = scorer.calculate_schematic_quality([high_quality_wire, low_quality_wire])

        # Both wires should be categorized
        assert quality.total_wires == 2
        assert quality.high_quality_wires + quality.medium_quality_wires + quality.low_quality_wires == 2


class TestQualityReportGeneration:
    """Test quality report generation"""

    def test_generate_quality_report_structure(self):
        """Test report has correct structure"""
        scorer = QualityScorer()

        wire = RoutingResult(
            segments=[
                (RoutingPosition(0, 0), RoutingPosition(100, 0)),
                (RoutingPosition(100, 0), RoutingPosition(100, 100))
            ],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(100, 100),
            processing_time_ms=1.0
        )

        schematic_quality = scorer.calculate_schematic_quality([wire])
        report = scorer.generate_quality_report(schematic_quality)

        # Check required sections
        assert 'summary' in report
        assert 'category_scores' in report
        assert 'wire_distribution' in report
        assert 'violation_distribution' in report
        assert 'top_violations' in report

    def test_generate_quality_report_summary_fields(self):
        """Test report summary contains all required fields"""
        scorer = QualityScorer()

        wire = RoutingResult(
            segments=[(RoutingPosition(0, 0), RoutingPosition(100, 100))],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(100, 100),
            processing_time_ms=0.5
        )

        schematic_quality = scorer.calculate_schematic_quality([wire])
        report = scorer.generate_quality_report(schematic_quality)

        summary = report['summary']
        assert 'overall_score' in summary
        assert 'rating' in summary
        assert 'total_wires' in summary
        assert 'total_violations' in summary
        assert 'industry_benchmark' in summary
        assert 'vs_benchmark' in summary

    def test_generate_quality_report_category_scores(self):
        """Test report includes all category scores"""
        scorer = QualityScorer()

        wire = RoutingResult(
            segments=[(RoutingPosition(0, 0), RoutingPosition(100, 100))],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(100, 100),
            processing_time_ms=0.5
        )

        schematic_quality = scorer.calculate_schematic_quality([wire])
        report = scorer.generate_quality_report(schematic_quality)

        categories = report['category_scores']
        assert 'routing' in categories
        assert 'electrical' in categories
        assert 'aesthetic' in categories
        assert 'compliance' in categories

        # Each category should have score, weight, contribution
        for category in categories.values():
            assert 'score' in category
            assert 'weight' in category
            assert 'contribution' in category

    def test_generate_quality_report_without_wire_details(self):
        """Test report generation without per-wire details"""
        scorer = QualityScorer()

        wire = RoutingResult(
            segments=[(RoutingPosition(0, 0), RoutingPosition(100, 100))],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(100, 100),
            processing_time_ms=0.5
        )

        schematic_quality = scorer.calculate_schematic_quality([wire])
        report = scorer.generate_quality_report(
            schematic_quality,
            include_wire_details=False
        )

        # Should not include wire_details section
        assert 'wire_details' not in report

    def test_generate_quality_report_with_wire_details(self):
        """Test report generation with per-wire details"""
        scorer = QualityScorer()

        wires = [
            RoutingResult(
                segments=[(RoutingPosition(0, 0), RoutingPosition(100, 100))],
                start=RoutingPosition(0, 0),
                end=RoutingPosition(100, 100),
                processing_time_ms=0.5
            ),
            RoutingResult(
                segments=[
                    (RoutingPosition(0, 0), RoutingPosition(100, 0)),
                    (RoutingPosition(100, 0), RoutingPosition(100, 100))
                ],
                start=RoutingPosition(0, 0),
                end=RoutingPosition(100, 100),
                processing_time_ms=1.0
            )
        ]

        schematic_quality = scorer.calculate_schematic_quality(wires)
        report = scorer.generate_quality_report(
            schematic_quality,
            include_wire_details=True
        )

        # Should include wire_details section
        assert 'wire_details' in report
        assert len(report['wire_details']) == 2

        # Each wire detail should have required fields
        for wire_detail in report['wire_details']:
            assert 'wire_id' in wire_detail
            assert 'overall_score' in wire_detail
            assert 'routing' in wire_detail
            assert 'electrical' in wire_detail
            assert 'aesthetic' in wire_detail
            assert 'compliance' in wire_detail

    def test_quality_rating_assignment(self):
        """Test quality rating string assignment"""
        scorer = QualityScorer()

        # Test rating categories
        assert scorer._get_quality_rating(95.0) == "Excellent"
        assert scorer._get_quality_rating(85.0) == "Good"
        assert scorer._get_quality_rating(75.0) == "Acceptable"
        assert scorer._get_quality_rating(65.0) == "Fair"
        assert scorer._get_quality_rating(50.0) == "Poor"


class TestImprovementSuggestions:
    """Test improvement suggestion generation"""

    def test_suggest_improvements_empty_list(self):
        """Test suggestions with empty low-quality wires list"""
        scorer = QualityScorer()

        suggestions = scorer.suggest_improvements([])

        assert len(suggestions) == 0

    def test_suggest_improvements_electrical_violations(self):
        """Test suggestions prioritize electrical violations"""
        scorer = QualityScorer()

        # Create wire with electrical violation
        wire = RoutingResult(
            segments=[
                (RoutingPosition(0, 0), RoutingPosition(300, 0)),
                (RoutingPosition(300, 0), RoutingPosition(300, 100))
            ],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(300, 100),
            processing_time_ms=1.0
        )

        wire_quality = scorer.calculate_wire_quality(wire)
        suggestions = scorer.suggest_improvements([wire_quality])

        # Should have electrical suggestion with high priority
        electrical_suggestions = [
            s for s in suggestions
            if s.category == QualityCategory.ELECTRICAL
        ]
        assert len(electrical_suggestions) > 0

        # Electrical suggestion should be high priority (1 or 2)
        assert min(s.priority for s in electrical_suggestions) <= 2

    def test_suggest_improvements_routing_violations(self):
        """Test suggestions for routing violations"""
        scorer = QualityScorer()

        # Create wire with many vias
        wire = RoutingResult(
            segments=[
                (RoutingPosition(0, 0), RoutingPosition(10, 0)),
                (RoutingPosition(10, 0), RoutingPosition(10, 10)),
                (RoutingPosition(10, 10), RoutingPosition(20, 10)),
                (RoutingPosition(20, 10), RoutingPosition(20, 20)),
                (RoutingPosition(20, 20), RoutingPosition(30, 20)),
                (RoutingPosition(30, 20), RoutingPosition(30, 30))
            ],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(30, 30),
            processing_time_ms=3.0
        )

        wire_quality = scorer.calculate_wire_quality(wire)
        suggestions = scorer.suggest_improvements([wire_quality])

        # Should have routing suggestion
        routing_suggestions = [
            s for s in suggestions
            if s.category == QualityCategory.ROUTING
        ]
        assert len(routing_suggestions) > 0

    def test_suggest_improvements_max_suggestions(self):
        """Test max_suggestions parameter limits results"""
        scorer = QualityScorer()

        # Create multiple low-quality wires
        wires = []
        for i in range(10):
            wire = RoutingResult(
                segments=[
                    (RoutingPosition(0, 0), RoutingPosition(10 * i, 0)),
                    (RoutingPosition(10 * i, 0), RoutingPosition(10 * i, 10)),
                    (RoutingPosition(10 * i, 10), RoutingPosition(20 * i, 10)),
                    (RoutingPosition(20 * i, 10), RoutingPosition(20 * i, 20))
                ],
                start=RoutingPosition(0, 0),
                end=RoutingPosition(20 * i, 20),
                processing_time_ms=5.0
            )
            wires.append(scorer.calculate_wire_quality(wire))

        suggestions = scorer.suggest_improvements(wires, max_suggestions=3)

        # Should limit to 3 suggestions
        assert len(suggestions) <= 3

    def test_improvement_suggestion_structure(self):
        """Test improvement suggestions have correct structure"""
        scorer = QualityScorer()

        wire = RoutingResult(
            segments=[
                (RoutingPosition(0, 0), RoutingPosition(100, 0)),
                (RoutingPosition(100, 0), RoutingPosition(100, 50)),
                (RoutingPosition(100, 50), RoutingPosition(200, 50)),
                (RoutingPosition(200, 50), RoutingPosition(200, 100))
            ],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(200, 100),
            processing_time_ms=3.0
        )

        wire_quality = scorer.calculate_wire_quality(wire)
        suggestions = scorer.suggest_improvements([wire_quality])

        # Each suggestion should have required fields
        for suggestion in suggestions:
            assert isinstance(suggestion.priority, int)
            assert 1 <= suggestion.priority <= 5
            assert isinstance(suggestion.category, QualityCategory)
            assert len(suggestion.description) > 0
            assert suggestion.expected_improvement >= 0
            assert len(suggestion.implementation) > 0
            assert suggestion.estimated_effort in ['low', 'medium', 'high']


class TestEdgeCases:
    """Test edge cases and error handling"""

    def test_zero_length_wire(self):
        """Test handling of zero-length wire"""
        scorer = QualityScorer()

        wire = RoutingResult(
            segments=[(RoutingPosition(0, 0), RoutingPosition(0, 0))],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(0, 0),
            processing_time_ms=0.1
        )

        quality = scorer.calculate_wire_quality(wire)

        # Should handle gracefully without errors
        assert 0 <= quality.overall <= 100

    def test_single_segment_wire(self):
        """Test handling of single-segment wire"""
        scorer = QualityScorer()

        wire = RoutingResult(
            segments=[(RoutingPosition(0, 0), RoutingPosition(100, 100))],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(100, 100),
            processing_time_ms=0.5
        )

        quality = scorer.calculate_wire_quality(wire)

        # Should have high scores (optimal routing)
        assert quality.overall >= 80

    def test_very_long_wire(self):
        """Test handling of very long wire"""
        scorer = QualityScorer()

        wire = RoutingResult(
            segments=[
                (RoutingPosition(0, 0), RoutingPosition(500, 0)),
                (RoutingPosition(500, 0), RoutingPosition(500, 500))
            ],
            start=RoutingPosition(0, 0),
            end=RoutingPosition(500, 500),
            processing_time_ms=2.0
        )

        quality = scorer.calculate_wire_quality(wire)

        # Should have violations for excessive length
        length_violations = [
            v for v in quality.violations
            if 'length' in v.description.lower()
        ]
        assert len(length_violations) > 0

    def test_nan_prevention(self):
        """Test that NaN values are prevented"""
        scorer = QualityScorer()

        # Pathological case
        wire = RoutingResult(
            segments=[(RoutingPosition(1e10, 1e10), RoutingPosition(1e10 + 1, 1e10 + 1))],
            start=RoutingPosition(1e10, 1e10),
            end=RoutingPosition(1e10 + 1, 1e10 + 1),
            processing_time_ms=0.001
        )

        quality = scorer.calculate_wire_quality(wire)

        # Should not have NaN values
        assert not math.isnan(quality.overall)
        assert not math.isnan(quality.routing)
        assert not math.isnan(quality.electrical)
        assert not math.isnan(quality.aesthetic)
        assert not math.isnan(quality.compliance)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
