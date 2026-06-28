import xml.etree.ElementTree as ET

def load_clean_map(map_file_path):
    traps = []
    class BombTrap:
        def __init__(self, x, y, explosion_chance):
            self.x = x
            self.y = y
            self.explosion_chance = explosion_chance
            self.is_active = True

    try:
        tree = ET.parse(map_file_path)
        root = tree.getroot()
        
        # Đọc chuẩn xác kích thước ô gạch (của bạn đang là 16x16)
        tile_w = int(root.get('tilewidth', 16))
        tile_h = int(root.get('tileheight', 16))
        
        for objectgroup in root.findall('objectgroup'):
            for obj in objectgroup.findall('object'):
                obj_name = obj.get('name', '').lower()
                obj_type = obj.get('type', '').lower()
                obj_class = obj.get('class', '').lower()
                
                if obj_name == 'trap' or obj_type == 'trap' or obj_class == 'trap':
                    pixel_x = float(obj.get('x', 0))
                    pixel_y = float(obj.get('y', 0))
                    
                    # [ĐÃ SỬA]: Chỉ dùng hàm int() đơn giản để lấy đúng ô lưới.
                    # Bắt buộc + 1 vì game tự bọc thêm 1 lớp tường viền bên ngoài.
                    grid_x = int(pixel_x / tile_w) + 1
                    grid_y = int(pixel_y / tile_h) + 1
                    
                    chance = 0.2
                    properties = obj.find('properties')
                    if properties is not None:
                        for prop in properties.findall('property'):
                            if prop.get('name') == 'explosion_chance':
                                chance = float(prop.get('value', 0.2))
                                
                    traps.append(BombTrap(grid_x, grid_y, chance))
                    
    except Exception as e:
        print(f"Lỗi khi đọc bẫy từ file TMX: {e}")
        
    return traps