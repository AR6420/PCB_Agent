#!/usr/bin/env python3
"""
Development Environment Setup Script for PCB Agent v2

This script checks dependencies, installs requirements, verifies file structure,
and tests basic functionality to ensure the development environment is properly configured.
"""

import os
import sys
import subprocess
import json
import logging
from pathlib import Path
from typing import List, Dict, Tuple, Optional
import importlib.util

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class DevEnvironmentSetup:
    """Development environment setup and verification."""
    
    def __init__(self):
        self.project_root = Path(__file__).parent.parent
        self.backend_path = self.project_root / "backend"
        self.frontend_path = self.project_root / "frontend"
        self.results = {
            "python_version": None,
            "node_version": None,
            "backend_deps": [],
            "frontend_deps": [],
            "file_structure": {},
            "basic_functionality": {},
            "issues": [],
            "recommendations": []
        }
    
    def run_setup(self) -> bool:
        """Run complete development environment setup."""
        logger.info("🚀 Starting PCB Agent v2 Development Environment Setup")
        
        success = True
        
        # Check system requirements
        if not self.check_system_requirements():
            success = False
        
        # Verify file structure
        if not self.verify_file_structure():
            success = False
        
        # Setup backend
        if not self.setup_backend():
            success = False
        
        # Setup frontend
        if not self.setup_frontend():
            success = False
        
        # Test basic functionality
        if not self.test_basic_functionality():
            success = False
        
        # Generate report
        self.generate_report()
        
        if success:
            logger.info("✅ Development environment setup completed successfully!")
        else:
            logger.error("❌ Development environment setup completed with issues")
        
        return success
    
    def check_system_requirements(self) -> bool:
        """Check system requirements (Python, Node.js)."""
        logger.info("🔍 Checking system requirements...")
        success = True
        
        # Check Python version
        try:
            python_version = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
            self.results["python_version"] = python_version
            logger.info(f"✅ Python {python_version} found")
            
            if sys.version_info < (3, 8):
                self.results["issues"].append("Python 3.8+ required, found {python_version}")
                success = False
            
        except Exception as e:
            self.results["issues"].append(f"Failed to check Python version: {e}")
            success = False
        
        # Check Node.js version
        try:
            result = subprocess.run(["node", "--version"], capture_output=True, text=True)
            if result.returncode == 0:
                node_version = result.stdout.strip()
                self.results["node_version"] = node_version
                logger.info(f"✅ Node.js {node_version} found")
            else:
                self.results["issues"].append("Node.js not found")
                success = False
                
        except Exception as e:
            self.results["issues"].append(f"Failed to check Node.js: {e}")
            success = False
        
        # Check npm
        try:
            result = subprocess.run(["npm", "--version"], capture_output=True, text=True)
            if result.returncode == 0:
                npm_version = result.stdout.strip()
                logger.info(f"✅ npm {npm_version} found")
            else:
                self.results["issues"].append("npm not found")
                success = False
                
        except Exception as e:
            self.results["issues"].append(f"Failed to check npm: {e}")
            success = False
        
        return success
    
    def verify_file_structure(self) -> bool:
        """Verify essential file structure."""
        logger.info("📁 Verifying file structure...")
        
        essential_files = [
            "CLAUDE.md",
            "backend/requirements.txt",
            "backend/app/main.py",
            "backend/app/services/working_sexp_generator.py",
            "backend/app/graphics/circuit_symbols.py",
            "backend/app/utils/component_type_detector.py",
            "frontend/package.json",
            "frontend/src/App.tsx",
            "frontend/src/components/BOM/BOMProcessor.tsx"
        ]
        
        essential_dirs = [
            "backend/app/api/routes",
            "backend/app/services",
            "backend/app/utils",
            "backend/scripts",
            "frontend/src/components",
            "frontend/src/types",
            "frontend/src/hooks"
        ]
        
        missing_files = []
        missing_dirs = []
        
        # Check files
        for file_path in essential_files:
            full_path = self.project_root / file_path
            if full_path.exists():
                self.results["file_structure"][file_path] = "✅ Found"
            else:
                self.results["file_structure"][file_path] = "❌ Missing"
                missing_files.append(file_path)
        
        # Check directories
        for dir_path in essential_dirs:
            full_path = self.project_root / dir_path
            if full_path.exists() and full_path.is_dir():
                self.results["file_structure"][dir_path] = "✅ Found"
            else:
                self.results["file_structure"][dir_path] = "❌ Missing"
                missing_dirs.append(dir_path)
        
        if missing_files:
            self.results["issues"].append(f"Missing essential files: {missing_files}")
        
        if missing_dirs:
            self.results["issues"].append(f"Missing essential directories: {missing_dirs}")
        
        success = len(missing_files) == 0 and len(missing_dirs) == 0
        
        if success:
            logger.info("✅ File structure verification passed")
        else:
            logger.warning(f"⚠️ File structure verification failed: {len(missing_files)} files, {len(missing_dirs)} dirs missing")
        
        return success
    
    def setup_backend(self) -> bool:
        """Setup backend environment."""
        logger.info("🐍 Setting up backend environment...")
        
        try:
            os.chdir(self.backend_path)
            
            # Install requirements
            logger.info("Installing Python requirements...")
            result = subprocess.run([
                sys.executable, "-m", "pip", "install", "-r", "requirements.txt"
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                logger.info("✅ Backend requirements installed")
                self.results["backend_deps"] = ["requirements.txt installed"]
            else:
                logger.error(f"❌ Failed to install backend requirements: {result.stderr}")
                self.results["issues"].append(f"Backend requirements installation failed: {result.stderr[:200]}")
                return False
            
            # Test critical imports
            critical_imports = [
                "fastapi",
                "uvicorn",
                "pandas",
                "openpyxl",
                "pydantic"
            ]
            
            for module_name in critical_imports:
                try:
                    __import__(module_name)
                    self.results["backend_deps"].append(f"✅ {module_name}")
                except ImportError as e:
                    self.results["backend_deps"].append(f"❌ {module_name}")
                    self.results["issues"].append(f"Critical import failed: {module_name}")
            
            # Test custom modules
            sys.path.insert(0, str(self.backend_path))
            
            try:
                from app.graphics.circuit_symbols import get_circuit_symbol_graphics
                from app.utils.component_type_detector import detect_component_type
                from app.services.working_sexp_generator import WorkingSExpressionGenerator
                logger.info("✅ Enhanced BOM processing modules loaded")
                self.results["backend_deps"].append("✅ Enhanced BOM modules")
            except ImportError as e:
                logger.error(f"❌ Failed to import enhanced modules: {e}")
                self.results["issues"].append(f"Enhanced module import failed: {e}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Backend setup failed: {e}")
            self.results["issues"].append(f"Backend setup error: {e}")
            return False
        
        finally:
            os.chdir(self.project_root)
    
    def setup_frontend(self) -> bool:
        """Setup frontend environment."""
        logger.info("⚛️ Setting up frontend environment...")
        
        try:
            os.chdir(self.frontend_path)
            
            # Check if node_modules exists
            if not (self.frontend_path / "node_modules").exists():
                logger.info("Installing npm dependencies...")
                result = subprocess.run(["npm", "install"], capture_output=True, text=True)
                
                if result.returncode == 0:
                    logger.info("✅ Frontend dependencies installed")
                    self.results["frontend_deps"] = ["npm install completed"]
                else:
                    logger.error(f"❌ Failed to install frontend dependencies: {result.stderr}")
                    self.results["issues"].append(f"Frontend npm install failed: {result.stderr[:200]}")
                    return False
            else:
                logger.info("✅ Frontend dependencies already installed")
                self.results["frontend_deps"] = ["node_modules already exists"]
            
            # Check package.json
            try:
                with open("package.json", "r") as f:
                    package_json = json.load(f)
                
                # Check for enhanced BOM processing dependencies
                enhanced_deps = [
                    "papaparse",
                    "react-table",
                    "xlsx"
                ]
                
                missing_deps = []
                for dep in enhanced_deps:
                    if dep in package_json.get("dependencies", {}) or dep in package_json.get("devDependencies", {}):
                        self.results["frontend_deps"].append(f"✅ {dep}")
                    else:
                        self.results["frontend_deps"].append(f"❌ {dep}")
                        missing_deps.append(dep)
                
                if missing_deps:
                    self.results["recommendations"].append(f"Consider adding frontend dependencies: {missing_deps}")
                
            except Exception as e:
                self.results["issues"].append(f"Failed to check package.json: {e}")
            
            # Test TypeScript compilation
            logger.info("Testing TypeScript compilation...")
            result = subprocess.run(["npm", "run", "type-check"], capture_output=True, text=True)
            
            if result.returncode == 0:
                logger.info("✅ TypeScript compilation successful")
                self.results["frontend_deps"].append("✅ TypeScript compilation")
            else:
                logger.warning(f"⚠️ TypeScript compilation issues: {result.stderr[:200]}")
                self.results["recommendations"].append("Review TypeScript compilation errors")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Frontend setup failed: {e}")
            self.results["issues"].append(f"Frontend setup error: {e}")
            return False
        
        finally:
            os.chdir(self.project_root)
    
    def test_basic_functionality(self) -> bool:
        """Test basic functionality of key components."""
        logger.info("🧪 Testing basic functionality...")
        
        success = True
        
        try:
            # Change to backend directory for imports
            os.chdir(self.backend_path)
            sys.path.insert(0, str(self.backend_path))
            
            # Test component type detection
            try:
                from app.utils.component_type_detector import detect_component_type
                
                analysis = detect_component_type("R1", "10K", "Test resistor")
                if analysis.detected_type.value == "resistor" and analysis.confidence > 0.5:
                    logger.info("✅ Component type detection working")
                    self.results["basic_functionality"]["component_detection"] = "✅ Working"
                else:
                    logger.warning("⚠️ Component type detection may have issues")
                    self.results["basic_functionality"]["component_detection"] = "⚠️ Issues detected"
                    
            except Exception as e:
                logger.error(f"❌ Component detection test failed: {e}")
                self.results["basic_functionality"]["component_detection"] = f"❌ Failed: {e}"
                success = False
            
            # Test circuit symbol graphics
            try:
                from app.graphics.circuit_symbols import get_circuit_symbol_graphics
                
                resistor_graphics = get_circuit_symbol_graphics("resistor")
                if len(resistor_graphics) > 100 and "polyline" in resistor_graphics:
                    logger.info("✅ Circuit symbol graphics working")
                    self.results["basic_functionality"]["circuit_graphics"] = "✅ Working"
                else:
                    logger.warning("⚠️ Circuit graphics may be incomplete")
                    self.results["basic_functionality"]["circuit_graphics"] = "⚠️ Incomplete"
                    
            except Exception as e:
                logger.error(f"❌ Circuit graphics test failed: {e}")
                self.results["basic_functionality"]["circuit_graphics"] = f"❌ Failed: {e}"
                success = False
            
            # Test S-expression generation
            try:
                from app.services.working_sexp_generator import WorkingSExpressionGenerator
                
                generator = WorkingSExpressionGenerator()
                test_components = [{
                    'reference': 'R1',
                    'value': '10K',
                    'footprint': 'R_0805',
                    'description': 'Test resistor'
                }]
                
                schematic, lib_table, warnings = generator.generate_schematic(
                    test_components, "Test Schematic"
                )
                
                if len(schematic) > 1000 and schematic.startswith("(kicad_sch"):
                    logger.info("✅ S-expression generation working")
                    self.results["basic_functionality"]["sexp_generation"] = "✅ Working"
                else:
                    logger.warning("⚠️ S-expression generation may have issues")
                    self.results["basic_functionality"]["sexp_generation"] = "⚠️ Issues detected"
                    
            except Exception as e:
                logger.error(f"❌ S-expression generation test failed: {e}")
                self.results["basic_functionality"]["sexp_generation"] = f"❌ Failed: {e}"
                success = False
            
            return success
            
        except Exception as e:
            logger.error(f"❌ Basic functionality testing failed: {e}")
            self.results["issues"].append(f"Functionality testing error: {e}")
            return False
        
        finally:
            os.chdir(self.project_root)
    
    def generate_report(self):
        """Generate setup report."""
        logger.info("📋 Generating setup report...")
        
        report_file = self.project_root / "dev_environment_report.json"
        
        try:
            with open(report_file, "w") as f:
                json.dump(self.results, f, indent=2)
            
            logger.info(f"✅ Setup report saved to: {report_file}")
            
            # Print summary
            print("\n" + "="*60)
            print("🚀 PCB AGENT V2 DEVELOPMENT ENVIRONMENT SETUP SUMMARY")
            print("="*60)
            
            print(f"\n🐍 Python: {self.results['python_version']}")
            print(f"⚛️  Node.js: {self.results['node_version']}")
            
            print(f"\n📦 Backend Dependencies: {len([d for d in self.results['backend_deps'] if '✅' in d])}/{len(self.results['backend_deps'])} working")
            print(f"📦 Frontend Dependencies: {len([d for d in self.results['frontend_deps'] if '✅' in d])}/{len(self.results['frontend_deps'])} working")
            
            print(f"\n🧪 Basic Functionality Tests:")
            for test, result in self.results['basic_functionality'].items():
                print(f"   {test}: {result}")
            
            if self.results['issues']:
                print(f"\n❌ Issues Found ({len(self.results['issues'])}):")
                for issue in self.results['issues'][:5]:  # Show first 5
                    print(f"   - {issue}")
                if len(self.results['issues']) > 5:
                    print(f"   ... and {len(self.results['issues']) - 5} more")
            
            if self.results['recommendations']:
                print(f"\n💡 Recommendations ({len(self.results['recommendations'])}):")
                for rec in self.results['recommendations']:
                    print(f"   - {rec}")
            
            print("\n🚀 Next Steps:")
            print("   1. Start backend: cd backend && uvicorn app.main:app --port 3010 --reload")
            print("   2. Start frontend: cd frontend && npm start")
            print("   3. Run tests: python backend/scripts/test_enhanced_bom.py")
            print("   4. Check health: python scripts/health_check.py")
            
            print("="*60)
            
        except Exception as e:
            logger.error(f"Failed to generate report: {e}")

def main():
    """Main entry point."""
    setup = DevEnvironmentSetup()
    success = setup.run_setup()
    
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()