/**
 * Wizard Steps - Step Management and Navigation
 * 
 * Provides step progress indicator, navigation controls, and animated
 * transitions between wizard steps with validation.
 */

import React, { useState, useEffect } from 'react';
import { WizardStep, WizardStepsProps, WizardMode } from './ConnectionWizard.types';
import { useWizard } from './WizardContext';
import styles from './ConnectionWizard.module.css';

// Step Configuration
interface StepConfig {
  step: WizardStep;
  title: string;
  description: string;
  icon: string;
  optional?: boolean;
  skipInModes?: WizardMode[];
}

const DEFAULT_STEPS: StepConfig[] = [
  {
    step: WizardStep.WELCOME,
    title: 'Welcome',
    description: 'Initialize connection wizard',
    icon: '🚀',
    optional: false
  },
  {
    step: WizardStep.CONNECTION_DEFINITION,
    title: 'Connection Definition',
    description: 'Define electrical connections',
    icon: '🔌',
    optional: false
  },
  {
    step: WizardStep.FINALIZE,
    title: 'Finalize',
    description: 'Complete and export',
    icon: '✅',
    optional: false
  }
];

// Step Status Enum
enum StepStatus {
  PENDING = 'pending',
  CURRENT = 'current',
  COMPLETED = 'completed',
  SKIPPED = 'skipped',
  ERROR = 'error'
}

interface WizardStepsState {
  completedSteps: Set<WizardStep>;
  stepStatuses: Map<WizardStep, StepStatus>;
  canProceedFromStep: Map<WizardStep, boolean>;
}

const WizardSteps: React.FC<WizardStepsProps> = ({
  currentStep,
  onStepChange,
  canProceed,
  isLoading = false,
  steps = DEFAULT_STEPS
}) => {
  const {
    mode,
    session,
    connections,
    validationResult,
    error
  } = useWizard();

  const [state, setState] = useState<WizardStepsState>({
    completedSteps: new Set(),
    stepStatuses: new Map(),
    canProceedFromStep: new Map()
  });

  // Filter steps based on wizard mode
  const activeSteps = steps.filter(step => 
    !step.skipInModes?.includes(mode)
  );

  // Calculate step statuses
  useEffect(() => {
    const newStatuses = new Map<WizardStep, StepStatus>();
    const newCanProceed = new Map<WizardStep, boolean>();
    
    activeSteps.forEach((stepConfig, index) => {
      const step = stepConfig.step;
      
      // Determine step status
      if (step === currentStep) {
        newStatuses.set(step, StepStatus.CURRENT);
      } else if (state.completedSteps.has(step)) {
        newStatuses.set(step, StepStatus.COMPLETED);
      } else if (stepConfig.skipInModes?.includes(mode)) {
        newStatuses.set(step, StepStatus.SKIPPED);
      } else {
        const currentIndex = activeSteps.findIndex(s => s.step === currentStep);
        if (index < currentIndex) {
          newStatuses.set(step, StepStatus.COMPLETED);
        } else {
          newStatuses.set(step, StepStatus.PENDING);
        }
      }
      
      // Determine if can proceed from this step
      newCanProceed.set(step, canProceedFromStep(step));
    });

    setState(prev => ({
      ...prev,
      stepStatuses: newStatuses,
      canProceedFromStep: newCanProceed
    }));
  }, [currentStep, mode, state.completedSteps, activeSteps, connections, validationResult, session]);

  // Check if can proceed from a specific step
  const canProceedFromStep = (step: WizardStep): boolean => {
    switch (step) {
      case WizardStep.WELCOME:
        return !!session;

      case WizardStep.CONNECTION_DEFINITION:
        return true; // Can always proceed to finalize from connection definition

      case WizardStep.FINALIZE:
        return true; // Finalize step handles its own validation

      default:
        return true;
    }
  };

  // Handle step click
  const handleStepClick = (step: WizardStep) => {
    const stepIndex = activeSteps.findIndex(s => s.step === step);
    const currentIndex = activeSteps.findIndex(s => s.step === currentStep);

    // Allow navigation to previous steps or next step if current step allows it
    if (stepIndex < currentIndex ||
        (stepIndex === currentIndex + 1 && canProceed)) {
      onStepChange(step);
    }
  };

  // Mark step as completed
  const markStepCompleted = (step: WizardStep) => {
    setState(prev => ({
      ...prev,
      completedSteps: new Set(prev.completedSteps).add(step)
    }));
  };

  // Get step progress percentage
  const getProgressPercentage = (): number => {
    const currentIndex = activeSteps.findIndex(s => s.step === currentStep);
    return ((currentIndex + 1) / activeSteps.length) * 100;
  };

  // Get step class name
  const getStepClassName = (step: WizardStep): string => {
    const status = state.stepStatuses.get(step) || StepStatus.PENDING;
    const baseClass = styles.wizardStep;
    
    const statusClasses = {
      [StepStatus.PENDING]: styles.stepPending,
      [StepStatus.CURRENT]: styles.stepCurrent,
      [StepStatus.COMPLETED]: styles.stepCompleted,
      [StepStatus.SKIPPED]: styles.stepSkipped,
      [StepStatus.ERROR]: styles.stepError
    };
    
    return `${baseClass} ${statusClasses[status]}`;
  };

  // Get step clickability
  const isStepClickable = (step: WizardStep): boolean => {
    const stepIndex = activeSteps.findIndex(s => s.step === step);
    const currentIndex = activeSteps.findIndex(s => s.step === currentStep);

    return (
      stepIndex < currentIndex ||
      (stepIndex === currentIndex + 1 && canProceed) ||
      state.completedSteps.has(step)
    ) && !isLoading;
  };

  return (
    <div className={styles.wizardStepsContainer}>
      {/* Progress Bar */}
      <div className={styles.progressBarContainer}>
        <div className={styles.progressBarBackground}>
          <div 
            className={styles.progressBarFill}
            style={{ width: `${getProgressPercentage()}%` }}
          />
        </div>
        <div className={styles.progressText}>
          Step {activeSteps.findIndex(s => s.step === currentStep) + 1} of {activeSteps.length}
        </div>
      </div>

      {/* Step Navigation */}
      <div className={styles.stepsNavigation}>
        {activeSteps.map((stepConfig, index) => {
          const status = state.stepStatuses.get(stepConfig.step) || StepStatus.PENDING;
          const isClickable = isStepClickable(stepConfig.step);
          const canProceedFromThis = state.canProceedFromStep.get(stepConfig.step) || false;
          
          return (
            <div key={stepConfig.step} className={styles.stepGroup}>
              {/* Connection Line */}
              {index > 0 && (
                <div className={`${styles.stepConnection} ${
                  status === StepStatus.COMPLETED ? styles.connectionCompleted : ''
                }`} />
              )}
              
              {/* Step Circle */}
              <div
                className={`${getStepClassName(stepConfig.step)} ${
                  isClickable ? styles.stepClickable : ''
                } ${error && stepConfig.step === currentStep ? styles.stepError : ''}`}
                onClick={() => isClickable && handleStepClick(stepConfig.step)}
                role="button"
                tabIndex={isClickable ? 0 : -1}
                onKeyDown={(e) => {
                  if ((e.key === 'Enter' || e.key === ' ') && isClickable) {
                    handleStepClick(stepConfig.step);
                  }
                }}
                aria-label={`${stepConfig.title}: ${stepConfig.description}`}
              >
                <div className={styles.stepIcon}>
                  {status === StepStatus.COMPLETED ? '✓' : 
                   status === StepStatus.ERROR ? '⚠️' :
                   isLoading && stepConfig.step === currentStep ? '⏳' :
                   stepConfig.icon}
                </div>
                <div className={styles.stepContent}>
                  <div className={styles.stepTitle}>{stepConfig.title}</div>
                  <div className={styles.stepDescription}>{stepConfig.description}</div>
                  {stepConfig.optional && (
                    <div className={styles.stepOptional}>Optional</div>
                  )}
                </div>
              </div>

              {/* Step Status Indicators */}
              {stepConfig.step === currentStep && (
                <div className={styles.stepStatusIndicators}>
                  {isLoading && (
                    <div className={styles.stepIndicator}>
                      <span className={styles.loadingSpinner} />
                      Loading...
                    </div>
                  )}
                  {error && (
                    <div className={`${styles.stepIndicator} ${styles.errorIndicator}`}>
                      <span>⚠️</span>
                      {error}
                    </div>
                  )}
                  {!canProceedFromThis && !isLoading && !error && (
                    <div className={`${styles.stepIndicator} ${styles.warningIndicator}`}>
                      <span>⚠️</span>
                      Complete this step to continue
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Step Summary */}
      <div className={styles.stepSummary}>
        <div className={styles.summaryItem}>
          <span className={styles.summaryLabel}>Components:</span>
          <span className={styles.summaryValue}>{session?.component_count || 0}</span>
        </div>
        <div className={styles.summaryItem}>
          <span className={styles.summaryLabel}>Connections:</span>
          <span className={styles.summaryValue}>{connections.length}</span>
        </div>
        <div className={styles.summaryItem}>
          <span className={styles.summaryLabel}>Mode:</span>
          <span className={styles.summaryValue}>
            {mode === WizardMode.AI_ASSISTED ? 'AI Assisted' : 'Skip'}
          </span>
        </div>
      </div>

      {/* Quick Actions */}
      <div className={styles.quickActions}>
        {currentStep === WizardStep.CONNECTION_DEFINITION && (
          <button
            className={styles.quickActionButton}
            onClick={() => onStepChange(WizardStep.FINALIZE)}
            disabled={isLoading}
          >
            ✅ Generate Schematic
          </button>
        )}
      </div>
    </div>
  );
};

export default WizardSteps;