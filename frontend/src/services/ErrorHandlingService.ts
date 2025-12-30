/**
 * Enhanced Error Handling Service
 * 
 * Integrates with the comprehensive fallback system to provide
 * actionable error messages and recovery options to users.
 */

import { API_BASE_URL } from '../config/api';

export interface ActionableError {
  title: string;
  message: string;
  category: 'data_quality' | 'validation' | 'system' | 'network' | 'user_input' | 'configuration';
  severity: 'critical' | 'high' | 'medium' | 'low';
  user_actions: string[];
  technical_details?: string;
  help_links: string[];
  recovery_options: RecoveryOption[];
  progress_info?: string;
  example_fix?: string;
}

export interface RecoveryOption {
  title: string;
  description: string;
  action: string;
  priority: 'high' | 'medium' | 'low';
  available: boolean;
}

export interface ErrorResponse {
  error: {
    title: string;
    message: string;
    category: string;
    severity: string;
    technical_details?: string;
  };
  user_guidance: {
    actions: string[];
    recovery_options: RecoveryOption[];
    help_links: string[];
    example_fix?: string;
  };
  progress?: string;
  support: {
    category: string;
    severity: string;
    can_continue: boolean;
  };
}

export interface ValidationSummary {
  overview: {
    total_components: number;
    passed: number;
    failed: number;
    success_rate: number;
  };
  issues_by_category: Record<string, {
    count: number;
    examples: any[];
    fix_suggestions: string[];
  }>;
  recommendations: string[];
  next_steps: string[];
}

export class ErrorHandlingService {
  private static instance: ErrorHandlingService;

  static getInstance(): ErrorHandlingService {
    if (!ErrorHandlingService.instance) {
      ErrorHandlingService.instance = new ErrorHandlingService();
    }
    return ErrorHandlingService.instance;
  }

  /**
   * Transform any error into an actionable error message
   */
  async transformError(
    originalError: Error | string,
    context?: Record<string, any>,
    componentInfo?: Record<string, any>
  ): Promise<ActionableError> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/utils/actionable-error`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          original_error: typeof originalError === 'string' ? originalError : originalError.message,
          context,
          component_info: componentInfo,
        }),
      });

      if (response.ok) {
        const errorData: ErrorResponse = await response.json();
        return this.mapResponseToActionableError(errorData);
      }
    } catch (err) {
      console.warn('Failed to transform error, using fallback:', err);
    }

    // Fallback to local error transformation
    return this.createFallbackError(originalError, context);
  }

  /**
   * Get validation summary for component issues
   */
  async getValidationSummary(
    totalComponents: number,
    failedComponents: string[],
    issues: any[]
  ): Promise<ValidationSummary> {
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/utils/validation-summary`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          total_components: totalComponents,
          failed_components: failedComponents,
          issues,
        }),
      });

      if (response.ok) {
        return await response.json();
      }
    } catch (err) {
      console.warn('Failed to get validation summary, using fallback:', err);
    }

    // Fallback validation summary
    return this.createFallbackValidationSummary(totalComponents, failedComponents, issues);
  }

  /**
   * Check if error indicates a recoverable scenario
   */
  isRecoverableError(error: ActionableError): boolean {
    return ['data_quality', 'validation', 'user_input'].includes(error.category) ||
           error.severity === 'low' ||
           error.recovery_options.some(option => option.available);
  }

  /**
   * Get recovery actions for specific error categories
   */
  getRecoveryActions(category: string, severity: string): RecoveryOption[] {
    const baseActions: Record<string, RecoveryOption[]> = {
      data_quality: [
        {
          title: 'Use Data Repair Tool',
          description: 'Automatically fix common data issues',
          action: 'repair_data',
          priority: 'high',
          available: true,
        },
        {
          title: 'Try Manual Mode',
          description: 'Continue with reduced validation',
          action: 'manual_mode',
          priority: 'medium',
          available: true,
        },
        {
          title: 'Edit Component Data',
          description: 'Fix issues in your BOM file',
          action: 'edit_data',
          priority: 'low',
          available: true,
        },
      ],
      validation: [
        {
          title: 'Use Progressive Initialization',
          description: 'Try multiple initialization strategies',
          action: 'progressive_init',
          priority: 'high',
          available: true,
        },
        {
          title: 'Use Partial Initialization',
          description: 'Initialize with incomplete data',
          action: 'partial_init',
          priority: 'high',
          available: true,
        },
        {
          title: 'Skip Validation',
          description: 'Continue without strict validation',
          action: 'skip_validation',
          priority: 'medium',
          available: true,
        },
      ],
      system: [
        {
          title: 'Refresh and Retry',
          description: 'Start fresh with a new session',
          action: 'refresh',
          priority: 'high',
          available: true,
        },
        {
          title: 'Use Emergency Mode',
          description: 'Basic functionality with minimal features',
          action: 'emergency_mode',
          priority: 'medium',
          available: true,
        },
        {
          title: 'Contact Support',
          description: 'Get help with technical issues',
          action: 'contact_support',
          priority: 'low',
          available: true,
        },
      ],
      network: [
        {
          title: 'Check Connection',
          description: 'Verify internet connectivity',
          action: 'check_connection',
          priority: 'high',
          available: true,
        },
        {
          title: 'Retry Operation',
          description: 'Try the same operation again',
          action: 'retry',
          priority: 'high',
          available: true,
        },
        {
          title: 'Use Offline Mode',
          description: 'Continue without network features',
          action: 'offline_mode',
          priority: 'medium',
          available: false, // Not yet implemented
        },
      ],
    };

    return baseActions[category] || baseActions.system;
  }

  private mapResponseToActionableError(errorData: ErrorResponse): ActionableError {
    return {
      title: errorData.error.title,
      message: errorData.error.message,
      category: errorData.error.category as ActionableError['category'],
      severity: errorData.error.severity as ActionableError['severity'],
      user_actions: errorData.user_guidance.actions,
      technical_details: errorData.error.technical_details,
      help_links: errorData.user_guidance.help_links,
      recovery_options: errorData.user_guidance.recovery_options,
      progress_info: errorData.progress,
      example_fix: errorData.user_guidance.example_fix,
    };
  }

  private createFallbackError(
    originalError: Error | string,
    context?: Record<string, any>
  ): ActionableError {
    const errorMessage = typeof originalError === 'string' ? originalError : originalError.message;
    
    // Pattern-based error categorization
    let category: ActionableError['category'] = 'system';
    let severity: ActionableError['severity'] = 'medium';
    let title = 'Unexpected Error Occurred';
    let userActions: string[] = [];

    if (errorMessage.toLowerCase().includes('validation') || errorMessage.includes('required')) {
      category = 'validation';
      severity = 'high';
      title = 'Validation Error';
      userActions = [
        'Check component data for missing or invalid values',
        'Ensure all components have references and values',
        'Use manual mode to skip strict validation',
        'Try the progressive initialization endpoint',
      ];
    } else if (errorMessage.toLowerCase().includes('network') || errorMessage.includes('fetch')) {
      category = 'network';
      severity = 'high';
      title = 'Network Connection Failed';
      userActions = [
        'Check your internet connection',
        'Try refreshing the page',
        'Contact support if the issue persists',
      ];
    } else if (errorMessage.toLowerCase().includes('file') || errorMessage.includes('format')) {
      category = 'data_quality';
      severity = 'medium';
      title = 'Data Format Issue';
      userActions = [
        'Check that you uploaded a valid BOM file',
        'Ensure the file has the correct format (CSV, Excel, JSON)',
        'Try refreshing the page and uploading again',
        'Use the data repair tool to normalize the format',
      ];
    } else {
      userActions = [
        'Try refreshing the page and starting over',
        'Check that your BOM file is properly formatted',
        'Use manual mode to bypass automatic processing',
        'Contact support if the issue persists',
      ];
    }

    return {
      title,
      message: errorMessage,
      category,
      severity,
      user_actions: userActions,
      technical_details: `Original error: ${errorMessage}`,
      help_links: [],
      recovery_options: this.getRecoveryActions(category, severity),
      example_fix: this.getExampleFix(category),
    };
  }

  private createFallbackValidationSummary(
    totalComponents: number,
    failedComponents: string[],
    issues: any[]
  ): ValidationSummary {
    const passed = totalComponents - failedComponents.length;
    const successRate = totalComponents > 0 ? (passed / totalComponents) * 100 : 0;

    let recommendations: string[] = [];
    let nextSteps: string[] = [];

    if (failedComponents.length === 0) {
      recommendations.push('✅ All components passed validation!');
    } else if (failedComponents.length < totalComponents * 0.2) {
      recommendations.push('Most components are valid - minor fixes needed');
      nextSteps.push('Fix the few remaining issues or use manual mode');
    } else if (failedComponents.length < totalComponents * 0.5) {
      recommendations.push('Moderate data quality issues detected');
      nextSteps.push('Use data repair tool or progressive initialization');
    } else {
      recommendations.push('Significant data quality issues - major repairs needed');
      nextSteps.push('Use progressive initialization with data repair');
    }

    return {
      overview: {
        total_components: totalComponents,
        passed,
        failed: failedComponents.length,
        success_rate: successRate,
      },
      issues_by_category: {},
      recommendations,
      next_steps: nextSteps,
    };
  }

  private getExampleFix(category: string): string | undefined {
    const examples: Record<string, string> = {
      data_quality: 'Example: Change "Unknown" to "1K" (for resistor) or "100nF" (for capacitor)',
      validation: 'Example: R1: "1K resistor", C1: "100nF ceramic capacitor", U1: "ATmega328P microcontroller"',
    };

    return examples[category];
  }
}

// Export singleton instance
export const errorHandlingService = ErrorHandlingService.getInstance();