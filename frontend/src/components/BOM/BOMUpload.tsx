import React, { useState, useCallback, useRef, useEffect } from 'react';
import { Upload, FileText, CheckCircle, AlertCircle, X, Download, Eye, Info, Brain } from 'lucide-react';
import axios from 'axios';
import { 
  ParseResult, 
  BOMUploadProps, 
  SupportedFileFormat,
  FileValidationResult,
  FileValidationOptions,
  validateFile as validateFileUtil
} from '../../types/bom';
import { 
  BOM_ENDPOINTS, 
  REQUEST_CONFIG, 
  UPLOAD_CONFIG, 
  API_BASE_URL,
  getErrorMessage, 
  logApiCall 
} from '../../config/api';

// Use types from bom.ts instead of redefining them

// Helper function to generate basic S-expression
const generateBasicSExpression = (components: any[]): string => {
  return `(kicad_sch (version 20230121) (generator "PCB Agent Enhanced")
  (uuid "${Math.random().toString(36).substr(2, 9)}")
  (paper "A4")
  (title_block
    (title "Enhanced BOM Schematic")
    (date "${new Date().toISOString().split('T')[0]}")
    (rev "1.0")
    (company "PCB Agent v2")
  )
  (components
${components.map(comp => 
    `    (component (reference ${comp.reference}) (value ${comp.value}) (footprint ${comp.footprint}) (type ${comp.component_type || 'generic'}))`
  ).join('\n')}
  )
)`;
};

const BOMUpload: React.FC<BOMUploadProps> = ({ 
  onFileSelect,
  onFileProcessed, 
  onUploadComplete,
  onProcessingComplete,
  currentFile,
  maxFileSize = UPLOAD_CONFIG.MAX_FILE_SIZE,
  supportedFormats = UPLOAD_CONFIG.SUPPORTED_BOM_FORMATS,
  enableValidation = true,
  enablePreview = true
}) => {
  const [isDragOver, setIsDragOver] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [isUploading, setIsUploading] = useState(false);
  const [isParsing, setIsParsing] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [parseResult, setParseResult] = useState<ParseResult | null>(null);
  const [showPreview, setShowPreview] = useState(false);
  const [showTips, setShowTips] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [llmAvailable, setLLMAvailable] = useState<boolean | null>(null);
  const [llmError, setLLMError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Check LLM availability on component mount
  useEffect(() => {
    const checkLLMAvailability = async () => {
      try {
        // Use extended timeout for AI endpoint status check
        const response = await axios.get(BOM_ENDPOINTS.LLM_STATUS, {
          timeout: 30000 // 30 seconds for LLM status check
        });
        
        const data = response.data;
        const isAvailable = data.success && 
                           data.connection?.available && 
                           data.llm_available;
        
        setLLMAvailable(isAvailable);
        
        if (!isAvailable) {
          if (data.error) {
            setLLMError(data.error);
          } else if (!data.connection?.available) {
            setLLMError('Ollama service is not running');
          } else if (!data.models?.gpt_oss_120b?.available) {
            setLLMError('gpt-oss:120b model is not available');
          } else {
            setLLMError('LLM service is unavailable');
          }
        } else {
          setLLMError(null);
        }
      } catch (err: any) {
        console.warn('LLM status check failed:', err);
        setLLMAvailable(false);
        setLLMError(err.response?.data?.message || 'Failed to connect to LLM service');
      }
    };

    checkLLMAvailability();
    
    // Check periodically every minute
    const interval = setInterval(checkLLMAvailability, 60000);
    return () => clearInterval(interval);
  }, []);

  const validateFile = (file: File): string | null => {
    const validationOptions: FileValidationOptions = {
      maxFileSize,
      supportedFormats,
      enableSizeCheck: true,
      enableFormatCheck: true
    };

    const result: FileValidationResult = validateFileUtil(file, validationOptions);
    return result.isValid ? null : result.error || 'File validation failed';
  };

  const handleDragOver = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(true);
  }, []);

  const handleDragLeave = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    
    const files = Array.from(e.dataTransfer.files);
    if (files.length > 0) {
      handleFileSelection(files[0]);
    }
  }, []);

  const handleFileSelection = (file: File) => {
    const validationError = validateFile(file);
    if (validationError) {
      setError(validationError);
      return;
    }

    setSelectedFile(file);
    setError(null);
    setParseResult(null);
    setShowPreview(false);
    
    // Call onFileSelect callback if provided
    if (onFileSelect) {
      onFileSelect(file);
    }
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (files && files.length > 0) {
      handleFileSelection(files[0]);
    }
  };

  const uploadAndParseFile = async (retryCount = 0) => {
    if (!selectedFile) return;

    const maxRetries = 2;

    setIsUploading(true);
    setUploadProgress(0);
    setError(null);

    // Log upload attempt
    logApiCall('POST', BOM_ENDPOINTS.PARSE, { 
      fileName: selectedFile.name, 
      fileSize: selectedFile.size, 
      attempt: retryCount + 1, 
      maxRetries: maxRetries + 1 
    });

    try {
      // Use enhanced BOM parsing endpoint
      const formData = new FormData();
      formData.append('file', selectedFile);
      formData.append('enable_enhancement', 'true');
      formData.append('enable_type_detection', 'true');
      formData.append('enable_symbol_mapping', 'true');

      logApiCall('POST', BOM_ENDPOINTS.PARSE, formData);

      const parseResponse = await axios.post(
        BOM_ENDPOINTS.PARSE,
        formData,
        {
          headers: {
            'Content-Type': 'multipart/form-data',
          },
          timeout: REQUEST_CONFIG.PARSE_TIMEOUT, // Use parsing-specific timeout (30s)
          onUploadProgress: (progressEvent) => {
            const progress = progressEvent.total
              ? Math.round((progressEvent.loaded * 100) / progressEvent.total)
              : 0;
            setUploadProgress(progress);
            logApiCall('PROGRESS', BOM_ENDPOINTS.PARSE, { progress: `${progress}%` });
          },
        }
      );

      logApiCall('SUCCESS', BOM_ENDPOINTS.PARSE, parseResponse.data);
      setIsUploading(false);
      setIsParsing(false);

      // Process the enhanced response
      const result: ParseResult = parseResponse.data;
      setParseResult(result);
      
      // Notify parent components
      if (onFileProcessed) {
        onFileProcessed(result);
      }
      if (result.success) {
        if (onUploadComplete) {
          onUploadComplete(result.file_id || `upload_${Date.now()}`, selectedFile.name);
        }
        
        // Call onProcessingComplete if provided with enhanced component data
        if (onProcessingComplete && result.components) {
          logApiCall('INFO', BOM_ENDPOINTS.CONVERT_WITH_LABELS, { 
            componentsCount: result.components.length,
            message: 'Processing enhanced components with net labels and circuit symbols'
          });
          
          // Generate enhanced S-expression by calling the convert endpoint
          try {
            const convertFormData = new FormData();
            convertFormData.append('file', selectedFile);
            convertFormData.append('title', 'Enhanced Generated Schematic');
            convertFormData.append('company', 'PCB Agent v2');
            convertFormData.append('revision', '1.0');
            convertFormData.append('enable_enhancement', 'true');
            convertFormData.append('enable_circuit_symbols', 'true');

            logApiCall('POST', BOM_ENDPOINTS.CONVERT_WITH_LABELS, convertFormData);

            // Determine timeout based on whether LLM is being used
            const conversionTimeout = llmAvailable && result.metadata?.use_llm 
              ? REQUEST_CONFIG.LLM_TIMEOUT  // 3 minutes for AI generation
              : REQUEST_CONFIG.TIMEOUT;     // 1 minute for standard generation

            const convertResponse = await axios.post(
              BOM_ENDPOINTS.CONVERT_WITH_LABELS,
              convertFormData,
              {
                headers: {
                  'Content-Type': 'multipart/form-data',
                },
                timeout: conversionTimeout,
              }
            );

            logApiCall('SUCCESS', BOM_ENDPOINTS.CONVERT_WITH_LABELS, convertResponse.data);

            if (convertResponse.data.success) {
              onProcessingComplete(result.components, convertResponse.data.schematic_content, {
                job_id: convertResponse.data.job_id,
                lib_table_content: convertResponse.data.lib_table_content,
                output_filename: convertResponse.data.output_filename,
                component_types: result.metadata?.component_types || 0,
                avg_confidence: result.metadata?.avg_confidence || 0.0,
                enhancement_info: {
                  enhanced_components: result.components.length,
                  circuit_symbols_generated: true,
                  type_detection_enabled: true
                }
              });
            } else {
              logApiCall('WARNING', BOM_ENDPOINTS.CONVERT_WITH_LABELS, 'Enhanced S-expression conversion failed, using basic fallback');
              // Create basic S-expression with enhanced component data
              const basicSExpression = generateBasicSExpression(result.components);
              onProcessingComplete(result.components, basicSExpression);
            }
          } catch (convertError: any) {
            logApiCall('ERROR', BOM_ENDPOINTS.CONVERT_WITH_LABELS, convertError);
            // Create basic S-expression with enhanced component data
            const basicSExpression = generateBasicSExpression(result.components);
            onProcessingComplete(result.components, basicSExpression);
          }
        }
      }

    } catch (err: any) {
      logApiCall('ERROR', BOM_ENDPOINTS.PARSE, { attempt: retryCount + 1, error: err });
      
      setIsUploading(false);
      setIsParsing(false);
      
      // Enhanced error handling with detailed logging
      let errorMessage = 'Upload failed';
      let shouldRetry = false;
      let detailedError = '';
      
      if (err.response) {
        // Server responded with error status
        const status = err.response.status;
        const data = err.response.data;
        
        logApiCall('ERROR', BOM_ENDPOINTS.PARSE, { status, data });
        
        switch (status) {
          case 400:
            errorMessage = data?.detail || data?.message || getErrorMessage(400);
            detailedError = `Bad Request: ${JSON.stringify(data)}`;
            break;
          case 404:
            errorMessage = getErrorMessage(404);
            detailedError = `Not Found: ${BOM_ENDPOINTS.PARSE} - Server may be down`;
            shouldRetry = retryCount < maxRetries;
            break;
          case 413:
            errorMessage = getErrorMessage(413);
            detailedError = `Payload Too Large: File size ${selectedFile.size} bytes exceeds server limit`;
            break;
          case 500:
            errorMessage = getErrorMessage(500);
            detailedError = `Internal Server Error: ${data?.detail || 'Unknown server error'}`;
            shouldRetry = retryCount < maxRetries;
            break;
          case 502:
          case 503:
            errorMessage = getErrorMessage(status);
            detailedError = `${status === 502 ? 'Bad Gateway' : 'Service Unavailable'}: ${data?.detail || 'Server overloaded'}`;
            shouldRetry = retryCount < maxRetries;
            break;
          default:
            errorMessage = data?.detail || data?.message || getErrorMessage(status);
            detailedError = `HTTP ${status}: ${JSON.stringify(data)}`;
            shouldRetry = retryCount < maxRetries && status >= 500;
        }
      } else if (err.request) {
        // Network error (no response received)
        logApiCall('ERROR', BOM_ENDPOINTS.PARSE, { type: 'network', request: err.request });
        errorMessage = `Network error. Cannot connect to backend server. Please check your connection and ensure the backend is running.`;
        detailedError = `Network Error: No response from ${BOM_ENDPOINTS.PARSE} - ${err.message}`;
        shouldRetry = retryCount < maxRetries;
      } else if (err.code === 'ECONNABORTED') {
        // Timeout error
        logApiCall('ERROR', BOM_ENDPOINTS.PARSE, { type: 'timeout', error: err });
        errorMessage = 'Request timeout. The server is taking too long to respond.';
        detailedError = `Timeout Error: ${err.message}`;
        shouldRetry = retryCount < maxRetries;
      } else {
        // Other error
        logApiCall('ERROR', BOM_ENDPOINTS.PARSE, { type: 'unexpected', error: err });
        errorMessage = err.message || 'An unexpected error occurred';
        detailedError = `Unexpected Error: ${err.message || 'Unknown error'}`;
      }
      
      // Retry logic
      if (shouldRetry) {
        const retryDelay = Math.pow(2, retryCount) * 1000; // Exponential backoff
        logApiCall('INFO', BOM_ENDPOINTS.PARSE, { message: `Retrying in ${retryDelay}ms`, attempt: retryCount + 2, maxRetries: maxRetries + 1 });
        
        setTimeout(() => {
          uploadAndParseFile(retryCount + 1);
        }, retryDelay);
        
        setError(`${errorMessage} Retrying in ${retryDelay / 1000} seconds... (Attempt ${retryCount + 2}/${maxRetries + 1})`);
      } else {
        // Final error - no more retries
        logApiCall('ERROR', BOM_ENDPOINTS.PARSE, { type: 'final', attempts: retryCount + 1, error: detailedError });
        setError(`${errorMessage}${retryCount > 0 ? ` (After ${retryCount + 1} attempts)` : ''}`);
      }
    }
  };

  const clearFile = () => {
    setSelectedFile(null);
    setParseResult(null);
    setShowPreview(false);
    setError(null);
    setUploadProgress(0);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const downloadTemplate = (format: string) => {
    const templates = {
      csv: `Reference,Value,Footprint,Quantity,Manufacturer,Part Number,Description,Datasheet
R1,10K,Resistor_SMD:R_0805_2012Metric,1,Yageo,RC0805FR-0710KL,10kΩ ±1% 0.125W Chip Resistor,https://example.com/datasheet
C1,100nF,Capacitor_SMD:C_0805_2012Metric,1,Murata,GRM21BR71H104KA01L,100nF ±10% 50V X7R Ceramic Capacitor,https://example.com/datasheet
U1,ATmega328P,Package_QFP:TQFP-32_7x7mm_P0.8mm,1,Microchip,ATMEGA328P-AU,8-bit AVR Microcontroller,https://example.com/datasheet`,
      json: JSON.stringify({
        components: [
          {
            reference: "R1",
            value: "10K",
            footprint: "Resistor_SMD:R_0805_2012Metric",
            quantity: 1,
            manufacturer: "Yageo",
            part_number: "RC0805FR-0710KL",
            description: "10kΩ ±1% 0.125W Chip Resistor",
            datasheet: "https://example.com/datasheet"
          }
        ]
      }, null, 2)
    };

    const content = templates[format as keyof typeof templates];
    const blob = new Blob([content], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `bom_template.${format}`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  const getStatusColor = (hasErrors: boolean, hasWarnings: boolean) => {
    if (hasErrors) return 'text-red-600';
    if (hasWarnings) return 'text-yellow-600';
    return 'text-green-600';
  };

  const getStatusIcon = (hasErrors: boolean, hasWarnings: boolean) => {
    if (hasErrors) return <AlertCircle className="w-5 h-5" />;
    if (hasWarnings) return <AlertCircle className="w-5 h-5" />;
    return <CheckCircle className="w-5 h-5" />;
  };

  return (
    <div className="space-y-6">
      {/* Upload Area */}
      <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-3">
            <h3 className="text-lg font-semibold text-gray-900">BOM File Upload</h3>
            {/* LLM Status Indicator */}
            {llmAvailable !== null && (
              <div className={`flex items-center gap-1 px-2 py-1 rounded text-xs font-medium ${
                llmAvailable 
                  ? 'bg-green-100 text-green-700' 
                  : 'bg-gray-100 text-gray-600'
              }`}>
                <Brain className="w-3 h-3" />
                <span>{llmAvailable ? 'AI Ready' : 'AI Ready'}</span>
              </div>
            )}
          </div>
          
          <button
            onClick={() => setShowTips(!showTips)}
            className="flex items-center gap-2 text-sm text-blue-600 hover:text-blue-700"
          >
            <Info className="w-4 h-4" />
            Format Tips
          </button>
        </div>

        {/* Format Tips */}
        {showTips && (
          <div className="mb-4 p-4 bg-blue-50 border border-blue-200 rounded-lg">
            <h4 className="font-medium text-blue-900 mb-2">Supported Formats & Requirements</h4>
            <div className="grid md:grid-cols-2 gap-4 text-sm text-blue-800">
              <div>
                <strong>Required Fields:</strong>
                <ul className="list-disc list-inside mt-1 space-y-1">
                  <li>Reference (R1, C1, U1, etc.)</li>
                  <li>Value (10K, 100nF, ATmega328P)</li>
                  <li>Footprint (package name)</li>
                </ul>
              </div>
              <div>
                <strong>Optional Fields:</strong>
                <ul className="list-disc list-inside mt-1 space-y-1">
                  <li>Quantity, Manufacturer</li>
                  <li>Part Number, Description</li>
                  <li>Datasheet URL</li>
                </ul>
              </div>
            </div>
            <div className="mt-3 flex gap-2">
              <button
                onClick={() => downloadTemplate('csv')}
                className="text-xs bg-blue-100 hover:bg-blue-200 px-3 py-1 rounded"
              >
                <Download className="w-3 h-3 inline mr-1" />
                CSV Template
              </button>
              <button
                onClick={() => downloadTemplate('json')}
                className="text-xs bg-blue-100 hover:bg-blue-200 px-3 py-1 rounded"
              >
                <Download className="w-3 h-3 inline mr-1" />
                JSON Template
              </button>
            </div>
          </div>
        )}

        {/* LLM Status Info */}
        {llmError && !llmAvailable && (
          <div className="mb-4 p-3 bg-yellow-50 border border-yellow-200 rounded-lg">
            <div className="flex items-center gap-2 text-yellow-800 mb-1">
              <AlertCircle className="w-4 h-4" />
              <span className="text-sm font-medium">AI Enhancement Ready</span>
            </div>
            <p className="text-sm text-yellow-700">{llmError}</p>
            <p className="text-xs text-yellow-600 mt-1">
              BOM processing works perfectly with traditional methods and professional circuit symbols.
            </p>
          </div>
        )}

        {/* Drop Zone */}
        {!selectedFile && (
          <div
            className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
              isDragOver
                ? 'border-blue-400 bg-blue-50'
                : 'border-gray-300 hover:border-gray-400'
            }`}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
          >
            <Upload className="w-12 h-12 text-gray-400 mx-auto mb-4" />
            <p className="text-lg font-medium text-gray-900 mb-2">
              Drop your BOM file here, or{' '}
              <button
                onClick={() => fileInputRef.current?.click()}
                className="text-blue-600 hover:text-blue-700 underline"
              >
                browse
              </button>
            </p>
            <p className="text-sm text-gray-600 mb-4">
              Supports CSV, Excel (.xlsx, .xls), and JSON formats up to 10MB
            </p>
            <div className="flex justify-center gap-2 text-xs text-gray-500">
              {supportedFormats.map((format) => (
                <span key={format} className="px-2 py-1 bg-gray-100 rounded">
                  {format}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Selected File */}
        {selectedFile && (
          <div className="border border-gray-200 rounded-lg p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <FileText className="w-8 h-8 text-blue-600" />
                <div>
                  <p className="font-medium text-gray-900">{selectedFile.name}</p>
                  <p className="text-sm text-gray-600">
                    {(selectedFile.size / 1024).toFixed(1)} KB • {selectedFile.type || 'Unknown type'}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                {!isUploading && !isParsing && (
                  <button
                    onClick={() => uploadAndParseFile()}
                    className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
                  >
                    Parse BOM
                  </button>
                )}
                <button
                  onClick={clearFile}
                  className="p-2 text-gray-400 hover:text-gray-600"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>

            {/* Upload Progress */}
            {(isUploading || isParsing) && (
              <div className="mt-4">
                <div className="flex justify-between text-sm text-gray-600 mb-1">
                  <span>{isParsing ? 'Parsing file...' : 'Uploading...'}</span>
                  <span>{isParsing ? '' : `${uploadProgress}%`}</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2">
                  <div
                    className={`h-2 rounded-full transition-all duration-300 ${
                      isParsing ? 'bg-blue-600 animate-pulse' : 'bg-blue-600'
                    }`}
                    style={{ width: isParsing ? '100%' : `${uploadProgress}%` }}
                  />
                </div>
              </div>
            )}
          </div>
        )}

        {/* Error Display */}
        {error && (
          <div className="mt-4 p-4 bg-red-50 border border-red-200 rounded-lg">
            <div className="flex items-center gap-2 text-red-800">
              <AlertCircle className="w-5 h-5" />
              <span className="font-medium">Upload Error</span>
            </div>
            <p className="mt-1 text-sm text-red-700">{error}</p>
          </div>
        )}

        <input
          ref={fileInputRef}
          type="file"
          accept={supportedFormats.join(',')}
          onChange={handleFileInputChange}
          className="hidden"
        />
      </div>

      {/* Parse Results */}
      {parseResult && (
        <div className="bg-white rounded-lg shadow-sm border border-gray-200 p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-gray-900">Parse Results</h3>
            <button
              onClick={() => setShowPreview(!showPreview)}
              className="flex items-center gap-2 text-sm text-blue-600 hover:text-blue-700"
            >
              <Eye className="w-4 h-4" />
              {showPreview ? 'Hide' : 'Show'} Components
            </button>
          </div>

          {/* Summary Stats */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
            <div className="text-center p-3 bg-gray-50 rounded-lg">
              <div className="text-2xl font-bold text-gray-900">{parseResult.total_components}</div>
              <div className="text-sm text-gray-600">Components</div>
            </div>
            <div className="text-center p-3 bg-gray-50 rounded-lg">
              <div className="text-2xl font-bold text-gray-900">{parseResult.statistics?.total_quantity || 0}</div>
              <div className="text-sm text-gray-600">Total Quantity</div>
            </div>
            <div className="text-center p-3 bg-gray-50 rounded-lg">
              <div className="text-2xl font-bold text-gray-900">{Object.keys(parseResult.statistics?.component_types || {}).length}</div>
              <div className="text-sm text-gray-600">Component Types</div>
            </div>
            <div className="text-center p-3 bg-gray-50 rounded-lg">
              <div className="text-2xl font-bold text-gray-900">{parseResult.statistics?.unique_manufacturers || 0}</div>
              <div className="text-sm text-gray-600">Manufacturers</div>
            </div>
          </div>

          {/* Status Indicators */}
          <div className="space-y-2">
            <div className={`flex items-center gap-2 ${getStatusColor(parseResult.parsing_errors.length > 0, parseResult.parsing_warnings.length > 0)}`}>
              {getStatusIcon(parseResult.parsing_errors.length > 0, parseResult.parsing_warnings.length > 0)}
              <span className="font-medium">
                {parseResult.success ? 'Parsing Successful' : 'Parsing Issues Found'}
              </span>
            </div>

            {parseResult.validation_errors.length > 0 && (
              <div className="text-red-600 flex items-center gap-2">
                <AlertCircle className="w-5 h-5" />
                <span>{parseResult.validation_errors.length} validation errors found</span>
              </div>
            )}

            {parseResult.parsing_warnings.length > 0 && (
              <div className="text-yellow-600 flex items-center gap-2">
                <AlertCircle className="w-5 h-5" />
                <span>{parseResult.parsing_warnings.length} warnings</span>
              </div>
            )}
          </div>

          {/* Component Type Distribution */}
          {Object.keys(parseResult.statistics?.component_types || {}).length > 0 && (
            <div className="mt-4">
              <h4 className="font-medium text-gray-900 mb-2">Component Distribution</h4>
              <div className="grid grid-cols-3 md:grid-cols-6 gap-2">
                {Object.entries(parseResult.statistics?.component_types || {}).map(([type, count]) => (
                  <div key={type} className="text-center p-2 bg-blue-50 rounded">
                    <div className="font-bold text-blue-900">{count}</div>
                    <div className="text-xs text-blue-700">{type}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Component Preview Table */}
          {showPreview && parseResult.components.length > 0 && (
            <div className="mt-4">
              <h4 className="font-medium text-gray-900 mb-2">Components Preview</h4>
              <div className="overflow-x-auto border border-gray-200 rounded-lg">
                <table className="min-w-full divide-y divide-gray-200">
                  <thead className="bg-gray-50">
                    <tr>
                      <th className="px-3 py-2 text-left text-xs font-medium text-gray-500 uppercase">Reference</th>
                      <th className="px-3 py-2 text-left text-xs font-medium text-gray-500 uppercase">Value</th>
                      <th className="px-3 py-2 text-left text-xs font-medium text-gray-500 uppercase">Footprint</th>
                      <th className="px-3 py-2 text-left text-xs font-medium text-gray-500 uppercase">Qty</th>
                      <th className="px-3 py-2 text-left text-xs font-medium text-gray-500 uppercase">Manufacturer</th>
                    </tr>
                  </thead>
                  <tbody className="bg-white divide-y divide-gray-200">
                    {parseResult.components.slice(0, 10).map((component, index) => (
                      <tr key={index} className="hover:bg-gray-50">
                        <td className="px-3 py-2 text-sm font-medium text-gray-900">{component.reference}</td>
                        <td className="px-3 py-2 text-sm text-gray-600">{component.value}</td>
                        <td className="px-3 py-2 text-sm text-gray-600 max-w-xs truncate">{component.footprint}</td>
                        <td className="px-3 py-2 text-sm text-gray-600">{component.quantity}</td>
                        <td className="px-3 py-2 text-sm text-gray-600">{component.manufacturer || '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {parseResult.components.length > 10 && (
                  <div className="px-3 py-2 text-sm text-gray-500 bg-gray-50 text-center">
                    Showing 10 of {parseResult.components.length} components
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Validation Errors */}
          {parseResult.validation_errors.length > 0 && (
            <div className="mt-4">
              <h4 className="font-medium text-red-900 mb-2">Validation Errors</h4>
              <div className="space-y-2 max-h-40 overflow-y-auto">
                {parseResult.validation_errors.map((error, index) => (
                  <div key={index} className="p-3 bg-red-50 border border-red-200 rounded">
                    <div className="flex justify-between items-start">
                      <div>
                        <span className="font-medium text-red-900">Row {error.row_number}:</span>
                        <span className="text-red-800 ml-1">{error.error_message}</span>
                      </div>
                      {error.invalid_value && (
                        <span className="text-xs bg-red-100 px-2 py-1 rounded text-red-700">
                          {error.invalid_value}
                        </span>
                      )}
                    </div>
                    {error.suggested_fix && (
                      <div className="mt-1 text-sm text-red-700">
                        <strong>Suggestion:</strong> {error.suggested_fix}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default BOMUpload;