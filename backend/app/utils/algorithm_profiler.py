"""
Algorithm Performance Profiler

This module provides comprehensive profiling tools for routing algorithms:
- Performance measurement and bottleneck identification
- Memory usage tracking and leak detection
- Algorithm comparison and benchmarking
- Real-time monitoring and alerting
- Detailed execution tracing and visualization
- Optimization recommendations and tuning
"""

import time
import psutil
import threading
import functools
import inspect
import sys
import gc
import tracemalloc
import cProfile
import pstats
import io
from typing import Dict, List, Optional, Any, Callable, Tuple, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from contextlib import contextmanager
from collections import defaultdict, deque
import json
import pickle
import sqlite3
import logging
import asyncio
from concurrent.futures import ThreadPoolExecutor
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
import uuid

logger = logging.getLogger(__name__)


@dataclass
class ProfileMetrics:
    """Performance metrics for algorithm execution."""
    execution_time: float = 0.0
    cpu_usage: float = 0.0
    memory_usage: float = 0.0  # MB
    peak_memory: float = 0.0  # MB
    memory_growth: float = 0.0  # MB
    function_calls: int = 0
    cache_hits: int = 0
    cache_misses: int = 0
    io_operations: int = 0
    algorithm_iterations: int = 0
    convergence_achieved: bool = False
    error_count: int = 0
    warning_count: int = 0


@dataclass
class FunctionProfile:
    """Profile data for a specific function."""
    name: str
    module: str
    total_time: float = 0.0
    cumulative_time: float = 0.0
    call_count: int = 0
    avg_time: float = 0.0
    max_time: float = 0.0
    min_time: float = float('inf')
    memory_delta: float = 0.0
    cpu_intensive: bool = False
    bottleneck_score: float = 0.0


@dataclass
class AlgorithmProfile:
    """Complete algorithm performance profile."""
    algorithm_id: str
    algorithm_name: str
    start_time: str
    end_time: str
    input_size: Dict[str, int]
    metrics: ProfileMetrics
    function_profiles: List[FunctionProfile] = field(default_factory=list)
    execution_trace: List[Dict[str, Any]] = field(default_factory=list)
    bottlenecks: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ComparisonResult:
    """Result of algorithm comparison."""
    faster_algorithm: str
    performance_difference: float  # percentage
    memory_difference: float  # MB
    scalability_analysis: Dict[str, Any]
    recommendation: str


class MemoryTracker:
    """Track memory usage patterns."""
    
    def __init__(self):
        self.snapshots = deque(maxlen=1000)
        self.peak_usage = 0.0
        self.baseline = 0.0
        self.leaks_detected = []
        
    def start_tracking(self):
        """Start memory tracking."""
        if not tracemalloc.is_tracing():
            tracemalloc.start()
        self.baseline = self.get_current_usage()
        
    def stop_tracking(self):
        """Stop memory tracking."""
        if tracemalloc.is_tracing():
            tracemalloc.stop()
            
    def take_snapshot(self, label: str = ""):
        """Take a memory snapshot."""
        if tracemalloc.is_tracing():
            snapshot = tracemalloc.take_snapshot()
            current_usage = self.get_current_usage()
            
            self.snapshots.append({
                'timestamp': time.time(),
                'label': label,
                'usage': current_usage,
                'snapshot': snapshot
            })
            
            self.peak_usage = max(self.peak_usage, current_usage)
            
    def get_current_usage(self) -> float:
        """Get current memory usage in MB."""
        process = psutil.Process()
        return process.memory_info().rss / 1024 / 1024
        
    def detect_leaks(self) -> List[Dict[str, Any]]:
        """Detect potential memory leaks."""
        if len(self.snapshots) < 2:
            return []
            
        leaks = []
        recent_snapshots = list(self.snapshots)[-10:]  # Last 10 snapshots
        
        for i in range(1, len(recent_snapshots)):
            current = recent_snapshots[i]['snapshot']
            previous = recent_snapshots[i-1]['snapshot']
            
            top_stats = current.compare_to(previous, 'traceback')
            
            for stat in top_stats[:5]:  # Top 5 differences
                if stat.size_diff > 1024 * 1024:  # > 1MB difference
                    leaks.append({
                        'size_diff': stat.size_diff,
                        'count_diff': stat.count_diff,
                        'traceback': stat.traceback.format()
                    })
                    
        return leaks
        
    def get_growth_rate(self) -> float:
        """Calculate memory growth rate MB/second."""
        if len(self.snapshots) < 2:
            return 0.0
            
        recent = list(self.snapshots)[-10:]
        if len(recent) < 2:
            return 0.0
            
        time_diff = recent[-1]['timestamp'] - recent[0]['timestamp']
        memory_diff = recent[-1]['usage'] - recent[0]['usage']
        
        return memory_diff / time_diff if time_diff > 0 else 0.0


class CPUProfiler:
    """CPU profiling and analysis."""
    
    def __init__(self):
        self.profiler = None
        self.profile_data = None
        
    def start_profiling(self):
        """Start CPU profiling."""
        self.profiler = cProfile.Profile()
        self.profiler.enable()
        
    def stop_profiling(self):
        """Stop CPU profiling and return results."""
        if self.profiler:
            self.profiler.disable()
            
            # Capture profile data
            string_io = io.StringIO()
            stats = pstats.Stats(self.profiler, stream=string_io)
            stats.sort_stats('cumulative')
            stats.print_stats()
            
            self.profile_data = string_io.getvalue()
            return self.profile_data
            
    def get_function_stats(self) -> List[FunctionProfile]:
        """Extract function statistics from profile."""
        if not self.profiler:
            return []
            
        stats = pstats.Stats(self.profiler)
        function_profiles = []
        
        for func_info, (call_count, _, total_time, cumulative_time, callers) in stats.stats.items():
            filename, line_num, func_name = func_info
            
            # Skip built-in functions and library code
            if '<built-in>' in filename or 'site-packages' in filename:
                continue
                
            profile = FunctionProfile(
                name=func_name,
                module=filename,
                total_time=total_time,
                cumulative_time=cumulative_time,
                call_count=call_count,
                avg_time=total_time / call_count if call_count > 0 else 0,
                max_time=0,  # Not available in cProfile
                min_time=0,  # Not available in cProfile
                cpu_intensive=total_time > 0.1,  # Mark functions taking >100ms as CPU intensive
                bottleneck_score=cumulative_time  # Use cumulative time as bottleneck score
            )
            
            function_profiles.append(profile)
            
        # Sort by bottleneck score
        function_profiles.sort(key=lambda x: x.bottleneck_score, reverse=True)
        return function_profiles


class AlgorithmProfiler:
    """Main algorithm profiler."""
    
    def __init__(self, output_dir: str = "profiling_results"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.profiles = {}
        self.memory_tracker = MemoryTracker()
        self.cpu_profiler = CPUProfiler()
        self.active_profiles = {}
        
        # Database for storing profiles
        self.db_path = self.output_dir / "profiles.db"
        self._init_database()
        
    def _init_database(self):
        """Initialize database for storing profiles."""
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS algorithm_profiles (
                    profile_id TEXT PRIMARY KEY,
                    algorithm_name TEXT NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT,
                    execution_time REAL,
                    memory_usage REAL,
                    peak_memory REAL,
                    input_size TEXT,  -- JSON
                    metrics TEXT,     -- JSON
                    bottlenecks TEXT, -- JSON
                    recommendations TEXT  -- JSON
                );
                
                CREATE TABLE IF NOT EXISTS function_profiles (
                    profile_id TEXT NOT NULL,
                    function_name TEXT NOT NULL,
                    module TEXT NOT NULL,
                    total_time REAL,
                    call_count INTEGER,
                    avg_time REAL,
                    bottleneck_score REAL,
                    FOREIGN KEY (profile_id) REFERENCES algorithm_profiles (profile_id)
                );
                
                CREATE INDEX IF NOT EXISTS idx_algorithm_name ON algorithm_profiles (algorithm_name);
                CREATE INDEX IF NOT EXISTS idx_execution_time ON algorithm_profiles (execution_time);
            """)
    
    @contextmanager
    def profile_algorithm(self, 
                         algorithm_name: str,
                         input_size: Optional[Dict[str, int]] = None,
                         metadata: Optional[Dict[str, Any]] = None):
        """Context manager for profiling an algorithm."""
        profile_id = str(uuid.uuid4())
        input_size = input_size or {}
        metadata = metadata or {}
        
        profile = AlgorithmProfile(
            algorithm_id=profile_id,
            algorithm_name=algorithm_name,
            start_time=datetime.now().isoformat(),
            end_time="",
            input_size=input_size,
            metrics=ProfileMetrics(),
            metadata=metadata
        )
        
        self.active_profiles[profile_id] = profile
        
        # Start monitoring
        start_time = time.time()
        start_memory = self.memory_tracker.get_current_usage()
        process = psutil.Process()
        start_cpu_time = process.cpu_times()
        
        self.memory_tracker.start_tracking()
        self.memory_tracker.take_snapshot("algorithm_start")
        self.cpu_profiler.start_profiling()
        
        try:
            yield profile
            
        finally:
            # Stop monitoring and collect metrics
            end_time = time.time()
            end_memory = self.memory_tracker.get_current_usage()
            end_cpu_time = process.cpu_times()
            
            self.cpu_profiler.stop_profiling()
            self.memory_tracker.take_snapshot("algorithm_end")
            self.memory_tracker.stop_tracking()
            
            # Calculate metrics
            profile.metrics.execution_time = end_time - start_time
            profile.metrics.memory_usage = end_memory
            profile.metrics.peak_memory = self.memory_tracker.peak_usage
            profile.metrics.memory_growth = end_memory - start_memory
            
            # CPU usage calculation
            cpu_time_used = (end_cpu_time.user + end_cpu_time.system) - (start_cpu_time.user + start_cpu_time.system)
            profile.metrics.cpu_usage = (cpu_time_used / profile.metrics.execution_time * 100) if profile.metrics.execution_time > 0 else 0
            
            # Get function profiles
            profile.function_profiles = self.cpu_profiler.get_function_stats()
            
            # Identify bottlenecks
            profile.bottlenecks = self._identify_bottlenecks(profile)
            
            # Generate recommendations
            profile.recommendations = self._generate_recommendations(profile)
            
            profile.end_time = datetime.now().isoformat()
            
            # Store profile
            self.profiles[profile_id] = profile
            self._save_profile_to_db(profile)
            
            del self.active_profiles[profile_id]
    
    def _identify_bottlenecks(self, profile: AlgorithmProfile) -> List[str]:
        """Identify performance bottlenecks."""
        bottlenecks = []
        
        # CPU bottlenecks
        if profile.metrics.cpu_usage > 80:
            bottlenecks.append("High CPU usage detected")
            
        # Memory bottlenecks
        if profile.metrics.memory_growth > 100:  # >100MB growth
            bottlenecks.append("Excessive memory growth")
            
        if profile.metrics.peak_memory > 1000:  # >1GB peak
            bottlenecks.append("High peak memory usage")
            
        # Function-level bottlenecks
        total_time = sum(fp.total_time for fp in profile.function_profiles)
        for func_profile in profile.function_profiles[:5]:  # Top 5 functions
            if func_profile.total_time > total_time * 0.2:  # >20% of total time
                bottlenecks.append(f"Function '{func_profile.name}' consumes {func_profile.total_time/total_time*100:.1f}% of execution time")
                
        # Execution time bottlenecks
        if profile.metrics.execution_time > 60:  # >1 minute
            bottlenecks.append("Long execution time")
            
        return bottlenecks
    
    def _generate_recommendations(self, profile: AlgorithmProfile) -> List[str]:
        """Generate optimization recommendations."""
        recommendations = []
        
        # Memory optimization recommendations
        if profile.metrics.memory_growth > 50:
            recommendations.append("Consider implementing object pooling to reduce memory allocations")
            recommendations.append("Review algorithm for memory leaks and unnecessary object retention")
            
        leaks = self.memory_tracker.detect_leaks()
        if leaks:
            recommendations.append(f"Memory leaks detected in {len(leaks)} locations - review object lifecycle management")
            
        # CPU optimization recommendations
        if profile.metrics.cpu_usage > 70:
            recommendations.append("Consider parallelizing CPU-intensive operations")
            recommendations.append("Profile individual functions for optimization opportunities")
            
        # Function-level recommendations
        cpu_intensive_functions = [fp for fp in profile.function_profiles if fp.cpu_intensive]
        if len(cpu_intensive_functions) > 3:
            recommendations.append("Multiple CPU-intensive functions detected - consider caching or memoization")
            
        # Algorithm-specific recommendations
        if profile.algorithm_name.lower() in ['genetic', 'evolutionary']:
            if profile.metrics.execution_time > 30:
                recommendations.append("Consider reducing population size or generation count for genetic algorithms")
                
        if profile.algorithm_name.lower() in ['astar', 'dijkstra']:
            if profile.metrics.memory_usage > 500:
                recommendations.append("Consider using bidirectional search or beam search to reduce memory usage")
                
        # Scalability recommendations
        component_count = profile.input_size.get('components', 0)
        if component_count > 1000 and profile.metrics.execution_time > component_count * 0.01:
            recommendations.append("Algorithm may not scale well - consider O(n log n) or O(n) alternatives")
            
        return recommendations
    
    def _save_profile_to_db(self, profile: AlgorithmProfile):
        """Save profile to database."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                # Save main profile
                conn.execute("""
                    INSERT INTO algorithm_profiles (
                        profile_id, algorithm_name, start_time, end_time, execution_time,
                        memory_usage, peak_memory, input_size, metrics, bottlenecks, recommendations
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    profile.algorithm_id,
                    profile.algorithm_name,
                    profile.start_time,
                    profile.end_time,
                    profile.metrics.execution_time,
                    profile.metrics.memory_usage,
                    profile.metrics.peak_memory,
                    json.dumps(profile.input_size),
                    json.dumps(profile.metrics.__dict__),
                    json.dumps(profile.bottlenecks),
                    json.dumps(profile.recommendations)
                ))
                
                # Save function profiles
                for func_profile in profile.function_profiles:
                    conn.execute("""
                        INSERT INTO function_profiles (
                            profile_id, function_name, module, total_time, call_count, avg_time, bottleneck_score
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (
                        profile.algorithm_id,
                        func_profile.name,
                        func_profile.module,
                        func_profile.total_time,
                        func_profile.call_count,
                        func_profile.avg_time,
                        func_profile.bottleneck_score
                    ))
                
                conn.commit()
                
        except Exception as e:
            logger.error(f"Failed to save profile to database: {e}")
    
    def compare_algorithms(self, algorithm_names: List[str], input_sizes: List[int]) -> Dict[str, Any]:
        """Compare multiple algorithms across different input sizes."""
        comparison_results = {}
        
        for size in input_sizes:
            size_results = {}
            
            for algo_name in algorithm_names:
                # Get recent profiles for this algorithm and size
                profiles = self.get_profiles_by_algorithm(algo_name)
                
                # Filter by similar input size (±10%)
                size_tolerance = size * 0.1
                matching_profiles = [
                    p for p in profiles 
                    if abs(p.input_size.get('components', 0) - size) <= size_tolerance
                ]
                
                if matching_profiles:
                    # Calculate average metrics
                    avg_time = sum(p.metrics.execution_time for p in matching_profiles) / len(matching_profiles)
                    avg_memory = sum(p.metrics.memory_usage for p in matching_profiles) / len(matching_profiles)
                    
                    size_results[algo_name] = {
                        'avg_execution_time': avg_time,
                        'avg_memory_usage': avg_memory,
                        'sample_count': len(matching_profiles)
                    }
            
            comparison_results[f'size_{size}'] = size_results
        
        # Generate overall comparison
        overall_comparison = self._analyze_comparison_results(comparison_results, algorithm_names)
        
        return {
            'detailed_results': comparison_results,
            'overall_analysis': overall_comparison,
            'generated_at': datetime.now().isoformat()
        }
    
    def _analyze_comparison_results(self, results: Dict[str, Any], algorithm_names: List[str]) -> Dict[str, Any]:
        """Analyze comparison results and provide insights."""
        analysis = {
            'fastest_algorithm': None,
            'most_memory_efficient': None,
            'best_scalability': None,
            'recommendations': []
        }
        
        # Find fastest algorithm on average
        algo_times = defaultdict(list)
        algo_memory = defaultdict(list)
        
        for size_key, size_results in results.items():
            for algo_name, metrics in size_results.items():
                algo_times[algo_name].append(metrics['avg_execution_time'])
                algo_memory[algo_name].append(metrics['avg_memory_usage'])
        
        # Calculate averages
        avg_times = {algo: sum(times)/len(times) for algo, times in algo_times.items() if times}
        avg_memory = {algo: sum(memory)/len(memory) for algo, memory in algo_memory.items() if memory}
        
        if avg_times:
            analysis['fastest_algorithm'] = min(avg_times.keys(), key=avg_times.get)
            
        if avg_memory:
            analysis['most_memory_efficient'] = min(avg_memory.keys(), key=avg_memory.get)
        
        # Analyze scalability (how performance changes with input size)
        scalability_scores = {}
        for algo_name in algorithm_names:
            times = algo_times.get(algo_name, [])
            if len(times) >= 2:
                # Simple scalability metric: ratio of last to first time
                scalability_scores[algo_name] = times[-1] / times[0] if times[0] > 0 else float('inf')
        
        if scalability_scores:
            analysis['best_scalability'] = min(scalability_scores.keys(), key=scalability_scores.get)
        
        # Generate recommendations
        if analysis['fastest_algorithm']:
            analysis['recommendations'].append(f"Use {analysis['fastest_algorithm']} for fastest execution")
            
        if analysis['most_memory_efficient']:
            analysis['recommendations'].append(f"Use {analysis['most_memory_efficient']} for memory-constrained environments")
            
        if analysis['best_scalability']:
            analysis['recommendations'].append(f"Use {analysis['best_scalability']} for large datasets")
        
        return analysis
    
    def get_profiles_by_algorithm(self, algorithm_name: str) -> List[AlgorithmProfile]:
        """Get all profiles for a specific algorithm."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("""
                    SELECT profile_id, algorithm_name, start_time, end_time, execution_time,
                           memory_usage, peak_memory, input_size, metrics, bottlenecks, recommendations
                    FROM algorithm_profiles 
                    WHERE algorithm_name = ?
                    ORDER BY start_time DESC
                """, (algorithm_name,))
                
                profiles = []
                for row in cursor.fetchall():
                    profile = AlgorithmProfile(
                        algorithm_id=row[0],
                        algorithm_name=row[1],
                        start_time=row[2],
                        end_time=row[3],
                        input_size=json.loads(row[7]) if row[7] else {},
                        metrics=ProfileMetrics(**json.loads(row[8]) if row[8] else {}),
                        bottlenecks=json.loads(row[9]) if row[9] else [],
                        recommendations=json.loads(row[10]) if row[10] else []
                    )
                    profiles.append(profile)
                
                return profiles
                
        except Exception as e:
            logger.error(f"Failed to get profiles: {e}")
            return []
    
    def generate_performance_report(self, algorithm_name: Optional[str] = None) -> str:
        """Generate a comprehensive performance report."""
        report_lines = []
        report_lines.append("Algorithm Performance Report")
        report_lines.append("=" * 50)
        report_lines.append(f"Generated: {datetime.now().isoformat()}")
        report_lines.append("")
        
        if algorithm_name:
            profiles = self.get_profiles_by_algorithm(algorithm_name)
            report_lines.append(f"Algorithm: {algorithm_name}")
            report_lines.append(f"Total Profiles: {len(profiles)}")
        else:
            profiles = list(self.profiles.values())
            report_lines.append("All Algorithms")
            report_lines.append(f"Total Profiles: {len(profiles)}")
        
        if not profiles:
            report_lines.append("No profiles found.")
            return "\n".join(report_lines)
        
        # Summary statistics
        execution_times = [p.metrics.execution_time for p in profiles]
        memory_usage = [p.metrics.memory_usage for p in profiles]
        
        report_lines.append("")
        report_lines.append("Summary Statistics:")
        report_lines.append(f"  Average Execution Time: {sum(execution_times)/len(execution_times):.3f}s")
        report_lines.append(f"  Min Execution Time: {min(execution_times):.3f}s")
        report_lines.append(f"  Max Execution Time: {max(execution_times):.3f}s")
        report_lines.append(f"  Average Memory Usage: {sum(memory_usage)/len(memory_usage):.2f}MB")
        report_lines.append(f"  Peak Memory Usage: {max(memory_usage):.2f}MB")
        
        # Common bottlenecks
        all_bottlenecks = []
        for profile in profiles:
            all_bottlenecks.extend(profile.bottlenecks)
        
        bottleneck_counts = defaultdict(int)
        for bottleneck in all_bottlenecks:
            bottleneck_counts[bottleneck] += 1
        
        report_lines.append("")
        report_lines.append("Common Bottlenecks:")
        for bottleneck, count in sorted(bottleneck_counts.items(), key=lambda x: x[1], reverse=True)[:5]:
            report_lines.append(f"  {bottleneck} ({count} occurrences)")
        
        # Common recommendations
        all_recommendations = []
        for profile in profiles:
            all_recommendations.extend(profile.recommendations)
        
        recommendation_counts = defaultdict(int)
        for rec in all_recommendations:
            recommendation_counts[rec] += 1
        
        report_lines.append("")
        report_lines.append("Top Recommendations:")
        for rec, count in sorted(recommendation_counts.items(), key=lambda x: x[1], reverse=True)[:5]:
            report_lines.append(f"  {rec} ({count} occurrences)")
        
        return "\n".join(report_lines)
    
    def generate_performance_charts(self, algorithm_name: str, output_path: Optional[str] = None):
        """Generate performance visualization charts."""
        profiles = self.get_profiles_by_algorithm(algorithm_name)
        
        if not profiles:
            logger.warning(f"No profiles found for algorithm: {algorithm_name}")
            return
        
        # Prepare data
        execution_times = [p.metrics.execution_time for p in profiles]
        memory_usage = [p.metrics.memory_usage for p in profiles]
        input_sizes = [p.input_size.get('components', 0) for p in profiles]
        timestamps = [datetime.fromisoformat(p.start_time) for p in profiles]
        
        # Create subplots
        fig, ((ax1, ax2), (ax3, ax4)) = plt.subplots(2, 2, figsize=(15, 10))
        fig.suptitle(f'Performance Analysis: {algorithm_name}', fontsize=16)
        
        # Execution time over time
        ax1.plot(timestamps, execution_times, 'b-o', markersize=4)
        ax1.set_title('Execution Time Over Time')
        ax1.set_xlabel('Time')
        ax1.set_ylabel('Execution Time (s)')
        ax1.grid(True, alpha=0.3)
        
        # Memory usage over time
        ax2.plot(timestamps, memory_usage, 'r-o', markersize=4)
        ax2.set_title('Memory Usage Over Time')
        ax2.set_xlabel('Time')
        ax2.set_ylabel('Memory Usage (MB)')
        ax2.grid(True, alpha=0.3)
        
        # Execution time vs input size
        if input_sizes and max(input_sizes) > 0:
            ax3.scatter(input_sizes, execution_times, alpha=0.6)
            ax3.set_title('Execution Time vs Input Size')
            ax3.set_xlabel('Number of Components')
            ax3.set_ylabel('Execution Time (s)')
            ax3.grid(True, alpha=0.3)
            
            # Add trend line
            if len(input_sizes) > 1:
                z = np.polyfit(input_sizes, execution_times, 1)
                p = np.poly1d(z)
                ax3.plot(input_sizes, p(input_sizes), "r--", alpha=0.8)
        
        # Memory usage vs input size
        if input_sizes and max(input_sizes) > 0:
            ax4.scatter(input_sizes, memory_usage, alpha=0.6, color='red')
            ax4.set_title('Memory Usage vs Input Size')
            ax4.set_xlabel('Number of Components')
            ax4.set_ylabel('Memory Usage (MB)')
            ax4.grid(True, alpha=0.3)
            
            # Add trend line
            if len(input_sizes) > 1:
                z = np.polyfit(input_sizes, memory_usage, 1)
                p = np.poly1d(z)
                ax4.plot(input_sizes, p(input_sizes), "r--", alpha=0.8)
        
        plt.tight_layout()
        
        # Save chart
        if output_path:
            chart_path = Path(output_path)
        else:
            chart_path = self.output_dir / f"{algorithm_name}_performance_chart.png"
        
        plt.savefig(chart_path, dpi=300, bbox_inches='tight')
        plt.close()
        
        logger.info(f"Performance chart saved: {chart_path}")
    
    def export_profiles(self, output_file: str, format: str = 'json'):
        """Export all profiles to a file."""
        all_profiles = list(self.profiles.values())
        
        if format.lower() == 'json':
            with open(output_file, 'w') as f:
                json.dump([profile.__dict__ for profile in all_profiles], f, indent=2, default=str)
        elif format.lower() == 'pickle':
            with open(output_file, 'wb') as f:
                pickle.dump(all_profiles, f)
        else:
            raise ValueError(f"Unsupported format: {format}")
        
        logger.info(f"Profiles exported to: {output_file}")
    
    def cleanup_old_profiles(self, days: int = 30):
        """Remove profiles older than specified days."""
        cutoff_date = datetime.now() - timedelta(days=days)
        
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("""
                    DELETE FROM function_profiles 
                    WHERE profile_id IN (
                        SELECT profile_id FROM algorithm_profiles 
                        WHERE start_time < ?
                    )
                """, (cutoff_date.isoformat(),))
                
                cursor = conn.execute("""
                    DELETE FROM algorithm_profiles 
                    WHERE start_time < ?
                """, (cutoff_date.isoformat(),))
                
                deleted_count = cursor.rowcount
                conn.commit()
                
                logger.info(f"Cleaned up {deleted_count} old profiles")
                return deleted_count
                
        except Exception as e:
            logger.error(f"Failed to cleanup old profiles: {e}")
            return 0


# Decorator for easy profiling
def profile_algorithm(algorithm_name: str, 
                     input_size: Optional[Dict[str, int]] = None,
                     profiler: Optional[AlgorithmProfiler] = None):
    """Decorator for automatic algorithm profiling."""
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            prof = profiler or get_default_profiler()
            
            # Extract input size from function arguments if not provided
            actual_input_size = input_size
            if not actual_input_size and args:
                # Try to extract from first argument if it's a netlist
                if hasattr(args[0], 'get'):
                    netlist = args[0]
                    actual_input_size = {
                        'components': len(netlist.get('components', [])),
                        'nets': len(netlist.get('nets', [])),
                        'layers': netlist.get('layer_count', 0)
                    }
            
            with prof.profile_algorithm(algorithm_name, actual_input_size) as profile:
                result = func(*args, **kwargs)
                
                # Store result metadata
                if hasattr(result, '__dict__'):
                    profile.metadata['result_type'] = type(result).__name__
                
                return result
        
        return wrapper
    return decorator


# Global profiler instance
_default_profiler = None


def get_default_profiler() -> AlgorithmProfiler:
    """Get the default global profiler."""
    global _default_profiler
    if _default_profiler is None:
        _default_profiler = AlgorithmProfiler()
    return _default_profiler


def set_default_profiler(profiler: AlgorithmProfiler):
    """Set the default global profiler."""
    global _default_profiler
    _default_profiler = profiler


# Export key classes and functions
__all__ = [
    'AlgorithmProfiler',
    'ProfileMetrics',
    'AlgorithmProfile',
    'FunctionProfile',
    'MemoryTracker',
    'CPUProfiler',
    'profile_algorithm',
    'get_default_profiler',
    'set_default_profiler'
]