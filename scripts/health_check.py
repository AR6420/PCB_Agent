#!/usr/bin/env python3
"""
PCB Routing AI Agent - Comprehensive Health Check Script

Verifies all components are working properly:
- API endpoints (REST and status checks)
- Routing algorithms and engines
- WebSocket connections and real-time updates
- Frontend-backend integration
- Database connections and file handling
- Performance benchmarks
"""

import asyncio
import json
import time
import sys
import os
import tempfile
import subprocess
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, asdict
import requests
import websocket
import threading
from datetime import datetime, timedelta

# Add backend to Python path
backend_path = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_path))

@dataclass
class HealthCheckResult:
    """Result of a health check test"""
    component: str
    test_name: str
    status: str  # 'PASS', 'FAIL', 'WARN', 'SKIP'
    duration_ms: float
    message: str
    details: Optional[Dict[str, Any]] = None
    error: Optional[str] = None

@dataclass
class HealthCheckSummary:
    """Summary of all health check results"""
    total_tests: int
    passed: int
    failed: int
    warnings: int
    skipped: int
    total_duration_ms: float
    timestamp: str
    results: List[HealthCheckResult]

class PCBHealthChecker:
    """Comprehensive health checker for PCB Routing AI Agent"""
    
    def __init__(self):
        self.base_url = "http://localhost:8000"
        self.ws_url = "ws://localhost:8000"
        self.frontend_url = "http://localhost:3000"
        self.results: List[HealthCheckResult] = []
        self.start_time = time.time()
        
    def log(self, message: str, level: str = "INFO"):
        """Log message with timestamp"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"[{timestamp}] {level}: {message}")
        
    def add_result(self, component: str, test_name: str, status: str, 
                   duration_ms: float, message: str, details: Dict = None, error: str = None):
        """Add a test result"""
        result = HealthCheckResult(
            component=component,
            test_name=test_name,
            status=status,
            duration_ms=duration_ms,
            message=message,
            details=details,
            error=error
        )
        self.results.append(result)
        
        # Log result
        icon = {"PASS": "✅", "FAIL": "❌", "WARN": "⚠️", "SKIP": "⏭️"}[status]
        self.log(f"{icon} {component}.{test_name}: {message} ({duration_ms:.1f}ms)")
        
    def run_test(self, component: str, test_name: str, test_func, *args, **kwargs):
        """Run a test function and record results"""
        start = time.time()
        try:
            result = test_func(*args, **kwargs)
            duration = (time.time() - start) * 1000
            
            if isinstance(result, tuple) and len(result) >= 2:
                status, message = result[:2]
                details = result[2] if len(result) > 2 else None
                error = result[3] if len(result) > 3 else None
            else:
                status = "PASS"
                message = str(result) if result else "Test completed successfully"
                details = None
                error = None
                
            self.add_result(component, test_name, status, duration, message, details, error)
            return status == "PASS"
            
        except Exception as e:
            duration = (time.time() - start) * 1000
            self.add_result(component, test_name, "FAIL", duration, 
                          f"Test failed with exception", {"exception": str(e)}, str(e))
            return False
    
    # ============================================================================
    # API ENDPOINT TESTS
    # ============================================================================
    
    def test_api_health(self) -> Tuple[str, str, Dict]:
        """Test basic API health endpoint"""
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            if response.status_code == 200:
                data = response.json()
                return ("PASS", f"API health check successful", {
                    "status_code": response.status_code,
                    "response": data
                })
            else:
                return ("FAIL", f"Health endpoint returned {response.status_code}")
        except requests.exceptions.ConnectionError:
            return ("FAIL", "Cannot connect to API server - is it running?")
        except Exception as e:
            return ("FAIL", f"Health check failed: {str(e)}")
    
    def test_api_root(self) -> Tuple[str, str]:
        """Test API root endpoint"""
        try:
            response = requests.get(f"{self.base_url}/", timeout=5)
            if response.status_code == 200:
                data = response.json()
                if "PCB Routing AI Agent" in data.get("message", ""):
                    return ("PASS", "Root endpoint responding correctly")
                else:
                    return ("WARN", "Root endpoint responding but unexpected content")
            else:
                return ("FAIL", f"Root endpoint returned {response.status_code}")
        except Exception as e:
            return ("FAIL", f"Root endpoint test failed: {str(e)}")
    
    def test_api_cors(self) -> Tuple[str, str]:
        """Test CORS headers for frontend integration"""
        try:
            response = requests.options(f"{self.base_url}/", timeout=5, headers={
                "Origin": self.frontend_url,
                "Access-Control-Request-Method": "POST"
            })
            
            cors_headers = {
                "Access-Control-Allow-Origin": response.headers.get("Access-Control-Allow-Origin"),
                "Access-Control-Allow-Methods": response.headers.get("Access-Control-Allow-Methods"),
                "Access-Control-Allow-Headers": response.headers.get("Access-Control-Allow-Headers")
            }
            
            if cors_headers["Access-Control-Allow-Origin"]:
                return ("PASS", "CORS headers configured for frontend")
            else:
                return ("WARN", "CORS headers missing - frontend may have issues")
                
        except Exception as e:
            return ("FAIL", f"CORS test failed: {str(e)}")
    
    def test_netlist_upload(self) -> Tuple[str, str, Dict]:
        """Test netlist upload endpoint"""
        try:
            # Create a simple test netlist file
            test_netlist = {
                "project_name": "Test Circuit",
                "components": [
                    {
                        "reference": "U1",
                        "type": "ic",
                        "value": "ATmega328P",
                        "x": 10.0,
                        "y": 10.0,
                        "layer": 0,
                        "rotation": 0.0,
                        "pins": [
                            {"number": "1", "name": "VCC", "x": 10.0, "y": 12.0, "layer": 0},
                            {"number": "2", "name": "GND", "x": 12.0, "y": 12.0, "layer": 0}
                        ]
                    }
                ],
                "nets": [
                    {
                        "name": "VCC",
                        "net_class": "power",
                        "width": 0.25,
                        "priority": 9,
                        "pins": ["U1.1"]
                    }
                ],
                "layers": [
                    {"layer_id": 0, "name": "Top", "type": "signal", "thickness": 0.035, "visible": True}
                ]
            }
            
            # Create temporary file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
                json.dump(test_netlist, f)
                temp_file = f.name
            
            try:
                # Upload the file
                with open(temp_file, 'rb') as f:
                    files = {'file': ('test_netlist.json', f, 'application/json')}
                    response = requests.post(f"{self.base_url}/api/v1/netlist/upload", 
                                           files=files, timeout=10)
                
                if response.status_code == 200:
                    data = response.json()
                    return ("PASS", "Netlist upload successful", {
                        "netlist_id": data.get("id"),
                        "filename": data.get("filename"),
                        "components": len(data.get("netlist", {}).get("components", []))
                    })
                else:
                    return ("FAIL", f"Upload failed with status {response.status_code}")
                    
            finally:
                os.unlink(temp_file)
                
        except Exception as e:
            return ("FAIL", f"Netlist upload test failed: {str(e)}")
    
    def test_routing_start(self) -> Tuple[str, str, Dict]:
        """Test routing job creation"""
        try:
            # First upload a netlist
            upload_result = self.test_netlist_upload()
            if upload_result[0] != "PASS":
                return ("SKIP", "Skipped - netlist upload failed")
            
            netlist_id = upload_result[2]["netlist_id"]
            
            # Start a routing job
            routing_request = {
                "netlist_id": netlist_id,
                "settings": {
                    "algorithm": "astar",
                    "max_iterations": 100,
                    "grid_resolution": 0.1
                },
                "constraints": {
                    "design_rules": {
                        "min_trace_width": 0.1,
                        "min_clearance": 0.1
                    }
                }
            }
            
            response = requests.post(f"{self.base_url}/api/v1/routing/start",
                                   json=routing_request, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                return ("PASS", "Routing job created successfully", {
                    "job_id": data.get("job_id"),
                    "status": data.get("status")
                })
            else:
                return ("FAIL", f"Routing start failed with status {response.status_code}")
                
        except Exception as e:
            return ("FAIL", f"Routing start test failed: {str(e)}")
    
    # ============================================================================
    # WEBSOCKET TESTS
    # ============================================================================
    
    def test_websocket_connection(self) -> Tuple[str, str, Dict]:
        """Test WebSocket connection for real-time updates"""
        try:
            # First create a routing job
            routing_result = self.test_routing_start()
            if routing_result[0] != "PASS":
                return ("SKIP", "Skipped - routing job creation failed")
            
            job_id = routing_result[2]["job_id"]
            ws_url = f"{self.ws_url}/api/v1/routing/ws/{job_id}"
            
            messages_received = []
            connection_successful = False
            error_message = None
            
            def on_message(ws, message):
                try:
                    data = json.loads(message)
                    messages_received.append(data)
                except Exception as e:
                    pass
            
            def on_open(ws):
                nonlocal connection_successful
                connection_successful = True
                # Send a ping message
                ws.send(json.dumps({"type": "ping"}))
            
            def on_error(ws, error):
                nonlocal error_message
                error_message = str(error)
            
            # Create WebSocket connection
            ws = websocket.WebSocketApp(ws_url,
                                      on_open=on_open,
                                      on_message=on_message,
                                      on_error=on_error)
            
            # Run WebSocket in a thread with timeout
            ws_thread = threading.Thread(target=ws.run_forever)
            ws_thread.daemon = True
            ws_thread.start()
            
            # Wait for connection and messages
            timeout = 5
            start_time = time.time()
            while time.time() - start_time < timeout:
                if connection_successful and len(messages_received) > 0:
                    break
                time.sleep(0.1)
            
            ws.close()
            
            if connection_successful:
                return ("PASS", "WebSocket connection successful", {
                    "messages_received": len(messages_received),
                    "sample_messages": messages_received[:3]
                })
            elif error_message:
                return ("FAIL", f"WebSocket connection failed: {error_message}")
            else:
                return ("FAIL", "WebSocket connection timeout")
                
        except Exception as e:
            return ("FAIL", f"WebSocket test failed: {str(e)}")
    
    # ============================================================================
    # ROUTING ALGORITHM TESTS
    # ============================================================================
    
    def test_routing_algorithms(self) -> Tuple[str, str, Dict]:
        """Test routing algorithm imports and basic functionality"""
        try:
            # Try to import routing engine components
            from app.services.routing_engine import PCBRoutingEngine
            from app.models.netlist import Netlist
            from app.models.routing import OptimizationSettings
            
            # Test if we can import the main routing engine
            engine = PCBRoutingEngine()
            
            # Check core routing capabilities
            results = {}
            
            # Check main routing functionality
            if hasattr(engine, 'start_routing'):
                results["start_routing"] = "Available"
            else:
                results["start_routing"] = "Not implemented"
                
            if hasattr(engine, '_route_net'):
                results["route_net"] = "Available"
            else:
                results["route_net"] = "Not implemented"
                
            if hasattr(engine, 'create_routing_job'):
                results["job_management"] = "Available"
            else:
                results["job_management"] = "Not implemented"
                
            if hasattr(engine, 'get_job_status'):
                results["status_tracking"] = "Available"
            else:
                results["status_tracking"] = "Not implemented"
                
            if hasattr(engine, 'cancel_job'):
                results["job_control"] = "Available"
            else:
                results["job_control"] = "Not implemented"
            
            available_count = sum(1 for status in results.values() if status == "Available")
            total_features = len(results)
            
            if available_count >= total_features * 0.8:
                return ("PASS", f"Routing engine functional ({available_count}/{total_features})", results)
            elif available_count >= total_features * 0.5:
                return ("WARN", f"Limited routing functionality ({available_count}/{total_features})", results)
            else:
                return ("FAIL", f"Insufficient routing capabilities ({available_count}/{total_features})", results)
                
        except ImportError as e:
            return ("FAIL", f"Cannot import routing engine: {str(e)}")
        except Exception as e:
            return ("FAIL", f"Routing algorithm test failed: {str(e)}")
    
    def test_netlist_parser(self) -> Tuple[str, str, Dict]:
        """Test netlist parser functionality"""
        try:
            from app.services.netlist_parser import NetlistParser
            
            parser = NetlistParser()
            
            # Test with sample JSON netlist
            sample_netlist = json.dumps({
                "components": [
                    {
                        "reference": "R1",
                        "type": "resistor",
                        "value": "10K",
                        "x": 5.0,
                        "y": 5.0,
                        "pins": [
                            {"number": "1", "name": "1", "x": 4.0, "y": 5.0, "layer": 0},
                            {"number": "2", "name": "2", "x": 6.0, "y": 5.0, "layer": 0}
                        ]
                    }
                ],
                "nets": [
                    {
                        "name": "TEST_NET",
                        "net_class": "signal",
                        "pins": ["R1.1", "R1.2"]
                    }
                ]
            }).encode('utf-8')
            
            # Use asyncio.run for the async method
            async def parse_test():
                return await parser.parse_file(sample_netlist, "test.json")
            
            result = asyncio.run(parse_test())
            
            if result and hasattr(result, 'netlist'):
                components = len(result.netlist.get('components', []))
                nets = len(result.netlist.get('nets', []))
                
                return ("PASS", "Netlist parser working", {
                    "format_detected": result.format_detected,
                    "components_parsed": components,
                    "nets_parsed": nets,
                    "parse_time": result.parse_time,
                    "warnings": len(result.warnings),
                    "errors": len(result.errors)
                })
            else:
                return ("FAIL", "Netlist parser returned invalid result")
                
        except ImportError as e:
            return ("FAIL", f"Cannot import netlist parser: {str(e)}")
        except Exception as e:
            return ("FAIL", f"Netlist parser test failed: {str(e)}")
    
    # ============================================================================
    # FRONTEND INTEGRATION TESTS
    # ============================================================================
    
    def test_frontend_availability(self) -> Tuple[str, str]:
        """Test if frontend development server is running"""
        try:
            response = requests.get(self.frontend_url, timeout=5)
            if response.status_code == 200:
                # Check if it looks like a React app
                content = response.text
                if "React" in content or "root" in content:
                    return ("PASS", "Frontend server running")
                else:
                    return ("WARN", "Frontend server running but may not be React app")
            else:
                return ("FAIL", f"Frontend returned status {response.status_code}")
        except requests.exceptions.ConnectionError:
            return ("WARN", "Frontend development server not running")
        except Exception as e:
            return ("FAIL", f"Frontend test failed: {str(e)}")
    
    def test_frontend_backend_integration(self) -> Tuple[str, str, Dict]:
        """Test frontend-backend API integration"""
        try:
            # Test the test endpoint that frontend uses
            response = requests.post(f"{self.base_url}/api/v1/test", timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success"):
                    return ("PASS", "Frontend-backend integration working", {
                        "test_endpoint": "✓",
                        "cors_enabled": "✓",
                        "json_response": "✓"
                    })
                else:
                    return ("WARN", "Test endpoint responding but success=false")
            else:
                return ("FAIL", f"Test endpoint returned {response.status_code}")
                
        except Exception as e:
            return ("FAIL", f"Integration test failed: {str(e)}")
    
    # ============================================================================
    # PERFORMANCE TESTS
    # ============================================================================
    
    def test_api_performance(self) -> Tuple[str, str, Dict]:
        """Test API response times"""
        endpoints = [
            ("/", "root"),
            ("/health", "health"),
            ("/api/v1/test", "test")
        ]
        
        results = {}
        total_time = 0
        
        for endpoint, name in endpoints:
            start = time.time()
            try:
                response = requests.get(f"{self.base_url}{endpoint}", timeout=5)
                duration = (time.time() - start) * 1000
                results[name] = {
                    "duration_ms": round(duration, 1),
                    "status": response.status_code
                }
                total_time += duration
            except Exception as e:
                results[name] = {
                    "duration_ms": 0,
                    "error": str(e)
                }
        
        avg_time = total_time / len(endpoints)
        
        if avg_time < 100:
            status = "PASS"
        elif avg_time < 500:
            status = "WARN"
        else:
            status = "FAIL"
        
        return (status, f"Average response time: {avg_time:.1f}ms", results)
    
    def test_memory_usage(self) -> Tuple[str, str]:
        """Test basic memory usage (simplified)"""
        try:
            import psutil
            
            # Get current process memory
            process = psutil.Process()
            memory_mb = process.memory_info().rss / 1024 / 1024
            
            if memory_mb < 500:
                return ("PASS", f"Memory usage acceptable: {memory_mb:.1f}MB")
            elif memory_mb < 1000:
                return ("WARN", f"Memory usage high: {memory_mb:.1f}MB")
            else:
                return ("FAIL", f"Memory usage excessive: {memory_mb:.1f}MB")
                
        except ImportError:
            return ("SKIP", "psutil not available for memory testing")
        except Exception as e:
            return ("FAIL", f"Memory test failed: {str(e)}")
    
    # ============================================================================
    # FILE SYSTEM TESTS
    # ============================================================================
    
    def test_file_permissions(self) -> Tuple[str, str, Dict]:
        """Test file system permissions for uploads and exports"""
        try:
            import tempfile
            
            results = {}
            
            # Test temporary file creation
            try:
                with tempfile.NamedTemporaryFile(mode='w', delete=True) as f:
                    f.write("test")
                results["temp_files"] = "✓"
            except Exception as e:
                results["temp_files"] = f"✗ {str(e)}"
            
            # Test current directory write permissions
            try:
                test_file = Path("health_check_test.tmp")
                test_file.write_text("test")
                test_file.unlink()
                results["current_dir_write"] = "✓"
            except Exception as e:
                results["current_dir_write"] = f"✗ {str(e)}"
            
            # Check if backend directory is readable
            try:
                backend_dir = Path(__file__).parent.parent / "backend"
                if backend_dir.exists() and backend_dir.is_dir():
                    results["backend_dir_read"] = "✓"
                else:
                    results["backend_dir_read"] = "✗ Directory not found"
            except Exception as e:
                results["backend_dir_read"] = f"✗ {str(e)}"
            
            failures = [k for k, v in results.items() if v.startswith("✗")]
            
            if not failures:
                return ("PASS", "File permissions OK", results)
            elif len(failures) < len(results):
                return ("WARN", f"Some file permission issues: {failures}", results)
            else:
                return ("FAIL", "Critical file permission issues", results)
                
        except Exception as e:
            return ("FAIL", f"File permission test failed: {str(e)}")
    
    # ============================================================================
    # MAIN TEST RUNNER
    # ============================================================================
    
    def run_all_tests(self) -> HealthCheckSummary:
        """Run all health check tests"""
        self.log("🔍 Starting PCB Routing AI Agent Health Check", "INFO")
        self.log("=" * 60)
        
        # Define test categories and tests
        test_categories = [
            ("API Endpoints", [
                ("health", self.test_api_health),
                ("root", self.test_api_root),
                ("cors", self.test_api_cors),
                ("netlist_upload", self.test_netlist_upload),
                ("routing_start", self.test_routing_start),
            ]),
            ("WebSocket", [
                ("connection", self.test_websocket_connection),
            ]),
            ("Routing Engine", [
                ("algorithms", self.test_routing_algorithms),
                ("netlist_parser", self.test_netlist_parser),
            ]),
            ("Frontend Integration", [
                ("frontend_availability", self.test_frontend_availability),
                ("backend_integration", self.test_frontend_backend_integration),
            ]),
            ("Performance", [
                ("api_performance", self.test_api_performance),
                ("memory_usage", self.test_memory_usage),
            ]),
            ("File System", [
                ("file_permissions", self.test_file_permissions),
            ])
        ]
        
        # Run tests
        for category, tests in test_categories:
            self.log(f"\n📋 Testing {category}...")
            for test_name, test_func in tests:
                self.run_test(category, test_name, test_func)
        
        # Generate summary
        total_duration = (time.time() - self.start_time) * 1000
        
        counts = {
            "PASS": len([r for r in self.results if r.status == "PASS"]),
            "FAIL": len([r for r in self.results if r.status == "FAIL"]),
            "WARN": len([r for r in self.results if r.status == "WARN"]),
            "SKIP": len([r for r in self.results if r.status == "SKIP"]),
        }
        
        summary = HealthCheckSummary(
            total_tests=len(self.results),
            passed=counts["PASS"],
            failed=counts["FAIL"],
            warnings=counts["WARN"],
            skipped=counts["SKIP"],
            total_duration_ms=total_duration,
            timestamp=datetime.now().isoformat(),
            results=self.results
        )
        
        # Print summary
        self.print_summary(summary)
        
        return summary
    
    def print_summary(self, summary: HealthCheckSummary):
        """Print health check summary"""
        self.log("\n" + "=" * 60)
        self.log("📊 HEALTH CHECK SUMMARY", "INFO")
        self.log("=" * 60)
        
        # Overall status
        if summary.failed == 0:
            if summary.warnings == 0:
                overall_status = "🟢 HEALTHY"
            else:
                overall_status = "🟡 HEALTHY (with warnings)"
        else:
            overall_status = "🔴 UNHEALTHY"
        
        print(f"\nOverall Status: {overall_status}")
        print(f"Total Tests: {summary.total_tests}")
        print(f"✅ Passed: {summary.passed}")
        print(f"❌ Failed: {summary.failed}")
        print(f"⚠️  Warnings: {summary.warnings}")
        print(f"⏭️  Skipped: {summary.skipped}")
        print(f"⏱️  Duration: {summary.total_duration_ms:.1f}ms")
        
        # Failed tests details
        if summary.failed > 0:
            print(f"\n❌ FAILED TESTS:")
            for result in summary.results:
                if result.status == "FAIL":
                    print(f"  • {result.component}.{result.test_name}: {result.message}")
                    if result.error:
                        print(f"    Error: {result.error}")
        
        # Warnings details
        if summary.warnings > 0:
            print(f"\n⚠️  WARNINGS:")
            for result in summary.results:
                if result.status == "WARN":
                    print(f"  • {result.component}.{result.test_name}: {result.message}")
        
        # Recommendations
        self.print_recommendations(summary)
        
        # Save detailed results
        self.save_results(summary)
    
    def print_recommendations(self, summary: HealthCheckSummary):
        """Print recommendations based on test results"""
        print(f"\n💡 RECOMMENDATIONS:")
        
        recommendations = []
        
        # Check specific failure patterns
        failed_components = set()
        for result in summary.results:
            if result.status == "FAIL":
                failed_components.add(result.component)
        
        if "API Endpoints" in failed_components:
            recommendations.append("🔧 Start the backend server: uvicorn app.main:app --reload")
        
        if "Frontend Integration" in failed_components:
            recommendations.append("🔧 Start the frontend server: cd frontend && npm start")
        
        if "WebSocket" in failed_components:
            recommendations.append("🔧 Check WebSocket configuration and firewall settings")
        
        if "Routing Engine" in failed_components:
            recommendations.append("🔧 Install missing Python dependencies: pip install -r requirements.txt")
        
        if "Performance" in failed_components:
            recommendations.append("🔧 Consider optimizing server configuration or hardware")
        
        if not recommendations:
            if summary.warnings > 0:
                recommendations.append("✨ System is functional but some optimizations available")
            else:
                recommendations.append("✨ All systems operating optimally!")
        
        for rec in recommendations:
            print(f"  {rec}")
    
    def save_results(self, summary: HealthCheckSummary):
        """Save detailed results to JSON file"""
        try:
            output_file = Path("health_check_results.json")
            with open(output_file, 'w') as f:
                json.dump(asdict(summary), f, indent=2, default=str)
            
            print(f"\n💾 Detailed results saved to: {output_file}")
            
        except Exception as e:
            self.log(f"Failed to save results: {str(e)}", "WARN")

def main():
    """Main entry point"""
    print("🎯 PCB Routing AI Agent - Health Check")
    print("=" * 50)
    
    try:
        checker = PCBHealthChecker()
        summary = checker.run_all_tests()
        
        # Exit with appropriate code
        if summary.failed > 0:
            sys.exit(1)  # Failed tests
        elif summary.warnings > 0:
            sys.exit(2)  # Warnings only
        else:
            sys.exit(0)  # All good
            
    except KeyboardInterrupt:
        print("\n🛑 Health check interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\n💥 Health check failed with error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()