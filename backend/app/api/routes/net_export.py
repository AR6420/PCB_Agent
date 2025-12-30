"""
Net Export API

Provides comprehensive export capabilities for netlists and routing data:
- SPICE netlist export
- KiCad schematic export  
- Gerber file generation
- Connectivity reports
- Multiple format support
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse, JSONResponse
from typing import List, Optional, Dict, Any
import uuid
import json
import io
import csv
from datetime import datetime

from app.api.models.net_api_models import *
from app.models.netlist import SchematicNetlist, NetType

# Import the session storage from interactive_nets
from app.api.routes.interactive_nets import active_sessions, schematic_cache

router = APIRouter(prefix="/api/v1/nets", tags=["Net Export"])

@router.get("/netlist/{session_id}", response_model=ExportResponse)
async def export_spice_netlist(
    session_id: str,
    format: ExportFormat = ExportFormat.SPICE,
    include_comments: bool = True,
    include_models: bool = False
):
    """Export SPICE netlist format"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = active_sessions[session_id]
    schematic_id = session_data["session"].schematic_id
    netlist = schematic_cache.get(schematic_id)
    
    if not netlist:
        raise HTTPException(status_code=404, detail="Schematic not found")
    
    try:
        if format == ExportFormat.SPICE:
            content = _generate_spice_netlist(netlist, include_comments, include_models)
            filename = f"{netlist.project_name}_netlist.cir"
            
        elif format == ExportFormat.KICAD_SCH:
            content = _generate_kicad_schematic(netlist)
            filename = f"{netlist.project_name}.kicad_sch"
            
        elif format == ExportFormat.JSON:
            content = _generate_json_netlist(netlist)
            filename = f"{netlist.project_name}_netlist.json"
            
        elif format == ExportFormat.CSV:
            content = _generate_csv_netlist(netlist)
            filename = f"{netlist.project_name}_netlist.csv"
            
        else:
            raise HTTPException(status_code=400, detail=f"Export format {format} not supported")
        
        export_id = str(uuid.uuid4())
        
        # For small files, return content directly
        if len(content) < 1024 * 1024:  # 1MB limit
            return ExportResponse(
                export_id=export_id,
                format=format,
                file_size=len(content),
                content=content,
                metadata={
                    "filename": filename,
                    "generated_at": datetime.utcnow().isoformat(),
                    "net_count": len(netlist.schematic_nets),
                    "component_count": len(netlist.components)
                }
            )
        else:
            # For large files, would need to implement file storage
            return ExportResponse(
                export_id=export_id,
                format=format,
                file_size=len(content),
                download_url=f"/api/v1/nets/download/{export_id}",
                metadata={
                    "filename": filename,
                    "generated_at": datetime.utcnow().isoformat(),
                    "net_count": len(netlist.schematic_nets),
                    "component_count": len(netlist.components)
                }
            )
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Export failed: {str(e)}")

@router.get("/gerber/{session_id}")
async def export_gerber_files(
    session_id: str,
    layers: List[str] = Query(["copper", "soldermask", "silkscreen"]),
    drill_file: bool = True
):
    """Export Gerber files for PCB routing"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = active_sessions[session_id]
    schematic_id = session_data["session"].schematic_id
    netlist = schematic_cache.get(schematic_id)
    
    if not netlist:
        raise HTTPException(status_code=404, detail="Schematic not found")
    
    try:
        # Generate Gerber files (simplified implementation)
        gerber_files = {}
        
        if "copper" in layers:
            gerber_files["copper_top.gtl"] = _generate_copper_layer(netlist, "top")
            gerber_files["copper_bottom.gbl"] = _generate_copper_layer(netlist, "bottom")
        
        if "soldermask" in layers:
            gerber_files["soldermask_top.gts"] = _generate_soldermask_layer(netlist, "top")
            gerber_files["soldermask_bottom.gbs"] = _generate_soldermask_layer(netlist, "bottom")
        
        if "silkscreen" in layers:
            gerber_files["silkscreen_top.gto"] = _generate_silkscreen_layer(netlist, "top")
            gerber_files["silkscreen_bottom.gbo"] = _generate_silkscreen_layer(netlist, "bottom")
        
        if drill_file:
            gerber_files["drill.drl"] = _generate_drill_file(netlist)
        
        # Create ZIP archive (simplified)
        export_id = str(uuid.uuid4())
        
        return ExportResponse(
            export_id=export_id,
            format=ExportFormat.GERBER,
            file_size=sum(len(content) for content in gerber_files.values()),
            download_url=f"/api/v1/nets/download/{export_id}",
            metadata={
                "files_included": list(gerber_files.keys()),
                "layers": layers,
                "drill_file_included": drill_file,
                "generated_at": datetime.utcnow().isoformat()
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gerber export failed: {str(e)}")

@router.get("/report/{session_id}")
async def generate_connectivity_report(
    session_id: str,
    format: str = Query("html", regex="^(html|pdf|json)$"),
    include_statistics: bool = True,
    include_validation: bool = True
):
    """Generate comprehensive connectivity report"""
    if session_id not in active_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session_data = active_sessions[session_id]
    schematic_id = session_data["session"].schematic_id
    netlist = schematic_cache.get(schematic_id)
    
    if not netlist:
        raise HTTPException(status_code=404, detail="Schematic not found")
    
    try:
        report_data = _generate_connectivity_report_data(netlist, include_statistics, include_validation)
        
        if format == "json":
            content = json.dumps(report_data, indent=2)
            filename = f"{netlist.project_name}_report.json"
            
        elif format == "html":
            content = _generate_html_report(report_data)
            filename = f"{netlist.project_name}_report.html"
            
        elif format == "pdf":
            # PDF generation would require additional libraries like reportlab
            raise HTTPException(status_code=501, detail="PDF export not implemented")
        
        export_id = str(uuid.uuid4())
        
        return ExportResponse(
            export_id=export_id,
            format=ExportFormat.JSON if format == "json" else ExportFormat.JSON,  # Simplified
            file_size=len(content),
            content=content if len(content) < 512 * 1024 else None,  # 512KB limit
            download_url=f"/api/v1/nets/download/{export_id}" if len(content) >= 512 * 1024 else None,
            metadata={
                "filename": filename,
                "report_format": format,
                "generated_at": datetime.utcnow().isoformat(),
                "includes_statistics": include_statistics,
                "includes_validation": include_validation
            }
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Report generation failed: {str(e)}")

@router.get("/download/{export_id}")
async def download_export_file(export_id: str):
    """Download exported file"""
    # In a real implementation, this would retrieve the file from storage
    raise HTTPException(status_code=501, detail="File download not implemented in demo")

# Helper Functions

def _generate_spice_netlist(netlist: SchematicNetlist, include_comments: bool, include_models: bool) -> str:
    """Generate SPICE netlist format"""
    lines = []
    
    if include_comments:
        lines.append(f"* SPICE Netlist for {netlist.project_name}")
        lines.append(f"* Generated on {datetime.utcnow().isoformat()}")
        lines.append("*")
    
    # Add title
    lines.append(f".TITLE {netlist.project_name}")
    lines.append("")
    
    # Add components
    for component in netlist.components:
        # Convert component to SPICE format (simplified)
        comp_line = f"{component.reference} "
        
        # Add pins (simplified)
        if hasattr(component, 'pins') and component.pins:
            pin_list = " ".join([f"N{pin.pin_number}" for pin in component.pins[:4]])  # Max 4 pins for demo
            comp_line += pin_list + " "
        
        # Add component value/model
        if component.type.value == "resistor":
            comp_line += f"{component.value or '1K'}"
        elif component.type.value == "capacitor":
            comp_line += f"{component.value or '1nF'}"
        elif component.type.value == "inductor":
            comp_line += f"{component.value or '1uH'}"
        else:
            comp_line += f"{component.value or 'GENERIC'}"
        
        lines.append(comp_line)
    
    lines.append("")
    
    # Add netlist connections
    if include_comments:
        lines.append("* Net connections")
    
    for net in netlist.schematic_nets:
        if include_comments:
            lines.append(f"* Net: {net.name}")
        
        # Convert pins to nodes
        for pin in net.pins:
            if "." in pin:
                comp_ref, pin_num = pin.split(".", 1)
                lines.append(f"* {comp_ref} pin {pin_num} -> {net.name}")
    
    lines.append("")
    lines.append(".END")
    
    return "\n".join(lines)

def _generate_kicad_schematic(netlist: SchematicNetlist) -> str:
    """Generate KiCad schematic format"""
    lines = [
        "(kicad_sch",
        f'  (version 20230819)',
        f'  (generator "PCB Agent API")',
        f'  (generator_version "2.0")',
        "",
        f'  (uuid "{uuid.uuid4()}")',
        "",
        f'  (paper "A4")',
        "",
        "  (title_block",
        f'    (title "{netlist.project_name}")',
        f'    (date "{datetime.utcnow().strftime("%Y-%m-%d")}")',
        f'    (rev "{netlist.revision}")',
        "  )",
        "",
        "  (lib_symbols)",
        "",
        "  (symbol_instances"
    ]
    
    # Add component instances
    for component in netlist.components:
        lines.extend([
            "    (symbol_instance",
            f'      (path "/{component.reference}")',
            f'      (reference "{component.reference}")',
            f'      (unit 1)',
            f'      (value "{component.value or component.type.value}")',
            f'      (footprint "{component.footprint}")',
            "    )"
        ])
    
    lines.append("  )")
    lines.append("")
    
    # Add wire instances
    lines.append("  (wire_instances")
    for wire in netlist.all_wires:
        for i in range(len(wire.points) - 1):
            p1, p2 = wire.points[i], wire.points[i + 1]
            lines.append(f'    (wire (pts (xy {p1.x} {p1.y}) (xy {p2.x} {p2.y})))')
    lines.append("  )")
    
    # Add junction instances
    lines.append("  (junction_instances")
    for junction in netlist.all_junctions:
        lines.append(f'    (junction (at {junction.position.x} {junction.position.y}) (diameter {junction.diameter or 0.254}))')
    lines.append("  )")
    
    lines.append(")")
    
    return "\n".join(lines)

def _generate_json_netlist(netlist: SchematicNetlist) -> str:
    """Generate JSON format netlist"""
    data = {
        "project_name": netlist.project_name,
        "version": netlist.version,
        "generated_at": datetime.utcnow().isoformat(),
        "components": [
            {
                "reference": comp.reference,
                "type": comp.type.value,
                "value": comp.value,
                "footprint": comp.footprint,
                "position": {"x": comp.x, "y": comp.y}
            }
            for comp in netlist.components
        ],
        "nets": [
            {
                "name": net.name,
                "net_id": net.net_id,
                "type": getattr(net, 'net_type', 'signal').value if hasattr(getattr(net, 'net_type', 'signal'), 'value') else str(getattr(net, 'net_type', 'signal')),
                "pins": net.pins,
                "wire_count": len(net.wires),
                "junction_count": len(net.junctions),
                "is_power": getattr(net, 'is_power_net', False),
                "is_ground": getattr(net, 'is_ground_net', False)
            }
            for net in netlist.schematic_nets
        ],
        "statistics": {
            "total_components": len(netlist.components),
            "total_nets": len(netlist.schematic_nets),
            "total_wires": len(netlist.all_wires),
            "total_junctions": len(netlist.all_junctions)
        }
    }
    
    return json.dumps(data, indent=2)

def _generate_csv_netlist(netlist: SchematicNetlist) -> str:
    """Generate CSV format netlist"""
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Write header
    writer.writerow(["Net Name", "Net Type", "Component Pins", "Wire Count", "Is Power", "Is Ground"])
    
    # Write net data
    for net in netlist.schematic_nets:
        writer.writerow([
            net.name,
            getattr(net, 'net_type', 'signal').value if hasattr(getattr(net, 'net_type', 'signal'), 'value') else str(getattr(net, 'net_type', 'signal')),
            "; ".join(net.pins),
            len(net.wires),
            getattr(net, 'is_power_net', False),
            getattr(net, 'is_ground_net', False)
        ])
    
    return output.getvalue()

def _generate_copper_layer(netlist: SchematicNetlist, layer: str) -> str:
    """Generate Gerber copper layer (simplified)"""
    lines = [
        "G04 #@! TF.FileFunction,Copper,L1,Top*",
        "G04 #@! TF.SameCoordinates,Original*",
        "G04 #@! TF.GenerationSoftware,PCB Agent,API,2.0*",
        "%FSLAX36Y36*%",
        "%MOMM*%",
        "%LPD*%"
    ]
    
    # Add apertures
    lines.extend([
        "%ADD10C,0.1000*%",  # Standard trace width
        "%ADD11C,0.2000*%",  # Power trace width
        "%ADD12C,0.0500*%"   # Fine trace width
    ])
    
    # Add trace routing (simplified)
    for wire in netlist.all_wires:
        if len(wire.points) >= 2:
            # Choose aperture based on wire width
            aperture = "D10"
            if wire.width > 0.15:
                aperture = "D11"
            elif wire.width < 0.08:
                aperture = "D12"
            
            lines.append(f"{aperture}*")
            
            # Move to start point
            start = wire.points[0]
            lines.append(f"X{int(start.x * 1000000):07d}Y{int(start.y * 1000000):07d}D02*")
            
            # Draw lines
            for point in wire.points[1:]:
                lines.append(f"X{int(point.x * 1000000):07d}Y{int(point.y * 1000000):07d}D01*")
    
    lines.append("M02*")
    return "\n".join(lines)

def _generate_soldermask_layer(netlist: SchematicNetlist, layer: str) -> str:
    """Generate Gerber soldermask layer (simplified)"""
    return f"G04 Soldermask {layer} layer*\nM02*"

def _generate_silkscreen_layer(netlist: SchematicNetlist, layer: str) -> str:
    """Generate Gerber silkscreen layer (simplified)"""
    return f"G04 Silkscreen {layer} layer*\nM02*"

def _generate_drill_file(netlist: SchematicNetlist) -> str:
    """Generate Excellon drill file (simplified)"""
    lines = [
        "M48",
        "T1C0.2000",  # 0.2mm drill
        "T2C0.8000",  # 0.8mm drill
        "%",
        "G90",
        "G05"
    ]
    
    # Add drill locations based on junctions
    for junction in netlist.all_junctions:
        x_coord = int(junction.position.x * 1000000)
        y_coord = int(junction.position.y * 1000000)
        lines.append(f"T1X{x_coord:07d}Y{y_coord:07d}")
    
    lines.append("M30")
    return "\n".join(lines)

def _generate_connectivity_report_data(netlist: SchematicNetlist, include_statistics: bool, include_validation: bool) -> Dict[str, Any]:
    """Generate connectivity report data"""
    report = {
        "project_info": {
            "name": netlist.project_name,
            "version": netlist.version,
            "generated_at": datetime.utcnow().isoformat()
        },
        "summary": {
            "total_components": len(netlist.components),
            "total_nets": len(netlist.schematic_nets),
            "total_connections": sum(len(net.pins) for net in netlist.schematic_nets)
        }
    }
    
    if include_statistics:
        # Component statistics
        component_types = {}
        for comp in netlist.components:
            comp_type = comp.type.value
            component_types[comp_type] = component_types.get(comp_type, 0) + 1
        
        # Net statistics
        net_types = {}
        for net in netlist.schematic_nets:
            net_type = getattr(net, 'net_type', 'signal')
            if hasattr(net_type, 'value'):
                net_type = net_type.value
            net_types[str(net_type)] = net_types.get(str(net_type), 0) + 1
        
        report["statistics"] = {
            "component_types": component_types,
            "net_types": net_types,
            "routing_statistics": {
                "total_wires": len(netlist.all_wires),
                "total_junctions": len(netlist.all_junctions),
                "average_connections_per_net": sum(len(net.pins) for net in netlist.schematic_nets) / len(netlist.schematic_nets) if netlist.schematic_nets else 0
            }
        }
    
    if include_validation:
        validation_issues = []
        
        # Check for floating nets
        for net in netlist.schematic_nets:
            if not net.pins or len(net.pins) < 2:
                validation_issues.append({
                    "type": "floating_net",
                    "net": net.name,
                    "description": "Net has insufficient connections"
                })
        
        # Check for unrouted nets
        for net in netlist.schematic_nets:
            if len(net.pins) > 1 and not net.wires:
                validation_issues.append({
                    "type": "unrouted_net",
                    "net": net.name,
                    "description": "Net has connections but no routing"
                })
        
        report["validation"] = {
            "total_issues": len(validation_issues),
            "issues": validation_issues,
            "status": "pass" if not validation_issues else "warning"
        }
    
    # Net details
    report["nets"] = [
        {
            "name": net.name,
            "type": getattr(net, 'net_type', 'signal').value if hasattr(getattr(net, 'net_type', 'signal'), 'value') else str(getattr(net, 'net_type', 'signal')),
            "connections": net.pins,
            "wire_count": len(net.wires),
            "is_critical": getattr(net, 'is_power_net', False) or (hasattr(net, 'net_type') and getattr(net, 'net_type', None) == NetType.CLOCK)
        }
        for net in netlist.schematic_nets
    ]
    
    return report

def _generate_html_report(report_data: Dict[str, Any]) -> str:
    """Generate HTML connectivity report"""
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Connectivity Report - {report_data['project_info']['name']}</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 20px; }}
            .header {{ background: #f0f0f0; padding: 20px; border-radius: 5px; }}
            .summary {{ margin: 20px 0; }}
            .section {{ margin: 20px 0; }}
            table {{ border-collapse: collapse; width: 100%; }}
            th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
            th {{ background-color: #f2f2f2; }}
            .critical {{ color: red; font-weight: bold; }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>PCB Connectivity Report</h1>
            <p><strong>Project:</strong> {report_data['project_info']['name']}</p>
            <p><strong>Generated:</strong> {report_data['project_info']['generated_at']}</p>
        </div>
        
        <div class="summary">
            <h2>Summary</h2>
            <p>Total Components: {report_data['summary']['total_components']}</p>
            <p>Total Nets: {report_data['summary']['total_nets']}</p>
            <p>Total Connections: {report_data['summary']['total_connections']}</p>
        </div>
    """
    
    if 'validation' in report_data:
        html += f"""
        <div class="section">
            <h2>Validation Results</h2>
            <p>Status: <span class="{'critical' if report_data['validation']['status'] != 'pass' else ''}">{report_data['validation']['status'].upper()}</span></p>
            <p>Issues Found: {report_data['validation']['total_issues']}</p>
        </div>
        """
    
    html += """
        <div class="section">
            <h2>Net Details</h2>
            <table>
                <tr>
                    <th>Net Name</th>
                    <th>Type</th>
                    <th>Connections</th>
                    <th>Wires</th>
                    <th>Critical</th>
                </tr>
    """
    
    for net in report_data['nets']:
        html += f"""
                <tr>
                    <td>{net['name']}</td>
                    <td>{net['type']}</td>
                    <td>{len(net['connections'])}</td>
                    <td>{net['wire_count']}</td>
                    <td>{'Yes' if net['is_critical'] else 'No'}</td>
                </tr>
        """
    
    html += """
            </table>
        </div>
    </body>
    </html>
    """
    
    return html