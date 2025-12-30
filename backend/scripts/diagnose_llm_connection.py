#!/usr/bin/env python3
"""
Comprehensive LLM Connection Diagnostic Tool
Tests Ollama connection, model availability, and identifies issues
"""

import sys
import os
import json
import time
import subprocess
import asyncio
import aiohttp
from datetime import datetime
from typing import Dict, List, Any, Optional
from pathlib import Path

# Add the backend directory to Python path
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

print("🔍 PCB Agent v2 - LLM Connection Diagnostic Tool")
print("=" * 60)

class LLMDiagnostic:
    """Comprehensive diagnostic tool for LLM connection issues"""
    
    def __init__(self):
        self.ollama_host = "localhost"
        self.ollama_port = 11434
        self.ollama_url = f"http://{self.ollama_host}:{self.ollama_port}"
        self.target_model = "llama4:scout"
        self.results = {
            "timestamp": datetime.now().isoformat(),
            "ollama_service": {},
            "models": {},
            "generation_test": {},
            "backend_integration": {},
            "recommendations": []
        }
    
    def print_section(self, title: str):
        """Print a diagnostic section header"""
        print(f"\n{'='*20} {title} {'='*20}")
    
    def print_success(self, message: str):
        """Print success message"""
        print(f"✅ {message}")
    
    def print_warning(self, message: str):
        """Print warning message"""
        print(f"⚠️  {message}")
    
    def print_error(self, message: str):
        """Print error message"""
        print(f"❌ {message}")
    
    def print_info(self, message: str):
        """Print info message"""
        print(f"ℹ️  {message}")
    
    def check_ollama_process(self) -> Dict[str, Any]:
        """Check if Ollama process is running"""
        self.print_section("Ollama Process Check")
        
        try:
            # Check if ollama process is running
            result = subprocess.run(['pgrep', '-f', 'ollama'], capture_output=True, text=True)
            if result.returncode == 0:
                pids = result.stdout.strip().split('\n')
                self.print_success(f"Ollama process running (PIDs: {', '.join(pids)})")
                
                # Try to get process details
                try:
                    ps_result = subprocess.run(['ps', 'aux'], capture_output=True, text=True)
                    if ps_result.returncode == 0:
                        for line in ps_result.stdout.split('\n'):
                            if 'ollama' in line and any(pid in line for pid in pids):
                                self.print_info(f"Process: {line.strip()}")
                except:
                    pass
                
                return {"running": True, "pids": pids}
            else:
                self.print_error("Ollama process not found")
                self.print_info("Start Ollama with: ollama serve")
                return {"running": False, "pids": []}
                
        except FileNotFoundError:
            self.print_error("pgrep command not found - cannot check process")
            return {"running": False, "error": "pgrep not available"}
        except Exception as e:
            self.print_error(f"Failed to check process: {e}")
            return {"running": False, "error": str(e)}
    
    def check_ollama_installation(self) -> Dict[str, Any]:
        """Check Ollama installation"""
        self.print_section("Ollama Installation Check")
        
        try:
            result = subprocess.run(['ollama', '--version'], capture_output=True, text=True)
            if result.returncode == 0:
                version = result.stdout.strip()
                self.print_success(f"Ollama installed: {version}")
                return {"installed": True, "version": version}
            else:
                self.print_error("Ollama not installed or not in PATH")
                self.print_info("Install with: curl -fsSL https://ollama.ai/install.sh | sh")
                return {"installed": False}
        except FileNotFoundError:
            self.print_error("Ollama command not found")
            self.print_info("Install Ollama from: https://ollama.ai/")
            return {"installed": False, "error": "command not found"}
        except Exception as e:
            self.print_error(f"Installation check failed: {e}")
            return {"installed": False, "error": str(e)}
    
    async def check_ollama_api(self) -> Dict[str, Any]:
        """Check Ollama API connectivity"""
        self.print_section("Ollama API Connectivity")
        
        try:
            async with aiohttp.ClientSession() as session:
                # Test basic API endpoint
                try:
                    async with session.get(f"{self.ollama_url}/api/tags", timeout=5) as response:
                        if response.status == 200:
                            self.print_success(f"Ollama API responding on {self.ollama_url}")
                            return {"connected": True, "url": self.ollama_url, "status": response.status}
                        else:
                            self.print_error(f"Ollama API returned status {response.status}")
                            return {"connected": False, "url": self.ollama_url, "status": response.status}
                except asyncio.TimeoutError:
                    self.print_error("Ollama API timeout - service may be starting")
                    return {"connected": False, "error": "timeout"}
                except aiohttp.ClientConnectorError:
                    self.print_error(f"Cannot connect to Ollama API at {self.ollama_url}")
                    self.print_info("Check if Ollama is running: ollama serve")
                    return {"connected": False, "error": "connection refused"}
                    
        except Exception as e:
            self.print_error(f"API connectivity check failed: {e}")
            return {"connected": False, "error": str(e)}
    
    async def list_available_models(self) -> Dict[str, Any]:
        """List all available models"""
        self.print_section("Available Models")
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.ollama_url}/api/tags", timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        models = data.get("models", [])
                        
                        if models:
                            self.print_success(f"Found {len(models)} models:")
                            model_info = []
                            for model in models:
                                name = model.get("name", "unknown")
                                size = model.get("size", 0)
                                size_gb = size / (1024**3) if size > 0 else 0
                                modified = model.get("modified_at", "unknown")
                                
                                self.print_info(f"  • {name} ({size_gb:.1f} GB) - {modified}")
                                model_info.append({
                                    "name": name,
                                    "size": size,
                                    "size_gb": round(size_gb, 1),
                                    "modified_at": modified
                                })
                            
                            # Check for target model
                            target_found = any(m["name"] == self.target_model for m in model_info)
                            if target_found:
                                self.print_success(f"Target model '{self.target_model}' is available!")
                            else:
                                self.print_warning(f"Target model '{self.target_model}' not found")
                                self.print_info(f"Install with: ollama pull {self.target_model}")
                            
                            return {
                                "success": True,
                                "models": model_info,
                                "count": len(model_info),
                                "target_available": target_found
                            }
                        else:
                            self.print_warning("No models found")
                            self.print_info(f"Install {self.target_model} with: ollama pull {self.target_model}")
                            return {"success": True, "models": [], "count": 0, "target_available": False}
                    else:
                        self.print_error(f"Failed to list models: HTTP {response.status}")
                        return {"success": False, "error": f"HTTP {response.status}"}
                        
        except Exception as e:
            self.print_error(f"Model listing failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def test_model_generation(self, model_name: str) -> Dict[str, Any]:
        """Test model generation capability"""
        self.print_section(f"Model Generation Test - {model_name}")
        
        test_prompt = "What is a resistor in electronics? Give a brief technical explanation."
        
        try:
            async with aiohttp.ClientSession() as session:
                payload = {
                    "model": model_name,
                    "prompt": test_prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.3,
                        "num_predict": 150
                    }
                }
                
                start_time = time.time()
                self.print_info(f"Testing generation with prompt: '{test_prompt[:50]}...'")
                
                async with session.post(
                    f"{self.ollama_url}/api/generate", 
                    json=payload,
                    timeout=30
                ) as response:
                    end_time = time.time()
                    generation_time = end_time - start_time
                    
                    if response.status == 200:
                        data = await response.json()
                        response_text = data.get("response", "")
                        
                        if response_text:
                            self.print_success(f"Generation successful! ({generation_time:.1f}s)")
                            self.print_info(f"Response length: {len(response_text)} characters")
                            self.print_info(f"Response preview: {response_text[:100]}...")
                            
                            # Analyze response quality
                            quality_score = self.analyze_response_quality(response_text, test_prompt)
                            
                            return {
                                "success": True,
                                "model": model_name,
                                "generation_time": round(generation_time, 1),
                                "response_length": len(response_text),
                                "response_preview": response_text[:200],
                                "quality_score": quality_score,
                                "full_response": response_text
                            }
                        else:
                            self.print_error("Empty response from model")
                            return {"success": False, "error": "empty response"}
                    else:
                        error_text = await response.text()
                        self.print_error(f"Generation failed: HTTP {response.status}")
                        self.print_error(f"Error: {error_text}")
                        return {"success": False, "error": f"HTTP {response.status}: {error_text}"}
                        
        except asyncio.TimeoutError:
            self.print_error("Generation timeout (30s) - model may be too slow")
            return {"success": False, "error": "timeout"}
        except Exception as e:
            self.print_error(f"Generation test failed: {e}")
            return {"success": False, "error": str(e)}
    
    def analyze_response_quality(self, response: str, prompt: str) -> float:
        """Analyze the quality of the model response"""
        score = 0.0
        
        # Length check (prefer substantial responses)
        if len(response) > 50:
            score += 0.2
        if len(response) > 100:
            score += 0.2
        
        # Content relevance (check for key terms)
        key_terms = ["resistor", "electronic", "circuit", "current", "voltage", "component"]
        found_terms = sum(1 for term in key_terms if term.lower() in response.lower())
        score += (found_terms / len(key_terms)) * 0.4
        
        # Check for technical explanation
        technical_indicators = ["ohm", "resistance", "electrical", "flow", "impedance"]
        found_technical = sum(1 for term in technical_indicators if term.lower() in response.lower())
        score += min(found_technical * 0.1, 0.2)
        
        return round(score, 2)
    
    async def test_backend_integration(self) -> Dict[str, Any]:
        """Test backend service integration"""
        self.print_section("Backend Integration Test")
        
        try:
            # Try to import and test the Ollama service
            from app.services.ollama_service import OllamaService
            
            self.print_info("Testing OllamaService integration...")
            
            service = OllamaService()
            
            # Test connection
            is_available = service.is_available()
            if is_available:
                self.print_success("Backend OllamaService connection working")
            else:
                self.print_error("Backend OllamaService connection failed")
                return {"success": False, "error": "connection failed"}
            
            # Test model listing
            try:
                models = service.get_available_models()
                self.print_success(f"Backend service found {len(models)} models")
                
                # Test generation if target model available
                model_names = [m["name"] for m in models]
                if self.target_model in model_names:
                    self.print_info(f"Testing generation via backend service...")
                    
                    # Use the correct method for generation test
                    success, response, gen_time = service.test_model_generation(
                        self.target_model,
                        "Test: What is a capacitor?"
                    )
                    
                    if success:
                        self.print_success("Backend generation test successful!")
                        self.print_info(f"Generation time: {gen_time:.1f}s")
                        self.print_info(f"Response preview: {response[:100]}...")
                        return {
                            "success": True,
                            "connection": True,
                            "models_found": len(models),
                            "generation_test": True,
                            "target_model_available": True,
                            "generation_time": gen_time
                        }
                    else:
                        self.print_error(f"Backend generation failed: {response}")
                        return {
                            "success": False,
                            "connection": True,
                            "models_found": len(models),
                            "generation_test": False,
                            "error": response
                        }
                else:
                    self.print_warning(f"Target model {self.target_model} not available for backend test")
                    return {
                        "success": True,
                        "connection": True,
                        "models_found": len(models),
                        "generation_test": False,
                        "target_model_available": False
                    }
                    
            except Exception as e:
                self.print_error(f"Backend model operations failed: {e}")
                return {"success": False, "error": str(e)}
                
        except ImportError as e:
            self.print_error(f"Cannot import backend services: {e}")
            self.print_info("Make sure you're running from the backend directory")
            return {"success": False, "error": "import failed"}
        except Exception as e:
            self.print_error(f"Backend integration test failed: {e}")
            return {"success": False, "error": str(e)}
    
    def generate_recommendations(self) -> List[str]:
        """Generate recommendations based on diagnostic results"""
        recommendations = []
        
        # Ollama service recommendations
        if not self.results["ollama_service"].get("running"):
            recommendations.append("Start Ollama service: ollama serve")
        
        if not self.results["ollama_service"].get("installed"):
            recommendations.append("Install Ollama: curl -fsSL https://ollama.ai/install.sh | sh")
        
        # Model recommendations
        if not self.results["models"].get("target_available"):
            recommendations.append(f"Install target model: ollama pull {self.target_model}")
        
        if self.results["models"].get("count", 0) == 0:
            recommendations.append("Install at least one model for testing")
        
        # Generation recommendations
        gen_result = self.results["generation_test"]
        if not gen_result.get("success") and gen_result.get("error") == "timeout":
            recommendations.append("Consider using a smaller/faster model for better performance")
        
        # Backend recommendations
        if not self.results["backend_integration"].get("success"):
            recommendations.append("Check backend service configuration and imports")
        
        # Performance recommendations
        if gen_result.get("generation_time", 0) > 10:
            recommendations.append("Generation is slow - consider GPU acceleration or smaller model")
        
        if gen_result.get("quality_score", 0) < 0.5:
            recommendations.append("Response quality is low - try different model or adjust parameters")
        
        return recommendations
    
    async def run_full_diagnostic(self):
        """Run complete diagnostic suite"""
        print(f"Starting diagnostic at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Target: Ollama at {self.ollama_url}")
        print(f"Model: {self.target_model}")
        
        # 1. Check Ollama installation
        installation_result = self.check_ollama_installation()
        self.results["ollama_service"]["installation"] = installation_result
        
        # 2. Check Ollama process
        process_result = self.check_ollama_process()
        self.results["ollama_service"]["process"] = process_result
        
        # 3. Check API connectivity
        api_result = await self.check_ollama_api()
        self.results["ollama_service"]["api"] = api_result
        
        # Combine Ollama service results
        self.results["ollama_service"]["running"] = (
            installation_result.get("installed", False) and
            process_result.get("running", False) and
            api_result.get("connected", False)
        )
        
        if not self.results["ollama_service"]["running"]:
            self.print_error("Ollama service not fully operational - skipping model tests")
        else:
            # 4. List available models
            models_result = await self.list_available_models()
            self.results["models"] = models_result
            
            # 5. Test generation if target model available
            if models_result.get("target_available"):
                generation_result = await self.test_model_generation(self.target_model)
                self.results["generation_test"] = generation_result
            else:
                self.results["generation_test"] = {"success": False, "error": "target model not available"}
        
        # 6. Test backend integration
        backend_result = await self.test_backend_integration()
        self.results["backend_integration"] = backend_result
        
        # 7. Generate recommendations
        self.results["recommendations"] = self.generate_recommendations()
        
        # 8. Print summary
        self.print_summary()
    
    def print_summary(self):
        """Print diagnostic summary"""
        self.print_section("DIAGNOSTIC SUMMARY")
        
        # Overall status
        ollama_ok = self.results["ollama_service"].get("running", False)
        models_ok = self.results["models"].get("target_available", False)
        generation_ok = self.results["generation_test"].get("success", False)
        backend_ok = self.results["backend_integration"].get("success", False)
        
        overall_status = "✅ READY" if all([ollama_ok, models_ok, generation_ok, backend_ok]) else "❌ ISSUES FOUND"
        
        print(f"\n🎯 Overall Status: {overall_status}")
        print(f"📊 Ollama Service: {'✅' if ollama_ok else '❌'}")
        print(f"🤖 Target Model ({self.target_model}): {'✅' if models_ok else '❌'}")
        print(f"⚡ Generation Test: {'✅' if generation_ok else '❌'}")
        print(f"🔧 Backend Integration: {'✅' if backend_ok else '❌'}")
        
        # Recommendations
        if self.results["recommendations"]:
            self.print_section("RECOMMENDATIONS")
            for i, rec in enumerate(self.results["recommendations"], 1):
                print(f"{i}. {rec}")
        
        # Save results
        try:
            results_file = backend_dir / "diagnostic_results.json"
            with open(results_file, 'w') as f:
                json.dump(self.results, f, indent=2, default=str)
            self.print_info(f"Detailed results saved to: {results_file}")
        except Exception as e:
            self.print_warning(f"Could not save results: {e}")

async def main():
    """Main diagnostic function"""
    diagnostic = LLMDiagnostic()
    await diagnostic.run_full_diagnostic()
    
    # Exit with appropriate code
    ollama_ok = diagnostic.results["ollama_service"].get("running", False)
    models_ok = diagnostic.results["models"].get("target_available", False)
    
    if ollama_ok and models_ok:
        print(f"\n🎉 LLM system is ready for PCB Agent v2!")
        sys.exit(0)
    else:
        print(f"\n🔧 LLM system needs configuration. See recommendations above.")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())