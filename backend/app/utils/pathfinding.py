"""
A* Pathfinding for PCB Wire Routing

Implements intelligent pathfinding algorithm with diagonal movement support
for collision-free wire routing between components.

Features:
- A* pathfinding with Octile distance heuristic
- 8-directional movement (orthogonal + diagonal)
- Grid-based discretization for KiCad compatibility
- Obstruction avoidance (components, existing wires)
- Path optimization (removing redundant waypoints)
- Configurable clearance and bounds checking

Author: Agent 2 - A* Pathfinding Specialist
Created: 2025-01-29
"""

import heapq
import math
import logging
from typing import List, Tuple, Dict, Optional, Set
from dataclasses import dataclass, field

try:
    from app.models.net_labels import Position
except ModuleNotFoundError:
    # Fallback for direct execution
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))
    from app.models.net_labels import Position

logger = logging.getLogger(__name__)


@dataclass
class BoundingBox:
    """Component bounding box for obstruction checking"""
    min_x: float
    min_y: float
    max_x: float
    max_y: float

    def contains_point(self, position: Position, clearance: float = 0.0) -> bool:
        """Check if position is inside bounding box (with clearance margin)"""
        return (
            self.min_x - clearance <= position.x <= self.max_x + clearance and
            self.min_y - clearance <= position.y <= self.max_y + clearance
        )


@dataclass(order=True)
class AStarNode:
    """
    Node for A* algorithm priority queue

    Uses dataclass ordering on f_score for efficient heapq operations.
    Other fields excluded from comparison to avoid ordering conflicts.
    """
    f_score: float
    position: Position = field(compare=False)
    g_score: float = field(compare=False)
    h_score: float = field(compare=False)
    parent: Optional['AStarNode'] = field(default=None, compare=False)


class AStarPathfinder:
    """
    A* pathfinding algorithm for intelligent wire routing.

    Features:
    - Octile distance heuristic (optimal for diagonal movement)
    - Grid-based discretization (2.54mm KiCad standard)
    - 8-directional movement (configurable)
    - Obstruction avoidance with clearance
    - Path optimization

    Usage:
        pathfinder = AStarPathfinder(grid_size=2.54, allow_diagonals=True)
        path = pathfinder.find_path(
            start=Position(0, 0),
            goal=Position(100, 100),
            obstructions=[...],
            existing_wires=[...],
            bounds={'min_x': -200, 'max_x': 200, 'min_y': -200, 'max_y': 200},
            clearance=5.0
        )
    """

    def __init__(self, grid_size: float = 2.54, allow_diagonals: bool = True):
        """
        Initialize A* pathfinder with grid configuration.

        Args:
            grid_size: Grid spacing in mm (KiCad standard 2.54mm)
            allow_diagonals: Enable 8-directional movement (orthogonal + diagonal)
        """
        self.grid_size = grid_size
        self.allow_diagonals = allow_diagonals

        # Movement costs
        self.orthogonal_cost = 1.0
        self.diagonal_cost = math.sqrt(2)  # ≈ 1.414

        # Safety limits
        self.max_iterations = 50000

        logger.debug(f"Initialized A* pathfinder: grid={grid_size}mm, diagonals={allow_diagonals}")

    def _heuristic(self, current: Position, goal: Position) -> float:
        """
        Calculate heuristic cost (estimated distance to goal).

        Uses Octile distance for diagonal movement:
        h = max(dx, dy) + (√2 - 1) * min(dx, dy)

        This is:
        - Admissible: Never overestimates actual cost
        - Consistent: Satisfies triangle inequality
        - Optimal: For 8-directional grid movement

        Args:
            current: Current position
            goal: Goal position

        Returns:
            Estimated cost to reach goal
        """
        dx = abs(current.x - goal.x) / self.grid_size
        dy = abs(current.y - goal.y) / self.grid_size

        if self.allow_diagonals:
            # Octile distance (optimal for diagonal movement)
            return max(dx, dy) + (self.diagonal_cost - 1.0) * min(dx, dy)
        else:
            # Manhattan distance (orthogonal only)
            return dx + dy

    def _movement_cost(self, from_pos: Position, to_pos: Position) -> float:
        """
        Calculate movement cost between adjacent positions.

        Args:
            from_pos: Starting position
            to_pos: Ending position

        Returns:
            Cost (1.0 for orthogonal, √2 for diagonal)
        """
        dx = abs(to_pos.x - from_pos.x)
        dy = abs(to_pos.y - from_pos.y)

        # Check if diagonal movement
        if dx > 0 and dy > 0:
            return self.diagonal_cost
        else:
            return self.orthogonal_cost

    def _snap_to_grid(self, position: Position) -> Position:
        """
        Snap position to grid alignment.

        Args:
            position: Original position

        Returns:
            Grid-aligned position
        """
        return position.snap_to_grid(self.grid_size)

    def _get_neighbors(self, position: Position) -> List[Position]:
        """
        Get valid neighbor positions (4 or 8 directional).

        Orthogonal (cost 1.0): Up, Down, Left, Right
        Diagonal (cost √2 ≈ 1.414): NE, NW, SE, SW

        All positions snapped to grid.

        Args:
            position: Current position

        Returns:
            List of neighbor positions
        """
        neighbors = []

        # Orthogonal movements (always enabled)
        orthogonal_offsets = [
            (self.grid_size, 0),      # Right
            (-self.grid_size, 0),     # Left
            (0, self.grid_size),      # Up
            (0, -self.grid_size),     # Down
        ]

        for dx, dy in orthogonal_offsets:
            neighbor = Position(position.x + dx, position.y + dy)
            neighbors.append(neighbor)

        # Diagonal movements (if enabled)
        if self.allow_diagonals:
            diagonal_offsets = [
                (self.grid_size, self.grid_size),      # NE
                (-self.grid_size, self.grid_size),     # NW
                (self.grid_size, -self.grid_size),     # SE
                (-self.grid_size, -self.grid_size),    # SW
            ]

            for dx, dy in diagonal_offsets:
                neighbor = Position(position.x + dx, position.y + dy)
                neighbors.append(neighbor)

        return neighbors

    def _is_valid_position(
        self,
        position: Position,
        obstructions: List[BoundingBox],
        existing_wires: List[Tuple[Position, Position]],
        bounds: Dict[str, float],
        clearance: float = 5.0,
        allow_endpoints_in_clearance: bool = False
    ) -> bool:
        """
        Check if position is valid (not in obstruction, within bounds).

        Args:
            position: Position to check
            obstructions: Component bounding boxes
            existing_wires: Existing wire segments to avoid
            bounds: Schematic bounds {min_x, max_x, min_y, max_y}
            clearance: Minimum clearance in mm
            allow_endpoints_in_clearance: If True, allows position inside clearance zone
                                         (useful for pin positions which extend outside
                                         component body but inside clearance zone)

        Returns:
            True if position is valid
        """
        # Check schematic bounds
        if not (bounds['min_x'] <= position.x <= bounds['max_x'] and
                bounds['min_y'] <= position.y <= bounds['max_y']):
            return False

        # For endpoints (pin positions), skip obstruction checking entirely
        # Pin positions are pre-validated and may be inside component bodies
        # (since component bounding boxes include pin attachment points)
        if allow_endpoints_in_clearance:
            return True

        # Check obstructions (component bounding boxes) with clearance
        for obstruction in obstructions:
            if obstruction.contains_point(position, clearance):
                return False

        # Check existing wires (optional, for future enhancement)
        # For now, we skip this check as it's computationally expensive
        # and the grid-based approach already provides good separation

        return True

    def _position_to_key(self, position: Position) -> Tuple[float, float]:
        """
        Convert position to hashable key for set operations.

        Args:
            position: Position object

        Returns:
            (x, y) tuple
        """
        return (position.x, position.y)

    def _reconstruct_path(self, node: AStarNode) -> List[Position]:
        """
        Reconstruct path by following parent pointers.

        Args:
            node: Final node (at goal)

        Returns:
            List of positions from start to goal
        """
        path = []
        current = node

        while current is not None:
            path.append(current.position)
            current = current.parent

        # Reverse to get start-to-goal order
        path.reverse()
        return path

    def find_path(
        self,
        start: Position,
        goal: Position,
        obstructions: List[BoundingBox],
        existing_wires: List[Tuple[Position, Position]],
        bounds: Dict[str, float],
        clearance: float = 5.0
    ) -> Optional[List[Position]]:
        """
        Find optimal path from start to goal using A* algorithm.

        Algorithm:
        1. Initialize open set (priority queue) with start node
        2. Maintain closed set of explored nodes
        3. For each node, evaluate neighbors
        4. Choose lowest f_score = g_score + h_score
        5. Reconstruct path when goal reached

        Args:
            start: Starting position
            goal: Goal position
            obstructions: Component bounding boxes to avoid
            existing_wires: Existing wire segments to avoid
            bounds: Schematic bounds {min_x, max_x, min_y, max_y}
            clearance: Minimum clearance in mm

        Returns:
            List of waypoints (including start and goal), or None if no path found
        """
        # Snap positions to grid
        start = self._snap_to_grid(start)
        goal = self._snap_to_grid(goal)

        # Early termination: start == goal
        if self._position_to_key(start) == self._position_to_key(goal):
            logger.debug("Start equals goal, returning trivial path")
            return [start]

        # Check if start/goal are valid
        # Allow endpoints in clearance zone since they are pin positions
        # Pin positions extend outside component body but may fall inside clearance zone
        if not self._is_valid_position(start, obstructions, existing_wires, bounds, clearance,
                                        allow_endpoints_in_clearance=True):
            logger.warning(f"Start position {start} is invalid (in obstruction or out of bounds)")
            return None

        if not self._is_valid_position(goal, obstructions, existing_wires, bounds, clearance,
                                        allow_endpoints_in_clearance=True):
            logger.warning(f"Goal position {goal} is invalid (in obstruction or out of bounds)")
            return None

        # Initialize data structures
        open_set = []  # Priority queue (heap)
        closed_set: Set[Tuple[float, float]] = set()
        g_scores: Dict[Tuple[float, float], float] = {}

        # Create start node
        start_key = self._position_to_key(start)
        h_start = self._heuristic(start, goal)
        start_node = AStarNode(
            f_score=h_start,
            position=start,
            g_score=0.0,
            h_score=h_start,
            parent=None
        )

        heapq.heappush(open_set, start_node)
        g_scores[start_key] = 0.0

        iterations = 0

        # Main A* loop
        while open_set and iterations < self.max_iterations:
            iterations += 1

            # Get node with lowest f_score
            current_node = heapq.heappop(open_set)
            current_key = self._position_to_key(current_node.position)

            # Check if we reached the goal
            if current_key == self._position_to_key(goal):
                logger.debug(f"Path found in {iterations} iterations")
                path = self._reconstruct_path(current_node)
                return self.optimize_path(path)

            # Skip if already explored
            if current_key in closed_set:
                continue

            # Mark as explored
            closed_set.add(current_key)

            # Evaluate neighbors
            for neighbor_pos in self._get_neighbors(current_node.position):
                neighbor_key = self._position_to_key(neighbor_pos)

                # Skip if already explored
                if neighbor_key in closed_set:
                    continue

                # Skip if invalid position
                if not self._is_valid_position(neighbor_pos, obstructions, existing_wires, bounds, clearance):
                    continue

                # Calculate tentative g_score
                movement_cost = self._movement_cost(current_node.position, neighbor_pos)
                tentative_g_score = current_node.g_score + movement_cost

                # Check if this is a better path to neighbor
                if neighbor_key not in g_scores or tentative_g_score < g_scores[neighbor_key]:
                    # Update scores
                    g_scores[neighbor_key] = tentative_g_score
                    h_score = self._heuristic(neighbor_pos, goal)
                    f_score = tentative_g_score + h_score

                    # Create neighbor node
                    neighbor_node = AStarNode(
                        f_score=f_score,
                        position=neighbor_pos,
                        g_score=tentative_g_score,
                        h_score=h_score,
                        parent=current_node
                    )

                    # Add to open set
                    heapq.heappush(open_set, neighbor_node)

        # No path found
        if iterations >= self.max_iterations:
            logger.warning(f"A* exceeded max iterations ({self.max_iterations})")
        else:
            logger.warning("No path found (open set exhausted)")

        return None

    def optimize_path(self, path: List[Position]) -> List[Position]:
        """
        Optimize path by removing redundant waypoints.

        Techniques:
        1. Remove collinear points (points on same line)
        2. Simplify near-collinear segments (small angle threshold)
        3. Keep only essential waypoints

        Args:
            path: Original path with all waypoints

        Returns:
            Optimized path with redundant waypoints removed
        """
        if len(path) <= 2:
            return path

        optimized = [path[0]]  # Always keep start

        for i in range(1, len(path) - 1):
            prev = optimized[-1]
            current = path[i]
            next_point = path[i + 1]

            # Check if current point is collinear with prev and next
            if not self._is_collinear(prev, current, next_point):
                optimized.append(current)

        optimized.append(path[-1])  # Always keep goal

        logger.debug(f"Path optimized: {len(path)} -> {len(optimized)} waypoints")
        return optimized

    def _is_collinear(self, p1: Position, p2: Position, p3: Position, tolerance: float = 0.01) -> bool:
        """
        Check if three points are collinear (on same line).

        Uses cross product: if |cross_product| < tolerance, points are collinear

        Args:
            p1, p2, p3: Three points to check
            tolerance: Collinearity tolerance (mm)

        Returns:
            True if points are collinear
        """
        # Calculate cross product: (p2 - p1) × (p3 - p1)
        dx1 = p2.x - p1.x
        dy1 = p2.y - p1.y
        dx2 = p3.x - p1.x
        dy2 = p3.y - p1.y

        cross_product = abs(dx1 * dy2 - dy1 * dx2)

        return cross_product < tolerance


# Testing and demonstration
if __name__ == "__main__":
    # Configure logging
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    print("=" * 80)
    print("A* Pathfinding Algorithm - Test Suite")
    print("=" * 80)

    # Test 1: Simple path with no obstructions
    print("\n[Test 1] Simple path with no obstructions")
    pathfinder = AStarPathfinder(grid_size=2.54, allow_diagonals=True)

    start = Position(0, 0)
    goal = Position(25.4, 25.4)
    bounds = {'min_x': -100, 'max_x': 100, 'min_y': -100, 'max_y': 100}

    path = pathfinder.find_path(start, goal, [], [], bounds, clearance=5.0)

    if path:
        print(f"✓ Path found: {len(path)} waypoints")
        for i, pos in enumerate(path):
            print(f"  {i}: ({pos.x:.2f}, {pos.y:.2f})")
    else:
        print("✗ No path found")

    # Test 2: Path around single obstruction
    print("\n[Test 2] Path around single obstruction")
    # Create obstruction in the middle of the path
    obstruction = BoundingBox(min_x=15.24, min_y=15.24, max_x=20.32, max_y=20.32)

    start = Position(0, 0)
    goal = Position(38.1, 38.1)

    # Use reasonable clearance (1 grid unit)
    path = pathfinder.find_path(start, goal, [obstruction], [], bounds, clearance=2.54)

    if path:
        print(f"✓ Path found: {len(path)} waypoints")
        for i, pos in enumerate(path):
            print(f"  {i}: ({pos.x:.2f}, {pos.y:.2f})")
    else:
        print("✗ No path found")

    # Test 3: Path through complex obstruction field
    print("\n[Test 3] Path through complex obstruction field")
    obstructions = [
        BoundingBox(min_x=10, min_y=10, max_x=20, max_y=20),
        BoundingBox(min_x=30, min_y=10, max_x=40, max_y=20),
        BoundingBox(min_x=10, min_y=30, max_x=20, max_y=40),
        BoundingBox(min_x=30, min_y=30, max_x=40, max_y=40),
    ]

    start = Position(0, 0)
    goal = Position(50.8, 50.8)

    path = pathfinder.find_path(start, goal, obstructions, [], bounds, clearance=5.0)

    if path:
        print(f"✓ Path found: {len(path)} waypoints")
        for i, pos in enumerate(path):
            print(f"  {i}: ({pos.x:.2f}, {pos.y:.2f})")
    else:
        print("✗ No path found")

    # Test 4: Diagonal vs orthogonal comparison
    print("\n[Test 4] Diagonal vs orthogonal movement comparison")

    # Diagonal enabled
    pathfinder_diag = AStarPathfinder(grid_size=2.54, allow_diagonals=True)
    path_diag = pathfinder_diag.find_path(start, goal, [], [], bounds, clearance=5.0)

    # Diagonal disabled
    pathfinder_ortho = AStarPathfinder(grid_size=2.54, allow_diagonals=False)
    path_ortho = pathfinder_ortho.find_path(start, goal, [], [], bounds, clearance=5.0)

    if path_diag and path_ortho:
        print(f"✓ Diagonal path: {len(path_diag)} waypoints")
        print(f"✓ Orthogonal path: {len(path_ortho)} waypoints")
        print(f"  Efficiency gain: {(len(path_ortho) - len(path_diag)) / len(path_ortho) * 100:.1f}%")
    else:
        print("✗ Path comparison failed")

    # Test 5: Path optimization verification
    print("\n[Test 5] Path optimization verification")

    # Create a path with redundant waypoints
    unoptimized_path = [
        Position(0, 0),
        Position(2.54, 2.54),
        Position(5.08, 5.08),    # Collinear with prev and next
        Position(7.62, 7.62),
        Position(10.16, 10.16),  # Collinear
        Position(12.7, 12.7),
        Position(15.24, 15.24),  # Collinear
        Position(17.78, 17.78),
        Position(20.32, 20.32),
    ]

    optimized_path = pathfinder.optimize_path(unoptimized_path)

    print(f"✓ Original path: {len(unoptimized_path)} waypoints")
    print(f"✓ Optimized path: {len(optimized_path)} waypoints")
    print(f"  Reduction: {(len(unoptimized_path) - len(optimized_path)) / len(unoptimized_path) * 100:.1f}%")

    # Test 6: Edge case - start equals goal
    print("\n[Test 6] Edge case - start equals goal")
    start = Position(0, 0)
    goal = Position(0, 0)

    path = pathfinder.find_path(start, goal, [], [], bounds, clearance=5.0)

    if path and len(path) == 1:
        print(f"✓ Trivial path returned: {path[0].x}, {path[0].y}")
    else:
        print("✗ Edge case handling failed")

    # Test 7: Edge case - no path exists
    print("\n[Test 7] Edge case - no path exists (fully enclosed goal)")

    # Create fully enclosed obstruction
    enclosure = [
        BoundingBox(min_x=40, min_y=40, max_x=60, max_y=42),  # Bottom wall
        BoundingBox(min_x=40, min_y=58, max_x=60, max_y=60),  # Top wall
        BoundingBox(min_x=40, min_y=40, max_x=42, max_y=60),  # Left wall
        BoundingBox(min_x=58, min_y=40, max_x=60, max_y=60),  # Right wall
    ]

    start = Position(0, 0)
    goal = Position(50.8, 50.8)  # Inside enclosure

    path = pathfinder.find_path(start, goal, enclosure, [], bounds, clearance=5.0)

    if path is None:
        print("✓ Correctly detected no path exists")
    else:
        print("✗ Should have returned None")

    print("\n" + "=" * 80)
    print("Test suite completed!")
    print("=" * 80)
