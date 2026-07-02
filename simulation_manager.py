"""
📄 Tên File: simulation_manager.py (Nằm trong src/core/)
* Cập nhật: Fix lỗi phân xử thắng thua cho Boss khi dùng nhóm Local Search.
"""
import pygame

class SimulationManager:
    def __init__(self, tile_size):
        self.tile_size = tile_size
        self.algo_gen = None

        self.current = None
        self.visited = set()
        self.frontier = []
        self.path = []
        self.history = []
        self.metrics = {}

        self.surf_visited = pygame.Surface((self.tile_size, self.tile_size), pygame.SRCALPHA)
        self.surf_visited.fill((173, 216, 230, 150))
        self.surf_frontier = pygame.Surface((self.tile_size, self.tile_size), pygame.SRCALPHA)
        self.surf_frontier.fill((241, 196, 15, 150))
        self.surf_path = pygame.Surface((self.tile_size, self.tile_size), pygame.SRCALPHA)
        self.surf_path.fill((155, 89, 182, 180))

    def start(self, algo_func, grid, start_node, goal_node):
        self.algo_gen = algo_func(grid, start_node, goal_node)
        self.current = None
        self.visited.clear()
        self.frontier.clear()
        self.path.clear()
        self.history.clear()
        self.metrics.clear()
        
        # Initial fog reveal at start position
        if hasattr(self, 'game_map_ref') and self.game_map_ref:
            self.game_map_ref.reveal_fog(start_node[0], start_node[1], radius=2)

    def step(self):
        try:
            yielded_data = next(self.algo_gen)

            if len(yielded_data) == 4:
                current_rc, visited_rc, frontier_rc, path_rc = yielded_data
                self.metrics = {}
            else:
                current_rc, visited_rc, frontier_rc, path_rc, metrics_data = yielded_data
                self.metrics = metrics_data

            self.current = current_rc

            if visited_rc and isinstance(visited_rc, list) and isinstance(visited_rc[0], tuple) and len(visited_rc[0]) == 2 and isinstance(visited_rc[0][0], tuple):
                # Đây là CSP: visited_rc chứa ((x, y), color) hoặc ((y, x), color)
                # Đổi (y, x) thành (x, y) cho node
                self.history = [((r[1], r[0]), c) for r, c in visited_rc]
            else:
                self.history = [(c, r) for r, c in visited_rc]
                
            self.visited = set(self.history)
            
            # Reveal Fog of War for current node if any
            if self.current:
                if not isinstance(self.current, list):
                    if visited_rc and isinstance(visited_rc, list) and isinstance(visited_rc[0], tuple) and len(visited_rc[0]) == 2 and isinstance(visited_rc[0][0], tuple):
                        x, y = self.current[1], self.current[0]
                    else:
                        x, y = self.current
                    if isinstance(x, int) and isinstance(y, int):
                        pass # It's easier to reveal fog in process_execution where we know target_x, target_y
            
            if frontier_rc and isinstance(frontier_rc, list) and isinstance(frontier_rc[0], tuple) and len(frontier_rc[0]) == 2 and isinstance(frontier_rc[0][0], tuple):
                self.frontier = [((r[1], r[0]), c) for r, c in frontier_rc]
            else:
                self.frontier = [(c, r) for r, c in frontier_rc]

            if path_rc is not None:
                self.path = [(c, r) for r, c in path_rc]
            else:
                self.path = []

            return bool(self.path)
        except StopIteration:
            self.current = None
            return False

    def process_execution(self, scene):
        scene.sim_speed_counter += scene.dashboard.current_speed
        while scene.sim_speed_counter >= 1.0:
            scene.sim_speed_counter -= 1.0

            csp_algos = [
                "CSP_BACKTRACKING", "CSP_FORWARD_CHECKING", "CSP_MRV",
                "BACKTRACKING_SEARCH", "AC3", "MIN_CONFLICTS",
            ]
            local_search_algos = ["HILL_CLIMBING", "SIMULATED_ANNEALING", "LOCAL_BEAM", "LRTA_STAR"]

            # ===== CSP: Batch Processing =====
            # Mỗi yield của CSP chỉ tô 1 ô, nên cần chạy hàng loạt steps/frame
            # để kịp hoàn thành trước khi hết 60 giây timeout, nhưng không quá nhanh
            # để người chơi vẫn kịp nhìn thấy animation.
            if scene.dashboard.selected_algo in csp_algos:
                path_found = False
                batch_size = int(5 * scene.dashboard.current_speed)
                if batch_size < 1: batch_size = 1
                for _ in range(batch_size):
                    path_found = self.step()
                    if path_found or self.current is None:
                        break

                if path_found:
                    scene.hero.set_path(self.path)
                    scene.phase_manager.set_state("MOVING")
                    scene.sim_speed_counter = 0
                    break
                elif self.current is None:
                    # CSP đã kết thúc nhưng không tìm được đường
                    if scene.phase_manager.current_phase == "HERO":
                        scene.phase_manager.trigger_failure("PATH NOT FOUND: CSP KHÔNG TÌM ĐƯỢC ĐƯỜNG")
                    else:
                        scene.phase_manager.trigger_success()
                    scene.sim_speed_counter = 0
                    break
                # CSP vẫn đang chạy, chờ frame tiếp theo
                continue

            # ===== Non-CSP: Single Step =====
            path_found = self.step()

            if scene.dashboard.selected_algo in local_search_algos:
                current_node = self.current

                has_valid_node = False
                if current_node is not None:
                    if isinstance(current_node, list):
                        if len(current_node) > 0: has_valid_node = True
                    else:
                        has_valid_node = True

                if has_valid_node:
                    target_y, target_x = current_node[0] if isinstance(current_node, list) else current_node
                    
                    # Reveal fog around AI current thought/position
                    if hasattr(scene, 'game_map') and hasattr(scene.game_map, 'reveal_fog'):
                        scene.game_map.reveal_fog(target_x, target_y, radius=2)

                    if (target_x, target_y) != tuple(scene.hero.grid_pos):
                        scene.hero.set_path([tuple(scene.hero.grid_pos), (target_x, target_y)])
                        scene.phase_manager.set_state("MOVING")
                        scene.sim_speed_counter = 0
                        break

                if not has_valid_node or not self.frontier:
                    if tuple(scene.hero.grid_pos) == scene.goal_pos:
                        # [ĐÃ SỬA]: Hero tới đích -> Hero Thắng, Boss Thất bại
                        if scene.phase_manager.current_phase == "HERO":
                            scene.phase_manager.trigger_success()
                        else:
                            scene.phase_manager.trigger_failure("DEFENSE BROKEN: GHOST REACHED THE GOAL")
                    else:
                        # [ĐÃ SỬA]: Kẹt đường chưa tới đích -> Hero Thất bại, Boss Thắng
                        if scene.phase_manager.current_phase == "HERO":
                            scene.phase_manager.trigger_failure("MẮC KẸT VÀ HẾT LƯỢT DỊCH CHUYỂN!")
                        else:
                            print("💀 BOSS CHẶN ĐƯỜNG THÀNH CÔNG!")
                            scene.phase_manager.trigger_success()
                    scene.sim_speed_counter = 0
                    break

            else:
                if path_found:
                    scene.hero.set_path(self.path)
                    scene.phase_manager.set_state("MOVING")
                    scene.sim_speed_counter = 0
                    break
                elif not self.frontier:
                    # [CHUẨN LÝ]: A* bị bẫy kẹt đường hoàn toàn -> Boss Thắng
                    if scene.phase_manager.current_phase == "HERO":
                        scene.phase_manager.trigger_failure("PATH NOT FOUND: VÉT CẠN BẢN ĐỒ")
                    else:
                        scene.phase_manager.trigger_success()
                    scene.sim_speed_counter = 0
                    break

    def rewind_step(self):
        for _ in range(3):
            if self.history:
                self.history.pop()
        self.visited = set(self.history)
        self.frontier.clear()

        if self.path:
            return self.path.pop()
        return None

    def is_rewind_finished(self):
        return not self.history and not self.path

    def draw(self, surface):
        for item in self.visited:
            if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], tuple):
                # Đây là CSP State: item = ((x, y), color_id)
                (x, y), color_id = item
                color_surf = pygame.Surface((self.tile_size, self.tile_size), pygame.SRCALPHA)
                if color_id == 1: color_surf.fill((255, 0, 0, 150))      # Red
                elif color_id == 2: color_surf.fill((0, 0, 255, 150))    # Blue
                elif color_id == 3: color_surf.fill((255, 255, 0, 150))  # Yellow
                elif color_id == 4: color_surf.fill((128, 0, 128, 150))  # Purple
                else: color_surf.fill((100, 100, 100, 150))              # Grey (Uncolored)
                surface.blit(color_surf, (x * self.tile_size, y * self.tile_size))
            else:
                # Trạng thái bình thường: item = (x, y)
                x, y = item
                surface.blit(self.surf_visited, (x * self.tile_size, y * self.tile_size))
                
        for item in self.frontier:
            if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], tuple):
                (x, y), _ = item
                color_surf = pygame.Surface((self.tile_size, self.tile_size), pygame.SRCALPHA)
                color_surf.fill((100, 100, 100, 150)) # Grey (Uncolored)
                surface.blit(color_surf, (x * self.tile_size, y * self.tile_size))
            else:
                x, y = item
                surface.blit(self.surf_frontier, (x * self.tile_size, y * self.tile_size))
            
        for item in self.path:
            if isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], tuple):
                 pass # path in CSP might be mixed up if not careful, but CSP returns valid path
            else:
                 x, y = item
                 surface.blit(self.surf_path, (x * self.tile_size, y * self.tile_size))
