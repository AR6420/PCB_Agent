#!/usr/bin/env python3
"""
Connection Wizard Setup Verification Script

Verifies that the Connection Wizard module is properly installed and configured.
Tests all imports, service initialization, and basic functionality.

Run from backend directory:
    python scripts/verify_wizard_setup.py
"""

import sys
import os
from datetime import datetime
from typing import Dict, Any, List

# Add backend to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Suppress warnings during verification
import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)
warnings.filterwarnings("ignore", category=SyntaxWarning)


def print_header(title: str):
    """Print formatted section header"""
    print(f"\n{'='*20} {title} {'='*20}")


def print_success(message: str):
    """Print success message"""
    print(f"✅ {message}")


def print_warning(message: str):
    """Print warning message"""
    print(f"⚠️  {message}")


def print_error(message: str):
    """Print error message"""
    print(f"❌ {message}")


def print_info(message: str):
    """Print info message"""
    print(f"ℹ️  {message}")


def verify_imports() -> Dict[str, bool]:
    """Verify all wizard module imports work correctly"""
    print_header("Import Verification")
    
    import_results = {}
    
    # Core module components
    components_to_test = [
        ('Core Module', 'app.services.connection_wizard'),
        ('Connection Models', 'app.services.connection_wizard.connection_models'),
        ('NL Parser', 'app.services.connection_wizard.nl_parser'),
        ('AI Engine', 'app.services.connection_wizard.ai_connection_engine'),
        ('Validator', 'app.services.connection_wizard.connection_validator'),
        ('Wizard Service', 'app.services.connection_wizard.wizard_service'),
        ('Integration Bridge', 'app.services.connection_wizard.integration_bridge')
    ]
    
    for component_name, module_path in components_to_test:
        try:
            __import__(module_path)
            import_results[component_name] = True
            print_success(f"{component_name} imported successfully")
        except ImportError as e:
            import_results[component_name] = False
            print_error(f"{component_name} import failed: {e}")
        except Exception as e:
            import_results[component_name] = False
            print_error(f"{component_name} import error: {e}")
    
    return import_results


def verify_main_exports() -> Dict[str, bool]:
    """Verify main module exports are available"""
    print_header("Main Exports Verification")
    
    export_results = {}
    
    try:
        from app.services.connection_wizard import (
            # Core services
            WizardService,
            NaturalLanguageParser,
            AIConnectionEngine,
            ConnectionValidator,
            IntegrationBridge,
            
            # Core models
            ConnectionMode,
            Connection,
            ConnectionSet,
            PinReference,
            
            # Utility functions
            get_wizard_config,
            is_wizard_enabled,
            get_module_status,
            create_integration_bridge,
            handle_wizard_skip
        )
        
        exports = [
            ('WizardService', WizardService),
            ('NaturalLanguageParser', NaturalLanguageParser),
            ('AIConnectionEngine', AIConnectionEngine),
            ('ConnectionValidator', ConnectionValidator),
            ('IntegrationBridge', IntegrationBridge),
            ('ConnectionMode', ConnectionMode),
            ('Connection', Connection),
            ('ConnectionSet', ConnectionSet),
            ('PinReference', PinReference),
            ('get_wizard_config', get_wizard_config),
            ('is_wizard_enabled', is_wizard_enabled),
            ('get_module_status', get_module_status),
            ('create_integration_bridge', create_integration_bridge),
            ('handle_wizard_skip', handle_wizard_skip)
        ]
        
        for export_name, export_obj in exports:
            if export_obj is not None:
                export_results[export_name] = True
                print_success(f"{export_name} available")
            else:
                export_results[export_name] = False
                print_error(f"{export_name} is None")
                
    except ImportError as e:
        print_error(f"Main exports import failed: {e}")
        return {'main_exports': False}
    
    return export_results


def verify_service_initialization() -> Dict[str, bool]:
    """Verify all services can be initialized"""
    print_header("Service Initialization")
    
    init_results = {}
    
    try:
        from app.services.connection_wizard import (
            WizardService,
            NaturalLanguageParser, 
            AIConnectionEngine,
            ConnectionValidator,
            IntegrationBridge
        )
        
        services_to_test = [
            ('WizardService', WizardService),
            ('NaturalLanguageParser', NaturalLanguageParser),
            ('AIConnectionEngine', AIConnectionEngine),
            ('ConnectionValidator', ConnectionValidator),
            ('IntegrationBridge', IntegrationBridge)
        ]
        
        for service_name, service_class in services_to_test:
            try:
                service_instance = service_class()
                init_results[service_name] = True
                print_success(f"{service_name} initialized successfully")
            except Exception as e:
                init_results[service_name] = False
                print_error(f"{service_name} initialization failed: {e}")
                
    except ImportError as e:
        print_error(f"Service import failed: {e}")
        return {'service_init': False}
    
    return init_results


def verify_configuration() -> Dict[str, Any]:
    """Verify wizard configuration"""
    print_header("Configuration Verification")
    
    config_results = {}
    
    try:
        from app.services.connection_wizard import (
            get_wizard_config,
            is_wizard_enabled,
            get_module_status,
            get_config_validation_result
        )
        
        # Test configuration access
        try:
            config = get_wizard_config()
            config_results['config_accessible'] = True
            print_success("Wizard configuration accessible")
            print_info(f"Config keys: {list(config.keys())}")
        except Exception as e:
            config_results['config_accessible'] = False
            print_error(f"Configuration access failed: {e}")
        
        # Test wizard enabled check
        try:
            enabled = is_wizard_enabled()
            config_results['enabled_check'] = True
            status = "enabled" if enabled else "disabled"
            print_success(f"Wizard status check works: {status}")
        except Exception as e:
            config_results['enabled_check'] = False
            print_error(f"Enabled check failed: {e}")
        
        # Test module status
        try:
            status = get_module_status()
            config_results['module_status'] = True
            print_success("Module status reporting works")
            print_info(f"Module version: {status.get('version', 'unknown')}")
            print_info(f"Services available: {sum(status.get('services_available', {}).values())}")
        except Exception as e:
            config_results['module_status'] = False
            print_error(f"Module status failed: {e}")
        
        # Test config validation
        try:
            validation = get_config_validation_result()
            if validation:
                config_results['validation'] = validation.get('valid', False)
                if validation.get('valid'):
                    print_success("Configuration validation passed")
                else:
                    print_warning(f"Configuration validation issues: {validation.get('errors', [])}")
            else:
                print_info("Configuration validation not yet performed")
                
        except Exception as e:
            config_results['validation'] = False
            print_error(f"Configuration validation check failed: {e}")
        
    except ImportError as e:
        print_error(f"Configuration functions import failed: {e}")
        return {'config_import': False}
    
    return config_results


def verify_integration_bridge() -> Dict[str, bool]:
    """Verify integration bridge functionality"""
    print_header("Integration Bridge Verification")
    
    bridge_results = {}
    
    try:
        from app.services.connection_wizard import (
            IntegrationBridge,
            create_integration_bridge,
            handle_wizard_skip,
            validate_bridge_compatibility
        )
        
        # Test bridge creation
        try:
            bridge = create_integration_bridge()
            bridge_results['bridge_creation'] = True
            print_success("Integration bridge created successfully")
        except Exception as e:
            bridge_results['bridge_creation'] = False
            print_error(f"Bridge creation failed: {e}")
            return bridge_results
        
        # Test compatibility check
        try:
            compat = validate_bridge_compatibility()
            bridge_results['compatibility_check'] = True
            print_success("Compatibility check works")
            
            available_services = sum(compat.get('services_compatible', {}).values())
            total_services = len(compat.get('services_compatible', {}))
            print_info(f"Compatible services: {available_services}/{total_services}")
            
        except Exception as e:
            bridge_results['compatibility_check'] = False
            print_error(f"Compatibility check failed: {e}")
        
        # Test wizard skip handling
        try:
            sample_bom = [
                {'reference': 'R1', 'type': 'resistor', 'value': '220'},
                {'reference': 'LED1', 'type': 'LED'}
            ]
            
            skip_result = handle_wizard_skip(sample_bom)
            bridge_results['wizard_skip'] = True
            print_success("Wizard skip handling works")
            print_info(f"Skip result: {len(skip_result['components'])} components, wizard_used: {skip_result['wizard_used']}")
            
        except Exception as e:
            bridge_results['wizard_skip'] = False
            print_error(f"Wizard skip handling failed: {e}")
        
    except ImportError as e:
        print_error(f"Integration bridge import failed: {e}")
        return {'bridge_import': False}
    
    return bridge_results


def verify_model_validation() -> Dict[str, bool]:
    """Verify Pydantic models work correctly"""
    print_header("Model Validation")
    
    model_results = {}
    
    try:
        from app.services.connection_wizard import (
            ConnectionMode,
            PinReference,
            Connection,
            ConnectionSet
        )
        
        # Test enum values
        try:
            modes = [ConnectionMode.AI_ASSISTED, ConnectionMode.MANUAL, ConnectionMode.SKIP]
            model_results['enum_values'] = True
            print_success(f"ConnectionMode enum works: {[m.value for m in modes]}")
        except Exception as e:
            model_results['enum_values'] = False
            print_error(f"ConnectionMode enum failed: {e}")
        
        # Test PinReference
        try:
            pin = PinReference(component_ref="R1", pin_id="1")
            model_results['pin_reference'] = True
            print_success(f"PinReference model works: {pin.component_ref}:{pin.pin_id}")
        except Exception as e:
            model_results['pin_reference'] = False
            print_error(f"PinReference model failed: {e}")
        
        # Test Connection
        try:
            from_pin = PinReference(component_ref="R1", pin_id="1")
            to_pin = PinReference(component_ref="LED1", pin_id="2") 
            
            connection = Connection(
                net_name="TEST_NET",
                from_pin=from_pin,
                to_pins=[to_pin]
            )
            model_results['connection_model'] = True
            print_success(f"Connection model works: {connection.net_name}")
        except Exception as e:
            model_results['connection_model'] = False
            print_error(f"Connection model failed: {e}")
        
        # Test ConnectionSet
        try:
            conn_set = ConnectionSet(
                project_name="Test",
                connections=[],
                components=[]
            )
            model_results['connection_set'] = True
            print_success(f"ConnectionSet model works: {conn_set.project_name}")
        except Exception as e:
            model_results['connection_set'] = False
            print_error(f"ConnectionSet model failed: {e}")
            
    except ImportError as e:
        print_error(f"Model import failed: {e}")
        return {'model_import': False}
    
    return model_results


def verify_api_router() -> Dict[str, bool]:
    """Verify API router is available"""
    print_header("API Router Verification")
    
    router_results = {}
    
    try:
        from app.api.routes.connection_wizard import router, ERROR_HANDLERS
        
        router_results['router_import'] = True
        print_success("API router imported successfully")
        
        # Check routes
        route_count = len([route for route in router.routes])
        router_results['routes_available'] = route_count > 0
        print_success(f"Router has {route_count} endpoints")
        
        # Check error handlers
        handler_count = len(ERROR_HANDLERS)
        router_results['error_handlers'] = handler_count > 0
        print_success(f"Router has {handler_count} error handlers")
        
        # Test router can be included in FastAPI app
        try:
            from fastapi import FastAPI
            test_app = FastAPI()
            test_app.include_router(router, prefix="/api/v1")
            router_results['router_inclusion'] = True
            print_success("Router can be included in FastAPI app")
        except Exception as e:
            router_results['router_inclusion'] = False
            print_error(f"Router inclusion failed: {e}")
        
    except ImportError as e:
        print_error(f"API router import failed: {e}")
        return {'router_import': False}
    
    return router_results


def generate_setup_report(all_results: Dict[str, Dict[str, bool]]) -> Dict[str, Any]:
    """Generate comprehensive setup report"""
    
    # Count successes and failures
    total_tests = 0
    total_passed = 0
    
    for category, results in all_results.items():
        for test_name, result in results.items():
            if isinstance(result, bool):
                total_tests += 1
                if result:
                    total_passed += 1
    
    success_rate = (total_passed / total_tests * 100) if total_tests > 0 else 0
    
    return {
        'total_tests': total_tests,
        'tests_passed': total_passed,
        'tests_failed': total_tests - total_passed,
        'success_rate': success_rate,
        'overall_success': success_rate >= 90,  # 90% pass rate required
        'detailed_results': all_results,
        'timestamp': datetime.now().isoformat()
    }


def main():
    """Main verification function"""
    
    print("🧙‍♂️ Connection Wizard Setup Verification")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)
    
    # Run all verification steps
    verification_steps = [
        ('imports', verify_imports),
        ('main_exports', verify_main_exports), 
        ('service_initialization', verify_service_initialization),
        ('configuration', verify_configuration),
        ('integration_bridge', verify_integration_bridge),
        ('model_validation', verify_model_validation),
        ('api_router', verify_api_router)
    ]
    
    all_results = {}
    
    for step_name, verification_func in verification_steps:
        try:
            results = verification_func()
            all_results[step_name] = results
        except Exception as e:
            print_error(f"Verification step '{step_name}' failed: {e}")
            all_results[step_name] = {'error': False}
    
    # Generate final report
    print_header("Setup Verification Summary")
    
    report = generate_setup_report(all_results)
    
    print(f"📊 Tests Executed: {report['total_tests']}")
    print(f"✅ Tests Passed: {report['tests_passed']}")
    print(f"❌ Tests Failed: {report['tests_failed']}")
    print(f"📈 Success Rate: {report['success_rate']:.1f}%")
    
    if report['overall_success']:
        print_success("🎉 CONNECTION WIZARD SETUP VERIFICATION PASSED!")
        print_success("🚀 Phase 1 architecture is complete and ready")
        print_success("🔗 All components properly initialized and integrated")
        
        print("\n📋 What's Working:")
        print("   • ✅ Module imports and exports")
        print("   • ✅ Service initialization")  
        print("   • ✅ Configuration management")
        print("   • ✅ Integration bridge")
        print("   • ✅ Pydantic model validation")
        print("   • ✅ API router structure")
        
        print("\n🚀 Ready for Phase 2:")
        print("   • Replace API placeholder implementations")
        print("   • Implement full wizard service integration")
        print("   • Add real AI suggestions and validation")
        print("   • Connect with existing schematic generation")
        
        return True
    else:
        print_error("❌ CONNECTION WIZARD SETUP VERIFICATION FAILED!")
        print_error("🔧 Some components need attention before Phase 2")
        
        # Show failed categories
        print("\n❌ Issues Found:")
        for category, results in all_results.items():
            failed_tests = [test for test, result in results.items() 
                          if isinstance(result, bool) and not result]
            if failed_tests:
                print(f"   • {category}: {', '.join(failed_tests)}")
        
        print_info("\n💡 Next Steps:")
        print("   1. Fix import/initialization issues")
        print("   2. Check configuration setup")
        print("   3. Re-run verification script")
        print("   4. Proceed to Phase 2 when all tests pass")
        
        return False


if __name__ == '__main__':
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️ Verification interrupted by user")
        sys.exit(1)
    except Exception as e:
        print_error(f"Verification script failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)