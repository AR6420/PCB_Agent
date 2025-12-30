import React, { useRef, useEffect, useState, useCallback } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls';
import { 
  RotateCcw, 
  ZoomIn, 
  ZoomOut, 
  Eye, 
  EyeOff,
  Settings,
  Sun,
  Lightbulb,
  Layers,
  Box,
  Download,
  Camera
} from 'lucide-react';
import { Netlist, Component, Route, ComponentType } from '../../types/netlist';
import { convertToThreeJSScene } from '../../utils/pcb3DRenderer';
import './PCB3DViewer.css';

export interface PCB3DViewerProps {
  netlist?: Netlist;
  routes?: Route[];
  width?: number;
  height?: number;
  onComponentSelect?: (component: Component) => void;
  selectedComponent?: Component | null;
  className?: string;
}

interface ViewSettings {
  showComponents: boolean;
  showBoard: boolean;
  showTraces: boolean;
  showShadows: boolean;
  ambientLightIntensity: number;
  directionalLightIntensity: number;
  cameraFov: number;
  backgroundColor: string;
  boardThickness: number;
  componentHeight: number;
}

const PCB3DViewer: React.FC<PCB3DViewerProps> = ({
  netlist,
  routes = [],
  width = 800,
  height = 600,
  onComponentSelect,
  selectedComponent,
  className = ''
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const sceneRef = useRef<THREE.Scene | null>(null);
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const controlsRef = useRef<OrbitControls | null>(null);
  const raycasterRef = useRef<THREE.Raycaster>(new THREE.Raycaster());
  const mouseRef = useRef<THREE.Vector2>(new THREE.Vector2());
  const componentMeshesRef = useRef<Map<string, THREE.Mesh>>(new Map());
  const frameIdRef = useRef<number>(0);
  
  const [isLoading, setIsLoading] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [viewSettings, setViewSettings] = useState<ViewSettings>({
    showComponents: true,
    showBoard: true,
    showTraces: true,
    showShadows: true,
    ambientLightIntensity: 0.6,
    directionalLightIntensity: 0.8,
    cameraFov: 45,
    backgroundColor: '#1a1a1a',
    boardThickness: 1.6,
    componentHeight: 2.0
  });

  // Initialize Three.js scene
  const initializeScene = useCallback(() => {
    if (!containerRef.current) return;

    // Create renderer
    const renderer = new THREE.WebGLRenderer({ 
      antialias: true, 
      alpha: true,
      powerPreference: 'high-performance'
    });
    renderer.setSize(width, height);
    renderer.setPixelRatio(window.devicePixelRatio);
    renderer.shadowMap.enabled = viewSettings.showShadows;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.setClearColor(viewSettings.backgroundColor, 1);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.2;
    
    containerRef.current.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    // Create scene
    const scene = new THREE.Scene();
    scene.fog = new THREE.Fog(0x1a1a1a, 50, 200);
    sceneRef.current = scene;

    // Create camera
    const camera = new THREE.PerspectiveCamera(
      viewSettings.cameraFov,
      width / height,
      0.1,
      1000
    );
    camera.position.set(30, 30, 30);
    camera.lookAt(0, 0, 0);
    cameraRef.current = camera;

    // Create controls
    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.05;
    controls.screenSpacePanning = false;
    controls.minDistance = 5;
    controls.maxDistance = 100;
    controls.maxPolarAngle = Math.PI / 2;
    controls.autoRotate = false;
    controls.autoRotateSpeed = 0.5;
    controlsRef.current = controls;

    // Add lights
    setupLighting(scene);

    // Add environment
    setupEnvironment(scene);

  }, [width, height, viewSettings.showShadows, viewSettings.backgroundColor, viewSettings.cameraFov]);

  // Setup lighting
  const setupLighting = useCallback((scene: THREE.Scene) => {
    // Remove existing lights
    scene.children.filter(child => child instanceof THREE.Light).forEach(light => {
      scene.remove(light);
    });

    // Ambient light
    const ambientLight = new THREE.AmbientLight(
      0x404040, 
      viewSettings.ambientLightIntensity
    );
    scene.add(ambientLight);

    // Main directional light (key light)
    const directionalLight = new THREE.DirectionalLight(
      0xffffff, 
      viewSettings.directionalLightIntensity
    );
    directionalLight.position.set(20, 20, 10);
    directionalLight.castShadow = viewSettings.showShadows;
    directionalLight.shadow.mapSize.width = 2048;
    directionalLight.shadow.mapSize.height = 2048;
    directionalLight.shadow.camera.near = 0.5;
    directionalLight.shadow.camera.far = 100;
    directionalLight.shadow.camera.left = -50;
    directionalLight.shadow.camera.right = 50;
    directionalLight.shadow.camera.top = 50;
    directionalLight.shadow.camera.bottom = -50;
    directionalLight.shadow.bias = -0.0001;
    scene.add(directionalLight);

    // Fill light (softer, from opposite side)
    const fillLight = new THREE.DirectionalLight(0x8bb7f0, 0.4);
    fillLight.position.set(-10, 10, -10);
    scene.add(fillLight);

    // Rim light (for edge definition)
    const rimLight = new THREE.DirectionalLight(0xffffff, 0.3);
    rimLight.position.set(0, 5, -20);
    scene.add(rimLight);

  }, [viewSettings.ambientLightIntensity, viewSettings.directionalLightIntensity, viewSettings.showShadows]);

  // Setup environment
  const setupEnvironment = useCallback((scene: THREE.Scene) => {
    // Add a subtle grid plane
    const gridHelper = new THREE.GridHelper(100, 50, 0x444444, 0x222222);
    gridHelper.position.y = -viewSettings.boardThickness / 2 - 0.5;
    scene.add(gridHelper);

  }, [viewSettings.boardThickness]);

  // Load PCB data into 3D scene
  const loadPCBData = useCallback(async () => {
    if (!netlist || !sceneRef.current) return;

    setIsLoading(true);
    try {
      // Clear existing meshes
      componentMeshesRef.current.clear();
      
      // Remove existing PCB objects (keep lights and grid)
      const objectsToRemove = sceneRef.current.children.filter(child => 
        !(child instanceof THREE.Light) && 
        !(child instanceof THREE.GridHelper)
      );
      objectsToRemove.forEach(obj => sceneRef.current!.remove(obj));

      // Convert netlist to 3D scene
      const sceneData = await convertToThreeJSScene(netlist, routes, {
        boardThickness: viewSettings.boardThickness,
        componentHeight: viewSettings.componentHeight,
        showComponents: viewSettings.showComponents,
        showBoard: viewSettings.showBoard,
        showTraces: viewSettings.showTraces,
        enableShadows: viewSettings.showShadows
      });

      // Add board
      if (sceneData.board && viewSettings.showBoard) {
        sceneRef.current.add(sceneData.board);
      }

      // Add components
      if (viewSettings.showComponents) {
        sceneData.components.forEach((mesh, componentRef) => {
          componentMeshesRef.current.set(componentRef, mesh);
          sceneRef.current!.add(mesh);
        });
      }

      // Add traces
      if (viewSettings.showTraces) {
        sceneData.traces.forEach(trace => {
          sceneRef.current!.add(trace);
        });
      }

      // Add vias
      sceneData.vias.forEach(via => {
        sceneRef.current!.add(via);
      });

      // Update selected component highlight
      updateSelectedComponent();

    } catch (error) {
      console.error('Error loading PCB data:', error);
    } finally {
      setIsLoading(false);
    }
  }, [netlist, routes, viewSettings, selectedComponent]);

  // Update selected component highlight
  const updateSelectedComponent = useCallback(() => {
    componentMeshesRef.current.forEach((mesh, ref) => {
      const isSelected = selectedComponent?.reference === ref;
      
      if (mesh.material instanceof THREE.MeshStandardMaterial) {
        if (isSelected) {
          mesh.material.emissive.setHex(0x004444);
          mesh.material.emissiveIntensity = 0.3;
        } else {
          mesh.material.emissive.setHex(0x000000);
          mesh.material.emissiveIntensity = 0;
        }
      }
    });
  }, [selectedComponent]);

  // Handle mouse interactions
  const handleMouseClick = useCallback((event: MouseEvent) => {
    if (!cameraRef.current || !sceneRef.current) return;

    const rect = (event.target as HTMLElement).getBoundingClientRect();
    mouseRef.current.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    mouseRef.current.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

    raycasterRef.current.setFromCamera(mouseRef.current, cameraRef.current);
    
    const componentMeshes = Array.from(componentMeshesRef.current.values());
    const intersects = raycasterRef.current.intersectObjects(componentMeshes);

    if (intersects.length > 0 && onComponentSelect) {
      const mesh = intersects[0].object as THREE.Mesh;
      const componentRef = Array.from(componentMeshesRef.current.entries())
        .find(([_, m]) => m === mesh)?.[0];
      
      if (componentRef && netlist) {
        const component = netlist.components.find(c => c.reference === componentRef);
        if (component) {
          onComponentSelect(component);
        }
      }
    }
  }, [netlist, onComponentSelect]);

  // Animation loop
  const animate = useCallback(() => {
    if (!rendererRef.current || !sceneRef.current || !cameraRef.current) return;

    controlsRef.current?.update();
    rendererRef.current.render(sceneRef.current, cameraRef.current);
    frameIdRef.current = requestAnimationFrame(animate);
  }, []);

  // Control functions
  const resetView = useCallback(() => {
    if (!cameraRef.current || !controlsRef.current) return;
    
    cameraRef.current.position.set(30, 30, 30);
    cameraRef.current.lookAt(0, 0, 0);
    controlsRef.current.reset();
  }, []);

  const zoomToFit = useCallback(() => {
    if (!cameraRef.current || !controlsRef.current || !sceneRef.current) return;

    const box = new THREE.Box3().setFromObject(sceneRef.current);
    const center = box.getCenter(new THREE.Vector3());
    const size = box.getSize(new THREE.Vector3());
    
    const maxDim = Math.max(size.x, size.y, size.z);
    const fov = cameraRef.current.fov * (Math.PI / 180);
    const distance = maxDim / (2 * Math.tan(fov / 2)) * 1.2;
    
    cameraRef.current.position.copy(center);
    cameraRef.current.position.y += distance * 0.7;
    cameraRef.current.position.z += distance * 0.7;
    cameraRef.current.lookAt(center);
    
    controlsRef.current.target.copy(center);
    controlsRef.current.update();
  }, []);

  const toggleAutoRotate = useCallback(() => {
    if (!controlsRef.current) return;
    controlsRef.current.autoRotate = !controlsRef.current.autoRotate;
  }, []);

  const captureScreenshot = useCallback(() => {
    if (!rendererRef.current) return;
    
    const link = document.createElement('a');
    link.download = `pcb-3d-view-${Date.now()}.png`;
    link.href = rendererRef.current.domElement.toDataURL();
    link.click();
  }, []);

  // Initialize scene
  useEffect(() => {
    initializeScene();
    
    return () => {
      if (frameIdRef.current) {
        cancelAnimationFrame(frameIdRef.current);
      }
      if (rendererRef.current) {
        rendererRef.current.dispose();
      }
      if (containerRef.current && rendererRef.current) {
        containerRef.current.removeChild(rendererRef.current.domElement);
      }
    };
  }, [initializeScene]);

  // Load PCB data when netlist changes
  useEffect(() => {
    loadPCBData();
  }, [loadPCBData]);

  // Start animation loop
  useEffect(() => {
    animate();
    return () => {
      if (frameIdRef.current) {
        cancelAnimationFrame(frameIdRef.current);
      }
    };
  }, [animate]);

  // Add mouse event listener
  useEffect(() => {
    const canvas = rendererRef.current?.domElement;
    if (canvas) {
      canvas.addEventListener('click', handleMouseClick);
      return () => canvas.removeEventListener('click', handleMouseClick);
    }
  }, [handleMouseClick]);

  // Update lighting when settings change
  useEffect(() => {
    if (sceneRef.current) {
      setupLighting(sceneRef.current);
    }
  }, [setupLighting]);

  // Update selected component highlight
  useEffect(() => {
    updateSelectedComponent();
  }, [updateSelectedComponent]);

  // Update visibility settings
  useEffect(() => {
    loadPCBData();
  }, [viewSettings.showComponents, viewSettings.showBoard, viewSettings.showTraces]);

  return (
    <div className={`pcb-3d-viewer ${className}`}>
      <div className="viewer-toolbar">
        <div className="toolbar-group">
          <button onClick={resetView} title="Reset View">
            <RotateCcw size={16} />
          </button>
          <button onClick={zoomToFit} title="Zoom to Fit">
            <ZoomIn size={16} />
          </button>
          <button onClick={toggleAutoRotate} title="Toggle Auto Rotate">
            <RotateCcw size={16} />
          </button>
        </div>

        <div className="toolbar-group">
          <button 
            onClick={() => setViewSettings(prev => ({ ...prev, showComponents: !prev.showComponents }))}
            className={viewSettings.showComponents ? 'active' : ''}
            title="Toggle Components"
          >
            <Box size={16} />
          </button>
          <button 
            onClick={() => setViewSettings(prev => ({ ...prev, showBoard: !prev.showBoard }))}
            className={viewSettings.showBoard ? 'active' : ''}
            title="Toggle Board"
          >
            <Layers size={16} />
          </button>
          <button 
            onClick={() => setViewSettings(prev => ({ ...prev, showTraces: !prev.showTraces }))}
            className={viewSettings.showTraces ? 'active' : ''}
            title="Toggle Traces"
          >
            {viewSettings.showTraces ? <Eye size={16} /> : <EyeOff size={16} />}
          </button>
        </div>

        <div className="toolbar-group">
          <button 
            onClick={() => setViewSettings(prev => ({ ...prev, showShadows: !prev.showShadows }))}
            className={viewSettings.showShadows ? 'active' : ''}
            title="Toggle Shadows"
          >
            <Sun size={16} />
          </button>
          <button onClick={captureScreenshot} title="Take Screenshot">
            <Camera size={16} />
          </button>
          <button 
            onClick={() => setShowSettings(!showSettings)}
            className={showSettings ? 'active' : ''}
            title="Settings"
          >
            <Settings size={16} />
          </button>
        </div>
      </div>

      <div className="viewer-container">
        <div ref={containerRef} className="canvas-container" />
        
        {isLoading && (
          <div className="loading-overlay">
            <div className="loading-spinner" />
            <span>Loading 3D Scene...</span>
          </div>
        )}
      </div>

      {showSettings && (
        <div className="settings-panel">
          <div className="settings-header">
            <h3>3D View Settings</h3>
            <button onClick={() => setShowSettings(false)}>
              ×
            </button>
          </div>
          
          <div className="settings-content">
            <div className="setting-group">
              <label>Ambient Light</label>
              <input
                type="range"
                min="0"
                max="1"
                step="0.1"
                value={viewSettings.ambientLightIntensity}
                onChange={(e) => setViewSettings(prev => ({ 
                  ...prev, 
                  ambientLightIntensity: parseFloat(e.target.value) 
                }))}
              />
              <span>{viewSettings.ambientLightIntensity.toFixed(1)}</span>
            </div>
            
            <div className="setting-group">
              <label>Directional Light</label>
              <input
                type="range"
                min="0"
                max="2"
                step="0.1"
                value={viewSettings.directionalLightIntensity}
                onChange={(e) => setViewSettings(prev => ({ 
                  ...prev, 
                  directionalLightIntensity: parseFloat(e.target.value) 
                }))}
              />
              <span>{viewSettings.directionalLightIntensity.toFixed(1)}</span>
            </div>
            
            <div className="setting-group">
              <label>Camera FOV</label>
              <input
                type="range"
                min="15"
                max="90"
                step="5"
                value={viewSettings.cameraFov}
                onChange={(e) => setViewSettings(prev => ({ 
                  ...prev, 
                  cameraFov: parseInt(e.target.value) 
                }))}
              />
              <span>{viewSettings.cameraFov}°</span>
            </div>
            
            <div className="setting-group">
              <label>Board Thickness</label>
              <input
                type="range"
                min="0.5"
                max="5"
                step="0.1"
                value={viewSettings.boardThickness}
                onChange={(e) => setViewSettings(prev => ({ 
                  ...prev, 
                  boardThickness: parseFloat(e.target.value) 
                }))}
              />
              <span>{viewSettings.boardThickness.toFixed(1)}mm</span>
            </div>
            
            <div className="setting-group">
              <label>Component Height</label>
              <input
                type="range"
                min="0.5"
                max="10"
                step="0.1"
                value={viewSettings.componentHeight}
                onChange={(e) => setViewSettings(prev => ({ 
                  ...prev, 
                  componentHeight: parseFloat(e.target.value) 
                }))}
              />
              <span>{viewSettings.componentHeight.toFixed(1)}mm</span>
            </div>
          </div>
        </div>
      )}

      <div className="viewer-status">
        {selectedComponent && (
          <div className="selected-info">
            <strong>Selected:</strong> {selectedComponent.reference} ({selectedComponent.type})
          </div>
        )}
        <div className="performance-info">
          Camera: {viewSettings.cameraFov}° FOV | 
          Shadows: {viewSettings.showShadows ? 'ON' : 'OFF'}
        </div>
      </div>
    </div>
  );
};

export default PCB3DViewer;