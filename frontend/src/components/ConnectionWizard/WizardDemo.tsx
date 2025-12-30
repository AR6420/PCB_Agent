import React, { useState } from 'react';
import { EnhancedConnectionWizard } from './EnhancedConnectionWizard';
import { Play, Code, Database, Zap } from 'lucide-react';

interface DemoComponentData {
  reference: string;
  value: string;
  description: string;
  footprint?: string;
  manufacturer?: string;
}

const DEMO_BOM_DATA: DemoComponentData[] = [
  {
    reference: "U1",
    value: "ATmega328P",
    description: "8-bit AVR Microcontroller",
    footprint: "TQFP-32",
    manufacturer: "Microchip"
  },
  {
    reference: "D1",
    value: "Red LED",
    description: "LED Red 5mm Through Hole",
    footprint: "LED_THT_D5.0mm",
    manufacturer: "Generic"
  },
  {
    reference: "D2",
    value: "Green LED", 
    description: "LED Green 5mm Through Hole",
    footprint: "LED_THT_D5.0mm",
    manufacturer: "Generic"
  },
  {
    reference: "R1",
    value: "330R",
    description: "Resistor 330 Ohm 1/4W",
    footprint: "R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
    manufacturer: "Generic"
  },
  {
    reference: "R2",
    value: "330R",
    description: "Resistor 330 Ohm 1/4W",
    footprint: "R_Axial_DIN0207_L6.3mm_D2.5mm_P7.62mm_Horizontal",
    manufacturer: "Generic"
  },
  {
    reference: "C1",
    value: "100nF",
    description: "Capacitor Ceramic 100nF 50V",
    footprint: "C_Disc_D3.0mm_W1.6mm_P2.50mm",
    manufacturer: "Generic"
  },
  {
    reference: "C2",
    value: "22pF",
    description: "Capacitor Ceramic 22pF 50V",
    footprint: "C_Disc_D3.0mm_W1.6mm_P2.50mm",
    manufacturer: "Generic"
  },
  {
    reference: "C3",
    value: "22pF",
    description: "Capacitor Ceramic 22pF 50V",
    footprint: "C_Disc_D3.0mm_W1.6mm_P2.50mm",
    manufacturer: "Generic"
  },
  {
    reference: "Y1",
    value: "16MHz",
    description: "Crystal Oscillator 16MHz",
    footprint: "Crystal_HC49-4H_Vertical",
    manufacturer: "Generic"
  },
  {
    reference: "SW1",
    value: "Push Button",
    description: "Tactile Switch SPST-NO",
    footprint: "SW_PUSH_6mm_H5mm",
    manufacturer: "Generic"
  }
];

export const WizardDemo: React.FC = () => {
  const [showWizard, setShowWizard] = useState(false);
  const [demoResults, setDemoResults] = useState<{
    connections: any[];
    sessionId: string;
  } | null>(null);

  const handleStartDemo = () => {
    setShowWizard(true);
    setDemoResults(null);
  };

  const handleWizardComplete = (connections: any[], sessionId: string) => {
    setDemoResults({ connections, sessionId });
    setShowWizard(false);
  };

  const handleSkipWizard = () => {
    console.log('Wizard skipped - proceeding with traditional BOM processing');
    setShowWizard(false);
  };

  if (showWizard) {
    return (
      <EnhancedConnectionWizard
        bomData={DEMO_BOM_DATA}
        projectName="Arduino-like Microcontroller Board"
        onWizardComplete={handleWizardComplete}
        onSkipWizard={handleSkipWizard}
        enableDebugMode={true}
      />
    );
  }

  return (
    <div className="max-w-4xl mx-auto p-6">
      <div className="bg-white rounded-lg shadow-sm border border-gray-200">
        <div className="p-6 border-b border-gray-100">
          <h1 className="text-2xl font-bold text-gray-900">
            Enhanced Connection Wizard Demo
          </h1>
          <p className="text-gray-600 mt-2">
            Experience the new AI-assisted connection management system with comprehensive
            session debugging, recovery, and developer tools.
          </p>
        </div>

        <div className="p-6">
          {/* Feature Highlights */}
          <div className="grid md:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
            <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 text-center">
              <Zap className="w-8 h-8 text-blue-600 mx-auto mb-2" />
              <h3 className="font-medium text-blue-900">Session Status</h3>
              <p className="text-sm text-blue-700 mt-1">
                Real-time session monitoring with activity tracking
              </p>
            </div>

            <div className="bg-green-50 border border-green-200 rounded-lg p-4 text-center">
              <Code className="w-8 h-8 text-green-600 mx-auto mb-2" />
              <h3 className="font-medium text-green-900">Developer Tools</h3>
              <p className="text-sm text-green-700 mt-1">
                API call tracking, session debugging, and log export
              </p>
            </div>

            <div className="bg-purple-50 border border-purple-200 rounded-lg p-4 text-center">
              <Database className="w-8 h-8 text-purple-600 mx-auto mb-2" />
              <h3 className="font-medium text-purple-900">Session Recovery</h3>
              <p className="text-sm text-purple-700 mt-1">
                Automatic save/restore with localStorage persistence
              </p>
            </div>

            <div className="bg-orange-50 border border-orange-200 rounded-lg p-4 text-center">
              <Play className="w-8 h-8 text-orange-600 mx-auto mb-2" />
              <h3 className="font-medium text-orange-900">Visual Feedback</h3>
              <p className="text-sm text-orange-700 mt-1">
                Real-time operation status and connection health
              </p>
            </div>
          </div>

          {/* Demo BOM Summary */}
          <div className="bg-gray-50 border border-gray-200 rounded-lg p-4 mb-6">
            <h3 className="font-medium text-gray-900 mb-3">Demo Project: Arduino-like Microcontroller Board</h3>
            <div className="grid md:grid-cols-3 gap-4 text-sm">
              <div>
                <div className="font-medium text-gray-700 mb-2">Components ({DEMO_BOM_DATA.length})</div>
                <div className="space-y-1">
                  {DEMO_BOM_DATA.slice(0, 5).map(comp => (
                    <div key={comp.reference} className="text-gray-600">
                      {comp.reference}: {comp.value}
                    </div>
                  ))}
                  {DEMO_BOM_DATA.length > 5 && (
                    <div className="text-gray-500 italic">
                      +{DEMO_BOM_DATA.length - 5} more...
                    </div>
                  )}
                </div>
              </div>
              
              <div>
                <div className="font-medium text-gray-700 mb-2">Expected Patterns</div>
                <div className="space-y-1 text-gray-600">
                  <div>• LED driver circuits (D1, D2 + R1, R2)</div>
                  <div>• Crystal oscillator (Y1 + C2, C3)</div>
                  <div>• Power decoupling (C1)</div>
                  <div>• Reset circuit (SW1)</div>
                </div>
              </div>
              
              <div>
                <div className="font-medium text-gray-700 mb-2">Features to Test</div>
                <div className="space-y-1 text-gray-600">
                  <div>• Session state visualization</div>
                  <div>• API call tracking</div>
                  <div>• Session persistence</div>
                  <div>• Developer debug tools</div>
                </div>
              </div>
            </div>
          </div>

          {/* Action Buttons */}
          <div className="text-center">
            <button
              onClick={handleStartDemo}
              className="inline-flex items-center px-6 py-3 bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700 transition-colors"
            >
              <Play className="w-5 h-5 mr-2" />
              Launch Enhanced Connection Wizard
            </button>
            
            <p className="text-sm text-gray-500 mt-2">
              This will start a new wizard session with full debugging capabilities enabled
            </p>
          </div>

          {/* Results Display */}
          {demoResults && (
            <div className="mt-6 p-4 bg-green-50 border border-green-200 rounded-lg">
              <h3 className="font-medium text-green-900 mb-2">Wizard Completed Successfully!</h3>
              <div className="text-sm text-green-800">
                <p><strong>Session ID:</strong> {demoResults.sessionId}</p>
                <p><strong>Connections Created:</strong> {demoResults.connections.length}</p>
                <p className="mt-2">The wizard session data has been saved and is ready for schematic generation.</p>
              </div>
            </div>
          )}

          {/* Implementation Notes */}
          <div className="mt-6 text-xs text-gray-500">
            <p><strong>Implementation Notes:</strong></p>
            <ul className="list-disc list-inside space-y-1 mt-1">
              <li>Session state is automatically saved to localStorage for recovery</li>
              <li>Debug mode prevents session expiration during development</li>
              <li>All API calls are tracked and can be exported for debugging</li>
              <li>Visual feedback shows real-time operation status and connection health</li>
              <li>Developer tools panel provides comprehensive session debugging capabilities</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
};