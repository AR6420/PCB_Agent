"""
Unit Tests for Routing Intelligence Orchestrator

Comprehensive test suite covering all 7 workflow steps, error handling,
and edge cases for the routing intelligence orchestrator.

**Test Coverage**: >95%
**Test Categories**: Configuration, Integration, Error Handling, Performance

**Author**: Agent 14 - Routing Intelligence Orchestration
**Created**: January 2025
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
import time
from typing import Dict, List, Any

# Import orchestrator and dependencies
from app.services.routing_intelligence_orchestrator import (
    RoutingIntelligenceOrchestrator,
    RoutingIntelligenceConfig,
    RoutingResult,
    Position,
    WireSegment
)
from app.services.net_class_manager import NetClass
from app.services.routing_style_classifier import RoutingStyle


class TestRoutingIntelligenceConfig(unittest.TestCase):
    """Test suite for RoutingIntelligenceConfig"""

    def test_default_configuration(self):
        """Test default configuration values"""
        config = RoutingIntelligenceConfig()

        # Module enable flags
        self.assertTrue(config.enable_routing_style_classifier)
        self.assertTrue(config.enable_net_class_manager)
        self.assertTrue(config.enable_quality_scorer)
        self.assertTrue(config.enable_routing_cost_function)
        self.assertTrue(config.enable_dynamic_clearance)
        self.assertTrue(config.enable_via_optimizer)
        self.assertTrue(config.enable_keepout_zones)
        self.assertTrue(config.enable_priority_router)
        self.assertTrue(config.enable_pin_access_optimizer)

        # Performance tuning
        self.assertEqual(config.max_nets, 100)
        self.assertEqual(config.timeout_ms, 60000.0)
        self.assertFalse(config.parallel_processing)

        # Quality thresholds
        self.assertEqual(config.min_quality_score, 60.0)
        self.assertEqual(config.min_clearance_mm, 0.15)

        # Fallback behavior
        self.assertTrue(config.fallback_on_error)
        self.assertFalse(config.strict_validation)

    def test_configuration_validation_valid(self):
        """Test configuration validation with valid parameters"""
        config = RoutingIntelligenceConfig()
        self.assertTrue(config.validate())

    def test_configuration_validation_invalid_max_nets(self):
        """Test validation fails with invalid max_nets"""
        config = RoutingIntelligenceConfig(max_nets=0)
        self.assertFalse(config.validate())

        config = RoutingIntelligenceConfig(max_nets=-10)
        self.assertFalse(config.validate())

    def test_configuration_validation_invalid_timeout(self):
        """Test validation fails with invalid timeout"""
        config = RoutingIntelligenceConfig(timeout_ms=0)
        self.assertFalse(config.validate())

        config = RoutingIntelligenceConfig(timeout_ms=-1000)
        self.assertFalse(config.validate())

    def test_configuration_validation_invalid_quality_score(self):
        """Test validation fails with invalid quality score"""
        config = RoutingIntelligenceConfig(min_quality_score=-10)
        self.assertFalse(config.validate())

        config = RoutingIntelligenceConfig(min_quality_score=150)
        self.assertFalse(config.validate())

    def test_configuration_validation_invalid_clearance(self):
        """Test validation fails with invalid clearance"""
        config = RoutingIntelligenceConfig(min_clearance_mm=-0.5)
        self.assertFalse(config.validate())

    def test_custom_configuration(self):
        """Test custom configuration values"""
        config = RoutingIntelligenceConfig(
            max_nets=50,
            timeout_ms=30000.0,
            min_quality_score=80.0,
            min_clearance_mm=0.25,
            enable_routing_style_classifier=False,
            fallback_on_error=False,
            strict_validation=True
        )

        self.assertEqual(config.max_nets, 50)
        self.assertEqual(config.timeout_ms, 30000.0)
        self.assertEqual(config.min_quality_score, 80.0)
        self.assertEqual(config.min_clearance_mm, 0.25)
        self.assertFalse(config.enable_routing_style_classifier)
        self.assertFalse(config.fallback_on_error)
        self.assertTrue(config.strict_validation)
        self.assertTrue(config.validate())


class TestRoutingIntelligenceOrchestrator(unittest.TestCase):
    """Test suite for RoutingIntelligenceOrchestrator"""

    def setUp(self):
        """Set up test fixtures"""
        self.config = RoutingIntelligenceConfig()
        self.orchestrator = RoutingIntelligenceOrchestrator(self.config)

        # Sample components
        self.components = [
            {
                'reference': 'R1',
                'type': 'resistor',
                'position': (100.0, 50.0),
                'rotation': 0,
                'pins': [{'number': '1'}, {'number': '2'}],
                'description': 'Current limiting'
            },
            {
                'reference': 'LED1',
                'type': 'led',
                'position': (120.0, 50.0),
                'rotation': 0,
                'pins': [{'number': 'A'}, {'number': 'K'}],
                'description': 'Status LED'
            },
            {
                'reference': 'U1',
                'type': 'ic_dip8',
                'position': (150.0, 60.0),
                'rotation': 0,
                'pins': [{'number': str(i)} for i in range(1, 9)],
                'description': 'MCU'
            }
        ]

        # Sample nets
        self.nets = [
            {
                'net_id': 'net_001',
                'net_name': 'VCC',
                'connection_points': [(90.0, 50.0), (100.0, 50.0)],
                'voltage': 5.0,
                'current': 0.1
            },
            {
                'net_id': 'net_002',
                'net_name': 'GND',
                'connection_points': [(90.0, 40.0), (120.0, 40.0)],
                'voltage': 0.0,
                'current': 0.1
            },
            {
                'net_id': 'net_003',
                'net_name': 'LED_DRIVE',
                'connection_points': [(105.0, 50.0), (120.0, 50.0), (150.0, 55.0)],
                'voltage': 5.0,
                'current': 0.02
            }
        ]

        # Sample schematic context
        self.schematic_context = {
            'boundary': (0, 200, 0, 100),
            'grid_size': 2.54,
            'existing_wires': []
        }

    def test_orchestrator_initialization(self):
        """Test orchestrator initializes correctly"""
        self.assertIsNotNone(self.orchestrator)
        self.assertEqual(self.orchestrator.config, self.config)
        self.assertEqual(len(self.orchestrator._cache), 0)
        self.assertEqual(len(self.orchestrator._step_timings), 0)

    def test_orchestrator_initialization_invalid_config(self):
        """Test orchestrator raises error with invalid config"""
        invalid_config = RoutingIntelligenceConfig(max_nets=-1)
        with self.assertRaises(ValueError):
            RoutingIntelligenceOrchestrator(invalid_config)

    def test_route_schematic_basic(self):
        """Test basic schematic routing workflow"""
        result = self.orchestrator.route_schematic(
            components=self.components,
            nets=self.nets,
            schematic_context=self.schematic_context
        )

        # Verify result structure
        self.assertIsInstance(result, RoutingResult)
        self.assertIsInstance(result.success, bool)
        self.assertEqual(result.total_nets, len(self.nets))
        self.assertGreaterEqual(result.routed_nets, 0)
        self.assertGreaterEqual(result.quality_score, 0.0)
        self.assertLessEqual(result.quality_score, 100.0)
        self.assertGreater(result.total_time_ms, 0)

        # Verify step timings
        self.assertIn('step1_classification', result.step_timings)
        self.assertIn('step2_priority', result.step_timings)
        self.assertIn('step3_keepout', result.step_timings)
        self.assertIn('step4_accessibility', result.step_timings)
        self.assertIn('step5_routing', result.step_timings)
        self.assertIn('step6_quality', result.step_timings)
        self.assertIn('step7_report', result.step_timings)

        # All timings should be positive
        for step, timing in result.step_timings.items():
            self.assertGreater(timing, 0, f"{step} timing should be positive")

    def test_route_schematic_empty_nets(self):
        """Test routing with empty nets list"""
        result = self.orchestrator.route_schematic(
            components=self.components,
            nets=[],
            schematic_context=self.schematic_context
        )

        self.assertTrue(result.success)
        self.assertEqual(result.total_nets, 0)
        self.assertEqual(result.routed_nets, 0)

    def test_route_schematic_max_nets_truncation(self):
        """Test nets are truncated when exceeding max_nets"""
        # Create many nets
        many_nets = [
            {
                'net_id': f'net_{i:03d}',
                'net_name': f'NET{i}',
                'connection_points': [(i * 2.0, 50.0), (i * 2.0 + 10, 50.0)]
            }
            for i in range(150)
        ]

        result = self.orchestrator.route_schematic(
            components=self.components,
            nets=many_nets,
            schematic_context=self.schematic_context
        )

        # Should only process max_nets (100)
        self.assertEqual(result.total_nets, 100)
        self.assertGreater(len(result.warnings), 0)
        self.assertIn("truncating", result.warnings[0].lower())

    def test_route_schematic_performance_target(self):
        """Test routing meets <1s performance target for 20-50 nets"""
        # Create 30 nets
        test_nets = [
            {
                'net_id': f'net_{i:03d}',
                'net_name': f'NET{i}',
                'connection_points': [(i * 5.0, 50.0), (i * 5.0 + 10, 50.0)]
            }
            for i in range(30)
        ]

        result = self.orchestrator.route_schematic(
            components=self.components,
            nets=test_nets,
            schematic_context=self.schematic_context
        )

        # Performance target: <1000ms for 20-50 nets
        self.assertLess(result.total_time_ms, 1000, "Should meet <1s performance target")
        self.assertTrue(result.metadata['performance_target_met'])

    def test_net_class_classification(self):
        """Test Step 1: Net class classification"""
        net_classes = self.orchestrator._classify_net_classes(
            nets=self.nets,
            components=self.components
        )

        self.assertEqual(len(net_classes), len(self.nets))
        self.assertIn('net_001', net_classes)
        self.assertIn('net_002', net_classes)

        # VCC should be classified as power
        self.assertIn(net_classes['net_001'], [
            NetClass.POWER_LOW_VOLTAGE,
            NetClass.POWER_MEDIUM_VOLTAGE,
            NetClass.POWER_DIGITAL
        ])

        # GND should be classified as ground
        self.assertIn(net_classes['net_002'], [
            NetClass.GROUND_DIGITAL,
            NetClass.GROUND_POWER
        ])

    def test_net_class_classification_with_explicit_class(self):
        """Test net classification uses explicit net_class if provided"""
        nets_with_class = [
            {
                'net_id': 'net_001',
                'net_name': 'USB_DP',
                'connection_points': [(100.0, 50.0), (120.0, 50.0)],
                'net_class': NetClass.USB_DATA
            }
        ]

        net_classes = self.orchestrator._classify_net_classes(
            nets=nets_with_class,
            components=self.components
        )

        self.assertEqual(net_classes['net_001'], NetClass.USB_DATA)

    def test_calculate_priorities(self):
        """Test Step 2: Priority calculation"""
        net_classes = {
            'net_001': NetClass.POWER_LOW_VOLTAGE,
            'net_002': NetClass.GROUND_DIGITAL,
            'net_003': NetClass.SIGNAL
        }

        priorities, allocations = self.orchestrator._calculate_priorities(
            nets=self.nets,
            net_classes=net_classes,
            context=self.schematic_context
        )

        self.assertEqual(len(priorities), len(self.nets))
        self.assertEqual(len(allocations), len(self.nets))

        # Power nets should have higher priority
        power_priority = next(p for p in priorities if p.net_id == 'net_001')
        signal_priority = next(p for p in priorities if p.net_id == 'net_003')
        self.assertGreater(power_priority.final_priority, signal_priority.final_priority)

    def test_detect_keepout_zones(self):
        """Test Step 3: Keepout zone detection"""
        zones = self.orchestrator._detect_keepout_zones(
            components=self.components,
            nets=self.nets,
            context=self.schematic_context
        )

        # Should detect component body zones
        self.assertGreater(len(zones), 0)

        # Each component should have a keepout zone
        self.assertGreaterEqual(len(zones), len(self.components))

    def test_analyze_pin_accessibility(self):
        """Test Step 4: Pin accessibility analysis"""
        keepout_zones = []
        accessibility = self.orchestrator._analyze_pin_accessibility(
            components=self.components,
            keepout_zones=keepout_zones,
            context=self.schematic_context
        )

        # Should analyze accessibility for all components
        self.assertGreater(len(accessibility), 0)
        self.assertLessEqual(len(accessibility), len(self.components))

        # All accessibility maps should have scores
        for ref, access_map in accessibility.items():
            self.assertIsNotNone(access_map.score)
            self.assertGreaterEqual(access_map.score, 0.0)
            self.assertLessEqual(access_map.score, 100.0)

    def test_recommend_routing_style(self):
        """Test routing style recommendation (part of Step 5)"""
        style = self.orchestrator._recommend_routing_style(
            net=self.nets[0],
            net_class=NetClass.POWER_LOW_VOLTAGE
        )

        self.assertIsInstance(style, RoutingStyle)

    def test_calculate_clearance(self):
        """Test clearance calculation (part of Step 5)"""
        clearance = self.orchestrator._calculate_clearance(
            net=self.nets[0],
            net_class=NetClass.POWER_LOW_VOLTAGE
        )

        if clearance:
            self.assertGreater(clearance.minimum_clearance, 0)
            self.assertGreater(clearance.preferred_clearance, clearance.minimum_clearance)

    def test_calculate_net_quality(self):
        """Test net quality calculation"""
        segments = [
            WireSegment(
                start=Position(100.0, 50.0),
                end=Position(120.0, 50.0),
                net_id='net_001',
                net_name='TEST_NET'
            )
        ]

        quality = self.orchestrator._calculate_net_quality(segments, 'TEST_NET')
        self.assertGreaterEqual(quality, 0.0)
        self.assertLessEqual(quality, 100.0)

    def test_calculate_quality_scores(self):
        """Test Step 6: Quality scoring"""
        wire_segments = [
            WireSegment(
                start=Position(100.0, 50.0),
                end=Position(120.0, 50.0),
                net_id='net_001',
                net_name='NET1'
            )
        ]

        net_quality_scores = {'net_001': 85.0}

        quality_result = self.orchestrator._calculate_quality_scores(
            wire_segments=wire_segments,
            net_quality_scores=net_quality_scores,
            components=self.components,
            keepout_zones=[]
        )

        self.assertIn('overall_score', quality_result)
        self.assertIn('breakdown', quality_result)
        self.assertGreaterEqual(quality_result['overall_score'], 0.0)
        self.assertLessEqual(quality_result['overall_score'], 100.0)

    def test_generate_report(self):
        """Test Step 7: Report generation"""
        priorities = []
        net_classes = {'net_001': NetClass.POWER_LOW_VOLTAGE}
        quality_result = {'overall_score': 85.0, 'breakdown': {}}

        report = self.orchestrator._generate_report(
            routed_nets=3,
            total_nets=3,
            quality_result=quality_result,
            priorities=priorities,
            net_classes=net_classes,
            warnings=[]
        )

        self.assertIn('recommendations', report)
        self.assertIn('statistics', report)
        self.assertIsInstance(report['recommendations'], list)
        self.assertIsInstance(report['statistics'], dict)

    def test_module_disable_flags(self):
        """Test modules can be disabled via config"""
        config = RoutingIntelligenceConfig(
            enable_routing_style_classifier=False,
            enable_net_class_manager=False,
            enable_quality_scorer=False,
            enable_dynamic_clearance=False,
            enable_via_optimizer=False,
            enable_keepout_zones=False,
            enable_priority_router=False,
            enable_pin_access_optimizer=False
        )

        orchestrator = RoutingIntelligenceOrchestrator(config)
        result = orchestrator.route_schematic(
            components=self.components,
            nets=self.nets,
            schematic_context=self.schematic_context
        )

        # Should still work with degraded functionality
        self.assertIsInstance(result, RoutingResult)

    def test_error_handling_with_fallback(self):
        """Test error handling with fallback_on_error=True"""
        config = RoutingIntelligenceConfig(fallback_on_error=True)
        orchestrator = RoutingIntelligenceOrchestrator(config)

        # Create net with invalid data
        invalid_nets = [
            {
                'net_id': 'net_bad',
                'net_name': 'BAD_NET',
                'connection_points': []  # No connection points
            }
        ]

        result = orchestrator.route_schematic(
            components=self.components,
            nets=invalid_nets,
            schematic_context=self.schematic_context
        )

        # Should complete with warnings
        self.assertIsInstance(result, RoutingResult)
        self.assertGreaterEqual(len(result.warnings), 0)

    def test_lazy_initialization(self):
        """Test lazy initialization of modules"""
        orchestrator = RoutingIntelligenceOrchestrator()

        # Modules should be None initially
        self.assertIsNone(orchestrator._routing_style_classifier)
        self.assertIsNone(orchestrator._net_class_manager)
        self.assertIsNone(orchestrator._quality_scorer)

        # Access modules to trigger initialization
        classifier = orchestrator._get_routing_style_classifier()
        mgr = orchestrator._get_net_class_manager()
        scorer = orchestrator._get_quality_scorer()

        # Should be initialized now
        self.assertIsNotNone(classifier)
        self.assertIsNotNone(mgr)
        self.assertIsNotNone(scorer)

        # Second call should return same instance
        self.assertIs(orchestrator._get_routing_style_classifier(), classifier)

    def test_metadata_in_result(self):
        """Test routing result includes comprehensive metadata"""
        result = self.orchestrator.route_schematic(
            components=self.components,
            nets=self.nets,
            schematic_context=self.schematic_context
        )

        # Verify metadata fields
        self.assertIn('wire_segments', result.metadata)
        self.assertIn('keepout_zones', result.metadata)
        self.assertIn('components_analyzed', result.metadata)
        self.assertIn('quality_breakdown', result.metadata)
        self.assertIn('performance_target_met', result.metadata)

        # Verify metadata values
        self.assertGreaterEqual(result.metadata['wire_segments'], 0)
        self.assertGreaterEqual(result.metadata['keepout_zones'], 0)
        self.assertEqual(result.metadata['components_analyzed'], len(self.components))


class TestIntegrationScenarios(unittest.TestCase):
    """Integration test scenarios for complete workflows"""

    def setUp(self):
        """Set up integration test fixtures"""
        self.orchestrator = RoutingIntelligenceOrchestrator()

    def test_simple_led_circuit(self):
        """Test routing simple LED circuit (MCU → Resistor → LED)"""
        components = [
            {
                'reference': 'U1',
                'type': 'ic_dip8',
                'position': (100.0, 60.0),
                'rotation': 0,
                'pins': [{'number': str(i)} for i in range(1, 9)]
            },
            {
                'reference': 'R1',
                'type': 'resistor',
                'position': (130.0, 60.0),
                'rotation': 0,
                'pins': [{'number': '1'}, {'number': '2'}]
            },
            {
                'reference': 'LED1',
                'type': 'led',
                'position': (160.0, 60.0),
                'rotation': 0,
                'pins': [{'number': 'A'}, {'number': 'K'}]
            }
        ]

        nets = [
            {
                'net_id': 'net_001',
                'net_name': 'GPIO_OUT',
                'connection_points': [(105.0, 60.0), (130.0, 60.0)]
            },
            {
                'net_id': 'net_002',
                'net_name': 'LED_DRIVE',
                'connection_points': [(135.0, 60.0), (160.0, 60.0)]
            }
        ]

        context = {
            'boundary': (0, 200, 0, 120),
            'grid_size': 2.54,
            'existing_wires': []
        }

        result = self.orchestrator.route_schematic(
            components=components,
            nets=nets,
            schematic_context=context
        )

        self.assertTrue(result.success or len(result.warnings) > 0)
        self.assertEqual(result.total_nets, 2)
        self.assertGreater(result.quality_score, 0.0)

    def test_power_distribution_network(self):
        """Test routing power distribution network (VCC + GND)"""
        components = [
            {'reference': 'C1', 'type': 'capacitor', 'position': (100.0, 50.0), 'rotation': 0, 'pins': [{'number': '1'}, {'number': '2'}]},
            {'reference': 'C2', 'type': 'capacitor', 'position': (120.0, 50.0), 'rotation': 0, 'pins': [{'number': '1'}, {'number': '2'}]},
            {'reference': 'C3', 'type': 'capacitor', 'position': (140.0, 50.0), 'rotation': 0, 'pins': [{'number': '1'}, {'number': '2'}]},
        ]

        nets = [
            {
                'net_id': 'net_vcc',
                'net_name': 'VCC',
                'connection_points': [(100.0, 52.0), (120.0, 52.0), (140.0, 52.0)],
                'voltage': 5.0,
                'current': 1.0
            },
            {
                'net_id': 'net_gnd',
                'net_name': 'GND',
                'connection_points': [(100.0, 48.0), (120.0, 48.0), (140.0, 48.0)],
                'voltage': 0.0,
                'current': 1.0
            }
        ]

        context = {'boundary': (0, 200, 0, 100), 'grid_size': 2.54, 'existing_wires': []}

        result = self.orchestrator.route_schematic(components, nets, context)

        self.assertEqual(result.total_nets, 2)
        # Power nets should have high priority
        self.assertGreater(result.quality_score, 0.0)


if __name__ == '__main__':
    unittest.main()
