/**
 * Schematic Enhancement Service
 * 
 * React service for two-stage schematic generation workflow integration.
 * Provides TypeScript interfaces and API methods for:
 * 1. Base schematic generation (components only)
 * 2. Connection wizard integration
 * 3. Schematic enhancement with connections
 * 4. Validation and quality assessment
 */

import axios, { AxiosResponse } from 'axios';
import { BOM_ENDPOINTS } from '../config/api';

// ============================================================================
// TypeScript Interfaces
// ============================================================================

export interface Component {
  reference: string;
  value: string;
  description?: string;
  footprint?: string;
  lib_id?: string;
  component_type?: string;
  confidence?: number;
  is_connected?: boolean;
  connections?: Connection[];
}

export interface Connection {
  from_component: string;
  from_pin: string;
  to_component: string;
  to_pin: string;
  net_name: string;
  connection_type?: string;
}

export interface BaseSchematicRequest {
  components: Component[];
  config?: Record<string, any>;
}

export interface BaseSchematicResponse {
  success: boolean;
  schematic_content: string;
  component_count: number;
  metadata: Record<string, any>;
  generation_time_ms: number;
  error_message?: string;
}

export interface EnhancementRequest {
  base_schematic: string;
  connections: Connection[];
  config?: Record<string, any>;
}

export interface EnhancementResponse {
  success: boolean;
  enhanced_schematic: string;
  connections_added: number;
  labels_added: number;
  wires_added: number;
  validation_results: Record<string, any>;
  performance_metrics: Record<string, number>;
  error_message?: string;
}

export interface TwoStageRequest {
  components: Component[];
  connections?: Connection[];
  base_schematic?: string;
  config?: Record<string, any>;
}

export interface TwoStageResponse {
  success: boolean;
  base_schematic: string;
  enhanced_schematic?: string;
  connections_added: number;
  labels_added: number;
  wires_added: number;
  validation_results?: Record<string, any>;
  performance_metrics?: Record<string, number>;
  workflow_used: 'components_only' | 'traditional' | 'two_stage';
  error_message?: string;
}

export interface ValidationRequest {
  schematic_content: string;
  connection_requests?: Connection[];
}

export interface ValidationIssue {
  severity: 'error' | 'warning' | 'info';
  category: string;
  message: string;
  location?: string;
  suggested_fix?: string;
  component_ref?: string;
}

export interface ValidationResponse {
  valid: boolean;
  score: number;
  issues: ValidationIssue[];
  metrics: Record<string, any>;
  recommendations: string[];
}

export interface CompatibilityResponse {
  compatible: boolean;
  services_available: boolean;
  component_count: number;
  issues: string[];
  recommendations: string[];
}

export interface BOMProcessingResult {
  success: boolean;
  workflow_type: 'two_stage_ready' | 'traditional';
  base_schematic?: string;
  schematic_content?: string;
  component_count: number;
  components: Component[];
  wizard_ready: boolean;
  ai_enabled: boolean;
  error_message?: string;
  metadata: {
    filename: string;
    parsing_time: number;
    components_analyzed?: number;
  };
}

export interface ServiceStatus {
  enhancement_available: boolean;
  services: Record<string, { available: boolean; version?: string; error?: string }>;
  capabilities: {
    two_stage_workflow: boolean;
    connection_wizard_integration: boolean;
    intelligent_routing: boolean;
    validation: boolean;
    wire_optimization: boolean;
  };
  performance: {
    avg_base_generation_ms: number;
    avg_enhancement_ms: number;
    avg_validation_ms: number;
  };
}

// ============================================================================
// API Endpoints Configuration
// ============================================================================

const ENHANCEMENT_ENDPOINTS = {
  BASE_SCHEMATIC: '/api/v1/enhancement/base-schematic',
  ENHANCE_SCHEMATIC: '/api/v1/enhancement/enhance-schematic',
  TWO_STAGE_GENERATION: '/api/v1/enhancement/two-stage-generation',
  VALIDATE_SCHEMATIC: '/api/v1/enhancement/validate-schematic',
  CHECK_COMPATIBILITY: '/api/v1/enhancement/check-compatibility',
  BOM_TO_TWO_STAGE: '/api/v1/enhancement/bom-to-two-stage',
  STATUS: '/api/v1/enhancement/status'
};

// ============================================================================
// Schematic Enhancement Service Class
// ============================================================================

export class SchematicEnhancementService {
  private baseURL: string;

  constructor(baseURL: string = process.env.REACT_APP_API_URL || 'http://localhost:3010') {
    this.baseURL = baseURL;
  }

  /**
   * Generate base schematic with components only (Stage 1)
   */
  async generateBaseSchematic(request: BaseSchematicRequest): Promise<BaseSchematicResponse> {
    try {
      const response: AxiosResponse<BaseSchematicResponse> = await axios.post(
        `${this.baseURL}${ENHANCEMENT_ENDPOINTS.BASE_SCHEMATIC}`,
        request,
        {
          headers: { 'Content-Type': 'application/json' },
          timeout: 30000 // 30 second timeout for schematic generation
        }
      );

      return response.data;
    } catch (error: any) {
      console.error('Base schematic generation failed:', error);
      throw new Error(
        error.response?.data?.detail || 
        error.message || 
        'Base schematic generation failed'
      );
    }
  }

  /**
   * Enhance existing schematic with connections (Stage 2)
   */
  async enhanceSchematic(request: EnhancementRequest): Promise<EnhancementResponse> {
    try {
      const response: AxiosResponse<EnhancementResponse> = await axios.post(
        `${this.baseURL}${ENHANCEMENT_ENDPOINTS.ENHANCE_SCHEMATIC}`,
        request,
        {
          headers: { 'Content-Type': 'application/json' },
          timeout: 45000 // 45 second timeout for enhancement
        }
      );

      return response.data;
    } catch (error: any) {
      console.error('Schematic enhancement failed:', error);
      throw new Error(
        error.response?.data?.detail || 
        error.message || 
        'Schematic enhancement failed'
      );
    }
  }

  /**
   * Complete two-stage workflow in single call
   */
  async generateTwoStageSchematic(request: TwoStageRequest): Promise<TwoStageResponse> {
    try {
      const response: AxiosResponse<TwoStageResponse> = await axios.post(
        `${this.baseURL}${ENHANCEMENT_ENDPOINTS.TWO_STAGE_GENERATION}`,
        request,
        {
          headers: { 'Content-Type': 'application/json' },
          timeout: 60000 // 60 second timeout for complete workflow
        }
      );

      return response.data;
    } catch (error: any) {
      console.error('Two-stage generation failed:', error);
      throw new Error(
        error.response?.data?.detail || 
        error.message || 
        'Two-stage generation failed'
      );
    }
  }

  /**
   * Validate enhanced schematic quality
   */
  async validateSchematic(request: ValidationRequest): Promise<ValidationResponse> {
    try {
      const response: AxiosResponse<ValidationResponse> = await axios.post(
        `${this.baseURL}${ENHANCEMENT_ENDPOINTS.VALIDATE_SCHEMATIC}`,
        request,
        {
          headers: { 'Content-Type': 'application/json' },
          timeout: 15000 // 15 second timeout for validation
        }
      );

      return response.data;
    } catch (error: any) {
      console.error('Schematic validation failed:', error);
      throw new Error(
        error.response?.data?.detail || 
        error.message || 
        'Schematic validation failed'
      );
    }
  }

  /**
   * Check compatibility with two-stage workflow
   */
  async checkCompatibility(components: Component[]): Promise<CompatibilityResponse> {
    try {
      const response: AxiosResponse<CompatibilityResponse> = await axios.post(
        `${this.baseURL}${ENHANCEMENT_ENDPOINTS.CHECK_COMPATIBILITY}`,
        components,
        {
          headers: { 'Content-Type': 'application/json' },
          timeout: 10000 // 10 second timeout for compatibility check
        }
      );

      return response.data;
    } catch (error: any) {
      console.error('Compatibility check failed:', error);
      throw new Error(
        error.response?.data?.detail || 
        error.message || 
        'Compatibility check failed'
      );
    }
  }

  /**
   * Process BOM file with two-stage workflow
   */
  async processBOMWithTwoStage(
    file: File,
    useWizard: boolean = true,
    enableAI: boolean = true
  ): Promise<BOMProcessingResult> {
    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('use_wizard', useWizard.toString());
      formData.append('enable_ai', enableAI.toString());

      const response: AxiosResponse<BOMProcessingResult> = await axios.post(
        `${this.baseURL}${ENHANCEMENT_ENDPOINTS.BOM_TO_TWO_STAGE}`,
        formData,
        {
          headers: { 'Content-Type': 'multipart/form-data' },
          timeout: 90000 // 90 second timeout for complete BOM processing
        }
      );

      return response.data;
    } catch (error: any) {
      console.error('BOM processing with two-stage workflow failed:', error);
      throw new Error(
        error.response?.data?.detail || 
        error.message || 
        'BOM processing failed'
      );
    }
  }

  /**
   * Get service status and availability
   */
  async getServiceStatus(): Promise<ServiceStatus> {
    try {
      const response: AxiosResponse<ServiceStatus> = await axios.get(
        `${this.baseURL}${ENHANCEMENT_ENDPOINTS.STATUS}`,
        {
          timeout: 5000 // 5 second timeout for status check
        }
      );

      return response.data;
    } catch (error: any) {
      console.error('Service status check failed:', error);
      // Return degraded status instead of throwing
      return {
        enhancement_available: false,
        services: {},
        capabilities: {
          two_stage_workflow: false,
          connection_wizard_integration: false,
          intelligent_routing: false,
          validation: false,
          wire_optimization: false
        },
        performance: {
          avg_base_generation_ms: 0,
          avg_enhancement_ms: 0,
          avg_validation_ms: 0
        }
      };
    }
  }

  /**
   * Utility: Determine optimal workflow based on component data
   */
  determineOptimalWorkflow(
    components: Component[], 
    hasConnections: boolean = false,
    serviceStatus?: ServiceStatus
  ): 'two_stage' | 'traditional' | 'components_only' {
    // If enhancement services not available, fall back to traditional
    if (!serviceStatus?.enhancement_available) {
      return hasConnections ? 'traditional' : 'components_only';
    }

    // If no connections needed, components only
    if (!hasConnections && components.length > 0) {
      return 'components_only';
    }

    // If connections exist and enhancement available, use two-stage
    if (hasConnections && serviceStatus.capabilities.two_stage_workflow) {
      return 'two_stage';
    }

    // Default to traditional workflow
    return 'traditional';
  }

  /**
   * Utility: Validate component data before processing
   */
  validateComponentData(components: Component[]): { valid: boolean; issues: string[] } {
    const issues: string[] = [];

    if (!Array.isArray(components)) {
      issues.push('Components must be an array');
      return { valid: false, issues };
    }

    if (components.length === 0) {
      issues.push('At least one component is required');
      return { valid: false, issues };
    }

    const requiredFields = ['reference', 'value'];
    components.forEach((component, index) => {
      requiredFields.forEach(field => {
        if (!component[field as keyof Component]) {
          issues.push(`Component ${index}: missing required field '${field}'`);
        }
      });

      // Check reference format
      if (component.reference && !/^[A-Z]+\d+$/.test(component.reference)) {
        issues.push(`Component ${index}: invalid reference format '${component.reference}'`);
      }
    });

    return {
      valid: issues.length === 0,
      issues
    };
  }

  /**
   * Utility: Create sample connection for testing
   */
  createSampleConnection(
    fromComponent: string,
    fromPin: string,
    toComponent: string,
    toPin: string,
    netName?: string
  ): Connection {
    return {
      from_component: fromComponent,
      from_pin: fromPin,
      to_component: toComponent,
      to_pin: toPin,
      net_name: netName || `${fromComponent}_${toComponent}_${Date.now()}`,
      connection_type: 'direct'
    };
  }
}

// ============================================================================
// Default Service Instance
// ============================================================================

export const schematicEnhancementService = new SchematicEnhancementService();

// ============================================================================
// React Hook for Service Integration
// ============================================================================

export const useSchematicEnhancement = () => {
  return {
    service: schematicEnhancementService,
    
    // Convenience methods
    generateBase: (components: Component[], config?: Record<string, any>) =>
      schematicEnhancementService.generateBaseSchematic({ components, config }),
    
    enhance: (baseSchematic: string, connections: Connection[], config?: Record<string, any>) =>
      schematicEnhancementService.enhanceSchematic({ base_schematic: baseSchematic, connections, config }),
    
    generateComplete: (components: Component[], connections?: Connection[], config?: Record<string, any>) =>
      schematicEnhancementService.generateTwoStageSchematic({ components, connections, config }),
    
    validate: (schematicContent: string, connectionRequests?: Connection[]) =>
      schematicEnhancementService.validateSchematic({ schematic_content: schematicContent, connection_requests: connectionRequests }),
    
    checkStatus: () => schematicEnhancementService.getServiceStatus(),
    
    processBOM: (file: File, useWizard?: boolean, enableAI?: boolean) =>
      schematicEnhancementService.processBOMWithTwoStage(file, useWizard, enableAI)
  };
};

export default SchematicEnhancementService;