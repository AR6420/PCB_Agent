#!/bin/bash

# Routing Intelligence Benchmarks Verification Script
# Verifies all deliverables are in place and runnable

echo "========================================="
echo "Routing Intelligence Benchmarks"
echo "Verification Script"
echo "========================================="
echo ""

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

passed=0
failed=0

# Function to check file exists
check_file() {
    if [ -f "$1" ]; then
        echo -e "${GREEN}✓${NC} Found: $1"
        ((passed++))
        return 0
    else
        echo -e "${RED}✗${NC} Missing: $1"
        ((failed++))
        return 1
    fi
}

# Function to check directory exists
check_dir() {
    if [ -d "$1" ]; then
        echo -e "${GREEN}✓${NC} Found: $1"
        ((passed++))
        return 0
    else
        echo -e "${RED}✗${NC} Missing: $1"
        ((failed++))
        return 1
    fi
}

# Check directory structure
echo "Checking directory structure..."
echo "-----------------------------------------"
check_dir "tests/benchmarks"
echo ""

# Check deliverable files
echo "Checking deliverable files..."
echo "-----------------------------------------"
check_file "tests/benchmarks/routing_intelligence_benchmarks.py"
check_file "tests/benchmarks/test_performance.py"
check_file "ROUTING_INTELLIGENCE_BENCHMARK_REPORT.md"
check_file "ROUTING_INTELLIGENCE_BENCHMARK_QUICK_START.md"
check_file "AGENT15_DELIVERABLE.md"
check_file "verify_benchmarks.sh"
echo ""

# Check routing intelligence modules
echo "Checking routing intelligence modules..."
echo "-----------------------------------------"
check_file "app/services/routing_style_classifier.py"
check_file "app/services/net_class_manager.py"
check_file "app/services/quality_scorer.py"
check_file "app/services/routing_cost_function.py"
check_file "app/services/dynamic_clearance_calculator.py"
check_file "app/services/via_optimizer.py"
check_file "app/services/keepout_zone_manager.py"
check_file "app/services/priority_router.py"
check_file "app/services/pin_access_optimizer.py"
check_file "app/services/routing_intelligence_orchestrator.py"
echo ""

# Check Python syntax
echo "Checking Python syntax..."
echo "-----------------------------------------"

if command -v python3 &> /dev/null; then
    if python3 -m py_compile tests/benchmarks/routing_intelligence_benchmarks.py 2>/dev/null; then
        echo -e "${GREEN}✓${NC} routing_intelligence_benchmarks.py syntax OK"
        ((passed++))
    else
        echo -e "${RED}✗${NC} routing_intelligence_benchmarks.py syntax error"
        ((failed++))
    fi

    if python3 -m py_compile tests/benchmarks/test_performance.py 2>/dev/null; then
        echo -e "${GREEN}✓${NC} test_performance.py syntax OK"
        ((passed++))
    else
        echo -e "${RED}✗${NC} test_performance.py syntax error"
        ((failed++))
    fi
else
    echo -e "${YELLOW}!${NC} Python3 not found, skipping syntax check"
fi
echo ""

# Check pytest availability
echo "Checking pytest availability..."
echo "-----------------------------------------"
if command -v pytest &> /dev/null; then
    echo -e "${GREEN}✓${NC} pytest is installed"
    ((passed++))

    # List available tests
    echo ""
    echo "Available test classes:"
    pytest tests/benchmarks/test_performance.py --collect-only 2>/dev/null | grep "Class" || echo "  (pytest collection failed)"
else
    echo -e "${RED}✗${NC} pytest not installed"
    echo "  Install with: pip install pytest"
    ((failed++))
fi
echo ""

# Summary
echo "========================================="
echo "Verification Summary"
echo "========================================="
echo -e "Passed: ${GREEN}${passed}${NC}"
echo -e "Failed: ${RED}${failed}${NC}"
echo ""

if [ $failed -eq 0 ]; then
    echo -e "${GREEN}✓ All checks passed!${NC}"
    echo ""
    echo "Next steps:"
    echo "  1. Run benchmarks:"
    echo "     python tests/benchmarks/routing_intelligence_benchmarks.py"
    echo ""
    echo "  2. Run automated tests:"
    echo "     pytest tests/benchmarks/test_performance.py -v"
    echo ""
    echo "  3. Review results:"
    echo "     cat ROUTING_INTELLIGENCE_BENCHMARK_REPORT.md"
    exit 0
else
    echo -e "${RED}✗ Some checks failed${NC}"
    echo ""
    echo "Please fix the issues above before running benchmarks."
    exit 1
fi
