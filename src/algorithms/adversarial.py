import math
import random # Cần thêm thư viện này cho MCTS
from src.algorithms.common import Coordinate

# ==========================================
# CẤU TRÚC DỮ LIỆU: GAME STATE
# ==========================================
class GameState:
    """
    Bản sao thu nhỏ của trò chơi tại một thời điểm để AI giả lập tương lai.
    """
    def __init__(self, hero_pos: Coordinate, boss_pos: Coordinate, traps: list, map_controller, goal_pos: Coordinate):
        self.hero_pos = hero_pos
        self.boss_pos = boss_pos
        self.traps = traps
        self.map_controller = map_controller
        self.goal_pos = goal_pos

    def get_legal_actions(self, agent_index: int):
        """Trả về danh sách các nước đi hợp lệ. 0: Hero, 1: Boss."""
        legal_actions = []
        pos = self.hero_pos if agent_index == 0 else self.boss_pos
        moves = [((0, -1), "UP"), ((0, 1), "DOWN"), ((-1, 0), "LEFT"), ((1, 0), "RIGHT"), ((0, 0), "STOP")]

        for (dx, dy), action in moves:
            nx, ny = pos[0] + dx, pos[1] + dy
            # Kiểm tra xem ô đó có đi được không (dùng hàm của MapController)
            if self.map_controller.is_walkable(nx, ny):
                legal_actions.append(action)
        return legal_actions

    def generate_successor(self, agent_index: int, action: str):
        """Tạo ra một GameState mới tương ứng với hành động của Agent."""
        move_dict = {"UP": (0, -1), "DOWN": (0, 1), "LEFT": (-1, 0), "RIGHT": (1, 0), "STOP": (0, 0)}
        dx, dy = move_dict[action]

        new_hero_pos = self.hero_pos
        new_boss_pos = self.boss_pos

        if agent_index == 0:
            new_hero_pos = (self.hero_pos[0] + dx, self.hero_pos[1] + dy)
        else:
            new_boss_pos = (self.boss_pos[0] + dx, self.boss_pos[1] + dy)

        # Trả về State mới (bẫy và controller giữ nguyên reference để tiết kiệm RAM)
        return GameState(new_hero_pos, new_boss_pos, self.traps, self.map_controller, self.goal_pos)

    def is_terminal(self):
        """Game over nếu chạm Boss hoặc đến đích."""
        if self.hero_pos == self.boss_pos: return True
        if self.hero_pos == self.goal_pos: return True
        return False
        
    def get_trap_at(self, pos: Coordinate):
        """Lấy thông tin bẫy tại một tọa độ (nếu có)."""
        for t in self.traps:
            if getattr(t, 'is_active', True) and (t.x, t.y) == pos:
                return t
        return None

def evaluate_state(state: GameState) -> float:
    """Hàm Heuristic: Chấm điểm GameState (Càng cao càng tốt cho Hero)."""
    if state.hero_pos == state.boss_pos:
        return -999999  # Bị Boss ăn thịt -> Xấu nhất

    if state.hero_pos == state.goal_pos:
        return 999999   # Tới đích -> Tốt nhất

    dist_to_goal = abs(state.hero_pos[0] - state.goal_pos[0]) + abs(state.hero_pos[1] - state.goal_pos[1])
    dist_to_boss = abs(state.hero_pos[0] - state.boss_pos[0]) + abs(state.hero_pos[1] - state.boss_pos[1])

    score = 0
    score -= dist_to_goal * 10  # Gần đích thì bị trừ ít điểm hơn
    score += dist_to_boss * 2   # Xa Boss thì được cộng điểm

    # Nếu mô phỏng dẫm phải bẫy -> Trừ điểm nặng
    if state.get_trap_at(state.hero_pos):
        score -= 500
        
    return score

# ==========================================
# 1. MINIMAX SEARCH
# ==========================================
def minimax_generator(initial_state: GameState, max_depth: int = 3):
    visited = set()

    def min_value(state: GameState, depth: int):
        state_key = (state.hero_pos, state.boss_pos)
        visited.add(state_key)
        
        # Nhả frame cho UI vẽ: current_rc, visited_rc, frontier_rc, path_rc
        yield state.hero_pos, [s[0] for s in visited], [], []

        if depth == 0 or state.is_terminal():
            return evaluate_state(state)

        v = math.inf
        actions = state.get_legal_actions(agent_index=1) # Boss đi
        if not actions: return evaluate_state(state)
        
        for action in actions:
            next_state = state.generate_successor(1, action)
            next_key = (next_state.hero_pos, next_state.boss_pos)
            if next_key not in visited:
                val = yield from max_value(next_state, depth - 1)
                v = min(v, val)
                visited.remove(next_key)
        return v

    def max_value(state: GameState, depth: int):
        state_key = (state.hero_pos, state.boss_pos)
        visited.add(state_key)
        
        yield state.hero_pos, [s[0] for s in visited], [], []

        if depth == 0 or state.is_terminal():
            return evaluate_state(state)

        v = -math.inf
        actions = state.get_legal_actions(agent_index=0) # Hero đi
        if not actions: return evaluate_state(state)
        
        for action in actions:
            next_state = state.generate_successor(0, action)
            next_key = (next_state.hero_pos, next_state.boss_pos)
            if next_key not in visited:
                val = yield from min_value(next_state, depth - 1)
                v = max(v, val)
                visited.remove(next_key)
        return v

    visited.clear()
    yield from max_value(initial_state, max_depth)
    yield initial_state.hero_pos, [s[0] for s in visited], [], []

# ==========================================
# 2. ALPHA-BETA PRUNING
# ==========================================
def alpha_beta_generator(initial_state: GameState, max_depth: int = 4):
    visited = set()

    def min_value(state: GameState, depth: int, alpha: float, beta: float):
        state_key = (state.hero_pos, state.boss_pos)
        visited.add(state_key)
        yield state.hero_pos, [s[0] for s in visited], [], []

        if depth == 0 or state.is_terminal():
            return evaluate_state(state)

        v = math.inf
        for action in state.get_legal_actions(1):
            next_state = state.generate_successor(1, action)
            next_key = (next_state.hero_pos, next_state.boss_pos)
            if next_key not in visited:
                val = yield from max_value(next_state, depth - 1, alpha, beta)
                v = min(v, val)
                if v <= alpha:
                    visited.remove(next_key)
                    return v
                beta = min(beta, v)
                visited.remove(next_key)
        return v if v != math.inf else evaluate_state(state)

    def max_value(state: GameState, depth: int, alpha: float, beta: float):
        state_key = (state.hero_pos, state.boss_pos)
        visited.add(state_key)
        yield state.hero_pos, [s[0] for s in visited], [], []

        if depth == 0 or state.is_terminal():
            return evaluate_state(state)

        v = -math.inf
        for action in state.get_legal_actions(0):
            next_state = state.generate_successor(0, action)
            next_key = (next_state.hero_pos, next_state.boss_pos)
            if next_key not in visited:
                val = yield from min_value(next_state, depth - 1, alpha, beta)
                v = max(v, val)
                if v >= beta:
                    visited.remove(next_key)
                    return v
                alpha = max(alpha, v)
                visited.remove(next_key)
        return v if v != -math.inf else evaluate_state(state)

    visited.clear()
    yield from max_value(initial_state, max_depth, -math.inf, math.inf)
    yield initial_state.hero_pos, [s[0] for s in visited], [], []

# ==========================================
# 3. EXPECTIMAX SEARCH
# ==========================================
def expectimax_generator(initial_state: GameState, max_depth: int = 3):
    """
    Giả lập thuật toán Expectimax xử lý yếu tố xác suất (Bẫy nổ).
    - Hero tính Max.
    - Nếu Hero dẫm bẫy, tính Giá trị Kỳ vọng (Expected Value).
    - Boss tính Min.
    """
    visited = set()

    def min_value(state: GameState, depth: int):
        state_key = (state.hero_pos, state.boss_pos)
        visited.add(state_key)
        yield state.hero_pos, [s[0] for s in visited], [], []

        if depth == 0 or state.is_terminal():
            return evaluate_state(state)

        v = math.inf
        for action in state.get_legal_actions(1):
            next_state = state.generate_successor(1, action)
            next_key = (next_state.hero_pos, next_state.boss_pos)
            if next_key not in visited:
                val = yield from max_value(next_state, depth - 1)
                v = min(v, val)
                visited.remove(next_key)
        return v if v != math.inf else evaluate_state(state)

    def max_value(state: GameState, depth: int):
        state_key = (state.hero_pos, state.boss_pos)
        visited.add(state_key)
        yield state.hero_pos, [s[0] for s in visited], [], []

        if depth == 0 or state.is_terminal():
            return evaluate_state(state)

        v = -math.inf
        for action in state.get_legal_actions(0):
            next_state = state.generate_successor(0, action)
            next_key = (next_state.hero_pos, next_state.boss_pos)
            
            if next_key not in visited:
                # CHANCE NODE LOGIC: Kiểm tra xem bước tiếp theo có dẫm bẫy không?
                trap = next_state.get_trap_at(next_state.hero_pos)
                if trap:
                    p_explode = getattr(trap, 'explosion_chance', 0.2)
                    p_safe = 1.0 - p_explode
                    
                    val_safe = yield from min_value(next_state, depth - 1)
                    val_explode = -999999 # Game Over nếu nổ
                    
                    # Tính toán Giá trị Kỳ vọng (Expected Utility)
                    val = (p_explode * val_explode) + (p_safe * val_safe)
                else:
                    # An toàn, chạy Min node bình thường
                    val = yield from min_value(next_state, depth - 1)

                v = max(v, val)
                visited.remove(next_key)
                
        return v if v != -math.inf else evaluate_state(state)

    visited.clear()
    yield from max_value(initial_state, max_depth)
    yield initial_state.hero_pos, [s[0] for s in visited], [], []
# ==========================================
# CẤU TRÚC DỮ LIỆU PHỤ TRỢ CHO MCTS
# ==========================================
class MCTSNode:
    """Node đặc biệt dành riêng cho việc xây cây MCTS."""
    def __init__(self, state: GameState, parent=None, action=None, agent_index=0):
        self.state = state
        self.parent = parent
        self.action = action
        self.agent_index = agent_index # 0: Đến lượt Hero, 1: Đến lượt Boss
        self.children = []
        self.visits = 0
        self.score = 0.0
        
        # Lấy các hành động chưa được thử nghiệm
        self.untried_actions = state.get_legal_actions(agent_index)
        random.shuffle(self.untried_actions) # Trộn ngẫu nhiên để tăng tính khám phá

    def is_fully_expanded(self):
        return len(self.untried_actions) == 0

    def is_terminal(self):
        return self.state.is_terminal()


def mcts_rollout(state: GameState, current_agent: int, depth_limit: int = 15) -> float:
    """
    Quá trình Simulation (Rollout): Phóng "bóng ma" đi ngẫu nhiên cho đến khi 
    kết thúc game hoặc đạt giới hạn số bước, sau đó chấm điểm.
    """
    curr_state = state
    agent = current_agent
    
    for _ in range(depth_limit):
        if curr_state.is_terminal():
            break
        actions = curr_state.get_legal_actions(agent)
        if not actions:
            break
            
        # Chọn đại 1 nước đi ngẫu nhiên
        action = random.choice(actions)
        curr_state = curr_state.generate_successor(agent, action)
        agent = 1 - agent # Đổi lượt
        
    return evaluate_state(curr_state)


# ==========================================
# 4. MONTE CARLO TREE SEARCH (MCTS)
# ==========================================
def mcts_generator(initial_state: GameState, iterations: int = 50, explore_param: float = 1000.0):
    """
    Giả lập thuật toán MCTS.
    explore_param: Trọng số cân bằng giữa việc Khai thác (Exploit) và Khám phá (Explore).
                   Để số lớn vì điểm heuristic của chúng ta có thể lên tới hàng chục ngàn.
    """
    root = MCTSNode(initial_state, agent_index=0)
    visited_pos = set([initial_state.hero_pos])

    for _ in range(iterations):
        node = root
        
        # BƯỚC 1: SELECTION (Chọn lọc)
        # Duyệt cây bằng công thức UCT (Upper Confidence Bound for Trees)
        while node.is_fully_expanded() and not node.is_terminal():
            best_child = None
            # Hero (0) muốn điểm cao nhất, Boss (1) muốn điểm thấp nhất
            best_uct = -math.inf if node.agent_index == 0 else math.inf
            
            for child in node.children:
                if child.visits == 0:
                    uct = math.inf if node.agent_index == 0 else -math.inf
                else:
                    exploit = child.score / child.visits
                    explore = explore_param * math.sqrt(math.log(node.visits) / child.visits)
                    
                    if node.agent_index == 0:
                        uct = exploit + explore # Hero tối đa hóa
                    else:
                        uct = exploit - explore # Boss tối thiểu hóa
                        
                if node.agent_index == 0:
                    if uct > best_uct:
                        best_uct = uct
                        best_child = child
                else:
                    if uct < best_uct:
                        best_uct = uct
                        best_child = child
                        
            node = best_child
            visited_pos.add(node.state.hero_pos)
            
        # BƯỚC 2: EXPANSION (Mở rộng)
        if not node.is_terminal() and not node.is_fully_expanded():
            action = node.untried_actions.pop()
            next_state = node.state.generate_successor(node.agent_index, action)
            next_agent = 1 - node.agent_index # Bước tiếp theo là lượt của đối thủ
            
            child_node = MCTSNode(next_state, parent=node, action=action, agent_index=next_agent)
            node.children.append(child_node)
            node = child_node
            visited_pos.add(node.state.hero_pos)
            
        # BƯỚC 3: SIMULATION (Mô phỏng tương lai / Rollout)
        reward = mcts_rollout(node.state, node.agent_index)
        
        # BƯỚC 4: BACKPROPAGATION (Cập nhật ngược lên gốc)
        curr = node
        while curr is not None:
            curr.visits += 1
            curr.score += reward
            curr = curr.parent
            
        # Nhả frame cho UI vẽ: Sẽ thấy các ô xanh dương (visited) lan tỏa khắp bản đồ
        yield node.state.hero_pos, list(visited_pos), [], []
        
    # Nhả frame kết thúc mô phỏng
    yield initial_state.hero_pos, list(visited_pos), [], []