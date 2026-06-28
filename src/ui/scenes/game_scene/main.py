"""
📄 src/ui/scenes/game_scene/main.py
* Cập nhật: Tích hợp GameState cho AI Đối kháng và Xúc xắc May rủi (Expectimax).
"""
import random
import pygame

from src.algorithms.algorithm_registry import get_algorithm
from src.core.grid_map import GridMap
from src.entities.agent import Agent
from src.ui.components.dashboard import Dashboard
from src.ui.scenes.base_scene import BaseScene

from src.ui.components.camera import Camera
from src.core.phase_manager import PhaseManager
from src.core.simulation_manager import SimulationManager
from src.ui.overlays.settings_overlay import SettingsOverlay
from src.core.level_manager import LevelManager

from src.ui.overlays.fly_notification import FlyNotification
from src.ui.overlays.failure_overlay import FailureOverlay
from src.ui.overlays.victory_overlay import VictoryOverlay

from .input_handler import GameInputHandler
from .renderer import GameRenderer

class AnimatedBoss(Agent):
    def __init__(self, grid_x, grid_y, tile_size, folder_path):
        # 1. Khởi tạo mồi bằng frame đầu tiên để không bị lỗi
        import os
        first_frame = os.path.join(folder_path, "Wraith_01_Moving Forward_000.png")
        super().__init__(grid_x, grid_y, tile_size, first_frame)

        # 2. Tải toàn bộ 12 frames vào bộ nhớ
        self.frames = []
        for i in range(12):
            filename = f"Wraith_01_Moving Forward_{i:03d}.png"
            filepath = os.path.join(folder_path, filename)
            
            if os.path.exists(filepath):
                img = pygame.image.load(filepath).convert_alpha()
                # Scale kích thước Boss to hơn Hero một chút cho ngầu (ví dụ gấp 1.5 lần)
                boss_size = int(tile_size * 1.5) 
                img = pygame.transform.scale(img, (boss_size, boss_size))
                self.frames.append(img)
            else:
                print(f"⚠️ Không tìm thấy ảnh Boss: {filepath}")

        # 3. Biến quản lý thời gian lật ảnh
        self.current_frame = 0
        self.anim_timer = 0.0
        self.anim_speed = 0.08  # Càng nhỏ lật ảnh càng nhanh (0.08s / 1 frame)

    def update(self, time_delta, speed_multiplier=1.0):
        # Chạy logic di chuyển của class Agent gốc
        super().update(time_delta, speed_multiplier)

        # Chạy logic lật ảnh Animation
        if self.frames:
            self.anim_timer += time_delta
            if self.anim_timer >= self.anim_speed:
                self.anim_timer = 0.0
                self.current_frame = (self.current_frame + 1) % len(self.frames)

    def draw(self, surface, offset_x=0, offset_y=0):
        # Đã đổi tham số thành offset_x, offset_y cho khớp với Agent và Renderer
        if self.frames:
            img_offset_x = (self.frames[0].get_width() - self.tile_size) // 2
            img_offset_y = (self.frames[0].get_height() - self.tile_size) // 2
            
            px = self.pixel_pos[0] + offset_x - img_offset_x
            py = self.pixel_pos[1] + offset_y - img_offset_y
            surface.blit(self.frames[self.current_frame], (px, py))
        else:
            super().draw(surface, offset_x, offset_y)

class GameScene(BaseScene):
    def __init__(self, manager, level_to_load=1):
        super().__init__(manager)
        self.screen_w = self.manager.screen_w
        self.screen_h = self.manager.screen_h
        self.tile_size = 32

        self.input_handler = GameInputHandler(self)
        self.renderer = GameRenderer(self)

        self.view_x, self.view_y = 25, 40
        self.view_w, self.view_h = self.screen_w - 450, self.screen_h - 220

        self.level_manager = LevelManager()
        self.level_manager.set_level(level_to_load)

        self.victory_overlay = VictoryOverlay(self.screen_w, self.screen_h)

        config = self.level_manager.get_current_config()
        maps_data = config.get("maps", [])
        if maps_data and len(maps_data) > 0:
            map_file = maps_data[0].get("file", "assets/maps/dungeon_map_1.tmx")
        else:
            map_file = config.get("map_file", "assets/maps/dungeon_map_1.tmx")

        self.game_map = GridMap(map_file, scale=2)
        self.map_pixel_w = self.game_map.width * self.tile_size
        self.map_pixel_h = self.game_map.height * self.tile_size

        self.start_spawn = self.game_map.start_points[0] if self.game_map.start_points else (4, 25)
        self.goal_pos = self.game_map.goal_point if self.game_map.goal_point else (1, 3)

        self.hero = Agent(self.start_spawn[0], self.start_spawn[1], self.tile_size, "assets/sprites/hero.png")
        self.hero.teleport_effect_callback = lambda gx, gy: self.renderer.spawn_particles(gx, gy, (180, 50, 255))

        # [MỚI]: Khởi tạo Boss
        boss_spawn_x = 1
        boss_spawn_y = 14
        self.boss = AnimatedBoss(boss_spawn_x, boss_spawn_y, self.tile_size, "assets/sprites/boss_wraith")

        self.camera = Camera(self.view_w, self.view_h, self.map_pixel_w, self.map_pixel_h)
        self._reset_camera_to_hero()

        self.dashboard = Dashboard(self.screen_w, self.screen_h, self.level_manager)
        self.phase_manager = PhaseManager(self.dashboard, self.level_manager)
        self.sim_manager = SimulationManager(self.tile_size)
        self.sim_speed_counter = 0

        self.camera_timer = 1.0

        self.settings_overlay = SettingsOverlay(
            self.screen_w, self.screen_h, show_game_tab=True,
            on_restart=self._restart_game_logic, on_quit=self._quit_game_logic
        )
        self.fly_notify = FlyNotification(self.screen_w, self.screen_h)
        self.failure_overlay = FailureOverlay(self.screen_w, self.screen_h)

        self.phase_manager.reset_for_new_level()
        self.previous_phase = "HERO"

    def _reset_camera_to_hero(self):
        init_x = self.hero.pixel_pos[0] + self.tile_size // 2
        init_y = self.hero.pixel_pos[1] + self.tile_size // 2
        offset_y = (self.view_h * 0.15)

        if hasattr(self.camera, 'current_center'):
            self.camera.current_center = pygame.math.Vector2(init_x, init_y - offset_y)
            self.camera.set_target(init_x, init_y - offset_y, target_zoom=1.0)
        else:
            self.camera.update(init_x, init_y - offset_y)

    def _start_simulation_callback(self):
        # ==========================================
        # [MỚI]: BỘ NÃO CỦA BOSS (CHỈ DÙNG A* ĐỂ TRUY ĐUỔI)
        # ==========================================
        if self.dashboard.current_phase == "BOSS":
            # Boss không suy nghĩ sâu xa, chỉ cắm đầu chạy theo Hero bằng A*
            algo_func = get_algorithm("A_STAR") # Hoặc "BFS" tùy bạn
            start_node = (self.boss.grid_pos[1], self.boss.grid_pos[0])
            goal_node = (self.hero.grid_pos[1], self.hero.grid_pos[0])
            
            self.sim_manager.start(algo_func, self.game_map.grid, start_node, goal_node)
            return # Dừng hàm tại đây, không chạy logic của Hero bên dưới nữa

        # ==========================================
        # BỘ NÃO CỦA HERO (Code cũ đã sửa ở bước trước)
        # ==========================================
        algo_func = get_algorithm(self.dashboard.selected_algo)
        adversarial_algos = ["MINIMAX", "ALPHA_BETA", "EXPECTIMAX", "MONTE_CARLO"]
        # [ĐÃ SỬA]: Phân nhánh khởi tạo dữ liệu cho AI Đối kháng
        if self.dashboard.selected_algo in adversarial_algos:
            from src.algorithms.adversarial import GameState
            
            # Giả định vị trí Boss (Nếu chưa code class Boss, tạm cho Boss đứng gác ở đích)
            boss_pos = self.boss.grid_pos if hasattr(self, 'boss') else self.goal_pos
            traps = getattr(self.game_map, 'traps', [])

            initial_state = GameState(
                hero_pos=tuple(self.hero.grid_pos),
                boss_pos=tuple(boss_pos),
                traps=traps,
                map_controller=self.game_map,
                goal_pos=self.goal_pos
            )
            
            # Gọi SimulationManager với chữ ký mới
            # Phân nhánh: MCTS không dùng max_depth
            if self.dashboard.selected_algo == "MONTE_CARLO":
                self.sim_manager.start(algo_func, initial_state) # Chỉ truyền state
            else:
                self.sim_manager.start(algo_func, initial_state, max_depth=2)        
        else:
            # Thuật toán tìm đường cũ (BFS, A*, Local Search)
            start_node = (self.hero.grid_pos[1], self.hero.grid_pos[0])
            goal_node = (self.goal_pos[1], self.goal_pos[0])
            self.sim_manager.start(algo_func, self.game_map.grid, start_node, goal_node)

    def _reset_board_for_retry(self):
        self.hero.grid_pos = list(self.start_spawn)
        self.hero.pixel_pos = [self.start_spawn[0] * self.tile_size, self.start_spawn[1] * self.tile_size]
        self.hero.reset_movement()
        self.hero.path = []
        self.sim_manager.visited.clear()
        self.sim_manager.frontier.clear()
        self.sim_manager.path.clear()
        self.sim_manager.history.clear()
        self.sim_speed_counter = 0
        self.camera_timer = 1.0
        self._reset_camera_to_hero()

    def _restart_game_logic(self):
        self.level_manager.set_level(self.level_manager.current_level)
        self._reset_board_for_retry()
        self.phase_manager.reset_for_new_level()
        self.dashboard.refresh_algorithms()
        if hasattr(self.camera, 'target_zoom'):
            self.camera.target_zoom = 1.0
        self.settings_overlay.is_open = False
        self.failure_overlay.hide()

    def _quit_game_logic(self):
        from src.ui.scenes.menu_scene import MenuScene
        self.settings_overlay.is_open = False
        self.manager.switch_scene(MenuScene)

    def process_event(self, event):
        if self.phase_manager.state == "LEVEL_COMPLETE" and self.victory_overlay.is_active:
            action = self.victory_overlay.process_event(event)
            if action == "NEXT_LEVEL":
                has_next = self.level_manager.advance_level()
                if has_next:
                    from src.ui.scenes.splash_scene import SplashScene
                    new_config = self.level_manager.get_current_config()
                    self.manager.switch_scene(SplashScene, level_info=new_config, level_to_load=self.level_manager.current_level)
                else:
                    print("🏆 PHÁ ĐẢO TOÀN BỘ GAME!")
                    self._quit_game_logic()
            elif action == "LEVEL_MENU":
                from src.ui.scenes.level_menu_scene import LevelMenuScene
                self.manager.switch_scene(LevelMenuScene)
            return

        self.input_handler.process_event(event)

    def render(self, surface):
        self.renderer.render(surface)

        if self.phase_manager.state == "LEVEL_COMPLETE":
            self.victory_overlay.draw(surface)

    def update(self, time_delta):
        if self.settings_overlay.is_open:
            self.settings_overlay.update(time_delta)
            return

        self.fly_notify.update(time_delta)
        self.failure_overlay.update(time_delta)
        self.victory_overlay.update(time_delta)

        self.view_x, self.view_y = 25, 40
        self.view_w, self.view_h = self.screen_w - 450, self.screen_h - 220
        self.camera.viewport_width = self.view_w
        self.camera.viewport_height = self.view_h

        if self.previous_phase != self.dashboard.current_phase:
            if self.dashboard.current_phase == "BOSS" and hasattr(self.camera, 'zoom_to_fit'):
                self.camera.zoom_to_fit()
            self.previous_phase = self.dashboard.current_phase

        state = self.phase_manager.state

        if state == "ANNOUNCING":
            if self.fly_notify.state == "IDLE":
                task = "Tìm đường tới đích" if self.phase_manager.current_phase == "HERO" else "Thiết kế bẫy chặn Hero"
                self.fly_notify.start(self.level_manager.current_level, self.phase_manager.current_round, self.phase_manager.current_phase, task)
            elif self.fly_notify.state == "DONE":
                self.phase_manager.set_state("PREPARING")
                self.fly_notify.state = "IDLE"

        elif state == "FAIL_SCREEN":
            if not self.failure_overlay.is_active:
                self.failure_overlay.show(self.phase_manager.failure_reason)

        elif state == "LEVEL_COMPLETE":
            if not self.victory_overlay.is_active:
                self.level_manager.unlock_next_level()
                self.victory_overlay.show()
            return

        game_stats = {
            "ram": len(self.sim_manager.frontier),
            "ram_max": self.level_manager.get_current_config().get("ram_max", 200),
            "cpu": len(self.sim_manager.visited),
            "cpu_max": self.level_manager.get_current_config().get("cpu_max", 500)
        }

        current_speed = self.dashboard.current_speed
        should_auto_start = self.phase_manager.update(time_delta, game_stats, speed_multiplier=current_speed)

        if should_auto_start or self.phase_manager.sync_with_ui(self.dashboard.algo_state, self.dashboard.selected_algo):
            self._start_simulation_callback()

        state = self.phase_manager.state

        if state == "EXECUTING":
            self.sim_speed_counter += self.dashboard.current_speed
            while self.sim_speed_counter >= 1.0:
                self.sim_speed_counter -= 1.0
                path_found = self.sim_manager.step()

                local_search_algos = ["HILL_CLIMBING", "SIMULATED_ANNEALING", "LOCAL_BEAM"]
                adversarial_algos = ["MINIMAX", "ALPHA_BETA", "EXPECTIMAX", "MONTE_CARLO"]

                # [ĐÃ SỬA]: Gộp chung Local Search và Adversarial vì cả hai đều đi từng bước một
                if self.dashboard.selected_algo in local_search_algos + adversarial_algos:
                    current_node = self.sim_manager.current

                    has_valid_node = False
                    if current_node is not None:
                        if isinstance(current_node, list):
                            if len(current_node) > 0: has_valid_node = True
                        else:
                            has_valid_node = True

                    if has_valid_node:
                        target_y, target_x = current_node[0] if isinstance(current_node, list) else current_node

                        if (target_x, target_y) != tuple(self.hero.grid_pos):
                            self.hero.set_path([tuple(self.hero.grid_pos), (target_x, target_y)])
                            self.phase_manager.set_state("MOVING")
                            self.sim_speed_counter = 0
                            break

                    if not has_valid_node or not self.sim_manager.frontier:
                        if tuple(self.hero.grid_pos) == self.goal_pos:
                            self.phase_manager.trigger_success()
                        else:
                            if self.phase_manager.current_phase == "HERO":
                                self.phase_manager.trigger_failure("MẮC KẸT VÀ HẾT LƯỢT DỊCH CHUYỂN!")
                            else:
                                print("💀 BOSS CHẶN ĐƯỜNG THÀNH CÔNG!")
                                self.phase_manager.trigger_success()
                        self.sim_speed_counter = 0
                        break

                else:
                    if path_found:
                        if self.dashboard.current_phase == "HERO":
                            self.hero.set_path(self.sim_manager.path)
                        else:
                            # [MỚI]: Boss chỉ được phép đi TỪNG BƯỚC MỘT (Lấy ô thứ 2 trong mảng path)
                            if len(self.sim_manager.path) > 1:
                                next_step = self.sim_manager.path[1]
                                self.boss.set_path([tuple(self.boss.grid_pos), next_step])
                                
                        self.phase_manager.set_state("MOVING")
                        self.sim_speed_counter = 0
                        break

        elif state == "MOVING":
            # ==========================================
            # 1. CẬP NHẬT TỌA ĐỘ THEO LƯỢT (HERO HOẶC BOSS)
            # ==========================================
            if self.dashboard.current_phase == "HERO":
                self.hero.update(time_delta, speed_multiplier=current_speed)
                self.phase_manager.check_goal_collision(self.hero, self.goal_pos)
                is_done_moving = not self.hero.is_moving and not getattr(self.hero, 'is_teleporting', False)
            else:
                if hasattr(self, 'boss'):
                    self.boss.update(time_delta, speed_multiplier=current_speed)
                    is_done_moving = not self.boss.is_moving
                    
                    # [KIỂM TRA VA CHẠM]: Boss chạm Hero -> Game Over
                    if tuple(self.boss.grid_pos) == tuple(self.hero.grid_pos):
                        print("💀 GAME OVER! Boss đã bắt được Hero!")
                        self.renderer.spawn_particles(self.hero.grid_pos[0], self.hero.grid_pos[1], (255, 0, 0))
                        self.phase_manager.trigger_failure("BỊ BOSS ĂN THỊT!")
                        return
                else:
                    is_done_moving = True # Fallback an toàn nếu bạn chưa kịp khởi tạo Boss

            # ==========================================
            # 2. XỬ LÝ LOGIC SAU KHI ĐI XONG 1 Ô
            # ==========================================
            if is_done_moving and self.phase_manager.state == "MOVING":
                
                # CHỈ KIỂM TRA BẪY NẾU LÀ LƯỢT CỦA HERO (Boss bay lơ lửng hoặc miễn nhiễm bẫy)
                if self.dashboard.current_phase == "HERO":
                    current_tile = tuple(self.hero.grid_pos)
                    traps = getattr(self.game_map, 'traps', [])
                    stepped_trap = next((t for t in traps if (t.x, t.y) == current_tile and getattr(t, 'is_active', True)), None)

                    if stepped_trap:
                        stepped_trap.is_active = False # Bẫy đã bị kích hoạt, vô hiệu hóa nó
                        explosion_chance = getattr(stepped_trap, 'explosion_chance', 0.2)
                        
                        # Tung xúc xắc (Mô phỏng Expectimax ngoài đời thực)
                        if random.random() < explosion_chance:
                            print(f"💥 BÙM! Hero dẫm trúng bẫy tại {current_tile} và bẫy đã PHÁT NỔ!")
                            self.renderer.spawn_particles(current_tile[0], current_tile[1], (255, 50, 50))
                            self.phase_manager.trigger_failure("BỊ NỔ TUNG BỞI BẪY BOM!")
                            return 
                        else:
                            print(f"💨 Phù! Hero dẫm bẫy tại {current_tile} nhưng bẫy XỊT.")
                            self.renderer.spawn_particles(current_tile[0], current_tile[1], (150, 150, 150))

                # ==========================================
                # 3. ĐỔI LƯỢT (TURN-BASED) VÀ QUAY LẠI TÍNH TOÁN
                # ==========================================
                local_search_algos = ["HILL_CLIMBING", "SIMULATED_ANNEALING", "LOCAL_BEAM"]
                adversarial_algos = ["MINIMAX", "ALPHA_BETA", "EXPECTIMAX", "MONTE_CARLO"]
                
                if self.dashboard.selected_algo in local_search_algos + adversarial_algos or self.dashboard.current_phase == "BOSS":
                    
                    # Nếu là thuật toán Đối kháng, tự động chuyển lượt qua lại giữa Hero và Boss
                    if self.dashboard.selected_algo in adversarial_algos:
                        if self.dashboard.current_phase == "HERO":
                            self.dashboard.current_phase = "BOSS"
                            print("🔄 Đã chuyển sang lượt của BOSS")
                        else:
                            self.dashboard.current_phase = "HERO"
                            print("🔄 Đã chuyển sang lượt của HERO")

                    # Chuyển về trạng thái EXECUTING để AI suy nghĩ bước tiếp theo
                    self.phase_manager.set_state("EXECUTING")

        elif state == "REWINDING":
            rewind_node = self.sim_manager.rewind_step()

            if rewind_node:
                self.hero.grid_pos = list(rewind_node)
                self.hero.pixel_pos = [rewind_node[0] * self.tile_size, rewind_node[1] * self.tile_size]
            else:
                self.hero.grid_pos = list(self.start_spawn)
                self.hero.pixel_pos = [self.start_spawn[0] * self.tile_size, self.start_spawn[1] * self.tile_size]
                self.hero.reset_movement()

            self.phase_manager.check_rewind_completion(self.sim_manager, self._reset_camera_to_hero)

        # LOGIC CINEMATIC CAMERA
        if self.dashboard.current_phase == "HERO" and state not in ["PREPARING", "ANNOUNCING", "LEVEL_COMPLETE"]:
            local_search_algos = ["HILL_CLIMBING", "SIMULATED_ANNEALING", "LOCAL_BEAM"]
            adversarial_algos = ["MINIMAX", "ALPHA_BETA", "EXPECTIMAX", "MONTE_CARLO"]

            if state == "EXECUTING" and self.dashboard.selected_algo not in local_search_algos + adversarial_algos and hasattr(self.camera, 'focus_on_area'):
                self.camera.focus_on_area(list(self.sim_manager.visited), self.tile_size)
            else:
                self.camera_timer += time_delta * current_speed
                if self.camera_timer >= 1.0:
                    self.camera_timer = 0.0

                    hero_x = self.hero.pixel_pos[0] + self.tile_size // 2
                    hero_y = self.hero.pixel_pos[1] + self.tile_size // 2
                    offset_y = (self.view_h * 0.15) / self.camera.zoom

                    if hasattr(self.camera, 'set_target'):
                        self.camera.set_target(hero_x, hero_y - offset_y, target_zoom=1.0)

        if hasattr(self.camera, 'update'):
            try:
                self.camera.update(time_delta)
            except TypeError:
                self.camera.update()

        self.dashboard.update(time_delta, game_stats)
