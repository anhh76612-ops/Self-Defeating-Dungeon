"""
File: src/algorithms/csp.py
Mô tả: Module chứa các thuật toán Constraint Satisfaction Problem (CSP) dạng Generator.
"""
from collections import deque
from .common import Coordinate, Grid, iter_neighbors, validate_grid

def csp_backtracking(grid: Grid, start: Coordinate, goal: Coordinate):
    """
    CSP - Pure Backtracking (Quay lui thuần túy).
    Tìm đường đi thỏa mãn ràng buộc tài nguyên: max_cost và max_cpu.
    """
    validate_grid(grid)
    
    # 1. Trích xuất giới hạn tài nguyên (Fallback an toàn nếu cấu hình chưa có)
    max_cost = getattr(grid, 'max_cost', 100)
    max_cpu = getattr(grid, 'cpu_max', 1000)
    
    # Hàm helper: Lấy chi phí thực tế của ô (Nối với HazardManager/MapController)
    def get_step_cost(pos: Coordinate) -> int:
        return getattr(grid, 'get_cost', lambda p: 1)(pos)
        
    def get_step_cpu(pos: Coordinate) -> int:
        # Ví dụ: Sương mù có thể trả về 5 thay vì 1
        return getattr(grid, 'get_cpu', lambda p: 1)(pos)

    # 2. State cho CSP: (current_node, path_to_node, current_cost, current_cpu)
    stack = [(start, [start], 0, 0)]
    
    # visited toàn cục chỉ dùng để tô màu trên UI, KHÔNG dùng để khóa logic rẽ nhánh
    visited = set()
    
    # Bộ đếm hiển thị trên UI Dashboard
    metrics = {
        'cpu': 0, 
        'ram': 0, 
        'cost': 0, 
        'backtracks': 0
    }
    
    previous_path_len = 0

    while stack:
        current, path, current_cost, current_cpu = stack.pop()
        
        # 3. Tính toán RAM: Dựa trên độ sâu của Call Stack giả lập và Frontier
        current_ram = len(stack) + len(path)
        metrics['ram'] = max(metrics.get('ram', 0), current_ram)
        
        # 4. Bắt sự kiện Quay lui (Backtracking)
        # Nếu path hiện tại thu ngắn lại hoặc bằng path cũ -> thuật toán vừa rẽ sang nhánh khác
        if len(path) <= previous_path_len:
            metrics['backtracks'] += 1
            metrics['cpu'] += 5  # Phạt nặng CPU cho mỗi lần quay lui
            
        previous_path_len = len(path)
        
        # Cập nhật thông số tiêu dùng
        metrics['cost'] = current_cost
        metrics['cpu'] += 1  # Base CPU để xử lý node hiện tại

        visited.add(current)

        # 5. Goal Test
        if current == goal:
            # Yield trạng thái cuối cùng với Path hoàn chỉnh (cùng format với BFS/DFS)
            frontier_nodes = [s[0] for s in stack]
            yield current, visited.copy(), frontier_nodes, path, metrics
            break

        # 6. Mở rộng lân cận (Expand & Check Constraints)
        neighbors = list(iter_neighbors(grid, current))
        # Đảo ngược lân cận để giữ thứ tự rẽ nhánh chuẩn của DFS/Stack
        for neighbor in reversed(neighbors):
            
            # Ràng buộc 1: Chống chu trình cục bộ (không đâm đầu vào đường vừa đi)
            if neighbor not in path:
                next_cost = current_cost + get_step_cost(neighbor)
                next_cpu = current_cpu + get_step_cpu(neighbor)
                
                # Ràng buộc 2: Forward Check tài nguyên đơn giản (đủ sức khỏe mới bước)
                if next_cost <= max_cost and next_cpu <= max_cpu:
                    stack.append((neighbor, path + [neighbor], next_cost, next_cpu))

        # 7. Yield frame hiện tại cho SimulationManager vẽ
        frontier_nodes = [s[0] for s in stack]
        yield current, visited.copy(), frontier_nodes, None, metrics
# (Tiếp nối phía dưới hàm csp_backtracking trong file csp.py)

def csp_forward_checking(grid: Grid, start: Coordinate, goal: Coordinate):
    """
    CSP - Forward Checking (Nhìn trước 1 bước).
    Cắt tỉa (prune) nhánh ngay lập tức nếu bước tiếp theo dẫn vào ngõ cụt 
    (không còn ô lân cận nào hợp lệ hoặc cạn kiệt tài nguyên).
    """
    validate_grid(grid)
    max_cost = getattr(grid, 'max_cost', 100)
    max_cpu = getattr(grid, 'cpu_max', 1000)
    
    def get_step_cost(pos): return getattr(grid, 'get_cost', lambda p: 1)(pos)
    def get_step_cpu(pos): return getattr(grid, 'get_cpu', lambda p: 1)(pos)

    stack = [(start, [start], 0, 0)]
    visited = set()
    metrics = {'cpu': 0, 'ram': 0, 'cost': 0, 'backtracks': 0}
    previous_path_len = 0

    while stack:
        current, path, current_cost, current_cpu = stack.pop()
        metrics['ram'] = max(metrics.get('ram', 0), len(stack) + len(path))
        
        if len(path) <= previous_path_len:
            metrics['backtracks'] += 1
            metrics['cpu'] += 5
        previous_path_len = len(path)
        metrics['cost'] = current_cost
        metrics['cpu'] += 1
        visited.add(current)

        if current == goal:
            yield current, visited.copy(), [s[0] for s in stack], path, metrics
            break

        neighbors = list(iter_neighbors(grid, current))
        for neighbor in reversed(neighbors):
            if neighbor not in path:
                next_cost = current_cost + get_step_cost(neighbor)
                next_cpu = current_cpu + get_step_cpu(neighbor)
                
                if next_cost <= max_cost and next_cpu <= max_cpu:
                    # FORWARD CHECKING LOGIC
                    valid_future_moves = 0
                    if neighbor == goal:
                        valid_future_moves = 1 # Luôn hợp lệ nếu là đích
                    else:
                        for future_step in iter_neighbors(grid, neighbor):
                            if future_step not in path and future_step != current:
                                f_cost = next_cost + get_step_cost(future_step)
                                f_cpu = next_cpu + get_step_cpu(future_step)
                                if f_cost <= max_cost and f_cpu <= max_cpu:
                                    valid_future_moves += 1
                    
                    # Chỉ đẩy vào Stack nếu tương lai không bị kẹt cứng
                    if valid_future_moves > 0:
                        stack.append((neighbor, path + [neighbor], next_cost, next_cpu))
                    else:
                        # Nếu vào đây, thuật toán đã ngầm chặn được 1 cú Backtrack tốn kém!
                        pass 

        yield current, visited.copy(), [s[0] for s in stack], None, metrics


def csp_mrv(grid: Grid, start: Coordinate, goal: Coordinate):
    """
    CSP - Minimum Remaining Values (MRV).
    Sắp xếp các hướng đi: Ưu tiên đâm vào hẻm cụt/ít lựa chọn nhất trước (Fail-first principle).
    Giúp phát hiện ngõ cụt sớm thay vì đi vòng vèo ngoài khoảng sân rộng rồi mới quay lui.
    """
    validate_grid(grid)
    max_cost = getattr(grid, 'max_cost', 100)
    max_cpu = getattr(grid, 'cpu_max', 1000)
    
    def get_step_cost(pos): return getattr(grid, 'get_cost', lambda p: 1)(pos)
    def get_step_cpu(pos): return getattr(grid, 'get_cpu', lambda p: 1)(pos)

    stack = [(start, [start], 0, 0)]
    visited = set()
    metrics = {'cpu': 0, 'ram': 0, 'cost': 0, 'backtracks': 0}
    previous_path_len = 0

    while stack:
        current, path, current_cost, current_cpu = stack.pop()
        metrics['ram'] = max(metrics.get('ram', 0), len(stack) + len(path))
        
        if len(path) <= previous_path_len:
            metrics['backtracks'] += 1
            metrics['cpu'] += 5
        previous_path_len = len(path)
        metrics['cost'] = current_cost
        metrics['cpu'] += 1
        visited.add(current)

        if current == goal:
            yield current, visited.copy(), [s[0] for s in stack], path, metrics
            break

        valid_neighbors = []
        for neighbor in iter_neighbors(grid, current):
            if neighbor not in path:
                next_cost = current_cost + get_step_cost(neighbor)
                next_cpu = current_cpu + get_step_cpu(neighbor)
                
                if next_cost <= max_cost and next_cpu <= max_cpu:
                    # Đếm số lựa chọn của bước kế tiếp
                    future_options = 0
                    for f_step in iter_neighbors(grid, neighbor):
                        if f_step not in path and f_step != current:
                            future_options += 1
                    valid_neighbors.append((neighbor, next_cost, next_cpu, future_options))

        # LOGIC MRV:
        # Stack pop phần tử cuối ra duyệt trước.
        # Muốn duyệt node có ÍT options nhất (MRV) -> Node đó phải ở CUỐI stack.
        # Do đó ta sort danh sách valid_neighbors giảm dần (reverse=True).
        valid_neighbors.sort(key=lambda x: x[3], reverse=True)

        for n, n_cost, n_cpu, _ in valid_neighbors:
            stack.append((n, path + [n], n_cost, n_cpu))

        yield current, visited.copy(), [s[0] for s in stack], None, metrics


def csp_mrv_lcv_fc(grid: Grid, start: Coordinate, goal: Coordinate):
    """
    CSP - Bản hoàn thiện: MRV + LCV + Forward Checking.
    - Dùng Forward Checking gạch bỏ các hướng chắc chắn chết (0 lựa chọn tương lai).
    - Dùng LCV ưu tiên hướng về đích nhanh nhất (ưu tiên khoảng cách Manhattan).
    - Dùng MRV để giải quyết va chạm nếu các hướng bằng điểm nhau.
    """
    validate_grid(grid)
    max_cost = getattr(grid, 'max_cost', 100)
    max_cpu = getattr(grid, 'cpu_max', 1000)
    
    def get_step_cost(pos): return getattr(grid, 'get_cost', lambda p: 1)(pos)
    def get_step_cpu(pos): return getattr(grid, 'get_cpu', lambda p: 1)(pos)
    def manhattan(p1, p2): return abs(p1.x - p2.x) + abs(p1.y - p2.y)

    stack = [(start, [start], 0, 0)]
    visited = set()
    metrics = {'cpu': 0, 'ram': 0, 'cost': 0, 'backtracks': 0}
    previous_path_len = 0

    while stack:
        current, path, current_cost, current_cpu = stack.pop()
        metrics['ram'] = max(metrics.get('ram', 0), len(stack) + len(path))
        
        if len(path) <= previous_path_len:
            metrics['backtracks'] += 1
            metrics['cpu'] += 5
        previous_path_len = len(path)
        metrics['cost'] = current_cost
        metrics['cpu'] += 1
        visited.add(current)

        if current == goal:
            yield current, visited.copy(), [s[0] for s in stack], path, metrics
            break

        scored_neighbors = []
        for neighbor in iter_neighbors(grid, current):
            if neighbor not in path:
                next_cost = current_cost + get_step_cost(neighbor)
                next_cpu = current_cpu + get_step_cpu(neighbor)
                
                if next_cost <= max_cost and next_cpu <= max_cpu:
                    valid_future_moves = 0
                    if neighbor == goal:
                        valid_future_moves = 999 # Ưu tiên tuyệt đối
                    else:
                        for future_step in iter_neighbors(grid, neighbor):
                            if future_step not in path and future_step != current:
                                f_cost = next_cost + get_step_cost(future_step)
                                f_cpu = next_cpu + get_step_cpu(future_step)
                                if f_cost <= max_cost and f_cpu <= max_cpu:
                                    valid_future_moves += 1
                    
                    # Forward Checking: Loại bỏ ngõ cụt
                    if valid_future_moves > 0:
                        dist_to_goal = manhattan(neighbor, goal)
                        scored_neighbors.append((neighbor, next_cost, next_cpu, valid_future_moves, dist_to_goal))

        # LOGIC KẾT HỢP (Sắp xếp trước khi push vào Stack):
        # Do stack LIFO, phần tử ưu tiên cao nhất phải nằm CÙNG (cuối mảng).
        # Ưu tiên 1: LCV (Khoảng cách Manhattan NHỎ NHẤT) -> Sort giảm dần.
        # Ưu tiên 2: MRV (Số lựa chọn ÍT NHẤT) -> Sort tăng dần.
        # Hàm sort của Python là stable, ta sort theo tiêu chí phụ trước, chính sau.
        
        # 1. Sort theo MRV (tăng dần, để ít lựa chọn nằm cuối)
        scored_neighbors.sort(key=lambda x: x[3])
        # 2. Sort theo LCV khoảng cách (giảm dần, để khoảng cách ngắn nằm cuối)
        scored_neighbors.sort(key=lambda x: x[4], reverse=True)

        for n, n_cost, n_cpu, _, _ in scored_neighbors:
            stack.append((n, path + [n], n_cost, n_cpu))

        yield current, visited.copy(), [s[0] for s in stack], None, metrics