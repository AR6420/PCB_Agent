/**
 * BOM (Bill of Materials) TypeScript Type Definitions
 * 
 * Comprehensive interfaces for BOM processing, upload, and S-expression generation
 */

// Core BOM Component Interface
export interface BOMComponent {
  reference: string;
  value: string;
  footprint: string;
  quantity: number;
  manufacturer?: string;
  part_number?: string;
  description?: string;
  datasheet?: string;
  type?: string;
  package?: string;
  tolerance?: string;
  power_rating?: string;
  voltage_rating?: string;
  temperature_rating?: string;
  // Additional properties for component library matching
  kicad_symbol?: string;
  kicad_footprint?: string;
  supplier?: string;
  supplier_part_number?: string;
  cost?: number;
  stock?: number;
  minimum_order_quantity?: number;
}

// Validation and Error Interfaces
export interface ValidationError {
  row_number: number;
  field_name: string;
  error_message: string;
  invalid_value?: string;
  suggested_fix?: string;
  severity: 'error' | 'warning' | 'info';
}

export interface ParseResult {
  success: boolean;
  components: BOMComponent[];
  total_components: number;
  validation_errors: ValidationError[];
  parsing_errors: string[];
  parsing_warnings: string[];
  statistics: BOMStatistics;
  parse_time: number;
  format_detected: string;
  warnings: string[];
  errors: string[];
  file_id?: string;
  metadata?: {
    component_types: number;
    avg_confidence: number;
    use_llm?: boolean;
  };
}

export interface BOMStatistics {
  component_types: Record<string, number>;
  total_quantity: number;
  unique_manufacturers: number;
  manufacturers: string[];
  components_with_datasheet: number;
  components_with_part_number: number;
  unique_footprints: number;
  unique_values: number;
  average_cost?: number;
  total_cost?: number;
}

// BOM Upload Component Props
export interface BOMUploadProps {
  onFileSelect?: (file: File) => void;
  onFileProcessed: (result: ParseResult) => void;
  onUploadComplete: (fileId: string, filename: string) => void;
  onProcessingComplete?: (components: BOMComponent[], sExpression: string, metadata?: any) => void;
  currentFile?: File | null;
  maxFileSize?: number;
  supportedFormats?: readonly SupportedFileFormat[];
  enableValidation?: boolean;
  enablePreview?: boolean;
}

// BOM Processor Component Props
export interface BOMProcessorProps {
  file: File | null;
  onJobComplete: (jobId: string, result: ConversionResult) => void;
  onShowPreview: (content: string) => void;
  onProcessingComplete?: (components: BOMComponent[], sExpression: string, metadata?: any) => void;
  components?: BOMComponent[];
  sExpressionResult?: string;
  config?: ConversionConfig;
  enableRealTimeUpdates?: boolean;
}

// S-Expression Preview Component Props
export interface SExpressionPreviewProps {
  content: string;
  filename?: string;
  onDownload?: () => void;
  isVisible?: boolean;
  onClose?: () => void;
  enableSyntaxHighlighting?: boolean;
  enableSearch?: boolean;
  readOnly?: boolean;
  showLineNumbers?: boolean;
}

// Conversion Job and Results
export interface ConversionJob {
  job_id: string;
  filename: string;
  file_format: string;
  status: 'pending' | 'processing' | 'completed' | 'failed' | 'cancelled';
  progress: number;
  created_at: string;
  completed_at?: string;
  started_at?: string;
  components_count: number;
  output_filename: string;
  errors: string[];
  warnings: string[];
  configuration?: ConversionConfig;
}

export interface ConversionResult {
  job_id: string;
  success: boolean;
  components: BOMComponent[];
  sExpression?: string;
  schematic_content?: string;
  library_table?: string;
  metadata: {
    total_components: number;
    unique_components: number;
    generation_time: number;
    kicad_version: string;
    generator: string;
  };
  files_generated: {
    schematic?: string;
    symbol_library?: string;
    footprint_library?: string;
    library_table?: string;
  };
  statistics: BOMStatistics;
  validation_report?: ValidationReport;
}

export interface ValidationReport {
  total_issues: number;
  errors: ValidationError[];
  warnings: ValidationError[];
  suggestions: ValidationError[];
  components_validated: number;
  validation_time: number;
}

// Configuration Interfaces
export interface ConversionConfig {
  schematic_settings: {
    paper_size: 'A4' | 'A3' | 'A2' | 'A1' | 'Letter' | 'Legal';
    grid_spacing: number;
    component_spacing: number;
    components_per_row: number;
    title: string;
    company: string;
    revision?: string;
    date?: string;
    include_datasheet: boolean;
    include_manufacturer: boolean;
    include_part_number: boolean;
    include_description: boolean;
    include_cost: boolean;
    component_arrangement: 'grid' | 'linear' | 'functional';
    auto_wire_power: boolean;
    generate_power_symbols: boolean;
  };
  symbol_library: {
    library_name: string;
    library_path: string;
    auto_generate_symbols: boolean;
    symbol_style: 'rectangular' | 'rounded' | 'custom';
    pin_spacing: number;
    text_size: number;
  };
  export_options: {
    formats: ('kicad_sch' | 'kicad_sym' | 'lib_table' | 'pdf' | 'svg')[];
    include_3d_models: boolean;
    include_simulation_models: boolean;
    generate_bom_table: boolean;
  };
}

// File Format Support
export interface FileFormatInfo {
  extension: string;
  mime_type: string;
  description: string;
  supports_validation: boolean;
  supports_preview: boolean;
  max_file_size: number;
  example_headers?: string[];
}

// Supported file format literal types
export type SupportedFileFormat = '.csv' | '.xlsx' | '.xls' | '.json';

// File validation result interface
export interface FileValidationResult {
  isValid: boolean;
  error?: string;
  fileInfo?: {
    name: string;
    size: number;
    type: string;
    extension: SupportedFileFormat;
  };
}

// File validation options
export interface FileValidationOptions {
  maxFileSize: number;
  supportedFormats: readonly SupportedFileFormat[];
  enableSizeCheck: boolean;
  enableFormatCheck: boolean;
}

export interface SupportedFormats {
  csv: FileFormatInfo;
  xlsx: FileFormatInfo;
  xls: FileFormatInfo;
  json: FileFormatInfo;
  xml?: FileFormatInfo;
  tsv?: FileFormatInfo;
}

// Component Mapping and Library
export interface ComponentMapping {
  bom_reference: string;
  kicad_symbol: string;
  kicad_footprint: string;
  symbol_library: string;
  footprint_library: string;
  confidence_score: number;
  mapping_source: 'automatic' | 'manual' | 'library' | 'ai_suggested';
  alternatives?: ComponentMapping[];
}

export interface ComponentLibraryEntry {
  id: string;
  name: string;
  category: string;
  subcategory?: string;
  symbol_reference: string;
  footprint_reference: string;
  description: string;
  manufacturer?: string;
  part_number?: string;
  datasheet_url?: string;
  keywords: string[];
  parameters: Record<string, string | number>;
  aliases: string[];
}

// All interfaces are already exported above with 'export interface'
// No need for duplicate type exports

// Default configurations
export const DEFAULT_CONVERSION_CONFIG: ConversionConfig = {
  schematic_settings: {
    paper_size: 'A4',
    grid_spacing: 2.54,
    component_spacing: 12.7,
    components_per_row: 8,
    title: 'Generated Schematic',
    company: '',
    include_datasheet: true,
    include_manufacturer: true,
    include_part_number: true,
    include_description: true,
    include_cost: false,
    component_arrangement: 'grid',
    auto_wire_power: true,
    generate_power_symbols: true,
  },
  symbol_library: {
    library_name: 'generated_symbols',
    library_path: './symbols/',
    auto_generate_symbols: true,
    symbol_style: 'rectangular',
    pin_spacing: 2.54,
    text_size: 1.27,
  },
  export_options: {
    formats: ['kicad_sch', 'lib_table'],
    include_3d_models: false,
    include_simulation_models: false,
    generate_bom_table: true,
  }
};

export const DEFAULT_SUPPORTED_FORMATS: SupportedFormats = {
  csv: {
    extension: '.csv',
    mime_type: 'text/csv',
    description: 'Comma Separated Values',
    supports_validation: true,
    supports_preview: true,
    max_file_size: 10 * 1024 * 1024, // 10MB
    example_headers: ['Reference', 'Value', 'Footprint', 'Quantity', 'Manufacturer', 'Part Number']
  },
  xlsx: {
    extension: '.xlsx',
    mime_type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    description: 'Excel Workbook (XLSX)',
    supports_validation: true,
    supports_preview: true,
    max_file_size: 25 * 1024 * 1024, // 25MB
  },
  xls: {
    extension: '.xls',
    mime_type: 'application/vnd.ms-excel',
    description: 'Excel Workbook (XLS)',
    supports_validation: true,
    supports_preview: true,
    max_file_size: 25 * 1024 * 1024, // 25MB
  },
  json: {
    extension: '.json',
    mime_type: 'application/json',
    description: 'JavaScript Object Notation',
    supports_validation: true,
    supports_preview: true,
    max_file_size: 10 * 1024 * 1024, // 10MB
  }
};

// Utility type guards
export const isBOMComponent = (obj: any): obj is BOMComponent => {
  return obj && typeof obj === 'object' && 
         typeof obj.reference === 'string' &&
         typeof obj.value === 'string' &&
         typeof obj.footprint === 'string';
};

export const isValidationError = (obj: any): obj is ValidationError => {
  return obj && typeof obj === 'object' &&
         typeof obj.row_number === 'number' &&
         typeof obj.field_name === 'string' &&
         typeof obj.error_message === 'string';
};

export const isParseResult = (obj: any): obj is ParseResult => {
  return obj && typeof obj === 'object' &&
         typeof obj.success === 'boolean' &&
         Array.isArray(obj.components) &&
         Array.isArray(obj.validation_errors);
};

// File validation utility functions
export const isSupportedFileFormat = (extension: string): extension is SupportedFileFormat => {
  return ['.csv', '.xlsx', '.xls', '.json'].includes(extension as SupportedFileFormat);
};

export const validateFile = (file: File, options: FileValidationOptions): FileValidationResult => {
  const fileExtension = file.name.split('.').pop()?.toLowerCase();
  const extension = fileExtension ? '.' + fileExtension : '';
  
  // Check if extension exists
  if (!extension || !fileExtension) {
    return {
      isValid: false,
      error: 'File must have a valid extension'
    };
  }

  // Check format if enabled
  if (options.enableFormatCheck && !isSupportedFileFormat(extension)) {
    return {
      isValid: false,
      error: `Unsupported file format. Supported formats: ${options.supportedFormats.join(', ')}`
    };
  }

  // Check size if enabled
  if (options.enableSizeCheck && file.size > options.maxFileSize) {
    return {
      isValid: false,
      error: `File size exceeds ${(options.maxFileSize / 1024 / 1024).toFixed(1)}MB limit. Current size: ${(file.size / 1024 / 1024).toFixed(1)}MB`
    };
  }

  return {
    isValid: true,
    fileInfo: {
      name: file.name,
      size: file.size,
      type: file.type,
      extension: extension as SupportedFileFormat
    }
  };
};