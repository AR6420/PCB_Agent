/**
 * useSchematicEnhancement Hook Tests
 * 
 * Unit tests for the custom React hook managing two-stage schematic enhancement workflow
 */

import { renderHook, act } from '@testing-library/react';
import { useSchematicEnhancement } from '../useSchematicEnhancement';
import { SchematicEnhancementService } from '../../services/SchematicEnhancementService';

// Mock the SchematicEnhancementService
jest.mock('../../services/SchematicEnhancementService');

const MockedService = SchematicEnhancementService as jest.MockedClass<typeof SchematicEnhancementService>;

describe('useSchematicEnhancement Hook', () => {
  let mockServiceInstance: jest.Mocked<SchematicEnhancementService>;

  beforeEach(() => {
    jest.clearAllMocks();
    
    mockServiceInstance = {
      generateTwoStageSchematic: jest.fn(),
      generateBaseSchematic: jest.fn(),
      enhanceSchematic: jest.fn(),
      validateSchematic: jest.fn(),
      getServiceStatus: jest.fn(),
      checkCompatibility: jest.fn()
    } as any;
    
    MockedService.mockImplementation(() => mockServiceInstance);
  });

  describe('Hook Initialization', () => {
    it('should initialize with default state', () => {
      const { result } = renderHook(() => useSchematicEnhancement());
      
      expect(result.current.state.isLoading).toBe(false);
      expect(result.current.state.error).toBe(null);
      expect(result.current.state.lastOperation).toBe(null);
      expect(result.current.state.progress).toBe(0);
      expect(result.current.service).toBeDefined();
    });

    it('should initialize service with default configuration', () => {
      renderHook(() => useSchematicEnhancement());
      
      expect(MockedService).toHaveBeenCalledWith('http://localhost:3010');
    });

    it('should initialize service with custom configuration', () => {
      const customConfig = {
        baseUrl: 'http://custom-api.com',
        timeout: 45000,
        enableRetry: false
      };
      
      renderHook(() => useSchematicEnhancement(customConfig));
      
      expect(MockedService).toHaveBeenCalledWith('http://custom-api.com');
    });
  });

  describe('Service Method Wrappers', () => {
    it('should handle successful generateComplete operation', async () => {
      const mockResponse = {
        success: true,
        base_schematic: 'mock base content',
        enhanced_schematic: 'mock enhanced content',
        connections_added: 5,
        labels_added: 10,
        wires_added: 8,
        workflow_used: 'two_stage' as const
      };
      
      mockServiceInstance.generateTwoStageSchematic.mockResolvedValue(mockResponse);
      
      const { result } = renderHook(() => useSchematicEnhancement());
      
      let response;
      await act(async () => {
        response = await result.current.generateComplete({
          components: [
            { reference: 'R1', value: '10K' }
          ],
          config: { title: 'Test' }
        });
      });
      
      expect(response).toEqual(mockResponse);
      expect(result.current.state.isLoading).toBe(false);
      expect(result.current.state.error).toBe(null);
      expect(result.current.state.lastOperation).toBe('generateComplete');
    });

    it('should handle successful generateBase operation', async () => {
      const mockResponse = {
        success: true,
        schematic_content: 'mock base content',
        component_count: 3,
        metadata: {},
        generation_time_ms: 1500
      };
      
      mockServiceInstance.generateBaseSchematic.mockResolvedValue(mockResponse);
      
      const { result } = renderHook(() => useSchematicEnhancement());
      
      let response;
      await act(async () => {
        response = await result.current.generateBase({
          components: [
            { reference: 'R1', value: '10K' }
          ],
          config: { title: 'Test' }
        });
      });
      
      expect(response).toEqual(mockResponse);
      expect(result.current.state.lastOperation).toBe('generateBase');
    });

    it('should handle enhance operation', async () => {
      const mockResponse = {
        success: true,
        enhanced_schematic: 'enhanced content',
        connections_added: 3,
        labels_added: 6,
        wires_added: 4,
        validation_results: {},
        performance_metrics: {}
      };
      
      mockServiceInstance.enhanceSchematic.mockResolvedValue(mockResponse);
      
      const { result } = renderHook(() => useSchematicEnhancement());
      
      let response;
      await act(async () => {
        response = await result.current.enhance({
          base_schematic: 'base content',
          connections: [
            {
              from_component: 'R1',
              from_pin: '1',
              to_component: 'C1',
              to_pin: '1',
              net_name: 'VCC'
            }
          ]
        });
      });
      
      expect(response).toEqual(mockResponse);
      expect(result.current.state.lastOperation).toBe('enhance');
    });

    it('should handle validation operation', async () => {
      const mockResponse = {
        valid: true,
        score: 0.95,
        issues: [],
        metrics: {},
        recommendations: []
      };
      
      mockServiceInstance.validateSchematic.mockResolvedValue(mockResponse);
      
      const { result } = renderHook(() => useSchematicEnhancement());
      
      let response;
      await act(async () => {
        response = await result.current.validate({
          schematic_content: 'test content'
        });
      });
      
      expect(response).toEqual(mockResponse);
      expect(result.current.state.lastOperation).toBe('validate');
    });

    it('should handle status check operation', async () => {
      const mockResponse = {
        enhancement_available: true,
        services: {},
        capabilities: {
          two_stage_workflow: true,
          connection_wizard_integration: true,
          intelligent_routing: true,
          validation: true,
          wire_optimization: true
        },
        performance: {
          avg_base_generation_ms: 1500,
          avg_enhancement_ms: 2000,
          avg_validation_ms: 500
        }
      };
      
      mockServiceInstance.getServiceStatus.mockResolvedValue(mockResponse);
      
      const { result } = renderHook(() => useSchematicEnhancement());
      
      let response;
      await act(async () => {
        response = await result.current.checkStatus();
      });
      
      expect(response).toEqual(mockResponse);
      expect(result.current.state.lastOperation).toBe('checkStatus');
    });
  });

  describe('Error Handling', () => {
    it('should handle operation errors', async () => {
      const mockError = new Error('Service unavailable');
      mockServiceInstance.generateTwoStageSchematic.mockRejectedValue(mockError);
      
      const { result } = renderHook(() => useSchematicEnhancement());
      
      await act(async () => {
        try {
          await result.current.generateComplete({
            components: [{ reference: 'R1', value: '10K' }],
            config: { title: 'Test' }
          });
        } catch (error) {
          // Expected to throw
        }
      });
      
      expect(result.current.state.error).toBe('Service unavailable');
      expect(result.current.state.isLoading).toBe(false);
    });

    it('should clear errors', () => {
      const { result } = renderHook(() => useSchematicEnhancement());
      
      act(() => {
        // Simulate error state
        result.current.state.error = 'Test error';
        result.current.clearError();
      });
      
      expect(result.current.state.error).toBe(null);
    });
  });

  describe('State Management', () => {
    it('should update loading state during operations', async () => {
      // Mock a delayed response
      mockServiceInstance.generateBaseSchematic.mockImplementation(
        () => new Promise(resolve => {
          setTimeout(() => resolve({
            success: true,
            schematic_content: 'content',
            component_count: 1,
            metadata: {},
            generation_time_ms: 1000
          }), 100);
        })
      );
      
      const { result } = renderHook(() => useSchematicEnhancement());
      
      act(() => {
        result.current.generateBase({
          components: [{ reference: 'R1', value: '10K' }]
        });
      });
      
      // Should be loading immediately
      expect(result.current.state.isLoading).toBe(true);
      
      // Wait for completion
      await act(async () => {
        await new Promise(resolve => setTimeout(resolve, 150));
      });
      
      expect(result.current.state.isLoading).toBe(false);
    });

    it('should update metrics', async () => {
      mockServiceInstance.generateBaseSchematic.mockResolvedValue({
        success: true,
        schematic_content: 'content',
        component_count: 1,
        metadata: {},
        generation_time_ms: 1000
      });
      
      const { result } = renderHook(() => useSchematicEnhancement());
      
      await act(async () => {
        await result.current.generateBase({
          components: [{ reference: 'R1', value: '10K' }]
        });
      });
      
      expect(result.current.state.metrics.totalOperations).toBe(1);
      expect(result.current.state.metrics.lastOperationTime).toBeGreaterThan(0);
    });

    it('should reset state', () => {
      const { result } = renderHook(() => useSchematicEnhancement());
      
      act(() => {
        result.current.reset();
      });
      
      expect(result.current.state.isLoading).toBe(false);
      expect(result.current.state.error).toBe(null);
      expect(result.current.state.lastOperation).toBe(null);
      expect(result.current.state.progress).toBe(0);
      expect(result.current.state.metrics.totalOperations).toBe(0);
    });
  });
});