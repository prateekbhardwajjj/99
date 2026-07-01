import os
from psd_tools import PSDImage
from psd_tools.api.layers import Group, ShapeLayer, PixelLayer, TypeLayer, SmartObjectLayer
from psd_tools.constants import ColorMode
from PIL import Image
import numpy as np


# --- Configuration ---
INPUT_FOLDER = "test1"          
OUTPUT_FOLDER = "test2"        
NEW_FRONT_LOGO_PATH = 'assets/White.png'  
NEW_SPINE_LOGO_PATH = 'assets/White.png'  

FRONT_LOGO_BBOX = (3050, 2150, 3350, 2400)
SPINE_LOGO_BBOX = (1703, 2150, 1836, 2288)



class Node:
    """Helper class to treat the PSD layer structure as a tree."""
    def __init__(self, value):
        self.value = value
        self.children = []
        self._build_tree(value)

    def _build_tree(self, layer_or_group):
        if hasattr(layer_or_group, '__iter__'):
            for child in layer_or_group:
                child_node = Node(child)
                self.children.append(child_node)
    


def identify_cover_parts(psd_tree):
    """Dynamically identifies groups based on size and position."""
    spine, front_page = None, None
    for child_node in psd_tree.children:
        child = child_node.value
        if not isinstance(child, Group): continue
        if child.height > 2000:
            if child.width < 300:
                spine = child
            elif child.width > 1000:
                if child.bbox[0] < 20 and child.bbox[1] < 20:
                    pass
                else:
                    front_page = child
    if spine: print(f"Identified Spine Group: {spine.name}")
    if front_page: print(f"Identified Front Page Group: {front_page.name}")
    return spine, front_page











from psd_tools.api.layers import TypeLayer

def find_biggest_visible_text_layer(group):
    """Finds the largest visible TextLayer in the group based on bounding box area."""
    max_area = 0
    biggest_text_layer = None

    def _search(layer):
        nonlocal max_area, biggest_text_layer
        if not layer.is_visible() or not isinstance(layer, TypeLayer):
            return
        bbox = layer.bbox
        area = (bbox[2] - bbox[0]) * (bbox[3] - bbox[1])
        if area > max_area:
            max_area = area
            biggest_text_layer = layer



    # Recursively search
    def traverse(group_layer):
        for child in group_layer:
            if hasattr(child, '__iter__'):
                traverse(child)
            else:
                _search(child)

    traverse(group)
    return biggest_text_layer



def sample_color_from_layer(layer):
    """Sample the average non-white color from a layer."""
    pil_image = layer.composite()
    if pil_image.mode != 'RGBA':
        pil_image = pil_image.convert('RGBA')

    import numpy as np
    np_image = np.array(pil_image)
    rgb_pixels = np_image[:, :, :3].reshape(-1, 3)
    non_white_pixels = rgb_pixels[~np.all(rgb_pixels == 255, axis=1)]

    if len(non_white_pixels) == 0:
        return (0, 0, 0)
    avg_color = np.mean(non_white_pixels, axis=0)
    return tuple(avg_color.astype(int))







def find_front_logo_bbox_by_group(front_group):
    """
    Finds and deletes the front logo layer (SmartObjectLayer preferred, fallback to smallest PixelLayer),
    and deletes the closest ShapeLayer (ellipse). Returns the logo's bbox for perfect replacement.
    """
    print(f"\nScanning front page group: '{front_group.name}' for logo...")

    pixel_layers = []
    smart_layer = None
    shape_candidates = []

    def traverse(group):
        nonlocal smart_layer
        for layer in group:
            if isinstance(layer, Group):
                traverse(layer)
            elif layer.is_visible():
                layer_type = layer.__class__.__name__
                print(f" Checking: {layer.name} ({layer_type})")
                if isinstance(layer, SmartObjectLayer) and smart_layer is None:
                    smart_layer = layer
                elif isinstance(layer, PixelLayer):
                    pixel_layers.append(layer)
                elif isinstance(layer, ShapeLayer):
                    shape_candidates.append(layer)

    traverse(front_group)

    logo_layer = None

    # --- possible case 1: SmartObjectLayer found ---
    if smart_layer:
        logo_layer = smart_layer
        print(f" Using SmartObjectLayer as logo: {logo_layer.name} → {logo_layer.bbox}")
    
    # --- else case 2: No SmartObjectLayer, fallback to smallest PixelLayer ---
    elif pixel_layers:
        pixel_layers.sort(key=lambda l: (l.bbox[2] - l.bbox[0]) * (l.bbox[3] - l.bbox[1]), reverse=True)
        main_pixel = pixel_layers.pop(0)
        print(f" Skipping main design layer: {main_pixel.name} → {main_pixel.bbox}")
        if pixel_layers:
            logo_layer = min(pixel_layers, key=lambda l: (l.bbox[2] - l.bbox[0]) * (l.bbox[3] - l.bbox[1]))
            print(f" Using PixelLayer as logo: {logo_layer.name} → {logo_layer.bbox}")
        else:
            print("⚠️ No secondary PixelLayer found.")
            return None
    else:
        print("❌ No SmartObjectLayer or PixelLayer found.")
        return None

    # --- Delete logo layer ---
    logo_bbox = logo_layer.bbox
    parent = getattr(logo_layer, 'parent', None)
    if parent and hasattr(parent, 'remove') and logo_layer in parent:
        parent.remove(logo_layer)
        print(f"🗑️ Deleted logo layer: {logo_layer.name} ({logo_layer.__class__.__name__})")

    # --- Delete nearest ellipse shape layer ---
    def center(bbox):
        return ((bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)

    logo_center = center(logo_bbox)
    min_dist = float('inf')
    closest_shape = None
    for shape in shape_candidates:
        dist = np.linalg.norm(np.array(center(shape.bbox)) - np.array(logo_center))
        if dist < min_dist:
            min_dist = dist
            closest_shape = shape

    if closest_shape:
        parent = getattr(closest_shape, 'parent', None)
        if parent and hasattr(parent, 'remove') and closest_shape in parent:
            parent.remove(closest_shape)
            print(f"🗑️ Deleted nearby ShapeLayer (likely ellipse): {closest_shape.name} → {closest_shape.bbox}")
    else:
        print(" No nearby ShapeLayer found.")

    return logo_bbox














def find_and_delete_layers_by_bbox(root_node, target_bbox, tolerance):
    """
    Searches and deletes SmartObjectLayer or ShapeLayer in a given region based on bbox overlap.
    Returns the BBox of the first deleted layer.
    """
    print(f"\n Searching within '{root_node.value.name}' to find and delete layers in region: {target_bbox}...")
    deleted_count = 0
    captured_bbox = None

    def bboxes_overlap(b1, b2):
        return (
            abs(b1[0] - b2[0]) < tolerance and
            abs(b1[1] - b2[1]) < tolerance and
            abs(b1[2] - b2[2]) < tolerance and
            abs(b1[3] - b2[3]) < tolerance
        )

    def _search(node):
        nonlocal deleted_count, captured_bbox
        layer = node.value
        if not hasattr(layer, "bbox") or not layer.is_visible():
            return

        if isinstance(layer, (SmartObjectLayer, ShapeLayer)) and bboxes_overlap(layer.bbox, target_bbox):
            parent = getattr(layer, 'parent', None)
            if parent and hasattr(parent, 'remove') and layer in parent:
                if captured_bbox is None:
                    captured_bbox = layer.bbox
                parent.remove(layer)
                print(f"🗑️ Deleted layer: {layer.name} [{layer.__class__.__name__}]")
                deleted_count += 1
            return

        for child in node.children:
            _search(child)

    _search(root_node)

    if deleted_count == 0:
        print(" No deletable layers found in region.")
    else:
        print(f" Deleted {deleted_count} logo layer(s).")
    
    return captured_bbox





# --- Main Execution ---
if __name__ == "__main__":
    if not os.path.exists(OUTPUT_FOLDER):
        os.makedirs(OUTPUT_FOLDER)

    psd_files = [f for f in os.listdir(INPUT_FOLDER) if f.lower().endswith('.psd')]
    if not psd_files:
        print("No PSD files found in the input folder.")
    
    for psd_file in psd_files:
        input_path = os.path.join(INPUT_FOLDER, psd_file)
        output_path = os.path.join(OUTPUT_FOLDER, f"{psd_file}")

        print(f"\n=== Processing: {psd_file} ===")
        try:
            psd = PSDImage.open(input_path)
            psd_tree = Node(psd)
            spine_group, front_page_group = identify_cover_parts(psd_tree)

            if front_page_group:
                summary_layer = find_biggest_visible_text_layer(front_page_group)
                if summary_layer:
                    color = sample_color_from_layer(summary_layer)
                    print(f" Found biggest visible text layer: '{summary_layer.name}'")
                    print(f" Sampled average text color: RGB{color}")
                else:
                    print(" No visible text layer found in front page group.")

            front_logo_position = None
            spine_logo_position = None

            def debug_print_all_layers(group, indent=0):
                """Recursively prints all layers in the group for debugging."""
                for layer in group:
                    layer_type = layer.__class__.__name__
                    visibility = "Visible" if layer.is_visible() else "Hidden"
                    print("  " * indent + f"- {layer.name} [{layer_type}] ({visibility})")
                    if isinstance(layer, Group):
                        debug_print_all_layers(layer, indent + 1)

            if front_page_group:
                print(f"\n DEBUG: Layer structure inside front page group '{front_page_group.name}':")
                debug_print_all_layers(front_page_group)
                front_logo_position = find_front_logo_bbox_by_group(front_page_group)



            if spine_group:
                spine_node = Node(spine_group)
                spine_logo_position = find_and_delete_layers_by_bbox(spine_node, SPINE_LOGO_BBOX, tolerance=150)

            final_psd = PSDImage.new(mode='RGBA', size=psd.size, depth=psd.depth)
            for layer in psd:
                final_psd.append(layer)

            if front_logo_position:
                try:
                    pil_image_front = Image.open(NEW_FRONT_LOGO_PATH).convert('RGBA')
            
                    # --- 1. Use center of old deleted logo
                    old_bbox = front_logo_position
                    old_center_x = old_bbox[0] + (old_bbox[2] - old_bbox[0]) / 2
                    old_center_y = old_bbox[1] + (old_bbox[3] - old_bbox[1]) / 2
            
                    # --- 2. Resize to exact 8x8 mm
                    dpi = 300
                    pixels_per_mm = dpi / 25.4
                    logo_px = int(pixels_per_mm * 8)
                    resized = pil_image_front.resize((logo_px, logo_px), Image.LANCZOS)
            
                    # --- 3. Place at same center as old logo
                    new_left = int(old_center_x - logo_px / 2)
                    new_top = int(old_center_y - logo_px / 2)
                    layer = PixelLayer.frompil(resized, final_psd, 'new_front_logo', left=new_left, top=new_top)
                    final_psd.append(layer)
                    print(f" Added front logo at exact old position with size 8x8mm")
            
                except FileNotFoundError:
                    print(f" Missing file: {NEW_FRONT_LOGO_PATH}")
            

            if spine_logo_position:
                try:
                    pil_image_spine = Image.open(NEW_SPINE_LOGO_PATH).convert('RGBA')
                    old_bbox = spine_logo_position
                    old_center_x = old_bbox[0] + (old_bbox[2] - old_bbox[0]) / 2
                    old_center_y = old_bbox[1] + (old_bbox[3] - old_bbox[1]) / 2
                    target_width = int(old_bbox[2] - old_bbox[0])
                    target_height = int(old_bbox[3] - old_bbox[1])
                    resized = pil_image_spine.resize((target_width, target_height), Image.LANCZOS)
                    new_left = int(old_center_x - target_width / 2)
                    new_top = int(old_center_y - target_height / 2)
                    layer = PixelLayer.frompil(resized, final_psd, 'new_spine_logo', left=new_left, top=new_top)
                    final_psd.append(layer)
                    print(f" Added spine logo to {psd_file}")
                except FileNotFoundError:
                    print(f" Missing file: {NEW_SPINE_LOGO_PATH}")

            final_psd.save(output_path)
            print(f" Saved to {output_path}")

        except Exception as e:
            print(f" Error processing '{psd_file}': {e}")
