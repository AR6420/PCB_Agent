import React, { useState } from 'react';
import SExpressionPreview from './SExpressionPreview';

// Example usage of the enhanced S-Expression Preview component
const SExpressionPreviewExample: React.FC = () => {
  const [isVisible, setIsVisible] = useState(false);

  const sampleSExpression = `(kicad_sch (version 20230819) (generator "BOM Converter")
  (uuid "12345678-1234-1234-1234-123456789abc")
  (paper "A4")
  (title_block
    (title "Sample Schematic")
    (company "Example Corporation")
    (date "2024-01-01")
    (rev "1.0")
  )
  (lib_symbols
    (symbol "Device:R" (property "Reference" "R") (property "Value" "R"))
    (symbol "Device:C" (property "Reference" "C") (property "Value" "C"))
    (symbol "Device:L" (property "Reference" "L") (property "Value" "L"))
  )
  (symbol (lib_id "Device:R_Small") (at 50.8 50.8 0) (unit 1)
    (property "Reference" "R1" (at 50.8 48.26 0))
    (property "Value" "10kΩ" (at 50.8 53.34 0))
    (property "Footprint" "Resistor_SMD:R_0805_2012Metric" (at 50.8 50.8 0))
    (property "Datasheet" "~" (at 50.8 50.8 0))
    (property "Description" "Resistor 10kΩ ±1% 0805" (at 50.8 50.8 0))
  )
  (symbol (lib_id "Device:C_Small") (at 63.5 50.8 0) (unit 1)
    (property "Reference" "C1" (at 63.5 48.26 0))
    (property "Value" "100nF" (at 63.5 53.34 0))
    (property "Footprint" "Capacitor_SMD:C_0805_2012Metric" (at 63.5 50.8 0))
    (property "Datasheet" "~" (at 63.5 50.8 0))
    (property "Description" "Capacitor 100nF ±10% 0805" (at 63.5 50.8 0))
  )
  (symbol (lib_id "Device:L_Small") (at 76.2 50.8 0) (unit 1)
    (property "Reference" "L1" (at 76.2 48.26 0))
    (property "Value" "10µH" (at 76.2 53.34 0))
    (property "Footprint" "Inductor_SMD:L_0805_2012Metric" (at 76.2 50.8 0))
    (property "Datasheet" "~" (at 76.2 50.8 0))
    (property "Description" "Inductor 10µH ±20% 0805" (at 76.2 50.8 0))
  )
  (wire (pts (xy 58.42 50.8) (xy 60.96 50.8)) (stroke (width 0) (type default)))
  (wire (pts (xy 66.04 50.8) (xy 73.66 50.8)) (stroke (width 0) (type default)))
  (sheet_instances
    (path "/" (page "1"))
  )
)`;

  const handleDownload = () => {
    const blob = new Blob([sampleSExpression], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'sample_schematic.kicad_sch';
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <div className="bg-white rounded-lg shadow-lg p-6">
        <h1 className="text-2xl font-bold text-gray-900 mb-4">
          Enhanced S-Expression Preview Component
        </h1>
        
        <div className="mb-6">
          <h2 className="text-lg font-semibold text-gray-800 mb-2">Features</h2>
          <ul className="list-disc list-inside space-y-1 text-gray-600">
            <li>🎨 <strong>Enhanced Syntax Highlighting</strong> - Color-coded KiCad keywords, strings, numbers, and component references</li>
            <li>📊 <strong>Real-time Validation</strong> - Immediate feedback on S-expression format compliance</li>
            <li>🔍 <strong>Advanced Search</strong> - Find and navigate through content with highlighted matches</li>
            <li>📏 <strong>Line Numbers</strong> - Toggle-able line numbers with validation indicators</li>
            <li>📈 <strong>File Statistics</strong> - Component count, symbol count, file size, and more</li>
            <li>⚙️ <strong>Customizable Settings</strong> - Font size, word wrap, syntax highlighting toggle</li>
            <li>🎯 <strong>Error Highlighting</strong> - Visual indicators for validation errors and warnings</li>
            <li>📋 <strong>Copy & Download</strong> - Easy content copying and file download</li>
            <li>🔄 <strong>Fullscreen Mode</strong> - Distraction-free viewing experience</li>
            <li>🎭 <strong>Interactive UI</strong> - Hover effects, tooltips, and responsive design</li>
          </ul>
        </div>

        <div className="mb-6">
          <h2 className="text-lg font-semibold text-gray-800 mb-2">Validation Features</h2>
          <ul className="list-disc list-inside space-y-1 text-gray-600">
            <li>✅ <strong>Syntax Validation</strong> - Balanced parentheses, proper string escaping</li>
            <li>🏗️ <strong>Structure Validation</strong> - Required KiCad sections and format compliance</li>
            <li>🔗 <strong>Reference Validation</strong> - Component references, symbol libraries, footprints</li>
            <li>🆔 <strong>UUID Validation</strong> - Proper UUID format for all elements</li>
            <li>📦 <strong>Component Analysis</strong> - Duplicate detection, naming conventions</li>
            <li>⚠️ <strong>Multi-level Issues</strong> - Errors, warnings, and informational messages</li>
            <li>💡 <strong>Suggestions</strong> - Helpful recommendations for fixing issues</li>
          </ul>
        </div>

        <div className="mb-6">
          <h2 className="text-lg font-semibold text-gray-800 mb-2">Example Usage</h2>
          <pre className="bg-gray-100 p-4 rounded-lg overflow-x-auto text-sm">
{`<SExpressionPreview 
  content={sExpressionContent}
  filename="schematic.kicad_sch"
  isVisible={true}
  onClose={() => setIsVisible(false)}
  onDownload={handleDownload}
/>`}
          </pre>
        </div>

        <button
          onClick={() => setIsVisible(true)}
          className="bg-blue-600 text-white px-6 py-2 rounded-lg hover:bg-blue-700 transition-colors"
        >
          Open S-Expression Preview
        </button>
      </div>

      <SExpressionPreview
        content={sampleSExpression}
        filename="sample_schematic.kicad_sch"
        isVisible={isVisible}
        onClose={() => setIsVisible(false)}
        onDownload={handleDownload}
      />
    </div>
  );
};

export default SExpressionPreviewExample;