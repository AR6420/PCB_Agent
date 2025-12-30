"""
Interactive Net Editing and Validation API

Provides comprehensive endpoints for real-time schematic editing:
- Net manipulation (CRUD operations)
- Real-time validation and analysis
- Export capabilities
- Session management
"""

from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks, Query
from fastapi.responses import JSONResponse, StreamingResponse
from typing import List, Optional, Dict, Any
import uuid
import json
import io
from datetime import datetime

from app.api.models.net_api_models import *
from app.services.advanced_net_generator import AdvancedNetGenerator
from app.services.hierarchical_nets import HierarchicalNetManager
from app.models.netlist import SchematicNetlist, SchematicNet, Wire, WirePoint, Junction, Component, NetType
from app.services.net_generator import ComponentPosition

# In-memory storage for demo (replace with Redis/database in production)
active_sessions: Dict[str, Dict] = {}
schematic_cache: Dict[str, SchematicNetlist] = {}

router = APIRouter(prefix="/api/v1/nets", tags=["Interactive Nets"])

# Session Management
@router.post("/session/create", response_model=SchematicSession)
async def create_editing_session(
    schematic_name: str = "Untitled",
    user_id: Optional[str] = None
):
    """Create a new interactive editing session"""
    session_id = str(uuid.uuid4())
    schematic_id = str(uuid.uuid4())
    
    # Create empty netlist
    netlist = SchematicNetlist(
        project_name=schematic_name,
        components=[],
        schematic_nets=[],
        title=schematic_name
    )
    
    # Store in cache
    schematic_cache[schematic_id] = netlist
    
    # Create session
    session = SchematicSession(
        session_id=session_id,
        schematic_id=schematic_id,
        user_id=user_id,
        created_at=datetime.utcnow().isoformat(),
        last_modified=datetime.utcnow().isoformat(),
        is_active=True,
        components_count=0,
        nets_count=0,
        modifications_count=0
    )
    
    active_sessions[session_id] = {
        "session": session,
        "modifications": []
    }
    
    return session

@router.get("/session/list", response_model=SessionListResponse)
async def list_active_sessions():
    """List all active editing sessions"""
    sessions = [data["session"] for data in active_sessions.values() if data["session"].is_active]
    return SessionListResponse(
        sessions=sessions,
        total_active=len(sessions)
    )

@router.delete("/session/{session_id}")
async def close_session(session_id: str):
    """Close an editing session"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = active_sessions[session_id]
    session_data["session"].is_active = False
    
    return {"message": "Session closed successfully", "session_id": session_id}

# Net Manipulation APIs

@router.get("/list/{session_id}", response_model=NetListResponse)
async def list_nets(session_id: str):
    """List all nets in current schematic"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = active_sessions[session_id]
    schematic_id = session_data["session"].schematic_id
    netlist = schematic_cache.get(schematic_id)
    
    if not netlist:
        raise HTTPException(status_code=404, detail="Schematic not found")
    
    # Convert nets to response format
    nets = []
    for net in netlist.schematic_nets:
        wires = [
            WireResponse(
                wire_id=wire.wire_id,
                points=[WirePointResponse(x=p.x, y=p.y) for p in wire.points],
                width=wire.width or 0.1,
                layer=0,  # Default layer
                net_name=wire.net_name
            )
            for wire in net.wires
        ]
        
        junctions = [
            JunctionResponse(
                junction_id=junction.junction_id,
                position=WirePointResponse(x=junction.position.x, y=junction.position.y),
                diameter=junction.diameter or 0.254,
                connected_wires=[]  # TODO: Calculate connected wires
            )
            for junction in net.junctions
        ]
        
        net_response = NetResponse(
            net_id=net.net_id,
            name=net.name,
            net_type=net.net_type.value if hasattr(net, 'net_type') else "signal",
            net_class=net.net_class,
            component_pins=net.pins,
            wires=wires,
            junctions=junctions,
            is_power_net=getattr(net, 'is_power_net', False),
            is_ground_net=getattr(net, 'is_ground_net', False),
            routing_priority=getattr(net.routing_constraints, 'priority', 1) if hasattr(net, 'routing_constraints') else 1,
            signal_integrity=None  # TODO: Convert signal integrity to dict
        )
        nets.append(net_response)
    
    # Calculate statistics
    statistics = {
        "power_nets": len([n for n in nets if n.is_power_net]),
        "ground_nets": len([n for n in nets if n.is_ground_net]),
        "signal_nets": len([n for n in nets if not n.is_power_net and not n.is_ground_net]),
        "total_wires": sum(len(n.wires) for n in nets),
        "total_junctions": sum(len(n.junctions) for n in nets)
    }
    
    return NetListResponse(
        schematic_id=schematic_id,
        total_nets=len(nets),
        nets=nets,
        statistics=statistics
    )

@router.post("/add/{session_id}", response_model=NetOperationResponse)
async def add_net_connection(session_id: str, request: NetConnectionRequest):
    """Add custom net connection"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = active_sessions[session_id]
    schematic_id = session_data["session"].schematic_id
    netlist = schematic_cache.get(schematic_id)
    
    if not netlist:
        raise HTTPException(status_code=404, detail="Schematic not found")
    
    try:
        # Create new net
        net_id = str(uuid.uuid4())
        
        # Convert custom routing if provided
        wires = []
        if request.custom_routing:
            for wire_req in request.custom_routing:
                wire = Wire(
                    wire_id=str(uuid.uuid4()),
                    net_name=request.net_name,
                    points=[WirePoint(x=p.x, y=p.y) for p in wire_req.points],
                    width=wire_req.width or 0.1
                )
                wires.append(wire)
        
        # Create net
        new_net = SchematicNet(
            net_id=net_id,
            name=request.net_name,
            wires=wires,
            pins=request.component_pins,
            net_class=request.net_class or "default"
        )
        
        # Add to netlist
        netlist.schematic_nets.append(new_net)
        netlist.all_wires.extend(wires)
        
        # Update session
        session_data["session"].nets_count += 1
        session_data["session"].modifications_count += 1
        session_data["session"].last_modified = datetime.utcnow().isoformat()
        
        # Log modification
        session_data["modifications"].append({
            "action": "add_net",
            "net_id": net_id,
            "net_name": request.net_name,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        return NetOperationResponse(
            success=True,
            message=f"Net '{request.net_name}' added successfully",
            operation_id=str(uuid.uuid4()),
            timestamp=datetime.utcnow().isoformat(),
            affected_nets=[net_id],
            details={"net_name": request.net_name, "pins": len(request.component_pins)}
        )
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to add net: {str(e)}")

@router.put("/modify/{session_id}", response_model=NetOperationResponse)
async def modify_net(session_id: str, request: NetModificationRequest):
    """Modify existing net routing"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = active_sessions[session_id]
    schematic_id = session_data["session"].schematic_id
    netlist = schematic_cache.get(schematic_id)
    
    if not netlist:
        raise HTTPException(status_code=404, detail="Schematic not found")
    
    # Find net to modify
    target_net = None
    for net in netlist.schematic_nets:
        if net.net_id == request.net_id:
            target_net = net
            break
    
    if not target_net:
        raise HTTPException(status_code=404, detail="Net not found")
    
    try:
        # Apply modification based on action
        if request.action == NetModificationAction.ADD_CONNECTION:
            # Add new pin connections
            new_pins = request.parameters.get("pins", [])
            target_net.pins.extend(new_pins)
            
        elif request.action == NetModificationAction.REMOVE_CONNECTION:
            # Remove pin connections
            pins_to_remove = request.parameters.get("pins", [])
            target_net.pins = [p for p in target_net.pins if p not in pins_to_remove]
            
        elif request.action == NetModificationAction.MODIFY_ROUTING:
            # Update wire routing
            new_routing = request.parameters.get("wires", [])
            target_net.wires.clear()
            
            for wire_data in new_routing:
                wire = Wire(
                    wire_id=str(uuid.uuid4()),
                    net_name=target_net.name,
                    points=[WirePoint(x=p["x"], y=p["y"]) for p in wire_data["points"]],
                    width=wire_data.get("width", 0.1)
                )
                target_net.wires.append(wire)
            
        elif request.action == NetModificationAction.CHANGE_NET_CLASS:
            # Change net class
            target_net.net_class = request.parameters.get("net_class", "default")
            
        elif request.action == NetModificationAction.UPDATE_CONSTRAINTS:
            # Update routing constraints
            if hasattr(target_net, 'routing_constraints'):
                constraints = request.parameters.get("constraints", {})
                for key, value in constraints.items():
                    if hasattr(target_net.routing_constraints, key):
                        setattr(target_net.routing_constraints, key, value)
        
        # Update session
        session_data["session"].modifications_count += 1
        session_data["session"].last_modified = datetime.utcnow().isoformat()
        
        # Log modification
        session_data["modifications"].append({
            "action": request.action.value,
            "net_id": request.net_id,
            "parameters": request.parameters,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        return NetOperationResponse(
            success=True,
            message=f"Net modified successfully with action: {request.action.value}",
            operation_id=str(uuid.uuid4()),
            timestamp=datetime.utcnow().isoformat(),
            affected_nets=[request.net_id],
            details={"action": request.action.value}
        )
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to modify net: {str(e)}")

@router.delete("/remove/{session_id}/{net_id}", response_model=NetOperationResponse)
async def remove_net(session_id: str, net_id: str):
    """Remove net connection"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = active_sessions[session_id]
    schematic_id = session_data["session"].schematic_id
    netlist = schematic_cache.get(schematic_id)
    
    if not netlist:
        raise HTTPException(status_code=404, detail="Schematic not found")
    
    # Find and remove net
    target_net = None
    for i, net in enumerate(netlist.schematic_nets):
        if net.net_id == net_id:
            target_net = netlist.schematic_nets.pop(i)
            break
    
    if not target_net:
        raise HTTPException(status_code=404, detail="Net not found")
    
    # Remove associated wires and junctions
    netlist.all_wires = [w for w in netlist.all_wires if w.net_name != target_net.name]
    netlist.all_junctions = [j for j in netlist.all_junctions if j not in target_net.junctions]
    
    # Update session
    session_data["session"].nets_count -= 1
    session_data["session"].modifications_count += 1
    session_data["session"].last_modified = datetime.utcnow().isoformat()
    
    # Log modification
    session_data["modifications"].append({
        "action": "remove_net",
        "net_id": net_id,
        "net_name": target_net.name,
        "timestamp": datetime.utcnow().isoformat()
    })
    
    return NetOperationResponse(
        success=True,
        message=f"Net '{target_net.name}' removed successfully",
        operation_id=str(uuid.uuid4()),
        timestamp=datetime.utcnow().isoformat(),
        affected_nets=[net_id],
        details={"removed_net": target_net.name}
    )

# Net Validation APIs

@router.post("/validate/{session_id}", response_model=NetValidationResponse)
async def validate_nets(session_id: str, request: NetValidationRequest):
    """Validate net connectivity and constraints"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = active_sessions[session_id]
    schematic_id = session_data["session"].schematic_id
    netlist = schematic_cache.get(schematic_id)
    
    if not netlist:
        raise HTTPException(status_code=404, detail="Schematic not found")
    
    validation_id = str(uuid.uuid4())
    issues = []
    
    # Get nets to validate
    nets_to_validate = netlist.schematic_nets
    if request.net_ids:
        nets_to_validate = [n for n in netlist.schematic_nets if n.net_id in request.net_ids]
    
    try:
        # Perform validation checks
        for net in nets_to_validate:
            # Check for floating nets (no connections)
            if not net.pins or len(net.pins) < 2:
                issues.append(ValidationIssue(
                    issue_id=str(uuid.uuid4()),
                    severity=ValidationSeverity.WARNING,
                    message=f"Net '{net.name}' has insufficient connections",
                    net_id=net.net_id,
                    suggested_fix="Add more pin connections or remove unused net"
                ))
            
            # Check for missing routing
            if not net.wires and len(net.pins) > 1:
                issues.append(ValidationIssue(
                    issue_id=str(uuid.uuid4()),
                    severity=ValidationSeverity.ERROR,
                    message=f"Net '{net.name}' has connections but no routing",
                    net_id=net.net_id,
                    suggested_fix="Add wire routing between connected pins"
                ))
            
            # Check wire continuity
            for wire in net.wires:
                if len(wire.points) < 2:
                    issues.append(ValidationIssue(
                        issue_id=str(uuid.uuid4()),
                        severity=ValidationSeverity.ERROR,
                        message=f"Wire in net '{net.name}' has invalid routing",
                        net_id=net.net_id,
                        location=WirePointResponse(x=wire.points[0].x, y=wire.points[0].y) if wire.points else None,
                        suggested_fix="Ensure wire has at least two points"
                    ))
            
            # Check power net constraints
            if getattr(net, 'is_power_net', False):
                if hasattr(net, 'routing_constraints'):
                    if net.routing_constraints.min_width_mm < 0.2:
                        issues.append(ValidationIssue(
                            issue_id=str(uuid.uuid4()),
                            severity=ValidationSeverity.WARNING,
                            message=f"Power net '{net.name}' may need wider traces",
                            net_id=net.net_id,
                            suggested_fix="Consider increasing trace width for power nets"
                        ))
        
        # Calculate statistics
        issues_by_severity = {
            ValidationSeverity.ERROR: len([i for i in issues if i.severity == ValidationSeverity.ERROR]),
            ValidationSeverity.WARNING: len([i for i in issues if i.severity == ValidationSeverity.WARNING]),
            ValidationSeverity.INFO: len([i for i in issues if i.severity == ValidationSeverity.INFO]),
            ValidationSeverity.SUGGESTION: len([i for i in issues if i.severity == ValidationSeverity.SUGGESTION])
        }
        
        # Determine overall status
        if issues_by_severity[ValidationSeverity.ERROR] > 0:
            overall_status = "error"
        elif issues_by_severity[ValidationSeverity.WARNING] > 0:
            overall_status = "warning"
        else:
            overall_status = "pass"
        
        # Generate suggestions
        suggestions = []
        if request.include_suggestions:
            if len(netlist.schematic_nets) > 10:
                suggestions.append("Consider using hierarchical nets for complex designs")
            if any(hasattr(net, 'is_power_net') and net.is_power_net for net in nets_to_validate):
                suggestions.append("Use wider traces and proper routing for power nets")
            if not issues:
                suggestions.append("Netlist validation passed successfully")
        
        return NetValidationResponse(
            validation_id=validation_id,
            timestamp=datetime.utcnow().isoformat(),
            total_issues=len(issues),
            issues_by_severity=issues_by_severity,
            issues=issues,
            overall_status=overall_status,
            suggestions=suggestions
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Validation failed: {str(e)}")

@router.get("/analysis/{session_id}", response_model=NetAnalysisResponse)
async def analyze_circuit(session_id: str):
    """Circuit analysis and suggestions"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = active_sessions[session_id]
    schematic_id = session_data["session"].schematic_id
    netlist = schematic_cache.get(schematic_id)
    
    if not netlist:
        raise HTTPException(status_code=404, detail="Schematic not found")
    
    analysis_id = str(uuid.uuid4())
    
    try:
        # Analyze net types
        net_type_distribution = {}
        for net in netlist.schematic_nets:
            net_type = getattr(net, 'net_type', NetType.SIGNAL).value
            net_type_distribution[net_type] = net_type_distribution.get(net_type, 0) + 1
        
        # Build connectivity matrix
        connectivity_matrix = {}
        for net in netlist.schematic_nets:
            if net.pins:
                connectivity_matrix[net.name] = net.pins
        
        # Identify critical paths (simplified)
        critical_paths = []
        for net in netlist.schematic_nets:
            if getattr(net, 'is_power_net', False) or (hasattr(net, 'net_type') and net.net_type == NetType.CLOCK):
                critical_paths.append({
                    "net_name": net.name,
                    "net_type": getattr(net, 'net_type', NetType.SIGNAL).value,
                    "pin_count": len(net.pins),
                    "wire_count": len(net.wires)
                })
        
        # Power analysis
        power_nets = [n for n in netlist.schematic_nets if getattr(n, 'is_power_net', False)]
        ground_nets = [n for n in netlist.schematic_nets if getattr(n, 'is_ground_net', False)]
        
        power_analysis = {
            "power_net_count": len(power_nets),
            "ground_net_count": len(ground_nets),
            "power_domains": len(set(n.name for n in power_nets)),
            "total_power_pins": sum(len(n.pins) for n in power_nets)
        }
        
        # Signal integrity report (simplified)
        si_report = {
            "high_speed_nets": len([n for n in netlist.schematic_nets if hasattr(n, 'signal_integrity') and n.signal_integrity]),
            "differential_pairs": len([n for n in netlist.schematic_nets if hasattr(n, 'differential_pair_name') and n.differential_pair_name]),
            "clock_nets": len([n for n in netlist.schematic_nets if hasattr(n, 'net_type') and n.net_type == NetType.CLOCK])
        }
        
        circuit_analysis = CircuitAnalysis(
            total_components=len(netlist.components),
            total_nets=len(netlist.schematic_nets),
            net_type_distribution=net_type_distribution,
            connectivity_matrix=connectivity_matrix,
            critical_paths=critical_paths,
            power_analysis=power_analysis,
            signal_integrity_report=si_report
        )
        
        # Generate recommendations
        recommendations = []
        if len(netlist.schematic_nets) > 50:
            recommendations.append("Consider using hierarchical design for better organization")
        if power_analysis["power_net_count"] == 0:
            recommendations.append("Add power distribution networks for proper circuit operation")
        if si_report["clock_nets"] > 0 and si_report["high_speed_nets"] == 0:
            recommendations.append("Consider signal integrity constraints for clock networks")
        
        # Optimization opportunities
        optimization_opportunities = []
        if len(netlist.all_wires) > 100:
            optimization_opportunities.append({
                "type": "routing_optimization",
                "description": "Wire routing can be optimized to reduce length and improve signal integrity",
                "potential_improvement": "10-20% wire length reduction"
            })
        
        return NetAnalysisResponse(
            analysis_id=analysis_id,
            timestamp=datetime.utcnow().isoformat(),
            circuit_analysis=circuit_analysis,
            recommendations=recommendations,
            optimization_opportunities=optimization_opportunities
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")

@router.post("/optimize/{session_id}", response_model=NetOptimizationResponse)
async def optimize_nets(session_id: str, request: NetOptimizationRequest, background_tasks: BackgroundTasks):
    """Auto-optimize wire routing"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = active_sessions[session_id]
    schematic_id = session_data["session"].schematic_id
    netlist = schematic_cache.get(schematic_id)
    
    if not netlist:
        raise HTTPException(status_code=404, detail="Schematic not found")
    
    optimization_id = str(uuid.uuid4())
    
    try:
        # Get nets to optimize
        nets_to_optimize = netlist.schematic_nets
        if request.net_ids:
            nets_to_optimize = [n for n in netlist.schematic_nets if n.net_id in request.net_ids]
        
        optimized_results = []
        
        # Initialize advanced net generator for optimization
        advanced_gen = AdvancedNetGenerator()
        
        for net in nets_to_optimize:
            # Calculate original metrics
            original_length = sum(
                sum(
                    abs(wire.points[i+1].x - wire.points[i].x) + abs(wire.points[i+1].y - wire.points[i].y)
                    for i in range(len(wire.points) - 1)
                ) for wire in net.wires
            )
            original_vias = len(net.junctions)
            
            original_metrics = {
                "wire_length_mm": original_length,
                "via_count": original_vias,
                "wire_segments": sum(len(wire.points) - 1 for wire in net.wires)
            }
            
            # Apply optimizations based on goals
            changes_made = []
            
            if "minimize_length" in request.optimization_goals:
                # Optimize wire routing for minimum length
                for wire in net.wires:
                    if len(wire.points) > 2:
                        # Simplify routing to Manhattan
                        optimized_points = advanced_gen._ensure_manhattan_routing(wire.points)
                        if len(optimized_points) < len(wire.points):
                            wire.points = optimized_points
                            changes_made.append("Simplified wire routing to Manhattan paths")
            
            if "reduce_vias" in request.optimization_goals:
                # Minimize via usage by optimizing junctions
                if len(net.junctions) > 2:
                    # Remove unnecessary junctions
                    net.junctions = net.junctions[:2]  # Keep maximum 2 junctions
                    changes_made.append("Reduced via count by optimizing junctions")
            
            if "improve_signal_integrity" in request.optimization_goals:
                # Apply signal integrity optimizations
                if hasattr(net, 'net_type') and net.net_type in [NetType.CLOCK, NetType.HIGH_FREQUENCY]:
                    # Ensure proper trace width for high-speed signals
                    for wire in net.wires:
                        if wire.width < 0.1:
                            wire.width = 0.15  # Increase for better SI
                            changes_made.append("Increased trace width for signal integrity")
            
            # Calculate optimized metrics
            optimized_length = sum(
                sum(
                    abs(wire.points[i+1].x - wire.points[i].x) + abs(wire.points[i+1].y - wire.points[i].y)
                    for i in range(len(wire.points) - 1)
                ) for wire in net.wires
            )
            optimized_vias = len(net.junctions)
            
            optimized_metrics = {
                "wire_length_mm": optimized_length,
                "via_count": optimized_vias,
                "wire_segments": sum(len(wire.points) - 1 for wire in net.wires)
            }
            
            # Calculate improvements
            improvements = {
                "length_reduction_percent": ((original_length - optimized_length) / original_length * 100) if original_length > 0 else 0,
                "via_reduction_count": original_vias - optimized_vias,
                "segment_reduction_count": original_metrics["wire_segments"] - optimized_metrics["wire_segments"]
            }
            
            optimized_results.append(OptimizationResult(
                net_id=net.net_id,
                original_metrics=original_metrics,
                optimized_metrics=optimized_metrics,
                improvements=improvements,
                changes_made=changes_made
            ))
        
        # Calculate overall improvements
        total_length_saved = sum(r.improvements["length_reduction_percent"] for r in optimized_results)
        total_vias_saved = sum(r.improvements["via_reduction_count"] for r in optimized_results)
        
        overall_improvements = {
            "total_length_saved_percent": total_length_saved / len(optimized_results) if optimized_results else 0,
            "total_vias_saved": total_vias_saved,
            "nets_optimized": len(optimized_results)
        }
        
        # Generate summary
        summary = f"Optimized {len(optimized_results)} nets with {total_length_saved:.1f}% average length reduction and {total_vias_saved} vias saved"
        
        # Update session
        session_data["session"].modifications_count += len(optimized_results)
        session_data["session"].last_modified = datetime.utcnow().isoformat()
        
        return NetOptimizationResponse(
            optimization_id=optimization_id,
            timestamp=datetime.utcnow().isoformat(),
            optimized_nets=optimized_results,
            overall_improvements=overall_improvements,
            summary=summary
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Optimization failed: {str(e)}")

# Export APIs will be in the next part due to length...