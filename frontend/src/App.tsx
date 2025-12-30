import React, { useState } from 'react';
import axios from 'axios';
import { sampleNetlist, sampleRoutes } from './data/sampleNetlist';
import { Netlist, Route, Component } from './types/netlist';
import { BOMComponent } from './types/bom';
import { Upload, ArrowLeft, Settings, Play, Package, Cpu, FileText } from 'lucide-react';
import PCBCanvas from './components/PCBViewer/PCBCanvas';
import SelectionDetails from './components/SelectionDetails';
import BOMUpload from './components/BOM/BOMUpload';
import BOMProcessor from './components/BOM/BOMProcessor';
import ProjectWorkflow from './components/Project/ProjectWorkflow';
import { SYSTEM_ENDPOINTS, NETLIST_ENDPOINTS, REQUEST_CONFIG, logApiCall } from './config/api';

type ViewMode = 'upload' | 'pcb' | 'routing' | 'progress' | 'results' | 'bom' | 'workflow';

function App() {
  // Clear any potentially problematic state on app load
  React.useEffect(() => {
    // Clear localStorage of any large content that might cause issues
    try {
      const keys = Object.keys(localStorage);
      keys.forEach(key => {
        if (key.includes('sExpression') || key.includes('emergency-bom')) {
          localStorage.removeItem(key);
        }
      });
    } catch (error) {
      console.warn('Error clearing localStorage:', error);
    }
  }, []);
  
  // File upload state
  const [file, setFile] = useState<File | null>(null);
  const [uploadStatus, setUploadStatus] = useState<string>('');
  const [isUploading, setIsUploading] = useState(false);
  const [isTestingConnection, setIsTestingConnection] = useState(false);
  
  // View state
  const [viewMode, setViewMode] = useState<ViewMode>('workflow');
  
  // Netlist and routing state
  const [currentNetlist, setCurrentNetlist] = useState<Netlist | null>(null);
  const [currentRoutes, setCurrentRoutes] = useState<Route[]>([]);
  
  // BOM processing state
  const [bomFile, setBomFile] = useState<File | null>(null);
  const [bomProcessingStatus, setBomProcessingStatus] = useState<string>('');
  const [bomComponents, setBomComponents] = useState<BOMComponent[]>([]);
  const [sExpressionResult, setSExpressionResult] = useState<string>('');
  const [currentWorkflowStep, setCurrentWorkflowStep] = useState<number>(0);
  
  // Selection state for PCB Canvas
  const [selectedComponent, setSelectedComponent] = useState<Component | null>(null);
  const [selectedComponentPosition, setSelectedComponentPosition] = useState<{ x: number; y: number; rotation: number } | null>(null);

  const handleFileChange = (event: React.ChangeEvent<HTMLInputElement>) => {
    if (event.target.files) {
      setFile(event.target.files[0]);
      setUploadStatus(''); // Clear previous status
    }
  };

  const testConnection = async () => {
    setIsTestingConnection(true);
    setUploadStatus('⏳ Testing backend connection...');

    try {
      logApiCall('GET', SYSTEM_ENDPOINTS.HEALTH);
      const healthResponse = await axios.get(SYSTEM_ENDPOINTS.HEALTH, {
        timeout: REQUEST_CONFIG.TIMEOUT
      });
      
      if (healthResponse.status === 200) {
        setUploadStatus('✅ Backend connection successful!');
        return true;
      }
      return false;
    } catch (error: any) {
      if (error.code === 'ECONNREFUSED' || error.message.includes('Network Error')) {
        setUploadStatus('❌ Backend not running. Please start the backend server first.');
      } else {
        setUploadStatus(`❌ Connection failed: ${error.message}`);
      }
      return false;
    } finally {
      setIsTestingConnection(false);
    }
  };

  const handleUpload = async () => {
    if (!file) {
      setUploadStatus('❌ Please select a file first');
      return;
    }

    setIsUploading(true);
    setUploadStatus('⏳ Testing connection and uploading...');

    try {
      // Test backend connectivity first
      logApiCall('GET', SYSTEM_ENDPOINTS.HEALTH);
      const healthResponse = await axios.get(SYSTEM_ENDPOINTS.HEALTH, {
        timeout: REQUEST_CONFIG.TIMEOUT
      });
      
      if (healthResponse.status === 200) {
        setUploadStatus('✅ Backend connected! Uploading file...');
        
        // Upload the file
        const formData = new FormData();
        formData.append('file', file);
        
        logApiCall('POST', NETLIST_ENDPOINTS.UPLOAD, formData);
        const uploadResponse = await axios.post(NETLIST_ENDPOINTS.UPLOAD, formData, {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
          timeout: REQUEST_CONFIG.TIMEOUT,
          onUploadProgress: (progressEvent) => {
            const percentCompleted = Math.round((progressEvent.loaded * 100) / (progressEvent.total || 1));
            setUploadStatus(`⏳ Uploading... ${percentCompleted}%`);
          }
        });
        
        if (uploadResponse.data) {
          setUploadStatus(`✅ Upload successful! Netlist ID: ${uploadResponse.data.netlist_id || 'N/A'}`);
          
          // If we have netlist data, store it and switch to PCB view
          if (uploadResponse.data.netlist) {
            setCurrentNetlist(uploadResponse.data.netlist);
            setViewMode('pcb');
          }
        }
      }
    } catch (error: any) {
      if (error.code === 'ECONNREFUSED' || error.message.includes('Network Error')) {
        setUploadStatus('❌ Backend not running. Please start the backend server first.');
      } else if (error.response) {
        setUploadStatus(`❌ Upload failed: ${error.response.data?.detail || error.response.statusText}`);
      } else {
        setUploadStatus(`❌ Error: ${error.message}`);
      }
      console.error('Upload error:', error);
    } finally {
      setIsUploading(false);
    }
  };

  const loadSampleData = () => {
    console.log('Loading sample data...');
    setCurrentNetlist(sampleNetlist);
    setCurrentRoutes(sampleRoutes);
    setUploadStatus('✅ Sample PCB data loaded successfully!');
    setViewMode('pcb');
  };

  const backToUpload = () => {
    setViewMode('upload');
    setCurrentNetlist(null);
    setCurrentRoutes([]);
    setUploadStatus('');
  };

  const switchToView = (view: string) => {
    setViewMode(view as ViewMode);
  };

  const handleBomFileSelect = (file: File) => {
    setBomFile(file);
    setBomProcessingStatus(`Selected: ${file.name}`);
  };

  const handleBomProcessingComplete = (components: BOMComponent[], sExpression: string, metadata?: any) => {
    setBomComponents(components);
    
    // Only store a summary of the S-expression to avoid reload issues
    if (sExpression && sExpression.length > 0) {
      const summary = `S-Expression generated (${sExpression.length} characters)`;
      setSExpressionResult(summary);
      setBomProcessingStatus('BOM processing complete!');
      
      // Log the actual content for debugging, but don't store it in state
      console.log('S-Expression generated successfully:', {
        length: sExpression.length,
        job_id: metadata?.job_id,
        output_filename: metadata?.output_filename
      });
    } else {
      setSExpressionResult('');
      setBomProcessingStatus('BOM processing failed - no S-expression generated');
    }
  };

  // Simple PCB view for testing
  if (viewMode === 'pcb' && currentNetlist) {
    return (
      <div style={{
        backgroundColor: '#1a1a1a',
        color: 'white',
        minHeight: '100vh',
        fontFamily: 'Arial, sans-serif',
        padding: '20px'
      }}>
        <div style={{ marginBottom: '20px' }}>
          <button
            onClick={backToUpload}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              padding: '10px 16px',
              backgroundColor: '#007bff',
              color: 'white',
              border: 'none',
              borderRadius: '5px',
              cursor: 'pointer',
              fontSize: '14px'
            }}
          >
            <ArrowLeft size={16} />
            Back to Upload
          </button>
        </div>
        
        <h1 style={{ color: '#007bff', marginBottom: '20px' }}>
          PCB Viewer: {currentNetlist.project_name}
        </h1>
        
        <div style={{
          display: 'flex',
          gap: '20px',
          marginBottom: '20px'
        }}>
          <div style={{
            backgroundColor: '#2a2a2a',
            padding: '20px',
            borderRadius: '10px',
            flex: '1'
          }}>
            <h3>Netlist Information</h3>
            <p><strong>Components:</strong> {currentNetlist.components.length}</p>
            <p><strong>Nets:</strong> {currentNetlist.nets.length}</p>
            <p><strong>Layers:</strong> {currentNetlist.layer_count}</p>
            <p><strong>Board Size:</strong> {currentNetlist.board_dimensions.width} × {currentNetlist.board_dimensions.height}mm</p>
          </div>
          
          <div style={{
            backgroundColor: '#2a2a2a',
            padding: '20px',
            borderRadius: '10px',
            flex: '1'
          }}>
            <h3>Selection Details</h3>
            <SelectionDetails
              selectedComponent={selectedComponent}
              selectedComponentPosition={selectedComponentPosition}
            />
          </div>
        </div>
        
        <div style={{
          backgroundColor: '#2a2a2a',
          padding: '20px',
          borderRadius: '10px',
          height: '600px',
          border: '2px solid #555',
          position: 'relative'
        }}>
          <PCBCanvas
            netlist={currentNetlist}
            routes={currentRoutes}
            onComponentSelect={setSelectedComponent}
            onComponentPositionChange={(ref: string, position: { x: number; y: number; rotation: number }) => {
              setSelectedComponentPosition(position);
            }}
            showGrid={true}
            gridSize={10}
            width={800}
            height={560}
          />
        </div>
        
        <div style={{ marginTop: '20px' }}>
          <button
            onClick={() => setViewMode('routing')}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              padding: '12px 20px',
              backgroundColor: '#28a745',
              color: 'white',
              border: 'none',
              borderRadius: '5px',
              cursor: 'pointer',
              fontSize: '16px'
            }}
          >
            <Play size={16} />
            Start Routing
          </button>
        </div>
      </div>
    );
  }

  // Routing view for testing
  if (viewMode === 'routing' && currentNetlist) {
    return (
      <div style={{
        backgroundColor: '#1a1a1a',
        color: 'white',
        minHeight: '100vh',
        fontFamily: 'Arial, sans-serif',
        padding: '20px'
      }}>
        <div style={{ marginBottom: '20px' }}>
          <button
            onClick={() => setViewMode('pcb')}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              padding: '10px 16px',
              backgroundColor: '#007bff',
              color: 'white',
              border: 'none',
              borderRadius: '5px',
              cursor: 'pointer',
              fontSize: '14px'
            }}
          >
            <ArrowLeft size={16} />
            Back to PCB View
          </button>
        </div>
        
        <h1 style={{ color: '#007bff', marginBottom: '20px' }}>
          Routing Configuration
        </h1>
        
        <div style={{
          backgroundColor: '#2a2a2a',
          padding: '20px',
          borderRadius: '10px'
        }}>
          <h3>Routing Settings</h3>
          <p>Configure your routing parameters here.</p>
          <p style={{ color: '#888' }}>
            Routing panel component will be rendered here
          </p>
          
          <button
            style={{
              marginTop: '20px',
              padding: '12px 20px',
              backgroundColor: '#28a745',
              color: 'white',
              border: 'none',
              borderRadius: '5px',
              cursor: 'pointer',
              fontSize: '16px'
            }}
          >
            Start Routing Process
          </button>
        </div>
      </div>
    );
  }

  // Navigation header component
  const renderNavigationHeader = () => (
    <div style={{
      backgroundColor: '#2a2a2a',
      padding: '15px 20px',
      marginBottom: '20px',
      borderRadius: '10px',
      display: 'flex',
      justifyContent: 'space-between',
      alignItems: 'center',
      border: '1px solid #555'
    }}>
      <div style={{ display: 'flex', gap: '20px', alignItems: 'center' }}>
        <h2 style={{ margin: 0, color: '#007bff' }}>PCB Design Workflow</h2>
        <div style={{ display: 'flex', gap: '10px' }}>
          <button
            onClick={() => switchToView('workflow')}
            style={{
              padding: '8px 16px',
              backgroundColor: viewMode === 'workflow' ? '#007bff' : '#444',
              color: 'white',
              border: 'none',
              borderRadius: '5px',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '5px'
            }}
          >
            <FileText size={16} />
            Workflow
          </button>
          <button
            onClick={() => switchToView('bom')}
            style={{
              padding: '8px 16px',
              backgroundColor: viewMode === 'bom' ? '#007bff' : '#444',
              color: 'white',
              border: 'none',
              borderRadius: '5px',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '5px'
            }}
          >
            <Package size={16} />
            BOM
          </button>
          <button
            onClick={() => switchToView('upload')}
            style={{
              padding: '8px 16px',
              backgroundColor: viewMode === 'upload' ? '#007bff' : '#444',
              color: 'white',
              border: 'none',
              borderRadius: '5px',
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '5px'
            }}
          >
            <Upload size={16} />
            Upload PCB
          </button>
          <button
            onClick={() => switchToView('pcb')}
            disabled={!currentNetlist}
            style={{
              padding: '8px 16px',
              backgroundColor: viewMode === 'pcb' ? '#007bff' : !currentNetlist ? '#333' : '#444',
              color: !currentNetlist ? '#888' : 'white',
              border: 'none',
              borderRadius: '5px',
              cursor: !currentNetlist ? 'not-allowed' : 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '5px'
            }}
          >
            <Cpu size={16} />
            PCB View
          </button>
          <button
            onClick={() => switchToView('routing')}
            disabled={!currentNetlist}
            style={{
              padding: '8px 16px',
              backgroundColor: viewMode === 'routing' ? '#007bff' : !currentNetlist ? '#333' : '#444',
              color: !currentNetlist ? '#888' : 'white',
              border: 'none',
              borderRadius: '5px',
              cursor: !currentNetlist ? 'not-allowed' : 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '5px'
            }}
          >
            <Settings size={16} />
            Routing
          </button>
        </div>
      </div>
      <div style={{ color: '#ccc' }}>
        Step {currentWorkflowStep + 1} of 5
      </div>
    </div>
  );

  // Workflow view
  if (viewMode === 'workflow') {
    return (
      <div style={{
        backgroundColor: '#1a1a1a',
        color: 'white',
        minHeight: '100vh',
        fontFamily: 'Arial, sans-serif',
        padding: '20px'
      }}>
        {renderNavigationHeader()}
        <ProjectWorkflow
          currentStep={currentWorkflowStep}
          onStepChange={setCurrentWorkflowStep}
          onViewChange={switchToView}
          bomFile={bomFile}
          bomComponents={bomComponents}
          sExpressionResult={sExpressionResult}
          currentNetlist={currentNetlist}
          onNetlistGenerated={setCurrentNetlist}
        />
      </div>
    );
  }

  // BOM processing view
  if (viewMode === 'bom') {
    return (
      <div style={{
        backgroundColor: '#1a1a1a',
        color: 'white',
        minHeight: '100vh',
        fontFamily: 'Arial, sans-serif',
        padding: '20px'
      }}>
        {renderNavigationHeader()}
        <div style={{ maxWidth: '1200px', margin: '0 auto' }}>
          <h1 style={{ color: '#007bff', marginBottom: '20px' }}>
            BOM Processing & S-Expression Generation
          </h1>
          
          <div style={{ display: 'flex', gap: '20px', minHeight: '600px' }}>
            <div style={{ flex: '1', backgroundColor: '#2a2a2a', padding: '20px', borderRadius: '10px' }}>
              <BOMUpload
                onFileSelect={handleBomFileSelect}
                onFileProcessed={(result: any) => {
                  setBomComponents(result.components);
                  setBomProcessingStatus('BOM processed successfully');
                }}
                onUploadComplete={(fileId: string, filename: string) => {
                  setBomProcessingStatus(`Upload complete: ${filename}`);
                }}
                onProcessingComplete={handleBomProcessingComplete}
                currentFile={bomFile}
              />
            </div>
            
            <div style={{ flex: '1', backgroundColor: '#2a2a2a', padding: '20px', borderRadius: '10px' }}>
              <BOMProcessor
                file={bomFile}
                onJobComplete={(jobId: string, result: any) => {
                  setBomComponents(result.components || []);
                  setSExpressionResult(result.sExpression || '');
                  setBomProcessingStatus('BOM processing complete!');
                }}
                onShowPreview={(content: string) => {
                  setSExpressionResult(content);
                }}
                onProcessingComplete={handleBomProcessingComplete}
                components={bomComponents}
                sExpressionResult={sExpressionResult}
              />
            </div>
          </div>
          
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
      </div>
    );
  }

  // Upload view (default)
  if (viewMode === 'upload') {
    return (
      <div style={{
        backgroundColor: '#1a1a1a',
        color: 'white',
        minHeight: '100vh',
        fontFamily: 'Arial, sans-serif',
        padding: '20px'
      }}>
        {renderNavigationHeader()}
        <div style={{ textAlign: 'center', maxWidth: '800px', margin: '0 auto' }}>
          <h1 style={{ color: '#007bff', marginBottom: '30px' }}>
            🎯 PCB Netlist Upload
          </h1>
          
          <div style={{
            backgroundColor: '#2a2a2a',
            padding: '30px',
            borderRadius: '10px'
          }}>
            <h2>📁 Upload Netlist</h2>
            <p style={{ color: '#ccc', marginBottom: '20px' }}>
              Upload your PCB netlist file to start automated routing
            </p>
            
            <input
              type="file"
              accept=".json,.xml,.net,.kicad_pcb"
              onChange={handleFileChange}
              style={{
                margin: '20px 0',
                padding: '10px',
                backgroundColor: '#333',
                color: 'white',
                border: '1px solid #555',
                borderRadius: '5px',
                width: '300px'
              }}
            />
            
            <br />
            
            <button
              onClick={testConnection}
              disabled={isTestingConnection}
              style={{
                padding: '12px 24px',
                backgroundColor: isTestingConnection ? '#666' : '#17a2b8',
                color: 'white',
                border: 'none',
                borderRadius: '5px',
                cursor: isTestingConnection ? 'not-allowed' : 'pointer',
                fontSize: '16px',
                marginTop: '10px',
                marginRight: '10px'
              }}
            >
              {isTestingConnection ? '⏳ Testing...' : '🔌 Test Connection'}
            </button>
            
            <button
              onClick={handleUpload}
              disabled={isUploading || !file}
              style={{
                padding: '12px 24px',
                backgroundColor: isUploading || !file ? '#666' : '#007bff',
                color: 'white',
                border: 'none',
                borderRadius: '5px',
                cursor: isUploading || !file ? 'not-allowed' : 'pointer',
                fontSize: '16px',
                marginTop: '10px',
                marginRight: '10px'
              }}
            >
              {isUploading ? '⏳ Uploading...' : '🚀 Upload File'}
            </button>
            
            <button
              onClick={loadSampleData}
              style={{
                padding: '12px 24px',
                backgroundColor: '#28a745',
                color: 'white',
                border: 'none',
                borderRadius: '5px',
                cursor: 'pointer',
                fontSize: '16px',
                marginTop: '10px'
              }}
            >
              📊 Load Sample PCB
            </button>
            
            {uploadStatus && (
              <div style={{
                marginTop: '20px',
                padding: '15px',
                backgroundColor: uploadStatus.includes('✅') ? '#28a745' : '#dc3545',
                borderRadius: '5px',
                fontWeight: 'bold'
              }}>
                {uploadStatus}
              </div>
            )}
          </div>
          
          <div style={{ marginTop: '40px', color: '#888' }}>
            <p>📋 Supported formats: JSON, XML, SPICE (.net), KiCad (.kicad_pcb)</p>
            <p>🔧 Next: Start your backend with <code>uvicorn app.main:app --reload</code></p>
          </div>
        </div>
      </div>
    );
  }

  // PCB view with navigation
  if (viewMode === 'pcb' && currentNetlist) {
    return (
      <div style={{
        backgroundColor: '#1a1a1a',
        color: 'white',
        minHeight: '100vh',
        fontFamily: 'Arial, sans-serif',
        padding: '20px'
      }}>
        {renderNavigationHeader()}
        
        <h1 style={{ color: '#007bff', marginBottom: '20px' }}>
          PCB Viewer: {currentNetlist.project_name}
        </h1>
        
        <div style={{
          display: 'flex',
          gap: '20px',
          marginBottom: '20px'
        }}>
          <div style={{
            backgroundColor: '#2a2a2a',
            padding: '20px',
            borderRadius: '10px',
            flex: '1'
          }}>
            <h3>Netlist Information</h3>
            <p><strong>Components:</strong> {currentNetlist.components.length}</p>
            <p><strong>Nets:</strong> {currentNetlist.nets.length}</p>
            <p><strong>Layers:</strong> {currentNetlist.layer_count}</p>
            <p><strong>Board Size:</strong> {currentNetlist.board_dimensions.width} × {currentNetlist.board_dimensions.height}mm</p>
          </div>
          
          <div style={{
            backgroundColor: '#2a2a2a',
            padding: '20px',
            borderRadius: '10px',
            flex: '1'
          }}>
            <h3>Selection Details</h3>
            <SelectionDetails
              selectedComponent={selectedComponent}
              selectedComponentPosition={selectedComponentPosition}
            />
          </div>
        </div>
        
        <div style={{
          backgroundColor: '#2a2a2a',
          padding: '20px',
          borderRadius: '10px',
          height: '600px',
          border: '2px solid #555',
          position: 'relative'
        }}>
          <PCBCanvas
            netlist={currentNetlist}
            routes={currentRoutes}
            onComponentSelect={setSelectedComponent}
            onComponentPositionChange={(ref: string, position: { x: number; y: number; rotation: number }) => {
              setSelectedComponentPosition(position);
            }}
            showGrid={true}
            gridSize={10}
            width={800}
            height={560}
          />
        </div>
        
        <div style={{ marginTop: '20px' }}>
          <button
            onClick={() => setViewMode('routing')}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              padding: '12px 20px',
              backgroundColor: '#28a745',
              color: 'white',
              border: 'none',
              borderRadius: '5px',
              cursor: 'pointer',
              fontSize: '16px'
            }}
          >
            <Play size={16} />
            Start Routing
          </button>
        </div>
      </div>
    );
  }

  // Routing view
  if (viewMode === 'routing' && currentNetlist) {
    return (
      <div style={{
        backgroundColor: '#1a1a1a',
        color: 'white',
        minHeight: '100vh',
        fontFamily: 'Arial, sans-serif',
        padding: '20px'
      }}>
        {renderNavigationHeader()}
        
        <h1 style={{ color: '#007bff', marginBottom: '20px' }}>
          Routing Configuration
        </h1>
        
        <div style={{
          backgroundColor: '#2a2a2a',
          padding: '20px',
          borderRadius: '10px'
        }}>
          <h3>Routing Settings</h3>
          <p>Configure your routing parameters here.</p>
          <p style={{ color: '#888' }}>
            Routing panel component will be rendered here
          </p>
          
          <button
            style={{
              marginTop: '20px',
              padding: '12px 20px',
              backgroundColor: '#28a745',
              color: 'white',
              border: 'none',
              borderRadius: '5px',
              cursor: 'pointer',
              fontSize: '16px'
            }}
          >
            Start Routing Process
          </button>
        </div>
      </div>
    );
  }

  // Default fallback - workflow view
  return (
    <div style={{
      backgroundColor: '#1a1a1a',
      color: 'white',
      minHeight: '100vh',
      fontFamily: 'Arial, sans-serif',
      padding: '20px'
    }}>
      {renderNavigationHeader()}
      <ProjectWorkflow
        currentStep={currentWorkflowStep}
        onStepChange={setCurrentWorkflowStep}
        onViewChange={switchToView}
        bomFile={bomFile}
        bomComponents={bomComponents}
        sExpressionResult={sExpressionResult}
        currentNetlist={currentNetlist}
        onNetlistGenerated={setCurrentNetlist}
      />
    </div>
  );
}

export default App;