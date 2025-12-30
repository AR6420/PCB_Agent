"""
Advanced PCB Routing Optimization Service

This service provides comprehensive optimization algorithms for PCB routing including:
- Multi-objective genetic algorithm optimization
- Via count minimization strategies  
- Route quality scoring and analysis
- Congestion-aware optimization
- Design rule constraint satisfaction
- Performance analytics and reporting
"""

import asyncio
import logging
import math
import random
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple, Union, Callable
from datetime import datetime

import numpy as np
from scipy.spatial.distance import euclidean, pdist, squareform
from scipy.optimize import minimize, differential_evolution
from sklearn.cluster import KMeans

from ..models.netlist import Netlist, Net, Component, DesignRules
from ..models.routing import (
    Route, Segment, Via, Point, RoutingMetrics, RouteQuality,
    OptimizationSettings, RoutingConstraints, RoutingAlgorithm
)

logger = logging.getLogger(__name__)


@dataclass
class OptimizationObjective:
    """Represents a single optimization objective"""
    name: str
    weight: float
    minimize: bool = True
    current_value: float = 0.0
    target_value: Optional[float] = None
    
    def normalized_score(self, value: float) -> float:
        """Normalize objective score for multi-objective optimization"""
        if self.target_value:
            return abs(value - self.target_value) / self.target_value
        return value


@dataclass
class OptimizationResult:
    """Result of optimization process"""
    optimized_routes: List[Route]
    metrics: RoutingMetrics
    objectives: Dict[str, float]
    iterations: int
    convergence_achieved: bool
    optimization_time: float
    improvement_percentage: float


class RouteQualityAnalyzer:
    """Advanced route quality analysis and scoring"""
    
    def __init__(self, design_rules: DesignRules):
        self.design_rules = design_rules
        
    def analyze_route_quality(self, route: Route, netlist: Netlist) -> RouteQuality:
        """Comprehensive route quality analysis"""
        efficiency = self._calculate_efficiency(route)
        congestion = self._calculate_local_congestion(route, netlist)
        drc_violations = self._count_drc_violations(route)
        total_cost = self._calculate_total_cost(route)
        
        return RouteQuality(
            efficiency=efficiency,
            congestion=congestion,
            drc_violations=drc_violations,
            total_cost=total_cost
        )
    
    def _calculate_efficiency(self, route: Route) -> float:
        """Calculate routing efficiency (0-1 scale)"""
        if not route.segments:
            return 0.0
            
        # Calculate direct distance vs actual route length
        if route.segments:
            start = route.segments[0].start
            end = route.segments[-1].end
            direct_distance = euclidean([start.x, start.y], [end.x, end.y])
            
            if direct_distance == 0:
                return 1.0
                
            efficiency = direct_distance / route.total_length
            return min(1.0, efficiency)
        
        return 0.0
    
    def _calculate_local_congestion(self, route: Route, netlist: Netlist) -> float:
        """Calculate local congestion around route"""
        congestion_score = 0.0
        segment_count = len(route.segments)
        
        if segment_count == 0:
            return 0.0
        
        # Sample points along route and check density
        sample_points = self._sample_route_points(route, density=5.0)  # 5 points per mm
        
        for point in sample_points:
            local_density = self._calculate_point_density(point, netlist, radius=1.0)
            congestion_score += local_density
        
        return congestion_score / len(sample_points) if sample_points else 0.0
    
    def _sample_route_points(self, route: Route, density: float) -> List[Point]:
        """Sample points along route segments"""
        points = []
        
        for segment in route.segments:
            length = segment.length
            num_samples = max(2, int(length * density))
            
            for i in range(num_samples):
                t = i / (num_samples - 1) if num_samples > 1 else 0
                x = segment.start.x + t * (segment.end.x - segment.start.x)
                y = segment.start.y + t * (segment.end.y - segment.start.y)
                
                points.append(Point(x=x, y=y, layer=segment.layer))
        
        return points
    
    def _calculate_point_density(self, point: Point, netlist: Netlist, radius: float) -> float:
        """Calculate component/net density around a point"""
        density = 0.0
        
        # Count nearby components
        for component in netlist.components:
            distance = euclidean([point.x, point.y], [component.x, component.y])
            if distance <= radius:
                density += 1.0 / (1.0 + distance)  # Inverse distance weighting
        
        return density
    
    def _count_drc_violations(self, route: Route) -> int:
        """Count design rule violations in route"""
        violations = 0
        
        # Check trace widths
        for segment in route.segments:
            if segment.width < self.design_rules.min_trace_width:
                violations += 1
        
        # Check via sizes
        for via in route.vias:
            if via.size < self.design_rules.min_via_size:
                violations += 1
            if via.drill_size < self.design_rules.min_drill_size:
                violations += 1
        
        return violations
    
    def _calculate_total_cost(self, route: Route) -> float:
        """Calculate total routing cost"""
        length_cost = route.total_length * 1.0  # Base cost per mm
        via_cost = route.via_count * 10.0  # Via penalty
        layer_change_cost = route.layer_changes * 5.0  # Layer change penalty
        
        return length_cost + via_cost + layer_change_cost


class ViaMinimizer:
    """Advanced via minimization strategies"""
    
    def __init__(self, design_rules: DesignRules):
        self.design_rules = design_rules
        
    def minimize_vias_in_routes(self, routes: List[Route], 
                               constraints: RoutingConstraints) -> List[Route]:
        """Minimize via count across all routes"""
        optimized_routes = []
        
        for route in routes:
            optimized_route = self.minimize_route_vias(route, constraints)
            optimized_routes.append(optimized_route)
        
        return optimized_routes
    
    def minimize_route_vias(self, route: Route, constraints: RoutingConstraints) -> Route:
        """Minimize vias in a single route"""
        if not route.segments:
            return route
        
        # Group consecutive segments on same layer
        layer_groups = self._group_segments_by_layer(route.segments)
        
        # Merge segments where possible
        merged_segments = self._merge_colinear_segments(layer_groups)
        
        # Optimize layer transitions
        optimized_segments = self._optimize_layer_transitions(merged_segments, constraints)
        
        # Recalculate vias
        new_vias = self._calculate_vias_from_segments(optimized_segments)
        
        # Create optimized route
        total_length = sum(seg.length for seg in optimized_segments)
        layer_changes = self._count_layer_changes(optimized_segments)
        
        return Route(
            route_id=route.route_id,
            net_id=route.net_id,
            net_name=route.net_name,
            segments=optimized_segments,
            vias=new_vias,
            total_length=total_length,
            via_count=len(new_vias),
            layer_changes=layer_changes,
            start_pin=route.start_pin,
            end_pin=route.end_pin,
            priority=route.priority,
            quality=route.quality
        )
    
    def _group_segments_by_layer(self, segments: List[Segment]) -> Dict[int, List[Segment]]:
        """Group consecutive segments by layer"""
        groups = {}
        
        for segment in segments:
            layer = segment.layer
            if layer not in groups:
                groups[layer] = []
            groups[layer].append(segment)
        
        return groups
    
    def _merge_colinear_segments(self, layer_groups: Dict[int, List[Segment]]) -> List[Segment]:
        """Merge colinear segments on same layer"""
        merged_segments = []
        
        for layer, segments in layer_groups.items():
            if not segments:
                continue
                
            current_segment = segments[0]
            
            for next_segment in segments[1:]:
                if self._are_colinear(current_segment, next_segment):
                    # Merge segments
                    current_segment = self._merge_segments(current_segment, next_segment)
                else:
                    merged_segments.append(current_segment)
                    current_segment = next_segment
            
            merged_segments.append(current_segment)
        
        return merged_segments
    
    def _are_colinear(self, seg1: Segment, seg2: Segment) -> bool:
        """Check if two segments are colinear and can be merged"""
        if seg1.layer != seg2.layer:
            return False
        
        # Check if segments are connected
        if not (self._points_equal(seg1.end, seg2.start) or 
                self._points_equal(seg1.start, seg2.end)):
            return False
        
        # Check if they're on the same line (simplified check)
        # Calculate angle between segments
        v1 = np.array([seg1.end.x - seg1.start.x, seg1.end.y - seg1.start.y])
        v2 = np.array([seg2.end.x - seg2.start.x, seg2.end.y - seg2.start.y])
        
        # Normalize vectors
        v1_norm = np.linalg.norm(v1)
        v2_norm = np.linalg.norm(v2)
        
        if v1_norm == 0 or v2_norm == 0:
            return False
        
        v1_unit = v1 / v1_norm
        v2_unit = v2 / v2_norm
        
        # Check if vectors are parallel (dot product close to 1 or -1)
        dot_product = np.dot(v1_unit, v2_unit)
        return abs(abs(dot_product) - 1.0) < 0.01  # Small tolerance for floating point
    
    def _points_equal(self, p1: Point, p2: Point, tolerance: float = 0.001) -> bool:
        """Check if two points are equal within tolerance"""
        return (abs(p1.x - p2.x) < tolerance and 
                abs(p1.y - p2.y) < tolerance and 
                p1.layer == p2.layer)
    
    def _merge_segments(self, seg1: Segment, seg2: Segment) -> Segment:
        """Merge two colinear segments"""
        # Determine the endpoints of merged segment
        if self._points_equal(seg1.end, seg2.start):
            start = seg1.start
            end = seg2.end
        else:  # seg1.start == seg2.end
            start = seg2.start
            end = seg1.end
        
        length = euclidean([start.x, start.y], [end.x, end.y])
        
        return Segment(
            start=start,
            end=end,
            width=max(seg1.width, seg2.width),  # Use maximum width
            layer=seg1.layer,
            length=length,
            net_class=seg1.net_class
        )
    
    def _optimize_layer_transitions(self, segments: List[Segment], 
                                   constraints: RoutingConstraints) -> List[Segment]:
        """Optimize layer transitions to minimize vias"""
        if len(segments) <= 1:
            return segments
        
        # Sort segments by position to maintain connectivity
        segments.sort(key=lambda s: (s.start.x + s.start.y))
        
        optimized = [segments[0]]
        
        for i in range(1, len(segments)):
            current = segments[i]
            previous = optimized[-1]
            
            # Try to keep on same layer if possible
            if (previous.layer != current.layer and 
                not self._layer_change_required(previous, current, constraints)):
                # Modify current segment to use previous layer
                current = Segment(
                    start=Point(x=current.start.x, y=current.start.y, layer=previous.layer),
                    end=Point(x=current.end.x, y=current.end.y, layer=previous.layer),
                    width=current.width,
                    layer=previous.layer,
                    length=current.length,
                    net_class=current.net_class
                )
            
            optimized.append(current)
        
        return optimized
    
    def _layer_change_required(self, seg1: Segment, seg2: Segment, 
                              constraints: RoutingConstraints) -> bool:
        """Check if layer change is required between segments"""
        # Check if target layer is in preferred layers
        if (constraints.preferred_layers and 
            seg2.layer in constraints.preferred_layers and
            seg1.layer not in constraints.preferred_layers):
            return True
        
        # Check avoid areas - simplified check
        return False
    
    def _calculate_vias_from_segments(self, segments: List[Segment]) -> List[Via]:
        """Calculate required vias from segment list"""
        vias = []
        
        for i in range(len(segments) - 1):
            current = segments[i]
            next_seg = segments[i + 1]
            
            if current.layer != next_seg.layer:
                # Via needed at connection point
                via_point = current.end if self._points_equal(current.end, next_seg.start) else current.start
                
                via = Via(
                    x=via_point.x,
                    y=via_point.y,
                    from_layer=current.layer,
                    to_layer=next_seg.layer,
                    size=0.2,  # Default via size
                    drill_size=0.1
                )
                vias.append(via)
        
        return vias
    
    def _count_layer_changes(self, segments: List[Segment]) -> int:
        """Count layer changes in segment list"""
        changes = 0
        
        for i in range(len(segments) - 1):
            if segments[i].layer != segments[i + 1].layer:
                changes += 1
        
        return changes


class MultiObjectiveOptimizer:
    """Multi-objective genetic algorithm optimizer"""
    
    def __init__(self, settings: OptimizationSettings):
        self.settings = settings
        self.objectives: List[OptimizationObjective] = []
        self.quality_analyzer = None
        self.via_minimizer = None
        
    def add_objective(self, name: str, weight: float, minimize: bool = True, 
                     target_value: Optional[float] = None):
        """Add optimization objective"""
        objective = OptimizationObjective(
            name=name,
            weight=weight,
            minimize=minimize,
            target_value=target_value
        )
        self.objectives.append(objective)
    
    def optimize_routes(self, routes: List[Route], netlist: Netlist,
                       constraints: RoutingConstraints) -> OptimizationResult:
        """Optimize routes using multi-objective genetic algorithm"""
        start_time = time.time()
        
        logger.info(f"Starting multi-objective optimization with {len(routes)} routes")
        
        # Initialize analyzers
        self.quality_analyzer = RouteQualityAnalyzer(netlist.design_rules)
        self.via_minimizer = ViaMinimizer(netlist.design_rules)
        
        # Set up default objectives if none defined
        if not self.objectives:
            self._setup_default_objectives()
        
        # Calculate initial metrics
        initial_metrics = self._calculate_route_metrics(routes, netlist)
        
        # Initialize population
        population = self._initialize_population(routes, netlist, constraints)
        
        best_fitness = float('inf')
        best_solution = routes[:]
        convergence_history = []
        generations_without_improvement = 0
        
        for generation in range(self.settings.max_iterations):
            # Evaluate population
            fitness_scores = []
            for individual in population:
                fitness = self._evaluate_multi_objective_fitness(individual, netlist)
                fitness_scores.append(fitness)
            
            # Track best solution
            current_best_idx = np.argmin(fitness_scores)
            current_best_fitness = fitness_scores[current_best_idx]
            
            if current_best_fitness < best_fitness:
                best_fitness = current_best_fitness
                best_solution = population[current_best_idx][:]
                generations_without_improvement = 0
            else:
                generations_without_improvement += 1
            
            convergence_history.append(current_best_fitness)
            
            # Check convergence
            if (generations_without_improvement > 50 or 
                self._check_convergence(convergence_history)):
                logger.info(f"Converged at generation {generation}")
                break
            
            # Selection, crossover, and mutation
            population = self._evolve_population(population, fitness_scores, netlist, constraints)
            
            if generation % 100 == 0:
                logger.info(f"Generation {generation}: Best fitness = {best_fitness:.3f}")
        
        optimization_time = time.time() - start_time
        
        # Calculate final metrics
        final_metrics = self._calculate_route_metrics(best_solution, netlist)
        
        # Calculate improvement
        improvement = self._calculate_improvement_percentage(initial_metrics, final_metrics)
        
        # Collect objective values
        objective_values = self._collect_objective_values(best_solution, netlist)
        
        return OptimizationResult(
            optimized_routes=best_solution,
            metrics=final_metrics,
            objectives=objective_values,
            iterations=generation + 1,
            convergence_achieved=generations_without_improvement <= 50,
            optimization_time=optimization_time,
            improvement_percentage=improvement
        )
    
    def _setup_default_objectives(self):
        """Setup default optimization objectives"""
        self.add_objective("total_length", weight=1.0, minimize=True)
        self.add_objective("via_count", weight=2.0, minimize=True)
        self.add_objective("congestion", weight=1.5, minimize=True)
        self.add_objective("drc_violations", weight=3.0, minimize=True)
        self.add_objective("efficiency", weight=1.0, minimize=False)
    
    def _initialize_population(self, routes: List[Route], netlist: Netlist,
                              constraints: RoutingConstraints) -> List[List[Route]]:
        """Initialize population with diverse route variations"""
        population = []
        
        # Add original solution
        population.append(routes[:])
        
        # Generate variations
        for _ in range(self.settings.population_size - 1):
            variant = []
            for route in routes:
                # Apply different variation strategies
                if random.random() < 0.3:
                    # Via minimization variation
                    varied_route = self.via_minimizer.minimize_route_vias(route, constraints)
                elif random.random() < 0.6:
                    # Random perturbation
                    varied_route = self._perturb_route(route)
                else:
                    # Layer preference variation
                    varied_route = self._apply_layer_preferences(route, constraints)
                
                variant.append(varied_route)
            
            population.append(variant)
        
        return population
    
    def _evaluate_multi_objective_fitness(self, routes: List[Route], netlist: Netlist) -> float:
        """Evaluate multi-objective fitness"""
        total_fitness = 0.0
        
        # Calculate objective values
        objectives = self._collect_objective_values(routes, netlist)
        
        # Weighted sum of normalized objectives
        for objective in self.objectives:
            if objective.name in objectives:
                value = objectives[objective.name]
                
                # Normalize value
                if objective.target_value:
                    normalized = abs(value - objective.target_value) / objective.target_value
                else:
                    normalized = value
                
                # Apply weight and direction
                if objective.minimize:
                    total_fitness += objective.weight * normalized
                else:
                    total_fitness += objective.weight * (1.0 - normalized)
        
        return total_fitness
    
    def _collect_objective_values(self, routes: List[Route], netlist: Netlist) -> Dict[str, float]:
        """Collect all objective values for routes"""
        total_length = sum(route.total_length for route in routes)
        total_vias = sum(route.via_count for route in routes)
        total_layer_changes = sum(route.layer_changes for route in routes)
        
        # Calculate congestion
        congestion = self._calculate_global_congestion(routes)
        
        # Calculate DRC violations
        drc_violations = 0
        total_efficiency = 0.0
        
        for route in routes:
            quality = self.quality_analyzer.analyze_route_quality(route, netlist)
            drc_violations += quality.drc_violations
            total_efficiency += quality.efficiency
        
        avg_efficiency = total_efficiency / len(routes) if routes else 0.0
        
        return {
            "total_length": total_length,
            "via_count": total_vias,
            "layer_changes": total_layer_changes,
            "congestion": congestion,
            "drc_violations": drc_violations,
            "efficiency": avg_efficiency
        }
    
    def _calculate_global_congestion(self, routes: List[Route]) -> float:
        """Calculate global congestion across all routes"""
        grid_usage = {}
        resolution = 0.1  # 0.1mm grid
        
        for route in routes:
            for segment in route.segments:
                # Discretize segment into grid cells
                steps = max(1, int(segment.length / resolution))
                for step in range(steps + 1):
                    t = step / steps if steps > 0 else 0
                    x = segment.start.x + t * (segment.end.x - segment.start.x)
                    y = segment.start.y + t * (segment.end.y - segment.start.y)
                    
                    grid_key = (int(x / resolution), int(y / resolution), segment.layer)
                    grid_usage[grid_key] = grid_usage.get(grid_key, 0) + 1
        
        # Calculate congestion as sum of overlapping usage
        congestion = sum(max(0, usage - 1) for usage in grid_usage.values())
        return congestion
    
    def _check_convergence(self, history: List[float], window: int = 20) -> bool:
        """Check if optimization has converged"""
        if len(history) < window:
            return False
        
        recent = history[-window:]
        improvement = (recent[0] - recent[-1]) / recent[0] if recent[0] != 0 else 0
        
        return improvement < self.settings.convergence_threshold
    
    def _evolve_population(self, population: List[List[Route]], fitness_scores: List[float],
                          netlist: Netlist, constraints: RoutingConstraints) -> List[List[Route]]:
        """Evolve population through selection, crossover, and mutation"""
        new_population = []
        
        # Elite selection - keep best solutions
        elite_count = max(1, int(self.settings.elite_ratio * len(population)))
        elite_indices = np.argsort(fitness_scores)[:elite_count]
        
        for idx in elite_indices:
            new_population.append(population[idx][:])
        
        # Generate rest of population
        while len(new_population) < self.settings.population_size:
            # Tournament selection
            parent1 = self._tournament_selection(population, fitness_scores)
            parent2 = self._tournament_selection(population, fitness_scores)
            
            # Crossover
            if random.random() < self.settings.crossover_rate:
                child1, child2 = self._crossover(parent1, parent2)
            else:
                child1, child2 = parent1[:], parent2[:]
            
            # Mutation
            if random.random() < self.settings.mutation_rate:
                child1 = self._mutate(child1, constraints)
            if random.random() < self.settings.mutation_rate:
                child2 = self._mutate(child2, constraints)
            
            new_population.extend([child1, child2])
        
        return new_population[:self.settings.population_size]
    
    def _tournament_selection(self, population: List[List[Route]], 
                             fitness_scores: List[float], tournament_size: int = 3) -> List[Route]:
        """Tournament selection"""
        tournament_indices = random.sample(range(len(population)), 
                                          min(tournament_size, len(population)))
        tournament_fitness = [fitness_scores[i] for i in tournament_indices]
        winner_idx = tournament_indices[np.argmin(tournament_fitness)]
        return population[winner_idx][:]
    
    def _crossover(self, parent1: List[Route], parent2: List[Route]) -> Tuple[List[Route], List[Route]]:
        """Route-level crossover"""
        if len(parent1) != len(parent2):
            return parent1[:], parent2[:]
        
        crossover_point = random.randint(1, len(parent1) - 1)
        
        child1 = parent1[:crossover_point] + parent2[crossover_point:]
        child2 = parent2[:crossover_point] + parent1[crossover_point:]
        
        return child1, child2
    
    def _mutate(self, routes: List[Route], constraints: RoutingConstraints) -> List[Route]:
        """Mutate route list"""
        mutated = routes[:]
        
        if random.random() < 0.7 and mutated:
            # Via minimization mutation
            route_idx = random.randint(0, len(mutated) - 1)
            mutated[route_idx] = self.via_minimizer.minimize_route_vias(mutated[route_idx], constraints)
        
        if random.random() < 0.5 and mutated:
            # Random perturbation mutation
            route_idx = random.randint(0, len(mutated) - 1)
            mutated[route_idx] = self._perturb_route(mutated[route_idx])
        
        return mutated
    
    def _perturb_route(self, route: Route) -> Route:
        """Apply random perturbation to route"""
        if not route.segments:
            return route
        
        perturbed_segments = []
        max_perturbation = 0.05  # 0.05mm max perturbation
        
        for segment in route.segments:
            # Add small random offset
            dx = random.uniform(-max_perturbation, max_perturbation)
            dy = random.uniform(-max_perturbation, max_perturbation)
            
            new_start = Point(
                x=segment.start.x + dx,
                y=segment.start.y + dy,
                layer=segment.start.layer
            )
            new_end = Point(
                x=segment.end.x + dx,
                y=segment.end.y + dy,
                layer=segment.end.layer
            )
            
            new_length = euclidean([new_start.x, new_start.y], [new_end.x, new_end.y])
            
            new_segment = Segment(
                start=new_start,
                end=new_end,
                width=segment.width,
                layer=segment.layer,
                length=new_length,
                net_class=segment.net_class
            )
            perturbed_segments.append(new_segment)
        
        total_length = sum(seg.length for seg in perturbed_segments)
        
        return Route(
            route_id=route.route_id,
            net_id=route.net_id,
            net_name=route.net_name,
            segments=perturbed_segments,
            vias=route.vias[:],
            total_length=total_length,
            via_count=route.via_count,
            layer_changes=route.layer_changes,
            start_pin=route.start_pin,
            end_pin=route.end_pin,
            priority=route.priority,
            quality=route.quality
        )
    
    def _apply_layer_preferences(self, route: Route, constraints: RoutingConstraints) -> Route:
        """Apply layer preferences to route"""
        if not constraints.preferred_layers or not route.segments:
            return route
        
        preferred_layer = random.choice(constraints.preferred_layers)
        modified_segments = []
        
        for segment in route.segments:
            if segment.layer not in constraints.preferred_layers:
                # Move segment to preferred layer
                new_segment = Segment(
                    start=Point(x=segment.start.x, y=segment.start.y, layer=preferred_layer),
                    end=Point(x=segment.end.x, y=segment.end.y, layer=preferred_layer),
                    width=segment.width,
                    layer=preferred_layer,
                    length=segment.length,
                    net_class=segment.net_class
                )
                modified_segments.append(new_segment)
            else:
                modified_segments.append(segment)
        
        # Recalculate vias
        new_vias = self.via_minimizer._calculate_vias_from_segments(modified_segments)
        layer_changes = self.via_minimizer._count_layer_changes(modified_segments)
        
        return Route(
            route_id=route.route_id,
            net_id=route.net_id,
            net_name=route.net_name,
            segments=modified_segments,
            vias=new_vias,
            total_length=route.total_length,
            via_count=len(new_vias),
            layer_changes=layer_changes,
            start_pin=route.start_pin,
            end_pin=route.end_pin,
            priority=route.priority,
            quality=route.quality
        )
    
    def _calculate_route_metrics(self, routes: List[Route], netlist: Netlist) -> RoutingMetrics:
        """Calculate comprehensive routing metrics"""
        total_length = sum(route.total_length for route in routes)
        total_vias = sum(route.via_count for route in routes)
        
        # Calculate efficiency
        total_efficiency = 0.0
        for route in routes:
            if self.quality_analyzer:
                quality = self.quality_analyzer.analyze_route_quality(route, netlist)
                total_efficiency += quality.efficiency
        
        avg_efficiency = total_efficiency / len(routes) if routes else 0.0
        
        # Calculate congestion
        congestion = self._calculate_global_congestion(routes)
        
        # Layer utilization
        layer_lengths = {}
        for route in routes:
            for segment in route.segments:
                layer = segment.layer
                layer_lengths[layer] = layer_lengths.get(layer, 0) + segment.length
        
        board_area = netlist.board_dimensions.width * netlist.board_dimensions.height
        layer_utilization = {
            layer: length / board_area for layer, length in layer_lengths.items()
        }
        
        return RoutingMetrics(
            total_length=total_length,
            via_count=total_vias,
            routing_efficiency=avg_efficiency,
            congestion_score=congestion,
            completion_rate=1.0,  # Assuming all routes completed
            failed_nets=0,
            avg_route_length=total_length / len(routes) if routes else 0.0,
            max_route_length=max((r.total_length for r in routes), default=0.0),
            min_route_length=min((r.total_length for r in routes), default=0.0),
            layer_utilization=layer_utilization,
            design_rule_violations=0,  # Would need detailed checking
            routing_time=0.0,
            algorithm_used="multi_objective_genetic"
        )
    
    def _calculate_improvement_percentage(self, initial: RoutingMetrics, 
                                        final: RoutingMetrics) -> float:
        """Calculate overall improvement percentage"""
        improvements = []
        
        # Length improvement
        if initial.total_length > 0:
            length_improvement = (initial.total_length - final.total_length) / initial.total_length
            improvements.append(length_improvement)
        
        # Via reduction
        if initial.via_count > 0:
            via_improvement = (initial.via_count - final.via_count) / initial.via_count
            improvements.append(via_improvement * 2)  # Weight via improvements higher
        
        # Efficiency improvement
        efficiency_improvement = final.routing_efficiency - initial.routing_efficiency
        improvements.append(efficiency_improvement)
        
        # Congestion improvement
        if initial.congestion_score > 0:
            congestion_improvement = (initial.congestion_score - final.congestion_score) / initial.congestion_score
            improvements.append(congestion_improvement)
        
        return np.mean(improvements) * 100 if improvements else 0.0


class OptimizationService:
    """Main optimization service coordinating all optimization algorithms"""
    
    def __init__(self):
        self.optimizers: Dict[str, MultiObjectiveOptimizer] = {}
        
    async def optimize_routes(self, routes: List[Route], netlist: Netlist,
                             settings: OptimizationSettings,
                             constraints: RoutingConstraints) -> OptimizationResult:
        """Main route optimization entry point"""
        logger.info(f"Starting route optimization with algorithm: {settings.algorithm}")
        
        if settings.algorithm == RoutingAlgorithm.GENETIC:
            return await self._run_genetic_optimization(routes, netlist, settings, constraints)
        elif settings.algorithm == RoutingAlgorithm.HYBRID:
            return await self._run_hybrid_optimization(routes, netlist, settings, constraints)
        else:
            # For A* and Dijkstra, just perform via minimization
            return await self._run_basic_optimization(routes, netlist, settings, constraints)
    
    async def _run_genetic_optimization(self, routes: List[Route], netlist: Netlist,
                                       settings: OptimizationSettings,
                                       constraints: RoutingConstraints) -> OptimizationResult:
        """Run genetic algorithm optimization"""
        optimizer = MultiObjectiveOptimizer(settings)
        
        # Setup objectives based on settings
        optimizer.add_objective("total_length", weight=settings.length_weight)
        optimizer.add_objective("via_count", weight=settings.via_penalty / 10.0)
        optimizer.add_objective("congestion", weight=settings.congestion_weight)
        
        # Run optimization in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor(max_workers=1) as executor:
            result = await loop.run_in_executor(
                executor, 
                optimizer.optimize_routes, 
                routes, netlist, constraints
            )
        
        return result
    
    async def _run_hybrid_optimization(self, routes: List[Route], netlist: Netlist,
                                      settings: OptimizationSettings,
                                      constraints: RoutingConstraints) -> OptimizationResult:
        """Run hybrid optimization (via minimization + genetic algorithm)"""
        start_time = time.time()
        
        # First pass: Via minimization
        via_minimizer = ViaMinimizer(netlist.design_rules)
        minimized_routes = via_minimizer.minimize_vias_in_routes(routes, constraints)
        
        # Second pass: Genetic optimization
        optimizer = MultiObjectiveOptimizer(settings)
        optimizer.add_objective("total_length", weight=settings.length_weight)
        optimizer.add_objective("via_count", weight=settings.via_penalty / 10.0)
        optimizer.add_objective("congestion", weight=settings.congestion_weight)
        
        # Run genetic optimization on minimized routes
        loop = asyncio.get_event_loop()
        with ThreadPoolExecutor(max_workers=1) as executor:
            genetic_result = await loop.run_in_executor(
                executor,
                optimizer.optimize_routes,
                minimized_routes, netlist, constraints
            )
        
        # Update timing
        genetic_result.optimization_time = time.time() - start_time
        
        return genetic_result
    
    async def _run_basic_optimization(self, routes: List[Route], netlist: Netlist,
                                     settings: OptimizationSettings,
                                     constraints: RoutingConstraints) -> OptimizationResult:
        """Run basic optimization (via minimization only)"""
        start_time = time.time()
        
        via_minimizer = ViaMinimizer(netlist.design_rules)
        optimized_routes = via_minimizer.minimize_vias_in_routes(routes, constraints)
        
        # Calculate metrics
        quality_analyzer = RouteQualityAnalyzer(netlist.design_rules)
        optimizer = MultiObjectiveOptimizer(settings)
        optimizer.quality_analyzer = quality_analyzer
        
        metrics = optimizer._calculate_route_metrics(optimized_routes, netlist)
        initial_metrics = optimizer._calculate_route_metrics(routes, netlist)
        improvement = optimizer._calculate_improvement_percentage(initial_metrics, metrics)
        
        objectives = optimizer._collect_objective_values(optimized_routes, netlist)
        
        return OptimizationResult(
            optimized_routes=optimized_routes,
            metrics=metrics,
            objectives=objectives,
            iterations=1,
            convergence_achieved=True,
            optimization_time=time.time() - start_time,
            improvement_percentage=improvement
        )


# Global optimization service instance
optimization_service = OptimizationService()