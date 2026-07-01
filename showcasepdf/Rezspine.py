import os
import pandas as pd
from psd_tools import PSDImage
from psd_tools.api.layers import Group, ShapeLayer, PixelLayer
from psd_tools.constants import ColorMode
from PIL import Image


# Configs

INPUT_DIR = "test2"
OUTPUT_DIR = "test3"
EXCEL_PATH = "data/spine_widths.xlsx"
DPI = 300  # print resolution


def mm_to_px(mm, dpi=DPI):
    return (mm / 25.4) * dpi

def process_folder(input_dir, output_dir, excel_path):
    os.makedirs(output_dir, exist_ok=True)
    df = pd.read_excel(excel_path)

    for file in os.listdir(input_dir):
        if not file.lower().endswith(".psd"):
            continue

        input_path = os.path.join(input_dir, file)
        output_path = os.path.join(output_dir, file)
        filename_no_ext = os.path.splitext(file)[0]

        row = df[df['psd_filename'].str.contains(filename_no_ext, case=False, na=False)]
        if row.empty:
            print(f"⚠️ No matching spine width for {filename_no_ext}")
            continue

        new_spine_width = mm_to_px(row.iloc[0]['spine_mm'])

        # --- Load and Check PSD ---
        psd = PSDImage.open(input_path)

        def collect_leaf_layers(layer):
            """Recursively collects all non-group layers (leaves) within a layer group."""
            if not isinstance(layer, Group):
                return [layer]
            leaves = []
            for child in layer:
                leaves.extend(collect_leaf_layers(child))
            return leaves

        def convert_shape_to_pixel(layer):
            """Converts a ShapeLayer to a PixelLayer by compositing its content."""
            if isinstance(layer, ShapeLayer):
                pil_image = layer.composite()
                print(f"PIL Image mode for {layer.name}: {pil_image.mode}")
                pixel_layer = PixelLayer.frompil(pil_image, name=layer.name, psd_file=psd)
                pixel_layer.offset = layer.offset
                return pixel_layer
            return layer

        def convert_shapes_to_pixels(leaves):
            """Converts a list of layers, converting any ShapeLayers to PixelLayers."""
            converted = []
            for layer in leaves:
                pixel_layer = convert_shape_to_pixel(layer)
                converted.append(pixel_layer)
            return converted

        def find_largest_pixel_layer(layers):
            """Finds the largest PixelLayer based on area (width * height) from a list of layers."""
            pixel_layers = [l for l in layers if isinstance(l, PixelLayer)]
            if not pixel_layers:
                return None
            return max(pixel_layers, key=lambda l: l.width * l.height)

        if psd.color_mode != ColorMode.RGB:
            exit("PSD must be in RGB color mode.")

        # --- Identify Sections (Frontpage, Backpage, Spine) ---
        frontpage = backpage = spine = None
        for layer in psd:
            if not isinstance(layer, Group):
                continue
            if layer.height > 2000:
                if layer.width < 300:
                    spine = layer
                elif layer.width > 1000:
                    if layer.bbox[0] < 20 and layer.bbox[1] < 20:
                        backpage = layer
                    else:
                        frontpage = layer

        # --- Collect Leaf Layers for Each Section ---
        frontpage_leaves_og = collect_leaf_layers(frontpage) if frontpage else []
        backpage_leaves = collect_leaf_layers(backpage) if backpage else []
        spine_leaves_og = collect_leaf_layers(spine) if spine else []

        print("\n🧾 Final spine layer names:")
        for l in spine:
            if hasattr(l, 'name'):
                print(f"- '{l.name}' @ left={l.left}")

        # --- Debug - Store original positions of spine layers ---
        spine_debug_info = []
        for leaf in spine_leaves_og:
            spine_debug_info.append({
                'name': leaf.name,
                'original_left': leaf.left,
                'type': leaf.__class__.__name__,
            })

        # --- Convert ShapeLayers to PixelLayers for each section ---
        frontpage_leaves = convert_shapes_to_pixels(frontpage_leaves_og)
        backpage_leaves = convert_shapes_to_pixels(backpage_leaves)
        spine_leaves = convert_shapes_to_pixels(spine_leaves_og)

        # --- Spine Section ---
        bottom_spine = None
        top_spine = None

        top_two_spine_layers = sorted(spine_leaves, key=lambda obj: obj.width, reverse=True)[:2]
        top_spine = sorted(top_two_spine_layers, key=lambda obj: obj.height, reverse=True)[0]
        bottom_spine = sorted(top_two_spine_layers, key=lambda obj: obj.height, reverse=True)[1]

        width_diff = new_spine_width - top_spine.width
        spine_items_width_diff = int(round(width_diff / 2))
        spine_left = top_spine.left

        top_spine_pil = top_spine.topil()
        bottom_spine_pil = bottom_spine.topil()

        new_top_spine = top_spine_pil.resize((int(round(new_spine_width)), top_spine.height))
        new_bottom_spine = bottom_spine_pil.resize((int(round(new_spine_width)), bottom_spine.height))

        new_top_spine_layer = PixelLayer.frompil(new_top_spine, name='top_spine', psd_file=psd)
        new_bottom_spine_layer = PixelLayer.frompil(new_bottom_spine, name='bottom_spine', psd_file=psd)

        new_top_spine_layer.left = top_spine.left
        new_top_spine_layer.top = top_spine.top
        new_bottom_spine_layer.left = bottom_spine.left
        new_bottom_spine_layer.top = bottom_spine.top

        spine.append(new_top_spine_layer)
        spine.append(new_bottom_spine_layer)

        for i in range(len(spine_leaves_og)):
            leaf = spine_leaves_og[i]
            leaf_type = leaf.__class__.__name__.lower()
            leaf_name = leaf.name.lower()

            if leaf_type == 'shapelayer' and 'rectangle' in leaf_name:
                original_pil = leaf.composite()
                resized = original_pil.resize((int(round(new_spine_width)), leaf.height))
                new_layer = PixelLayer.frompil(resized, name=leaf.name, psd_file=psd)
                new_layer.left = leaf.left
                new_layer.top = leaf.top
                leaf.delete_layer()
                spine.append(new_layer)
                continue

            leaf.delete_layer()
            if leaf.width < 110:
                spine_leaves[i].left += spine_items_width_diff
                spine.append(spine_leaves[i])

        print("\n🔍 Spine Layer Movement Debug:")
        for debug in spine_debug_info:
            original_name = debug['name'].strip().lower()
            original_left = debug['original_left']

            updated_layer = next(
                (l for l in spine if hasattr(l, 'name') and l.name.strip().lower() == original_name),
                None
            )

            if updated_layer:
                moved_by = updated_layer.left - original_left
                print(f"✅ '{debug['name'].strip()}' moved by {moved_by:+} px (from {original_left} to {updated_layer.left})")
            else:
                print(f"⚠️  '{debug['name'].strip()}' not found in updated spine group")

        print(frontpage.bbox)

        for i in range(len(frontpage_leaves_og)):
            leaf = frontpage_leaves_og[i]
            leaf.delete_layer()
            frontpage_leaves[i].left += width_diff
            frontpage.append(frontpage_leaves[i])

        for layer in psd:
            if layer.name == 'new_front_logo':
                layer.left += width_diff
                print(f"✅ Shifted 'new_front_logo' by {width_diff}px")
            elif layer.name == 'new_spine_logo':
                layer.left += spine_items_width_diff
                print(f"✅ Shifted 'new_spine_logo' by {spine_items_width_diff}px")

        print(frontpage.bbox)

        new_psd = PSDImage.new(
            mode='RGBA',
            size=(frontpage.bbox[2], frontpage.bbox[3]),
            depth=psd.depth,
        )

        for layer in psd:
            new_psd.append(layer)

        new_psd.save(output_path)
        print(f"✅ Saved to: {output_path}")


if __name__ == "__main__":
    process_folder(INPUT_DIR, OUTPUT_DIR, EXCEL_PATH)
