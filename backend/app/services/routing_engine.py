"""
Advanced AI PCB Routing Engine

This module provides sophisticated routing algorithms for PCB trace optimization including:
- A* pathfinding algorithm with multi-layer support
- Genetic algorithm optimization for multi-objective routing
- Via minimization and design rule checking
- Real-time routing progress tracking
- Advanced routing metrics and analysis
"""

import asyncio
import heapq
import logging
import math
import random
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple, Union
from datetime import datetime

import numpy as np
from scipy.spatial.distance import euclidean
from scipy.optimize import minimize

from ..models.netlist import Component, Net, Netlist, Pin, DesignRules
from ..models.routing import (
    Point, Via, Segment, Route, RoutingJob, RoutingMetrics, 
    OptimizationSettings, RoutingConstraints, RoutingStatus
)
from ..core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class GridCell:
    """Represents a cell in the routing grid"""
    x: int
    y: int
    layer: int
    cost: float = 1.0
    occupied: bool = False
    component_id: Optional[str] = None
    net_id: Optional[str] = None
    
    def __hash__(self):
        return hash((self.x, self.y, self.layer))
    
    def __eq__(self, other):
        return self.x == other.x and self.y == other.y and self.layer == other.layer


@dataclass 
class PathNode:
    """Node for A* pathfinding algorithm"""
    cell: GridCell
    g_cost: float = float('inf')
    h_cost: float = 0.0
    parent: Optional['PathNode'] = None
    
    @property
    def f_cost(self) -> float:
        return self.g_cost + self.h_cost
    
    def __lt__(self, other):
        return self.f_cost < other.f_cost


class DesignRuleChecker:
    """Advanced design rule checking for PCB routing"""
    
    def __init__(self, rules: DesignRules):
        self.rules = rules
        
    def check_trace_width(self, width: float) -> bool:
        """Check if trace width meets minimum requirements"""
        return width >= self.rules.min_trace_width
    
    def check_via_size(self, via: Via) -> bool:
        """Check if via size meets requirements"""
        return via.size >= self.rules.min_via_size and via.drill_size >= self.rules.min_drill_size
    
    def check_clearance(self, segment1: Segment, segment2: Segment, clearance: float) -> bool:
        """Check clearance between two segments"""
        if segment1.layer != segment2.layer:
            return True
            
        # Simplified clearance check - distance between line segments
        dist = self._line_distance(
            (segment1.start.x, segment1.start.y),
            (segment1.end.x, segment1.end.y),
            (segment2.start.x, segment2.start.y), 
            (segment2.end.x, segment2.end.y)
        )
        
        required_clearance = clearance + (segment1.width + segment2.width) / 2
        return dist >= required_clearance
    
    def _line_distance(self, line1_start: Tuple[float, float], line1_end: Tuple[float, float],
                      line2_start: Tuple[float, float], line2_end: Tuple[float, float]) -> float:
        """Calculate minimum distance between two line segments"""
        # Simplified implementation - can be enhanced with proper geometric algorithms
        points = [line1_start, line1_end, line2_start, line2_end]
        min_dist = float('inf')
        
        for i in range(len(points)):
            for j in range(i + 1, len(points)):
                dist = euclidean(points[i], points[j])
                min_dist = min(min_dist, dist)
                
        return min_dist
    
    def check_via_aspect_ratio(self, via: Via, board_thickness: float) -> bool:
        """Check via aspect ratio"""
        aspect_ratio = board_thickness / via.drill_size
        return aspect_ratio <= self.rules.max_via_aspect_ratio


class RoutingGrid:
    """3D routing grid for PCB routing"""
    
    def __init__(self, width: float, height: float, layers: int, resolution: float = 0.1):
        self.width = width
        self.height = height
        self.layers = layers
        self.resolution = resolution
        
        self.grid_width = int(width / resolution)
        self.grid_height = int(height / resolution)
        
        # Initialize 3D grid
        self.grid: Dict[Tuple[int, int, int], GridCell] = {}
        self._initialize_grid()
        
    def _initialize_grid(self):
        """Initialize the routing grid"""
        for layer in range(self.layers):
            for x in range(self.grid_width):
                for y in range(self.grid_height):
                    cell = GridCell(x, y, layer)
                    self.grid[(x, y, layer)] = cell
    
    def get_cell(self, x: int, y: int, layer: int) -> Optional[GridCell]:
        """Get grid cell at coordinates"""
        return self.grid.get((x, y, layer))
    
    def mark_occupied(self, x: int, y: int, layer: int, component_id: str = None, net_id: str = None):
        """Mark cell as occupied"""
        cell = self.get_cell(x, y, layer)
        if cell:
            cell.occupied = True
            cell.component_id = component_id
            cell.net_id = net_id
    
    def get_neighbors(self, cell: GridCell, allow_layer_change: bool = True) -> List[GridCell]:
        """Get neighboring cells for pathfinding"""
        neighbors = []
        directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # 4-connected
        
        # Same layer neighbors
        for dx, dy in directions:
            nx, ny = cell.x + dx, cell.y + dy
            neighbor = self.get_cell(nx, ny, cell.layer)
            if neighbor and not neighbor.occupied:
                neighbors.append(neighbor)
        
        # Layer change neighbors (vias)
        if allow_layer_change:
            for layer_offset in [-1, 1]:
                new_layer = cell.layer + layer_offset
                if 0 <= new_layer < self.layers:
                    neighbor = self.get_cell(cell.x, cell.y, new_layer)
                    if neighbor and not neighbor.occupied:
                        neighbors.append(neighbor)
        
        return neighbors
    
    def world_to_grid(self, x: float, y: float) -> Tuple[int, int]:
        """Convert world coordinates to grid coordinates"""
        grid_x = int(x / self.resolution)
        grid_y = int(y / self.resolution)
        return grid_x, grid_y
    
    def grid_to_world(self, grid_x: int, grid_y: int) -> Tuple[float, float]:
        """Convert grid coordinates to world coordinates"""
        x = grid_x * self.resolution
        y = grid_y * self.resolution
        return x, y


class AStarRouter:
    """A* pathfinding algorithm for PCB routing"""
    
    def __init__(self, grid: RoutingGrid, design_rules: DesignRules):
        self.grid = grid
        self.design_rules = design_rules
        self.via_penalty = settings.VIA_COST_MULTIPLIER
        
    def find_path(self, start: Point, end: Point, net_id: str, 
                  constraints: RoutingConstraints) -> Optional[List[Point]]:
        """Find optimal path using A* algorithm"""
        start_grid = self.grid.world_to_grid(start.x, start.y)
        end_grid = self.grid.world_to_grid(end.x, end.y)
        
        start_cell = self.grid.get_cell(start_grid[0], start_grid[1], start.layer)
        end_cell = self.grid.get_cell(end_grid[0], end_grid[1], end.layer)
        
        if not start_cell or not end_cell:
            return None
            
        return self._astar_search(start_cell, end_cell, net_id, constraints)
    
    def _astar_search(self, start: GridCell, goal: GridCell, net_id: str,
                     constraints: RoutingConstraints) -> Optional[List[Point]]:
        """A* search implementation"""
        open_set = []
        closed_set: Set[GridCell] = set()
        
        start_node = PathNode(start, g_cost=0.0)
        start_node.h_cost = self._heuristic(start, goal)
        heapq.heappush(open_set, start_node)
        
        node_map: Dict[GridCell, PathNode] = {start: start_node}
        
        max_iterations = 10000
        iteration = 0
        
        while open_set and iteration < max_iterations:
            iteration += 1
            current_node = heapq.heappop(open_set)
            current_cell = current_node.cell
            
            if current_cell == goal:
                return self._reconstruct_path(current_node)
            
            closed_set.add(current_cell)
            
            for neighbor in self.grid.get_neighbors(current_cell):
                if neighbor in closed_set:
                    continue
                
                # Skip if occupied by different net
                if neighbor.occupied and neighbor.net_id != net_id:
                    continue
                
                move_cost = self._calculate_move_cost(current_cell, neighbor, constraints)
                tentative_g = current_node.g_cost + move_cost
                
                neighbor_node = node_map.get(neighbor)
                if neighbor_node is None:
                    neighbor_node = PathNode(neighbor)
                    neighbor_node.h_cost = self._heuristic(neighbor, goal)
                    node_map[neighbor] = neighbor_node
                
                if tentative_g < neighbor_node.g_cost:
                    neighbor_node.parent = current_node
                    neighbor_node.g_cost = tentative_g
                    
                    if neighbor_node not in open_set:
                        heapq.heappush(open_set, neighbor_node)
        
        return None  # No path found
    
    def _heuristic(self, cell1: GridCell, cell2: GridCell) -> float:
        """Heuristic function for A* (Manhattan distance with layer penalty)"""
        dx = abs(cell1.x - cell2.x)
        dy = abs(cell1.y - cell2.y)
        dz = abs(cell1.layer - cell2.layer)
        
        return (dx + dy) * self.grid.resolution + dz * self.via_penalty
    
    def _calculate_move_cost(self, current: GridCell, neighbor: GridCell,
                           constraints: RoutingConstraints) -> float:
        """Calculate cost of moving between cells"""
        base_cost = self.grid.resolution
        
        # Via penalty for layer changes
        if current.layer != neighbor.layer:
            base_cost += self.via_penalty
            
            # Additional penalty if exceeding max via count
            if constraints.max_via_count is not None:
                base_cost *= 1.5
        
        # Congestion penalty
        congestion_factor = self._get_congestion_factor(neighbor)
        base_cost *= (1.0 + congestion_factor)
        
        # Preferred layer bonus
        if neighbor.layer in constraints.preferred_layers:
            base_cost *= 0.8
        
        return base_cost
    
    def _get_congestion_factor(self, cell: GridCell) -> float:
        """Calculate congestion factor around a cell"""
        congestion = 0
        for neighbor in self.grid.get_neighbors(cell, allow_layer_change=False):
            if neighbor.occupied:
                congestion += 1
        
        return congestion * 0.1  # Scale factor
    
    def _reconstruct_path(self, goal_node: PathNode) -> List[Point]:
        """Reconstruct path from goal to start"""
        path = []
        current = goal_node
        
        while current:
            world_x, world_y = self.grid.grid_to_world(current.cell.x, current.cell.y)
            point = Point(x=world_x, y=world_y, layer=current.cell.layer)
            path.append(point)
            current = current.parent
        
        return list(reversed(path))


class GeneticOptimizer:
    """Genetic algorithm for multi-objective PCB routing optimization"""
    
    def __init__(self, settings: OptimizationSettings):
        self.settings = settings
        self.population_size = settings.population_size
        self.mutation_rate = settings.mutation_rate
        self.crossover_rate = settings.crossover_rate
        
    def optimize_routing(self, initial_routes: List[Route], netlist: Netlist) -> List[Route]:
        """Optimize routing using genetic algorithm"""
        logger.info(f"Starting genetic optimization with population size {self.population_size}")
        
        # Initialize population
        population = self._initialize_population(initial_routes)
        
        best_fitness = float('inf')
        generations_without_improvement = 0
        max_stagnation = 50
        
        for generation in range(self.settings.max_iterations):
            # Evaluate fitness
            fitness_scores = [self._evaluate_fitness(individual, netlist) for individual in population]
            
            # Track best solution
            current_best = min(fitness_scores)
            if current_best < best_fitness:
                best_fitness = current_best
                generations_without_improvement = 0
            else:
                generations_without_improvement += 1
            
            # Early termination
            if generations_without_improvement > max_stagnation:
                logger.info(f"Terminating early at generation {generation} due to stagnation")
                break
            
            # Selection
            selected = self._tournament_selection(population, fitness_scores)
            
            # Crossover and mutation
            new_population = []
            for i in range(0, len(selected), 2):
                parent1 = selected[i]
                parent2 = selected[i + 1] if i + 1 < len(selected) else selected[0]
                
                if random.random() < self.crossover_rate:
                    child1, child2 = self._crossover(parent1, parent2)
                else:
                    child1, child2 = parent1[:], parent2[:]
                
                if random.random() < self.mutation_rate:
                    child1 = self._mutate(child1)
                if random.random() < self.mutation_rate:
                    child2 = self._mutate(child2)
                
                new_population.extend([child1, child2])
            
            population = new_population[:self.population_size]
            
            if generation % 100 == 0:
                logger.info(f"Generation {generation}: Best fitness = {best_fitness:.3f}")
        
        # Return best solution
        final_fitness = [self._evaluate_fitness(individual, netlist) for individual in population]
        best_idx = np.argmin(final_fitness)
        return population[best_idx]
    
    def _initialize_population(self, initial_routes: List[Route]) -> List[List[Route]]:
        """Initialize population with variations of initial routing"""
        population = []
        
        # Add original solution
        population.append(initial_routes[:])
        
        # Generate variations
        for _ in range(self.population_size - 1):
            variant = []
            for route in initial_routes:
                # Create variations by perturbing routes
                perturbed_route = self._perturb_route(route)
                variant.append(perturbed_route)
            population.append(variant)
        
        return population
    
    def _evaluate_fitness(self, routes: List[Route], netlist: Netlist) -> float:
        """Multi-objective fitness evaluation"""
        total_length = sum(route.total_length for route in routes)
        total_vias = sum(route.via_count for route in routes)
        total_layer_changes = sum(route.layer_changes for route in routes)
        
        # Normalize objectives
        length_score = total_length * self.settings.length_weight
        via_score = total_vias * self.settings.via_penalty
        congestion_score = self._calculate_congestion_score(routes) * self.settings.congestion_weight
        
        # Design rule violations penalty
        drc_violations = self._count_design_rule_violations(routes, netlist.design_rules)
        drc_penalty = drc_violations * 100.0
        
        return length_score + via_score + congestion_score + drc_penalty
    
    def _calculate_congestion_score(self, routes: List[Route]) -> float:
        """Calculate congestion score based on route overlap"""
        # Simplified congestion calculation
        segment_count = {}
        
        for route in routes:
            for segment in route.segments:
                key = (segment.layer, int(segment.start.x), int(segment.start.y),
                      int(segment.end.x), int(segment.end.y))
                segment_count[key] = segment_count.get(key, 0) + 1
        
        congestion = sum(max(0, count - 1) for count in segment_count.values())
        return congestion
    
    def _count_design_rule_violations(self, routes: List[Route], rules: DesignRules) -> int:
        """Count design rule violations"""
        violations = 0
        checker = DesignRuleChecker(rules)
        
        for route in routes:
            # Check trace widths
            for segment in route.segments:
                if not checker.check_trace_width(segment.width):
                    violations += 1
            
            # Check via sizes
            for via in route.vias:
                if not checker.check_via_size(via):
                    violations += 1
        
        return violations
    
    def _tournament_selection(self, population: List[List[Route]], 
                            fitness_scores: List[float], tournament_size: int = 3) -> List[List[Route]]:
        """Tournament selection for genetic algorithm"""
        selected = []
        
        for _ in range(len(population)):
            tournament_indices = random.sample(range(len(population)), 
                                             min(tournament_size, len(population)))
            tournament_fitness = [fitness_scores[i] for i in tournament_indices]
            winner_idx = tournament_indices[np.argmin(tournament_fitness)]
            selected.append(population[winner_idx][:])
        
        return selected
    
    def _crossover(self, parent1: List[Route], parent2: List[Route]) -> Tuple[List[Route], List[Route]]:
        """Crossover operation for route lists"""
        if len(parent1) != len(parent2):
            return parent1[:], parent2[:]
        
        crossover_point = random.randint(1, len(parent1) - 1)
        
        child1 = parent1[:crossover_point] + parent2[crossover_point:]
        child2 = parent2[:crossover_point] + parent1[crossover_point:]
        
        return child1, child2
    
    def _mutate(self, routes: List[Route]) -> List[Route]:
        """Mutation operation for route list"""
        mutated = routes[:]
        
        if random.random() < 0.5 and mutated:
            # Randomly select a route to mutate
            route_idx = random.randint(0, len(mutated) - 1)
            mutated[route_idx] = self._perturb_route(mutated[route_idx])
        
        return mutated
    
    def _perturb_route(self, route: Route) -> Route:
        """Create a perturbed version of a route"""
        # Simple perturbation - add small random offsets to segments
        perturbed_segments = []
        
        for segment in route.segments:
            noise_x = random.uniform(-0.1, 0.1)
            noise_y = random.uniform(-0.1, 0.1)
            
            new_start = Point(
                x=segment.start.x + noise_x,
                y=segment.start.y + noise_y,
                layer=segment.start.layer
            )
            new_end = Point(
                x=segment.end.x + noise_x,
                y=segment.end.y + noise_y,
                layer=segment.end.layer
            )
            
            new_segment = Segment(
                start=new_start,
                end=new_end,
                width=segment.width,
                layer=segment.layer,
                length=euclidean([new_start.x, new_start.y], [new_end.x, new_end.y])
            )
            perturbed_segments.append(new_segment)
        
        # Create new route with perturbed segments
        new_route = Route(
            net_id=route.net_id,
            net_name=route.net_name,
            segments=perturbed_segments,
            vias=route.vias[:],  # Keep vias unchanged for simplicity
            total_length=sum(seg.length for seg in perturbed_segments),
            via_count=route.via_count,
            layer_changes=route.layer_changes,
            start_pin=route.start_pin,
            end_pin=route.end_pin,
            priority=route.priority
        )
        
        return new_route


class PCBRoutingEngine:
    """Main PCB routing engine with AI optimization"""
    
    def __init__(self):
        self.routing_jobs: Dict[str, RoutingJob] = {}
        self.executor = ThreadPoolExecutor(max_workers=settings.MAX_ITERATIONS)
        
    async def create_routing_job(self, netlist: Netlist, settings: OptimizationSettings,
                               constraints: RoutingConstraints) -> RoutingJob:
        """Create a new routing job"""
        job = RoutingJob(
            netlist_id=f"netlist_{int(time.time())}",
            settings=settings,
            constraints=constraints,
            created_at=datetime.now().isoformat()
        )
        
        self.routing_jobs[job.job_id] = job
        logger.info(f"Created routing job {job.job_id}")
        
        return job
    
    async def start_routing(self, job_id: str, netlist: Netlist) -> bool:
        """Start routing process for a job"""
        job = self.routing_jobs.get(job_id)
        if not job:
            return False
        
        job.status = RoutingStatus.IN_PROGRESS
        job.started_at = datetime.now().isoformat()
        
        # Run routing in background
        asyncio.create_task(self._execute_routing(job, netlist))
        
        return True
    
    async def _execute_routing(self, job: RoutingJob, netlist: Netlist):
        """Execute the routing process"""
        try:
            logger.info(f"Starting routing execution for job {job.job_id}")
            
            # Initialize routing grid
            board = netlist.board_dimensions
            grid = RoutingGrid(board.width, board.height, netlist.layer_count)
            
            # Mark component occupied areas
            self._mark_component_areas(grid, netlist.components)
            
            # Initialize routers
            astar_router = AStarRouter(grid, netlist.design_rules)
            
            # Route all nets
            all_routes = []
            total_nets = len(netlist.nets)
            
            for i, net in enumerate(netlist.nets):
                job.progress = i / total_nets
                job.logs.append(f"Routing net: {net.name}")
                
                routes = await self._route_net(net, netlist, astar_router, job.constraints)
                all_routes.extend(routes)
                
                # Update job progress
                self.routing_jobs[job.job_id] = job
            
            # Apply genetic optimization if enabled
            if job.settings.algorithm == "genetic" and all_routes:
                job.logs.append("Starting genetic optimization...")
                optimizer = GeneticOptimizer(job.settings)
                all_routes = optimizer.optimize_routing(all_routes, netlist)
            
            # Calculate final metrics
            metrics = self._calculate_metrics(all_routes, netlist)
            
            # Complete job
            job.routes = all_routes
            job.metrics = metrics
            job.status = RoutingStatus.COMPLETED
            job.completed_at = datetime.now().isoformat()
            job.progress = 1.0
            
            logger.info(f"Routing job {job.job_id} completed successfully")
            
        except Exception as e:
            logger.error(f"Routing job {job.job_id} failed: {str(e)}")
            job.status = RoutingStatus.FAILED
            job.error_message = str(e)
            job.completed_at = datetime.now().isoformat()
    
    def _mark_component_areas(self, grid: RoutingGrid, components: List[Component]):
        """Mark component areas as occupied in the grid"""
        for component in components:
            # Mark component body area (simplified as single cell)
            grid_x, grid_y = grid.world_to_grid(component.x, component.y)
            grid.mark_occupied(grid_x, grid_y, component.layer, component.component_id)
            
            # Mark pin areas
            for pin in component.pins:
                pin_world_x = component.x + pin.x
                pin_world_y = component.y + pin.y
                pin_grid_x, pin_grid_y = grid.world_to_grid(pin_world_x, pin_world_y)
                grid.mark_occupied(pin_grid_x, pin_grid_y, pin.layer, component.component_id)
    
    async def _route_net(self, net: Net, netlist: Netlist, router: AStarRouter,
                        constraints: RoutingConstraints) -> List[Route]:
        """Route a single net"""
        routes = []
        
        if len(net.pins) < 2:
            return routes
        
        # Find pin locations
        pin_locations = self._get_pin_locations(net, netlist.components)
        
        if len(pin_locations) < 2:
            return routes
        
        # Create minimum spanning tree for multi-pin nets
        connections = self._create_minimum_spanning_tree(pin_locations)
        
        # Route each connection
        for start_pin, end_pin in connections:
            start_point = pin_locations[start_pin]
            end_point = pin_locations[end_pin]
            
            path = router.find_path(start_point, end_point, net.net_id, constraints)
            
            if path:
                route = self._create_route_from_path(path, net, start_pin, end_pin)
                routes.append(route)
        
        return routes
    
    def _get_pin_locations(self, net: Net, components: List[Component]) -> Dict[str, Point]:
        """Get world coordinates for all pins in a net"""
        pin_locations = {}
        
        for component in components:
            for pin in component.pins:
                if pin.pin_id in net.pins:
                    world_x = component.x + pin.x
                    world_y = component.y + pin.y
                    pin_locations[pin.pin_id] = Point(x=world_x, y=world_y, layer=pin.layer)
        
        return pin_locations
    
    def _create_minimum_spanning_tree(self, pin_locations: Dict[str, Point]) -> List[Tuple[str, str]]:
        """Create minimum spanning tree for multi-pin net routing"""
        pins = list(pin_locations.keys())
        if len(pins) < 2:
            return []
        
        # Simple star topology for now - can be enhanced with proper MST algorithm
        connections = []
        center_pin = pins[0]
        
        for i in range(1, len(pins)):
            connections.append((center_pin, pins[i]))
        
        return connections
    
    def _create_route_from_path(self, path: List[Point], net: Net, 
                               start_pin: str, end_pin: str) -> Route:
        """Create route object from path points"""
        segments = []
        vias = []
        
        for i in range(len(path) - 1):
            start_point = path[i]
            end_point = path[i + 1]
            
            # Check for layer change (via needed)
            if start_point.layer != end_point.layer:
                via = Via(
                    x=start_point.x,
                    y=start_point.y,
                    from_layer=start_point.layer,
                    to_layer=end_point.layer,
                    size=net.via_size
                )
                vias.append(via)
            
            segment = Segment(
                start=start_point,
                end=end_point,
                width=net.width,
                layer=end_point.layer,
                length=euclidean([start_point.x, start_point.y], [end_point.x, end_point.y])
            )
            segments.append(segment)
        
        total_length = sum(seg.length for seg in segments)
        layer_changes = len([v for v in vias if v.from_layer != v.to_layer])
        
        route = Route(
            net_id=net.net_id,
            net_name=net.name,
            segments=segments,
            vias=vias,
            total_length=total_length,
            via_count=len(vias),
            layer_changes=layer_changes,
            start_pin=start_pin,
            end_pin=end_pin,
            priority=net.priority
        )
        
        return route
    
    def _calculate_metrics(self, routes: List[Route], netlist: Netlist) -> RoutingMetrics:
        """Calculate routing performance metrics"""
        total_length = sum(route.total_length for route in routes)
        total_vias = sum(route.via_count for route in routes)
        
        # Layer utilization
        layer_segments = {}
        for route in routes:
            for segment in route.segments:
                layer = segment.layer
                layer_segments[layer] = layer_segments.get(layer, 0) + segment.length
        
        total_board_area = netlist.board_dimensions.width * netlist.board_dimensions.height
        layer_utilization = {
            layer: length / total_board_area 
            for layer, length in layer_segments.items()
        }
        
        # Routing efficiency (simplified)
        total_nets = len(netlist.nets)
        routed_nets = len(set(route.net_id for route in routes))
        completion_rate = routed_nets / total_nets if total_nets > 0 else 0.0
        
        # Design rule violations
        checker = DesignRuleChecker(netlist.design_rules)
        violations = 0
        for route in routes:
            for segment in route.segments:
                if not checker.check_trace_width(segment.width):
                    violations += 1
        
        metrics = RoutingMetrics(
            total_length=total_length,
            via_count=total_vias,
            routing_efficiency=0.85,  # Placeholder
            congestion_score=self._calculate_congestion_score(routes),
            completion_rate=completion_rate,
            failed_nets=total_nets - routed_nets,
            avg_route_length=total_length / len(routes) if routes else 0.0,
            max_route_length=max((r.total_length for r in routes), default=0.0),
            layer_utilization=layer_utilization,
            design_rule_violations=violations,
            routing_time=0.0  # Will be calculated by caller
        )
        
        return metrics
    
    def _calculate_congestion_score(self, routes: List[Route]) -> float:
        """Calculate overall congestion score"""
        # Simplified congestion calculation
        grid_usage = {}
        
        for route in routes:
            for segment in route.segments:
                # Discretize segment into grid cells
                steps = max(1, int(segment.length / 0.1))  # 0.1mm resolution
                for step in range(steps + 1):
                    t = step / steps if steps > 0 else 0
                    x = segment.start.x + t * (segment.end.x - segment.start.x)
                    y = segment.start.y + t * (segment.end.y - segment.start.y)
                    
                    key = (int(x * 10), int(y * 10), segment.layer)  # 0.1mm grid
                    grid_usage[key] = grid_usage.get(key, 0) + 1
        
        # Calculate congestion as sum of overlapping usage
        congestion = sum(max(0, usage - 1) for usage in grid_usage.values())
        return congestion
    
    def get_job_status(self, job_id: str) -> Optional[RoutingJob]:
        """Get current status of routing job"""
        return self.routing_jobs.get(job_id)
    
    def cancel_job(self, job_id: str) -> bool:
        """Cancel a routing job"""
        job = self.routing_jobs.get(job_id)
        if job and job.status == RoutingStatus.IN_PROGRESS:
            job.status = RoutingStatus.FAILED
            job.error_message = "Job cancelled by user"
            job.completed_at = datetime.now().isoformat()
            return True
        return False


# Legacy compatibility with existing code
class RoutingEngine:
    """Legacy routing engine class for backward compatibility"""
    
    def __init__(self, netlist: Netlist, optimization_settings: OptimizationSettings):
        self.netlist = netlist
        self.settings = optimization_settings
        self.pcb_engine = PCBRoutingEngine()
        
    def route_all_nets(self) -> Tuple[List[Route], RoutingMetrics]:
        """Route all nets using the new AI routing engine"""
        # Create a job and execute synchronously for compatibility
        import asyncio
        
        async def run_routing():
            constraints = RoutingConstraints()
            job = await self.pcb_engine.create_routing_job(self.netlist, self.settings, constraints)
            await self.pcb_engine.start_routing(job.job_id, self.netlist)
            
            # Wait for completion
            while True:
                job_status = self.pcb_engine.get_job_status(job.job_id)
                if job_status and job_status.status in [RoutingStatus.COMPLETED, RoutingStatus.FAILED]:
                    break
                await asyncio.sleep(0.1)
            
            return job_status.routes or [], job_status.metrics or RoutingMetrics(
                total_length=0.0, via_count=0, routing_efficiency=0.0,
                congestion_score=0.0, completion_rate=0.0, failed_nets=0,
                avg_route_length=0.0, max_route_length=0.0, layer_utilization={},
                design_rule_violations=0, routing_time=0.0
            )
        
        return asyncio.run(run_routing())


# Global routing engine instance
routing_engine = PCBRoutingEngine()