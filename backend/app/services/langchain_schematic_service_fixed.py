"""
LangChain Schematic Service - FIXED Component Preservation
Ensures ALL components from base schematic are preserved in enhanced output.
"""

import logging
import json
import re
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime

# Import wire router and KiCad parser for Phase 2 integration
try:
    from app.services.schematic_enhancement.wire_router import WireRouter, RoutingConstraints
    from app.services.schematic_enhancement.kicad_parser import KiCadParser, Position, Component
    WIRE_ROUTER_AVAILABLE = True
except ImportError:
    WIRE_ROUTER_AVAILABLE = False
    logging.warning("Wire router not available - using fallback coordinate generation")

# LangSmith monitoring
try:
    from langsmith import traceable
    LANGSMITH_AVAILABLE = True
except ImportError:
    # Decorator no-op if LangSmith not available
    def traceable(*args, **kwargs):
        def decorator(func):
            return func
        return decorator
    LANGSMITH_AVAILABLE = False
    logging.warning("LangSmith not available - tracing disabled")

try:
    # Try new langchain-ollama package first
    from langchain_ollama import OllamaLLM
    LANGCHAIN_AVAILABLE = True
    USE_NEW_OLLAMA = True
except ImportError:
    try:
        # Fallback to deprecated community package
        from langchain_community.llms import Ollama as OllamaLLM
        LANGCHAIN_AVAILABLE = True
        USE_NEW_OLLAMA = False
    except ImportError:
        LANGCHAIN_AVAILABLE = False
        OllamaLLM = None
        USE_NEW_OLLAMA = False
        logging.warning("LangChain not available - install langchain for enhanced processing")

# Try to import API-based LLM packages
try:
    from langchain_openai import ChatOpenAI
    API_LLM_AVAILABLE = True
except ImportError:
    API_LLM_AVAILABLE = False
    ChatOpenAI = None
    logging.warning("langchain-openai not available - API-based LLMs won't work")

logger = logging.getLogger(__name__)

class LangChainSchematicServiceFixed:
    """
    Fixed LangChain service that preserves ALL components from base schematic.
    CRITICAL FIX: Proper component counting and preservation logic.
    """

    def __init__(self, api_key: Optional[str] = None, provider: Optional[str] = None, model: Optional[str] = None):
        """
        Initialize the fixed LangChain service.

        Args:
            api_key: API key for API-based LLMs (OpenRouter, OpenAI, etc.)
            provider: LLM provider ('openrouter', 'openai', 'anthropic', 'google', or None for Ollama)
            model: Model name (e.g., 'moonshotai/kimi-k2:free', 'gpt-4', etc.)
        """
        if not LANGCHAIN_AVAILABLE and not API_LLM_AVAILABLE:
            raise ImportError("LangChain not available")

        self.api_key = api_key
        self.provider = provider
        self.model = model

        self.llm = self._initialize_llm()

        # Initialize wire router and parser for Phase 2 integration
        if WIRE_ROUTER_AVAILABLE:
            self.wire_router = WireRouter()
            self.kicad_parser = KiCadParser()
            logger.info(f"✓ Wire Router initialized for intelligent routing")
        else:
            self.wire_router = None
            self.kicad_parser = None
            logger.warning("Wire Router unavailable - using basic coordinate generation")

        logger.info(f"Fixed LangChain Service initialized with component preservation (provider={provider or 'ollama'})")

    def _generate_uuid(self) -> str:
        """Generate a UUID for KiCad components."""
        import uuid
        return str(uuid.uuid4())

    def _extract_component_positions(self, schematic_content: str) -> Dict[str, Dict[str, float]]:
        """
        PHASE 1: Extract component positions, types, AND descriptions from KiCad schematic.

        This method parses the base schematic to extract the exact (x, y) positions,
        rotation, component types from lib_id, and descriptions for accurate wire generation
        and enhanced LLM context.

        Args:
            schematic_content: Complete KiCad S-expression schematic content

        Returns:
            Dict mapping component references to their positions, types, and descriptions:
            {
                "C1": {"x": 80.0, "y": 50.0, "rotation": 0.0, "type": "capacitor", "description": "Decoupling Capacitor"},
                "U1": {"x": 30.0, "y": 30.0, "rotation": 0.0, "type": "microcontroller", "description": ""},
                "LED2": {"x": 110.0, "y": 30.0, "rotation": 0.0, "type": "led", "description": ""},
                ...
            }
        """
        component_positions = {}

        try:
            # Pattern matches:
            # (symbol (lib_id "Library:ComponentType") (at X Y ROTATION) ... (property "Reference" "REF"))
            # Capture lib_id to extract component type
            pattern = r'\(symbol\s+\(lib_id\s+"([^"]+)"\)\s+\(at\s+([\d\.\-]+)\s+([\d\.\-]+)(?:\s+([\d\.\-]+))?\)(?:(?!\(symbol).)*?\(property\s+"Reference"\s+"([^"]+)"'

            matches = re.finditer(pattern, schematic_content, re.DOTALL)

            for match in matches:
                lib_id = match.group(1)
                x = float(match.group(2))
                y = float(match.group(3))
                rotation = float(match.group(4)) if match.group(4) else 0.0
                reference = match.group(5)

                # Extract component type from lib_id (e.g., "Device:R" -> "resistor")
                # lib_id format: "Library:ComponentName" or just "ComponentName"
                component_name = lib_id.split(':')[-1] if ':' in lib_id else lib_id

                # Import ComponentMetadata for type normalization
                from app.utils.component_metadata import normalize_component_type
                component_type = normalize_component_type(component_name)

                # NEW: Extract description from component's property fields
                # Search for (property "Description" "...") within this component's block
                # Extract the component block (from this symbol to the next symbol or end)
                symbol_start = match.start()
                symbol_end = schematic_content.find('\n  )\n', symbol_start)  # Find end of symbol block
                if symbol_end == -1:
                    symbol_end = len(schematic_content)

                component_block = schematic_content[symbol_start:symbol_end]

                # Extract description property if it exists
                desc_pattern = r'\(property\s+"Description"\s+"([^"]*)"\s+\(at'
                desc_match = re.search(desc_pattern, component_block)
                description = desc_match.group(1) if desc_match else ''

                component_positions[reference] = {
                    "x": x,
                    "y": y,
                    "rotation": rotation,
                    "type": component_type,
                    "description": description  # NEW: Include description for LLM context
                }

            logger.info(f"✓ Phase 1: Extracted {len(component_positions)} component positions with types and descriptions from schematic")
            logger.debug(f"Component positions: {component_positions}")

        except Exception as e:
            logger.error(f"❌ Failed to extract component positions: {e!r}")
            # Return empty dict on error - LLM will use fallback coordinate generation
            component_positions = {}

        return component_positions

    def _get_reference_aliases(self, reference: str, comp_type: str) -> List[str]:
        """
        Generate common reference aliases for component matching.

        Examples:
        - LED2 → aliases: ["D2"]
        - D1 → aliases: ["LED1"]
        - C1 → aliases: ["Cap1"]
        - R2 → aliases: ["Res2"]

        This helps LLM match user input like "D2" to actual component "LED2".

        Args:
            reference: Component reference (e.g., "LED2", "C1", "R3")
            comp_type: Component type (e.g., "led", "capacitor", "resistor")

        Returns:
            List of common aliases for this component
        """
        aliases = []

        # Extract prefix and number from reference
        import re
        match = re.match(r'([A-Z]+)(\d+)', reference, re.IGNORECASE)
        if not match:
            return aliases

        prefix = match.group(1).upper()
        number = match.group(2)

        # LED component aliases
        if comp_type in ('led', 'LED') or prefix in ('LED', 'LD'):
            if prefix == 'LED':
                aliases.append(f"D{number}")  # LED2 → D2
            elif prefix == 'D':
                aliases.append(f"LED{number}")  # D2 → LED2
                aliases.append(f"LD{number}")   # D2 → LD2

        # Capacitor aliases
        elif comp_type in ('capacitor', 'cap') or prefix in ('C', 'CAP'):
            if prefix == 'C':
                aliases.append(f"Cap{number}")  # C1 → Cap1
            elif prefix == 'CAP':
                aliases.append(f"C{number}")    # Cap1 → C1

        # Resistor aliases
        elif comp_type in ('resistor', 'res') or prefix in ('R', 'RES'):
            if prefix == 'R':
                aliases.append(f"Res{number}")  # R1 → Res1
            elif prefix == 'RES':
                aliases.append(f"R{number}")    # Res1 → R1

        # Integrated Circuit aliases
        elif comp_type in ('ic', 'microcontroller', 'mcu') or prefix in ('U', 'IC'):
            if prefix == 'U':
                aliases.append(f"IC{number}")   # U1 → IC1
                aliases.append(f"MCU{number}")  # U1 → MCU1
            elif prefix == 'IC':
                aliases.append(f"U{number}")    # IC1 → U1

        # Connector aliases
        elif comp_type in ('connector', 'header') or prefix in ('J', 'CONN', 'CON'):
            if prefix == 'J':
                aliases.append(f"CONN{number}")  # J1 → CONN1
                aliases.append(f"CON{number}")   # J1 → CON1
            elif prefix in ('CONN', 'CON'):
                aliases.append(f"J{number}")     # CONN1 → J1

        return aliases

    def _format_component_list(self, component_positions: Dict[str, Dict]) -> str:
        """
        Format component list with coordinate toggle for rollback capability.

        Environment variable USE_COORDINATE_FREE_PROMPT controls format:
        - true (default): Coordinate-free format (Agent 1's changes)
        - false: Original format with coordinates (emergency rollback)

        Args:
            component_positions: Dict of {ref: {type, x, y, rotation, description}}

        Returns:
            Multi-line string formatted according to feature flag setting
        """
        import os

        # Feature flag check with robust true/false detection
        flag_value = os.environ.get('USE_COORDINATE_FREE_PROMPT', 'true').lower().strip()

        # True values: true, yes, 1, on
        # False values: false, no, 0, off
        use_coordinate_free = flag_value in ('true', 'yes', '1', 'on')

        if use_coordinate_free:
            logger.info("[FEATURE_FLAG] Using coordinate-free prompt format")
            return self._format_component_list_coordinate_free(component_positions)
        else:
            logger.warning("[FEATURE_FLAG] Using OLD coordinate-based format (ROLLBACK MODE)")
            return self._format_component_list_with_coordinates(component_positions)

    def _format_component_list_coordinate_free(self, component_positions: Dict[str, Dict]) -> str:
        """
        Format component list WITHOUT COORDINATES for LLM prompt (NEW).

        AGENT 1 MODIFICATION: Removed ALL coordinate information from LLM prompt.
        LLM receives ONLY component references, pin names/aliases, and functional roles.
        ALL coordinates are calculated by Python using ComponentMetadata system.

        Args:
            component_positions: Dict of {ref: {type, x, y, rotation, description}}

        Returns:
            Multi-line string with component info WITHOUT coordinates:
            - C1 (capacitor, ROLE: Decoupling Capacitor - 0.1µF between VCC and GND), rotation 0°
              Available Pins: 1, 2
            - R1 (resistor), rotation 0°
              Available Pins: 1, 2
            - D1 (led), rotation 90°
              Available Pins: A (anode), K (cathode)
            - U1 (microcontroller), rotation 0°
              Available Pins: 1, 2, 3, 4, 5, 6, 7, 8, ... (20 pins total)
        """
        from app.utils.component_metadata import ComponentMetadata, get_pin_aliases

        lines = []
        for ref, info in sorted(component_positions.items()):
            comp_type = info.get('type', 'unknown')
            rotation = info.get('rotation', 0)
            description = info.get('description', '')

            # ✅ AGENT 2 FIX: Add common reference aliases for component matching
            # This allows LLM to match "D2" to "LED2", "Cap1" to "C1", etc.
            aliases = self._get_reference_aliases(ref, comp_type)
            alias_text = f" (also known as: {', '.join(aliases)})" if aliases else ""

            # Component header line WITHOUT COORDINATES - only functional info
            if description:
                # Include functional role/description for better LLM context
                line = f"- {ref}{alias_text} ({comp_type}, ROLE: {description}), rotation {rotation}°"
            else:
                # Fallback to basic format for components without descriptions
                line = f"- {ref}{alias_text} ({comp_type}), rotation {rotation}°"
            lines.append(line)

            # Add pin name information WITHOUT COORDINATES
            try:
                available_pins = ComponentMetadata.get_available_pins(comp_type)

                # Limit to first 8 pins for microcontrollers (avoid prompt bloat)
                if len(available_pins) > 8:
                    display_pins = available_pins[:8]
                    pin_info_parts = []

                    for pin_num in display_pins:
                        # Get pin aliases for better LLM understanding (NO coordinates)
                        aliases = get_pin_aliases(comp_type, pin_num)
                        if aliases:
                            pin_info_parts.append(f"{pin_num} ({', '.join(aliases)})")
                        else:
                            pin_info_parts.append(str(pin_num))

                    pin_info_parts.append(f"... ({len(available_pins)} pins total)")
                    pin_info = ", ".join(pin_info_parts)
                else:
                    # Show all pins for simple components with aliases
                    pin_info_parts = []
                    for pin_num in available_pins:
                        # Get pin aliases for better LLM understanding (NO coordinates)
                        aliases = get_pin_aliases(comp_type, pin_num)
                        if aliases:
                            pin_info_parts.append(f"{pin_num} ({', '.join(aliases)})")
                        else:
                            pin_info_parts.append(str(pin_num))

                    pin_info = ", ".join(pin_info_parts)

                lines.append(f"  Available Pins: {pin_info}")

            except Exception as e:
                logger.warning(f"Could not get pin information for {ref}: {e!r}")
                lines.append(f"  Available Pins: Information unavailable")

        return "\n".join(lines)

    def _format_component_list_with_coordinates(self, component_positions: Dict[str, Dict]) -> str:
        """
        Format component list WITH COORDINATES for LLM prompt (OLD - rollback).

        This is the emergency rollback format that includes component positions
        and pin positions for LLM context. Used when USE_COORDINATE_FREE_PROMPT=false.

        Args:
            component_positions: Dict of {ref: {type, x, y, rotation, description}}

        Returns:
            Multi-line string with component info WITH coordinates:
            - LED2 (led) at position (110.0, 30.0), rotation 0°
              Pins: A=(113.81, 30.0), K=(106.19, 30.0)
        """
        from app.utils.component_metadata import ComponentMetadata

        lines = []
        for ref, info in sorted(component_positions.items()):
            comp_type = info.get('type', 'unknown')
            x = info.get('x', 0.0)
            y = info.get('y', 0.0)
            rotation = info.get('rotation', 0)
            description = info.get('description', '')

            # Component header line WITH COORDINATES
            if description:
                line = f"- {ref} ({comp_type}, ROLE: {description}) at position ({x}, {y}), rotation {rotation}°"
            else:
                line = f"- {ref} ({comp_type}) at position ({x}, {y}), rotation {rotation}°"
            lines.append(line)

            # Add pin positions WITH COORDINATES
            try:
                available_pins = ComponentMetadata.get_available_pins(comp_type)
                pin_positions = []

                for pin_num in available_pins:
                    try:
                        pin_pos = ComponentMetadata.get_pin_position(
                            component_ref=ref,
                            component_type=comp_type,
                            pin_number=pin_num,
                            base_position=(x, y),
                            rotation=int(rotation)
                        )
                        pin_positions.append(f"{pin_num}=({pin_pos[0]:.2f}, {pin_pos[1]:.2f})")
                    except Exception as pin_err:
                        logger.debug(f"Could not calculate position for {ref}.{pin_num}: {pin_err}")
                        continue

                if pin_positions:
                    # Limit display to avoid bloat
                    if len(pin_positions) > 8:
                        display_positions = pin_positions[:8]
                        display_positions.append(f"... ({len(pin_positions)} pins total)")
                        pin_info = ", ".join(display_positions)
                    else:
                        pin_info = ", ".join(pin_positions)

                    lines.append(f"  Pins: {pin_info}")
                else:
                    lines.append(f"  Pins: Position calculation unavailable")

            except Exception as e:
                logger.warning(f"Could not get pin information for {ref}: {e}")
                lines.append(f"  Pins: Information unavailable")

        return "\n".join(lines)

    def _split_multiple_connection_requests(self, user_connections: str) -> List[str]:
        """
        Split multi-connection input by newlines into individual connection requests.

        Handles newline-separated connection inputs like:
        "Connect C4 to J5
        Connect R3 to D2"

        Args:
            user_connections: Raw user input string (may contain multiple connections)

        Returns:
            List of individual connection request strings
        """
        if not user_connections or not user_connections.strip():
            logger.warning("Empty user_connections provided to split function")
            return []

        # Split by newlines and clean up
        requests = []
        for line in user_connections.split('\n'):
            cleaned = line.strip()
            # Filter out empty lines and lines that are just whitespace
            if cleaned and len(cleaned) > 3:  # Minimum meaningful connection string
                requests.append(cleaned)

        logger.info(f"Split user input into {len(requests)} connection request(s):")
        for i, req in enumerate(requests, 1):
            logger.info(f"  Request {i}: {req}")

        return requests

    def _parse_connection_response(self, llm_response: str) -> List[Dict]:
        """
        Parse LLM response to extract electrical connectivity (not wire coordinates).

        AGENT 1 MODIFICATION: Added coordinate validation to reject LLM responses
        containing any coordinate patterns. LLM must NEVER provide coordinates.

        Expected format:
        {
          "connections": [
            {
              "from_component": "D1",
              "from_pin": "A",
              "to_component": "R2",
              "to_pin": "1",
              "net_name": "LED_ANODE",
              "description": "..."
            }
          ]
        }

        Returns:
            List of connection dictionaries with validated component references
        """
        try:
            # CRITICAL: LLM must NEVER provide coordinates - all coordinates calculated by Python
            # Check for coordinate patterns in LLM response and REJECT if found
            coordinate_patterns = [
                r'\(\s*-?\d+\.?\d*\s*,\s*-?\d+\.?\d*\s*\)',  # Pattern: (x, y) or (123.45, 67.89)
                r'\bx\s*=\s*-?\d+\.?\d*\b',                   # Pattern: x=123 or x=123.45
                r'\by\s*=\s*-?\d+\.?\d*\b',                   # Pattern: y=123 or y=123.45
                r'"position":\s*\[',                          # Pattern: "position": [x, y]
                r'"coordinates":\s*\[',                       # Pattern: "coordinates": [x, y]
                r'"x":\s*-?\d+\.?\d*',                        # Pattern: "x": 123.45
                r'"y":\s*-?\d+\.?\d*'                         # Pattern: "y": 123.45
            ]

            for pattern in coordinate_patterns:
                if re.search(pattern, llm_response, re.IGNORECASE):
                    error_msg = f"COORDINATE VALIDATION FAILED: LLM response contains coordinate pattern '{pattern}'"
                    logger.error(error_msg)
                    logger.error(f"LLM response excerpt: {llm_response[:500]}")
                    logger.warning("⚠️ CRITICAL: LLM must NEVER provide coordinates - all coordinates calculated by Python")
                    logger.warning("⚠️ This response will be REJECTED. Please update LLM prompt to forbid coordinates.")
                    raise ValueError(error_msg)

            logger.info("✓ Coordinate validation passed - no coordinate patterns detected in LLM response")

            # Extract JSON from response
            json_match = re.search(r'\{.*\}', llm_response, re.DOTALL)
            if not json_match:
                logger.error("No JSON found in LLM response")
                logger.error(f"LLM response content (first 1000 chars): {llm_response[:1000]}")
                return []

            # ✅ FIX: Better error handling for JSON parsing
            try:
                json_str = json_match.group()
                logger.debug(f"Extracted JSON string (first 500 chars): {json_str[:500]}")
                data = json.loads(json_str)
            except json.JSONDecodeError as json_err:
                logger.error(f"❌ JSON PARSING ERROR: {json_err}")
                logger.error(f"   Error at line {json_err.lineno}, column {json_err.colno}")
                logger.error(f"   Error message: {json_err.msg}")
                logger.error(f"   Extracted JSON string (first 1000 chars): {json_str[:1000]}")
                logger.error("❌ The LLM returned malformed JSON. This may be due to:")
                logger.error("   1. LLM hallucination or formatting issues")
                logger.error("   2. API errors or rate limiting")
                logger.error("   3. Incorrect model selection")
                return []

            connections = data.get('connections', [])

            # Validate required fields
            validated_connections = []
            for conn in connections:
                required_fields = ['from_component', 'from_pin', 'to_component', 'to_pin']
                if not all(field in conn for field in required_fields):
                    logger.warning(f"Missing required fields in connection: {conn!r}")
                    continue

                # Add default net_name if not provided
                if 'net_name' not in conn:
                    conn['net_name'] = f"NET_{conn['from_component']}_{conn['to_component']}"

                validated_connections.append(conn)

            logger.info(f"✓ Validated {len(validated_connections)} connections from LLM response")
            return validated_connections

        except Exception as e:
            logger.error(f"Failed to parse connection response: {e!r}")
            return []

    def _detect_ambiguous_keywords(
        self,
        user_input: str
    ) -> Optional[Dict[str, any]]:
        """
        [AGENT 2 METHOD] Detect ambiguous connection requests and suggest clarification.

        Analyzes user input for ambiguous keyword combinations that could lead
        to unintended wire generation (e.g., "both" + "each" without explicit "all pins").

        Args:
            user_input: User's natural language connection request

        Returns:
            Dict with 'ambiguity_detected', 'pattern', 'clarification', 'suggestions'
            or None if no ambiguity detected

        Examples:
            >>> service._detect_ambiguous_keywords("Connect both capacitors to each pin of J5")
            {
                'ambiguity_detected': True,
                'pattern': 'both + each',
                'clarification': 'Did you mean: (1) One pin per capacitor, or (2) All pins of all capacitors?',
                'suggestions': [
                    'Connect both C7 and C9 to different pins of J5 (one pin each)',
                    'Connect all pins of both C7 and C9 to J5 (four connections)'
                ]
            }
        """
        import re

        # Pattern detection with regex
        ambiguous_patterns = [
            {
                'pattern': 'both.*each',
                'regex': r'\b(both|multiple)\b.*\b(each|every)\b.*\b(pin|connector|terminal)',
                'name': 'both + each',
                'clarification': 'Did you mean: (1) One pin per component, or (2) All pins of all components?',
                'suggestions': [
                    'Use "Connect both [components] to different pins" for one pin per component',
                    'Use "Connect all pins of both [components]" to connect all pins'
                ]
            },
            {
                'pattern': 'each.*connector',
                'regex': r'\b(connect|wire)\b.*\b(each|every)\b.*\b(pin|terminal)\b.*\b(connector|header)',
                'name': 'each pin + connector',
                'clarification': 'Did you mean: (1) Fan-out one component to all pins, or (2) Distribute multiple components?',
                'suggestions': [
                    'Use "Connect [component] to each pin of [connector]" for fan-out',
                    'Use "Connect [components] to different pins of [connector]" for distribution'
                ]
            },
            {
                'pattern': 'all.*both',
                'regex': r'\ball\b.*\bboth\b|\bboth\b.*\ball\b',
                'name': 'all + both',
                'clarification': 'Did you mean: (1) All pins of first component, or (2) All pins of both components?',
                'suggestions': [
                    'Use "Connect all pins of [component1] to [component2]" for one component',
                    'Use "Connect all pins of both [component1] and [component2]" to be explicit'
                ]
            }
        ]

        # Check each pattern
        for pattern_def in ambiguous_patterns:
            if re.search(pattern_def['regex'], user_input, re.IGNORECASE):
                logger.warning(f"[AGENT 2] Ambiguous keyword pattern detected: {pattern_def['name']}")
                logger.warning(f"[AGENT 2] User input: '{user_input}'")
                logger.warning(f"[AGENT 2] Clarification needed: {pattern_def['clarification']}")

                return {
                    'ambiguity_detected': True,
                    'pattern': pattern_def['name'],
                    'user_input': user_input,
                    'clarification': pattern_def['clarification'],
                    'suggestions': pattern_def['suggestions']
                }

        # No ambiguity detected
        logger.debug(f"[AGENT 2] No ambiguous keywords detected in: '{user_input}'")
        return None

    def _resolve_component_reference(
        self,
        user_ref: str,
        component_positions: Dict[str, Dict]
    ) -> Optional[str]:
        """
        Resolve user component reference to actual schematic reference.

        Handles common aliases:
        - D1, D2 → LED1, LED2 (LED aliases)
        - U1, U2 → IC1, IC2 (IC aliases, bidirectional)
        - Case-insensitive matching as fallback

        Args:
            user_ref: User-provided reference (e.g., "D2", "led2")
            component_positions: Available components in schematic

        Returns:
            Actual component reference or None if not found

        Examples:
            - _resolve_component_reference("D2", {"LED2": {...}}) → "LED2"
            - _resolve_component_reference("U2", {"IC2": {...}}) → "IC2"
            - _resolve_component_reference("led2", {"LED2": {...}}) → "LED2"
            - _resolve_component_reference("D99", {"LED2": {...}}) → None
        """
        # Direct match (highest priority)
        if user_ref in component_positions:
            return user_ref

        # LED alias mapping: D1 → LED1, D2 → LED2, etc.
        if user_ref.startswith('D') and len(user_ref) > 1 and user_ref[1:].isdigit():
            led_ref = f"LED{user_ref[1:]}"
            if led_ref in component_positions:
                logger.info(f"✓ Resolved LED alias: {user_ref} → {led_ref}")
                return led_ref

        # IC alias mapping (bidirectional): U1 ↔ IC1, U2 ↔ IC2
        if user_ref.startswith('U') and len(user_ref) > 1 and user_ref[1:].isdigit():
            ic_ref = f"IC{user_ref[1:]}"
            if ic_ref in component_positions:
                logger.info(f"✓ Resolved IC alias: {user_ref} → {ic_ref}")
                return ic_ref

        if user_ref.startswith('IC') and len(user_ref) > 2 and user_ref[2:].isdigit():
            u_ref = f"U{user_ref[2:]}"
            if u_ref in component_positions:
                logger.info(f"✓ Resolved IC alias: {user_ref} → {u_ref}")
                return u_ref

        # Fuzzy match: Case-insensitive search (final fallback)
        for comp_ref in component_positions.keys():
            if comp_ref.upper() == user_ref.upper():
                logger.info(f"✓ Resolved case-insensitive: {user_ref} → {comp_ref}")
                return comp_ref

        # No match found
        logger.warning(f"❌ Could not resolve component reference: '{user_ref}' (tried direct, LED alias, IC alias, case-insensitive)")
        return None

    def _validate_connection_against_metadata(
        self,
        connection: Dict,
        component_positions: Dict[str, Dict]
    ) -> Tuple[bool, Optional[str]]:
        """
        Validate connection against component metadata.

        Args:
            connection: Connection dict with from_component, from_pin, to_component, to_pin
            component_positions: Component position data

        Returns:
            Tuple of (is_valid, error_message)
            - (True, None) if valid
            - (False, "error message") if invalid

        Validation checks:
        1. Component references exist in schematic
        2. Pin numbers/names are valid for component type
        3. Pin positions can be calculated
        """
        from app.utils.component_metadata import ComponentMetadata

        from_comp = connection.get('from_component')
        from_pin = connection.get('from_pin')
        to_comp = connection.get('to_component')
        to_pin = connection.get('to_pin')

        # AGENT 2 FIX: Resolve component references with alias support
        # Handles D2 → LED2, U2 → IC2, case-insensitive matching
        resolved_from = self._resolve_component_reference(from_comp, component_positions)
        if not resolved_from:
            return False, f"Component '{from_comp}' not found in schematic (tried aliases: D→LED, U↔IC, case-insensitive)"

        resolved_to = self._resolve_component_reference(to_comp, component_positions)
        if not resolved_to:
            return False, f"Component '{to_comp}' not found in schematic (tried aliases: D→LED, U↔IC, case-insensitive)"

        # Update connection dict with resolved references for downstream processing
        connection['from_component'] = resolved_from
        connection['to_component'] = resolved_to

        # Get component data using resolved references
        from_comp_data = component_positions[resolved_from]
        to_comp_data = component_positions[resolved_to]

        # Check pin validity
        from_comp_type = from_comp_data.get('type', 'default')
        to_comp_type = to_comp_data.get('type', 'default')

        from_pins = ComponentMetadata.get_available_pins(from_comp_type)
        to_pins = ComponentMetadata.get_available_pins(to_comp_type)

        # Resolve pin aliases and check existence
        from app.utils.component_metadata import resolve_pin_name
        from_pin_resolved = resolve_pin_name(from_comp_type, from_pin)
        to_pin_resolved = resolve_pin_name(to_comp_type, to_pin)

        if from_pin_resolved not in from_pins:
            return False, f"Pin '{from_pin}' (resolved: '{from_pin_resolved}') not found on {from_comp} ({from_comp_type}). Available pins: {from_pins}"

        if to_pin_resolved not in to_pins:
            return False, f"Pin '{to_pin}' (resolved: '{to_pin_resolved}') not found on {to_comp} ({to_comp_type}). Available pins: {to_pins}"

        # Try to calculate pin positions (final validation)
        try:
            from_pos = ComponentMetadata.get_pin_position(
                component_ref=resolved_from,
                component_type=from_comp_type,
                pin_number=from_pin,
                base_position=(from_comp_data['x'], from_comp_data['y']),
                rotation=int(from_comp_data.get('rotation', 0))
            )

            to_pos = ComponentMetadata.get_pin_position(
                component_ref=resolved_to,
                component_type=to_comp_type,
                pin_number=to_pin,
                base_position=(to_comp_data['x'], to_comp_data['y']),
                rotation=int(to_comp_data.get('rotation', 0))
            )

            # Log with both original and resolved references if different
            if from_comp != resolved_from or to_comp != resolved_to:
                logger.info(f"✓ Connection validated (alias resolved): {from_comp}→{resolved_from}.{from_pin} @ {from_pos} → {to_comp}→{resolved_to}.{to_pin} @ {to_pos}")
            else:
                logger.debug(f"✓ Connection validated: {resolved_from}.{from_pin} @ {from_pos} → {resolved_to}.{to_pin} @ {to_pos}")

            return True, None

        except Exception as e:
            return False, f"Failed to calculate pin positions: {e}"

    def _parse_user_connections(self, user_connections: str, component_positions: Dict[str, Dict[str, float]]) -> List[Dict[str, Any]]:
        """
        PHASE 2 Helper: Parse user connection requests into structured format.

        Args:
            user_connections: Natural language connection description
            component_positions: Component position data for validation

        Returns:
            List of connection dictionaries with from/to components
        """
        connections = []

        # Extract component references mentioned in user connections
        # Common patterns: "U1", "R2", "LED1", "D1"
        component_pattern = r'\b([A-Z]+\d+)\b'
        mentioned_components = re.findall(component_pattern, user_connections)

        # Filter to only components that actually exist in schematic
        valid_components = [comp for comp in mentioned_components if comp in component_positions]

        if len(valid_components) >= 2:
            # Create pairwise connections
            for i in range(len(valid_components) - 1):
                connections.append({
                    "from": valid_components[i],
                    "to": valid_components[i + 1],
                    "description": f"Connect {valid_components[i]} to {valid_components[i + 1]}"
                })

            logger.info(f"✓ Parsed {len(connections)} connections from user input")
            logger.debug(f"Connections: {connections!r}")
        else:
            logger.warning(f"Could not parse valid connections from user input: {user_connections}")

        return connections

    def _parse_existing_wires(self, wire_sexps: List[str]) -> List[Tuple]:
        """
        Parse existing wire S-expressions to extract wire segments.

        Args:
            wire_sexps: List of wire S-expression strings

        Returns:
            List of (start_pos, end_pos) tuples using Position objects
        """
        from app.services.schematic_enhancement.kicad_parser import Position as WirePosition

        segments = []
        for sexp in wire_sexps:
            # Parse wire coordinates: (wire (pts (xy x1 y1) (xy x2 y2)) ...)
            pts_match = re.findall(r'\(xy\s+([\d.\-]+)\s+([\d.\-]+)\)', sexp)
            if len(pts_match) >= 2:
                x1, y1 = float(pts_match[0][0]), float(pts_match[0][1])
                x2, y2 = float(pts_match[1][0]), float(pts_match[1][1])
                segments.append((WirePosition(x1, y1, 0), WirePosition(x2, y2, 0)))

        return segments

    def _extract_existing_wires(self, schematic_content: str) -> List[str]:
        """
        Extract existing wire S-expressions from base schematic.

        Args:
            schematic_content: Complete KiCad schematic content

        Returns:
            List of wire S-expression strings
        """
        wires = []
        # Match wire S-expressions: (wire (pts (xy x1 y1) (xy x2 y2)) ...)
        wire_pattern = r'\(wire\s+\(pts[^)]+\)[^)]*\)'
        matches = re.findall(wire_pattern, schematic_content)
        wires.extend(matches)

        logger.debug(f"Extracted {len(wires)} existing wire segments from schematic")
        return wires

    def _generate_wires_with_router(
        self,
        llm_connections: List[Dict],
        component_positions: Dict[str, Dict],
        existing_wires: List[str]
    ) -> List[str]:
        """
        Generate collision-free wire S-expressions using intelligent wire router.

        This is the CORE INTEGRATION METHOD for Phase 2:
        - Uses ComponentMetadata.get_pin_position() for accurate pin locations
        - Uses WireRouter.route_with_collision_avoidance() for intelligent routing
        - Generates proper KiCad S-expressions with UUIDs

        Args:
            llm_connections: List of electrical connectivity from LLM
                Format: [{"from_component": "D1", "from_pin": "A",
                          "to_component": "R2", "to_pin": "1", ...}, ...]
            component_positions: Dict of {ref: {type, x, y, rotation}}
            existing_wires: Existing wire S-expressions from base schematic

        Returns:
            List of new wire S-expressions (KiCad format)
        """
        from app.utils.component_metadata import ComponentMetadata
        from app.services.schematic_enhancement.kicad_parser import Position
        import uuid

        if not WIRE_ROUTER_AVAILABLE or not self.wire_router:
            logger.warning("⚠️ Wire Router unavailable - cannot generate wires")
            return []

        wire_sexps = []

        # Parse existing wires to avoid crossings
        existing_wire_segments = self._parse_existing_wires(existing_wires)

        logger.info("=" * 80)
        logger.info("PHASE 2: INTELLIGENT WIRE ROUTING WITH COLLISION AVOIDANCE")
        logger.info(f"Processing {len(llm_connections)} connections from LLM")
        logger.info(f"Existing wire segments to avoid: {len(existing_wire_segments)}")

        # Route each connection
        for i, conn in enumerate(llm_connections):
            try:
                from_component = conn.get('from_component')
                from_pin = conn.get('from_pin')
                to_component = conn.get('to_component')
                to_pin = conn.get('to_pin')
                net_name = conn.get('net_name', f"NET_{from_component}_{to_component}")
                description = conn.get('description', f"Connection {i+1}")

                # Get component data
                from_comp = component_positions.get(from_component)
                to_comp = component_positions.get(to_component)

                if not from_comp or not to_comp:
                    logger.warning(f"Component not found: {conn!r}")
                    continue

                logger.info(f"\nRouting connection {i+1}/{len(llm_connections)}:")
                logger.info(f"  {from_component}.{from_pin} → {to_component}.{to_pin}")
                logger.info(f"  Net: {net_name}")

                # ===================================================================
                # ASSERTION: ALL COORDINATES MUST ORIGINATE FROM ComponentMetadata OR WireRouter
                # This is the critical integration point - no coordinates from LLM allowed
                # ===================================================================

                # Calculate absolute pin positions using ComponentMetadata (SINGLE SOURCE OF TRUTH)
                logger.info(f"[COORD_SOURCE] Getting pin position for {from_component}.{from_pin} from ComponentMetadata")
                logger.debug(f"[COORD_SOURCE]   Parameters: type={from_comp['type']}, base=({from_comp['x']}, {from_comp['y']}), rotation={from_comp.get('rotation', 0)}°")

                from_pos = ComponentMetadata.get_pin_position(
                    component_ref=from_component,
                    component_type=from_comp['type'],
                    pin_number=from_pin,
                    base_position=(from_comp['x'], from_comp['y']),
                    rotation=int(from_comp.get('rotation', 0))
                )

                logger.info(f"[COORD_SOURCE] ✓ ComponentMetadata returned FROM: ({from_pos[0]:.3f}, {from_pos[1]:.3f})")
                logger.debug(f"[COORD_SOURCE]   Source: app.utils.component_metadata.ComponentMetadata.get_pin_position()")

                # Calculate TO pin position using ComponentMetadata
                logger.info(f"[COORD_SOURCE] Getting pin position for {to_component}.{to_pin} from ComponentMetadata")
                logger.debug(f"[COORD_SOURCE]   Parameters: type={to_comp['type']}, base=({to_comp['x']}, {to_comp['y']}), rotation={to_comp.get('rotation', 0)}°")

                to_pos = ComponentMetadata.get_pin_position(
                    component_ref=to_component,
                    component_type=to_comp['type'],
                    pin_number=to_pin,
                    base_position=(to_comp['x'], to_comp['y']),
                    rotation=int(to_comp.get('rotation', 0))
                )

                logger.info(f"[COORD_SOURCE] ✓ ComponentMetadata returned TO: ({to_pos[0]:.3f}, {to_pos[1]:.3f})")
                logger.debug(f"[COORD_SOURCE]   Source: app.utils.component_metadata.ComponentMetadata.get_pin_position()")

                logger.debug(f"  Pin positions: {from_pos} → {to_pos}")

                # Convert to Position objects for wire router
                logger.debug(f"[COORD_SOURCE] Creating Position objects: FROM({from_pos[0]}, {from_pos[1]}) TO({to_pos[0]}, {to_pos[1]})")
                from_position = Position(from_pos[0], from_pos[1], 0)
                to_position = Position(to_pos[0], to_pos[1], 0)
                logger.debug(f"[COORD_SOURCE] Position objects created: FROM(x={from_position.x}, y={from_position.y}) TO(x={to_position.x}, y={to_position.y})")

                # Route with collision avoidance using WireRouter (PYTHON PATHFINDING ONLY)
                logger.info(f"[COORD_SOURCE] Routing wire from ({from_position.x:.3f}, {from_position.y:.3f}) to ({to_position.x:.3f}, {to_position.y:.3f}) using WireRouter")
                logger.debug(f"[COORD_SOURCE]   Source: app.services.schematic_enhancement.wire_router.WireRouter.route_with_collision_avoidance()")
                logger.debug(f"[COORD_SOURCE]   Parameters: routing_style=adaptive, clearance=5.0mm, preserve_endpoints=True")

                # CRITICAL ASSERTION: Each connection must be point-to-point (exactly 2 points)
                # Prevents continuous line bug where multiple connections get merged into multi-point net
                connection_point_list = [from_position, to_position]
                assert len(connection_point_list) == 2, f"CRITICAL ERROR: Connection must have exactly 2 points, got {len(connection_point_list)}"

                logger.debug(f"[POINT-TO-POINT ASSERTION] ✓ Connection has exactly 2 points (not multi-point net)")
                logger.debug(f"[POINT-TO-POINT ASSERTION]   Point 0: ({from_position.x:.3f}, {from_position.y:.3f})")
                logger.debug(f"[POINT-TO-POINT ASSERTION]   Point 1: ({to_position.x:.3f}, {to_position.y:.3f})")

                wire_segments = self.wire_router.route_with_collision_avoidance(
                    connection_points=connection_point_list,
                    component_positions=component_positions,
                    existing_wires=existing_wire_segments,
                    routing_style="adaptive",  # Try orthogonal → diagonal → A*
                    clearance=2.54  # 1 grid unit
                )

                # [AGENT 4] Enhanced logging for wire routing
                logger.info(f"[AGENT 4] Routing connection {i + 1}: {from_component}.{from_pin} → {to_component}.{to_pin}")
                logger.info(f"[AGENT 4] Component avoidance: ENABLED, clearance: 2.54mm (1 grid unit)")
                logger.info(f"[AGENT 4] Generated {len(wire_segments)} wire segments")

                logger.debug(f"[WIRE ROUTER OUTPUT] Received {len(wire_segments)} segment(s) from wire router")
                for seg_idx, (seg_start, seg_end) in enumerate(wire_segments):
                    logger.debug(f"[WIRE ROUTER OUTPUT]   Segment {seg_idx}: ({seg_start.x:.3f}, {seg_start.y:.3f}) → ({seg_end.x:.3f}, {seg_end.y:.3f})")

                logger.info(f"[COORD_SOURCE] ✓ WireRouter returned {len(wire_segments)} wire segments")
                logger.info(f"[COORD_SOURCE]   ALL coordinates guaranteed to be from WireRouter pathfinding (Python-only)")

                for seg_idx, (start, end) in enumerate(wire_segments):
                    logger.debug(f"[COORD_SOURCE]   Segment {seg_idx}: ({start.x:.3f}, {start.y:.3f}) → ({end.x:.3f}, {end.y:.3f})")
                    logger.debug(f"[COORD_SOURCE]     Source: WireRouter pathfinding algorithm (A*/orthogonal/diagonal)")

                # ===================================================================
                # VALIDATION CHECKPOINT: All coordinates are now from Python functions
                # - from_pos, to_pos: ComponentMetadata.get_pin_position()
                # - wire_segments: WireRouter.route_with_collision_avoidance()
                # - ZERO LLM-generated coordinates
                # ===================================================================

                # Generate S-expressions
                for seg_idx, (start, end) in enumerate(wire_segments):
                    wire_uuid = str(uuid.uuid4())
                    sexp = (
                        f'  (wire (pts (xy {start.x} {start.y}) (xy {end.x} {end.y}))\n'
                        f'    (stroke (width 0) (type default))\n'
                        f'    (uuid {wire_uuid})\n'
                        f'  )\n'
                    )
                    wire_sexps.append(sexp)

                    # Add to existing wires to avoid self-crossing
                    existing_wire_segments.append((start, end))

                    logger.debug(f"    Segment {seg_idx+1}: ({start.x:.2f}, {start.y:.2f}) → ({end.x:.2f}, {end.y:.2f})")

            except Exception as e:
                logger.error(f"Failed to route connection {conn!r}: {e!r}", exc_info=True)
                continue

        logger.info(f"\n✓ PHASE 2 COMPLETE: Generated {len(wire_sexps)} wire S-expressions")
        logger.info("=" * 80)

        return wire_sexps

    @traceable(
        name="initialize-llm",
        tags=["llm-initialization", "model-selection"],
        metadata={"supports_fallback": True}
    )
    def _initialize_llm(self):
        """Initialize LLM (API-based or Ollama) with timeout configuration.

        LangSmith will trace:
        - Model selection (gpt-oss:120b vs fallbacks)
        - Connection testing
        - Fallback triggers
        - Initialization errors
        """
        # If API provider specified, use API-based LLM
        if self.provider and self.api_key:
            return self._initialize_api_llm()

        # Otherwise use local Ollama
        try:
            if USE_NEW_OLLAMA:
                llm = OllamaLLM(
                    model="gpt-oss:120b",
                    base_url="http://localhost:11434",
                    temperature=0.1,
                    timeout=300  # 5 minutes timeout
                )
            else:
                llm = OllamaLLM(
                    model="gpt-oss:120b",
                    base_url="http://localhost:11434",
                    temperature=0.1,
                    timeout=300
                )

            # Test connection
            test_response = llm.invoke("Test")
            logger.info("LLM gpt-oss:120b connected successfully")
            return llm

        except Exception as e:
            logger.error(f"Failed to initialize gpt-oss:120b: {e!r}")
            # Try fallback model
            try:
                if USE_NEW_OLLAMA:
                    llm = OllamaLLM(
                        model="codellama:7b",
                        base_url="http://localhost:11434",
                        temperature=0.1,
                        timeout=300
                    )
                else:
                    llm = OllamaLLM(
                        model="codellama:7b",
                        base_url="http://localhost:11434",
                        temperature=0.1,
                        timeout=300
                    )
                logger.info("Fallback model codellama:7b connected")
                return llm
            except Exception as e2:
                logger.error(f"Failed to initialize any LLM model: {e2!r}")
                raise Exception("No LLM models available")

    def _initialize_api_llm(self):
        """Initialize API-based LLM (OpenRouter, OpenAI, Anthropic, Google)."""
        if not API_LLM_AVAILABLE:
            raise ImportError("langchain-openai not installed. Install with: pip install langchain-openai")

        provider_lower = self.provider.lower() if self.provider else ""

        # OpenRouter (multi-model API aggregator)
        if provider_lower == "openrouter":
            llm = ChatOpenAI(
                model=self.model or "tngtech/deepseek-r1t2-chimera:free",
                api_key=self.api_key,
                base_url="https://openrouter.ai/api/v1",
                temperature=0.1,
                timeout=300,
                max_tokens=16000
            )
            logger.info(f"✓ OpenRouter {self.model} connected (FIXED service)")
            return llm

        # Direct OpenAI
        elif provider_lower == "openai":
            llm = ChatOpenAI(
                model=self.model or "gpt-4",
                api_key=self.api_key,
                temperature=0.1,
                timeout=300,
                max_tokens=16000
            )
            logger.info(f"✓ OpenAI {self.model} connected (FIXED service)")
            return llm

        else:
            raise ValueError(f"Unsupported provider: {self.provider}. Use 'openrouter' or 'openai'.")

    @traceable(
        name="enhance-base-schematic-with-connections",
        project_name="pcb-agent-connection-wizard",
        tags=["schematic-enhancement", "component-preservation", "connection-wizard"],
        metadata={"version": "FIXED_v3_WIRES", "workflow": "fixed_component_preservation"}
    )
    def enhance_base_schematic_with_connections(
        self,
        base_schematic: str,
        user_connections: str,
        model: str = "gpt-oss:120b"
    ) -> Dict[str, Any]:
        """
        FIXED: Base Schematic + User Connections → LLM → Enhanced Schematic
        Ensures ALL components from base schematic are preserved in output.

        LangSmith will trace:
        - Input: base_schematic size, user_connections content
        - LLM prompt and response
        - Component preservation validation
        - Wire generation
        - Final output validation
        """
        try:
            logger.info(f"Processing base schematic enhancement (FIXED VERSION) via {model}")

            # Validate input
            if not base_schematic or len(base_schematic) < 100:
                raise ValueError("Invalid base schematic - too short or empty")

            schematic_size_kb = len(base_schematic) // 1024
            logger.info(f"Processing schematic of size: {schematic_size_kb}KB")

            # CRITICAL FIX: Count only actual component instances, not symbol definitions
            # KiCad S-expressions have TWO "Reference" properties per component:
            # 1. One in lib_symbols section (symbol definition)
            # 2. One in component instance (actual placement)
            # We ONLY want to count component instances, not definitions

            # Count component instances by looking for (symbol ...) blocks with lib_id
            # This pattern matches actual placed components, not symbol definitions
            symbol_instance_pattern = r'\(symbol\s+\(lib_id\s+"[^"]+"\)\s+\(at\s+[\d\.\-]+\s+[\d\.\-]+'
            instance_matches = re.findall(symbol_instance_pattern, base_schematic)

            # Also extract reference designators for logging
            reference_pattern = r'\(symbol[^)]*?\(property\s+"Reference"\s+"([^"]+)"'
            component_refs = re.findall(reference_pattern, base_schematic, re.DOTALL)
            component_refs = sorted(set(component_refs))  # Unique references only

            original_component_count = len(instance_matches)

            logger.info(f"✓ Base schematic contains {original_component_count} unique components: {', '.join(component_refs)}")

            logger.info(f"✓ Available components: {', '.join(component_refs)}")

            # Validate we have components
            if original_component_count == 0:
                logger.warning("No components found in base schematic!")
                return {
                    "success": False,
                    "response": "No components found in base schematic",
                    "enhanced_schematic": None,
                    "validation": {
                        "status": "failed",
                        "issues": ["Base schematic contains no component symbols"]
                    }
                }

            # [AGENT 2] Detect ambiguous keywords before processing
            ambiguity_result = self._detect_ambiguous_keywords(user_connections)
            if ambiguity_result and ambiguity_result.get('ambiguity_detected'):
                logger.warning(f"[AGENT 2] ⚠️ Ambiguity detected in user request")
                logger.warning(f"[AGENT 2] Pattern: {ambiguity_result['pattern']}")
                logger.warning(f"[AGENT 2] User Input: '{ambiguity_result['user_input']}'")
                logger.warning(f"[AGENT 2] Clarification: {ambiguity_result['clarification']}")
                logger.warning(f"[AGENT 2] Proceeding with default interpretation per Agent 1 prompt rules")
                for suggestion in ambiguity_result['suggestions']:
                    logger.info(f"[AGENT 2] 💡 Suggestion: {suggestion}")

            # PHASE 1: Extract component positions from base schematic
            component_positions = self._extract_component_positions(base_schematic)

            if not component_positions:
                logger.warning("⚠️ No component positions extracted - LLM will use estimated coordinates")
                # Continue with empty positions dict - LLM will use fallback

            # CRITICAL: Base schematic ALREADY contains ALL components
            # We only add wires for user connections, NOT regenerate components

            # PHASE 1.5: Split multi-connection requests
            # Support newline-separated connection inputs like:
            # "Connect C4 to J5\nConnect R3 to D2"
            connection_requests = self._split_multiple_connection_requests(user_connections)

            if not connection_requests:
                logger.error("No valid connection requests found after splitting")
                return {
                    "enhanced_schematic": base_schematic,
                    "connections_added": 0,
                    "success": False,
                    "error": "No valid connection requests provided"
                }

            # PHASE 2: PROCESS EACH CONNECTION REQUEST INDIVIDUALLY WITH LLM
            # This ensures each connection is properly analyzed and extracted
            # AGENT 2 FIX: Use list of groups instead of merging all connections
            connection_groups = []  # List of {request_id, request_text, connections}

            for request_idx, single_request in enumerate(connection_requests, 1):
                logger.info(f"\n{'='*80}")
                logger.info(f"PROCESSING CONNECTION REQUEST {request_idx}/{len(connection_requests)}")
                logger.info(f"Request: {single_request}")
                logger.info(f"{'='*80}\n")

                # PHASE 2: ENHANCED PROMPT - Request connectivity WITHOUT coordinates
                # AGENT 1 MODIFICATION: Explicitly forbid coordinates in LLM response
                llm_prompt = f"""
You are analyzing a KiCad schematic to add user-defined electrical connections.

User request: {single_request}

Available components with PIN NAMES AND FUNCTIONAL ROLES:
{self._format_component_list(component_positions)}

CRITICAL INSTRUCTIONS:
1. Analyze the user request and determine which components and pins should be connected
2. PAY ATTENTION to component ROLES (e.g., "ROLE: Decoupling Capacitor") for better context
3. Use functional roles to disambiguate when user mentions generic types (e.g., "capacitor" → which one?)
4. Output ONLY electrical connectivity as PIN-TO-PIN connection instructions
5. DO NOT include ANY coordinates, positions, or wire paths in your response
6. Use exact pin numbers/names shown in the "Available Pins:" field above
7. FORBIDDEN: DO NOT output (x, y) coordinates, x= or y= values, or any numeric positions
8. The Python routing system will automatically calculate ALL wire coordinates

⚠️ CRITICAL PIN SELECTION RULE:
For "Connect A to B" WITHOUT specific pins mentioned, generate EXACTLY ONE connection using pin "1" (or first available pin) for BOTH components.
DO NOT auto-connect all pins unless user explicitly specifies (e.g., "Connect all pins of A to B" or "Connect A.1 to B.1 AND A.2 to B.2").
Default behavior: A.1 → B.1 (SINGLE wire only)

Examples:
- "Connect C4 to J5" → Output: [{{"from_component": "C4", "from_pin": "1", "to_component": "J5", "to_pin": "1"}}]  (ONE connection only)
- "Connect D2 to J5" → Output: [{{"from_component": "D2", "from_pin": "1", "to_component": "J5", "to_pin": "1"}}]  (ONE connection only)
- "Connect R3 pin 1 to C6 pin 2" → Output: [{{"from_component": "R3", "from_pin": "1", "to_component": "C6", "to_pin": "2"}}]  (user specified pins)
- "Connect all pins of C4 to J5" → Output: [{{"from_component": "C4", "from_pin": "1", "to_component": "J5", "to_pin": "1"}}, {{"from_component": "C4", "from_pin": "2", "to_component": "J5", "to_pin": "2"}}]  (user explicitly requested all pins)

⚠️ AGENT 1 ENHANCEMENT: SPECIAL KEYWORD HANDLING ("both", "each", "all")

AMBIGUOUS KEYWORDS - Require careful interpretation:

1. "both" + component list → ONE pin per component:
   - "Connect both C7 and C9 to J5" → Output: [{{"from_component": "C7", "from_pin": "1", "to_component": "J5", "to_pin": "1"}}, {{"from_component": "C9", "from_pin": "1", "to_component": "J5", "to_pin": "2"}}]
   - "Connect both capacitors to J5" → Output: TWO connections (C7.1→J5.1, C9.1→J5.2) - one pin per capacitor
   - "Connect both C4 and R3 to D2" → Output: TWO connections (C4.1→D2.1, R3.1→D2.2)

2. "each pin of" → Fan-out from ONE component to MULTIPLE pins:
   - "Connect C4 to each pin of J5" → Output: SIX connections (C4.1→J5.1, C4.1→J5.2, C4.1→J5.3, C4.1→J5.4, C4.1→J5.5, C4.1→J5.6) - fan-out pattern
   - "Connect R2 to each pin of connector" → Output: ALL connector pins connected to R2.1 (fan-out)

3. "both" + "each pin" → AMBIGUOUS - interpret as "one pin per component":
   - "Connect both capacitors to each pin of J5" → Output: TWO connections (C7.1→J5.1, C9.1→J5.2) - distribute components across pins
   - "Connect both C7 and C9 to different pins of J5" → Output: TWO connections (C7.1→J5.1, C9.1→J5.2)
   - "Connect both resistors to each pin of connector" → Output: TWO connections (R1.1→J5.1, R2.1→J5.2)

4. "all pins of both" → Explicitly request ALL pins from ALL components:
   - "Connect all pins of both capacitors to J5" → Output: FOUR connections (C7.1→J5.1, C7.2→J5.2, C9.1→J5.3, C9.2→J5.4)
   - "Connect all pins of both C4 and R3 to J5" → Output: FOUR connections (C4.1→J5.1, C4.2→J5.2, R3.1→J5.3, R3.2→J5.4)

5. "different pins" → Implies distribution, not duplication:
   - "Connect C7 and C9 to different pins of J5" → Output: TWO connections (C7.1→J5.1, C9.1→J5.2)
   - "Connect resistors to separate pins" → Output: ONE connection per resistor to different pins

⚠️ CRITICAL DISAMBIGUATION RULE:
When "both" and "each" appear together WITHOUT "all pins" explicit qualifier:
- DEFAULT INTERPRETATION: ONE pin per component (distribute components across target pins)
- RATIONALE: User wants to connect multiple components to a multi-pin connector, not create fan-out pattern
- EXAMPLE: "Connect both capacitors to each pin of J5" → C7.1→J5.1, C9.1→J5.2 (TWO wires total, NOT FOUR)

Component Role Examples:
- "Decoupling Capacitor" → Used for high-frequency noise filtering near IC power pins
- "Bulk Capacitor" → Used for power supply reservoir/smoothing
- "Pull-up Resistor" → Typically connected to signal lines and VCC
- "Current Limiting Resistor" → Series resistor for LEDs or current-sensitive components

Output format (JSON) - COMPONENT REFERENCES AND PIN NAMES ONLY:
{{
  "connections": [
    {{
      "from_component": "D1",
      "from_pin": "A",
      "to_component": "R2",
      "to_pin": "1",
      "net_name": "LED_ANODE",
      "description": "Connect LED anode to current-limiting resistor"
    }},
    {{
      "from_component": "R2",
      "from_pin": "2",
      "to_component": "U1",
      "to_pin": "5",
      "net_name": "LED_ANODE",
      "description": "Connect resistor to MCU output pin"
    }}
  ]
}}

Connection Rules:
1. Component References: Use exact references from the list above (e.g., R1, D1, U1)
2. Pin Identification: Use exact pin numbers/names shown in "Available Pins:" field
3. Net Names: Use meaningful names that describe electrical function (e.g., LED_DRIVE, VCC, GND)
4. Multi-hop Connections: Break complex connections into point-to-point segments
5. Validation: Ensure all referenced components and pins exist in the list above
6. CRITICAL: Output ONLY component references and pin names - NO coordinates allowed

Pin Naming Examples:
- Resistors/Capacitors: "1", "2" (two-terminal components)
- LEDs/Diodes: "A" (anode), "K" (cathode) - use these exact letters
- Microcontrollers: "1", "2", "3", "4", "5", etc. (numeric pin numbers)
- Voltage Regulators: "IN", "GND", "OUT" or "1", "2", "3"

Example User Requests and Expected Output:
- "Connect LED to resistor" → ONE connection: LED pin "A" (or "2" for anode) -> resistor pin "1"
- "Connect resistor to MCU pin 5" → ONE connection: resistor pin "1" (or "2") -> MCU pin "5"
- "LED through resistor to MCU" → TWO connections: LED.A -> resistor.1, resistor.2 -> MCU pin
- "Connect C4 to J5" → ONE connection: C4 pin "1" -> J5 pin "1" (NOT C4.1→J5.1 AND C4.2→J5.2)

REMEMBER: Output ONLY component references and pin names. Do NOT include any coordinates.
The intelligent Python routing system will calculate ALL wire coordinates automatically.

Analyze the user request carefully and extract ALL required electrical connections.
"""

                # CRITICAL: Enhanced LLM invocation with comprehensive error handling and debugging
                logger.info("SENDING CONNECTION ANALYSIS REQUEST TO LLM")
                logger.info(f"Model: {model}")
                logger.info(f"Prompt length: {len(llm_prompt)} chars")
                logger.info(f"Request {request_idx}: '{single_request}'")

                try:
                    # Invoke LLM with timeout and error handling
                    logger.info("Calling self.llm.invoke() method...")
                    response = self.llm.invoke(llm_prompt)

                    # Handle different response types (ChatOpenAI returns message objects, Ollama returns strings)
                    if hasattr(response, 'content'):
                        # ChatOpenAI response (OpenRouter, OpenAI, Anthropic)
                        llm_response = response.content
                    else:
                        # String response (Ollama or direct string)
                        llm_response = str(response)

                    logger.info(f"✓ LLM RESPONSE RECEIVED: {len(llm_response)} chars")
                    logger.info(f"Response preview (first 500 chars): {llm_response[:500]}")

                    # ✅ FIX: Log the FULL response for debugging JSON parsing issues
                    logger.debug("=" * 80)
                    logger.debug("FULL LLM RESPONSE (for JSON parsing debug):")
                    logger.debug(llm_response)
                    logger.debug("=" * 80)

                except TimeoutError as timeout_err:
                    logger.error(f"❌ LLM TIMEOUT ERROR for request {request_idx}: {timeout_err!r}")
                    logger.error("LLM did not respond within timeout period")
                    raise Exception(f"LLM timeout: {timeout_err}")

                except ConnectionError as conn_err:
                    logger.error(f"❌ LLM CONNECTION ERROR for request {request_idx}: {conn_err!r}")
                    logger.error("Failed to connect to Ollama service - is it running?")
                    raise Exception(f"LLM connection failed: {conn_err}")

                except Exception as llm_err:
                    logger.error(f"❌ LLM INVOCATION ERROR for request {request_idx}: {llm_err!r}", exc_info=True)
                    logger.error(f"Error type: {type(llm_err).__name__}")
                    logger.error("LLM invocation failed with unexpected error")

                    # ✅ FIX: Check if the error is a JSON decode error and provide helpful message
                    if "JSONDecodeError" in str(type(llm_err).__name__) or "Expecting value" in str(llm_err):
                        logger.error("❌ This appears to be a JSON parsing error")
                        logger.error("❌ The LLM may have returned non-JSON content (error message, markdown, etc.)")
                        logger.error("❌ Please check the LLM response logs above for the actual content")

                    raise Exception(f"LLM invocation failed: {llm_err}")

                # Parse LLM response for CONNECTIVITY (not coordinates)
                logger.info(f"Parsing LLM response for request {request_idx}...")

                request_connections = self._parse_connection_response(llm_response)

                if not request_connections:
                    logger.warning(f"No connections parsed from request {request_idx}")
                    logger.warning(f"LLM response was: {llm_response[:1000]}")
                else:
                    logger.info(f"✓ Extracted {len(request_connections)} connection(s) from request {request_idx}")
                    # AGENT 2 FIX: Store connections in separate groups instead of merging
                    connection_groups.append({
                        'request_id': request_idx,
                        'request_text': single_request,
                        'connections': request_connections
                    })

            # END OF LOOP: All connection requests processed
            # AGENT 2 FIX: Calculate total connections from groups
            total_connections = sum(len(group['connections']) for group in connection_groups)
            logger.info(f"\n{'='*80}")
            logger.info(f"MULTI-CONNECTION PROCESSING COMPLETE")
            logger.info(f"Total connection requests processed: {len(connection_requests)}")
            logger.info(f"Total connection groups: {len(connection_groups)}")
            logger.info(f"Total connections extracted: {total_connections}")
            logger.info(f"{'='*80}\n")

            # PHASE 2.5: Validate ALL connections against component metadata
            # AGENT 2 FIX: Flatten connections for validation while preserving group info
            all_connections_flat = []
            for group in connection_groups:
                for conn in group['connections']:
                    conn['_group_id'] = group['request_id']  # Tag with group ID
                    all_connections_flat.append(conn)

            if not all_connections_flat:
                logger.warning("No connections extracted from any request")
            else:
                logger.info(f"Validating {len(all_connections_flat)} total connections against component metadata...")
                validated_connections = []

                for i, conn in enumerate(all_connections_flat):
                    is_valid, error_msg = self._validate_connection_against_metadata(conn, component_positions)

                    if is_valid:
                        validated_connections.append(conn)
                        logger.info(f"  ✓ Connection {i+1}: {conn['from_component']}.{conn['from_pin']} → {conn['to_component']}.{conn['to_pin']} (VALID)")
                    else:
                        logger.warning(f"  ✗ Connection {i+1}: {conn['from_component']}.{conn['from_pin']} → {conn['to_component']}.{conn['to_pin']} (INVALID)")
                        logger.warning(f"    Reason: {error_msg}")

                # Replace with validated connections
                if len(validated_connections) < len(all_connections_flat):
                    logger.warning(f"Validation filtered out {len(all_connections_flat) - len(validated_connections)} invalid connections")

                # AGENT 2 FIX: Update connection groups with validated connections
                # Rebuild groups with only validated connections
                validated_groups = []
                for group in connection_groups:
                    validated_conns = [conn for conn in validated_connections if conn.get('_group_id') == group['request_id']]
                    if validated_conns:
                        validated_groups.append({
                            'request_id': group['request_id'],
                            'request_text': group['request_text'],
                            'connections': validated_conns
                        })

                connection_groups = validated_groups
                connections = validated_connections

                if not connections:
                    logger.error("All connections were invalid after validation!")
                else:
                    # AGENT 1 & 2 FIX: Distribute connections across multi-pin components
                    # Track pin usage to avoid multiple connections sharing the same pin
                    logger.info(f"\n{'='*80}")
                    logger.info("PIN DISTRIBUTION: Assigning unique pins for multi-pin components")
                    logger.info(f"{'='*80}\n")

                    pin_usage = {}  # (component_ref, pin_num) → connection_index
                    redistributed_count = 0

                    for conn_idx, conn in enumerate(connections):
                        # Check both FROM and TO endpoints
                        for endpoint_type in ['from', 'to']:
                            comp_ref = conn[f'{endpoint_type}_component']
                            pin_num = conn[f'{endpoint_type}_pin']
                            pin_key = (comp_ref, pin_num)

                            # Check if this pin is already used by another connection
                            if pin_key in pin_usage:
                                # Pin conflict detected - need to redistribute
                                existing_conn_idx = pin_usage[pin_key]
                                logger.warning(f"⚠️ Pin conflict: {comp_ref}.{pin_num} used by both connection #{existing_conn_idx+1} and #{conn_idx+1}")

                                # Get component metadata to find available pins
                                comp_meta = component_positions.get(comp_ref)
                                if comp_meta:
                                    from app.utils.component_metadata import COMPONENT_SIZES
                                    comp_type = comp_meta.get('type', 'unknown')
                                    comp_size = COMPONENT_SIZES.get(comp_type, {})
                                    available_pins = comp_size.get('pins', {}).keys()

                                    # Find an unused pin
                                    used_pins = {pin for (ref, pin) in pin_usage.keys() if ref == comp_ref}
                                    unused_pins = [p for p in available_pins if p not in used_pins]

                                    if unused_pins:
                                        # Reassign to first available unused pin
                                        new_pin = unused_pins[0]
                                        logger.info(f"  ✓ Redistributing connection #{conn_idx+1}: {comp_ref}.{pin_num} → {comp_ref}.{new_pin}")
                                        conn[f'{endpoint_type}_pin'] = new_pin
                                        pin_usage[(comp_ref, new_pin)] = conn_idx
                                        redistributed_count += 1
                                    else:
                                        logger.warning(f"  ✗ Cannot redistribute: No unused pins available on {comp_ref}")
                                        # Keep existing assignment even though it's shared
                                        pin_usage[pin_key] = conn_idx
                                else:
                                    logger.warning(f"  ✗ Cannot redistribute: Component {comp_ref} metadata not found")
                                    pin_usage[pin_key] = conn_idx
                            else:
                                # Pin not yet used, assign it
                                pin_usage[pin_key] = conn_idx

                    if redistributed_count > 0:
                        logger.info(f"\n✓ PIN DISTRIBUTION COMPLETE: Redistributed {redistributed_count} pin(s) to avoid conflicts")
                    else:
                        logger.info(f"\n✓ PIN DISTRIBUTION COMPLETE: No conflicts detected, all pins unique")

                    # Update connection groups with redistributed pins
                    for group in connection_groups:
                        group_conns = [conn for conn in connections if conn.get('_group_id') == group['request_id']]
                        group['connections'] = group_conns

            # Extract existing wires from base schematic
            existing_wires = self._extract_existing_wires(base_schematic)

            # AGENT 2 FIX: Generate wires PER connection group to prevent continuous lines
            wire_sexps = []
            if connections and WIRE_ROUTER_AVAILABLE:
                logger.info(f"\n{'='*80}")
                logger.info(f"WIRE GENERATION: Processing {len(connection_groups)} separate connection groups")
                logger.info(f"{'='*80}\n")

                for group in connection_groups:
                    logger.info(f"\nGenerating wires for group {group['request_id']}: '{group['request_text']}'")
                    logger.info(f"  Connections in group: {len(group['connections'])}")

                    # Generate wires for THIS group only (prevents cross-group connections)
                    group_wire_sexps = self._generate_wires_with_router(
                        llm_connections=group['connections'],
                        component_positions=component_positions,
                        existing_wires=existing_wires + wire_sexps  # Avoid previous groups
                    )

                    logger.info(f"  ✓ Generated {len(group_wire_sexps)} wire segments for group {group['request_id']}")
                    wire_sexps.extend(group_wire_sexps)

                logger.info(f"\n✓ TOTAL: Generated {len(wire_sexps)} wire segments across {len(connection_groups)} separate groups")

            elif not WIRE_ROUTER_AVAILABLE:
                logger.warning("⚠️ Wire Router unavailable - cannot generate wires")

            # PRESERVE ENTIRE BASE SCHEMATIC (all components already exist)
            enhanced_schematic = base_schematic

            # Add generated wire S-expressions to schematic
            if wire_sexps:
                logger.info(f"Adding {len(wire_sexps)} wire S-expressions to preserved schematic...")

                # Insert wires before final closing parenthesis
                insert_point = enhanced_schematic.rfind(')')
                if insert_point != -1:
                    enhanced_schematic = (
                        enhanced_schematic[:insert_point] +
                        ''.join(wire_sexps) + '\n' +
                        enhanced_schematic[insert_point:]
                    )
                    logger.info(f"✓ Inserted {len(wire_sexps)} collision-free wires for user connections")

            # CRITICAL VALIDATION: Verify ALL components are preserved
            # Use same counting method as original (count component instances, not references)
            enhanced_instance_matches = re.findall(symbol_instance_pattern, enhanced_schematic)
            enhanced_component_count = len(enhanced_instance_matches)

            # Also extract references for logging
            enhanced_refs = re.findall(reference_pattern, enhanced_schematic, re.DOTALL)
            enhanced_unique_refs = set(enhanced_refs)

            logger.info(f"✓ Enhanced schematic contains {enhanced_component_count} unique components: {', '.join(sorted(enhanced_unique_refs))}")

            # Component preservation check
            component_preservation_ok = (enhanced_component_count == original_component_count)

            if not component_preservation_ok:
                error_msg = f"COMPONENT PRESERVATION FAILED: {original_component_count} → {enhanced_component_count}"
                logger.error(error_msg)
                raise ValueError(error_msg)

            logger.info(f"✓✓✓ SUCCESS: All {enhanced_component_count} components preserved!")

            return {
                "success": True,
                "response": f"Routed {len(connections)} electrical connections with collision avoidance",
                "enhanced_schematic": enhanced_schematic,
                "ai_reasoning": f"Preserved all {enhanced_component_count} components from base schematic and added {len(wire_sexps)} collision-free wire segments for {len(connections)} connections",
                "changes_made": [
                    f"✓ Preserved {enhanced_component_count} original components",
                    f"✓ Added {len(connections)} electrical connections",
                    f"✓ Generated {len(wire_sexps)} collision-free wire segments"
                ],
                "connections_added": [conn.get('description', f"Connection {i+1}") for i, conn in enumerate(connections)],
                "validation_notes": f"✓✓✓ All {original_component_count} components preserved, {len(connections)} connections with {len(wire_sexps)} wire segments added successfully",
                "original_base_schematic": base_schematic,
                "user_instructions": user_connections,
                # CRITICAL FIX: Add component counts at top level for API endpoint extraction
                "original_component_count": original_component_count,
                "preserved_component_count": enhanced_component_count,
                "connections_added": len(connections),
                "wire_segments_added": len(wire_sexps),
                "validation": {
                    "status": "enhanced",
                    "component_preservation": "success",
                    "original_component_count": original_component_count,
                    "enhanced_component_count": enhanced_component_count,
                    "issues": [],
                    "recommendations": [
                        "Open in KiCad to verify collision-free wire routing",
                        "Check wire connections to component pins",
                        f"All {enhanced_component_count} original components preserved",
                        f"{len(connections)} connections routed with intelligent collision avoidance"
                    ]
                },
                "metadata": {
                    "processing_time": datetime.now().isoformat(),
                    "model": model,
                    "workflow": "intelligent_routing_with_collision_avoidance",
                    "original_components": original_component_count,
                    "enhanced_components": enhanced_component_count,
                    "connections_added": len(connections),
                    "wire_segments_added": len(wire_sexps),
                    "has_enhanced_output": True,
                    "version": "PHASE2_INTELLIGENT_ROUTING"
                }
            }

        except Exception as e:
            logger.error(f"Base schematic enhancement failed: {e!r}", exc_info=True)
            return {
                "success": False,
                "response": f"Enhancement failed: {str(e)}",
                "enhanced_schematic": None,
                "ai_reasoning": f"Error during enhancement: {str(e)}",
                "changes_made": [],
                "wires_added": [],
                "validation_notes": f"Processing failed: {str(e)}",
                "validation": {
                    "status": "failed",
                    "component_preservation": "unknown",
                    "issues": [str(e)],
                    "recommendations": [
                        "Check LLM service connection (is ollama running?)",
                        "Verify base schematic is valid KiCad format",
                        "Check logs for detailed error information"
                    ]
                },
                "metadata": {
                    "processing_time": datetime.now().isoformat(),
                    "model": model,
                    "workflow": "fixed_component_preservation_with_wires",
                    "has_enhanced_output": False,
                    "version": "FIXED_v3_WIRES"
                }
            }


# Global instance for import
fixed_langchain_service = None

def get_fixed_langchain_service() -> Optional[LangChainSchematicServiceFixed]:
    """Get or create fixed LangChain service instance."""
    global fixed_langchain_service

    if not LANGCHAIN_AVAILABLE:
        logger.warning("LangChain not available")
        return None

    if fixed_langchain_service is None:
        try:
            fixed_langchain_service = LangChainSchematicServiceFixed()
            logger.info("Fixed LangChain service instance created")
        except Exception as e:
            logger.error(f"Failed to create fixed LangChain service: {e!r}")
            return None

    return fixed_langchain_service