#!/bin/bash

################################################################################
# Comprehensive Test Suite Execution Script
# PCB Agent v2 - Intelligent Wire Routing System
################################################################################

set -e  # Exit on error

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Header
echo "================================================================================"
echo "PCB Agent v2 - Wire Routing System - Comprehensive Test Suite"
echo "================================================================================"
echo ""

# Get script directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
BACKEND_DIR="$( cd "$SCRIPT_DIR/.." && pwd )"

cd "$BACKEND_DIR"

# Function to run a test and capture results
run_test() {
    local test_name=$1
    local test_command=$2

    echo "--------------------------------------------------------------------------------"
    echo -e "${BLUE}Running: ${test_name}${NC}"
    echo "--------------------------------------------------------------------------------"

    if eval "$test_command"; then
        echo -e "${GREEN}✅ PASSED: ${test_name}${NC}"
        return 0
    else
        echo -e "${RED}❌ FAILED: ${test_name}${NC}"
        return 1
    fi
    echo ""
}

# Test counters
TOTAL_TESTS=0
PASSED_TESTS=0
FAILED_TESTS=0

# Phase 1: Unit Tests
echo ""
echo "================================================================================"
echo "PHASE 1: Unit Tests (Embedded)"
echo "================================================================================"
echo ""

TOTAL_TESTS=$((TOTAL_TESTS + 1))
if run_test "Spatial Utils Unit Tests" "python app/utils/spatial_utils.py"; then
    PASSED_TESTS=$((PASSED_TESTS + 1))
else
    FAILED_TESTS=$((FAILED_TESTS + 1))
fi

TOTAL_TESTS=$((TOTAL_TESTS + 1))
if run_test "Pathfinding Unit Tests" "python app/utils/pathfinding.py"; then
    PASSED_TESTS=$((PASSED_TESTS + 1))
else
    FAILED_TESTS=$((FAILED_TESTS + 1))
fi

TOTAL_TESTS=$((TOTAL_TESTS + 1))
if run_test "Component Metadata Unit Tests" "python app/utils/component_metadata.py"; then
    PASSED_TESTS=$((PASSED_TESTS + 1))
else
    FAILED_TESTS=$((FAILED_TESTS + 1))
fi

TOTAL_TESTS=$((TOTAL_TESTS + 1))
if run_test "Wire Router Unit Tests" "python app/services/schematic_enhancement/wire_router.py"; then
    PASSED_TESTS=$((PASSED_TESTS + 1))
else
    FAILED_TESTS=$((FAILED_TESTS + 1))
fi

# Phase 2: Integration Tests
echo ""
echo "================================================================================"
echo "PHASE 2: Integration Tests"
echo "================================================================================"
echo ""

TOTAL_TESTS=$((TOTAL_TESTS + 1))
if run_test "Wire Routing Integration Tests" "pytest tests/test_wire_routing_integration.py -v"; then
    PASSED_TESTS=$((PASSED_TESTS + 1))
else
    FAILED_TESTS=$((FAILED_TESTS + 1))
fi

# Phase 3: End-to-End Tests
echo ""
echo "================================================================================"
echo "PHASE 3: End-to-End Tests"
echo "================================================================================"
echo ""

TOTAL_TESTS=$((TOTAL_TESTS + 1))
if run_test "E2E Schematic Generation Tests" "pytest tests/test_e2e_schematic_generation.py -v"; then
    PASSED_TESTS=$((PASSED_TESTS + 1))
else
    FAILED_TESTS=$((FAILED_TESTS + 1))
fi

# Phase 4: Performance Benchmarks
echo ""
echo "================================================================================"
echo "PHASE 4: Performance Benchmarks"
echo "================================================================================"
echo ""

TOTAL_TESTS=$((TOTAL_TESTS + 1))
if run_test "Performance Benchmarks" "pytest tests/test_performance_benchmarks.py -v -s"; then
    PASSED_TESTS=$((PASSED_TESTS + 1))
else
    FAILED_TESTS=$((FAILED_TESTS + 1))
fi

# Phase 5: Visual Validation
echo ""
echo "================================================================================"
echo "PHASE 5: Visual Validation (Schematic Generation)"
echo "================================================================================"
echo ""

TOTAL_TESTS=$((TOTAL_TESTS + 1))
if run_test "Visual Validation Schematic Generation" "python tests/visual_validation.py"; then
    PASSED_TESTS=$((PASSED_TESTS + 1))
else
    FAILED_TESTS=$((FAILED_TESTS + 1))
fi

# Summary
echo ""
echo "================================================================================"
echo "TEST SUITE SUMMARY"
echo "================================================================================"
echo ""
echo -e "Total Tests:  ${BLUE}${TOTAL_TESTS}${NC}"
echo -e "Passed:       ${GREEN}${PASSED_TESTS}${NC}"
echo -e "Failed:       ${RED}${FAILED_TESTS}${NC}"
echo ""

if [ $FAILED_TESTS -eq 0 ]; then
    echo -e "${GREEN}================================================================================"
    echo "✅ ALL TESTS PASSED - Wire Routing System Production Ready!"
    echo -e "================================================================================${NC}"
    exit 0
else
    echo -e "${RED}================================================================================"
    echo "❌ SOME TESTS FAILED - Please review errors above"
    echo -e "================================================================================${NC}"
    exit 1
fi
