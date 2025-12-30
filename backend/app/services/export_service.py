"""
PCB Export/Import Service

This module provides comprehensive export and import functionality for PCB designs:
- Export: Gerber, DXF, SVG, PDF formats with advanced options
- Import: OrCAD, Allegro, KiCad, Eagle, and other industry formats
- Format conversion and validation
- Layer management and scaling options
- Preview generation for exports
"""

import io
import os
import json
import zipfile
import tempfile
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional, Any, Union, BinaryIO, Tuple
from dataclasses import dataclass, asdict
from enum import Enum
from datetime import datetime
import base64
import re
import math

# External libraries for format support
try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter, A4, A3
    from reportlab.lib.units import mm, inch
    from reportlab.graphics import renderPDF
    from reportlab.graphics.shapes import Drawing, Line, Circle, Rect, Polygon
    from reportlab.lib.colors import Color, HexColor
    from PIL import Image, ImageDraw, ImageFont
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

try:
    import svgwrite
    import cairosvg
    SVG_AVAILABLE = True
except ImportError:
    SVG_AVAILABLE = False

try:
    import ezdxf
    DXF_AVAILABLE = True
except ImportError:
    DXF_AVAILABLE = False


class ExportFormat(str, Enum):
    """Supported export formats."""
    GERBER = "gerber"
    EXCELLON = "excellon"  # Drill files
    DXF = "dxf"
    SVG = "svg"
    PDF = "pdf"
    PNG = "png"
    JPEG = "jpeg"
    KICAD = "kicad"
    EAGLE = "eagle"
    JSON = "json"
    CSV = "csv"
    GCODE = "gcode"  # CNC milling
    STEP = "step"    # 3D model


class ImportFormat(str, Enum):
    """Supported import formats."""
    ORCAD = "orcad"
    ALLEGRO = "allegro"
    KICAD = "kicad"
    EAGLE = "eagle"
    ALTIUM = "altium"
    JSON = "json"
    GERBER = "gerber"
    SPICE = "spice"


class LayerType(str, Enum):
    """PCB layer types."""
    COPPER = "copper"
    SOLDERMASK = "soldermask"
    SILKSCREEN = "silkscreen"
    PASTE = "paste"
    DRILL = "drill"
    MECHANICAL = "mechanical"
    ASSEMBLY = "assembly"


@dataclass
class ExportLayer:
    """Layer configuration for export."""
    layer_id: int
    name: str
    type: LayerType
    enabled: bool = True
    color: str = "#000000"
    line_width: float = 0.1  # mm
    fill_enabled: bool = True


@dataclass
class ExportOptions:
    """Export configuration options."""
    # General options
    format: ExportFormat
    layers: List[ExportLayer] = None
    scale: float = 1.0
    dpi: int = 300
    
    # Units and dimensions
    units: str = "mm"  # mm, inch, mil
    board_outline: bool = True
    mirror_x: bool = False
    mirror_y: bool = False
    rotate: float = 0.0  # degrees
    
    # Page settings
    page_size: str = "A4"  # A4, A3, Letter, Custom
    custom_width: float = 210  # mm
    custom_height: float = 297  # mm
    margin: float = 10  # mm
    
    # Visual options
    show_components: bool = True
    show_traces: bool = True
    show_vias: bool = True
    show_pads: bool = True
    show_text: bool = True
    show_dimensions: bool = False
    
    # Color and styling
    background_color: str = "#FFFFFF"
    trace_width_scale: float = 1.0
    component_scale: float = 1.0
    text_scale: float = 1.0
    
    # Format-specific options
    gerber_precision: int = 6
    gerber_trailing_zeros: bool = False
    
    drill_units: str = "mm"
    drill_format: str = "excellon"
    
    pdf_page_size: str = "A4"
    pdf_title: str = ""
    pdf_author: str = ""
    pdf_print_ready: bool = True
    
    svg_stroke_width: float = 0.1
    svg_fill_enabled: bool = True
    svg_responsive: bool = True
    
    png_transparent: bool = False
    png_antialias: bool = True
    
    dxf_version: str = "R2010"
    dxf_units: str = "mm"
    
    # Preview options
    generate_preview: bool = True
    preview_width: int = 800
    preview_height: int = 600


@dataclass
class ImportOptions:
    """Import configuration options."""
    format: ImportFormat
    units: str = "mm"
    layer_mapping: Dict[str, int] = None
    component_library: str = "default"
    merge_nets: bool = True
    validate_connectivity: bool = True
    auto_generate_copper_pours: bool = False


@dataclass
class ExportResult:
    """Result of export operation."""
    success: bool
    format: ExportFormat
    file_path: Optional[str] = None
    file_data: Optional[bytes] = None
    preview_data: Optional[str] = None  # Base64 encoded image
    metadata: Dict[str, Any] = None
    errors: List[str] = None
    warnings: List[str] = None
    file_size: int = 0
    processing_time: float = 0.0


@dataclass
class ImportResult:
    """Result of import operation."""
    success: bool
    format: ImportFormat
    netlist: Optional[Dict[str, Any]] = None
    components: List[Dict[str, Any]] = None
    nets: List[Dict[str, Any]] = None
    layers: List[Dict[str, Any]] = None
    errors: List[str] = None
    warnings: List[str] = None
    metadata: Dict[str, Any] = None


class GerberExporter:
    """Gerber file format exporter."""
    
    def __init__(self, options: ExportOptions):
        self.options = options
        self.apertures = {}
        self.aperture_count = 10
    
    def export(self, netlist: Dict[str, Any], layers: List[ExportLayer]) -> Dict[str, bytes]:
        """Export to Gerber format."""
        gerber_files = {}
        
        for layer in layers:
            if not layer.enabled:
                continue
                
            gerber_content = self._generate_gerber_layer(netlist, layer)
            
            # Generate filename based on layer type
            extension = self._get_gerber_extension(layer.type)
            filename = f"{netlist.get('project_name', 'pcb')}_{layer.name}{extension}"
            gerber_files[filename] = gerber_content.encode('utf-8')
        
        # Generate drill file if drill layers are included
        drill_layers = [l for l in layers if l.type == LayerType.DRILL]
        if drill_layers:
            drill_content = self._generate_drill_file(netlist)
            drill_filename = f"{netlist.get('project_name', 'pcb')}.drl"
            gerber_files[drill_filename] = drill_content.encode('utf-8')
        
        return gerber_files
    
    def _generate_gerber_layer(self, netlist: Dict[str, Any], layer: ExportLayer) -> str:
        """Generate Gerber content for a specific layer."""
        content = []
        
        # Gerber header
        content.append("G04 #@! TF.FileFunction,Copper,L1,Top*")
        content.append("G04 #@! TF.SameCoordinates,Original*")
        content.append("G04 #@! TF.CreationDate,{date}*".format(
            date=datetime.now().strftime("%Y-%m-%dT%H:%M:%S%z")
        ))
        content.append("G04 Generated by PCB Routing AI Agent*")
        content.append("%FSLAX36Y36*%")  # Format specification
        content.append("%MOMM*%")  # Units in millimeters
        
        # Aperture definitions
        aperture_defs = self._generate_apertures(netlist, layer)
        content.extend(aperture_defs)
        
        # Layer data
        layer_data = self._generate_layer_data(netlist, layer)
        content.extend(layer_data)
        
        # Gerber footer
        content.append("M02*")  # End of file
        
        return "\n".join(content)
    
    def _generate_apertures(self, netlist: Dict[str, Any], layer: ExportLayer) -> List[str]:
        """Generate aperture definitions."""
        apertures = []
        
        # Standard apertures for traces and pads
        apertures.append(f"%ADD{self.aperture_count}C,0.1000*%")  # 0.1mm circle
        self.apertures["trace_thin"] = self.aperture_count
        self.aperture_count += 1
        
        apertures.append(f"%ADD{self.aperture_count}C,0.2000*%")  # 0.2mm circle
        self.apertures["trace_medium"] = self.aperture_count
        self.aperture_count += 1
        
        apertures.append(f"%ADD{self.aperture_count}C,0.5000*%")  # 0.5mm circle
        self.apertures["via"] = self.aperture_count
        self.aperture_count += 1
        
        apertures.append(f"%ADD{self.aperture_count}R,1.5000X1.0000*%")  # Rectangle pad
        self.apertures["pad_rect"] = self.aperture_count
        self.aperture_count += 1
        
        return apertures
    
    def _generate_layer_data(self, netlist: Dict[str, Any], layer: ExportLayer) -> List[str]:
        """Generate geometric data for the layer."""
        data = []
        
        # Set default aperture
        data.append(f"G04 Layer: {layer.name}*")
        data.append("G01*")  # Linear interpolation mode
        data.append(f"D{self.apertures['trace_medium']}*")  # Select aperture
        
        # Draw components on this layer
        components = netlist.get('components', [])
        for component in components:
            if component.get('layer') == layer.layer_id:
                comp_data = self._draw_component(component, layer)
                data.extend(comp_data)
        
        # Draw traces/routes on this layer
        routes = netlist.get('routes', [])
        for route in routes:
            for segment in route.get('segments', []):
                if segment.get('layer') == layer.layer_id:
                    trace_data = self._draw_trace(segment, layer)
                    data.extend(trace_data)
        
        return data
    
    def _draw_component(self, component: Dict[str, Any], layer: ExportLayer) -> List[str]:
        """Draw component footprint."""
        data = []
        x = int(component['x'] * 1000000)  # Convert to Gerber units (micrometers)
        y = int(component['y'] * 1000000)
        
        # Draw component pins
        for pin in component.get('pins', []):
            if pin.get('layer') == layer.layer_id:
                pin_x = int(pin['x'] * 1000000)
                pin_y = int(pin['y'] * 1000000)
                
                # Flash aperture at pin location
                data.append(f"X{pin_x}Y{pin_y}D03*")
        
        return data
    
    def _draw_trace(self, segment: Dict[str, Any], layer: ExportLayer) -> List[str]:
        """Draw trace segment."""
        data = []
        
        start_x = int(segment['start']['x'] * 1000000)
        start_y = int(segment['start']['y'] * 1000000)
        end_x = int(segment['end']['x'] * 1000000)
        end_y = int(segment['end']['y'] * 1000000)
        
        # Move to start point
        data.append(f"X{start_x}Y{start_y}D02*")
        # Draw to end point
        data.append(f"X{end_x}Y{end_y}D01*")
        
        return data
    
    def _generate_drill_file(self, netlist: Dict[str, Any]) -> str:
        """Generate Excellon drill file."""
        content = []
        
        # Header
        content.append("M48")
        content.append("INCH")
        content.append("T1C0.0315")  # Tool 1, 0.8mm diameter
        content.append("T2C0.0394")  # Tool 2, 1.0mm diameter
        content.append("%")
        content.append("G90")  # Absolute mode
        content.append("G05")  # Drill mode
        content.append("T1")   # Select tool 1
        
        # Drill holes for vias and component holes
        components = netlist.get('components', [])
        for component in components:
            for pin in component.get('pins', []):
                if pin.get('type') == 'through_hole':
                    x = pin['x']
                    y = pin['y']
                    content.append(f"X{x:.4f}Y{y:.4f}")
        
        # End of file
        content.append("M30")
        
        return "\n".join(content)
    
    def _get_gerber_extension(self, layer_type: LayerType) -> str:
        """Get appropriate file extension for layer type."""
        extensions = {
            LayerType.COPPER: ".cmp",
            LayerType.SOLDERMASK: ".stc",
            LayerType.SILKSCREEN: ".pls",
            LayerType.PASTE: ".crc",
            LayerType.DRILL: ".drl",
            LayerType.MECHANICAL: ".gm1"
        }
        return extensions.get(layer_type, ".gbr")


class SVGExporter:
    """SVG format exporter."""
    
    def __init__(self, options: ExportOptions):
        self.options = options
    
    def export(self, netlist: Dict[str, Any], layers: List[ExportLayer]) -> bytes:
        """Export to SVG format."""
        if not SVG_AVAILABLE:
            raise ImportError("svgwrite library not available")
        
        # Calculate board dimensions
        board_dims = netlist.get('board_dimensions', {'width': 100, 'height': 80})
        width = board_dims['width'] * self.options.scale
        height = board_dims['height'] * self.options.scale
        
        # Create SVG drawing
        dwg = svgwrite.Drawing(
            size=(f"{width}mm", f"{height}mm"),
            viewBox=f"0 0 {width} {height}"
        )
        
        # Add styles
        dwg.defs.add(dwg.style("""
            .copper { fill: #B87333; stroke: #8B4513; stroke-width: 0.1; }
            .soldermask { fill: #2E8B57; opacity: 0.8; }
            .silkscreen { fill: white; stroke: white; stroke-width: 0.1; }
            .drill { fill: black; }
        """))
        
        # Draw layers in order
        for layer in sorted(layers, key=lambda l: l.layer_id):
            if not layer.enabled:
                continue
            
            layer_group = dwg.g(class_=layer.type.value)
            
            # Draw components
            self._draw_svg_components(dwg, layer_group, netlist, layer)
            
            # Draw traces
            self._draw_svg_traces(dwg, layer_group, netlist, layer)
            
            dwg.add(layer_group)
        
        # Draw board outline
        if self.options.board_outline:
            outline = dwg.rect(
                insert=(0, 0),
                size=(width, height),
                fill="none",
                stroke="black",
                stroke_width="0.2"
            )
            dwg.add(outline)
        
        return dwg.tostring().encode('utf-8')
    
    def _draw_svg_components(self, dwg, group, netlist: Dict[str, Any], layer: ExportLayer):
        """Draw components in SVG."""
        components = netlist.get('components', [])
        for component in components:
            if component.get('layer') == layer.layer_id:
                x = component['x'] * self.options.scale
                y = component['y'] * self.options.scale
                
                # Draw component outline
                comp_rect = dwg.rect(
                    insert=(x - 2, y - 1),
                    size=(4, 2),
                    fill=layer.color,
                    opacity=0.7
                )
                group.add(comp_rect)
                
                # Draw pins
                for pin in component.get('pins', []):
                    if pin.get('layer') == layer.layer_id:
                        pin_x = pin['x'] * self.options.scale
                        pin_y = pin['y'] * self.options.scale
                        
                        pin_circle = dwg.circle(
                            center=(pin_x, pin_y),
                            r=0.3,
                            fill=layer.color
                        )
                        group.add(pin_circle)
    
    def _draw_svg_traces(self, dwg, group, netlist: Dict[str, Any], layer: ExportLayer):
        """Draw traces in SVG."""
        routes = netlist.get('routes', [])
        for route in routes:
            for segment in route.get('segments', []):
                if segment.get('layer') == layer.layer_id:
                    start_x = segment['start']['x'] * self.options.scale
                    start_y = segment['start']['y'] * self.options.scale
                    end_x = segment['end']['x'] * self.options.scale
                    end_y = segment['end']['y'] * self.options.scale
                    
                    trace_line = dwg.line(
                        start=(start_x, start_y),
                        end=(end_x, end_y),
                        stroke=layer.color,
                        stroke_width=segment.get('width', 0.2)
                    )
                    group.add(trace_line)


class PDFExporter:
    """PDF format exporter."""
    
    def __init__(self, options: ExportOptions):
        self.options = options
    
    def export(self, netlist: Dict[str, Any], layers: List[ExportLayer]) -> bytes:
        """Export to PDF format."""
        if not PDF_AVAILABLE:
            raise ImportError("reportlab library not available")
        
        buffer = io.BytesIO()
        
        # Set page size
        if self.options.pdf_page_size == "A4":
            page_size = A4
        else:
            page_size = letter
        
        # Create PDF canvas
        c = canvas.Canvas(buffer, pagesize=page_size)
        
        # Add metadata
        c.setTitle(self.options.pdf_title or netlist.get('project_name', 'PCB Design'))
        c.setAuthor(self.options.pdf_author or 'PCB Routing AI Agent')
        
        # Calculate scaling to fit page
        board_dims = netlist.get('board_dimensions', {'width': 100, 'height': 80})
        page_width, page_height = page_size
        
        scale_x = (page_width - 100) / board_dims['width']
        scale_y = (page_height - 100) / board_dims['height']
        scale = min(scale_x, scale_y) * self.options.scale
        
        # Center the design on page
        offset_x = (page_width - board_dims['width'] * scale) / 2
        offset_y = (page_height - board_dims['height'] * scale) / 2
        
        # Draw layers
        for layer in layers:
            if not layer.enabled:
                continue
            
            # Set layer color
            color = self._hex_to_rgb(layer.color)
            c.setStrokeColorRGB(*color)
            c.setFillColorRGB(*color)
            
            # Draw components
            self._draw_pdf_components(c, netlist, layer, scale, offset_x, offset_y)
            
            # Draw traces
            self._draw_pdf_traces(c, netlist, layer, scale, offset_x, offset_y)
        
        # Draw board outline
        if self.options.board_outline:
            c.setStrokeColorRGB(0, 0, 0)
            c.setLineWidth(1)
            c.rect(
                offset_x,
                offset_y,
                board_dims['width'] * scale,
                board_dims['height'] * scale,
                fill=0
            )
        
        # Add title
        if self.options.pdf_title:
            c.setFont("Helvetica-Bold", 16)
            c.setFillColorRGB(0, 0, 0)
            c.drawString(50, page_height - 50, self.options.pdf_title)
        
        c.save()
        return buffer.getvalue()
    
    def _draw_pdf_components(self, c, netlist: Dict[str, Any], layer: ExportLayer, scale: float, offset_x: float, offset_y: float):
        """Draw components in PDF."""
        components = netlist.get('components', [])
        for component in components:
            if component.get('layer') == layer.layer_id:
                x = offset_x + component['x'] * scale
                y = offset_y + component['y'] * scale
                
                # Draw component rectangle
                c.rect(x - 2, y - 1, 4, 2, fill=1)
                
                # Draw pins
                for pin in component.get('pins', []):
                    if pin.get('layer') == layer.layer_id:
                        pin_x = offset_x + pin['x'] * scale
                        pin_y = offset_y + pin['y'] * scale
                        c.circle(pin_x, pin_y, 0.5, fill=1)
    
    def _draw_pdf_traces(self, c, netlist: Dict[str, Any], layer: ExportLayer, scale: float, offset_x: float, offset_y: float):
        """Draw traces in PDF."""
        routes = netlist.get('routes', [])
        for route in routes:
            for segment in route.get('segments', []):
                if segment.get('layer') == layer.layer_id:
                    start_x = offset_x + segment['start']['x'] * scale
                    start_y = offset_y + segment['start']['y'] * scale
                    end_x = offset_x + segment['end']['x'] * scale
                    end_y = offset_y + segment['end']['y'] * scale
                    
                    c.setLineWidth(segment.get('width', 0.2) * scale)
                    c.line(start_x, start_y, end_x, end_y)
    
    def _hex_to_rgb(self, hex_color: str) -> Tuple[float, float, float]:
        """Convert hex color to RGB tuple."""
        hex_color = hex_color.lstrip('#')
        return tuple(int(hex_color[i:i+2], 16) / 255.0 for i in (0, 2, 4))


class DXFExporter:
    """DXF format exporter."""
    
    def __init__(self, options: ExportOptions):
        self.options = options
    
    def export(self, netlist: Dict[str, Any], layers: List[ExportLayer]) -> bytes:
        """Export to DXF format."""
        if not DXF_AVAILABLE:
            raise ImportError("ezdxf library not available")
        
        # Create new DXF document
        doc = ezdxf.new(self.options.dxf_version)
        msp = doc.modelspace()
        
        # Create layers in DXF
        for layer in layers:
            if layer.enabled:
                doc.layers.new(
                    name=layer.name,
                    dxfattribs={'color': self._color_to_autocad(layer.color)}
                )
        
        # Draw board outline
        if self.options.board_outline:
            board_dims = netlist.get('board_dimensions', {'width': 100, 'height': 80})
            outline_points = [
                (0, 0),
                (board_dims['width'], 0),
                (board_dims['width'], board_dims['height']),
                (0, board_dims['height']),
                (0, 0)
            ]
            msp.add_lwpolyline(outline_points, dxfattribs={'layer': 'Board_Outline'})
        
        # Draw components and traces
        for layer in layers:
            if not layer.enabled:
                continue
            
            # Draw components
            self._draw_dxf_components(msp, netlist, layer)
            
            # Draw traces
            self._draw_dxf_traces(msp, netlist, layer)
        
        # Save to bytes
        buffer = io.BytesIO()
        doc.write(buffer)
        return buffer.getvalue()
    
    def _draw_dxf_components(self, msp, netlist: Dict[str, Any], layer: ExportLayer):
        """Draw components in DXF."""
        components = netlist.get('components', [])
        for component in components:
            if component.get('layer') == layer.layer_id:
                x, y = component['x'], component['y']
                
                # Draw component outline
                points = [
                    (x - 2, y - 1),
                    (x + 2, y - 1),
                    (x + 2, y + 1),
                    (x - 2, y + 1),
                    (x - 2, y - 1)
                ]
                msp.add_lwpolyline(points, dxfattribs={'layer': layer.name})
                
                # Draw pins
                for pin in component.get('pins', []):
                    if pin.get('layer') == layer.layer_id:
                        msp.add_circle(
                            center=(pin['x'], pin['y']),
                            radius=0.3,
                            dxfattribs={'layer': layer.name}
                        )
    
    def _draw_dxf_traces(self, msp, netlist: Dict[str, Any], layer: ExportLayer):
        """Draw traces in DXF."""
        routes = netlist.get('routes', [])
        for route in routes:
            for segment in route.get('segments', []):
                if segment.get('layer') == layer.layer_id:
                    start = (segment['start']['x'], segment['start']['y'])
                    end = (segment['end']['x'], segment['end']['y'])
                    
                    msp.add_line(
                        start=start,
                        end=end,
                        dxfattribs={'layer': layer.name}
                    )
    
    def _color_to_autocad(self, hex_color: str) -> int:
        """Convert hex color to AutoCAD color index."""
        # Simplified color mapping
        color_map = {
            '#FF0000': 1,  # Red
            '#FFFF00': 2,  # Yellow
            '#00FF00': 3,  # Green
            '#00FFFF': 4,  # Cyan
            '#0000FF': 5,  # Blue
            '#FF00FF': 6,  # Magenta
            '#000000': 7,  # Black/White
        }
        return color_map.get(hex_color.upper(), 7)


class FormatImporter:
    """Universal format importer."""
    
    def __init__(self, options: ImportOptions):
        self.options = options
    
    def import_file(self, file_path: str, file_data: bytes = None) -> ImportResult:
        """Import file based on format."""
        try:
            if self.options.format == ImportFormat.KICAD:
                return self._import_kicad(file_path, file_data)
            elif self.options.format == ImportFormat.EAGLE:
                return self._import_eagle(file_path, file_data)
            elif self.options.format == ImportFormat.ORCAD:
                return self._import_orcad(file_path, file_data)
            elif self.options.format == ImportFormat.ALLEGRO:
                return self._import_allegro(file_path, file_data)
            elif self.options.format == ImportFormat.JSON:
                return self._import_json(file_path, file_data)
            else:
                return ImportResult(
                    success=False,
                    format=self.options.format,
                    errors=[f"Unsupported import format: {self.options.format}"]
                )
        except Exception as e:
            return ImportResult(
                success=False,
                format=self.options.format,
                errors=[f"Import failed: {str(e)}"]
            )
    
    def _import_kicad(self, file_path: str, file_data: bytes) -> ImportResult:
        """Import KiCad PCB file (.kicad_pcb)."""
        try:
            if file_data:
                content = file_data.decode('utf-8')
            else:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            
            # Parse KiCad S-expression format
            netlist = self._parse_kicad_content(content)
            
            return ImportResult(
                success=True,
                format=ImportFormat.KICAD,
                netlist=netlist,
                components=netlist.get('components', []),
                nets=netlist.get('nets', []),
                layers=netlist.get('layers', []),
                metadata={'source': 'KiCad', 'version': 'detected'}
            )
            
        except Exception as e:
            return ImportResult(
                success=False,
                format=ImportFormat.KICAD,
                errors=[f"KiCad import failed: {str(e)}"]
            )
    
    def _import_eagle(self, file_path: str, file_data: bytes) -> ImportResult:
        """Import Eagle PCB file (.brd)."""
        try:
            if file_data:
                content = file_data.decode('utf-8')
            else:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            
            # Parse Eagle XML format
            netlist = self._parse_eagle_xml(content)
            
            return ImportResult(
                success=True,
                format=ImportFormat.EAGLE,
                netlist=netlist,
                components=netlist.get('components', []),
                nets=netlist.get('nets', []),
                layers=netlist.get('layers', []),
                metadata={'source': 'Eagle', 'version': 'detected'}
            )
            
        except Exception as e:
            return ImportResult(
                success=False,
                format=ImportFormat.EAGLE,
                errors=[f"Eagle import failed: {str(e)}"]
            )
    
    def _import_orcad(self, file_path: str, file_data: bytes) -> ImportResult:
        """Import OrCAD file (.max, .dsn)."""
        # Simplified OrCAD import - would need specialized parser
        return ImportResult(
            success=False,
            format=ImportFormat.ORCAD,
            errors=["OrCAD import not yet implemented"]
        )
    
    def _import_allegro(self, file_path: str, file_data: bytes) -> ImportResult:
        """Import Allegro file (.brd)."""
        # Simplified Allegro import - would need specialized parser
        return ImportResult(
            success=False,
            format=ImportFormat.ALLEGRO,
            errors=["Allegro import not yet implemented"]
        )
    
    def _import_json(self, file_path: str, file_data: bytes) -> ImportResult:
        """Import JSON netlist file."""
        try:
            if file_data:
                content = file_data.decode('utf-8')
            else:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read()
            
            netlist = json.loads(content)
            
            return ImportResult(
                success=True,
                format=ImportFormat.JSON,
                netlist=netlist,
                components=netlist.get('components', []),
                nets=netlist.get('nets', []),
                layers=netlist.get('layers', []),
                metadata={'source': 'JSON', 'imported_at': datetime.now().isoformat()}
            )
            
        except Exception as e:
            return ImportResult(
                success=False,
                format=ImportFormat.JSON,
                errors=[f"JSON import failed: {str(e)}"]
            )
    
    def _parse_kicad_content(self, content: str) -> Dict[str, Any]:
        """Parse KiCad S-expression content."""
        # Simplified parser - production version would use proper S-expression parser
        netlist = {
            'project_name': 'KiCad_Import',
            'components': [],
            'nets': [],
            'layers': [],
            'board_dimensions': {'width': 100, 'height': 80, 'thickness': 1.6}
        }
        
        # Extract basic information using regex
        # This is a simplified approach - real parser would be more robust
        
        # Find modules/footprints
        module_pattern = r'\(module\s+([^\s]+)\s+.*?\(at\s+([\d.-]+)\s+([\d.-]+).*?\)'
        modules = re.findall(module_pattern, content, re.DOTALL)
        
        for i, (footprint, x, y) in enumerate(modules):
            component = {
                'component_id': f'comp_{i}',
                'reference': f'U{i}',
                'type': 'generic',
                'x': float(x),
                'y': float(y),
                'rotation': 0.0,
                'layer': 0,
                'pins': []
            }
            netlist['components'].append(component)
        
        # Add default layers
        default_layers = [
            {'layer_id': 0, 'name': 'F.Cu', 'type': 'signal', 'visible': True},
            {'layer_id': 1, 'name': 'B.Cu', 'type': 'signal', 'visible': True},
            {'layer_id': 31, 'name': 'F.Mask', 'type': 'soldermask', 'visible': True},
            {'layer_id': 32, 'name': 'B.Mask', 'type': 'soldermask', 'visible': True}
        ]
        netlist['layers'] = default_layers
        
        return netlist
    
    def _parse_eagle_xml(self, content: str) -> Dict[str, Any]:
        """Parse Eagle XML content."""
        try:
            root = ET.fromstring(content)
            
            netlist = {
                'project_name': 'Eagle_Import',
                'components': [],
                'nets': [],
                'layers': [],
                'board_dimensions': {'width': 100, 'height': 80, 'thickness': 1.6}
            }
            
            # Parse layers
            layers_elem = root.find('.//layers')
            if layers_elem is not None:
                for i, layer_elem in enumerate(layers_elem.findall('layer')):
                    layer = {
                        'layer_id': int(layer_elem.get('number', i)),
                        'name': layer_elem.get('name', f'Layer_{i}'),
                        'type': 'signal',
                        'visible': True
                    }
                    netlist['layers'].append(layer)
            
            # Parse elements (components)
            elements = root.findall('.//element')
            for i, elem in enumerate(elements):
                component = {
                    'component_id': f'comp_{i}',
                    'reference': elem.get('name', f'U{i}'),
                    'type': elem.get('package', 'generic'),
                    'x': float(elem.get('x', 0)),
                    'y': float(elem.get('y', 0)),
                    'rotation': float(elem.get('rot', '0').replace('R', '')),
                    'layer': 1,  # Default to top layer
                    'pins': []
                }
                netlist['components'].append(component)
            
            return netlist
            
        except ET.ParseError as e:
            raise ValueError(f"Invalid Eagle XML: {str(e)}")


class ExportService:
    """Main export/import service."""
    
    def __init__(self):
        self.temp_dir = tempfile.gettempdir()
    
    def export_design(self, netlist: Dict[str, Any], options: ExportOptions) -> ExportResult:
        """Export PCB design to specified format."""
        start_time = datetime.now()
        
        try:
            # Prepare layers
            layers = options.layers
            if not layers:
                layers = self._get_default_layers(netlist)
            
            # Export based on format
            if options.format == ExportFormat.GERBER:
                result = self._export_gerber(netlist, layers, options)
            elif options.format == ExportFormat.SVG:
                result = self._export_svg(netlist, layers, options)
            elif options.format == ExportFormat.PDF:
                result = self._export_pdf(netlist, layers, options)
            elif options.format == ExportFormat.PNG:
                result = self._export_png(netlist, layers, options)
            elif options.format == ExportFormat.DXF:
                result = self._export_dxf(netlist, layers, options)
            elif options.format == ExportFormat.JSON:
                result = self._export_json(netlist, options)
            else:
                return ExportResult(
                    success=False,
                    format=options.format,
                    errors=[f"Unsupported export format: {options.format}"]
                )
            
            # Calculate processing time
            processing_time = (datetime.now() - start_time).total_seconds()
            result.processing_time = processing_time
            
            # Generate preview if requested
            if options.generate_preview and result.success:
                preview_data = self._generate_preview(netlist, layers, options)
                result.preview_data = preview_data
            
            return result
            
        except Exception as e:
            return ExportResult(
                success=False,
                format=options.format,
                errors=[f"Export failed: {str(e)}"],
                processing_time=(datetime.now() - start_time).total_seconds()
            )
    
    def import_design(self, file_path: str, options: ImportOptions, file_data: bytes = None) -> ImportResult:
        """Import PCB design from file."""
        importer = FormatImporter(options)
        return importer.import_file(file_path, file_data)
    
    def _export_gerber(self, netlist: Dict[str, Any], layers: List[ExportLayer], options: ExportOptions) -> ExportResult:
        """Export to Gerber format."""
        exporter = GerberExporter(options)
        gerber_files = exporter.export(netlist, layers)
        
        # Create ZIP archive with all Gerber files
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for filename, content in gerber_files.items():
                zipf.writestr(filename, content)
        
        file_data = zip_buffer.getvalue()
        
        return ExportResult(
            success=True,
            format=ExportFormat.GERBER,
            file_data=file_data,
            file_size=len(file_data),
            metadata={
                'files_count': len(gerber_files),
                'files': list(gerber_files.keys()),
                'precision': options.gerber_precision
            }
        )
    
    def _export_svg(self, netlist: Dict[str, Any], layers: List[ExportLayer], options: ExportOptions) -> ExportResult:
        """Export to SVG format."""
        exporter = SVGExporter(options)
        svg_data = exporter.export(netlist, layers)
        
        return ExportResult(
            success=True,
            format=ExportFormat.SVG,
            file_data=svg_data,
            file_size=len(svg_data),
            metadata={
                'scale': options.scale, 
                'units': options.units,
                'responsive': options.svg_responsive,
                'layers_exported': len([l for l in layers if l.enabled])
            }
        )
    
    def _export_png(self, netlist: Dict[str, Any], layers: List[ExportLayer], options: ExportOptions) -> ExportResult:
        """Export to PNG format."""
        try:
            # Calculate dimensions
            board_dims = netlist.get('board_dimensions', {'width': 100, 'height': 80})
            
            if options.page_size == "Custom":
                page_width_mm = options.custom_width
                page_height_mm = options.custom_height
            elif options.page_size == "A4":
                page_width_mm, page_height_mm = 210, 297
            elif options.page_size == "A3":
                page_width_mm, page_height_mm = 297, 420
            else:
                page_width_mm, page_height_mm = 215.9, 279.4  # Letter
            
            # Convert to pixels
            width_px = int(page_width_mm * options.dpi / 25.4)
            height_px = int(page_height_mm * options.dpi / 25.4)
            
            # Create image
            mode = 'RGBA' if options.png_transparent else 'RGB'
            bg_color = (255, 255, 255, 0) if options.png_transparent else options.background_color
            
            image = Image.new(mode, (width_px, height_px), bg_color)
            draw = ImageDraw.Draw(image)
            
            # Calculate scaling
            pixels_per_mm = options.dpi / 25.4
            margin_px = options.margin * pixels_per_mm
            
            available_width = width_px - 2 * margin_px
            available_height = height_px - 2 * margin_px
            
            scale_x = available_width / (board_dims['width'] * pixels_per_mm)
            scale_y = available_height / (board_dims['height'] * pixels_per_mm)
            scale = min(scale_x, scale_y) * options.scale
            
            # Center the PCB
            pcb_width_px = board_dims['width'] * pixels_per_mm * scale
            pcb_height_px = board_dims['height'] * pixels_per_mm * scale
            
            offset_x = (width_px - pcb_width_px) / 2
            offset_y = (height_px - pcb_height_px) / 2
            
            # Draw board outline
            if options.board_outline:
                x1, y1 = int(offset_x), int(offset_y)
                x2, y2 = int(offset_x + pcb_width_px), int(offset_y + pcb_height_px)
                draw.rectangle([x1, y1, x2, y2], outline="#FF00FF", width=2)
            
            # Draw components
            if options.show_components:
                components = netlist.get('components', [])
                for comp in components:
                    comp_x = offset_x + comp.get('x', 0) * pixels_per_mm * scale
                    comp_y = offset_y + comp.get('y', 0) * pixels_per_mm * scale
                    comp_size = 5 * scale
                    
                    comp_type = comp.get('type', 'unknown')
                    if comp_type == 'resistor':
                        draw.rectangle(
                            [comp_x - comp_size, comp_y - comp_size/2, comp_x + comp_size, comp_y + comp_size/2],
                            fill="#2F4F4F", outline="#000000", width=1
                        )
                    elif comp_type == 'ic':
                        draw.rectangle(
                            [comp_x - comp_size*1.5, comp_y - comp_size, comp_x + comp_size*1.5, comp_y + comp_size],
                            fill="#2F4F4F", outline="#000000", width=1
                        )
                    else:
                        draw.ellipse(
                            [comp_x - comp_size/2, comp_y - comp_size/2, comp_x + comp_size/2, comp_y + comp_size/2],
                            fill="#2F4F4F", outline="#000000", width=1
                        )
            
            # Add title
            if options.pdf_title:
                try:
                    font = ImageFont.truetype("arial.ttf", int(20 * options.text_scale))
                except:
                    font = ImageFont.load_default()
                
                title_bbox = draw.textbbox((0, 0), options.pdf_title, font=font)
                title_width = title_bbox[2] - title_bbox[0]
                draw.text((width_px//2 - title_width//2, 20), options.pdf_title, fill="#000000", font=font)
            
            # Convert to bytes
            buffer = io.BytesIO()
            image.save(buffer, format='PNG', dpi=(options.dpi, options.dpi))
            buffer.seek(0)
            png_data = buffer.getvalue()
            
            return ExportResult(
                success=True,
                format=ExportFormat.PNG,
                file_data=png_data,
                file_size=len(png_data),
                metadata={
                    'dpi': options.dpi,
                    'dimensions': f'{width_px}x{height_px}',
                    'transparent': options.png_transparent,
                    'scale': options.scale
                }
            )
            
        except Exception as e:
            return ExportResult(
                success=False,
                format=ExportFormat.PNG,
                errors=[f"PNG export failed: {str(e)}"]
            )
    
    def _export_pdf(self, netlist: Dict[str, Any], layers: List[ExportLayer], options: ExportOptions) -> ExportResult:
        """Export to PDF format."""
        exporter = PDFExporter(options)
        pdf_data = exporter.export(netlist, layers)
        
        return ExportResult(
            success=True,
            format=ExportFormat.PDF,
            file_data=pdf_data,
            file_size=len(pdf_data),
            metadata={
                'page_size': options.pdf_page_size,
                'title': options.pdf_title,
                'author': options.pdf_author
            }
        )
    
    def _export_dxf(self, netlist: Dict[str, Any], layers: List[ExportLayer], options: ExportOptions) -> ExportResult:
        """Export to DXF format."""
        exporter = DXFExporter(options)
        dxf_data = exporter.export(netlist, layers)
        
        return ExportResult(
            success=True,
            format=ExportFormat.DXF,
            file_data=dxf_data,
            file_size=len(dxf_data),
            metadata={'version': options.dxf_version, 'units': options.dxf_units}
        )
    
    def _export_json(self, netlist: Dict[str, Any], options: ExportOptions) -> ExportResult:
        """Export to JSON format."""
        # Add export metadata
        export_data = {
            'exported_at': datetime.now().isoformat(),
            'export_options': asdict(options),
            'netlist': netlist
        }
        
        json_data = json.dumps(export_data, indent=2).encode('utf-8')
        
        return ExportResult(
            success=True,
            format=ExportFormat.JSON,
            file_data=json_data,
            file_size=len(json_data),
            metadata={'encoding': 'utf-8', 'indent': 2}
        )
    
    def _get_default_layers(self, netlist: Dict[str, Any]) -> List[ExportLayer]:
        """Generate default export layers from netlist."""
        layers = []
        
        for layer_data in netlist.get('layers', []):
            layer_type = LayerType.COPPER  # Default
            if 'mask' in layer_data['name'].lower():
                layer_type = LayerType.SOLDERMASK
            elif 'silk' in layer_data['name'].lower():
                layer_type = LayerType.SILKSCREEN
            
            export_layer = ExportLayer(
                layer_id=layer_data['layer_id'],
                name=layer_data['name'],
                type=layer_type,
                enabled=layer_data.get('visible', True),
                color='#B87333' if layer_type == LayerType.COPPER else '#2E8B57'
            )
            layers.append(export_layer)
        
        return layers
    
    def _generate_preview(self, netlist: Dict[str, Any], layers: List[ExportLayer], options: ExportOptions) -> str:
        """Generate base64-encoded preview image."""
        try:
            # Create a simple SVG preview
            board_dims = netlist.get('board_dimensions', {'width': 100, 'height': 80})
            components = netlist.get('components', [])
            
            # Scale to fit preview dimensions
            scale_x = (options.preview_width - 100) / board_dims['width']
            scale_y = (options.preview_height - 100) / board_dims['height']
            scale = min(scale_x, scale_y)
            
            preview_svg = f'<svg width="{options.preview_width}" height="{options.preview_height}" xmlns="http://www.w3.org/2000/svg">'
            
            # Background
            preview_svg += f'<rect width="100%" height="100%" fill="{options.background_color}"/>'
            
            # Board outline
            if options.board_outline:
                board_x = (options.preview_width - board_dims['width'] * scale) / 2
                board_y = (options.preview_height - board_dims['height'] * scale) / 2
                preview_svg += f'<rect x="{board_x}" y="{board_y}" width="{board_dims["width"] * scale}" height="{board_dims["height"] * scale}" fill="#006400" stroke="#00FFFF" stroke-width="2" opacity="0.3"/>'
            
            # Components
            if options.show_components and components:
                for comp in components[:20]:  # Limit for preview
                    comp_x = (options.preview_width - board_dims['width'] * scale) / 2 + comp.get('x', 0) * scale
                    comp_y = (options.preview_height - board_dims['height'] * scale) / 2 + comp.get('y', 0) * scale
                    comp_size = 4 * scale
                    
                    comp_type = comp.get('type', 'unknown')
                    if comp_type == 'resistor':
                        preview_svg += f'<rect x="{comp_x - comp_size}" y="{comp_y - comp_size/2}" width="{comp_size*2}" height="{comp_size}" fill="#2F4F4F" stroke="#000" stroke-width="0.5"/>'
                    elif comp_type == 'ic':
                        preview_svg += f'<rect x="{comp_x - comp_size*1.5}" y="{comp_y - comp_size}" width="{comp_size*3}" height="{comp_size*2}" fill="#2F4F4F" stroke="#000" stroke-width="0.5"/>'
                    else:
                        preview_svg += f'<circle cx="{comp_x}" cy="{comp_y}" r="{comp_size/2}" fill="#2F4F4F" stroke="#000" stroke-width="0.5"/>'
            
            # Title
            preview_svg += f'<text x="{options.preview_width//2}" y="30" text-anchor="middle" fill="#333" font-family="Arial" font-size="14" font-weight="bold">PCB Preview - {options.format.value.upper()}</text>'
            
            # Layer info
            if layers:
                layer_info = f"Layers: {len([l for l in layers if l.enabled])}/{len(layers)}"
                preview_svg += f'<text x="10" y="{options.preview_height - 10}" fill="#666" font-family="Arial" font-size="10">{layer_info}</text>'
            
            preview_svg += '</svg>'
            
            return base64.b64encode(preview_svg.encode()).decode()
            
        except Exception as e:
            # Fallback to simple placeholder
            placeholder_svg = f"""
            <svg width="{options.preview_width}" height="{options.preview_height}" xmlns="http://www.w3.org/2000/svg">
                <rect width="100%" height="100%" fill="#f0f0f0"/>
                <text x="{options.preview_width//2}" y="{options.preview_height//2}" text-anchor="middle" fill="#333" font-family="Arial" font-size="16">Preview Error</text>
            </svg>
            """
            return base64.b64encode(placeholder_svg.encode()).decode()


# Global export service instance
export_service = ExportService()


def get_export_service() -> ExportService:
    """Get the global export service instance."""
    return export_service