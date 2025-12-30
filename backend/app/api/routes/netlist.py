from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from fastapi.responses import JSONResponse
from typing import List, Optional
import uuid
import json
from datetime import datetime

from app.models.netlist import Netlist
from app.services.netlist_parser import NetlistParser
from app.core.config import settings
from app.utils.file_handler import FileHandler
from app.utils.validators import validate_file_size, validate_file_type

router = APIRouter()

# In-memory storage for demo (replace with database in production)
netlists_db = {}

@router.post("/upload", response_model=dict)
async def upload_netlist(
    file: UploadFile = File(...),
    project_name: Optional[str] = None
):
    """Upload and parse a netlist file"""
    
    # Validate file
    validate_file_size(file, settings.MAX_FILE_SIZE)
    validate_file_type(file, ['.net', '.json', '.xml', '.kicad_pcb', '.sch'])
    
    try:
        # Read file content
        content = await file.read()
        file_content = content.decode('utf-8')
        
        # Parse netlist
        parser = NetlistParser()
        netlist = parser.parse_file(file.filename, file_content)
        
        # Override project name if provided
        if project_name:
            netlist.project_name = project_name
        
        # Set timestamps
        now = datetime.utcnow().isoformat()
        netlist.created_at = now
        netlist.updated_at = now
        
        # Validate netlist
        issues = parser.validate_netlist(netlist)
        
        # Generate unique ID and store
        netlist_id = str(uuid.uuid4())
        netlists_db[netlist_id] = netlist
        
        # Prepare response
        response_data = {
            "netlist_id": netlist_id,
            "project_name": netlist.project_name,
            "component_count": len(netlist.components),
            "net_count": len(netlist.nets),
            "layer_count": netlist.layer_count,
            "board_dimensions": {
                "width": netlist.board_dimensions.width,
                "height": netlist.board_dimensions.height,
                "thickness": netlist.board_dimensions.thickness
            },
            "validation_issues": issues,
            "created_at": netlist.created_at
        }
        
        if issues:
            response_data["warning"] = f"Netlist uploaded with {len(issues)} validation issues"
        else:
            response_data["message"] = "Netlist uploaded and validated successfully"
        
        return response_data
        
    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to parse netlist: {str(e)}"
        )

@router.get("/{netlist_id}", response_model=Netlist)
async def get_netlist(netlist_id: str):
    """Get netlist by ID"""
    if netlist_id not in netlists_db:
        raise HTTPException(status_code=404, detail="Netlist not found")
    
    return netlists_db[netlist_id]

@router.get("/{netlist_id}/summary")
async def get_netlist_summary(netlist_id: str):
    """Get netlist summary information"""
    if netlist_id not in netlists_db:
        raise HTTPException(status_code=404, detail="Netlist not found")
    
    netlist = netlists_db[netlist_id]
    
    # Calculate statistics
    component_types = {}
    total_pins = 0
    
    for component in netlist.components:
        comp_type = component.type.value
        component_types[comp_type] = component_types.get(comp_type, 0) + 1
        total_pins += len(component.pins)
    
    # Net statistics
    net_sizes = [len(net.pins) for net in netlist.nets]
    avg_net_size = sum(net_sizes) / len(net_sizes) if net_sizes else 0
    max_net_size = max(net_sizes) if net_sizes else 0
    
    # Layer utilization
    layer_usage = {}
    for layer in netlist.layers:
        layer_usage[layer.name] = {
            "layer_id": layer.layer_id,
            "type": layer.type,
            "thickness": layer.thickness
        }
    
    return {
        "netlist_id": netlist_id,
        "project_name": netlist.project_name,
        "version": netlist.version,
        "statistics": {
            "total_components": len(netlist.components),
            "total_nets": len(netlist.nets),
            "total_pins": total_pins,
            "layer_count": netlist.layer_count,
            "component_types": component_types,
            "average_net_size": round(avg_net_size, 2),
            "max_net_size": max_net_size
        },
        "board_info": {
            "dimensions": {
                "width": netlist.board_dimensions.width,
                "height": netlist.board_dimensions.height,
                "thickness": netlist.board_dimensions.thickness,
                "area": netlist.board_dimensions.width * netlist.board_dimensions.height
            },
            "layers": layer_usage
        },
        "design_rules": {
            "min_trace_width": netlist.design_rules.min_trace_width,
            "min_via_size": netlist.design_rules.min_via_size,
            "min_clearance": netlist.design_rules.min_clearance,
            "copper_thickness": netlist.design_rules.copper_thickness
        },
        "created_at": netlist.created_at,
        "updated_at": netlist.updated_at
    }

@router.get("/{netlist_id}/components")
async def get_components(
    netlist_id: str,
    component_type: Optional[str] = None,
    layer: Optional[int] = None
):
    """Get components with optional filtering"""
    if netlist_id not in netlists_db:
        raise HTTPException(status_code=404, detail="Netlist not found")
    
    netlist = netlists_db[netlist_id]
    components = netlist.components
    
    # Apply filters
    if component_type:
        components = [c for c in components if c.type.value == component_type]
    
    if layer is not None:
        components = [c for c in components if c.layer == layer]
    
    return {
        "netlist_id": netlist_id,
        "total_components": len(components),
        "components": components
    }

@router.get("/{netlist_id}/nets")
async def get_nets(
    netlist_id: str,
    min_pins: Optional[int] = None,
    max_pins: Optional[int] = None,
    net_class: Optional[str] = None
):
    """Get nets with optional filtering"""
    if netlist_id not in netlists_db:
        raise HTTPException(status_code=404, detail="Netlist not found")
    
    netlist = netlists_db[netlist_id]
    nets = netlist.nets
    
    # Apply filters
    if min_pins is not None:
        nets = [n for n in nets if len(n.pins) >= min_pins]
    
    if max_pins is not None:
        nets = [n for n in nets if len(n.pins) <= max_pins]
    
    if net_class:
        nets = [n for n in nets if n.net_class == net_class]
    
    return {
        "netlist_id": netlist_id,
        "total_nets": len(nets),
        "nets": nets
    }

@router.post("/{netlist_id}/validate")
async def validate_netlist(netlist_id: str):
    """Validate netlist and return detailed report"""
    if netlist_id not in netlists_db:
        raise HTTPException(status_code=404, detail="Netlist not found")
    
    netlist = netlists_db[netlist_id]
    parser = NetlistParser()
    issues = parser.validate_netlist(netlist)
    
    # Additional detailed validation
    detailed_issues = []
    warnings = []
    
    # Check for design rule violations
    for net in netlist.nets:
        if net.width < netlist.design_rules.min_trace_width:
            detailed_issues.append({
                "type": "design_rule_violation",
                "severity": "error",
                "message": f"Net '{net.name}' trace width ({net.width}mm) is below minimum ({netlist.design_rules.min_trace_width}mm)",
                "net_name": net.name
            })
        
        if net.via_size < netlist.design_rules.min_via_size:
            detailed_issues.append({
                "type": "design_rule_violation",
                "severity": "error",
                "message": f"Net '{net.name}' via size ({net.via_size}mm) is below minimum ({netlist.design_rules.min_via_size}mm)",
                "net_name": net.name
            })
    
    # Check component placement
    for component in netlist.components:
        # Check if component is within board boundaries
        if (component.x < 0 or component.x > netlist.board_dimensions.width or
            component.y < 0 or component.y > netlist.board_dimensions.height):
            warnings.append({
                "type": "placement_warning",
                "severity": "warning",
                "message": f"Component '{component.reference}' may be outside board boundaries",
                "component": component.reference
            })
        
        # Check for components without pins
        if not component.pins:
            detailed_issues.append({
                "type": "component_error",
                "severity": "error",
                "message": f"Component '{component.reference}' has no pins defined",
                "component": component.reference
            })
    
    # Check net connectivity
    for net in netlist.nets:
        if len(net.pins) < 2:
            detailed_issues.append({
                "type": "connectivity_error",
                "severity": "error",
                "message": f"Net '{net.name}' has insufficient pins for routing ({len(net.pins)} pins)",
                "net_name": net.name
            })
        
        # Check for very large nets (potential issues)
        if len(net.pins) > 50:
            warnings.append({
                "type": "large_net_warning",
                "severity": "warning",
                "message": f"Net '{net.name}' has many pins ({len(net.pins)}), consider splitting or special routing",
                "net_name": net.name
            })
    
    # Summary
    error_count = len([issue for issue in detailed_issues if issue["severity"] == "error"])
    warning_count = len([issue for issue in detailed_issues if issue["severity"] == "warning"]) + len(warnings)
    
    validation_status = "passed" if error_count == 0 else "failed"
    
    return {
        "netlist_id": netlist_id,
        "validation_status": validation_status,
        "summary": {
            "total_issues": error_count + warning_count,
            "errors": error_count,
            "warnings": warning_count,
            "can_route": error_count == 0
        },
        "basic_issues": issues,
        "detailed_issues": detailed_issues,
        "warnings": warnings,
        "timestamp": datetime.utcnow().isoformat()
    }

@router.delete("/{netlist_id}")
async def delete_netlist(netlist_id: str):
    """Delete a netlist"""
    if netlist_id not in netlists_db:
        raise HTTPException(status_code=404, detail="Netlist not found")
    
    del netlists_db[netlist_id]
    
    return {
        "message": f"Netlist {netlist_id} deleted successfully",
        "netlist_id": netlist_id
    }

@router.get("/")
async def list_netlists():
    """List all uploaded netlists"""
    netlists_summary = []
    
    for netlist_id, netlist in netlists_db.items():
        netlists_summary.append({
            "netlist_id": netlist_id,
            "project_name": netlist.project_name,
            "component_count": len(netlist.components),
            "net_count": len(netlist.nets),
            "layer_count": netlist.layer_count,
            "created_at": netlist.created_at,
            "updated_at": netlist.updated_at
        })
    
    return {
        "total_netlists": len(netlists_summary),
        "netlists": netlists_summary
    }

@router.post("/{netlist_id}/export")
async def export_netlist(
    netlist_id: str,
    format: str = "json"  # json, xml, kicad
):
    """Export netlist in specified format"""
    if netlist_id not in netlists_db:
        raise HTTPException(status_code=404, detail="Netlist not found")
    
    netlist = netlists_db[netlist_id]
    
    if format.lower() == "json":
        # Convert to JSON
        netlist_dict = netlist.dict()
        return JSONResponse(
            content=netlist_dict,
            headers={"Content-Disposition": f"attachment; filename={netlist.project_name}.json"}
        )
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Export format '{format}' not supported. Available formats: json"
        )