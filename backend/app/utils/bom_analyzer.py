"""
BOM file analyzer for debugging Excel structure and content.
Provides detailed analysis of BOM files to help understand their structure.
"""

import pandas as pd
from typing import Dict, List, Any, Optional
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

class BOMAnalyzer:
    """
    Analyzer for BOM files to help debug and understand their structure.
    """
    
    def __init__(self):
        self.analysis_results = {}
    
    def analyze_excel_file(self, file_path: str) -> Dict[str, Any]:
        """
        Analyze Excel BOM file structure and content.
        
        Args:
            file_path: Path to the Excel file
            
        Returns:
            Dictionary with detailed analysis results
        """
        try:
            analysis = {
                'file_path': file_path,
                'file_size': Path(file_path).stat().st_size,
                'analysis_status': 'success',
                'errors': [],
                'warnings': []
            }
            
            # Read Excel file metadata
            excel_file = pd.ExcelFile(file_path)
            analysis['sheet_count'] = len(excel_file.sheet_names)
            analysis['sheet_names'] = excel_file.sheet_names
            
            # Analyze each sheet
            analysis['sheets'] = {}
            for sheet_name in excel_file.sheet_names:
                sheet_analysis = self._analyze_sheet(excel_file, sheet_name)
                analysis['sheets'][sheet_name] = sheet_analysis
            
            # Identify the most likely BOM sheet
            bom_sheet = self._identify_bom_sheet(analysis['sheets'])
            analysis['recommended_bom_sheet'] = bom_sheet
            
            # Detailed analysis of the BOM sheet
            if bom_sheet:
                analysis['bom_sheet_analysis'] = self._analyze_bom_sheet_detailed(
                    excel_file, bom_sheet
                )
            
            logger.info(f"Successfully analyzed Excel file: {file_path}")
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing Excel file {file_path}: {str(e)}")
            return {
                'file_path': file_path,
                'analysis_status': 'failed',
                'error': str(e),
                'errors': [str(e)],
                'warnings': []
            }
    
    def _analyze_sheet(self, excel_file: pd.ExcelFile, sheet_name: str) -> Dict[str, Any]:
        """Analyze a single sheet in the Excel file."""
        try:
            # Read the sheet
            df = pd.read_excel(excel_file, sheet_name=sheet_name, header=None)
            
            sheet_info = {
                'name': sheet_name,
                'total_rows': len(df),
                'total_columns': len(df.columns),
                'empty_rows': df.isna().all(axis=1).sum(),
                'empty_columns': df.isna().all(axis=0).sum(),
                'data_rows': len(df) - df.isna().all(axis=1).sum(),
                'data_columns': len(df.columns) - df.isna().all(axis=0).sum()
            }
            
            # Analyze first few rows for headers
            header_candidates = []
            for i in range(min(10, len(df))):
                row_values = df.iloc[i].astype(str).str.lower()
                # Count potential header keywords
                header_keywords = ['reference', 'value', 'footprint', 'designator', 'component']
                matches = sum(1 for keyword in header_keywords if any(keyword in val for val in row_values))
                if matches >= 2:
                    header_candidates.append({
                        'row': i,
                        'matches': matches,
                        'values': row_values.tolist()
                    })
            
            sheet_info['header_candidates'] = header_candidates
            
            # Sample data from the sheet
            if not df.empty:
                # Get first 5 rows as sample
                sample_data = []
                for i in range(min(5, len(df))):
                    row_data = df.iloc[i].astype(str).tolist()
                    sample_data.append(row_data)
                sheet_info['sample_data'] = sample_data
            
            return sheet_info
            
        except Exception as e:
            return {
                'name': sheet_name,
                'error': str(e),
                'analysis_failed': True
            }
    
    def _identify_bom_sheet(self, sheets_analysis: Dict[str, Any]) -> Optional[str]:
        """Identify the most likely BOM sheet."""
        best_sheet = None
        best_score = 0
        
        for sheet_name, sheet_info in sheets_analysis.items():
            if sheet_info.get('analysis_failed'):
                continue
                
            score = 0
            
            # Check sheet name for BOM keywords
            name_lower = sheet_name.lower()
            bom_keywords = ['bom', 'bill of materials', 'parts', 'components', 'parts list']
            for keyword in bom_keywords:
                if keyword in name_lower:
                    score += 10
            
            # Check for header candidates
            header_candidates = sheet_info.get('header_candidates', [])
            if header_candidates:
                score += len(header_candidates) * 5
                # Bonus for good header matches
                max_matches = max(candidate['matches'] for candidate in header_candidates)
                score += max_matches * 3
            
            # Check data density
            data_rows = sheet_info.get('data_rows', 0)
            data_columns = sheet_info.get('data_columns', 0)
            if data_rows > 5 and data_columns > 3:
                score += 5
            
            if score > best_score:
                best_score = score
                best_sheet = sheet_name
        
        return best_sheet
    
    def _analyze_bom_sheet_detailed(self, excel_file: pd.ExcelFile, sheet_name: str) -> Dict[str, Any]:
        """Perform detailed analysis of the BOM sheet."""
        try:
            # Read the sheet
            df = pd.read_excel(excel_file, sheet_name=sheet_name, header=None)
            
            analysis = {
                'sheet_name': sheet_name,
                'total_rows': len(df),
                'total_columns': len(df.columns)
            }
            
            # Find the best header row
            best_header_row = 0
            best_header_score = 0
            
            for i in range(min(10, len(df))):
                row_values = df.iloc[i].astype(str).str.lower()
                header_keywords = ['reference', 'value', 'footprint', 'designator', 'component', 'part']
                matches = sum(1 for keyword in header_keywords if any(keyword in val for val in row_values))
                if matches > best_header_score:
                    best_header_score = matches
                    best_header_row = i
            
            analysis['detected_header_row'] = best_header_row
            analysis['header_score'] = best_header_score
            
            # Re-read with proper header
            df_with_header = pd.read_excel(excel_file, sheet_name=sheet_name, header=best_header_row)
            
            # Analyze columns
            columns_analysis = {}
            for col in df_with_header.columns:
                col_str = str(col).strip()
                col_data = df_with_header[col].dropna()
                
                columns_analysis[col_str] = {
                    'name': col_str,
                    'non_empty_count': len(col_data),
                    'sample_values': col_data.head(5).astype(str).tolist(),
                    'likely_type': self._guess_column_type(col_str, col_data)
                }
            
            analysis['columns'] = columns_analysis
            
            # Detect column mappings
            column_mapping = self._detect_column_mapping(df_with_header.columns.tolist())
            analysis['column_mapping'] = column_mapping
            
            # Count potential components
            if 'reference' in column_mapping:
                ref_col = column_mapping['reference']
                if ref_col in df_with_header.columns:
                    ref_data = df_with_header[ref_col].dropna()
                    # Count rows that look like component references
                    component_pattern = r'^[A-Za-z]+\d+'
                    import re
                    component_count = sum(1 for val in ref_data if re.match(component_pattern, str(val)))
                    analysis['estimated_component_count'] = component_count
            
            # Sample component data
            if len(df_with_header) > 0:
                sample_components = []
                for i in range(min(5, len(df_with_header))):
                    row_data = {}
                    for col in df_with_header.columns:
                        row_data[str(col)] = str(df_with_header.iloc[i][col])
                    sample_components.append(row_data)
                analysis['sample_components'] = sample_components
            
            return analysis
            
        except Exception as e:
            return {
                'sheet_name': sheet_name,
                'error': str(e),
                'analysis_failed': True
            }
    
    def _guess_column_type(self, column_name: str, column_data: pd.Series) -> str:
        """Guess the type of data in a column."""
        name_lower = column_name.lower()
        
        # Check for common BOM column types
        if any(keyword in name_lower for keyword in ['reference', 'ref', 'designator']):
            return 'reference'
        elif any(keyword in name_lower for keyword in ['value', 'val']):
            return 'value'
        elif any(keyword in name_lower for keyword in ['footprint', 'package', 'pkg']):
            return 'footprint'
        elif any(keyword in name_lower for keyword in ['description', 'desc']):
            return 'description'
        elif any(keyword in name_lower for keyword in ['part', 'mpn', 'manufacturer']):
            return 'part_number'
        elif any(keyword in name_lower for keyword in ['qty', 'quantity', 'count']):
            return 'quantity'
        else:
            return 'unknown'
    
    def _detect_column_mapping(self, columns: List[str]) -> Dict[str, str]:
        """Detect column mappings for BOM fields."""
        mapping = {}
        
        common_mappings = {
            'reference': ['reference', 'ref', 'refdes', 'designator', 'component'],
            'value': ['value', 'val', 'component value', 'part value'],
            'footprint': ['footprint', 'package', 'pkg', 'footprint/package'],
            'description': ['description', 'desc', 'component description'],
            'part_number': ['part number', 'mpn', 'manufacturer part number', 'part#'],
            'quantity': ['quantity', 'qty', 'count', 'amount']
        }
        
        for field, possible_names in common_mappings.items():
            for col in columns:
                col_lower = col.lower().strip()
                if col_lower in [name.lower() for name in possible_names]:
                    mapping[field] = col
                    break
        
        return mapping
    
    def print_analysis_report(self, analysis: Dict[str, Any]) -> str:
        """Generate a readable analysis report."""
        if analysis.get('analysis_status') == 'failed':
            return f"Analysis failed: {analysis.get('error', 'Unknown error')}"
        
        report = []
        report.append(f"BOM File Analysis Report")
        report.append(f"=" * 40)
        report.append(f"File: {analysis['file_path']}")
        report.append(f"Size: {analysis['file_size']} bytes")
        report.append(f"Sheets: {analysis['sheet_count']}")
        report.append(f"Sheet Names: {', '.join(analysis['sheet_names'])}")
        report.append(f"Recommended BOM Sheet: {analysis['recommended_bom_sheet']}")
        report.append("")
        
        if analysis.get('bom_sheet_analysis'):
            bom_analysis = analysis['bom_sheet_analysis']
            report.append(f"BOM Sheet Analysis:")
            report.append(f"- Header Row: {bom_analysis.get('detected_header_row', 'N/A')}")
            report.append(f"- Header Score: {bom_analysis.get('header_score', 'N/A')}")
            report.append(f"- Estimated Components: {bom_analysis.get('estimated_component_count', 'N/A')}")
            report.append(f"- Column Mapping: {bom_analysis.get('column_mapping', {})}")
            report.append("")
            
            if bom_analysis.get('sample_components'):
                report.append("Sample Components:")
                for i, comp in enumerate(bom_analysis['sample_components'][:3]):
                    report.append(f"  Component {i+1}: {comp}")
                report.append("")
        
        return "\n".join(report)


def analyze_bom_file(file_path: str) -> Dict[str, Any]:
    """
    Convenience function to analyze a BOM file.
    
    Args:
        file_path: Path to the BOM file
        
    Returns:
        Analysis results dictionary
    """
    analyzer = BOMAnalyzer()
    return analyzer.analyze_excel_file(file_path)


def print_bom_analysis(file_path: str) -> None:
    """
    Analyze and print a BOM file analysis report.
    
    Args:
        file_path: Path to the BOM file
    """
    analyzer = BOMAnalyzer()
    analysis = analyzer.analyze_excel_file(file_path)
    report = analyzer.print_analysis_report(analysis)
    print(report)


if __name__ == "__main__":
    # Example usage
    import sys
    if len(sys.argv) > 1:
        file_path = sys.argv[1]
        print_bom_analysis(file_path)
    else:
        print("Usage: python bom_analyzer.py <path_to_bom_file.xlsx>")