from collections import deque
import random
import sys
from pathlib import Path

try:
    from src.algorithms.common import Grid, Coordinate, validate_grid, iter_neighbors
except ModuleNotFoundError:
    project_root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(project_root))
    from src.algorithms.common import Grid, Coordinate, validate_grid, iter_neighbors

def find_path_bfs(grid, start, goal):
    from src.algorithms.common import reconstruct_path
    queue = deque([start])
    visited = {start}
    came_from = {start: None}

    while queue:
        current = queue.popleft()
        if current == goal:
            return reconstruct_path(came_from, goal)

        for neighbor in iter_neighbors(grid, current):
            if neighbor not in visited:
                visited.add(neighbor)
                came_from[neighbor] = current
                queue.append(neighbor)
    return []

def find_colored_path_bfs(grid, start, goal, colors):
    """Find a route whose consecutive cells are colored and have different colors."""
    from src.algorithms.common import reconstruct_path
    if colors.get(start, 0) == 0 or colors.get(goal, 0) == 0:
        return []

    queue = deque([start])
    visited = {start}
    came_from = {start: None}

    while queue:
        current = queue.popleft()
        if current == goal:
            return reconstruct_path(came_from, goal)

        current_color = colors.get(current, 0)
        for neighbor in iter_neighbors(grid, current):
            neighbor_color = colors.get(neighbor, 0)
            if neighbor_color == 0 or neighbor_color == current_color:
                continue
            if neighbor not in visited:
                visited.add(neighbor)
                came_from[neighbor] = current
                queue.append(neighbor)
    return []

def base_setup(grid: Grid, start: Coordinate, goal: Coordinate):
    validate_grid(grid)
    height = len(grid)
    width = len(grid[0])
    nodes = []
    pre_colored = {}
    for y in range(height):
        for x in range(width):
            if grid[y][x] != 1:  # Khác tường
                nodes.append((y, x))
                if grid[y][x] in [101, 102, 103, 104]:
                    pre_colored[(y, x)] = grid[y][x] - 100
                    
    nodes.sort(key=lambda n: abs(n[0] - start[0]) + abs(n[1] - start[1]))
    colors = {node: 0 for node in nodes}
    for node, c in pre_colored.items():
        colors[node] = c
    return nodes, colors, pre_colored

def get_state(colors):
    colored = [(n, c) for n, c in colors.items() if c > 0]
    uncolored = [(n, 0) for n, c in colors.items() if c == 0]
    return colored, uncolored

def build_domains(nodes, pre_colored):
    domains = {node: set([1, 2, 3, 4]) for node in nodes}
    for node, color in pre_colored.items():
        domains[node] = set([color])
    return domains

def colored_path_or_empty(grid, start, goal, solved, colors):
    return find_colored_path_bfs(grid, start, goal, colors) if solved else []

def is_color_safe(grid, colors, node, color):
    for neighbor in iter_neighbors(grid, node):
        if colors.get(neighbor, 0) == color:
            return False
    return True

def choose_legal_color(grid, colors, node, domains):
    for color in sorted(domains[node]):
        if is_color_safe(grid, colors, node, color):
            return color
    return None

def count_conflicts(grid, assignment, node, color):
    conflicts = 0
    for neighbor in iter_neighbors(grid, node):
        if assignment.get(neighbor) == color:
            conflicts += 1
    return conflicts

def conflicted_nodes(grid, assignment, pre_colored):
    result = []
    for node, color in assignment.items():
        if node in pre_colored:
            continue
        if count_conflicts(grid, assignment, node, color) > 0:
            result.append(node)
    return result


def backtracking_search_generator(grid: Grid, start: Coordinate, goal: Coordinate):
    nodes, colors, pre_colored = base_setup(grid, start, goal)
    domains = build_domains(nodes, pre_colored)
    steps = [0]
    ram = [0]

    def order_values(node):
        def conflict_pressure(color):
            return sum(1 for neighbor in iter_neighbors(grid, node)
                       if neighbor in domains and color in domains[neighbor])
        return sorted(domains[node], key=conflict_pressure)

    def select_unassigned():
        unassigned = [node for node in nodes if colors[node] == 0]
        if not unassigned:
            return None
        return min(
            unassigned,
            key=lambda node: (
                sum(1 for color in domains[node] if is_color_safe(grid, colors, node, color)),
                -sum(1 for neighbor in iter_neighbors(grid, node) if colors.get(neighbor, 1) == 0),
                node[0],
                node[1],
            ),
        )

    def solve(depth):
        ram[0] = max(ram[0], depth * 10)
        current_node = select_unassigned()
        if current_node is None:
            return True

        for color in order_values(current_node):
            steps[0] += 1
            if not is_color_safe(grid, colors, current_node, color):
                continue

            colors[current_node] = color
            colored, uncolored = get_state(colors)
            yield current_node, colored, uncolored, [], {"steps": steps[0], "ram": ram[0], "cpu": steps[0], "cost": steps[0]}

            solved = yield from solve(depth + 1)
            if solved:
                return True

            colors[current_node] = 0

        return False

    solved = yield from solve(0)
    path = colored_path_or_empty(grid, start, goal, solved, colors)
    colored, uncolored = get_state(colors)
    yield None, colored, uncolored, path, {"steps": steps[0], "ram": ram[0], "cpu": steps[0], "cost": steps[0]}


def ac3_generator(grid: Grid, start: Coordinate, goal: Coordinate):
    nodes, colors, pre_colored = base_setup(grid, start, goal)
    domains = build_domains(nodes, pre_colored)
    steps = [0]
    ram = [0]

    queue = deque((xi, xj) for xi in nodes for xj in iter_neighbors(grid, xi) if xj in domains)

    def revise(xi, xj):
        removed = []
        for x_color in list(domains[xi]):
            if not any(x_color != y_color for y_color in domains[xj]):
                domains[xi].remove(x_color)
                removed.append(x_color)
        return removed

    consistent = True
    while queue:
        xi, xj = queue.popleft()
        steps[0] += 1
        ram[0] = max(ram[0], len(queue))

        removed = revise(xi, xj)
        if removed:
            if len(domains[xi]) == 1:
                colors[xi] = next(iter(domains[xi]))
            colored, uncolored = get_state(colors)
            yield xi, colored, uncolored, [], {"steps": steps[0], "ram": ram[0], "cpu": steps[0], "cost": steps[0]}

            if not domains[xi]:
                consistent = False
                break

            for xk in iter_neighbors(grid, xi):
                if xk in domains and xk != xj:
                    queue.append((xk, xi))

    def complete_with_backtracking():
        unassigned = [node for node in nodes if colors[node] == 0]
        if not unassigned:
            return True

        node = min(
            unassigned,
            key=lambda item: (
                len(domains[item]),
                -sum(1 for neighbor in iter_neighbors(grid, item) if colors.get(neighbor, 1) == 0),
                item[0],
                item[1],
            ),
        )

        for color in sorted(domains[node]):
            steps[0] += 1
            if not is_color_safe(grid, colors, node, color):
                continue
            colors[node] = color
            colored, uncolored = get_state(colors)
            yield node, colored, uncolored, [], {"steps": steps[0], "ram": ram[0], "cpu": steps[0], "cost": steps[0]}

            solved = yield from complete_with_backtracking()
            if solved:
                return True

            colors[node] = 0
        return False

    solved = False
    if consistent:
        solved = yield from complete_with_backtracking()

    path = colored_path_or_empty(grid, start, goal, solved, colors)
    colored, uncolored = get_state(colors)
    yield None, colored, uncolored, path, {"steps": steps[0], "ram": ram[0], "cpu": steps[0], "cost": steps[0]}


def min_conflicts_generator(grid: Grid, start: Coordinate, goal: Coordinate):
    nodes, colors, pre_colored = base_setup(grid, start, goal)
    domains = build_domains(nodes, pre_colored)
    steps = [0]
    rng = random.Random(5)

    for node in nodes:
        if node in pre_colored:
            continue
        colors[node] = rng.choice(sorted(domains[node]))
        steps[0] += 1
        colored, uncolored = get_state(colors)
        yield node, colored, uncolored, [], {"steps": steps[0], "ram": len(uncolored), "cpu": steps[0], "cost": steps[0]}

    max_steps = max(1000, len(nodes) * 30)
    solved = False
    for _ in range(max_steps):
        bad_nodes = conflicted_nodes(grid, colors, pre_colored)
        if not bad_nodes:
            solved = True
            break

        steps[0] += 1
        node = rng.choice(bad_nodes)
        colors[node] = min(
            sorted(domains[node]),
            key=lambda color: (count_conflicts(grid, colors, node, color), color),
        )
        colored, uncolored = get_state(colors)
        frontier = [(bad_node, colors[bad_node]) for bad_node in bad_nodes]
        yield node, colored, frontier, [], {"steps": steps[0], "ram": len(bad_nodes), "cpu": steps[0], "cost": steps[0]}

    path = colored_path_or_empty(grid, start, goal, solved, colors)
    colored, uncolored = get_state(colors)
    yield None, colored, uncolored, path, {"steps": steps[0], "ram": len(nodes), "cpu": steps[0], "cost": steps[0]}

# 1. CSP BACKTRACKING (Thuật toán cũ, mù quáng)
def csp_backtracking_generator(grid: Grid, start: Coordinate, goal: Coordinate):
    nodes, colors, pre_colored = base_setup(grid, start, goal)
    steps = [0]
    ram = [0]
    
    def is_safe(node, color):
        for neighbor in iter_neighbors(grid, node):
            if neighbor in colors and colors[neighbor] == color:
                return False
        return True
        
    def solve(node_idx):
        ram[0] = max(ram[0], node_idx * 10)
        if node_idx >= len(nodes):
            return True
            
        current_node = nodes[node_idx]
        if current_node in pre_colored:
            res = yield from solve(node_idx + 1)
            return res

        for c in range(1, 5):
            steps[0] += 1
            
            if is_safe(current_node, c):
                colors[current_node] = c
                colored, uncolored = get_state(colors)
                yield current_node, colored, uncolored, [], {"steps": steps[0], "ram": ram[0], "cpu": steps[0], "cost": steps[0]}
                
                res = yield from solve(node_idx + 1)
                if res:
                    return True
                    
                # Backtrack
                colors[current_node] = 0
                
        return False
        
    solved = yield from solve(0)
    path = find_colored_path_bfs(grid, start, goal, colors) if solved else []
    colored, uncolored = get_state(colors)
    yield None, colored, uncolored, path, {"steps": steps[0], "ram": ram[0], "cpu": steps[0], "cost": steps[0]}


# 2. CSP FORWARD CHECKING (Quay lui + Kiểm tra tiến)
def csp_forward_checking_generator(grid: Grid, start: Coordinate, goal: Coordinate):
    nodes, colors, pre_colored = base_setup(grid, start, goal)
    steps = [0]
    ram = [0]
    
    domains = {n: set([1, 2, 3, 4]) for n in nodes}
    for n, c in pre_colored.items():
        domains[n] = set([c])
        for neighbor in iter_neighbors(grid, n):
            if neighbor in domains and c in domains[neighbor]:
                domains[neighbor].remove(c)

    def solve(node_idx):
        ram[0] = max(ram[0], node_idx * 15)
        if node_idx >= len(nodes):
            return True
            
        current_node = nodes[node_idx]
        if current_node in pre_colored:
            res = yield from solve(node_idx + 1)
            return res
            
        available_colors = sorted(domains[current_node])
        
        for c in available_colors:
            steps[0] += 1
            
            colors[current_node] = c
            
            valid = True
            removed = []
            for neighbor in iter_neighbors(grid, current_node):
                if neighbor in domains and colors[neighbor] == 0:
                    if c in domains[neighbor]:
                        domains[neighbor].remove(c)
                        removed.append((neighbor, c))
                        if len(domains[neighbor]) == 0:
                            valid = False
            
            colored, uncolored = get_state(colors)
            yield current_node, colored, uncolored, [], {"steps": steps[0], "ram": ram[0], "cpu": steps[0], "cost": steps[0]}
            
            if valid:
                res = yield from solve(node_idx + 1)
                if res:
                    return True
                    
            # Backtrack
            colors[current_node] = 0
            for neighbor, rem_c in removed:
                domains[neighbor].add(rem_c)
            
        return False

    solved = yield from solve(0)
    path = find_colored_path_bfs(grid, start, goal, colors) if solved else []
    colored, uncolored = get_state(colors)
    yield None, colored, uncolored, path, {"steps": steps[0], "ram": ram[0], "cpu": steps[0], "cost": steps[0]}


# 3. CSP MRV (Minimum Remaining Values)
def csp_mrv_generator(grid: Grid, start: Coordinate, goal: Coordinate):
    nodes, colors, pre_colored = base_setup(grid, start, goal)
    steps = [0]
    ram = [0]
    
    domains = {n: set([1, 2, 3, 4]) for n in nodes}
    for n, c in pre_colored.items():
        domains[n] = set([c])
        for neighbor in iter_neighbors(grid, n):
            if neighbor in domains and c in domains[neighbor]:
                domains[neighbor].remove(c)
                
    unassigned = set(nodes)
    for n in pre_colored:
        unassigned.remove(n)
        
    def solve(depth):
        ram[0] = max(ram[0], depth * 20)
        if len(unassigned) == 0:
            return True
            
        # Tìm node có ít lựa chọn màu nhất
        current_node = min(unassigned, key=lambda n: (len(domains[n]), n[0], n[1]))
        available_colors = sorted(domains[current_node])
        
        unassigned.remove(current_node)
        
        for c in available_colors:
            steps[0] += 1
            
            colors[current_node] = c
            
            valid = True
            removed = []
            for neighbor in iter_neighbors(grid, current_node):
                if neighbor in unassigned:
                    if c in domains[neighbor]:
                        domains[neighbor].remove(c)
                        removed.append((neighbor, c))
                        if len(domains[neighbor]) == 0:
                            valid = False
                            
            colored, uncolored = get_state(colors)
            yield current_node, colored, uncolored, [], {"steps": steps[0], "ram": ram[0], "cpu": steps[0], "cost": steps[0]}
            
            if valid:
                res = yield from solve(depth + 1)
                if res:
                    return True
                    
            # Backtrack
            colors[current_node] = 0
            for neighbor, rem_c in removed:
                domains[neighbor].add(rem_c)
            
        unassigned.add(current_node)
        return False
        
    solved = yield from solve(0)
    path = find_colored_path_bfs(grid, start, goal, colors) if solved else []
    colored, uncolored = get_state(colors)
    yield None, colored, uncolored, path, {"steps": steps[0], "ram": ram[0], "cpu": steps[0], "cost": steps[0]}
