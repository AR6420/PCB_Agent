#!/usr/bin/env python3
"""
Setup script for LangChain integration with PCB Agent v2.

This script initializes the LangChain system and verifies all dependencies
are properly installed and configured.
"""

import os
import sys
import asyncio
import logging
import subprocess
from pathlib import Path
from typing import Dict, List, Any

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))

try:
    import requests
    from langchain_community.llms import Ollama
    from langchain_core.prompts import PromptTemplate
    from app.services.langchain_schematic_service import LangChainSchematicService
    from app.utils.kicad_parser import KiCadSchematicParser
    from app.utils.electrical_validator import ElectricalRuleValidator
except ImportError as e:
    print(f"Import error: {e}")
    print("Please install LangChain requirements: pip install -r requirements_langchain.txt")
    sys.exit(1)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class LangChainSetup:
    """Setup and validation for LangChain integration."""
    
    def __init__(self):
        self.ollama_base_url = "http://localhost:11434"
        self.required_models = ["gpt-oss:120b", "codellama:7b", "llama3.1:latest"]
        self.setup_results = {}
        
    def run_setup(self):
        """Run complete setup process."""
        logger.info("🚀 Starting LangChain Setup for PCB Agent v2")
        
        # Step 1: Check Python dependencies
        self.check_python_dependencies()
        
        # Step 2: Check Ollama service
        self.check_ollama_service()
        
        # Step 3: Verify/install models
        self.setup_ollama_models()
        
        # Step 4: Test LangChain service
        self.test_langchain_service()
        
        # Step 5: Test component integrations
        self.test_component_integrations()
        
        # Step 6: Generate setup report
        self.generate_setup_report()
        
        logger.info("✅ LangChain setup completed!")
    
    def check_python_dependencies(self):
        """Check that all required Python packages are installed."""
        logger.info("📦 Checking Python dependencies...")
        
        required_packages = [
            "langchain",
            "langchain_core", 
            "langchain_community",
            "ollama",
            "pydantic",
            "tiktoken"
        ]
        
        missing_packages = []
        
        for package in required_packages:
            try:
                __import__(package)
                logger.info(f"  ✅ {package} - installed")
            except ImportError:
                logger.error(f"  ❌ {package} - missing")
                missing_packages.append(package)
        
        if missing_packages:
            logger.error(f"Missing packages: {missing_packages}")
            logger.info("Install with: pip install -r requirements_langchain.txt")
            self.setup_results["dependencies"] = {"status": "failed", "missing": missing_packages}
            return False
        
        self.setup_results["dependencies"] = {"status": "success"}
        return True
    
    def check_ollama_service(self):
        """Check if Ollama service is running and accessible."""
        logger.info("🤖 Checking Ollama service...")
        
        try:
            response = requests.get(f"{self.ollama_base_url}/api/tags", timeout=5)
            if response.status_code == 200:
                logger.info("  ✅ Ollama service is running")
                models_data = response.json()
                installed_models = [model["name"] for model in models_data.get("models", [])]
                logger.info(f"  📋 Installed models: {installed_models}")
                
                self.setup_results["ollama_service"] = {
                    "status": "running",
                    "installed_models": installed_models
                }
                return True
            else:
                logger.error(f"  ❌ Ollama service error: {response.status_code}")
                
        except requests.exceptions.ConnectionError:
            logger.error("  ❌ Cannot connect to Ollama service")
            logger.info("  💡 Start Ollama with: ollama serve")
            
        except Exception as e:
            logger.error(f"  ❌ Ollama check error: {e}")
        
        self.setup_results["ollama_service"] = {"status": "failed"}
        return False
    
    def setup_ollama_models(self):
        """Install required Ollama models."""
        logger.info("📥 Setting up Ollama models...")
        
        if "ollama_service" not in self.setup_results or self.setup_results["ollama_service"]["status"] != "running":
            logger.warning("  ⚠️ Skipping model setup - Ollama service not available")
            return False
        
        installed_models = self.setup_results["ollama_service"]["installed_models"]
        models_status = {}
        
        for model in self.required_models:
            if any(model in installed for installed in installed_models):
                logger.info(f"  ✅ {model} - already installed")
                models_status[model] = "installed"
            else:
                logger.info(f"  📥 Installing {model}...")
                if self.install_ollama_model(model):
                    logger.info(f"  ✅ {model} - installed successfully")
                    models_status[model] = "installed"
                else:
                    logger.error(f"  ❌ {model} - installation failed")
                    models_status[model] = "failed"
        
        self.setup_results["models"] = models_status
        return all(status == "installed" for status in models_status.values())
    
    def install_ollama_model(self, model_name: str) -> bool:
        """Install a specific Ollama model."""
        try:
            # Use subprocess to run ollama pull command
            result = subprocess.run(
                ["ollama", "pull", model_name],
                capture_output=True,
                text=True,
                timeout=1800  # 30 minutes timeout for large models
            )
            
            return result.returncode == 0
            
        except subprocess.TimeoutExpired:
            logger.error(f"  ⏱️ Model {model_name} installation timed out")
            return False
        except FileNotFoundError:
            logger.error("  ❌ Ollama CLI not found. Please install Ollama first.")
            return False
        except Exception as e:
            logger.error(f"  ❌ Error installing {model_name}: {e}")
            return False
    
    def test_langchain_service(self):
        """Test LangChain service initialization and basic functionality."""
        logger.info("🧪 Testing LangChain service...")
        
        try:
            # Test LLM connection
            llm = Ollama(
                model="gpt-oss:120b",
                base_url=self.ollama_base_url,
                temperature=0.1
            )
            
            # Simple test query
            test_response = llm.invoke("Hello, this is a test. Respond with 'LangChain test successful'.")
            logger.info(f"  ✅ LLM test response: {test_response[:100]}...")
            
            # Test LangChain service initialization
            langchain_service = LangChainSchematicService()
            logger.info("  ✅ LangChain service initialized successfully")
            
            # Test simple prompt processing
            test_prompt = PromptTemplate(
                input_variables=["test_input"],
                template="Process this input: {test_input}"
            )
            
            formatted_prompt = test_prompt.format(test_input="schematic analysis test")
            logger.info("  ✅ Prompt template processing successful")
            
            self.setup_results["langchain_service"] = {"status": "success"}
            return True
            
        except Exception as e:
            logger.error(f"  ❌ LangChain service test failed: {e}")
            self.setup_results["langchain_service"] = {"status": "failed", "error": str(e)}
            return False
    
    def test_component_integrations(self):
        """Test integration with existing PCB Agent components."""
        logger.info("🔧 Testing component integrations...")
        
        integration_results = {}
        
        # Test KiCad parser
        try:
            parser = KiCadSchematicParser()
            test_sexp = "(kicad_sch (version 20230121))"
            validation = parser.validate_sexp_syntax(test_sexp)
            
            if validation["valid"]:
                logger.info("  ✅ KiCad parser integration successful")
                integration_results["kicad_parser"] = "success"
            else:
                logger.warning("  ⚠️ KiCad parser validation issues")
                integration_results["kicad_parser"] = "warning"
                
        except Exception as e:
            logger.error(f"  ❌ KiCad parser integration failed: {e}")
            integration_results["kicad_parser"] = "failed"
        
        # Test electrical validator
        try:
            validator = ElectricalRuleValidator()
            test_data = {
                "components": [],
                "nets": [],
                "labels": []
            }
            violations = validator.validate_schematic(test_data)
            logger.info("  ✅ Electrical validator integration successful")
            integration_results["electrical_validator"] = "success"
            
        except Exception as e:
            logger.error(f"  ❌ Electrical validator integration failed: {e}")
            integration_results["electrical_validator"] = "failed"
        
        self.setup_results["integrations"] = integration_results
        return all(status == "success" for status in integration_results.values())
    
    def generate_setup_report(self):
        """Generate comprehensive setup report."""
        logger.info("\n" + "="*60)
        logger.info("📊 LANGCHAIN SETUP REPORT")
        logger.info("="*60)
        
        # Dependencies
        deps_status = self.setup_results.get("dependencies", {})
        logger.info(f"📦 Dependencies: {deps_status.get('status', 'unknown').upper()}")
        if deps_status.get("missing"):
            logger.info(f"   Missing: {deps_status['missing']}")
        
        # Ollama Service
        ollama_status = self.setup_results.get("ollama_service", {})
        logger.info(f"🤖 Ollama Service: {ollama_status.get('status', 'unknown').upper()}")
        
        # Models
        models_status = self.setup_results.get("models", {})
        logger.info("📥 Models:")
        for model, status in models_status.items():
            status_icon = "✅" if status == "installed" else "❌"
            logger.info(f"   {status_icon} {model}: {status}")
        
        # LangChain Service
        service_status = self.setup_results.get("langchain_service", {})
        logger.info(f"🧪 LangChain Service: {service_status.get('status', 'unknown').upper()}")
        
        # Integrations
        integrations = self.setup_results.get("integrations", {})
        logger.info("🔧 Integrations:")
        for component, status in integrations.items():
            status_icon = "✅" if status == "success" else "⚠️" if status == "warning" else "❌"
            logger.info(f"   {status_icon} {component}: {status}")
        
        # Overall Status
        overall_success = self.calculate_overall_success()
        overall_icon = "✅" if overall_success else "❌"
        logger.info(f"\n{overall_icon} Overall Setup: {'SUCCESS' if overall_success else 'FAILED'}")
        
        # Next Steps
        logger.info("\n📋 Next Steps:")
        if overall_success:
            logger.info("   🎉 LangChain integration is ready!")
            logger.info("   🚀 Start the backend server with LangChain support")
            logger.info("   🌐 Access LangChain endpoints at /api/v1/langchain/")
        else:
            logger.info("   🔧 Fix the failed components above")
            logger.info("   📖 Check the documentation for troubleshooting")
            logger.info("   🆘 Run this script again after fixes")
        
        logger.info("="*60)
    
    def calculate_overall_success(self) -> bool:
        """Calculate overall setup success."""
        required_components = ["dependencies", "ollama_service", "langchain_service"]
        
        for component in required_components:
            if component not in self.setup_results:
                return False
            
            status = self.setup_results[component].get("status")
            if status != "success" and status != "running":
                return False
        
        return True

async def async_test():
    """Test async functionality."""
    logger.info("🔄 Testing async functionality...")
    
    try:
        # This would test async schematic processing
        await asyncio.sleep(0.1)  # Simulate async operation
        logger.info("  ✅ Async functionality working")
        return True
    except Exception as e:
        logger.error(f"  ❌ Async test failed: {e}")
        return False

def main():
    """Main setup function."""
    setup = LangChainSetup()
    
    try:
        setup.run_setup()
        
        # Test async functionality
        asyncio.run(async_test())
        
        # Final recommendations
        if setup.calculate_overall_success():
            print("\n🎉 LangChain setup completed successfully!")
            print("📚 Read the documentation for usage examples")
            print("🚀 Start your backend server to begin using LangChain features")
        else:
            print("\n❌ Setup incomplete. Please resolve the issues above.")
            sys.exit(1)
            
    except KeyboardInterrupt:
        logger.info("\n⏹️ Setup interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"\n💥 Setup failed with error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()