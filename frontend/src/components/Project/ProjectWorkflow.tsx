/**
 * ProjectWorkflow Component
 * 
 * Manages the complete PCB design workflow from BOM to routing.
 * Provides step-by-step guidance and progress tracking through:
 * 1. BOM Upload & Processing
 * 2. Schematic Generation (S-Expression)
 * 3. Netlist Creation
 * 4. PCB Layout & Routing
 * 5. Results & Export
 */

import React, { useState, useEffect } from 'react';
import { 
  Package, 
  FileText, 
  Cpu, 
  Settings, 
  Download,
  CheckCircle,
  Circle,
  ArrowRight,
  Play,
  Eye,
  RefreshCw,
  AlertCircle
} from 'lucide-react';
import { Netlist, ComponentType } from '../../types/netlist';
import BOMUpload from '../BOM/BOMUpload';
import BOMProcessor from '../BOM/BOMProcessor';

// ViewMode type is no longer needed as we use string types

interface ProjectWorkflowProps {
  currentStep: number;
  onStepChange: (step: number) => void;
  onViewChange: (view: string) => void;
  bomFile: File | null;
  bomComponents: any[];
  sExpressionResult: string;
  currentNetlist: Netlist | null;
  onNetlistGenerated: (netlist: Netlist) => void;
}

interface WorkflowStep {
  id: number;
  title: string;
  description: string;
  icon: React.ReactNode;
  status: 'pending' | 'in-progress' | 'completed' | 'error';
  canSkip: boolean;
}

const ProjectWorkflow: React.FC<ProjectWorkflowProps> = ({
  currentStep,
  onStepChange,
  onViewChange,
  bomFile,
  bomComponents,
  sExpressionResult,
  currentNetlist,
  onNetlistGenerated
}) => {
  const [bomProcessingStatus, setBomProcessingStatus] = useState<string>('');
  const [selectedBomFile, setSelectedBomFile] = useState<File | null>(bomFile);
  const [generatedComponents, setGeneratedComponents] = useState<any[]>(bomComponents);
  const [sExpression, setSExpression] = useState<string>(sExpressionResult);
  const [isProcessing, setIsProcessing] = useState(false);

  // Define workflow steps
  const steps: WorkflowStep[] = [
    {
      id: 0,
      title: "BOM Upload",
      description: "Upload your Bill of Materials (CSV, Excel, or JSON)",
      icon: <Package size={24} />,
      status: selectedBomFile ? 'completed' : 'pending',
      canSkip: false
    },
    {
      id: 1,
      title: "Component Processing",
      description: "Process and validate BOM components with footprint mapping",
      icon: <RefreshCw size={24} />,
      status: generatedComponents.length > 0 ? 'completed' : selectedBomFile ? 'in-progress' : 'pending',
      canSkip: false
    },
    {
      id: 2,
      title: "Schematic Generation",
      description: "Generate KiCad S-Expression schematic from BOM",
      icon: <FileText size={24} />,
      status: sExpression ? 'completed' : generatedComponents.length > 0 ? 'in-progress' : 'pending',
      canSkip: false
    },
    {
      id: 3,
      title: "PCB Layout",
      description: "Create netlist and configure PCB layout",
      icon: <Cpu size={24} />,
      status: currentNetlist ? 'completed' : sExpression ? 'in-progress' : 'pending',
      canSkip: true
    },
    {
      id: 4,
      title: "Routing & Export",
      description: "Auto-route PCB and export results",
      icon: <Settings size={24} />,
      status: 'pending',
      canSkip: true
    }
  ];

  // Update local state when props change
  useEffect(() => {
    setSelectedBomFile(bomFile);
    setGeneratedComponents(bomComponents);
    setSExpression(sExpressionResult);
  }, [bomFile, bomComponents, sExpressionResult]);

  const handleBomFileSelect = (file: File) => {
    setSelectedBomFile(file);
    setBomProcessingStatus(`Selected: ${file.name}`);
  };

  const handleBomProcessingComplete = (components: any[], sExpressionContent: string, metadata?: any) => {
    setGeneratedComponents(components);
    
    // Only store a summary to avoid reload issues with large S-expression content
    if (sExpressionContent && sExpressionContent.length > 0) {
      const summary = `S-Expression generated (${sExpressionContent.length} characters)`;
      setSExpression(summary);
      setBomProcessingStatus('BOM processing complete!');
      
      // The actual S-expression file has already been downloaded by the BOMProcessor
      console.log('S-Expression processing complete:', {
        components: components.length,
        content_length: sExpressionContent.length,
      });
    } else {
      setSExpression('');
      setBomProcessingStatus('BOM processing failed');
    }
    
    if (currentStep < 2) {
      onStepChange(2);
    }
  };

  const handleStepClick = (stepId: number) => {
    const step = steps[stepId];
    if (step.status === 'completed' || step.canSkip || stepId <= currentStep + 1) {
      onStepChange(stepId);
    }
  };

  const handleNextStep = () => {
    if (currentStep < steps.length - 1) {
      onStepChange(currentStep + 1);
    }
  };

  const handleGenerateNetlist = async () => {
    if (!sExpression) return;
    
    setIsProcessing(true);
    try {
      // In a real implementation, this would call an API to convert S-expression to netlist
      // For now, we'll simulate this process
      await new Promise(resolve => setTimeout(resolve, 2000));
      
      // Mock netlist generation from S-expression
      const mockNetlist: Netlist = {
        project_name: "Generated from BOM",
        version: "1.0",
        created_at: new Date().toISOString(),
        updated_at: new Date().toISOString(),
        layer_count: 2,
        board_dimensions: {
          width: 100,
          height: 80,
          thickness: 1.6,
          origin_x: 0,
          origin_y: 0
        },
        components: generatedComponents.map((comp, index) => ({
          component_id: `comp_${index + 1}`,
          name: comp.value || `Component${index + 1}`,
          reference: comp.reference || `U${index + 1}`,
          type: (comp.type as ComponentType) || ComponentType.IC,
          x: 10 + (index % 10) * 8,
          y: 10 + Math.floor(index / 10) * 8,
          rotation: 0,
          layer: 0,
          footprint: comp.footprint || "Generic",
          value: comp.value || `Component${index + 1}`,
          package: comp.package || undefined,
          pins: [
            {
              pin_id: `${comp.reference || `U${index + 1}`}_1`,
              pin_number: "1",
              x: 10 + (index % 10) * 8,
              y: 10 + Math.floor(index / 10) * 8,
              layer: 0,
              type: 'signal'
            },
            {
              pin_id: `${comp.reference || `U${index + 1}`}_2`,
              pin_number: "2", 
              x: 10 + (index % 10) * 8 + 2,
              y: 10 + Math.floor(index / 10) * 8,
              layer: 0,
              type: 'signal'
            }
          ]
        })),
        nets: [
          {
            net_id: "net_1",
            name: "VCC",
            pins: generatedComponents.slice(0, 3).map((comp, idx) => `${comp.reference || `U${idx + 1}`}_1`),
            nodes: generatedComponents.slice(0, 3).map((comp, idx) => ({
              component: comp.reference || `U${idx + 1}`,
              pin: "1"
            })),
            priority: 9,
            width: 0.25,
            min_width: 0.1,
            max_width: 0.5,
            clearance: 0.1,
            via_size: 0.2,
            net_class: "power"
          },
          {
            net_id: "net_2",
            name: "GND",
            pins: generatedComponents.slice(0, 3).map((comp, idx) => `${comp.reference || `U${idx + 1}`}_2`),
            nodes: generatedComponents.slice(0, 3).map((comp, idx) => ({
              component: comp.reference || `U${idx + 1}`,
              pin: "2"
            })),
            priority: 9,
            width: 0.25,
            min_width: 0.1,
            max_width: 0.5,
            clearance: 0.1,
            via_size: 0.2,
            net_class: "power"
          }
        ],
        layers: [
          {
            layer_id: 0,
            name: "Top",
            type: "signal",
            thickness: 0.035,
            is_copper: true,
            visible: true
          },
          {
            layer_id: 1,
            name: "Bottom",
            type: "signal", 
            thickness: 0.035,
            is_copper: true,
            visible: true
          }
        ],
        design_rules: {
          min_trace_width: 0.1,
          min_via_size: 0.15,
          min_clearance: 0.1,
          max_via_aspect_ratio: 10.0,
          min_drill_size: 0.1,
          copper_thickness: 0.035
        }
      };
      
      onNetlistGenerated(mockNetlist);
      onStepChange(3);
    } catch (error) {
      console.error('Netlist generation failed:', error);
    } finally {
      setIsProcessing(false);
    }
  };

  // Step status icon
  const getStepStatusIcon = (step: WorkflowStep) => {
    switch (step.status) {
      case 'completed':
        return <CheckCircle size={20} className="text-green-500" style={{ color: '#28a745' }} />;
      case 'in-progress':
        return <RefreshCw size={20} className="text-blue-500 animate-spin" style={{ color: '#007bff' }} />;
      case 'error':
        return <AlertCircle size={20} className="text-red-500" style={{ color: '#dc3545' }} />;
      default:
        return <Circle size={20} className="text-gray-400" style={{ color: '#6c757d' }} />;
    }
  };

  return (
    <div style={{ maxWidth: '1400px', margin: '0 auto' }}>
      {/* Workflow Progress Header */}
      <div style={{
        backgroundColor: '#2a2a2a',
        borderRadius: '10px',
        padding: '20px',
        marginBottom: '30px',
        border: '1px solid #555'
      }}>
        <h2 style={{ color: '#007bff', marginBottom: '20px', textAlign: 'center' }}>
          PCB Design Workflow
        </h2>
        
        <div style={{ 
          display: 'flex', 
          justifyContent: 'space-between', 
          alignItems: 'center',
          position: 'relative'
        }}>
          {steps.map((step, index) => (
            <div key={step.id} style={{ display: 'flex', alignItems: 'center', flex: '1' }}>
              <div
                onClick={() => handleStepClick(step.id)}
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  cursor: step.status === 'completed' || step.canSkip || index <= currentStep + 1 ? 'pointer' : 'default',
                  padding: '10px',
                  borderRadius: '10px',
                  backgroundColor: currentStep === step.id ? '#007bff20' : 'transparent',
                  border: currentStep === step.id ? '2px solid #007bff' : '2px solid transparent',
                  minWidth: '120px',
                  opacity: step.status === 'pending' && index > currentStep + 1 ? 0.5 : 1
                }}
              >
                <div style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  width: '50px',
                  height: '50px',
                  borderRadius: '50%',
                  backgroundColor: step.status === 'completed' ? '#28a745' : 
                                  step.status === 'in-progress' ? '#007bff' :
                                  step.status === 'error' ? '#dc3545' : '#555',
                  color: 'white',
                  marginBottom: '10px'
                }}>
                  {step.icon}
                </div>
                
                <div style={{ textAlign: 'center' }}>
                  <div style={{ 
                    fontWeight: 'bold', 
                    fontSize: '14px',
                    color: currentStep === step.id ? '#007bff' : 'white',
                    marginBottom: '5px'
                  }}>
                    {step.title}
                  </div>
                  <div style={{ 
                    fontSize: '12px', 
                    color: '#aaa',
                    textAlign: 'center',
                    lineHeight: '1.3'
                  }}>
                    {step.description}
                  </div>
                </div>
                
                <div style={{ marginTop: '10px' }}>
                  {getStepStatusIcon(step)}
                </div>
              </div>
              
              {index < steps.length - 1 && (
                <div style={{
                  flex: '0 0 30px',
                  height: '2px',
                  backgroundColor: step.status === 'completed' ? '#28a745' : '#555',
                  margin: '0 10px'
                }} />
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Step Content */}
      <div style={{
        backgroundColor: '#2a2a2a',
        borderRadius: '10px',
        padding: '30px',
        border: '1px solid #555'
      }}>
        {/* Step 0: BOM Upload */}
        {currentStep === 0 && (
          <div>
            <h3 style={{ color: '#007bff', marginBottom: '20px' }}>
              Step 1: Upload Bill of Materials
            </h3>
            <p style={{ color: '#ccc', marginBottom: '30px' }}>
              Upload your BOM file in CSV, Excel, or JSON format. The system will parse and validate 
              component data including references, values, footprints, and manufacturer information.
            </p>
            
            <BOMUpload
              onFileProcessed={(result) => {
                setGeneratedComponents(result.components);
                setBomProcessingStatus('BOM processed successfully');
              }}
              onUploadComplete={(fileId, filename) => {
                setBomProcessingStatus(`Upload complete: ${filename}`);
              }}
            />
            
            {selectedBomFile && (
              <div style={{ marginTop: '20px', textAlign: 'center' }}>
                <button
                  onClick={handleNextStep}
                  style={{
                    padding: '12px 24px',
                    backgroundColor: '#007bff',
                    color: 'white',
                    border: 'none',
                    borderRadius: '5px',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '8px',
                    margin: '0 auto'
                  }}
                >
                  Process BOM <ArrowRight size={16} />
                </button>
              </div>
            )}
          </div>
        )}

        {/* Step 1: Component Processing */}
        {currentStep === 1 && (
          <div>
            <h3 style={{ color: '#007bff', marginBottom: '20px' }}>
              Step 2: Component Processing & Validation
            </h3>
            <p style={{ color: '#ccc', marginBottom: '30px' }}>
              Processing your BOM components and mapping them to standard footprints and symbols.
            </p>
            
            <BOMProcessor
              file={selectedBomFile}
              onJobComplete={(jobId, result) => {
                setGeneratedComponents(result.components || []);
                setSExpression(result.sExpression || '');
                setBomProcessingStatus('BOM processing complete!');
              }}
              onShowPreview={(content) => {
                setSExpression(content);
              }}
            />
          </div>
        )}

        {/* Step 2: Schematic Generation */}
        {currentStep === 2 && (
          <div>
            <h3 style={{ color: '#007bff', marginBottom: '20px' }}>
              Step 3: Schematic Generation (S-Expression)
            </h3>
            <p style={{ color: '#ccc', marginBottom: '30px' }}>
              Review the generated KiCad S-Expression schematic and proceed to netlist creation.
            </p>
            
            {sExpression ? (
              <div>
                <div style={{
                  backgroundColor: '#1a1a1a',
                  padding: '20px',
                  borderRadius: '10px',
                  marginBottom: '20px'
                }}>
                  <h4 style={{ color: '#28a745', marginBottom: '15px' }}>✅ S-Expression Generated Successfully</h4>
                  <div style={{
                    backgroundColor: '#2a2a2a',
                    padding: '15px',
                    borderRadius: '8px',
                    fontFamily: 'Monaco, Consolas, monospace',
                    fontSize: '12px',
                    color: '#ccc',
                    maxHeight: '300px',
                    overflowY: 'auto',
                    whiteSpace: 'pre-wrap'
                  }}>
                    {sExpression.substring(0, 1000)}
                    {sExpression.length > 1000 && '...'}
                  </div>
                  <div style={{ marginTop: '10px', display: 'flex', gap: '10px' }}>
                    <button
                      onClick={() => {
                        const blob = new Blob([sExpression], { type: 'text/plain' });
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement('a');
                        a.href = url;
                        a.download = 'schematic.kicad_sch';
                        a.click();
                        URL.revokeObjectURL(url);
                      }}
                      style={{
                        padding: '8px 16px',
                        backgroundColor: '#007bff',
                        color: 'white',
                        border: 'none',
                        borderRadius: '4px',
                        cursor: 'pointer',
                        fontSize: '14px'
                      }}
                    >
                      Download S-Expression
                    </button>
                  </div>
                </div>
                
                <div style={{ marginTop: '30px', textAlign: 'center' }}>
                  <button
                    onClick={handleGenerateNetlist}
                    disabled={isProcessing}
                    style={{
                      padding: '12px 24px',
                      backgroundColor: isProcessing ? '#666' : '#28a745',
                      color: 'white',
                      border: 'none',
                      borderRadius: '5px',
                      cursor: isProcessing ? 'not-allowed' : 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '8px',
                      margin: '0 auto'
                    }}
                  >
                    {isProcessing ? (
                      <>
                        <RefreshCw size={16} style={{ animation: 'spin 1s linear infinite' }} />
                        Generating Netlist...
                      </>
                    ) : (
                      <>
                        Generate PCB Netlist <ArrowRight size={16} />
                      </>
                    )}
                  </button>
                </div>
              </div>
            ) : (
              <div style={{ textAlign: 'center', padding: '40px', color: '#888' }}>
                <FileText size={48} style={{ margin: '0 auto 20px', opacity: 0.5 }} />
                <p>No S-Expression generated yet. Complete component processing first.</p>
                <button
                  onClick={() => onStepChange(1)}
                  style={{
                    padding: '10px 20px',
                    backgroundColor: '#007bff',
                    color: 'white',
                    border: 'none',
                    borderRadius: '5px',
                    cursor: 'pointer'
                  }}
                >
                  Go Back to Processing
                </button>
              </div>
            )}
          </div>
        )}

        {/* Step 3: PCB Layout */}
        {currentStep === 3 && (
          <div>
            <h3 style={{ color: '#007bff', marginBottom: '20px' }}>
              Step 4: PCB Layout & Design
            </h3>
            <p style={{ color: '#ccc', marginBottom: '30px' }}>
              Your netlist has been generated! You can now proceed to PCB layout and component placement.
            </p>
            
            {currentNetlist ? (
              <div>
                <div style={{
                  backgroundColor: '#1a1a1a',
                  padding: '20px',
                  borderRadius: '10px',
                  marginBottom: '20px'
                }}>
                  <h4 style={{ color: '#28a745', marginBottom: '15px' }}>✅ Netlist Generated Successfully</h4>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: '15px' }}>
                    <div>
                      <strong>Project:</strong> {currentNetlist.project_name}
                    </div>
                    <div>
                      <strong>Components:</strong> {currentNetlist.components.length}
                    </div>
                    <div>
                      <strong>Nets:</strong> {currentNetlist.nets.length}
                    </div>
                    <div>
                      <strong>Layers:</strong> {currentNetlist.layer_count}
                    </div>
                  </div>
                </div>
                
                <div style={{ display: 'flex', gap: '20px', justifyContent: 'center' }}>
                  <button
                    onClick={() => onViewChange('pcb')}
                    style={{
                      padding: '12px 24px',
                      backgroundColor: '#007bff',
                      color: 'white',
                      border: 'none',
                      borderRadius: '5px',
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '8px'
                    }}
                  >
                    <Eye size={16} />
                    View PCB Layout
                  </button>
                  
                  <button
                    onClick={handleNextStep}
                    style={{
                      padding: '12px 24px',
                      backgroundColor: '#28a745',
                      color: 'white',
                      border: 'none',
                      borderRadius: '5px',
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '8px'
                    }}
                  >
                    <Play size={16} />
                    Start Routing
                  </button>
                </div>
              </div>
            ) : (
              <div style={{ textAlign: 'center', padding: '40px', color: '#888' }}>
                <Cpu size={48} style={{ margin: '0 auto 20px', opacity: 0.5 }} />
                <p>Netlist not generated yet. Complete schematic generation first.</p>
                <button
                  onClick={() => onStepChange(2)}
                  style={{
                    padding: '10px 20px',
                    backgroundColor: '#007bff',
                    color: 'white',
                    border: 'none',
                    borderRadius: '5px',
                    cursor: 'pointer'
                  }}
                >
                  Go Back to Schematic
                </button>
              </div>
            )}
          </div>
        )}

        {/* Step 4: Routing & Export */}
        {currentStep === 4 && (
          <div>
            <h3 style={{ color: '#007bff', marginBottom: '20px' }}>
              Step 5: Routing & Export
            </h3>
            <p style={{ color: '#ccc', marginBottom: '30px' }}>
              Configure routing parameters and export your final PCB design.
            </p>
            
            <div style={{ display: 'flex', gap: '20px', justifyContent: 'center' }}>
              <button
                onClick={() => onViewChange('routing')}
                style={{
                  padding: '12px 24px',
                  backgroundColor: '#007bff',
                  color: 'white',
                  border: 'none',
                  borderRadius: '5px',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px'
                }}
              >
                <Settings size={16} />
                Configure Routing
              </button>
              
              <button
                style={{
                  padding: '12px 24px',
                  backgroundColor: '#28a745',
                  color: 'white',
                  border: 'none',
                  borderRadius: '5px',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px'
                }}
              >
                <Download size={16} />
                Export Results
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Status Messages */}
      {bomProcessingStatus && (
        <div style={{
          marginTop: '20px',
          padding: '15px',
          backgroundColor: bomProcessingStatus.includes('complete') ? '#28a745' : '#17a2b8',
          borderRadius: '5px',
          textAlign: 'center'
        }}>
          {bomProcessingStatus}
        </div>
      )}
    </div>
  );
};

export default ProjectWorkflow;