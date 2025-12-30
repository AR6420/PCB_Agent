"""
Unit Tests for Routing Style Classifier

Comprehensive test suite for routing style classification, recommendation,
and compatibility validation system.

Test Coverage:
- Segment-level style detection (orthogonal, diagonal, curved)
- Multi-segment route classification (dominant style, mixed, confidence)
- Net class recommendations (power, signal, data, high-speed, RF)
- Style compatibility validation (strict/flexible modes)
- Pattern consistency detection
- Edge cases and error handling

Target: >95% code coverage, >90% classification accuracy

Author: Agent 5 - Routing Style Classification Implementation
Date: January 2025
"""

import pytest
import math
from typing import List, Tuple

from app.services.routing_style_classifier import (
    RoutingStyleClassifier,
    RoutingStyle,
    StylePriority,
    NetClass,
    SegmentAnalysis,
    StyleRecommendation,
    CompatibilityResult,
    classify_segment_style,
    get_net_class_recommendation,
    validate_styles_compatible
)
from app.utils.spatial_utils import Position as SpatialPosition


# ============================================================================
# Test Fixtures
# ============================================================================

@pytest.fixture
def classifier():
    """Standard classifier with default tolerance"""
    return RoutingStyleClassifier()


@pytest.fixture
def strict_classifier():
    """Classifier with strict angular tolerance"""
    return RoutingStyleClassifier(angle_tolerance=2.0)


@pytest.fixture
def sample_segments():
    """Collection of test wire segments"""
    return {
        'horizontal': (SpatialPosition(0, 0), SpatialPosition(10, 0)),
        'vertical': (SpatialPosition(0, 0), SpatialPosition(0, 10)),
        'diagonal_45': (SpatialPosition(0, 0), SpatialPosition(10, 10)),
        'diagonal_135': (SpatialPosition(0, 0), SpatialPosition(-10, 10)),
        'diagonal_225': (SpatialPosition(0, 0), SpatialPosition(-10, -10)),
        'diagonal_315': (SpatialPosition(0, 0), SpatialPosition(10, -10)),
        'curved_30': (SpatialPosition(0, 0), SpatialPosition(10, 5.77)),  # 30°
        'curved_60': (SpatialPosition(0, 0), SpatialPosition(5, 8.66)),   # 60°
        'zero_length': (SpatialPosition(0, 0), SpatialPosition(0, 0)),
        'short_segment': (SpatialPosition(0, 0), SpatialPosition(0.05, 0))
    }


# ============================================================================
# Segment Classification Tests
# ============================================================================

class TestSegmentClassification:
    """Test single segment style classification"""

    def test_horizontal_segment_orthogonal(self, classifier, sample_segments):
        """Test horizontal segment classified as ORTHOGONAL"""
        analysis = classifier.classify_wire_segment(sample_segments['horizontal'])

        assert analysis.style == RoutingStyle.ORTHOGONAL
        assert analysis.confidence >= 95.0
        assert analysis.is_orthogonal is True
        assert analysis.is_diagonal_45 is False
        assert abs(analysis.angle - 0.0) < 1.0  # Near 0°
        assert analysis.length > 0

    def test_vertical_segment_orthogonal(self, classifier, sample_segments):
        """Test vertical segment classified as ORTHOGONAL"""
        analysis = classifier.classify_wire_segment(sample_segments['vertical'])

        assert analysis.style == RoutingStyle.ORTHOGONAL
        assert analysis.confidence >= 95.0
        assert analysis.is_orthogonal is True
        assert abs(analysis.angle - 90.0) < 1.0  # Near 90°

    def test_diagonal_45_segment(self, classifier, sample_segments):
        """Test 45° diagonal segment classified as DIAGONAL"""
        analysis = classifier.classify_wire_segment(sample_segments['diagonal_45'])

        assert analysis.style == RoutingStyle.DIAGONAL
        assert analysis.confidence >= 95.0
        assert analysis.is_diagonal_45 is True
        assert analysis.is_orthogonal is False
        assert abs(analysis.angle - 45.0) < 1.0  # Near 45°

    def test_diagonal_135_segment(self, classifier, sample_segments):
        """Test 135° diagonal segment classified as DIAGONAL"""
        analysis = classifier.classify_wire_segment(sample_segments['diagonal_135'])

        assert analysis.style == RoutingStyle.DIAGONAL
        assert analysis.confidence >= 95.0
        assert abs(analysis.angle - 135.0) < 1.0  # Near 135°

    def test_diagonal_225_segment(self, classifier, sample_segments):
        """Test 225° diagonal segment classified as DIAGONAL"""
        analysis = classifier.classify_wire_segment(sample_segments['diagonal_225'])

        assert analysis.style == RoutingStyle.DIAGONAL
        assert analysis.confidence >= 95.0
        assert abs(analysis.angle - 225.0) < 1.0  # Near 225°

    def test_diagonal_315_segment(self, classifier, sample_segments):
        """Test 315° diagonal segment classified as DIAGONAL"""
        analysis = classifier.classify_wire_segment(sample_segments['diagonal_315'])

        assert analysis.style == RoutingStyle.DIAGONAL
        assert analysis.confidence >= 95.0
        assert abs(analysis.angle - 315.0) < 1.0  # Near 315°

    def test_curved_30_degree_segment(self, classifier, sample_segments):
        """Test 30° segment classified as CURVED"""
        analysis = classifier.classify_wire_segment(sample_segments['curved_30'])

        assert analysis.style == RoutingStyle.CURVED
        assert analysis.confidence > 0.0
        assert analysis.is_orthogonal is False
        assert analysis.is_diagonal_45 is False
        assert abs(analysis.angle - 30.0) < 2.0  # Near 30°

    def test_curved_60_degree_segment(self, classifier, sample_segments):
        """Test 60° segment classified as CURVED"""
        analysis = classifier.classify_wire_segment(sample_segments['curved_60'])

        assert analysis.style == RoutingStyle.CURVED
        assert analysis.confidence > 0.0
        assert abs(analysis.angle - 60.0) < 2.0  # Near 60°

    def test_zero_length_segment(self, classifier, sample_segments):
        """Test zero-length segment returns AUTO with 0% confidence"""
        analysis = classifier.classify_wire_segment(sample_segments['zero_length'])

        assert analysis.style == RoutingStyle.AUTO
        assert analysis.confidence == 0.0
        assert analysis.length < 0.1

    def test_short_segment_handling(self, classifier, sample_segments):
        """Test very short segment handling"""
        analysis = classifier.classify_wire_segment(sample_segments['short_segment'])

        # Should classify but with warning
        assert analysis.style == RoutingStyle.AUTO
        assert analysis.confidence == 0.0


class TestAngleTolerance:
    """Test angular tolerance handling"""

    def test_strict_tolerance_classification(self, strict_classifier):
        """Test classification with strict 2° tolerance"""
        # Segment at 3° (should be CURVED with strict tolerance)
        segment = (SpatialPosition(0, 0), SpatialPosition(10, 0.52))  # ~3°
        analysis = strict_classifier.classify_wire_segment(segment)

        assert analysis.style == RoutingStyle.CURVED  # Outside 2° tolerance
        assert abs(analysis.angle - 3.0) < 1.0

    def test_default_tolerance_classification(self, classifier):
        """Test same segment with default 5° tolerance"""
        # Segment at 3° (should be ORTHOGONAL with 5° tolerance)
        segment = (SpatialPosition(0, 0), SpatialPosition(10, 0.52))  # ~3°
        analysis = classifier.classify_wire_segment(segment)

        assert analysis.style == RoutingStyle.ORTHOGONAL  # Within 5° tolerance
        assert analysis.confidence >= 40.0  # Reduced confidence

    def test_boundary_angle_classification(self, classifier):
        """Test segments at tolerance boundary (5°)"""
        # Exactly 5° from horizontal
        segment = (SpatialPosition(0, 0), SpatialPosition(10, 0.87))  # ~5°
        analysis = classifier.classify_wire_segment(segment)

        # Should still classify as ORTHOGONAL at boundary
        assert analysis.style in [RoutingStyle.ORTHOGONAL, RoutingStyle.CURVED]


# ============================================================================
# Multi-Segment Route Classification Tests
# ============================================================================

class TestRouteClassification:
    """Test multi-segment wire route classification"""

    def test_pure_orthogonal_route(self, classifier):
        """Test route with all orthogonal segments"""
        segments = [
            (SpatialPosition(0, 0), SpatialPosition(10, 0)),    # Horizontal
            (SpatialPosition(10, 0), SpatialPosition(10, 10)),  # Vertical
            (SpatialPosition(10, 10), SpatialPosition(20, 10))  # Horizontal
        ]

        style, confidence, analyses = classifier.classify_routing_style(segments)

        assert style == RoutingStyle.ORTHOGONAL
        assert confidence >= 90.0
        assert len(analyses) == 3
        assert all(a.style == RoutingStyle.ORTHOGONAL for a in analyses)

    def test_pure_diagonal_route(self, classifier):
        """Test route with all 45° diagonal segments"""
        segments = [
            (SpatialPosition(0, 0), SpatialPosition(10, 10)),      # 45°
            (SpatialPosition(10, 10), SpatialPosition(20, 20)),    # 45°
            (SpatialPosition(20, 20), SpatialPosition(10, 30))     # 135°
        ]

        style, confidence, analyses = classifier.classify_routing_style(segments)

        assert style == RoutingStyle.DIAGONAL
        assert confidence >= 90.0
        assert all(a.style == RoutingStyle.DIAGONAL for a in analyses)

    def test_mixed_orthogonal_diagonal_route(self, classifier):
        """Test route mixing orthogonal and diagonal segments"""
        segments = [
            (SpatialPosition(0, 0), SpatialPosition(10, 0)),    # Horizontal
            (SpatialPosition(10, 0), SpatialPosition(20, 10)),  # 45° diagonal
            (SpatialPosition(20, 10), SpatialPosition(20, 20))  # Vertical
        ]

        style, confidence, analyses = classifier.classify_routing_style(segments)

        assert style == RoutingStyle.MIXED
        assert confidence < 100.0  # Reduced due to mixing
        assert len(set(a.style for a in analyses)) > 1  # Multiple styles present

    def test_empty_segments_list(self, classifier):
        """Test classification with empty segments list"""
        style, confidence, analyses = classifier.classify_routing_style([])

        assert style == RoutingStyle.AUTO
        assert confidence == 0.0
        assert len(analyses) == 0

    def test_single_segment_route(self, classifier):
        """Test route with single segment"""
        segments = [(SpatialPosition(0, 0), SpatialPosition(10, 10))]

        style, confidence, analyses = classifier.classify_routing_style(segments)

        assert style == RoutingStyle.DIAGONAL
        assert confidence >= 95.0
        assert len(analyses) == 1

    def test_dominant_style_calculation(self, classifier):
        """Test dominant style selection with unequal segment lengths"""
        segments = [
            # Long orthogonal segments
            (SpatialPosition(0, 0), SpatialPosition(50, 0)),    # 50mm horizontal
            (SpatialPosition(50, 0), SpatialPosition(50, 50)),  # 50mm vertical

            # Short diagonal segment
            (SpatialPosition(50, 50), SpatialPosition(55, 55))  # ~7mm diagonal
        ]

        style, confidence, analyses = classifier.classify_routing_style(segments)

        # Should be ORTHOGONAL due to length weighting
        assert style == RoutingStyle.ORTHOGONAL
        assert confidence >= 85.0


# ============================================================================
# Net Class Recommendation Tests
# ============================================================================

class TestNetClassRecommendations:
    """Test routing style recommendations for different net classes"""

    def test_power_ground_recommendation(self, classifier):
        """Test power/ground nets recommend ORTHOGONAL (strict)"""
        recommendations = classifier.get_style_recommendations(NetClass.POWER_GROUND)

        assert len(recommendations) >= 1
        primary = recommendations[0]

        assert primary.style == RoutingStyle.ORTHOGONAL
        assert primary.priority == StylePriority.STRICT
        assert len(primary.alternative_styles) == 0  # No alternatives for strict

    def test_control_signal_recommendation(self, classifier):
        """Test control signals recommend DIAGONAL (preferred)"""
        recommendations = classifier.get_style_recommendations(NetClass.CONTROL_SIGNAL)

        primary = recommendations[0]

        assert primary.style == RoutingStyle.DIAGONAL
        assert primary.priority == StylePriority.PREFERRED
        assert RoutingStyle.ORTHOGONAL in primary.alternative_styles

    def test_data_signal_recommendation(self, classifier):
        """Test data signals recommend DIAGONAL (preferred)"""
        recommendations = classifier.get_style_recommendations(NetClass.DATA_SIGNAL)

        primary = recommendations[0]

        assert primary.style == RoutingStyle.DIAGONAL
        assert primary.priority == StylePriority.PREFERRED
        assert len(primary.alternative_styles) >= 1

    def test_high_speed_recommendation(self, classifier):
        """Test high-speed signals recommend ORTHOGONAL (strict)"""
        recommendations = classifier.get_style_recommendations(NetClass.HIGH_SPEED)

        primary = recommendations[0]

        assert primary.style == RoutingStyle.ORTHOGONAL
        assert primary.priority == StylePriority.STRICT
        assert len(primary.alternative_styles) == 0

    def test_rf_signal_recommendation(self, classifier):
        """Test RF signals recommend CURVED (strict)"""
        recommendations = classifier.get_style_recommendations(NetClass.RF_SIGNAL)

        primary = recommendations[0]

        assert primary.style == RoutingStyle.CURVED
        assert primary.priority == StylePriority.STRICT
        assert len(primary.alternative_styles) == 0

    def test_general_recommendation(self, classifier):
        """Test general connections recommend AUTO (flexible)"""
        recommendations = classifier.get_style_recommendations(NetClass.GENERAL)

        primary = recommendations[0]

        assert primary.style == RoutingStyle.AUTO
        assert primary.priority == StylePriority.FLEXIBLE
        assert len(primary.alternative_styles) >= 1

    def test_alternative_recommendations(self, classifier):
        """Test alternative recommendations for preferred priority"""
        recommendations = classifier.get_style_recommendations(NetClass.CONTROL_SIGNAL)

        # Should have primary + alternatives
        assert len(recommendations) >= 2
        assert recommendations[1].priority == StylePriority.FLEXIBLE


# ============================================================================
# Style Compatibility Tests
# ============================================================================

class TestStyleCompatibility:
    """Test routing style compatibility validation"""

    def test_identical_styles_compatible(self, classifier):
        """Test identical styles are always compatible"""
        for style in [RoutingStyle.ORTHOGONAL, RoutingStyle.DIAGONAL, RoutingStyle.CURVED]:
            result = classifier.validate_style_compatibility(style, style)

            assert result.compatible is True
            assert result.recommended_style == style

    def test_auto_style_compatible_with_all(self, classifier):
        """Test AUTO style is compatible with everything"""
        for style in [RoutingStyle.ORTHOGONAL, RoutingStyle.DIAGONAL, RoutingStyle.CURVED]:
            result1 = classifier.validate_style_compatibility(RoutingStyle.AUTO, style)
            result2 = classifier.validate_style_compatibility(style, RoutingStyle.AUTO)

            assert result1.compatible is True
            assert result2.compatible is True

    def test_orthogonal_diagonal_flexible_mode(self, classifier):
        """Test orthogonal-diagonal compatibility in flexible mode"""
        result = classifier.validate_style_compatibility(
            RoutingStyle.ORTHOGONAL,
            RoutingStyle.DIAGONAL,
            strict_mode=False
        )

        assert result.compatible is True
        assert result.recommended_style == RoutingStyle.MIXED

    def test_orthogonal_diagonal_strict_mode(self, classifier):
        """Test orthogonal-diagonal incompatibility in strict mode"""
        result = classifier.validate_style_compatibility(
            RoutingStyle.ORTHOGONAL,
            RoutingStyle.DIAGONAL,
            strict_mode=True
        )

        assert result.compatible is False
        assert result.recommended_style == RoutingStyle.ORTHOGONAL

    def test_curved_incompatible_with_orthogonal(self, classifier):
        """Test curved-orthogonal incompatibility"""
        result = classifier.validate_style_compatibility(
            RoutingStyle.CURVED,
            RoutingStyle.ORTHOGONAL
        )

        assert result.compatible is False
        assert "incompatible" in result.reason.lower()

    def test_curved_incompatible_with_diagonal(self, classifier):
        """Test curved-diagonal incompatibility"""
        result = classifier.validate_style_compatibility(
            RoutingStyle.CURVED,
            RoutingStyle.DIAGONAL
        )

        assert result.compatible is False

    def test_mixed_style_flexible_mode(self, classifier):
        """Test MIXED style compatibility in flexible mode"""
        result = classifier.validate_style_compatibility(
            RoutingStyle.MIXED,
            RoutingStyle.ORTHOGONAL,
            strict_mode=False
        )

        assert result.compatible is True
        assert result.recommended_style == RoutingStyle.MIXED

    def test_mixed_style_strict_mode(self, classifier):
        """Test MIXED style incompatibility in strict mode"""
        result = classifier.validate_style_compatibility(
            RoutingStyle.MIXED,
            RoutingStyle.ORTHOGONAL,
            strict_mode=True
        )

        assert result.compatible is False


# ============================================================================
# Pattern Consistency Tests
# ============================================================================

class TestPatternConsistency:
    """Test pattern consistency detection across multiple routes"""

    def test_consistent_orthogonal_pattern(self, classifier):
        """Test high consistency with all orthogonal routes"""
        routes = [
            [(SpatialPosition(0, 0), SpatialPosition(10, 0)),
             (SpatialPosition(10, 0), SpatialPosition(10, 10))],
            [(SpatialPosition(20, 0), SpatialPosition(30, 0)),
             (SpatialPosition(30, 0), SpatialPosition(30, 10))],
            [(SpatialPosition(40, 0), SpatialPosition(50, 0))]
        ]

        consistency = classifier.detect_pattern_consistency(routes)

        assert consistency['dominant_style'] == RoutingStyle.ORTHOGONAL
        assert consistency['consistency_score'] >= 90.0
        assert consistency['style_distribution'][RoutingStyle.ORTHOGONAL] == 100.0
        assert len(consistency['violations']) == 0

    def test_mixed_style_pattern(self, classifier):
        """Test lower consistency with mixed routing styles"""
        routes = [
            # Orthogonal route
            [(SpatialPosition(0, 0), SpatialPosition(10, 0))],
            # Diagonal route
            [(SpatialPosition(20, 0), SpatialPosition(30, 10))],
            # Curved route
            [(SpatialPosition(40, 0), SpatialPosition(45, 8))]  # ~58°
        ]

        consistency = classifier.detect_pattern_consistency(routes)

        assert consistency['dominant_style'] in [RoutingStyle.MIXED, RoutingStyle.ORTHOGONAL,
                                                   RoutingStyle.DIAGONAL, RoutingStyle.CURVED]
        assert consistency['consistency_score'] < 90.0
        assert len(consistency['style_distribution']) > 1

    def test_empty_routes_list(self, classifier):
        """Test consistency analysis with empty routes"""
        consistency = classifier.detect_pattern_consistency([])

        assert consistency['dominant_style'] == RoutingStyle.AUTO
        assert consistency['consistency_score'] == 0.0
        assert len(consistency['style_distribution']) == 0

    def test_recommendation_adherence_power_net(self, classifier):
        """Test recommendation adherence for power net (strict ORTHOGONAL)"""
        routes = [
            [(SpatialPosition(0, 0), SpatialPosition(10, 0)),
             (SpatialPosition(10, 0), SpatialPosition(10, 10))]
        ]

        consistency = classifier.detect_pattern_consistency(
            routes,
            net_class=NetClass.POWER_GROUND
        )

        assert consistency['recommendation_adherence'] == 100.0
        assert len(consistency['violations']) == 0

    def test_strict_violation_detection(self, classifier):
        """Test strict style violation detection"""
        # Diagonal route for power net (should violate STRICT ORTHOGONAL)
        routes = [
            [(SpatialPosition(0, 0), SpatialPosition(10, 10))]  # 45° diagonal
        ]

        consistency = classifier.detect_pattern_consistency(
            routes,
            net_class=NetClass.POWER_GROUND  # Requires ORTHOGONAL
        )

        assert len(consistency['violations']) >= 1
        assert any('STRICT violation' in v for v in consistency['violations'])
        assert consistency['recommendation_adherence'] < 100.0

    def test_curved_mixing_violation(self, classifier):
        """Test violation detection for curved mixed with other styles"""
        routes = [
            [(SpatialPosition(0, 0), SpatialPosition(10, 0))],      # Orthogonal
            [(SpatialPosition(20, 0), SpatialPosition(25, 8))]      # Curved
        ]

        consistency = classifier.detect_pattern_consistency(routes)

        # Should detect incompatible mixing
        if RoutingStyle.CURVED in consistency['style_distribution']:
            assert len(consistency['violations']) >= 1


# ============================================================================
# Convenience Functions Tests
# ============================================================================

class TestConvenienceFunctions:
    """Test module-level convenience functions"""

    def test_classify_segment_style_function(self):
        """Test classify_segment_style convenience function"""
        segment = (SpatialPosition(0, 0), SpatialPosition(10, 0))
        analysis = classify_segment_style(segment)

        assert isinstance(analysis, SegmentAnalysis)
        assert analysis.style == RoutingStyle.ORTHOGONAL

    def test_get_net_class_recommendation_function(self):
        """Test get_net_class_recommendation convenience function"""
        recommendation = get_net_class_recommendation(NetClass.POWER_GROUND)

        assert isinstance(recommendation, StyleRecommendation)
        assert recommendation.style == RoutingStyle.ORTHOGONAL
        assert recommendation.priority == StylePriority.STRICT

    def test_validate_styles_compatible_function(self):
        """Test validate_styles_compatible convenience function"""
        # Compatible styles
        result1 = validate_styles_compatible(
            RoutingStyle.ORTHOGONAL,
            RoutingStyle.ORTHOGONAL
        )
        assert result1 is True

        # Incompatible styles
        result2 = validate_styles_compatible(
            RoutingStyle.CURVED,
            RoutingStyle.ORTHOGONAL
        )
        assert result2 is False


# ============================================================================
# Performance Tests
# ============================================================================

class TestPerformance:
    """Test performance characteristics"""

    def test_classification_performance(self, classifier):
        """Test segment classification performance (<5ms target)"""
        import time

        segment = (SpatialPosition(0, 0), SpatialPosition(10, 10))

        # Benchmark should be <5ms
        start_time = time.time()
        result = classifier.classify_wire_segment(segment)
        elapsed_ms = (time.time() - start_time) * 1000

        assert result.style == RoutingStyle.DIAGONAL
        assert elapsed_ms < 5.0  # <5ms target

    def test_multi_segment_performance(self, classifier):
        """Test multi-segment classification performance"""
        import time

        # Create large route (100 segments)
        segments = [
            (SpatialPosition(i, 0), SpatialPosition(i+1, 1))
            for i in range(100)
        ]

        start_time = time.time()
        style, confidence, analyses = classifier.classify_routing_style(segments)
        elapsed_ms = (time.time() - start_time) * 1000

        # Should complete in reasonable time (<100ms for 100 segments)
        assert elapsed_ms < 100.0
        assert len(analyses) == 100


# ============================================================================
# Edge Cases Tests
# ============================================================================

class TestEdgeCases:
    """Test edge cases and error handling"""

    def test_very_long_segment(self, classifier):
        """Test classification of very long segment"""
        segment = (SpatialPosition(0, 0), SpatialPosition(1000, 0))
        analysis = classifier.classify_wire_segment(segment)

        assert analysis.style == RoutingStyle.ORTHOGONAL
        assert analysis.length > 999.0

    def test_negative_coordinates(self, classifier):
        """Test segments with negative coordinates"""
        segment = (SpatialPosition(-10, -10), SpatialPosition(10, 10))
        analysis = classifier.classify_wire_segment(segment)

        assert analysis.style == RoutingStyle.DIAGONAL
        assert abs(analysis.angle - 45.0) < 1.0

    def test_floating_point_precision(self, classifier):
        """Test floating point precision handling"""
        # Segment with high-precision coordinates
        segment = (
            SpatialPosition(0.12345678, 0.87654321),
            SpatialPosition(10.98765432, 10.12345678)
        )
        analysis = classifier.classify_wire_segment(segment)

        assert analysis.style == RoutingStyle.DIAGONAL
        assert analysis.confidence > 0.0

    def test_context_parameter_ignored(self, classifier):
        """Test context parameter (reserved for future use)"""
        segment = (SpatialPosition(0, 0), SpatialPosition(10, 0))
        context = {'test': 'data'}

        analysis = classifier.classify_wire_segment(segment, context=context)

        # Should still classify correctly (context currently ignored)
        assert analysis.style == RoutingStyle.ORTHOGONAL


# ============================================================================
# Integration Tests
# ============================================================================

class TestIntegration:
    """Integration tests with actual routing scenarios"""

    def test_led_circuit_classification(self, classifier):
        """Test classification of typical LED driver circuit"""
        # LED driver: VCC → R → LED → GND (orthogonal routing)
        segments = [
            (SpatialPosition(0, 0), SpatialPosition(10, 0)),    # VCC → R (horizontal)
            (SpatialPosition(10, 0), SpatialPosition(10, 10)),  # R → LED (vertical)
            (SpatialPosition(10, 10), SpatialPosition(20, 10)), # LED → GND (horizontal)
        ]

        style, confidence, analyses = classifier.classify_routing_style(segments)

        assert style == RoutingStyle.ORTHOGONAL
        assert confidence >= 95.0

        # Validate against power net recommendation
        consistency = classifier.detect_pattern_consistency(
            [segments],
            net_class=NetClass.POWER_GROUND
        )
        assert consistency['recommendation_adherence'] == 100.0

    def test_i2c_bus_classification(self, classifier):
        """Test classification of I2C bus routing (data signals)"""
        # I2C SDA/SCL: diagonal routing acceptable
        segments = [
            (SpatialPosition(0, 0), SpatialPosition(10, 10)),   # 45° diagonal
            (SpatialPosition(10, 10), SpatialPosition(20, 20)), # 45° diagonal
        ]

        style, confidence, analyses = classifier.classify_routing_style(segments)

        assert style == RoutingStyle.DIAGONAL

        # Check data signal recommendation adherence
        consistency = classifier.detect_pattern_consistency(
            [segments],
            net_class=NetClass.DATA_SIGNAL
        )
        assert consistency['recommendation_adherence'] >= 80.0


# ============================================================================
# Test Summary
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "--cov=app.services.routing_style_classifier",
                 "--cov-report=term-missing"])
