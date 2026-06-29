
from __future__ import annotations

from collections import deque
from heapq import heappop, heappush
from itertools import count
from math import inf

from .common import Coordinate, Grid, PathSearchResult, iter_neighbors, reconstruct_path, validate_grid


def bfs(grid: Grid, start: Coordinate, goal: Coordinate) -> PathSearchResult:
    validate_grid(grid)
    queue = deque([start])
    came_from: dict[Coordinate, Coordinate | None] = {start: None}
    visited_order: list[Coordinate] = []
    expanded_nodes = 0
    frontier_max_size = 1

    while queue:
        frontier_max_size = max(frontier_max_size, len(queue))
        current = queue.popleft()
        expanded_nodes += 1
        visited_order.append(current)

        if current == goal:
            return PathSearchResult(
                path=reconstruct_path(came_from, goal),
                visited_order=visited_order,
                expanded_nodes=expanded_nodes,
                frontier_max_size=frontier_max_size,
                found=True,
            )

        for neighbor in iter_neighbors(grid, current):
            if neighbor not in came_from:
                came_from[neighbor] = current
                queue.append(neighbor)

    return PathSearchResult(path=[], visited_order=visited_order, expanded_nodes=expanded_nodes, frontier_max_size=frontier_max_size, found=False)


def dfs(grid: Grid, start: Coordinate, goal: Coordinate) -> PathSearchResult:
    validate_grid(grid)
    stack = [start]
    came_from: dict[Coordinate, Coordinate | None] = {start: None}
    visited_order: list[Coordinate] = []
    visited: set[Coordinate] = set()
    expanded_nodes = 0
    frontier_max_size = 1

    while stack:
        frontier_max_size = max(frontier_max_size, len(stack))
        current = stack.pop()
        if current in visited:
            continue
        visited.add(current)
        expanded_nodes += 1
        visited_order.append(current)

        if current == goal:
            return PathSearchResult(
                path=reconstruct_path(came_from, goal),
                visited_order=visited_order,
                expanded_nodes=expanded_nodes,
                frontier_max_size=frontier_max_size,
                found=True,
            )

        neighbors = list(iter_neighbors(grid, current))
        for neighbor in reversed(neighbors):
            if neighbor not in came_from:
                came_from[neighbor] = current
                stack.append(neighbor)

    return PathSearchResult(path=[], visited_order=visited_order, expanded_nodes=expanded_nodes, frontier_max_size=frontier_max_size, found=False)

def ucs(grid: Grid, start: Coordinate, goal: Coordinate) -> PathSearchResult:
    validate_grid(grid)
    open_heap: list[tuple[int, int, Coordinate]] = []
    order = count()
    # Priority queue chỉ dựa vào chi phí thực tế (g_score), không có heuristic
    heappush(open_heap, (0, next(order), start))
    
    came_from: dict[Coordinate, Coordinate | None] = {start: None}
    g_score: dict[Coordinate, int] = {start: 0}
    closed: set[Coordinate] = set()
    visited_order: list[Coordinate] = []
    
    expanded_nodes = 0
    frontier_max_size = 1

    while open_heap:
        frontier_max_size = max(frontier_max_size, len(open_heap))
        current_cost, _, current = heappop(open_heap)
        
        if current in closed:
            continue
        closed.add(current)
        expanded_nodes += 1
        visited_order.append(current)

        if current == goal:
            return PathSearchResult(
                path=reconstruct_path(came_from, goal),
                visited_order=visited_order,
                expanded_nodes=expanded_nodes,
                frontier_max_size=frontier_max_size,
                found=True,
            )

        for neighbor in iter_neighbors(grid, current):
            tentative_cost = current_cost + 1  # Chi phí mỗi bước mặc định là 1 trên lưới 2D
            if tentative_cost < g_score.get(neighbor, inf):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_cost
                heappush(open_heap, (tentative_cost, next(order), neighbor))

    return PathSearchResult(
        path=[], 
        visited_order=visited_order, 
        expanded_nodes=expanded_nodes, 
        frontier_max_size=frontier_max_size, 
        found=False
    )

def ids(grid: Grid, start: Coordinate, goal: Coordinate) -> PathSearchResult:
    validate_grid(grid)
    cumulative_expanded_nodes = 0
    overall_frontier_max_size = 0
    overall_visited_order: list[Coordinate] = []
    
    depth_limit = 0
    
    while True:
        # Khởi tạo lại các cấu trúc dữ liệu cho mỗi vòng lặp DLS
        stack: list[tuple[Coordinate, int]] = [(start, 0)]
        came_from: dict[Coordinate, Coordinate | None] = {start: None}
        min_depth_reached: dict[Coordinate, int] = {start: 0}
        
        iteration_frontier_max = 0
        found = False
        can_go_deeper = False
        
        while stack:
            iteration_frontier_max = max(iteration_frontier_max, len(stack))
            current, depth = stack.pop()
            
            cumulative_expanded_nodes += 1
            overall_visited_order.append(current)
            
            if current == goal:
                found = True
                break
            
            if depth < depth_limit:
                neighbors = list(iter_neighbors(grid, current))
                # Duyệt ngược để giữ nguyên thứ tự ưu tiên hướng đi (giống DFS cơ bản)
                for neighbor in reversed(neighbors):
                    next_depth = depth + 1
                    # Chỉ đẩy vào stack nếu node này chưa được thăm ở độ sâu tốt hơn hoặc bằng
                    if next_depth < min_depth_reached.get(neighbor, inf):
                        min_depth_reached[neighbor] = next_depth
                        came_from[neighbor] = current
                        stack.append((neighbor, next_depth))
            else:
                # Cờ báo hiệu: nếu có node chạm đáy giới hạn, đồ thị vẫn còn đường để khám phá
                can_go_deeper = True

        overall_frontier_max_size = max(overall_frontier_max_size, iteration_frontier_max)
        
        if found:
            return PathSearchResult(
                path=reconstruct_path(came_from, goal),
                visited_order=overall_visited_order,
                expanded_nodes=cumulative_expanded_nodes,
                frontier_max_size=overall_frontier_max_size,
                found=True,
            )
            
        if not can_go_deeper:
            # Đã duyệt hết toàn bộ không gian có thể đến được nhưng không thấy đích
            break
            
        depth_limit += 1
        
    return PathSearchResult(
        path=[], 
        visited_order=overall_visited_order, 
        expanded_nodes=cumulative_expanded_nodes, 
        frontier_max_size=overall_frontier_max_size, 
        found=False
    )
    # ==========================================
# 1. BFS GENERATOR (Dành cho giao diện UI)
# ==========================================
def bfs_generator(grid, start, goal):
    validate_grid(grid)
    queue = deque([start])
    came_from = {start: None}
    visited = set()
    metrics = {}

    while queue:
        current = queue.popleft()

        if current in visited:
            continue
        visited.add(current)

        # Nếu tìm thấy đích -> Trả về path
        if current == goal:
            final_path = reconstruct_path(came_from, goal)
            yield current, visited.copy(), list(queue), final_path, metrics
            break

        # Duyệt lân cận
        for neighbor in iter_neighbors(grid, current):
            if neighbor not in came_from and neighbor not in visited:
                came_from[neighbor] = current
                queue.append(neighbor)

        # Yield trạng thái hiện tại để SimulationManager vẽ lên màn hình
        yield current, visited.copy(), list(queue), None, metrics

# ==========================================
# 2. DFS GENERATOR (Dành cho giao diện UI)
# ==========================================
def dfs_generator(grid, start, goal):
    validate_grid(grid)
    stack = [start]
    came_from = {start: None}
    visited = set()
    metrics = {}

    while stack:
        current = stack.pop()

        if current in visited:
            continue
        visited.add(current)

        # Nếu tìm thấy đích -> Trả về path
        if current == goal:
            final_path = reconstruct_path(came_from, goal)
            yield current, visited.copy(), list(stack), final_path, metrics
            break

        # Đảo ngược danh sách lân cận để giữ nguyên thứ tự ưu tiên của DFS
        neighbors = list(iter_neighbors(grid, current))
        for neighbor in reversed(neighbors):
            if neighbor not in came_from and neighbor not in visited:
                came_from[neighbor] = current
                stack.append(neighbor)

        # Yield trạng thái hiện tại để SimulationManager vẽ lên màn hình
        yield current, visited.copy(), list(stack), None, metrics